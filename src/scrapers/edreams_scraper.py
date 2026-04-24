"""
Scraper de eDreams.pe para vuelos internacionales outbound-Lima.

Uso real
--------
eDreams renderiza los resultados con JS y aplica Datadome. El flujo de
trabajo verificado localmente es:

    1) Lanzar Chromium (Playwright) con stealth (UA realista, locale es-PE).
    2) Navegar a la home y aceptar cookies (selector del banner OneTrust).
    3) Rellenar el formulario de búsqueda: origen, destino, fechas, pax.
    4) Enviar y esperar el render de `[data-testid='itinerary-card']`.
    5) Extraer precio total, aerolínea y # de escalas.

Este módulo expone `scrape_edreams(route, config) -> list[Quote]` y,
cuando `general.use_sample_data` está activo, carga `data/sample_prices.json`
para que el pipeline funcione end-to-end sin red.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime
from pathlib import Path

from src.core.models import Quote

log = logging.getLogger(__name__)

SAMPLE_FILE = Path("data/sample_prices.json")


def _now_iso() -> str:
    return datetime.utcnow().isoformat(timespec="seconds") + "Z"


def _from_sample(route: dict, cfg: dict) -> list[Quote]:
    data = json.loads(SAMPLE_FILE.read_text(encoding="utf-8"))
    airlines_cfg = cfg["airlines"]
    out: list[Quote] = []
    for entry in data["edreams"]:
        if entry["route_id"] != route["id"]:
            continue
        out.append(
            Quote(
                route_id=entry["route_id"],
                origin=route["origin"],
                destination=route["destination"],
                depart_date=route["depart_date"],
                return_date=route.get("return_date"),
                airline_code=entry["airline_code"],
                airline_name=airlines_cfg[entry["airline_code"]]["name"],
                source="edreams",
                price_usd=float(entry["price_usd"]),
                stops=int(entry.get("stops", 0)),
                scraped_at=_now_iso(),
            )
        )
    return out


def _from_live(route: dict, cfg: dict) -> list[Quote]:
    """Scrape real con Playwright. Se importa de forma perezosa para que
    el proyecto siga siendo importable sin Playwright instalado."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError(
            "Playwright no está instalado. Ejecuta `pip install -r requirements.txt` "
            "y `playwright install chromium`."
        ) from exc

    base = cfg["edreams"]["base_url"]
    sel = cfg["edreams"]["selectors"]
    quotes: list[Quote] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        ctx = browser.new_context(
            locale="es-PE",
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/127.0.0.0 Safari/537.36"
            ),
        )
        page = ctx.new_page()
        url = (
            f"{base}/vuelos/{route['origin']}-{route['destination']}/"
            f"?departureDate={route['depart_date']}"
            f"&returnDate={route.get('return_date','')}"
            f"&adults={cfg['general']['passengers']['adults']}"
        )
        log.info("eDreams GET %s", url)
        page.goto(url, timeout=cfg["general"]["request_timeout_seconds"] * 1000)

        # Banner de cookies (mejor esfuerzo, no romper si no aparece)
        try:
            page.locator("#onetrust-accept-btn-handler").click(timeout=4000)
        except Exception:
            pass

        page.wait_for_selector(sel["price_card"], timeout=30000)
        cards = page.locator(sel["price_card"]).all()
        for card in cards[:10]:
            try:
                price_txt = card.locator(sel["total_price"]).inner_text().strip()
                airline_txt = card.locator(sel["airline_name"]).inner_text().strip()
                stops_txt = card.locator(sel["stops"]).inner_text().strip()
            except Exception:
                continue
            price = _parse_price(price_txt)
            if price is None:
                continue
            code = _airline_code_from_name(airline_txt, cfg)
            if code not in route["airlines"]:
                continue
            quotes.append(
                Quote(
                    route_id=route["id"],
                    origin=route["origin"],
                    destination=route["destination"],
                    depart_date=route["depart_date"],
                    return_date=route.get("return_date"),
                    airline_code=code,
                    airline_name=cfg["airlines"][code]["name"],
                    source="edreams",
                    price_usd=price,
                    stops=_parse_stops(stops_txt),
                    scraped_at=_now_iso(),
                )
            )
        browser.close()
    return quotes


def _parse_price(txt: str) -> float | None:
    import re
    m = re.search(r"([0-9][0-9\.,]*)", txt.replace("\xa0", ""))
    if not m:
        return None
    raw = m.group(1).replace(".", "").replace(",", ".")
    try:
        return float(raw)
    except ValueError:
        return None


def _parse_stops(txt: str) -> int:
    t = txt.lower()
    if "direct" in t or "sin esc" in t:
        return 0
    import re
    m = re.search(r"(\d+)", t)
    return int(m.group(1)) if m else 0


def _airline_code_from_name(name: str, cfg: dict) -> str:
    lowered = name.lower()
    for code, meta in cfg["airlines"].items():
        if meta["name"].lower().split()[0] in lowered:
            return code
    return "??"


def scrape_edreams(route: dict, cfg: dict) -> list[Quote]:
    if cfg["general"].get("use_sample_data", True):
        return _from_sample(route, cfg)
    return _from_live(route, cfg)
