# ops-salud-colima

**Observatorio de presión operativa en salud de primer nivel — Colima**

Repositorio del proyecto integrador. Entregas **E0–E4** (tags `e0` a `e4`). Reporte final: [`docs/reporte-final.pdf`](docs/reporte-final.pdf).

---

## What this is / Qué es

A reproducible observatory that anticipates **medical supply stockout risk** in primary-care
clinics in Colima, Mexico. The target variable is the probability that a critical item runs out
during the next shift, modelled from inventory, consumption, patient arrivals, staffing and
weather.

Un observatorio reproducible que anticipa el **riesgo de desabasto de insumos médicos** en
clínicas de primer nivel de Colima. La variable objetivo es la probabilidad de que un insumo
crítico se agote en el siguiente turno, a partir de inventario, consumo, afluencia de pacientes,
personal disponible y clima.

**Research question:** Can stockout risk be anticipated one shift ahead using operational records
and exogenous weather signals?

## Data layers / Capas

| Layer | Content | Status |
|---|---|---|
| Bronce | Raw weekly epidemiological surveillance (DGE) and weekly climate (Open-Meteo) | ✅ 42 and 97 periods |
| Bronce (private) | Shift-level inventory, consumption, patients, staffing | ⏳ pending authorization |
| Bronce (E2) | Aggregated DENUE pharmacy counts and municipal polygons (INEGI) | ✅ snapshot 05/2026 |
| Plata | Clean, typed, validated tables (synthetic inventory, public weekly series, pharmacies by zone) | ✅ E1–E2, regenerable, not versioned |
| Oro | Weekly Colima indicators and pharmacy density by zone | ✅ E1–E2, regenerable, not versioned |

## Repo layout

```
docs/E0..E3/        Fichas de entrega, métodos y relatorías
docs/E*/calidad/     Calidad: plan SQA, fiabilidad, seguridad, ISO 25010/25012, auditoría, PSP, Sello TDL
src/calidad/        Medición de fiabilidad, calidad de datos Oro y prueba de respaldo
src/                Extractores, generador sintético y pipelines E1
src/e2/             Descarga DENUE/Marco e integración geoespacial
tests/              Pruebas offline (unittest)
datos_crudos/       Capa Bronce (CSV con url y timestamp de origen)
datos_plata/, datos_oro/, cuarentena/   Salidas regenerables (no versionadas)
dataset/            Dataset limpio publicable (sintético + público), licencia y manifiesto
calidad/            Registros PSP: tiempo y defectos por integrante
.github/workflows/  Captura diaria de Bronce y pruebas en cada push/PR
```

## Run locally

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-e2.txt   # incluye requirements.txt + GeoPandas para E2
sudo apt-get install -y poppler-utils

