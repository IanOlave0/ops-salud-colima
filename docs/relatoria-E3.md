# Relatoría E3 · Observatorio de presión operativa en salud de primer nivel, Colima

Equipo: Ian Olave y Carlos Ramirez · Periodo: 23-nov al 4-dic-2026 (trabajo
registrado de E3: 1 y 2-dic) · Tag `e3`: `a075b20`, 3-dic (la fecha límite era el
30-nov). Esta versión se redactó el 4-dic, después del tag.

## 1. Qué nos propusimos

Reducir tiempo, memoria y errores del pipeline de limpieza respecto al tag `e2`,
publicar el dataset con licencia y datasheet, y comparar turnos, familias y
unidades con PCA y MANOVA.

## 2. Qué hicimos

| Fecha | Actividad | Responsable | Horas |
|---|---|---|---|
| 1-dic | Optimización y arnés de medición (PR #1) | Ian | 0.50 |
| 1-dic | Evaluador de errores y métricas base (PR #2) | Carlos | 1.50 |
| 2-dic | Correcciones tras la revisión y métricas de validación (PR #2) | Carlos | 2.25 |
| 2-dic | Documentación, regla de consumo, multivariado, dataset, datasheet, ficha y tablero (PR #3 a #6) | Ian | 2.82 |
| 3-dic | PSP y Calidad (PR #7 y #10), experimento (#8), pronóstico (#9), tag | Ian | sin registro en E3 |
| 4-dic | Firma (PR #11), textos (#12), tablero (#13), horas PSP (#14) | Carlos e Ian | sin registro en E3 |

Totales registrados: Carlos 3.75 h e Ian 3.32 h. Las de Carlos se declararon
después del trabajo; las de Ian se reconstruyeron desde Git y son una cota
inferior ([Carlos](../calidad/tiempo-carlos.csv), [Ian](../calidad/tiempo-ian.csv)).

**Resultados.** Con 216 000 filas: de 12.33 a 6.76 s (−45 %) y de 445 a 346 MB
(−22 %), con salidas idénticas. Después, un cambio de salida intencional bajó los
falsos positivos de `atipico_consumo` en validación de 39.8 a 32.2 por semilla
(−19 %). PC1 y PC2 explican 71.2 % de la varianza.

## 3. Qué decidimos y por qué

| Decisión | Por qué | Alternativa descartada |
|---|---|---|
| Medir errores contra la verdad del generador con `evaluar_errores.py` (semilla 42 para desarrollo, 43 a 47 para validación) | Salidas iguales prueban que nada cambió, no que sean correctas. La equivalencia se comprueba aparte con SHA-256 | Guardar sólo promedios, que ocultan la variación por semilla |
| No marcar ni recortar el consumo limitado por stock | Subirlo borraba la señal de desabasto; las filas alteradas bajaron de 38 a 0 | Excluir esas filas también de los límites: en la semilla 45 los falsos positivos subían de 32 a 52 |
| Reportar Pillai como estadístico principal y confirmar con PERMANOVA | La prueba de Mardia rechazó la normalidad multivariada | Basarse en Wilks suponiendo normalidad |

## 4. Qué salió mal y cómo lo corregimos

El número es el del registro de defectos de cada integrante
([Carlos](../calidad/defectos-carlos.csv), [Ian](../calidad/defectos-ian.csv)).

| Defecto | Problema | Corrección |
|---|---|---|
| Carlos #11 | El datasheet se subió vacío (0 bytes) | Detectado al revisar el PR #2; se completó |
| Carlos #12 a #14 | Faltaba la tasa de falsos positivos, una semilla fallida se saltaba sin avisar y sólo había promedios | Corregidos en el PR #2 |
| Carlos #18 | Las métricas "antes" y "después" salían idénticas: ambas usaban el código actual | Ian las regeneró con un *worktree* del tag `e2` (`b4fa4bb`) |
| Ian #13 y #14 | La memoria subió de 446 a 547 MB y `ru_maxrss` inflaba la medición | Mensajes sólo para filas rechazadas, CSV por bloques y `VmHWM` |
| Ian #15 | El consumo con desabasto se marcaba como atípico (venía de E1) | Regla nueva (PR #4). Quedan 32.2 falsos positivos por semilla |
| Ian #19 (15 min) y #17 (10 min) | Etiquetas encimadas en el biplot y Box's M infinito | Se combinaron flechas; Box's M por turno y "no aplicable" |

**Sigue mal.** La entrega se etiquetó tres días tarde. El hallazgo AI-09 (registros
PSP) sigue parcial y no hubo estimaciones de tiempo. No hubo auditoría cruzada.

## 5. Qué aprendimos

### Ingeniería de Datos
Optimizar exige medir antes y después con las mismas entradas y demostrar que el
dato no cambió. Perfilando vimos que la etapa de atípicos pesaba mucho: en x60
bajó de 7.48 a 0.14 s con perfilador. Publicar también es parte del pipeline:
`dataset/` sólo acepta filas sintéticas y lleva un manifiesto con huellas.

### Análisis Estadístico
Los supuestos deciden qué se puede reportar: al fallar la normalidad usamos Pillai
y PERMANOVA. El turno cambió el perfil operativo, pero no el riesgo de desabasto.
Como los datos son sintéticos, esto valida el método y no describe una clínica.

### Calidad en los Sistemas de Información
La revisión encontró lo que el autor no vio: el datasheet vacío se detuvo antes de
fusionar. En cambio, varios PR entraron sin aprobación registrada (AI-11) y el
tiempo no se anotó el mismo día. Toca estimar antes, registrar al momento y
revisar cada PR.

## 6. Evidencias

- Commits: optimización [`73e532c`](https://github.com/IanOlave0/ops-salud-colima/commit/73e532c),
  evaluador [`0f8bf31`](https://github.com/IanOlave0/ops-salud-colima/commit/0f8bf31),
  regla de consumo [`2809738`](https://github.com/IanOlave0/ops-salud-colima/commit/2809738),
  multivariado [`dc37f42`](https://github.com/IanOlave0/ops-salud-colima/commit/dc37f42)
- Código y datos: [`evaluar_errores.py`](../src/e3/evaluar_errores.py),
  [`e2.json`](E3/errores/e2.json), [`e3.json`](E3/errores/e3.json),
  [datasheet](E3/datasheet.md), [optimización](E3/optimizacion.md)
- Notebook: [`e3_multivariado.ipynb`](../laboratorio/e3_multivariado.ipynb)
- Capturas: [biplot](E3/figuras/biplot.png), [Q-Q](E3/figuras/qq_mahalanobis.png),
  [tablero](E3/figuras/tablero_e3.png)

## Uso de IA generativa

**Claude Code (Anthropic)**, para asistencia en programación, pruebas, revisión de
PR y redacción, incluida esta relatoría. El equipo decide y responde por el
contenido.
