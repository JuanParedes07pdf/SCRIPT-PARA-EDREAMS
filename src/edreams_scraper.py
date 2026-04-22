"""Scraper de vuelos internacionales en eDreams.pe.

eDreams carga los resultados de forma progresiva vía llamadas XHR/fetch.
La estrategia es:
1. Abrir la URL de resultados con los parámetros ya codificados.
2. Esperar a que aparezcan las tarjetas de vuelo (selectores resilientes).
3. Extraer, para cada tarjeta, precio, aerolínea, paradas y duración.

Si la página bloquea el scraping (Cloudflare / captcha / 429), devolvemos
lista vacía y el orquestador decidirá si usa el fallback demo.
"""

from __future__ import annotations

import asyncio
import logging
import random
import re
from datetime import date
from typing import List

from playwright.async_api import Page, TimeoutError as PWTimeout

from .browser import browser_context
from .models import FlightOffer

log = logging.getLogger(__name__)

EDREAMS_RESULTS_URL = (
    "https://www.edreams.pe/travel/#/results/type=R;"
    "from={origin};to={destination};"
    "departure={depart};return={return_};"
    "adults=1;children=0;infants=0;cabinClass=ECO"
)

# Mapeo nombre comercial -> IATA (lo usado por eDreams en las tarjetas)
NAME_TO_IATA = {
    "LATAM": "LA", "LATAM Airlines": "LA",
    "American": "AA", "American Airlines": "AA",
    "Copa": "CM", "Copa Airlines": "CM",
    "Avianca": "AV",
    "Aeroméxico": "AM", "Aeromexico": "AM",
    "Iberia": "IB",
    "Air France": "AF",
    "Delta": "DL", "Delta Air Lines": "DL",
    "Aerolíneas Argentinas": "AR", "Aerolineas Argentinas": "AR",
    "Sky Airline": "H2", "SKY": "H2",
    "JetSMART": "JA", "JetSmart": "JA",
}


async def _accept_cookies(page: Page) -> None:
    for sel in [
        "button#didomi-notice-agree-button",
        "button[aria-label*='Aceptar']",
        "button:has-text('Aceptar todas')",
        "button:has-text('Aceptar')",
    ]:
        try:
            btn = await page.wait_for_selector(sel, timeout=2500)
            if btn:
                await btn.click()
                await page.wait_for_timeout(500)
                return
        except PWTimeout:
            continue


async def _extract_cards(page: Page) -> list[dict]:
    """Extrae datos crudos desde el DOM. Selectores tolerantes a cambios."""
    js = r"""
    () => {
      const cards = Array.from(document.querySelectorAll(
        '[data-testid="itinerary-card"], [data-testid*="itinerary"], .itinerary, [class*="Itinerary"], [class*="result-card"]'
      ));
      const results = [];
      for (const c of cards) {
        const text = c.innerText || '';
        const priceMatch = text.match(/(USD|US\$|\$)\s?([0-9][0-9.,]*)/i);
        if (!priceMatch) continue;
        const raw = priceMatch[2].replace(/\./g, '').replace(/,/g, '.');
        const price = parseFloat(raw);
        if (!price || price < 40) continue;

        // Nombre de aerolínea
        let airline = '';
        const img = c.querySelector('img[alt]');
        if (img) airline = img.getAttribute('alt') || '';
        if (!airline) {
          const am = text.match(/(LATAM|American|Copa|Avianca|Aerom[eé]xico|Iberia|Air France|Delta|Aerol[ií]neas Argentinas|Sky|JetSMART)/i);
          if (am) airline = am[1];
        }

        // Paradas
        let stops = 0;
        if (/directo|nonstop|sin escalas/i.test(text)) stops = 0;
        else {
          const sm = text.match(/(\d+)\s*escalas?/i);
          if (sm) stops = parseInt(sm[1], 10);
        }

        // Duración (ej. "12 h 30 min")
        let durationMin = null;
        const dm = text.match(/(\d+)\s*h\s*(\d+)?\s*m?/i);
        if (dm) {
          durationMin = parseInt(dm[1], 10) * 60 + (dm[2] ? parseInt(dm[2], 10) : 0);
        }

        results.push({ airline: airline.trim(), price, stops, durationMin });
      }
      return results;
    }
    """
    return await page.evaluate(js)


async def scrape_edreams(
    origin: str,
    destination: str,
    depart: date,
    return_: date,
    *,
    headless: bool = True,
    timeout_ms: int = 45000,
) -> List[FlightOffer]:
    url = EDREAMS_RESULTS_URL.format(
        origin=origin,
        destination=destination,
        depart=depart.isoformat(),
        return_=return_.isoformat(),
    )
    log.info("eDreams: buscando %s -> %s (%s / %s)", origin, destination, depart, return_)

    async with browser_context(headless=headless) as ctx:
        page = await ctx.new_page()
        page.set_default_timeout(timeout_ms)

        try:
            await page.goto(url, wait_until="domcontentloaded")
        except PWTimeout:
            log.warning("eDreams: timeout al cargar %s", url)
            return []

        await _accept_cookies(page)

        # Simula scroll para forzar carga progresiva
        for _ in range(6):
            await page.mouse.wheel(0, 1200)
            await asyncio.sleep(random.uniform(0.8, 1.6))

        try:
            await page.wait_for_selector(
                '[data-testid*="itinerary"], [class*="Itinerary"], [class*="result-card"]',
                timeout=timeout_ms,
            )
        except PWTimeout:
            log.warning("eDreams: no aparecieron resultados para %s-%s", origin, destination)
            return []

        raw = await _extract_cards(page)

    offers: list[FlightOffer] = []
    for r in raw:
        airline = r.get("airline", "")
        iata = NAME_TO_IATA.get(airline) or NAME_TO_IATA.get(airline.title()) or ""
        if not iata:
            # Heurística adicional
            for k, v in NAME_TO_IATA.items():
                if k.lower() in airline.lower():
                    iata = v
                    break
        if not iata:
            continue
        offers.append(
            FlightOffer(
                source="edreams",
                source_name="eDreams",
                origin=origin,
                destination=destination,
                carrier=iata,
                carrier_name=airline,
                price_usd=float(r["price"]),
                depart_date=depart,
                return_date=return_,
                stops=int(r.get("stops") or 0),
                duration_min=r.get("durationMin"),
                url=url,
            )
        )

    # Nos quedamos con el precio más barato por aerolínea (igual que hace el usuario)
    best: dict[str, FlightOffer] = {}
    for o in offers:
        if o.carrier not in best or o.price_usd < best[o.carrier].price_usd:
            best[o.carrier] = o
    return list(best.values())
