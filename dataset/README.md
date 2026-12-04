# Dataset · Observatorio de presión operativa en salud de primer nivel, Colima

**Versión:** e3 · **Licencia:** ver [`LICENSE.md`](LICENSE.md) · **Integridad:** [`manifest.json`](manifest.json)

> *English summary:* clean, documented tables from a reproducible data pipeline
> on medical-supply stockout risk in primary-care clinics in Colima, Mexico. The
> shift-level inventory is **synthetic** (seed 42). The weekly dengue and weather
> series and the pharmacy counts by municipality come from public sources (DGE,
> Open-Meteo, INEGI). Own work is licensed CC BY 4.0; third-party values keep
> their source terms.

## Qué contiene

| Archivo | Unidad | Filas | Columnas | Origen |
|---|---|---|---|---|
| `inventario_turno_sintetico.csv` | unidad × fecha × turno × insumo | 3 600 | 28 | Sintético, limpiado con `src/preprocesar_inventario.py` |
| `colima_semanal.csv` | semana epidemiológica 1–46 de 2026 (falta la 35; no se inventan semanas) | 45 | 42 | DGE + Open-Meteo, integrado con `src/integrar_publicos.py` |
| `farmacias_municipio.csv` | municipio de Colima | 10 | 18 | INEGI (DENUE 05/2026, Marco Geoestadístico 2025-12), `src/e2/` |

Los archivos están en UTF-8, separados por comas, con fin de línea `\n`. Los
decimales usan punto y, donde aplica, 6 cifras. Una celda vacía es un valor
faltante.

## Advertencias antes de usarlo

- **El inventario es sintético.** Imita el formato de los registros reales de
  una unidad de salud, pero ningún valor viene de una clínica. Su `desabasto`
  sale de una regla del generador (`demanda > disponible`), así que un modelo
  entrenado aquí aprende esa regla. Sirve para probar métodos y pipelines, no
  para concluir nada sobre el desabasto real.
- **El inventario trae defectos a propósito:** faltantes MCAR, MAR y MNAR, y
  atípicos de captura en pacientes. Las filas afectadas están marcadas con
  banderas; nada se borró.
- **Las farmacias (DENUE) miden oferta registrada,** no inventario ni capacidad
  de abasto.
- **La serie semanal es un corte** del Bronce público en la fecha del snapshot.
  La captura diaria sigue actualizándolo en el repositorio.

**Usos recomendados:** enseñar y probar limpieza, imputación y detección de
atípicos; prototipos de modelos de riesgo de desabasto; análisis exploratorio
de clima y dengue en Colima; mapas de oferta de farmacias.

**Usos no recomendados:** decisiones clínicas, operativas o de compras;
auditorías; cualquier inferencia sobre una clínica o persona real.

## Diccionario de columnas

### `inventario_turno_sintetico.csv`

Clave única: `unidad_id`, `fecha`, `turno`, `insumo_id`.

| Columna | Tipo | Descripción |
|---|---|---|
| `unidad_id` | texto | Unidad codificada (`U01`, `U02`); no corresponde a ninguna clínica real |
| `fecha` | fecha ISO | Día del turno (2026-07-01 a 2026-10-28) |
| `turno` | categoría | `M` matutino, `V` vespertino, `N` nocturno |
| `insumo_id` | texto | Insumo codificado (`INS01`–`INS05`) |
| `insumo_nombre` | texto | Nombre genérico, sin marca |
| `familia` | categoría | `medicamento` o `material_curacion` |
| `existencia_inicial` | entero | Piezas al iniciar el turno |
| `entradas` | entero | Piezas recibidas en el turno |
| `consumo` | entero | Piezas usadas; si faltaba, se imputó por balance (ver `imputado_consumo`) |
| `existencia_final` | entero | Piezas al cerrar; cumple `existencia_final = existencia_inicial + entradas − consumo` |
| `desabasto` | 0/1 | 1 si la demanda del turno superó la existencia disponible |
| `pacientes_atendidos` | entero | Personas atendidas; conserva los atípicos de captura (ver `atipico_pacientes`) |
| `personal_disponible` | entero | Personal en el turno; si faltaba, se imputó (ver `imputado_personal`) |
| `es_sintetico` | 0/1 | Siempre 1 en este dataset |
| `fuente` | texto | Siempre `sintetico` |
| `imputado_consumo` | 0/1 | 1 si `consumo` se imputó por balance de inventario |
| `imputado_personal` | 0/1 | 1 si `personal_disponible` se imputó con la mediana por (unidad, turno) |
| `atipico_pacientes` | 0/1 | 1 si `pacientes_atendidos` queda fuera de mediana ± 3.5·1.4826·MAD de su grupo (unidad, turno) |
| `atipico_consumo` | 0/1 | Igual, por (unidad, insumo, turno). Las filas limitadas por stock (`desabasto = 1` o `existencia_final = 0`) nunca se marcan |
| `consumo_analisis` | decimal | `consumo` recortado a los límites robustos (winsorizado); igual a `consumo` en filas limitadas por stock |
| `pacientes_analisis` | decimal | `pacientes_atendidos` winsorizado |
| `consumo_minmax`, `pacientes_minmax` | decimal | Escalado Min-Max a [0, 1] de la variable `*_analisis` |
| `consumo_zscore`, `pacientes_zscore` | decimal | Z-Score (desviación poblacional) de la variable `*_analisis` |
| `jornada` | categoría | `diurno` (M, V) o `nocturno` (N) |
| `dias_cobertura` | decimal | `existencia_final / max(consumo_analisis, 1)`: turnos de cobertura con el consumo actual |
| `nivel_stock` | 0–3 | 0 sin stock, 1 crítico (< 1), 2 bajo (1 a < 3), 3 adecuado (≥ 3), según `dias_cobertura` |

