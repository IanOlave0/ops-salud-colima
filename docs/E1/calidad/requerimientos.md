# Requerimientos verificables del observatorio

Versión 1.0, 3 de diciembre de 2026. Escritos después de E3 a partir de lo que el
sistema ya hace y de lo que promete la propuesta de E0 (hallazgo AI-01). Revisada
por Carlos Ramírez (Quality Lead) el 2026-12-03.

## Cómo se revisaron

Cada requerimiento se revisó contra cuatro características:

- **Necesario:** si se quita, un usuario o una regla del proyecto queda sin atender.
- **No ambiguo:** tiene un umbral o una condición que no admite dos lecturas.
- **Verificable:** hay una prueba, un comando o una medición que dice sí o no.
- **Rastreable:** se sabe de dónde viene (propuesta, rúbrica, ley o cliente) y dónde se comprueba.

Tres requerimientos de la propuesta original no pasaban la revisión y se
reescribieron:

| Versión original (E0) | Problema | Versión revisada |
|---|---|---|
| "El sistema debe capturar los datos de forma confiable" | Ambiguo: no dice cuánto | RNF-01: disponibilidad ≥ 95 % medida con A = MTBF / (MTBF + MTTR) |
| "Los datos deben ser de calidad" | No verificable | RD-01 a RD-04: completitud, exactitud, consistencia y trazabilidad con umbral |
| "Se protegerán los datos personales" | No dice cómo se comprueba | RNF-04: cero columnas con datos personales en Oro y cero secretos en el historial |

**Origen:** P = propuesta E0 · G = guía del proyecto · L = LFPDPPP · C = entrevista con la informante (cliente).

## Requerimientos funcionales

| ID | Requerimiento | Origen | Comprobación |
|---|---|---|---|
| RF-01 | La captura Bronce corre sola una vez al día y guarda la serie de dengue de la DGE y la de clima de Open-Meteo, cada fila con su URL y su fecha de extracción | P §4, G E0 | `bronce.yml` programado; columnas `url` y `extraido_en` en `datos_crudos/*.csv`; `src/calidad/fiabilidad.py` |
| RF-02 | La capa Bronce tiene al menos 36 periodos por serie; si no, la corrida falla | G E0 | `python src/validar.py` (paso del flujo `bronce.yml`) |
| RF-03 | Todo registro que no cumple esquema, tipos, rangos, unicidad o reglas de negocio va a cuarentena con su motivo y no llega a Plata | G E1 | `test_no_publica_invalidos_y_los_manda_a_cuarentena`, `test_valida_y_gemela_invalida_van_a_cuarentena`, `tests/test_e3_equivalencia.py` (41 motivos) |
| RF-04 | Los faltantes se marcan con una bandera antes de imputar y el valor original se conserva | G E1 | `test_marca_faltantes_antes_de_imputar`, `test_imputacion_documentada_y_banderas` |
| RF-05 | Los atípicos se marcan y se tratan en una columna aparte, sin eliminar la fila | G E1 | `test_atipicos_marcados_y_tratados_sin_eliminar` |
| RF-06 | Las fuentes públicas se integran por `(anio, semana)`; los duplicados se resuelven con la extracción más reciente | G E1 | `test_resuelve_duplicados_con_extraido_en_mas_reciente`, `test_filtra_colima_y_ordena_semanas` |
| RF-07 | Oro tiene una fila por semana (E1), una por municipio (E2) y una por insumo × unidad × turno × semana (E3) | G E1–E3 | `test_oro_agrega_una_fila_por_semana`, `test_oro_tiene_una_fila_por_zona_y_columnas_de_linaje`; regla de unicidad en `src/calidad/iso25012.py` |
| RF-08 | Cada fila de Oro se puede rastrear a su fuente y su fecha de captura | G E2 | `test_rechaza_linaje_incompleto`; trazabilidad = 100 % en `docs/E2/calidad/iso25012.json` |
| RF-09 | Un conteo faltante del DENUE queda faltante; nunca se rellena con cero | P E2 | `test_respuesta_incompleta_no_se_convierte_en_cero`, `test_actividad_faltante_no_se_rellena_como_cero` |
| RF-10 | El dataset publicado coincide byte a byte con su manifiesto SHA-256 | G E3 | `python src/e3/publicar_dataset.py --verificar` (CI, job `puerta-datos`) |
| RF-11 | El tablero muestra el pronóstico con su intervalo y el mapa de componentes principales con su interpretación | G E1, E3 | Revisión manual de `tablero/` antes de cada entrega |

