# Auditoría interna con ISO/IEC 25010 e ISO/IEC 25012

| Dato | Valor |
|---|---|
| Objeto auditado | Observatorio en su estado de la etiqueta `e1` (13 de noviembre de 2026), como pide la guía. Los hallazgos que aparecieron después se auditaron sobre `main` (`6c1a6b6`, 3 de diciembre) |
| Criterios | ISO/IEC 25010:2023, ISO/IEC 25012:2008, rúbrica de Calidad E1 y objetivos OC-1 a OC-3 de E0 |
| Fecha | 3 de diciembre de 2026 |
| Preparó | Ian Olave, con asistencia de Claude Code (asistente de IA) para correr las mediciones y redactar |
| Revisa y firma | Carlos Ramírez (Quality Lead): revisado el 2026-12-03 |

## Por qué es una auditoría interna

La guía pedía una **auditoría cruzada**: otro equipo auditaba nuestro observatorio
y nosotros el suyo, del 19 al 23 de noviembre. **No se hizo.** No recibimos reporte
de otro equipo ni auditamos a otro. Para no dejar el sistema sin revisar, hicimos
una autoauditoría con las mismas normas y el mismo formato de hallazgos.

Una autoauditoría no es independiente: quien audita escribió buena parte del
código. Para reducir ese sesgo, cada hallazgo se apoya en una medición o en un
archivo que cualquiera puede revisar, y la firma final es de Carlos, que no escribió
las partes auditadas de Ian.

## Clasificación

- **Crítico:** publica datos falsos o personales, o deja al sistema sin capturar.
- **Mayor:** incumple un requisito, un objetivo de calidad o un criterio de la rúbrica, o vuelve engañoso un resultado.
- **Menor:** afecta la forma, la documentación o la facilidad de mantenimiento.

## Resumen

| Severidad | Hallazgos |
|---|---|
| Crítico | 0 |
| Mayor | 6 |
| Menor | 5 |

## Hallazgos

### AI-01 · Mayor · Los entregables de Calidad E1 no existían

- **Evidencia:** en `e1` no hay plan SQA, requerimientos, medición de fiabilidad ni revisión de seguridad. `git ls-tree -r --name-only e1` sólo muestra los registros PSP de E0 en `calidad/`.
- **Criterio:** rúbrica de Calidad E1 (fiabilidad 25, seguridad 15, requerimientos 10, plan SQA 25, CI 15).
- **Recomendación:** escribir el plan SQA con IEEE 730, medir fiabilidad con la bitácora real y correr gitleaks y pip-audit.

### AI-02 · Mayor · No había integración continua y `main` no está protegida

- **Evidencia:** en `e1` el único flujo es `bronce.yml`. El flujo de pruebas se agregó el 30 de noviembre (`30080b5`), después de `e2`, y sólo corría las pruebas. La API de GitHub responde *Branch not protected* para `main`.
- **Criterio:** puerta 2 de la guía (pruebas, linter, cobertura mínima y secretos en cada push); ISO/IEC 25010, mantenibilidad (capacidad de prueba).
- **Recomendación:** CI con linter, cobertura mínima, puerta de datos y seguridad en cada push; proteger `main` exigiendo el CI en verde.

### AI-03 · Mayor · `riesgo_dengue` no informa nada

- **Evidencia:** `src/integrar_publicos.py` (línea 327, igual en `e1`) clasifica `probables_2026`, un conteo **acumulado**. En Oro, 43 de 45 semanas salen `alto`; desde la semana 3 todas.
- **Criterio:** ISO/IEC 25010, adecuación funcional (corrección); ISO/IEC 25012, exactitud semántica.
- **Recomendación:** clasificar los casos nuevos de la semana (diferencia del acumulado) y regenerar el dataset y su manifiesto.
- **Estado:** cerrado el 3 de diciembre; ver `docs/E3/calidad/cierre-auditoria.md`.

### AI-04 · Menor · Ocho columnas de Oro sin diccionario

- **Evidencia:** `python src/calidad/iso25012.py` encontró 36 de 44 columnas Oro documentadas. Faltaban las siete variables de `matriz_multivariada.csv` y `dias`.
- **Criterio:** ISO/IEC 25012, comprensibilidad; rúbrica de Ing. de Datos E1 (diccionario de Oro).
- **Recomendación:** un diccionario único de la capa Oro.

