# Diccionario de datos · capa Oro

La capa Oro no se versiona (`datos_oro/` está en `.gitignore`): se regenera con
el pipeline. Este diccionario describe sus tres tablas. Se agregó el 3 de
diciembre de 2026 como acción correctiva del hallazgo AI-04 de la auditoría
interna (`docs/E2/calidad/auditoria-interna.md`): 8 de las 44 columnas de Oro no
estaban documentadas en ningún lado.

`python src/calidad/iso25012.py` mide qué proporción de columnas de Oro aparece
en este archivo o en los otros diccionarios del repositorio.

## `datos_oro/indicadores_semanales_colima.csv` (E1)

Una fila por semana epidemiológica de 2026 en Colima. Sale de
`src/integrar_publicos.py`. Falta la semana 35 porque la DGE no publicó su tabla
estatal en un formato legible; no se inventan semanas.

| Columna | Tipo | Descripción |
|---|---|---|
| `anio`, `semana` | entero | Año y semana epidemiológica. Clave única |
| `entidad` | texto | Siempre `Colima` |
| `probables_2026` | entero | Casos probables de dengue **acumulados** en el año hasta esa semana (DGE) |
| `probables_2026_nuevos` | decimal | Casos probables nuevos por semana: diferencia del acumulado con la semana anterior, dividida entre las semanas transcurridas. Faltante si es la primera semana observada (y no es la 1) o si la diferencia es negativa |
| `confirmados_2026` | entero | Casos confirmados acumulados en el año |
| `defunciones_2026` | entero | Defunciones confirmadas acumuladas en el año |
| `temp_media_c` | decimal | Temperatura media semanal (°C), Open-Meteo, con imputación por mediana si faltaba |
| `precipitacion_mm` | decimal | Precipitación acumulada de la semana (mm) |
| `humedad_media_pct` | decimal | Humedad relativa media (%) |
| `clima_disponible` | 0/1 | 0 si no hubo registro climático para la semana |
| `posible_atipico` | 0/1 | 1 si alguna variable climática sale de IQR o del puntaje z robusto. Se marca, no se elimina |
| `riesgo_dengue` | categoría | Rango de `probables_2026_nuevos`: `sin_reportes` (0), `bajo` (1–10), `medio` (11–50), `alto` (> 50), `sin_dato` si falta. Umbrales operativos, no epidemiológicos. Corregido por el hallazgo AI-03: antes usaba el acumulado |

## `datos_oro/e2/publico/indicadores_farmacias_zona.csv` (E2)

Una fila por municipio de Colima. Sale de `src/e2/ejecutar_e2.py`. Más detalle en
`docs/E2/ENTREGA.md` y `docs/E2/fuentes-denue.md`.

| Columna | Tipo | Descripción |
|---|---|---|
| `zona_codigo` | texto de 5 dígitos | Clave INEGI del municipio (`06001`). Clave única |
| `municipio` | texto | Nombre oficial del municipio |
| `pob_total` | entero | Población total según el Marco Geoestadístico |
| `farmacias_464111` | entero | Farmacias sin minisúper (SCIAN 464111) en el DENUE |
| `farmacias_464112` | entero | Farmacias con minisúper (SCIAN 464112) |
| `farmacias_total` | entero | Suma de las dos anteriores |
| `estado_query` | categoría | `completo` si la consulta del DENUE respondió para la zona; si no, los conteos quedan faltantes, no en cero |
| `area_km2` | decimal | Área del municipio calculada en `EPSG:6933` |
| `farmacias_por_km2` | decimal | `farmacias_total / area_km2` |
| `denue_edicion` | texto | Edición del DENUE (`05/2026`) |
| `denue_query_id` | texto | SHA-256 de los parámetros públicos de la consulta |
| `denue_sha256`, `denue_zip_sha256` | texto | SHA-256 del CSV agregado y del ZIP de origen |
| `denue_ingestado_en` | fecha-hora UTC | Momento de la ingesta |
| `marco_version` | texto | Versión del Marco Geoestadístico (`2025-12`) |
| `marco_sha256`, `marco_fuente_sha256` | texto | SHA-256 del GeoJSON guardado y de la respuesta original |
| `transformacion_version` | texto | Versión de la transformación (`e2-v1`) |

## `datos_oro/e3/matriz_multivariada.csv` (E3)

Una fila por insumo × unidad × turno × semana ISO completa (480 filas). Sale de
`src/e3/multivariado.py` a partir del inventario **sintético** de Plata. Las siete
variables numéricas son la matriz del PCA y del MANOVA (`docs/E3/multivariado.md`).

| Columna | Tipo | Descripción |
|---|---|---|
| `insumo_id`, `unidad_id`, `turno`, `anio`, `semana` | texto / entero | Clave única. Semana ISO; sólo semanas con 7 días |
| `familia` | categoría | `medicamento` o `material_curacion` |
| `insumo_nombre` | texto | Nombre genérico del insumo |
| `dias` | entero | Días con registro en la semana (siempre 7) |
| `es_sintetico` | 0/1 | Siempre 1 |
| `consumo_medio` | decimal | Media del consumo por turno en la semana (piezas) |
| `cv_consumo` | decimal | Coeficiente de variación del consumo: desviación estándar / media (0 si la media es 0) |
| `pacientes_medio` | decimal | Media de pacientes atendidos por turno |
| `carga_por_personal` | decimal | Media de pacientes por persona de personal disponible |
| `consumo_por_paciente` | decimal | Consumo total / pacientes totales de la semana |
| `cobertura_mediana_dias` | decimal | Mediana de `dias_cobertura` de Plata en la semana |
| `tasa_desabasto` | decimal 0–1 | Fracción de turnos de la semana con desabasto |
