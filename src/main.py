"""
Orquestador: configura scrapers, lanza la extracción por ruta, compara
y exporta a Excel + CSV (para el dashboard Streamlit / Power BI).

Uso:
    python -m src.main
    python -m src.main --live        # deshabilita use_sample_data
"""
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from src.core.comparator import build_comparisons
from src.core.config import load_config
from src.core.models import Quote
from src.exporters import excel_exporter, powerbi_exporter
from src.scrapers.airline_scraper import scrape_airline
from src.scrapers.edreams_scraper import scrape_edreams

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s | %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("edreams-compare")


def run(live: bool = False) -> None:
    cfg = load_config()
    if live:
        cfg["general"]["use_sample_data"] = False

    threshold = float(cfg["general"]["diff_threshold_usd"])
    all_ed: list[Quote] = []
    all_al: list[Quote] = []

    for route in cfg["routes"]:
        log.info("Ruta %s (%s → %s, %s)", route["id"], route["origin"],
                 route["destination"], route["depart_date"])

        ed = scrape_edreams(route, cfg)
        log.info("  eDreams: %d cotizaciones", len(ed))
        all_ed.extend(ed)

        for code in route["airlines"]:
            q = scrape_airline(code, route, cfg)
            if q is not None:
                log.info("  %s (%s): USD %.2f", code, q.airline_name, q.price_usd)
                all_al.append(q)
            else:
                log.warning("  %s: sin datos", code)

    log.info("Cotizaciones: eDreams=%d, aerolíneas=%d", len(all_ed), len(all_al))

    comparisons = build_comparisons(all_ed, all_al, threshold)
    log.info("Comparaciones: %d (marcadas=%d, umbral=%.2f USD)",
             len(comparisons),
             sum(1 for c in comparisons if c.flagged),
             threshold)

    xlsx = excel_exporter.export(
        comparisons, all_ed, all_al,
        out_path=Path("output/comparativa_edreams.xlsx"),
        threshold_usd=threshold,
    )
    log.info("Excel ⇒ %s", xlsx)

    csvs = powerbi_exporter.export(comparisons, all_ed, all_al, out_dir=Path("output"))
    for p in csvs:
        log.info("CSV   ⇒ %s", p)

    print("\nListo. Ejecuta `streamlit run dashboard/app.py` para abrir el dashboard.")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Comparador eDreams vs aerolíneas")
    parser.add_argument("--live", action="store_true",
                        help="Fuerza scraping real (requiere Playwright + red).")
    args = parser.parse_args(argv)
    run(live=args.live)
    return 0


if __name__ == "__main__":
    sys.exit(main())
