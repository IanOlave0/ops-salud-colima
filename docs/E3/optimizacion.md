# E3 — Optimización medida del pipeline

**Componente:** `src/preprocesar_inventario.py` (limpieza Bronce → Plata del inventario por turno).
**Antes:** código del tag `e2` (commit `66045c8`).
**Después:** código de E3. Rendimiento: PR #1 (commit `20158bb`). Reducción de
errores: PR #4.

## 1. Objetivo

Reducir el tiempo de ejecución y la memoria del pipeline de limpieza sin cambiar
ningún resultado (secciones 2 a 6), y después reducir un error de detección
medido contra la verdad del generador (sección 7). Todo de forma reproducible.

## 2. Método

- **Entradas:** sintéticos generados con `generar_sintetico.generar(seed=42)` en
  cuatro tamaños. Las mismas entradas se usan para las dos versiones.

  | Tamaño | Unidades × días | Filas |
  |---|---|---|
  | base | 2 × 120 | 3 600 |
  | forma_real | 4 × 61 (forma esperada de los datos de las 4 UMF) | 3 660 |
  | x10 | 20 × 120 | 36 000 |
  | x60 | 120 × 120 | 216 000 |

- **Corridas:** cada repetición corre en un subproceso nuevo: 1 de calentamiento
  y 5 medidas. Se reporta la mediana y el rango.
- **Tiempo:** `time.perf_counter` alrededor de `ejecutar()`. Incluye lectura,
  validación, imputación, atípicos, transformaciones, diagnóstico y escritura
  atómica de las tres salidas y el reporte. No incluye el arranque del intérprete
  ni la importación de pandas.
- **Memoria:** pico del proceso (`VmHWM` de `/proc/self/status`). Incluye el
  intérprete y pandas, unos 67 MB fijos. No se usa `ru_maxrss` porque en Linux
  el subproceso hereda el pico del proceso padre y la medición sale inflada.
- **Desglose por etapa:** una corrida adicional con `cProfile` por tamaño. Los
  tiempos de esa corrida incluyen la sobrecarga del perfilador; sólo sirven para
  comparar etapas entre sí.
- **Equivalencia:** el benchmark guarda el SHA-256 de Plata, reducido,
  cuarentena y reporte (con las rutas temporales normalizadas).

**Entorno:** AMD Ryzen 5 5500U (6 núcleos, 12 hilos), 14 GB de RAM, Debian
(Linux 6.12), Python 3.13.5, pandas 2.3.3, numpy 2.5.5. Las dos versiones se
midieron una después de la otra el 2 de diciembre de 2026, sin otra carga en la
máquina.

## 3. Resultados

| Tamaño | Filas | Tiempo e2 | Tiempo E3 | Cambio | Memoria e2 | Memoria E3 | Cambio |
|---|---|---|---|---|---|---|---|
| base | 3 600 | 0.482 s | 0.172 s | −64.4 % | 79.5 MB | 77.7 MB | −2.3 % |
| forma_real | 3 660 | 0.307 s | 0.174 s | −43.3 % | 79.8 MB | 78.0 MB | −2.3 % |
| x10 | 36 000 | 2.059 s | 1.190 s | −42.2 % | 131.8 MB | 125.0 MB | −5.2 % |
| x60 | 216 000 | 12.331 s | 6.758 s | −45.2 % | 444.9 MB | 345.9 MB | −22.3 % |

Rangos de las 5 corridas en x60: e2 de 12.25 a 16.69 s (una corrida lenta; la
mediana no se ve afectada), E3 de 6.73 a 6.81 s.

En tamaños chicos la memoria casi no cambia porque la domina el costo fijo del
intérprete y pandas. La diferencia aparece cuando crecen los datos.

**Salidas:** idénticas byte a byte en los cuatro tamaños (mismo SHA-256 de
Plata, reducido, cuarentena y reporte).

### Desglose por etapa (x60, segundos acumulados con perfilador)

| Etapa | e2 | E3 |
|---|---|---|
| `_validar_y_separar` | 9.00 | 3.04 |
| `_tratar_atipicos` | 7.48 | 0.14 |
| `_preparar_csv_temporal` (3 CSV) | 7.98 | 3.36 |
| `exigir_plata` | 0.89 | 0.87 |
| `_diagnostico_mecanismos` | 0.39 | 0.40 |
| Resto (lectura, procedencia, imputación, transformaciones, publicación) | 0.40 | 0.40 |
| **Total con perfilador** | **26.87** | **8.84** |

## 4. Qué se cambió

1. **Validación por columnas.** La versión de E1/E2 recorría cada fila en Python
   y llamaba a `_parse_entero` para cada celda: 1.75 millones de llamadas en x60.
   Ahora:
   - cada valor distinto de una columna se interpreta una sola vez;
   - las reglas se evalúan como máscaras booleanas;
   - los duplicados se detectan con `duplicated(keep=False)`;
   - los textos de `motivo` sólo se construyen para las filas rechazadas, y en el
     mismo orden que antes.

   La aritmética del balance usa `int64` cuando no hay riesgo de desborde y
   enteros de Python si aparece un valor enorme.
2. **Atípicos con `groupby().transform`.** La mediana y la MAD se calculan para
   todos los grupos a la vez, en lugar de recorrer cada grupo con `.loc`. Los
   grupos con MAD = 0 conservan el respaldo IQR original (`_limites_robustos`).
3. **CSV por bloques.** Las columnas decimales se formatean con `%.6f` antes de
   escribir, lo que es más rápido que el formateador de pandas, y se escriben
   bloques de 20 000 filas. Sin los bloques, el preformateo subía la memoria
   unos 140 MB.

## 5. Verificación

