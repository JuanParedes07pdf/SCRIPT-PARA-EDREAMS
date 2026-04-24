"""
Dashboard BI en Streamlit para visualizar la comparativa eDreams vs aerolíneas.

Ejecutar:
    streamlit run dashboard/app.py

Lee output/comparativa.csv, output/edreams.csv y output/aerolineas.csv,
que produce `python -m src.main`.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

OUT = Path("output")

st.set_page_config(
    page_title="eDreams vs Aerolíneas · Comparador",
    page_icon="✈️",
    layout="wide",
)

st.title("✈️ eDreams vs Aerolíneas — Comparador de precios")
st.caption(
    "Rutas internacionales (outbound Lima). Diferencia = precio aerolínea − precio eDreams. "
    "Positivo ⇒ eDreams más barato. Umbral configurable en la barra lateral."
)


@st.cache_data
def _load() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    cmp_path = OUT / "comparativa.csv"
    ed_path = OUT / "edreams.csv"
    al_path = OUT / "aerolineas.csv"
    if not cmp_path.exists():
        st.error(
            "No se encuentra output/comparativa.csv. "
            "Ejecuta primero `python -m src.main` para generar los datos."
        )
        st.stop()
    return (
        pd.read_csv(cmp_path),
        pd.read_csv(ed_path),
        pd.read_csv(al_path),
    )


df, df_ed, df_al = _load()

# ---------------------------------------------------------------------------
# Filtros
# ---------------------------------------------------------------------------
with st.sidebar:
    st.header("Filtros")
    threshold = st.slider("Umbral de diferencia (USD)", 0, 200, 30, 5)
    routes = st.multiselect("Rutas", sorted(df["route_id"].unique()), default=None)
    airlines = st.multiselect("Aerolíneas", sorted(df["airline_name"].unique()), default=None)
    only_flagged = st.checkbox("Solo diferencias ≥ umbral", value=False)

mask = pd.Series(True, index=df.index)
if routes:
    mask &= df["route_id"].isin(routes)
if airlines:
    mask &= df["airline_name"].isin(airlines)
df_f = df[mask].copy()
df_f["flagged_dyn"] = df_f["diff_usd"].abs() >= threshold
if only_flagged:
    df_f = df_f[df_f["flagged_dyn"]]

# ---------------------------------------------------------------------------
# KPIs
# ---------------------------------------------------------------------------
k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Filas", len(df_f))
k2.metric("Marcadas", int(df_f["flagged_dyn"].sum()))
k3.metric("Δ promedio", f"${df_f['diff_usd'].mean():.2f}" if len(df_f) else "—")
k4.metric("Δ máximo", f"${df_f['diff_usd'].max():.2f}" if len(df_f) else "—")
k5.metric("Δ mínimo", f"${df_f['diff_usd'].min():.2f}" if len(df_f) else "—")

st.divider()

# ---------------------------------------------------------------------------
# Gráficos
# ---------------------------------------------------------------------------
c1, c2 = st.columns(2)

with c1:
    st.subheader("Diferencia por ruta y aerolínea (USD)")
    if len(df_f):
        fig = px.bar(
            df_f.sort_values("diff_usd"),
            x="route_id", y="diff_usd", color="airline_name",
            barmode="group",
            color_discrete_sequence=px.colors.qualitative.Set2,
        )
        fig.add_hline(y=threshold, line_dash="dot", line_color="#16a34a",
                      annotation_text=f"+{threshold}", annotation_position="top left")
        fig.add_hline(y=-threshold, line_dash="dot", line_color="#dc2626",
                      annotation_text=f"-{threshold}", annotation_position="bottom left")
        fig.update_layout(height=420, yaxis_title="USD (aerolínea − eDreams)")
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Sin datos para los filtros actuales.")

with c2:
    st.subheader("Dispersión precio eDreams vs aerolínea")
    if len(df_f):
        fig2 = px.scatter(
            df_f,
            x="edreams_price_usd", y="airline_price_usd",
            color="airline_name", hover_data=["route_id", "diff_usd"],
            color_discrete_sequence=px.colors.qualitative.Set2,
        )
        lo = min(df_f["edreams_price_usd"].min(), df_f["airline_price_usd"].min()) * 0.9
        hi = max(df_f["edreams_price_usd"].max(), df_f["airline_price_usd"].max()) * 1.05
        fig2.add_shape(type="line", x0=lo, y0=lo, x1=hi, y1=hi,
                       line=dict(color="#94a3b8", dash="dot"))
        fig2.update_layout(height=420)
        st.plotly_chart(fig2, use_container_width=True)

# ---------------------------------------------------------------------------
# Ranking de ahorros
# ---------------------------------------------------------------------------
st.subheader("Top oportunidades (eDreams más barato)")
top = df_f.sort_values("diff_usd", ascending=False).head(10)
st.dataframe(
    top[["route_id", "airline_name", "depart_date", "edreams_price_usd",
         "airline_price_usd", "diff_usd", "diff_pct"]],
    use_container_width=True, hide_index=True,
)

st.subheader("Casos donde la aerolínea es más barata")
worst = df_f.sort_values("diff_usd").head(10)
st.dataframe(
    worst[["route_id", "airline_name", "depart_date", "edreams_price_usd",
           "airline_price_usd", "diff_usd", "diff_pct"]],
    use_container_width=True, hide_index=True,
)

with st.expander("Ver tabla completa filtrada"):
    st.dataframe(df_f, use_container_width=True, hide_index=True)

st.caption(
    f"Datos cargados desde {OUT.resolve()}. Re-ejecuta `python -m src.main` para refrescar."
)