## Requerimientos no funcionales

| ID | Requerimiento | Origen | Comprobación |
|---|---|---|---|
| RNF-01 | Disponibilidad de la captura ≥ 95 % en los últimos 14 días, con A = MTBF / (MTBF + MTTR) y latencia ≤ 24 h por ranura diaria | P OC-3, G Sello | `python src/calidad/fiabilidad.py` → `docs/E1/calidad/fiabilidad.json` |
| RNF-02 | Cualquier persona que clone el repositorio regenera Plata, Oro y el dataset con los mismos SHA-256 | G reglas | CI, job `puerta-datos` (corre en una máquina limpia); `test_reproducibilidad_byte_a_byte` |
| RNF-03 | El pipeline nunca modifica la capa Bronce | G E1 | `test_bronce_intacto_byte_a_byte`; `bronce_intacto: true` en el reporte |
| RNF-04 | Cero columnas con datos personales en Oro y cero secretos en el historial de Git | L, G E1 | `iso25012.py` (conformidad) y `gitleaks git` en CI |
| RNF-05 | Cero vulnerabilidades conocidas sin atender en las dependencias | G E1 | `pip-audit -r requirements-e3.txt` en CI |
| RNF-06 | Cobertura de pruebas ≥ 60 % de las líneas de `src/` | G Sello | `coverage report --fail-under=60` en CI |
| RNF-07 | El código pasa el linter sin avisos | G E1 | `ruff check src tests` en CI |
| RNF-08 | El pipeline de inventario procesa 3 600 filas en menos de 1 s en una laptop | P E2 (experimento) | `docs/E3/benchmark/e3.json`: mediana 0.17 s |
| RNF-09 | Los registros reales de la unidad nunca se escriben en un archivo versionado | L, C | `.gitignore`; `test_rechaza_inventario_no_sintetico_sin_escribir`; revisión de PR (lista §5 del plan SQA) |
| RNF-10 | Cada script ejecutable explica su uso con `--help` sin ejecutar nada | G E1 (mantenibilidad) | Medición en `docs/E2/calidad/iso25010.md` (capacidad de interacción) |

## Requerimientos de datos (ISO/IEC 25012)

| ID | Requerimiento | Origen | Comprobación |
|---|---|---|---|
| RD-01 | Completitud de celdas de cada tabla Oro ≥ 95 % | G Sello | `iso25012.py --minimo-completitud 0.95` en CI |
| RD-02 | Exactitud de extracción del dengue = 100 % en 3 semanas × 5 entidades | P OC-2 | `calidad/auditoria_exactitud_dengue.csv` contra Bronce |
| RD-03 | Cobertura de semanas ≥ 95 % de las publicadas por la DGE | P OC-1 | `semanas_oro_vs_publicadas` en `iso25012.json` |
| RD-04 | Cero violaciones de las reglas de consistencia (sumas, rangos, claves únicas) | G E1 | `iso25012.py`, sección consistencia |

## Estado al 3 de diciembre de 2026

| Requerimientos | Cumplen | No cumplen | Sin comprobación automática |
|---|---|---|---|
| 25 | 24 | 0 | 1 (RF-11, revisión manual) |

RNF-01 cumple con la fórmula de disponibilidad (99.3 %), pero el cumplimiento por
ranura diaria en los últimos 14 días es 92.9 % (13 de 14). Ver `fiabilidad.md`.
