"""Scraper genérico para las webs oficiales de aerolíneas.

Cada aerolínea protege su motor de búsqueda de forma distinta (Akamai, Imperva,
reCAPTCHA, fingerprinting). Este scraper hace un intento genérico razonable:

1. Construye la URL de resultados a partir de `carriers.CARRIER_INFO`.
2. Abre la página en un Chromium con configuración "stealth".
3. Intenta extraer el primer precio visible en la página con una batería de
   selectores/heurísticas comunes.

Si no puede extraer precio en un tiempo razonable, devuelve `None` y el
orquestador decidirá si cae al fallback demo para esa aerolínea.
"""

from __future__ import annotations

import asyncio
import logging
import random
import re
from datetime import date
from typing import Optional

from playwright.async_api import Page, TimeoutError as PWTimeout

from .browser import browser_context
from .carriers import get_carrier
from .models import FlightOffer

log = logging.getLogger(__name__)


PRICE_REGEX = re.compile(
    r"(?:USD|US\$|S/|\$|€)\s?([0-9]{2,3}(?:[.,][0-9]{3})*(?:[.,][0-9]{2})?)",
    re.IGNORECASE,
)


async def _accept_cookies(page: Page) -> None:
    for sel in [
        "button:has-text('Aceptar')",
        "button:has-text('Accept')",
        "button:has-text('Estoy de acuerdo')",
        "button#onetrust-accept-btn-handler",
        "button[aria-label*='aceptar' i]",
    ]:
        try:
            btn = await page.wait_for_selector(sel, timeout=2000)
            if btn:
                await btn.click()
                await page.wait_for_timeout(400)
                return
        except PWTimeout:
            continue


def _parse_price(raw: str) -> Optional[float]:
    """Convierte '1.234,56' / '1,234.56' / '350' a float."""
    s = raw.strip()
    if "," in s and "." in s:
        # Si la coma va después del punto, coma = decimal (es-ES)
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        # Si solo hay coma, probablemente es decimal
        s = s.replace(".", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


async def _extract_first_price(page: Page) -> Optional[float]:
    """Busca el primer precio razonable en el DOM renderizado."""
    js = r"""
    () => {
      const text = document.body ? document.body.innerText : '';
      const re = /(?:USD|US\$|S\/|\$|€)\s?([0-9]{2,3}(?:[.,][0-9]{3})*(?:[.,][0-9]{2})?)/ig;
      const found = [];
      let m;
      while ((m = re.exec(text)) !== null) found.push(m[1]);
      return found.slice(0, 30);
    }
    """
    candidates = await page.evaluate(js)
    prices: list[float] = []
    for c in candidates:
        p = _parse_price(c)
        if p and 50 <= p <= 8000:
            prices.append(p)
    if not prices:
        return None
    return min(prices)


async def scrape_airline(
    carrier: str,
    origin: str,
    destination: str,
    depart: date,
    return_: date,
    *,
    headless: bool = True,
    timeout_ms: int = 45000,
) -> Optional[FlightOffer]:
    info = get_carrier(carrier)
    if not info.get("search_url"):
        log.warning("Aerolínea %s sin URL de búsqueda configurada", carrier)
        return None

    url = info["search_url"].format(
        origin=origin,
        destination=destination,
        depart=depart.isoformat(),
        return_=return_.isoformat(),
    )
    log.info("Aerolínea %s: abriendo %s", info["name"], url)

    async with browser_context(headless=headless) as ctx:
        page = await ctx.new_page()
        page.set_default_timeout(timeout_ms)

        try:
            await page.goto(url, wait_until="domcontentloaded")
        except PWTimeout:
            log.warning("%s: timeout al cargar %s", info["name"], url)
            return None

        await _accept_cookies(page)

        # Dar tiempo a que terminen las XHR de tarifas
        for _ in range(6):
            await page.mouse.wheel(0, 1000)
            await asyncio.sleep(random.uniform(0.8, 1.4))

        price = await _extract_first_price(page)

    if price is None:
        log.warning("%s: no se pudo extraer precio", info["name"])
        return None

    return FlightOffer(
        source=carrier,
        source_name=info["name"],
        origin=origin,
        destination=destination,
        carrier=carrier,
        carrier_name=info["name"],
        price_usd=price,
        depart_date=depart,
        return_date=return_,
        url=url,
    )
