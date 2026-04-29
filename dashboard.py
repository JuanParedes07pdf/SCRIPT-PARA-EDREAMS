"""Dashboard BI en Streamlit para el comparador eDreams vs aerolíneas.

Uso:
    streamlit run dashboard.py -- --data output/comparisons.csv

Si no se pasa --data, usa `output/comparisons.csv` si existe, o el
dataset demo incluido.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

REPO_ROOT = Path(__file__).parent
DEFAULT_CSV = REPO_ROOT / "output" / "comparisons.csv"
DEMO_CSV = REPO_ROOT / "data" / "demo_comparisons.csv"


def _parse_args() -> argparse.Namespace:
    # Streamlit pasa argumentos con `--`, soportamos ambos.
    argv = sys.argv[1:]
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    p = argparse.ArgumentParser()
    p.add_argument("--data", type=str, default=None)
    p.add_argument("--threshold", type=float, default=30.0)
    return p.parse_args(argv)


@st.cache_data(show_spinner=False)
def load_data(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    if "fecha_ida" in df.columns:
        df["fecha_ida"] = pd.to_datetime(df["fecha_ida"], errors="coerce")
    if "fecha_vuelta" in df.columns:
        df["fecha_vuelta"] = pd.to_datetime(df["fecha_vuelta"], errors="coerce")
    if "observado_en" in df.columns:
        df["observado_en"] = pd.to_datetime(df["observado_en"], errors="coerce")
    return df


def main() -> None:
    args = _parse_args()
    st.set_page_config(
        page_title="eDreams vs Aerolíneas — Comparador BI",
        page_icon=":chart_with_upwards_trend:",
        layout="wide",
    )

    st.title("eDreams.pe vs Webs Oficiales — Comparador de Precios")
    st.caption(
        "Vuelos internacionales desde Perú. Umbral de diferencia relevante: "
        f"**USD {args.threshold:.0f}**."
    )

    candidate = Path(args.data) if args.data else DEFAULT_CSV
    if not candidate.exists():
        st.warning(
            f"No se encontró `{candidate}`. Mostrando dataset DEMO. "
            "Corre `python -m src.main` para generar datos reales."
        )
        candidate = DEMO_CSV
    if not candidate.exists():
        st.error("No hay dataset disponible (ni real ni demo).")
        return

    df = load_data(candidate)
    if df.empty:
        st.info("El dataset está vacío.")
        return

    # -------- Sidebar: filtros --------
    st.sidebar.header("Filtros")
    rutas = sorted(df["ruta"].unique().tolist()) if "ruta" in df.columns else []
    aerolineas = sorted(df["aerolinea"].unique().tolist())
    ruta_sel = st.sidebar.multiselect("Ruta", rutas, default=rutas)
    air_sel = st.sidebar.multiselect("Aerolínea", aerolineas, default=aerolineas)
    thr = st.sidebar.slider(
        "Umbral |Δ USD|", min_value=0, max_value=200, value=int(args.threshold), step=5
    )
    solo_relevantes = st.sidebar.checkbox("Solo diferencias ≥ umbral", value=False)

    mask = pd.Series(True, index=df.index)
    if ruta_sel and "ruta" in df.columns:
        mask &= df["ruta"].isin(ruta_sel)
    if air_sel:
        mask &= df["aerolinea"].isin(air_sel)
    f = df[mask].copy()
    f["cumple_umbral"] = f["diferencia_usd"].abs() >= thr
    if solo_relevantes:
        f = f[f["cumple_umbral"]]

    # -------- KPIs --------
    total = len(f)
    relevantes = int(f["cumple_umbral"].sum())
    dif_prom = float(f["diferencia_usd"].mean()) if total else 0.0
    dif_max = float(f["diferencia_usd"].max()) if total else 0.0
    dif_min = float(f["diferencia_usd"].min()) if total else 0.0

    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("Vuelos comparados", f"{total}")
    k2.metric("Diferencias ≥ umbral", f"{relevantes}")
    k3.metric("Δ promedio (USD)", f"{dif_prom:,.2f}")
    k4.metric("Δ máxima (USD)", f"{dif_max:,.2f}")
    k5.metric("Δ mínima (USD)", f"{dif_min:,.2f}")

    st.divider()

    if total == 0:
        st.info("No hay datos para los filtros seleccionados.")
        return

    # -------- Charts --------
    c1, c2 = st.columns([1.2, 1])
    with c1:
        st.subheader("Δ USD por vuelo (eDreams − Aerolínea)")
        ch = f.sort_values("diferencia_usd")
        fig = px.bar(
            ch,
            x="diferencia_usd",
            y=ch["ruta"] + " · " + ch["aerolinea"] if "ruta" in ch.columns else ch["aerolinea"],
            orientation="h",
            color="diferencia_usd",
            color_continuous_scale="RdYlGn_r",
            labels={"x": "Diferencia USD", "y": ""},
        )
        fig.add_vline(x=thr, line_dash="dash", line_color="red")
        fig.add_vline(x=-thr, line_dash="dash", line_color="green")
        fig.update_layout(height=max(400, 28 * len(ch)), margin=dict(l=10, r=10, t=30, b=10))
        st.plotly_chart(fig, use_container_width=True)

    with c2:
        st.subheader("eDreams vs Aerolínea (paridad)")
        fig2 = px.scatter(
            f,
            x="precio_aerolinea_usd",
            y="precio_edreams_usd",
            color="aerolinea",
            hover_data=["ruta"] if "ruta" in f.columns else None,
        )
        lim = max(f["precio_edreams_usd"].max(), f["precio_aerolinea_usd"].max()) * 1.05
        fig2.add_shape(type="line", x0=0, y0=0, x1=lim, y1=lim,
                       line=dict(dash="dash", color="gray"))
        fig2.update_layout(height=460, margin=dict(l=10, r=10, t=30, b=10))
        st.plotly_chart(fig2, use_container_width=True)

    c3, c4 = st.columns(2)
    with c3:
        st.subheader("Δ promedio por aerolínea")
        by_air = (
            f.groupby("aerolinea", as_index=False)
            .agg(dif_promedio=("diferencia_usd", "mean"),
                 vuelos=("diferencia_usd", "count"))
            .sort_values("dif_promedio", ascending=False)
        )
        fig3 = px.bar(
            by_air, x="aerolinea", y="dif_promedio",
            color="dif_promedio", color_continuous_scale="RdYlGn_r",
            text="vuelos",
            labels={"dif_promedio": "Δ promedio USD", "aerolinea": "Aerolínea"},
        )
        fig3.update_layout(height=380, margin=dict(l=10, r=10, t=30, b=10))
        st.plotly_chart(fig3, use_container_width=True)

    with c4:
        st.subheader("Distribución de Δ USD")
        fig_dist = px.histogram(
            f, x="diferencia_usd", nbins=20, marginal="box",
            color_discrete_sequence=["#1F4E78"],
            labels={"diferencia_usd": "Δ USD (eDreams − Aerolínea)"},
        )
        fig_dist.add_vline(x=thr, line_dash="dash", line_color="red")
        fig_dist.add_vline(x=-thr, line_dash="dash", line_color="green")
        fig_dist.update_layout(height=380, margin=dict(l=10, r=10, t=30, b=10))
        st.plotly_chart(fig_dist, use_container_width=True)

    if "ruta" in f.columns:
        st.subheader("Heatmap Ruta × Aerolínea (Δ USD promedio)")
        pivot = (
            f.pivot_table(
                index="ruta", columns="aerolinea",
                values="diferencia_usd", aggfunc="mean",
            )
            .round(2)
        )
        fig_heat = px.imshow(
            pivot, text_auto=".0f", aspect="auto",
            color_continuous_scale="RdYlGn_r", color_continuous_midpoint=0,
            labels=dict(color="Δ USD"),
        )
        fig_heat.update_layout(height=420, margin=dict(l=10, r=10, t=30, b=10))
        st.plotly_chart(fig_heat, use_container_width=True)

    c5, c6 = st.columns(2)
    with c5:
        st.subheader("Top 10 — Reservar en eDreams (ahorra)")
        top_save = f.nsmallest(10, "diferencia_usd")[
            [c for c in ["ruta", "aerolinea", "precio_edreams_usd",
                         "precio_aerolinea_usd", "diferencia_usd"] if c in f.columns]
        ]
        st.dataframe(top_save, use_container_width=True, hide_index=True)
    with c6:
        st.subheader("Top 10 — Reservar directo en aerolínea (ahorra)")
        top_air = f.nlargest(10, "diferencia_usd")[
            [c for c in ["ruta", "aerolinea", "precio_edreams_usd",
                         "precio_aerolinea_usd", "diferencia_usd"] if c in f.columns]
        ]
        st.dataframe(top_air, use_container_width=True, hide_index=True)

    st.subheader("Tabla detallada")
    st.dataframe(
        f.sort_values("diferencia_usd", key=lambda s: s.abs(), ascending=False),
        use_container_width=True,
        hide_index=True,
    )

    csv = f.to_csv(index=False).encode("utf-8")
    st.download_button(
        "Descargar CSV filtrado", data=csv,
        file_name="comparativa_filtrada.csv", mime="text/csv",
    )


if __name__ == "__main__":
    main()
