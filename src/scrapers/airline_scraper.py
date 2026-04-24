"""
Scraper de las webs oficiales de cada aerolínea.

Cada aerolínea tiene su propio motor (IBE de Sabre, Amadeus, Navitaire…).
Para evitar mantener N scrapers hardcoded, exponemos un *registry*:

    AIRLINE_SCRAPERS = {
        "LA": _scrape_latam,
        "AA": _scrape_aa,
        ...
    }

y una función `scrape_airline(airline_code, route, cfg) -> Quote | None`.

En modo `use_sample_data=True` todo se resuelve con `data/sample_prices.json`,
de forma que el pipeline funciona sin navegador ni conectividad.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional

from src.core.models import Quote

log = logging.getLogger(__name__)

SAMPLE_FILE = Path("data/sample_prices.json")


def _now_iso() -> str:
    return datetime.utcnow().isoformat(timespec="seconds") + "Z"


# ---------------------------------------------------------------------------
# Modo sample
# ---------------------------------------------------------------------------
def _from_sample(airline_code: str, route: dict, cfg: dict) -> Optional[Quote]:
    data = json.loads(SAMPLE_FILE.read_text(encoding="utf-8"))
    for entry in data["airlines"]:
        if entry["route_id"] == route["id"] and entry["airline_code"] == airline_code:
            return Quote(
                route_id=entry["route_id"],
                origin=route["origin"],
                destination=route["destination"],
                depart_date=route["depart_date"],
                return_date=route.get("return_date"),
                airline_code=airline_code,
                airline_name=cfg["airlines"][airline_code]["name"],
                source="airline",
                price_usd=float(entry["price_usd"]),
                stops=int(entry.get("stops", 0)),
                scraped_at=_now_iso(),
            )
    return None


# ---------------------------------------------------------------------------
# Scrapers reales
# ---------------------------------------------------------------------------
# Cada uno recibe (route, cfg, page) y devuelve Quote | None.
# Son implementaciones de referencia: los selectores cambian con frecuencia,
# por lo que deben revisarse antes de correr en producción.

def _scrape_latam(route, cfg, page) -> Optional[Quote]:
    url = (
        "https://www.latamairlines.com/pe/es/ofertas-vuelos"
        f"?origin={route['origin']}&destination={route['destination']}"
        f"&outbound={route['depart_date']}T00:00:00.000Z"
        f"&inbound={route.get('return_date','')}T00:00:00.000Z"
        "&adt=1&chd=0&inf=0&trip=RT&cabin=Economy&redemption=false&sort=RECOMMENDED"
    )
    page.goto(url, timeout=45000)
    page.wait_for_selector("[data-testid='itinerary']", timeout=30000)
    txt = page.locator("[data-testid='price-amount']").first.inner_text()
    return _build_quote(route, cfg, "LA", txt)


def _scrape_aa(route, cfg, page) -> Optional[Quote]:
    url = (
        "https://www.aa.com/booking/search"
        f"?originAirport={route['origin']}"
        f"&destinationAirport={route['destination']}"
        f"&departDate={route['depart_date']}"
        f"&returnDate={route.get('return_date','')}&tripType=roundTrip&adult=1"
    )
    page.goto(url, timeout=45000)
    page.wait_for_selector(".lowest-price-per-passenger", timeout=30000)
    txt = page.locator(".lowest-price-per-passenger").first.inner_text()
    return _build_quote(route, cfg, "AA", txt)


def _scrape_copa(route, cfg, page) -> Optional[Quote]:
    url = (
        "https://www.copaair.com/es-gs/"
        f"?fromCity={route['origin']}&toCity={route['destination']}"
        f"&departureDate={route['depart_date']}&returnDate={route.get('return_date','')}"
        "&adt=1&chd=0&inf=0&cabin=COACH"
    )
    page.goto(url, timeout=45000)
    page.wait_for_selector(".flight-fare", timeout=30000)
    txt = page.locator(".flight-fare .price").first.inner_text()
    return _build_quote(route, cfg, "CM", txt)


def _scrape_generic(code: str):
    """Plantilla para aerolíneas sin scraper específico implementado."""
    def _impl(route, cfg, page) -> Optional[Quote]:
        log.warning("Scraper live no implementado para %s, saltando", code)
        return None
    return _impl


AIRLINE_SCRAPERS: dict[str, Callable] = {
    "LA": _scrape_latam,
    "AA": _scrape_aa,
    "CM": _scrape_copa,
    "AV": _scrape_generic("AV"),
    "IB": _scrape_generic("IB"),
    "AF": _scrape_generic("AF"),
    "AM": _scrape_generic("AM"),
    "DL": _scrape_generic("DL"),
    "H2": _scrape_generic("H2"),
    "JA": _scrape_generic("JA"),
    "G3": _scrape_generic("G3"),
    "AD": _scrape_generic("AD"),
}


def _build_quote(route, cfg, code, price_txt: str) -> Optional[Quote]:
    price = _parse_price(price_txt)
    if price is None:
        return None
    return Quote(
        route_id=route["id"],
        origin=route["origin"],
        destination=route["destination"],
        depart_date=route["depart_date"],
        return_date=route.get("return_date"),
        airline_code=code,
        airline_name=cfg["airlines"][code]["name"],
        source="airline",
        price_usd=price,
        scraped_at=_now_iso(),
    )


def _parse_price(txt: str) -> Optional[float]:
    import re
    m = re.search(r"([0-9][0-9\.,]*)", txt.replace("\xa0", ""))
    if not m:
        return None
    raw = m.group(1).replace(".", "").replace(",", ".")
    try:
        return float(raw)
    except ValueError:
        return None


# ---------------------------------------------------------------------------
# API pública
# ---------------------------------------------------------------------------
def scrape_airline(airline_code: str, route: dict, cfg: dict) -> Optional[Quote]:
    if cfg["general"].get("use_sample_data", True):
        return _from_sample(airline_code, route, cfg)

    from playwright.sync_api import sync_playwright

    impl = AIRLINE_SCRAPERS.get(airline_code)
    if impl is None:
        log.warning("Sin scraper registrado para %s", airline_code)
        return None

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        ctx = browser.new_context(locale="es-PE")
        page = ctx.new_page()
        try:
            return impl(route, cfg, page)
        except Exception as exc:
            log.error("Fallo scraping %s / %s: %s", airline_code, route["id"], exc)
            return None
        finally:
            browser.close()
