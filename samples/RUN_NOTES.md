# Snapshot de ejecución — eDreams.pe vs aerolíneas

Fecha de ejecución: 2026-04-30
Ventana de búsqueda calculada: ida 2026-05-30 · vuelta 2026-06-06
Umbral configurado: USD 30 (`config/routes.yaml`)

## Cómo se generó este snapshot

Se ejecutó el pipeline en **modo demo**:

```bash
python -m src.main --demo
```

### Por qué modo demo (y no scraping en vivo)

1. **Cloudflare / anti-bot**: una petición HTTP simple a `https://www.edreams.pe/`
   devuelve **HTTP 403** desde este entorno. Las webs oficiales de las
   aerolíneas (LATAM, AA, Copa, Iberia, Air France, Delta, Avianca, Aeroméxico,
   Aerolíneas Argentinas, Sky, JetSMART) usan protecciones similares (Akamai,
   Imperva, reCAPTCHA).
2. **Términos de servicio**: tanto eDreams como las aerolíneas restringen
   explícitamente el scraping automatizado.
3. **Recomendación**: para producción, integrar APIs oficiales — Amadeus
   Self-Service, Travelpayouts/Aviasales, Kiwi Tequila, o el programa de
   afiliados de eDreams ODIGEO.

El dataset demo (`src/demo_data.py`) usa precios base plausibles por ruta y
deltas calibrados para reproducir el patrón esperado: una mezcla de casos en
los que eDreams aparece **>= +30 USD**, **<= −30 USD** y dentro del ruido
(±15 USD).

## Resultados del snapshot

- **Vuelos comparados**: 23 (8 rutas internacionales × hasta 3 aerolíneas)
- **Diferencias |Δ| ≥ USD 30**: 19
  - eDreams **más caro** (Δ ≥ +30): 9
  - eDreams **más barato** (Δ ≤ −30): 10
- **Aerolíneas**: 11
- **Rutas (todas desde LIM)**: MIA, MEX, MAD, SCL, BOG, PTY, EZE, JFK

### Top diferencias absolutas

| Ruta | Aerolínea | eDreams | Aerolínea | Δ USD | Δ % |
|------|-----------|---------|-----------|-------|-----|
| LIM→MEX | Aeroméxico | 539.18 | 456.53 | +82.65 | +18.10% |
| LIM→MEX | Copa Airlines | 419.32 | 497.03 | −77.71 | −15.63% |
| LIM→BOG | Copa Airlines | 309.09 | 239.37 | +69.72 | +29.13% |
| LIM→MAD | Air France | 889.39 | 957.94 | −68.55 | −7.16% |
| LIM→MAD | Iberia | 923.48 | 858.52 | +64.96 | +7.57% |
| LIM→JFK | LATAM | 694.43 | 632.07 | +62.36 | +9.87% |
| LIM→PTY | LATAM | 253.64 | 315.49 | −61.85 | −19.60% |
| LIM→EZE | JetSMART | 328.59 | 389.92 | −61.33 | −15.73% |
| LIM→BOG | LATAM | 334.18 | 274.65 | +59.53 | +21.67% |

## Archivos en este snapshot

- `comparativa_edreams.xlsx` — Excel multi-hoja:
  - **Comparativa**: tabla principal con formato condicional (rojo si eDreams ≥ +30 USD, verde si ≤ −30 USD)
  - **Resumen**: agregado por ruta (Δ promedio, máx, mín, casos sobre umbral)
  - **eDreams (raw)** y **Aerolíneas (raw)**: oferta cruda capturada
- `comparisons.csv` — mismo dataset en formato plano para el dashboard

## Reproducir

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m src.main --demo                      # genera output/*.xlsx y .csv
streamlit run dashboard.py                     # dashboard BI en :8501
```

Para intentar scraping real (puede ser bloqueado):

```bash
python -m playwright install chromium
python -m src.main                             # cae a demo si todo falla
```
