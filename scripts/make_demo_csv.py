"""Genera data/demo_comparisons.csv a partir del dataset simulado."""

from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

import yaml
import pandas as pd

from src.comparator import compare
from src.demo_data import generate_demo_data


def main() -> None:
    cfg = yaml.safe_load((REPO / "config" / "routes.yaml").read_text(encoding="utf-8"))
    depart = date.today() + timedelta(days=cfg["search"]["offset_days"])
    return_ = depart + timedelta(days=cfg["search"]["trip_length_days"])

    ed, air = generate_demo_data(cfg["routes"], depart, return_)
    comps = compare(ed, air, threshold_usd=cfg["price_diff_threshold_usd"])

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
    out = REPO / "data" / "demo_comparisons.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)
    print(f"OK: {out} ({len(df)} filas)")


if __name__ == "__main__":
    main()
