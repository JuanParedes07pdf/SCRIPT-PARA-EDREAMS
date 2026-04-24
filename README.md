# SCRIPT-PARA-EDREAMS

Pipeline de scraping, comparación y BI para detectar **diferencias de precio
de vuelos internacionales** entre **eDreams.pe** y las webs oficiales de cada
aerolínea. Marca automáticamente las rutas donde la diferencia es ≥ **30 USD**
(configurable) y genera:

- un **Excel** (`output/comparativa_edreams.xlsx`) con hojas de resumen,
  comparativa, diferencias marcadas y datos crudos, con formato condicional;
- tres **CSV** (`output/{comparativa,edreams,aerolineas}.csv`) listos para
  Power BI / Tableau;
- un **dashboard BI en Streamlit** (`dashboard/app.py`) con KPIs, gráficos y
  rankings.

> ⚠️ **Aviso legal**: scrapear eDreams y las webs de las aerolíneas puede
> infringir sus Términos y Condiciones. Usa esta herramienta únicamente en
> contextos permitidos (investigación académica, uso personal, con la
> autorización correspondiente). El modo por defecto (`use_sample_data: true`)
> trabaja con un dataset de demostración incluido, sin tocar ninguna web.

## Estructura

```
.
├── config.yaml                   # Rutas, umbrales, selectores
├── data/sample_prices.json       # Dataset de demo (23 pares eDreams/aerolínea)
├── dashboard/app.py              # Dashboard Streamlit
├── output/                       # Excel + CSV generados
├── requirements.txt
└── src/
    ├── main.py                   # Orquestador CLI
    ├── core/
    │   ├── config.py
    │   ├── comparator.py         # Cruza eDreams vs aerolínea, marca diffs
    │   └── models.py             # Quote, Comparison
    ├── scrapers/
    │   ├── edreams_scraper.py    # Playwright + fallback sample
    │   └── airline_scraper.py    # Registry LATAM/AA/Copa/... + sample
    └── exporters/
        ├── excel_exporter.py     # Excel con formato condicional
        └── powerbi_exporter.py   # CSV para BI
```

## Instalación

```bash
pip install -r requirements.txt
# Solo si vas a correr scraping real:
playwright install chromium
```

## Uso

### Modo demo (sin red, dataset incluido)

```bash
python -m src.main
```

Esto genera `output/comparativa_edreams.xlsx` y los tres CSV. Con el dataset
de demo salen **14 de 23 comparaciones marcadas** (Δ ≥ 30 USD).

### Modo live (scraping real)

1. Revisa `config.yaml`:
   - cambia `general.use_sample_data: false`, **o**
   - usa el flag `--live` en CLI.
   - Ajusta `routes`, `depart_date`, `diff_threshold_usd`, etc.
2. Ejecuta:

```bash
python -m src.main --live
```

El scraper de eDreams usa Playwright con UA realista y acepta el banner de
cookies. Los scrapers de aerolíneas están organizados en un *registry*
(`src/scrapers/airline_scraper.py::AIRLINE_SCRAPERS`); LATAM, American y Copa
tienen implementaciones de referencia — el resto son plantillas que debes
completar según el motor de cada carrier (IBE/Sabre, Amadeus, Navitaire…).

> Los selectores cambian con frecuencia. Valida `config.yaml > edreams.selectors`
> antes de correr en producción.

### Dashboard BI

```bash
streamlit run dashboard/app.py
```

Incluye:

- 5 KPIs (filas, marcadas, Δ promedio, máx, mín).
- Barras de Δ USD por ruta × aerolínea con líneas de umbral ±30 USD.
- Scatter eDreams vs aerolínea con línea de paridad.
- Ranking de top oportunidades y casos contrarios.
- Filtros por ruta, aerolínea y umbral dinámico.

### Importar en Power BI

1. Corre `python -m src.main` para generar los CSV.
2. En Power BI Desktop: *Obtener datos → Texto/CSV* sobre los tres archivos
   de `output/`.
3. Crea una relación 1:N entre `comparativa.csv` y `edreams.csv`/`aerolineas.csv`
   por las claves compuestas `route_id + airline_code`.

## Configuración

`config.yaml` controla:

| Clave                              | Descripción                                       |
|------------------------------------|---------------------------------------------------|
| `general.diff_threshold_usd`       | Umbral que marca una fila como *flagged* (30).    |
| `general.use_sample_data`          | `true` = sin red, usa `data/sample_prices.json`.  |
| `general.passengers.*`             | Composición de la búsqueda.                       |
| `routes[]`                         | Rutas a comparar (IATA + fechas + aerolíneas).    |
| `airlines.<code>`                  | Nombre + URL base de cada aerolínea.              |
| `edreams.selectors.*`              | Selectores CSS del resultado de eDreams.          |

## Notas sobre el scraping real

- eDreams sirve tras **Datadome**. En local puede necesitar proxies
  residenciales y/o tiempos de espera entre peticiones para no ser bloqueado.
- Cada aerolínea corre su propio motor de reservas (LATAM usa shop.latam,
  AA su propio *booking*, Copa Navitaire, Iberia Amadeus…). No existe un
  único patrón de selectores; por eso el código está organizado por carrier.
- Los precios listados en los resultados pueden variar por moneda detectada
  (IP / idioma). El pipeline normaliza a USD en `Quote.price_usd`; si la web
  devuelve PEN hay que aplicar el FX correspondiente (TODO).

## Salida de ejemplo (demo data)

```
Cotizaciones: eDreams=23, aerolíneas=23
Comparaciones: 23 (marcadas=14, umbral=30.00 USD)
Excel ⇒ output/comparativa_edreams.xlsx
CSV   ⇒ output/comparativa.csv
CSV   ⇒ output/edreams.csv
CSV   ⇒ output/aerolineas.csv
```