- `tests/test_e3_equivalencia.py`:
  - corre el pipeline sobre una entrada con 90 filas defectuosas de 41 tipos y la
    compara contra las huellas SHA-256 calculadas con el código de `e2`;
  - comprueba la escritura de CSV con decimales extremos, NaN, infinitos y varios
    bloques.
- **Comparación aleatoria durante el desarrollo:**
  - la validación vieja contra la nueva en 302 entradas corruptas al azar (valores
    vacíos, negativos, decimales, fechas inválidas, enteros enormes, dígitos no
    ASCII, duplicados);
  - los atípicos en 400 casos (grupos constantes, MAD = 0, IQR = 0, índices no
    consecutivos).

  Todo salió idéntico.
- Las 102 pruebas del repositorio pasan en local y en CI.

## 6. Cómo reproducir

```bash
source .venv/bin/activate
git worktree add --detach /tmp/wt-e2 e2
python src/e3/benchmark.py --version e2 --src /tmp/wt-e2/src
python src/e3/benchmark.py --version e3
```

Los resultados quedan en `docs/E3/benchmark/e2.{json,csv}` y
`docs/E3/benchmark/e3.{json,csv}`. Una corrida completa tarda unos 5 minutos
por versión.

## 7. Reducción de errores

### Métrica

`src/e3/evaluar_errores.py` genera el sintético con `generar_con_verdad`, que
guarda los valores antes de inyectar defectos. Luego corre el pipeline de cada
versión (`--src`) y compara Plata contra esa verdad. Se usan las semillas 42
(desarrollo) y 43 a 47 (validación), con 2 unidades × 120 días, el mismo tamaño
del dataset publicado.

- **Imputación:** MAE y RMSE de `consumo` y `personal_disponible` en las filas
  imputadas.
- **Atípicos de pacientes:** precisión, recall y F1, con la verdad exacta
  (valor de entrada distinto del valor verdadero).
- **Atípicos de consumo:** el generador no inyecta ninguno, así que toda marca
  de `atipico_consumo` es un falso positivo.
- **Cuarentena:** filas válidas rechazadas.

### Error encontrado

Al revisar los falsos positivos de consumo aparecieron dos grupos:

- **Consumos bajos en filas con desabasto.** Si el insumo se agota, el consumo
  registrado es lo que había (a menudo 0), no la demanda. El pipeline los
  marcaba como atípicos y los winsorizaba hacia arriba en `consumo_analisis` (de
  0 a ~1.8), lo que **borraba la señal de desabasto**, que es la variable
  objetivo. En las 6 semillas fueron 42 filas.
- **Consumos altos legítimos**, por la variación natural de la demanda. No se
  tocaron, porque distinguirlos requeriría ajustar el umbral al generador.

### Cambio (PR #4)

Las filas limitadas por stock (`desabasto = 1` o `existencia_final = 0`) ya no se
marcan ni se winsorizan; `consumo_analisis` conserva el valor real. Los límites
se siguen calculando con todas las filas.

También se probó excluirlas del cálculo de los límites, pero la MAD se achicaba
y aparecían más falsos positivos altos (en la semilla 45 subían de 32 a 52). Esa
variante se descartó.

### Resultados

| Métrica | e2 dev (42) | E3 dev (42) | e2 val (43–47) | E3 val (43–47) |
|---|---|---|---|---|
| Falsos positivos `atipico_consumo` | 34 | 30 (−11.8 %) | 39.8 por semilla | 32.2 por semilla (−19.1 %) |
| Tasa de falsos positivos de consumo | 0.94 % | 0.83 % | 1.11 % | 0.89 % |
| Filas con desabasto alteradas en `consumo_analisis` | 4 | 0 | 38 en total | 0 |
| MAE / RMSE imputación de consumo | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| MAE / RMSE imputación de personal | 0.021 / 0.204 | igual | 0.050 / 0.309 | igual |
| F1 atípicos de pacientes | 0.878 | igual | 0.894 | igual |
| Falsos positivos de cuarentena | 0 | 0 | 0 | 0 |

El cambio sólo afecta a los falsos positivos de consumo; el resto de las métricas
queda idéntico. Resultados por semilla en `docs/E3/errores/e2.json` y
`docs/E3/errores/e3.json`.

**Sensibilidad:** con 30 días por semilla hay pocos desabastos y el efecto es
menor (validación: 13.8 → 12.6 falsos positivos por semilla, −8.7 %).

**Reproducir:**

```bash
python src/e3/evaluar_errores.py --src /tmp/wt-e2/src --version e2 --dias 120
python src/e3/evaluar_errores.py --src src --version e3 --dias 120
```

### Lo que sigue sin resolverse

- **Consumos altos legítimos:** quedan unos 32 falsos positivos por semilla.
- **Precisión de atípicos de pacientes (0.82 en validación):** se marcan picos
  naturales, como los días de quincena con +15 % de pacientes.

Corregir cualquiera de los dos requiere más información que el umbral MAD. Con
datos reales, conviene revisar estos casos con el personal de la unidad antes de
cambiar la regla.

## 8. Limitaciones

- **Una sola máquina.** Los tiempos absolutos cambian en otro equipo; la
  comparación vale porque las dos versiones se midieron en las mismas
  condiciones.
- **Datos sintéticos.** Los datos reales de las UMF tendrán unas 3 660 filas por
  periodo de dos meses, donde el pipeline ya tardaba menos de un segundo. La
  mejora importa sobre todo si el periodo o el número de unidades crecen.
- **Lo que no se optimizó.** La validación y la escritura de CSV siguen siendo
  casi todo el tiempo restante: 6.4 de los 8.8 s medidos con perfilador en x60. Se podrían optimizar
  más, pero se priorizó que las salidas no cambiaran.
