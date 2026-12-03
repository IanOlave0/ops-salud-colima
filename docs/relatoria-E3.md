# Relatoría — E3

## 1. Punto de partida

E3 pedía optimizar el pipeline con mediciones, publicar un dataset limpio con su
ficha y documentar la etapa. Los registros reales de inventario no iban a llegar
a tiempo: la autorización con el IMSS seguía en trámite. Se decidió hacer toda
la entrega con el inventario sintético y las fuentes públicas, y dejar el
pipeline listo para cuando llegue la autorización.

## 2. Medir antes de optimizar

Antes de cambiar código se perfiló el pipeline de limpieza con un sintético de
216 000 filas. Tres etapas concentraban casi todo el tiempo:

- la validación, que recorría cada fila en Python;
- el tratamiento de atípicos, que recorría cada grupo con `.loc`;
- la escritura de los CSV.

Para el "antes" se usó un worktree del tag `e2`, así que las dos versiones se
miden con las mismas entradas y el mismo arnés (`src/e3/benchmark.py`).

## 3. Optimizar sin cambiar resultados

La regla fue que la optimización no podía cambiar ni un byte de las salidas.
Para comprobarlo:

- el benchmark guarda el SHA-256 de cada salida;
- durante el desarrollo se comparó la validación vieja contra la nueva en 302
  entradas corruptas al azar, y los atípicos en 400 casos;
- `tests/test_e3_equivalencia.py` deja fija la comparación.

Hubo dos tropiezos:

- **La memoria subió.** La primera versión vectorizada era más rápida, pero
  subía la memoria de 446 a 547 MB, porque armaba los textos de error para todas
  las filas y formateaba el CSV completo de una vez. Se corrigió armando los
  mensajes sólo para las filas rechazadas y escribiendo el CSV por bloques. El
  resultado final quedó en 346 MB.
- **La medición de memoria estaba inflada.** `ru_maxrss` hereda en Linux el pico
  del proceso padre. Se cambió a `VmHWM` antes de tomar las mediciones finales.

Resultado con 216 000 filas: de 12.3 a 6.8 s (−45 %) y de 445 a 346 MB (−22 %),
con salidas idénticas.

## 4. Reducción de errores

El generador no inyecta atípicos en el consumo, así que toda marca de
`atipico_consumo` es un falso positivo. Al revisarlas aparecieron dos grupos:

- **Consumos bajos en filas con desabasto.** El insumo se había agotado y el
  pipeline subía ese consumo en `consumo_analisis`. Es decir, borraba la señal
  que el proyecto quiere predecir.
- **Consumos altos legítimos.** Vienen de la variación natural de la demanda.

La primera corrección sacaba las filas sin stock también del cálculo de los
límites, pero salió peor: la dispersión se achicaba y aparecían más falsos
positivos (en la semilla 45 subieron de 32 a 52). La versión final calcula los
límites igual que antes y sólo deja de marcar y recortar esas filas.

En las semillas de validación, los falsos positivos bajaron de 39.8 a 32.2 por
semilla (−19 %) y las filas con desabasto alteradas de 38 a 0. Las demás
métricas no cambiaron. Los consumos altos no se tocaron: distinguirlos
requeriría ajustar el umbral al generador.

## 5. Evaluador de errores y revisión

Carlos escribió `src/e3/evaluar_errores.py`. En la revisión se pidieron cuatro
cambios:

- el datasheet estaba vacío;
- faltaba la métrica de falsos positivos de consumo;
- una semilla con falla se saltaba sin avisar;
- sólo se guardaban promedios.

Carlos los atendió.

Al cerrar la etapa se notó que las métricas fusionadas de "e2" y de la versión
optimizada salían idénticas, porque las dos se habían corrido con el código
actual. Se regeneraron con el worktree del tag `e2` y con el código final, y se
quitaron los archivos sustituidos. La lección: cuando se comparan versiones, hay
que registrar de dónde salió el código de cada una.

## 6. Dataset y licencias

Plata y Oro están fuera de Git para que los datos reales nunca se suban por
error. Por eso, antes de E3 un profesor podía regenerar el dataset, pero no
verlo publicado. Se creó una carpeta aparte, `dataset/`, que llena
`src/e3/publicar_dataset.py`. El script sólo acepta filas sintéticas, sin
cuarentena y con columnas revisadas, y escribe un manifiesto con huellas
SHA-256.

Los términos de cada fuente se revisaron en su página oficial. Open-Meteo
publica sus datos bajo CC BY 4.0. El INEGI y la DGE permiten el libre uso con
atribución, pero con sus propios términos. Por eso la licencia va por partes:
lo propio bajo CC BY 4.0 y los datos de terceros con sus términos de origen.

## 7. Datasheet

La primera versión de Carlos tenía la estructura de Gebru et al. Se corrigió
para que describiera el dataset publicado:

- el dataset es la semilla 42; las semillas 43 a 47 son sólo de evaluación;
- el DENUE vino de la descarga masiva, no del API;
- se agregó la regla nueva de atípicos;
- la licencia quedó por partes;
- se completaron las cifras reales y se quitaron los campos sin llenar.

## 8. Análisis multivariado

Ian hizo el análisis multivariado (PR #5, `docs/E3/multivariado.md`), con PCA,
MANOVA, PERMANOVA y análisis discriminante sobre la Plata sintética. En
resumen:

- el turno cambia el perfil operativo, pero no el riesgo;
- la familia tiene un efecto pequeño;
- la unidad no muestra diferencia;
- el riesgo vive en su propio eje, ligado a la cobertura de cada insumo.

Igual que el resto de E3, esto valida el método; no describe una clínica real.

## 9. Aporte de Carlos

Carlos escribió el evaluador de errores con sus pruebas, la primera versión del
datasheet y revisó los PR de optimización. El evaluador es la base de la
sección de reducción de errores.

## 10. Autorización

La solicitud para usar registros de una unidad del IMSS en Colima sigue en
trámite. La gestión formal la lleva el profesor, con las cartas y el compromiso
de confidencialidad ya redactados. Ningún dato real se ha usado.

## 11. Uso de asistente de IA

Se usó **Claude Code (Anthropic)** como asistente para perfilar el pipeline,
escribir código y pruebas, revisar PR y redactar documentación. Las decisiones
(qué optimizar, qué regla de atípicos adoptar, cómo licenciar y qué publicar)
las tomó el equipo, que revisó cada cambio y responde por el contenido.

## 12. Lecciones y qué sigue

- **Medir antes y después con el mismo arnés,** y guardar las huellas de las
  salidas, evitó optimizar a ciegas y detectó a tiempo la subida de memoria.
- **Una métrica contra la verdad conocida** convirtió una sospecha (marcas raras
  de consumo) en un cambio medible y defendible.
- **Cuando lleguen los datos reales,** el esquema tendrá que adaptarse:
  - más unidades y un periodo de dos meses;
  - conteo por cajas;
  - campos de cantidad requerida, no surtida y solicitada.

  El pipeline, las pruebas y los candados de publicación ya están listos para
  ese cambio.
