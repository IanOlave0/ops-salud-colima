# Relatoría — E3 · TRUSTED DATA LAB

**Equipo:** Ian Olave y Carlos Ramirez · **Datos:** inventario sintético
(`es_sintetico=1`) y fuentes públicas · **Tag:** `e3` (`a075b20`, 3-dic-2026).
Redactada el 4-dic-2026, después del tag.

## 1. ¿Qué nos propusimos?

Reducir el tiempo y la memoria del pipeline de limpieza respecto al tag `e2` sin
cambiar sus salidas (mismo SHA-256), y medir y reducir sus errores contra la
verdad conocida del generador (semilla 42 para desarrollo, 43 a 47 para
validación). Además, publicar el dataset con licencia y datasheet.

## 2. ¿Qué hicimos?

| Fecha (2026) | Actividad | Quién |
|---|---|---|
| 1-dic | Optimización medida del pipeline (PR #1) | Ian |
| 1 y 2-dic | Evaluador de errores, métricas base y datasheet; correcciones tras la revisión (PR #2) | Carlos; revisó Ian |
| 2-dic | Documentación de la optimización (PR #3), regla de atípicos de consumo (PR #4), análisis multivariado (PR #5) | Ian |
| 2-dic | Cierre: métricas regeneradas, dataset, datasheet corregido y ficha (PR #6) | Ian |
| 3-dic | Registros PSP (PR #7), entregables de Calidad (PR #10), experimento factorial (PR #8) y pronóstico (PR #9); tag `e3` | Ian |
| 4-dic | Firma del Quality Lead (PR #11) | Carlos |
| 4-dic | Actualización de textos de calidad (PR #12) y rediseño del tablero (PR #13) | Ian; aprobó Carlos |
| 4-dic | Horas PSP declaradas (PR #14, **abierto** al redactar) | Carlos |

**Resultados.** Con 216 000 filas, el pipeline pasó de 12.33 a 6.76 s (−45 %) y de
445 a 346 MB (−22 %), con salidas idénticas. Después, la regla de consumo (un
cambio de salida intencional) bajó los falsos positivos de `atipico_consumo` en
validación de 39.8 a 32.2 por semilla (−19 %).

## 3. ¿Qué decidimos y por qué?

**Validar contra una verdad conocida con `evaluar_errores.py`.** Que dos salidas
sean iguales prueba que la optimización no cambió resultados, pero no que sean
correctos. El evaluador compara Plata con la verdad del generador (MAE, RMSE,
precisión, exhaustividad, F1 y falsos positivos), por semilla, y con `--src`
permite medir la versión anterior y la actual. La equivalencia byte a byte se
comprobó aparte, con `src/e3/benchmark.py` y `tests/test_e3_equivalencia.py`.

**No marcar como atípico el consumo limitado por stock (PR #4).** El pipeline
subía en `consumo_analisis` consumos que eran bajos porque el insumo se había
agotado, es decir, borraba la señal que queremos predecir. Excluir esas filas
también del cálculo de límites empeoraba el resultado (en la semilla 45, los
falsos positivos subían de 32 a 52), así que sólo se dejan de marcar y recortar.
Las filas con desabasto alteradas bajaron de 38 a 0.

## 4. ¿Qué salió mal y cómo lo corregimos?

| Problema | Corrección | Evidencia |
|---|---|---|
| El datasheet se subió vacío (0 bytes) | La revisión lo bloqueó; Carlos lo completó y Ian lo alineó después con el dataset publicado | PR #2 y #6 |
| El evaluador no medía falsos positivos de consumo, saltaba sin avisar las semillas fallidas y sólo guardaba promedios | Se agregó la métrica, se corrigió el manejo de la falla y se guardan resultados por semilla y de validación | PR #2 |
| Las métricas "antes" y "después" salían idénticas: ambas usaban el código actual | Se regeneraron con un *worktree* del tag `e2` (commit `b4fa4bb`) | PR #6 |
| Falsos positivos de atípicos de consumo | Regla nueva: −19 %. **Quedan 32.2 por semilla**, en su mayoría consumos altos que no tocamos para no ajustar el umbral al generador | PR #4 |
| La primera versión vectorizada subió la memoria de 446 a 547 MB, y `ru_maxrss` inflaba la medición | Mensajes sólo para filas rechazadas, CSV por bloques y medición con `VmHWM` | PR #1 y #3 |
| AI-09: registros PSP incompletos; las horas de E1 a E3 no se anotaron en su momento | Formato único y reconstrucción desde Git (PR #7); revisión de Carlos (PR #11 y #12); Carlos declaró después 8.5 h (PR #14, sin fusionar) | `docs/E3/calidad/cierre-auditoria.md` |

**AI-09 sigue parcial:** las horas de Ian son una reconstrucción (cota inferior),
las de Carlos se anotaron después del trabajo y no hubo estimaciones.

## 5. ¿Qué aprendimos de cada materia?

**Ingeniería de Datos.** Optimizar exige medir antes y después con las mismas
entradas y demostrar que el dato no cambió. Al perfilar vimos que la validación
fila por fila y el tratamiento de atípicos concentraban gran parte del tiempo; en
x60, la etapa de atípicos bajó de 7.48 a 0.14 s con perfilador. También que
publicar es parte del pipeline: `dataset/` sale de un script que sólo acepta
filas sintéticas y escribe un manifiesto con huellas.

**Análisis Estadístico.** Una sola cifra no basta. Separar desarrollo y
validación permitió sostener la mejora fuera de la semilla 42, y medir falsos
positivos mostró un error que el F1 de atípicos de pacientes (0.894, sin cambio)
no reflejaba. En el análisis multivariado (PCA, MANOVA y PERMANOVA), el turno
cambió el perfil operativo pero no el riesgo de desabasto. Como los datos son
sintéticos, esto valida el método, no describe una clínica.

**Calidad en Sistemas de Información.** La revisión encontró lo que el autor no
vio: el datasheet vacío se detectó en el PR #2 antes de fusionar. En cambio,
varios PR entraron sin aprobación registrada (hallazgo AI-11) y el registro PSP
se dejó para después. En E4 queremos estimar antes de empezar, anotar el tiempo
el mismo día y revisar cada PR.

## 6. Evidencias

- Evaluador: [`src/e3/evaluar_errores.py`](../src/e3/evaluar_errores.py)
- Datasheet: [`docs/E3/datasheet.md`](E3/datasheet.md)
- Errores antes y después: [`e2.json`](E3/errores/e2.json) y [`e3.json`](E3/errores/e3.json)
- Optimización: [`docs/E3/optimizacion.md`](E3/optimizacion.md)
- Multivariado: [`docs/E3/multivariado.md`](E3/multivariado.md)
- Calidad: [`cierre-auditoria.md`](E3/calidad/cierre-auditoria.md),
  [`retrospectiva-psp.md`](E3/calidad/retrospectiva-psp.md) y
  [`resumen_psp.md`](../calidad/resumen_psp.md)

**Límites.** La autorización para usar registros reales sigue en trámite; ningún
dato real se ha usado.

## 7. Declaración de uso de IA

Se usó **Claude Code (Anthropic)** como asistente en **programación, pruebas y
redacción**: perfilado del pipeline, código y pruebas, revisión de PR y
documentación, incluida esta relatoría. El equipo tomó las decisiones y responde
por el contenido.
