"""Exporta los CSV que Power BI / Tableau consumen para el dashboard."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.core.models import Comparison, Quote


def export(
    comparisons: list[Comparison],
    edreams_quotes: list[Quote],
    airline_quotes: list[Quote],
    out_dir: str | Path,
) -> list[Path]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    df_cmp = pd.DataFrame([c.__dict__ for c in comparisons])
    df_ed = pd.DataFrame([q.to_dict() for q in edreams_quotes])
    df_al = pd.DataFrame([q.to_dict() for q in airline_quotes])

    paths = []
    for name, df in (("comparativa.csv", df_cmp), ("edreams.csv", df_ed), ("aerolineas.csv", df_al)):
        p = out_dir / name
        df.to_csv(p, index=False, encoding="utf-8-sig")
        paths.append(p)
    return paths