python src/extract_dengue.py
python src/extract_clima.py
python src/validar.py
```

## Synthetic inventory (Plan B de E1)

While the health unit authorizes the real shift-level records, E1 uses a **deterministic
synthetic dataset** with the same schema (`docs/E0/esquema-inventario.md`):

```bash
python src/generar_sintetico.py --seed 42
python -m unittest discover -s tests -v
```

Output: `datos_crudos/inventario_turno_sintetico.csv` (3 600 rows, 2 units, 120 days) and
`datos_crudos/_reporte_sintetico.json` with seed, missingness counters and SHA-256. Every row
carries `es_sintetico=1`. Missingness is injected with three mechanisms (MCAR, MAR by night
shift, MNAR by high consumption) plus capture outliers, so the E1 cleaning stage has documented
defects to diagnose.

### E1 cleaning pipeline

```bash
python src/preprocesar_inventario.py --input datos_crudos/inventario_turno_sintetico.csv
```

The pipeline verifies provenance (uniform `es_sintetico` flag plus a matching SHA-256 for
synthetic sources), validates the Plata contract, quarantines invalid rows with a reason, and
writes source-specific outputs under `datos_plata/<fuente>/` and `cuarentena/<fuente>/`.
Plata and quarantine outputs are **never versioned**: they can be regenerated and may contain
real operational counts. In addition to the public dengue/climate series, only the schema, the
synthetic generator, its provenance report (`datos_crudos/_reporte_sintetico.json`), the synthetic
Bronze CSV marked with `es_sintetico=1`, the tests and the E1 documentation are published. Real
inputs and all Plata/quarantine outputs stay out of Git. See `docs/E1/limpieza.md` for methods and
limitations.

### E1 public integration

```bash
python src/integrar_publicos.py
```

Dengue and climate are joined by an exact `(anio, semana)` key and filtered to
`entidad=Colima` ↔ `ciudad=Colima`. The pipeline validates the full table, resolves duplicate
keys with the most recent `extraido_en`, routes invalid rows to quarantine, and writes only
valid rows to `datos_plata/publico/colima_semanal.csv` and
`datos_oro/indicadores_semanales_colima.csv`. Missing climate values are flagged before
imputation; outliers are marked, not removed. See `docs/E1/integracion.md`, `docs/E1/ENTREGA.md`
and `docs/relatoria-E1.md`.

### E1 prototype history

The original E1 integration prototype by Carlos Ramirez is preserved in the
[`feature/e1`](https://github.com/IanOlave0/ops-salud-colima/tree/feature/e1) branch
(commit `6bd4b2f`). Its documentation and integration ideas were reviewed and are credited in
`docs/E1/ENTREGA.md`; the current hybrid keeps the working parts and corrects the validation and
publication issues. The branch is kept as evidence of that work.

### E2 geospatial source — DENUE + Marco Geoestadístico

E2 adds an aggregated geospatial layer of pharmacies per municipality in Colima. It uses the
official INEGI DENUE bulk file (edition 05/2026, no token) and the municipal GeoJSON service of
the Marco Geoestadístico. Only aggregate counts, municipality codes, areas, densities and lineage
are published; individual establishments and health-unit locations are excluded.

```bash
python src/e2/descargar_denue.py
python src/e2/descargar_marco.py
python src/e2/ejecutar_e2.py
```

Outputs: `datos_crudos/e2/` (aggregated Bronze snapshot and municipal polygons),
`datos_plata/e2/publico/`, `datos_oro/e2/publico/`, and `docs/E2/mapa_farmacias_zona.png`.
Plata/Oro outputs are gitignored; Bronze aggregates and the public polygon subset are versioned
with INEGI attribution. See `docs/E2/ENTREGA.md`, `docs/E2/fuentes-denue.md`,
`docs/etica-datos.md` and `docs/relatoria-E2.md`.

**Important:** the pharmacy count describes registered supply, not inventory or stockout risk.

### E3 multivariate map — PCA + MANOVA

```bash
pip install -r requirements-e3.txt
python src/e3/multivariado.py
```

Aggregates the synthetic Plata inventory to item × unit × shift × ISO week (480 rows, 7 variables),
checks multivariate normality (Mardia, Mahalanobis Q-Q) and Box's M, runs a standardized PCA, a
MANOVA (Pillai and Wilks, week as block) confirmed by a stratified PERMANOVA, an LDA by shift and
k-means profiles on PC1–PC2. Outputs: `datos_oro/e3/` (regenerable, read by the dashboard) and
`docs/E3/figuras/`. Walkthrough: `laboratorio/e3_multivariado.ipynb`; method and results:
`docs/E3/multivariado.md`. Results come from synthetic data and validate the method only.

## Published dataset / Dataset publicado (E3)

Plata and Oro stay out of Git so real clinic data can never be committed. The
clean dataset that **can** be shared (synthetic inventory plus public weekly
dengue/weather series and pharmacy counts by municipality) is published in
[`dataset/`](dataset/README.md), with a data dictionary, licence and SHA-256
manifest:

```bash
python src/e3/publicar_dataset.py              # regenerate dataset/
python src/e3/publicar_dataset.py --verificar  # check against manifest.json
```

The script only publishes rows with `es_sintetico=1`, refuses inventories with
quarantined rows and only writes the reviewed columns. Own work is CC BY 4.0;
third-party values keep their source terms (`dataset/LICENSE.md`).

## Automation

`.github/workflows/bronce.yml` runs daily at 13:17 UTC (07:17 America/Mexico_City) with a backup
run at 01:17 UTC, validates that both series have at least 36 periods, and commits new data.

`.github/workflows/pruebas.yml` (continuous integration) runs on every push and pull request with
four jobs: `ruff` linter, offline tests with coverage ≥ 60 %, the data quality gate (full E1–E3
pipeline from a clean clone, dataset manifest check and Gold completeness ≥ 95 %), and security
(`gitleaks` over the whole history and `pip-audit`).

## Quality / Calidad

```bash
pip install -r requirements-dev.txt
ruff check src tests
coverage run --source=src -m unittest discover -s tests && coverage report
python src/calidad/fiabilidad.py --actualizar   # MTBF, MTTR, availability from Actions logs
python src/calidad/iso25012.py                  # ISO/IEC 25012 on the Gold layer
python src/calidad/probar_respaldo.py           # restore Bronze from GitHub and compare SHA-256
```

Quality plan and evidence: `docs/E1/calidad/` (SQA plan, requirements, reliability, security),
`docs/E2/calidad/` (ISO/IEC 25010, 25012, standards, internal audit) and `docs/E3/calidad/`
(audit closure, process models, PSP retrospective, trends, TDL seal application).

## Data ethics

- Only aggregated, non-identifiable public data is stored in this repository.
- Internal clinic records are used **only** with written authorization and after removing
  identifiers (`docs/E0/esquema-inventario.md`).
- Sources are documented with `robots.txt` and terms-of-use review in
  `docs/E0/propuesta.md` §4.4.

## Attribution

- Epidemiology: Dirección General de Epidemiología, Secretaría de Salud (México).
- Weather: [Open-Meteo](https://open-meteo.com/) — CC-BY 4.0, non-commercial use.

## License

Code: MIT — see `LICENSE`. Dataset in `dataset/`: see `dataset/LICENSE.md`.

## Entregas

- E0: `docs/E0/ENTREGA.md`
- E1: `docs/E1/ENTREGA.md`
- E2: `docs/E2/ENTREGA.md`
- E3: `docs/E3/ENTREGA.md`
- E4: `docs/E4/ENTREGA.md` y `docs/reporte-final.pdf`