### AI-05 · Mayor · La captura se ejecuta con 8 h de retraso y perdió una ranura

- **Evidencia:** `docs/E1/calidad/fiabilidad.md`. Latencia mediana 8.0 h para un cron a las 13:00 UTC. La ranura del 2 de diciembre no se atendió en 24 h. Cumplimiento por ranura en 14 días: 92.9 %.
- **Criterio:** OC-3 (latencia ≤ 24 h) y criterio de disponibilidad del Sello TDL.
- **Recomendación:** mover el cron fuera de la hora en punto y agregar una corrida de respaldo.

### AI-06 · Menor · `extract_clima.py --help` ejecuta la captura completa

- **Evidencia:** al medir la capacidad de interacción, `python src/extract_clima.py --help` consultó la API de Open-Meteo y reescribió el CSV de Bronce (con el mismo contenido). `validar.py` tampoco aceptaba opciones. 15 de 17 scripts tenían `--help`.
- **Criterio:** ISO/IEC 25010, capacidad de interacción (protección contra errores del usuario).
- **Recomendación:** `argparse` en todos los scripts ejecutables.

### AI-07 · Mayor · El objetivo OC-2 (exactitud) nunca se midió

- **Evidencia:** `docs/E0/propuesta.md` §6 dice "Pendiente de auditoría". Sigue así en `e1` y `e2`.
- **Criterio:** objetivos de calidad de E0; ISO/IEC 25012, exactitud.
- **Recomendación:** comparar a mano 3 semanas × 5 entidades contra los PDF oficiales.

### AI-08 · Menor · Funciones de validación demasiado complejas

- **Evidencia:** `radon cc`: `_validar_plata_detalle` complejidad 64 (F); `_validar_y_separar` 33 (E); `_validar_generica` 28 (D). Índice de mantenibilidad de `preprocesar_inventario.py`: C.
- **Criterio:** ISO/IEC 25010, mantenibilidad (modificabilidad, analizabilidad).
- **Recomendación:** dividir la validación en una función por regla. El archivo tiene 87 % de cobertura, así que se puede hacer con red de seguridad.

### AI-09 · Mayor · Registros PSP incompletos

- **Evidencia:** en `e1`, `calidad/tiempo-ian.csv` y `defectos-ian.csv` sólo tienen filas del 9 de noviembre (E0). No hay estimaciones de tiempo en ninguna entrega.
- **Criterio:** PSP (registros individuales); rúbrica de Calidad E3 (retrospectiva con datos propios).
- **Recomendación:** reconstruir lo que se pueda desde Git, marcado como reconstruido, y registrar tiempo y estimaciones desde E4.

### AI-10 · Menor · README desactualizado

- **Evidencia:** en `e1` el README decía "Entrega **E0**". En `main` dice "E0–E2" aunque E3 ya está fusionada.
- **Criterio:** ISO/IEC 25010, capacidad de interacción (reconocimiento de adecuación).
- **Recomendación:** actualizar el README al cerrar cada entrega (punto 5 de la lista de revisión del plan SQA).

### AI-11 · Menor · PR fusionados sin revisión

- **Evidencia:** de los 6 PR fusionados, 2 tienen una revisión registrada en GitHub (#2 y #4). Los PR #1, #3, #5 y #6 de Ian entraron sin aprobación de Carlos.
- **Criterio:** independencia del revisor (plan SQA §3); IEEE 730, revisiones.
- **Recomendación:** exigir una aprobación antes de fusionar (protección de rama, AI-02).

## Lo que la auditoría encontró bien

- La puerta 1 funciona: ningún registro se borra en silencio y cada rechazo lleva motivo (41 motivos probados en `tests/test_e3_equivalencia.py`).
- Exactitud 150 / 150 contra los PDF oficiales; consistencia 12 / 12 reglas; trazabilidad 100 %.
- 25 de 25 ejecuciones de la captura terminaron bien.
- Cero secretos, cero vulnerabilidades y cero datos personales.
- El pipeline se reproduce byte a byte desde un clon limpio.

El cierre de cada hallazgo está en `docs/E3/calidad/cierre-auditoria.md`.
