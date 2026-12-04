# Ficha técnica — Entrega E3

**Proyecto:** Observatorio de presión operativa en salud de primer nivel — Colima
**Equipo:** Ian Olave, Carlos Ramirez
**Capa:** Bronce → Plata → Oro, más el dataset publicado en `dataset/`
**Fuente primaria:** autorización en trámite; el inventario es **sintético**
(`es_sintetico=1`).
**Estado:** E3 entregado con el tag `e3` (`a075b20`, 3 de diciembre de 2026). La firma
de Carlos como Quality Lead (PR #11) y esta actualización llegaron después del tag;
el tag no se movió (plan SQA §9: una etiqueta no se mueve).

## 1. Alcance

E3 cubre los tres puntos de la rúbrica y la pregunta multivariada planteada en
E0:

1. **Optimización medida del pipeline:** antes contra después en tiempo,
   memoria y errores.
2. **Dataset publicado con licencia abierta**, más su ficha (*Datasheet for
   Datasets*).
3. **Ficha de entrega** (este documento) y **relatoría** (`docs/relatoria-E3.md`).
4. **Análisis multivariado:** ¿el riesgo se comporta distinto entre familias de
   insumo, turnos y unidades? (propuesta E0).

## 2. Entregables

| Archivo | Propósito |
|---|---|
| `src/e3/benchmark.py` | Benchmark reproducible: tiempo, memoria y SHA-256 de las salidas de cualquier versión (`--src`) |
| `src/e3/evaluar_errores.py` | Métricas de error contra la verdad del generador (semillas 42 a 47) |
| `src/e3/publicar_dataset.py` | Regenera y verifica `dataset/`, con candados de privacidad |
| `src/e3/multivariado.py`, `laboratorio/e3_multivariado.ipynb` | PCA, MANOVA, PERMANOVA y análisis discriminante |
| `src/preprocesar_inventario.py` | Pipeline optimizado y con la regla nueva de atípicos de consumo |
| `docs/E3/optimizacion.md` | Método, resultados y reproducción de la optimización y la reducción de errores |
| `docs/E3/benchmark/e2.*`, `e3.*` | Mediciones de tiempo y memoria |
| `docs/E3/errores/e2.json`, `e3.json` | Métricas de error por semilla |
| `dataset/` | Tablas limpias, `README.md` (diccionario), `LICENSE.md`, `manifest.json` |
| `docs/E3/datasheet.md` | Ficha del dataset (Gebru et al., 7 secciones) |
| `docs/E3/multivariado.md`, `docs/E3/figuras/` | Método, supuestos, resultados y figuras del análisis multivariado |
| `tablero/` | Sección "Mapa multivariado" del tablero: página estática que sólo lee las salidas de `multivariado.py` (captura en `docs/E3/figuras/tablero_e3.png`) |
| `tests/test_e3_*.py` | 36 pruebas nuevas: equivalencia, regla de consumo, métricas, dataset, multivariado |

## 3. Resultados

### Optimización (tiempo y memoria)

Mediana de 5 corridas en subprocesos nuevos. Las dos versiones se midieron una
tras otra en la misma máquina.

| Filas | Tiempo e2 → E3 | Memoria pico e2 → E3 |
|---|---|---|
| 3 660 (forma de los datos reales) | 0.307 → 0.174 s (−43.3 %) | 79.8 → 78.0 MB |
| 36 000 | 2.059 → 1.190 s (−42.2 %) | 131.8 → 125.0 MB (−5.2 %) |
| 216 000 | 12.331 → 6.758 s (−45.2 %) | 444.9 → 345.9 MB (−22.3 %) |

Las salidas son idénticas byte a byte a las de `e2` en los cuatro tamaños
medidos.

### Reducción de errores

Medida contra la verdad del generador; validación con las semillas 43 a 47.

| Métrica | e2 | E3 |
|---|---|---|
| Falsos positivos de `atipico_consumo` por semilla | 39.8 | 32.2 (−19.1 %) |
| Filas con desabasto alteradas en `consumo_analisis` (total) | 38 | 0 |
| MAE de imputación de consumo / personal | 0 / 0.050 | igual |
| F1 de atípicos de pacientes | 0.894 | igual |
| Falsos positivos de cuarentena | 0 | 0 |

### Dataset publicado

| Archivo | Filas | Columnas |
|---|---|---|
| `inventario_turno_sintetico.csv` | 3 600 | 28 |
| `colima_semanal.csv` | 45 | 41 |
| `farmacias_municipio.csv` | 10 | 18 |

Licencia por partes: lo propio bajo CC BY 4.0 y los valores de terceros con los
términos de su fuente (Open-Meteo, DGE, INEGI).

### Análisis multivariado (resumen de `docs/E3/multivariado.md`)

1. El **turno** cambia mucho el perfil operativo (afluencia, consumo por
   paciente), pero no el riesgo de desabasto.
2. La **familia** tiene un efecto pequeño. En este diseño equivale a
   "paracetamol frente al resto".
3. La **unidad** no muestra diferencia.
4. El **riesgo** vive en su propio eje (PC2): las crisis son semanas puntuales
   de un insumo en una unidad. Para anticiparlas conviene vigilar la cobertura
   del insumo, no el turno.

El tablero muestra estos resultados con un mapa interactivo PC1–PC2, el
biplot, los perfiles y las pruebas. No recalcula nada y no tiene cifras
escritas a mano: todo sale de `datos_oro/e3/`.

![Sección "Mapa multivariado" del tablero](figuras/tablero_e3.png)

## 4. Ejecución

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-e3.txt

# Pruebas
python -m unittest discover -s tests

# Optimización: "antes" desde el tag e2 y "después" desde el código actual
git worktree add --detach /tmp/wt-e2 e2
python src/e3/benchmark.py --version e2 --src /tmp/wt-e2/src
python src/e3/benchmark.py --version e3
python src/e3/evaluar_errores.py --src /tmp/wt-e2/src --version e2 --dias 120
python src/e3/evaluar_errores.py --src src --version e3 --dias 120

# Dataset
python src/e3/publicar_dataset.py --verificar

# Multivariado
python src/generar_sintetico.py --seed 42
python src/preprocesar_inventario.py --input datos_crudos/inventario_turno_sintetico.csv
python src/e3/multivariado.py

# Tablero (regenera las salidas de E3 si faltan y abre http://localhost:8000/tablero/)
python tablero/servir.py
```

## 5. Decisiones de calidad

- **Optimizar sin cambiar resultados.** La optimización se aceptó sólo cuando
  Plata, reducido, cuarentena y reporte dieron el mismo SHA-256 que `e2`.
  `tests/test_e3_equivalencia.py` lo fija con una entrada que ejercita 41 tipos
  de motivo de rechazo.
- **Medir bien la memoria.** Se usa el pico del proceso (`VmHWM`). `ru_maxrss`
  hereda en Linux el pico del proceso padre y sobreestimaba las cifras.
- **Cambiar la salida sólo a propósito y con métrica.** La regla de consumo
  (PR #4) se evaluó en semillas de validación. La variante que excluía esas
  filas del cálculo de los límites empeoraba el resultado y se descartó.
- **Métricas corridas con el código correcto.** Las primeras métricas
  fusionadas corrían el código actual en los dos casos; se regeneraron con un
  worktree del tag `e2` y con el código actual.
- **Publicar sin arriesgar datos reales.** Plata y Oro siguen fuera de Git. El
  dataset sale de un script que sólo acepta filas sintéticas, sin cuarentena y
  con columnas revisadas.
- **Licencias verificadas** en la página oficial de cada fuente (2 de diciembre
  de 2026). Los datos de terceros no se re-licencian.

## 6. Verificación

- 136 pruebas en verde, en local y en CI (`.github/workflows/pruebas.yml`, en
  cada push a `main` y en cada PR).
- **Comparación aleatoria durante el desarrollo:** validación vieja contra nueva
  en 302 entradas corruptas y atípicos en 400 casos, sin diferencias.
- `publicar_dataset.py --verificar` regenera el dataset y lo compara contra
  `manifest.json`.
- `multivariado.py` es determinista: dos corridas producen los mismos bytes.

## 7. Limitaciones

- **Inventario sintético.** Los resultados validan el pipeline y los métodos,
  no dicen nada sobre el desabasto real. El objetivo sale de una regla del
  generador.
- **Una sola máquina.** Los tiempos absolutos cambian en otro equipo; la
  comparación vale porque las dos versiones se midieron igual.
- **Siguen unos 32 falsos positivos altos de consumo por semilla,** y la
  precisión de atípicos de pacientes es 0.82. Corregirlos requiere más
  información que el umbral MAD.
- **Falta la semana 35** en la serie semanal pública.
- **Datos multivariados:** las familias están desbalanceadas (1 medicamento
  frente a 4 materiales) y queda cierta autocorrelación semanal.

## 8. Estado de la fuente primaria

La solicitud para usar registros de inventario por turno de una unidad del IMSS
en Colima está en trámite. La gestión formal la lleva el profesor de la
asignatura, con cartas de solicitud y compromiso de confidencialidad ya
redactadas. Mientras no haya autorización escrita, ningún dato real entra al
proyecto. Si llega, se procesará localmente y no se publicará en `dataset/`.

## 9. Reparto del trabajo

| Integrante | Aporte |
|---|---|
| Ian Olave | Benchmark y optimización (PR #1); documentación y medición final (PR #3); regla de atípicos de consumo (PR #4); análisis multivariado (PR #5); tablero del mapa multivariado; métricas de error regeneradas, sección 7, dataset publicado, corrección del datasheet, ficha y relatoría |
| Carlos Ramirez | Evaluador de errores y sus pruebas; primera versión del datasheet (PR #2); revisión de los PR |

## 10. Uso de herramientas de IA

Se usó **Claude Code (Anthropic)** como asistente de programación y redacción.
Ayudó a perfilar el pipeline, escribir código y pruebas, revisar PR y redactar
documentación. El equipo tomó las decisiones de diseño, revisó los cambios y
responde por el contenido. Todas las cifras de esta ficha salen de archivos
versionados en el repositorio.

## 11. Checklist

- [x] Optimización medida: tiempo y memoria.
- [x] Reducción de errores medida contra la verdad del generador.
- [x] Dataset publicado con licencia, diccionario y manifiesto.
- [x] Datasheet.
- [x] Análisis multivariado.
- [x] Tablero con el mapa multivariado.
- [x] Ficha de entrega y relatoría.
- [x] Pruebas y CI en verde.
- [x] Bitácoras PSP actualizadas (`calidad/`).
- [x] Revisión de Carlos del PR de cierre.
- [x] Merge y tag `e3`.
- [x] Registro en el formulario oficial.

## Ingeniería de Datos

| Criterio de la rúbrica | Evidencia (enlace) | Nota del equipo |
|---|---|---|
| Optimización medida (50) | [`optimizacion.md`](optimizacion.md), [`benchmark/`](benchmark/), [`errores/`](errores/) | Tiempo, memoria y errores antes y después, con inventario sintético |
| Dataset publicado (40) | [`dataset/`](../../dataset/README.md), [licencia](../../dataset/LICENSE.md), [datasheet](datasheet.md) | Licencia por partes |
| Relatoría de etapa (10) | [`relatoria-E3.md`](../relatoria-E3.md) | Compartida por las tres materias |

## Análisis Estadístico

| Criterio de la rúbrica | Evidencia (enlace) | Nota del equipo |
|---|---|---|
| Matriz y normalidad multivariada (15) | [`multivariado.md`](multivariado.md), [Q-Q](figuras/qq_mahalanobis.png) | Mardia rechaza la normalidad |
| Componentes principales (35) | [notebook](../../laboratorio/e3_multivariado.ipynb), [biplot](figuras/biplot.png), [sedimentación](figuras/scree.png) | PC1 y PC2: 71.2 % |
| MANOVA (25) | [`multivariado.md`](multivariado.md) | Pillai y Wilks, con PERMANOVA |
| Mapa en el tablero (15) | [captura](figuras/tablero_e3.png), `python tablero/servir.py` | Sin URL pública; la captura es del diseño anterior |

## Anexo · Calidad en Sistemas de Información (U4, temas 4.3 a 4.7)

Agregado el 3 de diciembre de 2026 (rama `feature/calidad-ian`).

| Criterio de la rúbrica | Evidencia | Nota del equipo |
|---|---|---|
| Cierre de auditoría (30) | [`calidad/cierre-auditoria.md`](calidad/cierre-auditoria.md) | 0 críticos; 7 cerrados, 2 parciales, 2 abiertos con plan |
| Modelos de proceso (25) | [`calidad/modelos-proceso.md`](calidad/modelos-proceso.md) | MoProSoft por proceso y 15 áreas de CMMI V3.0 con brechas; tabla de ISO 9001, MoProSoft, SPICE, CMMI y PSP/TSP |
| Retrospectiva PSP (25) | [`calidad/retrospectiva-psp.md`](calidad/retrospectiva-psp.md), `calidad/resumen_psp.md` | Con nuestros registros. El tiempo de E1 a E3 es reconstruido desde Git para Ian (cota inferior) y declarado después por Carlos; no hay estimaciones |
| Tendencias (10) | [`calidad/tendencias.md`](calidad/tendencias.md) | Observabilidad de datos aplicada al observatorio, con propuesta para E4 |
| Solicitud del Sello TDL | [`calidad/sello-tdl.md`](calidad/sello-tdl.md) | Los seis criterios con evidencia y sus salvedades |
