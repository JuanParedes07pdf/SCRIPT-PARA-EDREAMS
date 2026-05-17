"""Exporta un Dashboard BI estático en HTML (Plotly) a partir de las comparaciones.

Pensado para entregar como artefacto: se abre con doble click en cualquier
navegador, sin necesidad de levantar Streamlit.
"""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from .models import PriceComparison


def _to_df(comps: Iterable[PriceComparison]) -> pd.DataFrame:
    rows = [c.model_dump() for c in comps]
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df["ruta"] = df["origin"] + " → " + df["destination"]
    df = df.rename(columns={
        "carrier_name": "aerolinea",
        "edreams_price_usd": "precio_edreams_usd",
        "airline_price_usd": "precio_aerolinea_usd",
        "diff_usd": "diferencia_usd",
        "diff_pct": "diferencia_pct",
        "matches_threshold": "cumple_umbral",
    })
    return df


def _kpi_card(label: str, value: str, color: str) -> str:
    return (
        f'<div class="kpi" style="border-left:6px solid {color}">'
        f'<div class="kpi-label">{label}</div>'
        f'<div class="kpi-value">{value}</div>'
        f"</div>"
    )


def export_html_dashboard(
    comparisons: list[PriceComparison],
    output_path: str | Path,
    *,
    threshold_usd: float = 30.0,
) -> Path:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    df = _to_df(comparisons)
    if df.empty:
        output_path.write_text(
            "<html><body><h2>Sin datos de comparación.</h2></body></html>",
            encoding="utf-8",
        )
        return output_path

    total = len(df)
    relevantes = int(df["cumple_umbral"].sum())
    dif_prom = float(df["diferencia_usd"].mean())
    dif_max = float(df["diferencia_usd"].max())
    dif_min = float(df["diferencia_usd"].min())
    ahorro_edreams = float(df.loc[df["diferencia_usd"] < 0, "diferencia_usd"].sum())
    sobrecosto_edreams = float(df.loc[df["diferencia_usd"] > 0, "diferencia_usd"].sum())

    # ----- Chart 1: Δ por vuelo (horizontal bar) -----
    df_sorted = df.sort_values("diferencia_usd")
    labels = df_sorted["ruta"] + " · " + df_sorted["aerolinea"]
    fig1 = px.bar(
        df_sorted,
        x="diferencia_usd",
        y=labels,
        orientation="h",
        color="diferencia_usd",
        color_continuous_scale="RdYlGn_r",
        labels={"diferencia_usd": "Δ USD (eDreams − Aerolínea)", "y": ""},
        title="Δ USD por vuelo",
    )
    fig1.add_vline(x=threshold_usd, line_dash="dash", line_color="red",
                   annotation_text=f"+{threshold_usd:.0f}", annotation_position="top")
    fig1.add_vline(x=-threshold_usd, line_dash="dash", line_color="green",
                   annotation_text=f"-{threshold_usd:.0f}", annotation_position="top")
    fig1.update_layout(height=max(420, 26 * len(df)), margin=dict(l=10, r=10, t=50, b=10))

    # ----- Chart 2: scatter eDreams vs Aerolínea -----
    lim = max(df["precio_edreams_usd"].max(), df["precio_aerolinea_usd"].max()) * 1.05
    fig2 = px.scatter(
        df,
        x="precio_aerolinea_usd",
        y="precio_edreams_usd",
        color="aerolinea",
        hover_data=["ruta"],
        title="Precio eDreams vs Precio Aerolínea (USD)",
    )
    fig2.add_shape(type="line", x0=0, y0=0, x1=lim, y1=lim,
                   line=dict(dash="dash", color="gray"))
    fig2.update_layout(height=460, margin=dict(l=10, r=10, t=50, b=10))

    # ----- Chart 3: Δ promedio por aerolínea -----
    by_air = (
        df.groupby("aerolinea", as_index=False)
        .agg(dif_promedio=("diferencia_usd", "mean"),
             vuelos=("diferencia_usd", "count"))
        .sort_values("dif_promedio", ascending=False)
    )
    fig3 = px.bar(
        by_air, x="aerolinea", y="dif_promedio",
        color="dif_promedio", color_continuous_scale="RdYlGn_r",
        text="vuelos", title="Δ promedio por aerolínea (USD)",
    )
    fig3.update_layout(height=400, margin=dict(l=10, r=10, t=50, b=10))

    # ----- Chart 4: Δ promedio por ruta -----
    by_ruta = (
        df.groupby("ruta", as_index=False)
        .agg(dif_promedio=("diferencia_usd", "mean"),
             vuelos=("diferencia_usd", "count"),
             relevantes=("cumple_umbral", "sum"))
        .sort_values("dif_promedio", ascending=False)
    )
    fig4 = px.bar(
        by_ruta, x="ruta", y="dif_promedio",
        color="dif_promedio", color_continuous_scale="RdYlGn_r",
        text="relevantes", title="Δ promedio por ruta (USD)",
    )
    fig4.update_layout(height=400, margin=dict(l=10, r=10, t=50, b=10))

    # ----- Tabla detallada -----
    df_table = df.sort_values("diferencia_usd", key=lambda s: s.abs(), ascending=False).copy()
    df_table["precio_edreams_usd"] = df_table["precio_edreams_usd"].map(lambda v: f"{v:,.2f}")
    df_table["precio_aerolinea_usd"] = df_table["precio_aerolinea_usd"].map(lambda v: f"{v:,.2f}")
    df_table["diferencia_usd"] = df_table["diferencia_usd"].map(lambda v: f"{v:+,.2f}")
    df_table["diferencia_pct"] = df_table["diferencia_pct"].map(lambda v: f"{v:+.2f}%")
    cols = ["ruta", "aerolinea", "precio_edreams_usd", "precio_aerolinea_usd",
            "diferencia_usd", "diferencia_pct", "cumple_umbral"]
    table_html = df_table[cols].to_html(index=False, classes="data", border=0,
                                        table_id="tabla-comparativa")

    # ----- Render -----
    plot_kwargs = dict(include_plotlyjs="cdn", full_html=False)
    blocks = [
        fig1.to_html(**plot_kwargs),
        fig2.to_html(**plot_kwargs),
        fig3.to_html(**plot_kwargs),
        fig4.to_html(**plot_kwargs),
    ]

    kpis_html = "".join([
        _kpi_card("Vuelos comparados", f"{total}", "#1F4E78"),
        _kpi_card(f"Diferencias ≥ USD {threshold_usd:.0f}", f"{relevantes}", "#C00000"),
        _kpi_card("Δ promedio (USD)", f"{dif_prom:+,.2f}", "#1F4E78"),
        _kpi_card("Δ máxima (USD)", f"{dif_max:+,.2f}", "#9C0006"),
        _kpi_card("Δ mínima (USD)", f"{dif_min:+,.2f}", "#006100"),
        _kpi_card("Σ sobrecosto eDreams (USD)", f"{sobrecosto_edreams:+,.2f}", "#9C0006"),
        _kpi_card("Σ ahorro eDreams (USD)", f"{ahorro_edreams:+,.2f}", "#006100"),
    ])

    html = f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8" />
