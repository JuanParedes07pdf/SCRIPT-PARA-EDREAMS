"""Genera un Dashboard BI estático en HTML (sin servidor) a partir del CSV
de comparaciones eDreams vs aerolíneas.

Uso:
    python scripts/build_static_dashboard.py \
        --csv output/comparisons.csv \
        --out output/dashboard.html \
        --threshold 30
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

REPO_ROOT = Path(__file__).resolve().parents[1]


def _kpi_card(label: str, value: str, color: str = "#1F4E78") -> str:
    return (
        f'<div class="kpi">'
        f'<div class="kpi-label">{label}</div>'
        f'<div class="kpi-value" style="color:{color}">{value}</div>'
        f"</div>"
    )


def build(csv_path: Path, out_path: Path, threshold: float) -> Path:
    df = pd.read_csv(csv_path)
    df["abs_dif"] = df["diferencia_usd"].abs()
    df["cumple_umbral"] = df["abs_dif"] >= threshold
    df = df.sort_values("diferencia_usd")

    total = len(df)
    relevantes = int(df["cumple_umbral"].sum())
    dif_prom = float(df["diferencia_usd"].mean())
    dif_max = float(df["diferencia_usd"].max())
    dif_min = float(df["diferencia_usd"].min())
    abs_prom = float(df["abs_dif"].mean())

    # ----------------- gráfico 1: barras Δ por vuelo -----------------
    df["etiqueta"] = df["ruta"] + " · " + df["aerolinea"]
    fig_bars = px.bar(
        df,
        x="diferencia_usd",
        y="etiqueta",
        orientation="h",
        color="diferencia_usd",
        color_continuous_scale="RdYlGn_r",
        labels={"diferencia_usd": "Δ USD (eDreams − Aerolínea)", "etiqueta": ""},
        title="Δ USD por vuelo (eDreams − web oficial de la aerolínea)",
    )
    fig_bars.add_vline(x=threshold, line_dash="dash", line_color="red",
                       annotation_text=f"+{threshold:.0f}", annotation_position="top")
    fig_bars.add_vline(x=-threshold, line_dash="dash", line_color="green",
                       annotation_text=f"-{threshold:.0f}", annotation_position="bottom")
    fig_bars.update_layout(
        height=max(420, 26 * len(df)),
        margin=dict(l=10, r=10, t=60, b=10),
        coloraxis_showscale=False,
    )

    # ----------------- gráfico 2: scatter eDreams vs aerolínea -----------------
    fig_sc = px.scatter(
        df,
        x="precio_aerolinea_usd",
        y="precio_edreams_usd",
        color="aerolinea",
        hover_data=["ruta", "diferencia_usd"],
        title="Precio eDreams vs precio web oficial",
        labels={
            "precio_aerolinea_usd": "Precio web oficial (USD)",
            "precio_edreams_usd": "Precio eDreams (USD)",
        },
    )
    lim = max(df["precio_edreams_usd"].max(), df["precio_aerolinea_usd"].max()) * 1.05
    fig_sc.add_shape(type="line", x0=0, y0=0, x1=lim, y1=lim,
                     line=dict(dash="dash", color="gray"))
    fig_sc.update_layout(height=480, margin=dict(l=10, r=10, t=60, b=10))

    # ----------------- gráfico 3: Δ promedio por aerolínea -----------------
    by_air = (
        df.groupby("aerolinea", as_index=False)
        .agg(dif_promedio=("diferencia_usd", "mean"),
             vuelos=("diferencia_usd", "count"))
        .sort_values("dif_promedio", ascending=False)
    )
    fig_air = px.bar(
        by_air,
        x="aerolinea",
        y="dif_promedio",
        color="dif_promedio",
        color_continuous_scale="RdYlGn_r",
        text="vuelos",
        title="Δ promedio por aerolínea (USD)",
        labels={"dif_promedio": "Δ promedio USD", "aerolinea": ""},
    )
    fig_air.update_layout(
        height=420, margin=dict(l=10, r=10, t=60, b=10),
        coloraxis_showscale=False,
    )

    # ----------------- gráfico 4: Δ promedio por ruta -----------------
    by_route = (
        df.groupby("ruta", as_index=False)
        .agg(dif_promedio=("diferencia_usd", "mean"),
             casos_relevantes=("cumple_umbral", "sum"),
             vuelos=("diferencia_usd", "count"))
        .sort_values("dif_promedio", ascending=False)
    )
    fig_route = px.bar(
        by_route,
        x="ruta",
        y="dif_promedio",
        color="dif_promedio",
        color_continuous_scale="RdYlGn_r",
        text="casos_relevantes",
        title="Δ promedio por ruta (USD) — etiqueta = casos sobre umbral",
        labels={"dif_promedio": "Δ promedio USD", "ruta": ""},
    )
    fig_route.update_layout(
        height=420, margin=dict(l=10, r=10, t=60, b=10),
        coloraxis_showscale=False,
    )

    # ----------------- tabla detallada -----------------
    tbl = df.sort_values("abs_dif", ascending=False)[
        [
            "ruta", "aerolinea", "fecha_ida", "fecha_vuelta",
            "precio_edreams_usd", "precio_aerolinea_usd",
            "diferencia_usd", "diferencia_pct", "cumple_umbral",
        ]
    ].copy()
    tbl["precio_edreams_usd"] = tbl["precio_edreams_usd"].map(lambda x: f"USD {x:,.2f}")
    tbl["precio_aerolinea_usd"] = tbl["precio_aerolinea_usd"].map(lambda x: f"USD {x:,.2f}")
    tbl["diferencia_usd"] = tbl["diferencia_usd"].map(lambda x: f"{x:+,.2f}")
    tbl["diferencia_pct"] = tbl["diferencia_pct"].map(lambda x: f"{x:+.2f}%")
    tbl["cumple_umbral"] = tbl["cumple_umbral"].map(lambda b: "Si" if b else "—")

    fig_tbl = go.Figure(data=[go.Table(
        header=dict(
            values=[
                "Ruta", "Aerolínea", "Ida", "Vuelta",
                "eDreams", "Web oficial",
                "Δ USD", "Δ %", "≥ Umbral",
            ],
            fill_color="#1F4E78", font=dict(color="white", size=12),
            align="left",
        ),
        cells=dict(
            values=[tbl[c] for c in tbl.columns],
            align="left",
            fill_color=[[
                "#FFE5E5" if c == "Si" else "white" for c in tbl["cumple_umbral"]
            ]],
            font=dict(size=11),
            height=24,
        ),
    )])
    fig_tbl.update_layout(
        height=min(900, 60 + 26 * (len(tbl) + 1)),
        margin=dict(l=10, r=10, t=10, b=10),
    )

    # ----------------- HTML wrapper -----------------
    plotly_kwargs = dict(include_plotlyjs="cdn", full_html=False)
    bars_html = fig_bars.to_html(**plotly_kwargs)
    sc_html = fig_sc.to_html(**plotly_kwargs)
    air_html = fig_air.to_html(**plotly_kwargs)
    route_html = fig_route.to_html(**plotly_kwargs)
    tbl_html = fig_tbl.to_html(**plotly_kwargs)

    kpis = "".join([
        _kpi_card("Vuelos comparados", f"{total}"),
        _kpi_card("Sobre umbral", f"{relevantes}", "#C0392B"),
        _kpi_card("Δ promedio", f"{dif_prom:+,.2f} USD"),
        _kpi_card("|Δ| promedio", f"{abs_prom:,.2f} USD"),
        _kpi_card("Δ máx", f"{dif_max:+,.2f} USD", "#C0392B"),
        _kpi_card("Δ mín", f"{dif_min:+,.2f} USD", "#1E8449"),
    ])

    observado = (
        df["observado_en"].max() if "observado_en" in df.columns else ""
    )

    html = f"""<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<title>eDreams vs Aerolíneas — Dashboard BI</title>