### `colima_semanal.csv`

Clave única: `anio`, `semana`. Entidad Colima y clima de la ciudad de Colima.

| Columna | Tipo | Descripción |
|---|---|---|
| `anio`, `semana` | entero | Año y semana epidemiológica |
| `entidad` | texto | `Colima` |
| `probables_2025`, `probables_2026` | entero | Casos probables de dengue acumulados a esa semana, año anterior y actual (Panorama Epidemiológico de Dengue, DGE) |
| `dng_2025`, `dng_2026` | entero | Casos confirmados de dengue no grave |
| `dcsa_dg_2025`, `dcsa_dg_2026` | entero | Casos confirmados de dengue con signos de alarma y dengue grave |
| `confirmados_2025`, `confirmados_2026` | entero | Total de casos confirmados |
| `defunciones_2025`, `defunciones_2026` | entero | Defunciones confirmadas por dengue |
| `url` | texto | Documento de la DGE de donde se extrajo la semana |
| `extraido_en_dengue` | fecha-hora UTC | Momento de la extracción del dengue |
| `ciudad`, `lat`, `lon` | texto, decimal | Punto de consulta del clima (ciudad de Colima) |
| `temp_media_c` | decimal | Temperatura media semanal (°C), Open-Meteo |
| `precipitacion_mm` | decimal | Precipitación acumulada en la semana (mm) |
| `humedad_media_pct` | decimal | Humedad relativa media (%) |
| `dias_lluvia`, `dias_lluvia_intensa` | entero (0–7) | Días de la semana con lluvia y con lluvia intensa (umbrales en el extractor de clima del repositorio) |
| `extraido_en_clima` | fecha-hora UTC | Momento de la extracción del clima |
| `clima_disponible` | 0/1 | 0 si no hubo registro climático para la semana |
| `*_imputado` | 0/1 | 1 si esa variable climática faltaba y se imputó con la mediana |
| `*_analisis` | decimal | Variable climática con imputación aplicada |
| `*_minmax`, `*_zscore` | decimal | Escalados de la variable de análisis (y de `probables_2026`) |
| `posible_atipico` | 0/1 | 1 si alguna variable climática es atípica por IQR (1.5×) o Z modificado (> 3.5); no se recorta |
| `probables_2026_nuevos` | decimal | Casos probables nuevos por semana: diferencia del acumulado con la semana anterior, dividida entre las semanas transcurridas (la 36 reparte el hueco de la 35). Faltante si no se puede calcular |
| `riesgo_dengue` | categoría | `sin_reportes` (0), `bajo` (1–10), `medio` (11–50), `alto` (> 50) según `probables_2026_nuevos`; `sin_dato` si falta. Umbrales operativos, no epidemiológicos. Antes del 3 de diciembre de 2026 se calculaba sobre el acumulado (hallazgo AI-03) |

### `farmacias_municipio.csv`

Clave única: `zona_codigo`. Farmacias SCIAN 464111 (sin minisúper) y 464112 (con minisúper).

| Columna | Tipo | Descripción |
|---|---|---|
| `zona_codigo` | texto | Clave INEGI de entidad + municipio (`06001`…) |
| `municipio` | texto | Nombre del municipio |
| `pob_total` | entero | Población total según el Marco Geoestadístico |
| `farmacias_464111`, `farmacias_464112`, `farmacias_total` | entero | Establecimientos registrados en el DENUE |
| `estado_query` | texto | `completo`: conteo de la descarga masiva de toda la entidad, donde un cero es un cero observado (`sin_respuesta`/`incompleto` no se convierten en cero) |
| `area_km2` | decimal | Área del polígono municipal (km²) |
| `farmacias_por_km2` | decimal | `farmacias_total / area_km2` |
| `denue_edicion`, `marco_version` | texto | Edición del DENUE y versión del Marco usadas |
| `denue_query_id` | texto | SHA-256 de los parámetros públicos de la consulta |
| `denue_sha256`, `denue_zip_sha256`, `marco_sha256`, `marco_fuente_sha256` | texto | Huellas de los insumos para el linaje |
| `denue_ingestado_en` | fecha-hora UTC | Momento de la ingesta del DENUE |
| `transformacion_version` | texto | Versión de la integración (`e2-v1`) |

## Cómo se generó y cómo verificarlo

Todo sale del Bronce versionado en `datos_crudos/` y del código del
repositorio:

```bash
pip install -r requirements-e2.txt
python src/e3/publicar_dataset.py              # regenera dataset/
python src/e3/publicar_dataset.py --verificar  # compara contra manifest.json
```

`manifest.json` guarda, para cada tabla, su SHA-256, filas y columnas, junto con
las huellas del Bronce de entrada y del código usado. El inventario sintético
siempre se regenera igual. Las tablas públicas se regeneran igual mientras el
Bronce sea el del snapshot; para reproducirlas después, use el commit del tag
`e3`.

El script sólo publica filas con `es_sintetico = 1`, sin filas en cuarentena y
con las columnas revisadas. Los datos reales de una unidad de salud nunca entran
a este directorio.

Métodos completos: `docs/E1/limpieza.md`, `docs/E1/integracion.md`,
`docs/E2/ENTREGA.md` y `docs/E3/optimizacion.md`. Ficha del dataset:
`docs/E3/datasheet.md`.

## Cómo citar

> Ian Olave y Carlos Ramirez (2026). *Observatorio de presión
> operativa en salud de primer nivel, Colima: dataset limpio (versión e3)*.
> Tecnológico Nacional de México, Campus Colima.
> https://github.com/IanOlave0/ops-salud-colima/tree/e3/dataset

Al usar las tablas públicas, cite además las fuentes de origen (ver
`LICENSE.md`).
