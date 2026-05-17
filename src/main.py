"""Orquestador principal.

Uso:
    python -m src.main                 # scraping real + fallback demo si falla
    python -m src.main --demo          # solo dataset demo (rápido, sin red)
    python -m src.main --config otra.yaml
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import random
from datetime import date, timedelta
from pathlib import Path
from typing import List

import pandas as pd
import yaml
from rich.console import Console
from rich.table import Table

from .airline_scraper import scrape_airline
from .comparator import compare
from .demo_data import generate_demo_data
from .edreams_scraper import scrape_edreams
from .excel_exporter import export_to_excel
from .html_dashboard import export_html_dashboard
from .models import FlightOffer, PriceComparison

log = logging.getLogger("edreams-compare")
console = Console()

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = REPO_ROOT / "config" / "routes.yaml"
OUTPUT_DIR = REPO_ROOT / "output"
DATA_DIR = REPO_ROOT / "data"


def _load_config(path: Path) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


async def _scrape_route(route: dict, depart: date, return_: date, cfg: dict) -> tuple[
    list[FlightOffer], list[FlightOffer]
]:
    scraper_cfg = cfg["scraper"]
    ed_offers = await scrape_edreams(
        route["origin"], route["destination"], depart, return_,
        headless=scraper_cfg["headless"],
        timeout_ms=scraper_cfg["timeout_ms"],
    )
    air_offers: list[FlightOffer] = []
    for carrier in route["carriers"]:
        await asyncio.sleep(random.uniform(
            scraper_cfg["min_delay_s"], scraper_cfg["max_delay_s"]
        ))
        try:
            offer = await scrape_airline(
                carrier, route["origin"], route["destination"], depart, return_,
                headless=scraper_cfg["headless"],
                timeout_ms=scraper_cfg["timeout_ms"],
            )
        except Exception as exc:
            log.warning("Fallo scraping %s: %s", carrier, exc)
            offer = None
        if offer is not None:
            air_offers.append(offer)
    return ed_offers, air_offers


async def run_real(cfg: dict, depart: date, return_: date) -> tuple[
    list[FlightOffer], list[FlightOffer]
]:
    all_ed: list[FlightOffer] = []
    all_air: list[FlightOffer] = []
    for route in cfg["routes"]:
        console.log(f"[bold cyan]Ruta[/] {route['origin']} → {route['destination']}")
        ed, air = await _scrape_route(route, depart, return_, cfg)
        all_ed.extend(ed)
        all_air.extend(air)
    return all_ed, all_air


def _print_summary(comps: List[PriceComparison], threshold: float) -> None:
    table = Table(title=f"Comparativa eDreams vs Aerolíneas (umbral USD {threshold:.0f})")
    for col in ("Ruta", "Aerolínea", "eDreams", "Aerolínea", "Δ USD", "Δ %", "Relevante"):
        table.add_column(col)
    for c in comps[:25]:
        table.add_row(
            f"{c.origin}→{c.destination}",
            c.carrier_name,
            f"{c.edreams_price_usd:,.2f}",
            f"{c.airline_price_usd:,.2f}",
            f"{c.diff_usd:+,.2f}",
            f"{c.diff_pct:+.2f}%",
            "✅" if c.matches_threshold else "—",
        )
    console.print(table)


def _save_csv(comps: list[PriceComparison], path: Path) -> None:
    if not comps:
        return
    rows = [c.model_dump() for c in comps]
    df = pd.DataFrame(rows)
    df["ruta"] = df["origin"] + " → " + df["destination"]
    df = df.rename(columns={
        "carrier_name": "aerolinea",
        "depart_date": "fecha_ida",
        "return_date": "fecha_vuelta",
        "edreams_price_usd": "precio_edreams_usd",
        "airline_price_usd": "precio_aerolinea_usd",
        "diff_usd": "diferencia_usd",
        "diff_pct": "diferencia_pct",
        "matches_threshold": "cumple_umbral",
        "observed_at": "observado_en",
    })
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Comparador eDreams.pe vs webs oficiales")
    p.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    p.add_argument("--demo", action="store_true", help="Usa solo datos demo (sin scraping)")
    p.add_argument("--out-excel", type=Path, default=OUTPUT_DIR / "comparativa_edreams.xlsx")
    p.add_argument("--out-csv", type=Path, default=OUTPUT_DIR / "comparisons.csv")
    p.add_argument("--out-html", type=Path, default=OUTPUT_DIR / "dashboard.html")
    p.add_argument("--verbose", action="store_true")
    return p.parse_args()


def main() -> None:
    args = parse_args()
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    cfg = _load_config(args.config)
    threshold = float(cfg.get("price_diff_threshold_usd", 30))

    depart = date.today() + timedelta(days=cfg["search"]["offset_days"])
    return_ = depart + timedelta(days=cfg["search"]["trip_length_days"])
    console.log(f"Ventana de búsqueda: {depart} → {return_} · umbral USD {threshold:.0f}")

    if args.demo:
        console.log("[yellow]Modo DEMO activo[/]. Usando dataset simulado.")
        ed, air = generate_demo_data(cfg["routes"], depart, return_)
    else:
        try:
            ed, air = asyncio.run(run_real(cfg, depart, return_))
        except Exception as exc:
            log.error("Scraping real falló: %s", exc)
            ed, air = [], []

        if (not ed or not air) and cfg["scraper"].get("fallback_to_demo", True):
            console.log(
                "[yellow]El scraping real no devolvió datos suficientes. "
                "Activando fallback DEMO para poder generar el reporte.[/]"
            )
            ed, air = generate_demo_data(cfg["routes"], depart, return_)

    comps = compare(ed, air, threshold_usd=threshold)

    _print_summary(comps, threshold)
    _save_csv(comps, args.out_csv)
    export_to_excel(comps, ed, air, args.out_excel, threshold_usd=threshold)
    export_html_dashboard(comps, args.out_html, threshold_usd=threshold)

    console.print(f"\n[green]Excel:[/] {args.out_excel}")
    console.print(f"[green]CSV para dashboard:[/] {args.out_csv}")
    console.print(f"[green]Dashboard HTML estático:[/] {args.out_html}")
    console.print("[bold]Dashboard interactivo:[/] streamlit run dashboard.py")


if __name__ == "__main__":
    main()