<title>Dashboard BI — eDreams.pe vs Aerolíneas</title>
<style>
  body {{ font-family: -apple-system, Segoe UI, Roboto, Arial, sans-serif;
          margin: 0; background: #f4f6fa; color: #1a1a1a; }}
  header {{ background: linear-gradient(90deg,#1F4E78,#2E75B6); color: white;
            padding: 18px 28px; }}
  header h1 {{ margin: 0; font-size: 22px; }}
  header p {{ margin: 4px 0 0; font-size: 13px; opacity: 0.9; }}
  .container {{ max-width: 1280px; margin: 0 auto; padding: 18px; }}
  .kpis {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px,1fr));
           gap: 12px; margin-bottom: 18px; }}
  .kpi {{ background: white; padding: 14px 16px; border-radius: 6px;
          box-shadow: 0 1px 3px rgba(0,0,0,0.06); }}
  .kpi-label {{ font-size: 12px; color: #555; text-transform: uppercase;
                letter-spacing: 0.04em; }}
  .kpi-value {{ font-size: 22px; font-weight: 700; margin-top: 4px; }}
  .row {{ display: grid; grid-template-columns: 1fr 1fr; gap: 12px;
          margin-bottom: 12px; }}
  .card {{ background: white; border-radius: 6px; padding: 8px;
           box-shadow: 0 1px 3px rgba(0,0,0,0.06); }}
  .full {{ grid-column: 1 / -1; }}
  h2 {{ margin: 8px 0 12px; font-size: 16px; color: #1F4E78; }}
  table.data {{ border-collapse: collapse; width: 100%; font-size: 13px; }}
  table.data th {{ background: #1F4E78; color: white; text-align: left;
                   padding: 8px; }}
  table.data td {{ padding: 6px 8px; border-bottom: 1px solid #eee; }}
  table.data tr:hover td {{ background: #f7faff; }}
  footer {{ text-align: center; font-size: 12px; color: #777; padding: 16px; }}
</style>
</head>
<body>
<header>
  <h1>eDreams.pe vs Webs Oficiales de Aerolíneas — Comparador BI</h1>
  <p>Vuelos internacionales desde Perú · umbral relevante: <b>USD {threshold_usd:.0f}</b></p>
</header>
<div class="container">
  <div class="kpis">{kpis_html}</div>

  <div class="row">
    <div class="card full"><h2>Δ USD por vuelo</h2>{blocks[0]}</div>
  </div>
  <div class="row">
    <div class="card"><h2>eDreams vs Aerolínea</h2>{blocks[1]}</div>
    <div class="card"><h2>Δ promedio por aerolínea</h2>{blocks[2]}</div>
  </div>
  <div class="row">
    <div class="card full"><h2>Δ promedio por ruta</h2>{blocks[3]}</div>
  </div>
  <div class="row">
    <div class="card full">
      <h2>Detalle de comparaciones (ordenado por |Δ| descendente)</h2>
      {table_html}
    </div>
  </div>
</div>
<footer>Generado con pipeline edreams-compare · datos en USD.</footer>
</body>
</html>
"""
    output_path.write_text(html, encoding="utf-8")
    return output_path
