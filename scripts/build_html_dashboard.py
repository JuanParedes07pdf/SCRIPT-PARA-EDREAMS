"""Genera un Dashboard BI estático en HTML a partir del CSV de comparaciones.

Salida: output/dashboard_bi.html — un único archivo autocontenido (Plotly
embebido) que se abre en cualquier navegador, útil cuando no quieres correr
Streamlit.

Uso:
    python scripts/build_html_dashboard.py
    python scripts/build_html_dashboard.py --data data/demo_comparisons.csv
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.io import to_html

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CSV = REPO_ROOT / "output" / "comparisons.csv"
DEMO_CSV = REPO_ROOT / "data" / "demo_comparisons.csv"
OUT_HTML = REPO_ROOT / "output" / "dashboard_bi.html"


def _load(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    df["ruta"] = df.get("ruta", df["origin"] + " → " + df["destination"])
    df["abs_dif"] = df["diferencia_usd"].abs()
    df["direccion"] = df["diferencia_usd"].apply(
        lambda v: "eDreams más caro" if v > 0 else "eDreams más barato"
    )
    return df


def _kpi_block(df: pd.DataFrame, threshold: float) -> str:
    total = len(df)
    relevantes = int((df["abs_dif"] >= threshold).sum())
    pct_relev = 100.0 * relevantes / total if total else 0.0
    dif_prom = df["diferencia_usd"].mean()
    dif_max = df["diferencia_usd"].max()
    dif_min = df["diferencia_usd"].min()
    edreams_caro = int((df["diferencia_usd"] >= threshold).sum())
    edreams_barato = int((df["diferencia_usd"] <= -threshold).sum())

    def card(label: str, value: str, sub: str = "") -> str:
        return (
            f'<div class="kpi"><div class="kpi-label">{label}</div>'
            f'<div class="kpi-value">{value}</div>'
            f'<div class="kpi-sub">{sub}</div></div>'
        )

    return (
        '<div class="kpis">'
        + card("Vuelos comparados", f"{total}")
        + card(
            f"Casos sobre umbral (≥ USD {threshold:.0f})",
            f"{relevantes}",
            f"{pct_relev:.1f}% del total",
        )
        + card(
            "eDreams más caro",
            f"{edreams_caro}",
            "vuelos con sobreprecio relevante",
        )
        + card(
            "eDreams más barato",
            f"{edreams_barato}",
            "vuelos con ahorro relevante",
        )
        + card("Δ promedio (USD)", f"{dif_prom:+,.2f}")
        + card(
            "Rango Δ (USD)",
            f"{dif_min:+,.2f} a {dif_max:+,.2f}",
        )
        + "</div>"
    )


def _chart_diff_per_flight(df: pd.DataFrame, threshold: float) -> str:
    ch = df.sort_values("diferencia_usd")
    label = ch["ruta"] + " · " + ch["aerolinea"]
    fig = px.bar(
        ch,
        x="diferencia_usd",
        y=label,
        orientation="h",
        color="diferencia_usd",
        color_continuous_scale="RdYlGn_r",
        labels={"diferencia_usd": "Δ USD (eDreams − Aerolínea)", "y": ""},
        title="Δ USD por vuelo · eDreams vs Aerolínea oficial",
    )
    fig.add_vline(x=threshold, line_dash="dash", line_color="#c0392b")
    fig.add_vline(x=-threshold, line_dash="dash", line_color="#27ae60")
    fig.update_layout(
        height=max(420, 26 * len(ch)),
        margin=dict(l=10, r=10, t=60, b=40),
        coloraxis_colorbar=dict(title="Δ USD"),
    )
    return to_html(fig, include_plotlyjs=False, full_html=False)


def _chart_scatter(df: pd.DataFrame) -> str:
    fig = px.scatter(
        df,
        x="precio_aerolinea_usd",
        y="precio_edreams_usd",
        color="aerolinea",
        size="abs_dif",
        hover_data=["ruta", "diferencia_usd", "diferencia_pct"],
        title="Precio eDreams vs Precio oficial (línea = paridad)",
        labels={
            "precio_aerolinea_usd": "Precio web oficial (USD)",
            "precio_edreams_usd": "Precio eDreams (USD)",
        },
    )
    lim = max(df["precio_edreams_usd"].max(), df["precio_aerolinea_usd"].max()) * 1.05
    fig.add_shape(type="line", x0=0, y0=0, x1=lim, y1=lim,
                  line=dict(dash="dash", color="gray"))
    fig.update_layout(height=480, margin=dict(l=10, r=10, t=60, b=40))
    return to_html(fig, include_plotlyjs=False, full_html=False)


def _chart_by_airline(df: pd.DataFrame) -> str:
    by_air = (
        df.groupby("aerolinea", as_index=False)
        .agg(
            dif_promedio=("diferencia_usd", "mean"),
            dif_max=("diferencia_usd", "max"),
            dif_min=("diferencia_usd", "min"),
            vuelos=("diferencia_usd", "count"),
        )
        .sort_values("dif_promedio", ascending=False)
    )
    fig = px.bar(
        by_air, x="aerolinea", y="dif_promedio",
        color="dif_promedio", color_continuous_scale="RdYlGn_r",
        text="vuelos",
        labels={"dif_promedio": "Δ USD promedio", "aerolinea": "Aerolínea"},
        title="Δ USD promedio por aerolínea (etiqueta = nº de vuelos comparados)",
    )
    fig.update_layout(height=420, margin=dict(l=10, r=10, t=60, b=40))
    return to_html(fig, include_plotlyjs=False, full_html=False)


def _chart_by_route(df: pd.DataFrame) -> str:
    by_route = (
        df.groupby("ruta", as_index=False)
        .agg(
            dif_promedio=("diferencia_usd", "mean"),
            casos_relevantes=("cumple_umbral", "sum"),
            vuelos=("diferencia_usd", "count"),
        )
        .sort_values("dif_promedio", ascending=False)
    )
    fig = px.bar(
        by_route, x="ruta", y="dif_promedio",
        color="dif_promedio", color_continuous_scale="RdYlGn_r",
        text="casos_relevantes",
        labels={"dif_promedio": "Δ USD promedio", "ruta": "Ruta"},
        title="Δ USD promedio por ruta (etiqueta = casos sobre umbral)",
    )
    fig.update_layout(height=420, margin=dict(l=10, r=10, t=60, b=40))
    return to_html(fig, include_plotlyjs=False, full_html=False)


def _chart_distribution(df: pd.DataFrame, threshold: float) -> str:
    fig = go.Figure()
    fig.add_trace(
        go.Histogram(
            x=df["diferencia_usd"],
            nbinsx=20,
            marker_color="#3498db",
            name="Δ USD",
        )
    )
    fig.add_vline(x=threshold, line_dash="dash", line_color="#c0392b",
                  annotation_text=f"+USD {threshold:.0f}")
    fig.add_vline(x=-threshold, line_dash="dash", line_color="#27ae60",
                  annotation_text=f"−USD {threshold:.0f}")
    fig.update_layout(
        title="Distribución de las diferencias de precio",
        xaxis_title="Δ USD (eDreams − Aerolínea)",
        yaxis_title="Nº de vuelos",
        height=380,
        margin=dict(l=10, r=10, t=60, b=40),
        bargap=0.05,
    )
    return to_html(fig, include_plotlyjs=False, full_html=False)


def _table(df: pd.DataFrame) -> str:
    cols = [
        "ruta", "aerolinea", "fecha_ida", "fecha_vuelta",
        "precio_edreams_usd", "precio_aerolinea_usd",
        "diferencia_usd", "diferencia_pct", "cumple_umbral",
    ]
    show = df[[c for c in cols if c in df.columns]].copy()
    show = show.sort_values("diferencia_usd", key=lambda s: s.abs(), ascending=False)
    show["precio_edreams_usd"] = show["precio_edreams_usd"].map(lambda v: f"USD {v:,.2f}")
    show["precio_aerolinea_usd"] = show["precio_aerolinea_usd"].map(lambda v: f"USD {v:,.2f}")
    show["diferencia_usd"] = show["diferencia_usd"].map(lambda v: f"{v:+,.2f}")
    show["diferencia_pct"] = show["diferencia_pct"].map(lambda v: f"{v:+.2f}%")
    show["cumple_umbral"] = show["cumple_umbral"].map(lambda v: "Sí" if v else "—")
    return show.to_html(index=False, classes="data-table", border=0, escape=False)


HTML_SHELL = """<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<title>eDreams.pe vs Aerolíneas — Dashboard BI</title>
<script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
<style>
  :root {{
    --bg: #0f172a; --panel: #1e293b; --text: #e2e8f0; --muted: #94a3b8;
    --accent: #38bdf8; --good: #22c55e; --bad: #ef4444;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI",
    Roboto, Oxygen, Ubuntu, sans-serif; background: var(--bg); color: var(--text);
  }}
  header {{
    padding: 24px 32px; border-bottom: 1px solid #334155;
    background: linear-gradient(135deg, #1e293b 0%, #0f172a 100%);
  }}
  header h1 {{ margin: 0; font-size: 22px; font-weight: 600; }}
  header p {{ margin: 6px 0 0; color: var(--muted); font-size: 13px; }}
  main {{ padding: 24px 32px 60px; max-width: 1400px; margin: 0 auto; }}
  .kpis {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
    gap: 14px; margin-bottom: 24px;
  }}
  .kpi {{
    background: var(--panel); border: 1px solid #334155; border-radius: 8px;
    padding: 16px 18px;
  }}
  .kpi-label {{ font-size: 12px; color: var(--muted); text-transform: uppercase; letter-spacing: .03em; }}
  .kpi-value {{ font-size: 26px; font-weight: 700; margin-top: 4px; color: var(--accent); }}
  .kpi-sub {{ font-size: 12px; color: var(--muted); margin-top: 4px; }}
  .grid {{ display: grid; grid-template-columns: 1.3fr 1fr; gap: 24px; margin-bottom: 24px; }}
  .grid-1 {{ grid-template-columns: 1fr; }}
  .card {{
    background: var(--panel); border: 1px solid #334155; border-radius: 8px;
    padding: 16px; overflow: hidden;
  }}
  .card h2 {{ margin: 0 0 8px; font-size: 14px; color: var(--muted); font-weight: 500; }}
  .data-table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
  .data-table th, .data-table td {{
    padding: 8px 10px; text-align: left; border-bottom: 1px solid #334155;
  }}
  .data-table th {{ background: #0f172a; color: var(--muted); font-weight: 600; }}
  .data-table tr:hover td {{ background: #243047; }}
  footer {{ color: var(--muted); font-size: 12px; padding: 20px 32px; border-top: 1px solid #334155; }}
  @media (max-width: 900px) {{ .grid {{ grid-template-columns: 1fr; }} }}
</style>
</head>
<body>
<header>
  <h1>eDreams.pe vs Webs oficiales de aerolíneas — Dashboard BI</h1>
  <p>Vuelos internacionales desde Perú · Umbral de diferencia relevante: <strong>USD {threshold:.0f}</strong> · Fuente: {source}</p>
</header>
<main>
  {kpis}

  <div class="grid grid-1">
    <div class="card">{chart_diff}</div>
  </div>

  <div class="grid">
    <div class="card">{chart_scatter}</div>
    <div class="card">{chart_dist}</div>
  </div>

  <div class="grid">
    <div class="card">{chart_air}</div>
    <div class="card">{chart_route}</div>
  </div>

  <div class="grid grid-1">
    <div class="card">
      <h2>Detalle de comparaciones</h2>
      {table}
    </div>
  </div>
</main>
<footer>
  Generado por <code>scripts/build_html_dashboard.py</code> ·
  Para datos reales corre <code>python -m src.main</code> antes de regenerar el dashboard.
</footer>
</body>
</html>
"""


def build_html(csv: Path, out: Path, threshold: float) -> Path:
    df = _load(csv)
    html = HTML_SHELL.format(
        threshold=threshold,
        source=csv.relative_to(REPO_ROOT) if csv.is_relative_to(REPO_ROOT) else csv,
        kpis=_kpi_block(df, threshold),
        chart_diff=_chart_diff_per_flight(df, threshold),
        chart_scatter=_chart_scatter(df),
        chart_dist=_chart_distribution(df, threshold),
        chart_air=_chart_by_airline(df),
        chart_route=_chart_by_route(df),
        table=_table(df),
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    return out


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--data", type=Path, default=None,
                   help="CSV de comparaciones. Por defecto output/comparisons.csv o data/demo_comparisons.csv")
    p.add_argument("--out", type=Path, default=OUT_HTML)
    p.add_argument("--threshold", type=float, default=30.0)
    args = p.parse_args()

    csv = args.data or (DEFAULT_CSV if DEFAULT_CSV.exists() else DEMO_CSV)
    if not csv.exists():
        raise SystemExit(f"No existe el CSV {csv}. Corre `python -m src.main --demo` primero.")

    out = build_html(csv, args.out, args.threshold)
    print(f"Dashboard BI estático generado: {out}")


if __name__ == "__main__":
    main()
