"""Exporta el resultado del comparador a un Excel con formato condicional."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.core.models import Comparison, Quote


def export(
    comparisons: list[Comparison],
    edreams_quotes: list[Quote],
    airline_quotes: list[Quote],
    out_path: str | Path,
    threshold_usd: float,
) -> Path:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    df_cmp = pd.DataFrame([c.__dict__ for c in comparisons])
    df_ed = pd.DataFrame([q.to_dict() for q in edreams_quotes])
    df_al = pd.DataFrame([q.to_dict() for q in airline_quotes])
    df_flag = df_cmp[df_cmp["flagged"]].copy() if not df_cmp.empty else df_cmp

    summary = _summary(df_cmp, threshold_usd)

    with pd.ExcelWriter(out_path, engine="xlsxwriter") as writer:
        summary.to_excel(writer, sheet_name="Resumen", index=False)
        df_cmp.to_excel(writer, sheet_name="Comparativa", index=False)
        df_flag.to_excel(writer, sheet_name="Diferencias >= umbral", index=False)
        df_ed.to_excel(writer, sheet_name="eDreams (raw)", index=False)
        df_al.to_excel(writer, sheet_name="Aerolineas (raw)", index=False)

        _format_workbook(writer, df_cmp, threshold_usd)

    return out_path


def _summary(df: pd.DataFrame, threshold: float) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(
            [{"metric": "rows", "value": 0}, {"metric": "threshold_usd", "value": threshold}]
        )
    total = len(df)
    flagged = int(df["flagged"].sum())
    avg_diff = round(df["diff_usd"].mean(), 2)
    max_diff = round(df["diff_usd"].max(), 2)
    min_diff = round(df["diff_usd"].min(), 2)
    cheaper_edreams = int((df["cheaper_on"] == "edreams").sum())
    cheaper_airline = int((df["cheaper_on"] == "airline").sum())
    return pd.DataFrame(
        [
            {"métrica": "Filas comparadas",      "valor": total},
            {"métrica": "Umbral USD",            "valor": threshold},
            {"métrica": "Diferencias marcadas",  "valor": flagged},
            {"métrica": "Diff medio (USD)",      "valor": avg_diff},
            {"métrica": "Diff máx (USD)",        "valor": max_diff},
            {"métrica": "Diff mín (USD)",        "valor": min_diff},
            {"métrica": "eDreams más barato",    "valor": cheaper_edreams},
            {"métrica": "Aerolínea más barata",  "valor": cheaper_airline},
        ]
    )


def _format_workbook(writer, df_cmp: pd.DataFrame, threshold: float) -> None:
    wb = writer.book
    money = wb.add_format({"num_format": "$#,##0.00"})
    pct = wb.add_format({"num_format": "0.00%"})
    header = wb.add_format({"bold": True, "bg_color": "#0F172A", "font_color": "white"})
    good = wb.add_format({"bg_color": "#DCFCE7"})
    bad = wb.add_format({"bg_color": "#FEE2E2"})

    for sheet in ("Comparativa", "Diferencias >= umbral"):
        if sheet not in writer.sheets:
            continue
        ws = writer.sheets[sheet]
        ws.set_column("A:Z", 18)
        ws.freeze_panes(1, 0)
        # Encabezado
        for col_idx, col in enumerate(df_cmp.columns):
            ws.write(0, col_idx, col, header)
        # Formato numérico
        if not df_cmp.empty:
            for col_name, fmt in (
                ("edreams_price_usd", money),
                ("airline_price_usd", money),
                ("diff_usd", money),
            ):
                if col_name in df_cmp.columns:
                    idx = df_cmp.columns.get_loc(col_name)
                    ws.set_column(idx, idx, 18, fmt)
            if "diff_pct" in df_cmp.columns:
                idx = df_cmp.columns.get_loc("diff_pct")
                ws.set_column(idx, idx, 12)

            # Formato condicional sobre diff_usd
            if "diff_usd" in df_cmp.columns:
                diff_col = df_cmp.columns.get_loc("diff_usd")
                last_row = len(df_cmp) + 1
                ws.conditional_format(
                    1, diff_col, last_row, diff_col,
                    {"type": "cell", "criteria": ">=", "value": threshold, "format": good},
                )
                ws.conditional_format(
                    1, diff_col, last_row, diff_col,
                    {"type": "cell", "criteria": "<=", "value": -threshold, "format": bad},
                )
