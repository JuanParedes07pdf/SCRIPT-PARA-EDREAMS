"""Exporta resultados a un Excel multi-hoja con formato condicional."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

import pandas as pd

from .models import FlightOffer, PriceComparison


def _comparisons_df(comps: Iterable[PriceComparison]) -> pd.DataFrame:
    rows = [c.model_dump() for c in comps]
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df["ruta"] = df["origin"] + " → " + df["destination"]
    df = df.rename(
        columns={
            "carrier_name": "aerolinea",
            "depart_date": "fecha_ida",
            "return_date": "fecha_vuelta",
            "edreams_price_usd": "precio_edreams_usd",
            "airline_price_usd": "precio_aerolinea_usd",
            "diff_usd": "diferencia_usd",
            "diff_pct": "diferencia_pct",
            "matches_threshold": "cumple_umbral",
            "observed_at": "observado_en",
        }
    )
    cols = [
        "ruta", "aerolinea", "fecha_ida", "fecha_vuelta",
        "precio_edreams_usd", "precio_aerolinea_usd",
        "diferencia_usd", "diferencia_pct", "cumple_umbral",
        "edreams_url", "airline_url", "observado_en",
    ]
    return df[[c for c in cols if c in df.columns]]


def _offers_df(offers: Iterable[FlightOffer]) -> pd.DataFrame:
    rows = [o.model_dump() for o in offers]
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df["ruta"] = df["origin"] + " → " + df["destination"]
    return df


def export_to_excel(
    comparisons: list[PriceComparison],
    edreams_offers: list[FlightOffer],
    airline_offers: list[FlightOffer],
    output_path: str | Path,
    *,
    threshold_usd: float = 30.0,
) -> Path:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    df_comp = _comparisons_df(comparisons)
    df_ed = _offers_df(edreams_offers)
    df_air = _offers_df(airline_offers)

    # Resumen por ruta
    if not df_comp.empty:
        df_summary = (
            df_comp.groupby("ruta")
            .agg(
                vuelos_comparados=("aerolinea", "count"),
                dif_promedio_usd=("diferencia_usd", "mean"),
                dif_max_usd=("diferencia_usd", "max"),
                dif_min_usd=("diferencia_usd", "min"),
                casos_sobre_umbral=("cumple_umbral", "sum"),
            )
            .round(2)
            .reset_index()
            .sort_values("dif_promedio_usd", ascending=False)
        )
    else:
        df_summary = pd.DataFrame()

    with pd.ExcelWriter(output_path, engine="xlsxwriter") as writer:
        wb = writer.book

        # Formatos
        fmt_header = wb.add_format({
            "bold": True, "bg_color": "#1F4E78", "font_color": "white",
            "align": "center", "valign": "vcenter", "border": 1,
        })
        fmt_money = wb.add_format({"num_format": '"USD" #,##0.00'})
        fmt_pct = wb.add_format({"num_format": '0.00"%"'})
        fmt_date = wb.add_format({"num_format": "yyyy-mm-dd"})
        fmt_good = wb.add_format({"bg_color": "#C6EFCE", "font_color": "#006100"})
        fmt_bad = wb.add_format({"bg_color": "#FFC7CE", "font_color": "#9C0006"})

        # Hoja "Comparativa"
        df_comp.to_excel(writer, sheet_name="Comparativa", index=False)
        ws = writer.sheets["Comparativa"]
        for i, col in enumerate(df_comp.columns):
            ws.write(0, i, col, fmt_header)
            ws.set_column(i, i, max(14, min(40, int(df_comp[col].astype(str).map(len).max() if len(df_comp) else 14) + 2)))
        if not df_comp.empty:
            # Formato condicional sobre diferencia_usd
            idx_diff = list(df_comp.columns).index("diferencia_usd")
            idx_match = list(df_comp.columns).index("cumple_umbral")
            last_row = len(df_comp)
            ws.conditional_format(1, idx_diff, last_row, idx_diff, {
                "type": "cell", "criteria": ">=", "value": threshold_usd, "format": fmt_bad,
            })
            ws.conditional_format(1, idx_diff, last_row, idx_diff, {
                "type": "cell", "criteria": "<=", "value": -threshold_usd, "format": fmt_good,
            })
            ws.conditional_format(1, idx_match, last_row, idx_match, {
                "type": "cell", "criteria": "==", "value": True, "format": fmt_bad,
            })
            ws.set_column(idx_diff, idx_diff, 18, fmt_money)
            idx_pct = list(df_comp.columns).index("diferencia_pct")
            ws.set_column(idx_pct, idx_pct, 14, fmt_pct)
            for col in ("precio_edreams_usd", "precio_aerolinea_usd"):
                if col in df_comp.columns:
                    k = list(df_comp.columns).index(col)
                    ws.set_column(k, k, 18, fmt_money)
            for col in ("fecha_ida", "fecha_vuelta"):
                if col in df_comp.columns:
                    k = list(df_comp.columns).index(col)
                    ws.set_column(k, k, 14, fmt_date)
            ws.freeze_panes(1, 0)
            ws.autofilter(0, 0, last_row, len(df_comp.columns) - 1)

        # Hoja "Resumen por ruta"
        if not df_summary.empty:
            df_summary.to_excel(writer, sheet_name="Resumen", index=False)
            wss = writer.sheets["Resumen"]
            for i, col in enumerate(df_summary.columns):
                wss.write(0, i, col, fmt_header)
                wss.set_column(i, i, 22)
            wss.freeze_panes(1, 0)

        # Hoja "Dashboard" con gráficos nativos de Excel
        if not df_comp.empty:
            df_dash = df_comp.assign(
                vuelo=df_comp["ruta"] + " · " + df_comp["aerolinea"]
            )[["vuelo", "precio_edreams_usd", "precio_aerolinea_usd",
               "diferencia_usd", "cumple_umbral"]].sort_values(
                "diferencia_usd", key=lambda s: s.abs(), ascending=False
            ).reset_index(drop=True)
            df_dash.to_excel(writer, sheet_name="Dashboard", index=False, startrow=20)
            wsd = writer.sheets["Dashboard"]
            wsd.write("A1", "Dashboard de comparación eDreams vs aerolíneas",
                      wb.add_format({"bold": True, "font_size": 14}))
            wsd.write("A2", f"Umbral relevante: USD {threshold_usd:.0f}")
            wsd.write("A3", f"Vuelos comparados: {len(df_dash)} · "
                            f"Casos sobre umbral: {int(df_dash['cumple_umbral'].sum())}")
            for i, col in enumerate(df_dash.columns):
                wsd.write(20, i, col, fmt_header)
                wsd.set_column(i, i, 26 if i == 0 else 18)

            n = len(df_dash)
            data_first = 22  # 1-based: encabezado en fila 21 → datos desde 22
            data_last = 21 + n

            chart_diff = wb.add_chart({"type": "bar"})
            chart_diff.add_series({
                "name": "Δ USD (eDreams − Aerolínea)",
                "categories": ["Dashboard", data_first - 1, 0, data_last - 1, 0],
                "values":     ["Dashboard", data_first - 1, 3, data_last - 1, 3],
                "data_labels": {"value": True, "num_format": '"USD" #,##0'},
                "fill": {"color": "#C0504D"},
            })
            chart_diff.set_title({"name": "Diferencia USD por vuelo"})
            chart_diff.set_x_axis({"name": "Δ USD (negativo = eDreams más barato)"})
            chart_diff.set_y_axis({"name": "Vuelo"})
            chart_diff.set_legend({"none": True})
            chart_diff.set_size({"width": 720, "height": max(360, 22 * n + 60)})
            wsd.insert_chart("G1", chart_diff)

            chart_cmp = wb.add_chart({"type": "column"})
            chart_cmp.add_series({
                "name": "eDreams",
                "categories": ["Dashboard", data_first - 1, 0, data_last - 1, 0],
                "values":     ["Dashboard", data_first - 1, 1, data_last - 1, 1],
                "fill": {"color": "#1F4E78"},
            })
            chart_cmp.add_series({
                "name": "Aerolínea oficial",
                "categories": ["Dashboard", data_first - 1, 0, data_last - 1, 0],
                "values":     ["Dashboard", data_first - 1, 2, data_last - 1, 2],
                "fill": {"color": "#2E9E5F"},
            })
            chart_cmp.set_title({"name": "Precio eDreams vs precio aerolínea (USD)"})
            chart_cmp.set_y_axis({"name": "USD"})
            chart_cmp.set_size({"width": 720, "height": 380})
            wsd.insert_chart("G22", chart_cmp)

        # Hojas con data cruda
        if not df_ed.empty:
            df_ed.to_excel(writer, sheet_name="eDreams (raw)", index=False)
        if not df_air.empty:
            df_air.to_excel(writer, sheet_name="Aerolíneas (raw)", index=False)

    return output_path