<style>
  body {{
    font-family: -apple-system, Segoe UI, Roboto, sans-serif;
    margin: 0; padding: 24px; background: #F4F6F8; color: #222;
  }}
  h1 {{ margin: 0 0 4px 0; color: #1F4E78; }}
  .subtitle {{ color: #555; margin-bottom: 20px; }}
  .kpis {{ display: grid; grid-template-columns: repeat(6, 1fr); gap: 12px; margin-bottom: 20px; }}
  .kpi {{
    background: white; border-radius: 8px; padding: 14px 16px;
    box-shadow: 0 1px 3px rgba(0,0,0,0.08);
  }}
  .kpi-label {{ font-size: 12px; text-transform: uppercase; color: #888; letter-spacing: .03em; }}
  .kpi-value {{ font-size: 22px; font-weight: 700; margin-top: 4px; }}
  .grid {{ display: grid; grid-template-columns: 1.2fr 1fr; gap: 16px; margin-bottom: 16px; }}
  .card {{
    background: white; border-radius: 8px; padding: 8px;
    box-shadow: 0 1px 3px rgba(0,0,0,0.08);
  }}
  .full {{ width: 100%; }}
  footer {{ color: #888; font-size: 12px; margin-top: 20px; text-align: center; }}
  @media (max-width: 1100px) {{
    .kpis {{ grid-template-columns: repeat(3, 1fr); }}
    .grid {{ grid-template-columns: 1fr; }}
  }}
</style>
</head>
<body>
  <h1>eDreams.pe vs Webs Oficiales — Dashboard BI</h1>
  <div class="subtitle">
    Vuelos internacionales (origen Perú · destino fuera de Perú) ·
    umbral relevante: <b>USD {threshold:.0f}</b> · datos al {observado}
  </div>

  <div class="kpis">{kpis}</div>

  <div class="grid">
    <div class="card">{bars_html}</div>
    <div class="card">{sc_html}</div>
  </div>

  <div class="grid">
    <div class="card">{air_html}</div>
    <div class="card">{route_html}</div>
  </div>

  <div class="card full">{tbl_html}</div>

  <footer>
    Comparador eDreams · diferencias |Δ USD| ≥ {threshold:.0f} resaltadas ·
    fuente: <code>{csv_path.name}</code>
  </footer>
</body>
</html>
"""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html, encoding="utf-8")
    return out_path


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--csv", type=Path, default=REPO_ROOT / "output" / "comparisons.csv")
    p.add_argument("--out", type=Path, default=REPO_ROOT / "output" / "dashboard.html")
    p.add_argument("--threshold", type=float, default=30.0)
    args = p.parse_args()
    out = build(args.csv, args.out, args.threshold)
    print(f"Dashboard estático generado: {out}")


if __name__ == "__main__":
    main()
