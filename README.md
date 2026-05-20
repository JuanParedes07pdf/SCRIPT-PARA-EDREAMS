# Comparador de precios — eDreams.pe vs Webs oficiales de aerolíneas

Pipeline que hace **web scraping** de la sección de vuelos internacionales
(fuera de Perú) en [eDreams.pe](https://www.edreams.pe/), compara contra los
precios publicados en las webs oficiales de las aerolíneas y reporta las
diferencias ≥ **USD 30** en:

- Un **Excel** con formato condicional (`output/comparativa_edreams.xlsx`).
- Un **Dashboard BI** interactivo en Streamlit (`dashboard.py`).

---

## Aviso legal

eDreams y las webs de las aerolíneas tienen términos de uso que **restringen el
scraping automatizado** y además están protegidas con Cloudflare / Akamai /
reCAPTCHA. Este proyecto se publica con fines **educativos / de investigación
de precios**. Antes de ejecutarlo en producción:

1. Revisa los términos de servicio de cada sitio.
2. Respeta un ritmo humano (ya implementado: delays aleatorios 3–8 s).
3. Considera usar proxies residenciales si vas a correrlo con frecuencia.
4. Si tu objetivo es un acuerdo comercial, **pide acceso a la API oficial**
   (eDreams ODIGEO tiene API de afiliados; Amadeus, Travelpayouts y Kiwi Tequila
   también la ofrecen).

---

## Estructura

```
.
├── config/routes.yaml        # Rutas a comparar, umbral USD, ajustes scraper
├── src/
│   ├── browser.py            # Playwright con perfil anti-detección
│   ├── edreams_scraper.py    # Scraper de eDreams.pe
│   ├── airline_scraper.py    # Scraper genérico de webs oficiales
│   ├── carriers.py           # Catálogo de aerolíneas + URL de búsqueda
│   ├── comparator.py         # Match por (ruta, aerolínea, fechas) y Δ USD
│   ├── excel_exporter.py     # Excel multi-hoja con formato condicional
│   ├── demo_data.py          # Dataset simulado reproducible
│   └── main.py               # Orquestador CLI
├── dashboard.py              # BI dashboard (Streamlit + Plotly)
├── scripts/make_demo_csv.py  # Regenera data/demo_comparisons.csv
├── data/demo_comparisons.csv # Dataset demo para el dashboard
└── requirements.txt
```

---

## Instalación

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m playwright install chromium
```

---

## Uso

### 1. Scrapeo real + reporte

```bash
python -m src.main
```

- Recorre todas las rutas de `config/routes.yaml`.
- Extrae el **precio más barato por aerolínea** en eDreams.pe.
- Extrae el precio equivalente en cada web oficial.
- Calcula `Δ USD = eDreams − aerolínea` y marca los casos `|Δ| ≥ 30`.
- Escribe `output/comparativa_edreams.xlsx` y `output/comparisons.csv`.

Si una aerolínea bloquea al scraper, esa fila queda vacía; si nada se obtiene,
el sistema cae al **modo demo** (configurable con `fallback_to_demo: false`).

### 2. Modo demo (sin red, útil para probar el dashboard)

```bash
python -m src.main --demo
```

### 3. Dashboard BI

Hay dos formas de verlo:

**a) Interactivo (Streamlit):**

```bash
streamlit run dashboard.py
```

- Por defecto lee `output/comparisons.csv` (o `data/demo_comparisons.csv` si no
  existe).
- Filtros por ruta, aerolínea y umbral `|Δ USD|`.
- KPIs: total comparados, casos sobre umbral, Δ promedio / máx / mín.
- Gráficos: barras Δ por vuelo, scatter eDreams vs aerolínea, Δ promedio por
  aerolínea.
- Descarga del subconjunto filtrado como CSV.

**b) Estático (HTML, sin servidor) — listo para compartir:**

```bash
python scripts/build_static_dashboard.py
```

Genera `output/dashboard.html`, un BI autocontenido (KPIs + 4 gráficos Plotly +
tabla detallada) que se abre con doble click en el navegador. Útil para enviar
por correo o publicar como reporte.

### 4. Regenerar el dataset demo

```bash
python scripts/make_demo_csv.py
```

---

## Cómo lee los precios

- **eDreams**: abre la página de resultados con los parámetros ya codificados
  en la URL (`#/results/type=R;from=...;to=...;...`), deja cargar las tarjetas,
  ejecuta un JS que extrae precio, aerolínea (alt del logo), paradas y duración
  de cada tarjeta. Se queda con el **precio mínimo por aerolínea**.
- **Aerolínea oficial**: abre la URL de búsqueda del carrier (ver
  `src/carriers.py`) y busca en el DOM renderizado el primer precio dentro de
  un rango plausible (USD 50–8000) con una regex multi-moneda (`USD`, `US$`,
  `$`, `S/`, `€`). Como las webs cambian con frecuencia, el scraper está hecho
  para degradar con elegancia: si no encuentra precio, devuelve `None` y el
  orquestador puede caer al fallback demo.

Si una aerolínea específica te interesa, la forma más robusta es añadir una
función `scrape_<carrier>()` con selectores dedicados.

---

## Personalización

### Añadir una ruta

En `config/routes.yaml`:

```yaml
routes:
  - origin: LIM
    origin_name: "Lima"
    destination: GRU
    destination_name: "São Paulo"
    carriers: [LA, G3, CM]
```

### Añadir una aerolínea

En `src/carriers.py` agrega la entrada con su `search_url` (usa
`{origin}`, `{destination}`, `{depart}`, `{return_}` como placeholders).

### Ajustar el umbral

En `config/routes.yaml`: `price_diff_threshold_usd: 30`.

---

## Limitaciones conocidas

- Las webs oficiales cambian estructura y aplican anti-bot distinto. Espera
  que parte de los intentos fallen; el fallback demo permite seguir validando
  el pipeline.
- eDreams muestra a veces el mismo itinerario con distintos canales OTA;
  aquí se toma el **más barato por aerolínea operadora**.
- Los precios son *snapshots*: dos cargas seguidas pueden diferir por cache de
  inventario. Corre el pipeline varias veces si buscas consistencia.
