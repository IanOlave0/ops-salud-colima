# E2 · Experimento factorial sobre el pipeline de limpieza

**Pregunta:** ¿qué combinación de versión del código, tamaño de entrada y configuración del intérprete
hace más rápido el pipeline de limpieza (`src/preprocesar_inventario.py`) sin cambiar sus resultados?

**Ruta:** ingeniería, sobre nuestro propio sistema. Todo se corrió en local contra el inventario
sintético, sin red y sin tocar sitios ajenos. La ablación de grupos de variables del modelo de
desabasto que planteaba la propuesta de E0 queda como trabajo futuro, para cuando haya registros reales.

| Pieza | Archivo |
|---|---|
| Diseño, medición y análisis | `src/e2/experimento_factorial.py` |
| Corridas crudas (versionadas: los tiempos no se repiten idénticos) | `docs/E2/experimento/corridas.csv`, `entorno.json` |
| Resultados y figuras | `docs/E2/experimento/resultados.json`, `docs/E2/experimento/figuras/` |
| Notebook con la lectura de cada paso | `laboratorio/e2_factorial.ipynb` |
| Pruebas | `tests/test_e2_factorial.py` |
| Arnés de medición (reutilizado) | `src/e3/benchmark.py` |

## Factores y respuestas

| Factor | Nivel − | Nivel + |
|---|---|---|
| **A** Versión del código | e2 (tag `e2`) | e3 (código actual) |
| **B** Tamaño de entrada | 36 000 filas | 216 000 filas |
| **C** Copy-on-Write de pandas | apagado | encendido |
| **D** Recolector de basura | activo | desactivado durante la corrida |

- **log(segundos):** respuesta principal. Con el logaritmo, cada efecto se lee como un cambio
  porcentual (e^efecto − 1) y la varianza se estabiliza entre tamaños.
- **Memoria pico (MB):** `VmHWM` del proceso.
- **Error:** el SHA-256 de las salidas no coincide con el de referencia de su versión y tamaño.

## Principios del diseño

- **Aleatorización:** el orden de las corridas se sorteó dentro de cada bloque (semilla 2026). El orden
  real quedó guardado en el CSV.
- **Réplicas:** 3 por tratamiento.
- **Bloqueo:** cada réplica es un bloque de tiempo, porque la carga de la máquina y la caché de disco no
  se controlan. El bloque no resultó significativo (p = 0.43 en el 2⁴).
- **Aislamiento:** cada corrida es un proceso nuevo, con una corrida de calentamiento por versión y
  tamaño que no se cuenta.

En total: 48 corridas del 2⁴ (16 tratamientos × 3 bloques), 18 del diseño de dos factores y 5 de
confirmación. Se midieron el 3 de diciembre de 2026 (Python 3.13.5, pandas 2.3.3, Linux x86_64).

**Errores: 0 de 71.** Ninguna combinación cambió las salidas. Copy-on-Write podía romper código con
asignación encadenada, pero el pipeline no la usa.

## Factorial 2³ (A, B y C, con el recolector activo)

Modelo `log_s ~ A*B*C + bloque`, 24 corridas, R² = 0.99996.

| Efecto | Efecto (log) | Cambio | p | % de la variación |
|---|---|---|---|---|
| B (tamaño) | +1.756 | +479 % | < 0.001 | 89.6 % |
| A (versión) | −0.598 | −45.0 % | < 0.001 | 10.4 % |
| C (Copy-on-Write) | −0.017 | −1.6 % | < 0.001 | 0.008 % |
| AB | −0.013 | −1.3 % | 0.002 | 0.005 % |
| AC | −0.009 | −0.9 % | 0.017 | 0.002 % |
| BC, ABC | | | > 0.1 | |

## Factorial 2⁴ completo

Los efectos de A, B y C coinciden con el 2³. Sobre **D (recolector de basura)**:

- **Tiempo:** no tiene efecto principal (p = 0.33). Su interacción con Copy-on-Write sí es significativa,
  pero muy pequeña (CD = +0.6 %, p = 0.024).
- **Memoria:** desactivarlo la sube 6.5 MB en promedio (p < 0.001), más con 216 000 filas (BD) y en e3
  (AD). Es lo esperado: sin recolector, los objetos temporales se acumulan.

Sobre la **memoria**, con 216 000 filas y según Copy-on-Write:

| | Copy-on-Write apagado | Copy-on-Write encendido |
|---|---|---|
| e2 | 446.8 MB | 450.9 MB |
| e3 | 349.9 MB | 296.7 MB (−15 %) |

Copy-on-Write casi no cambia el tiempo, pero baja la memoria un 15 % en e3. En e2 no ayuda, porque el
código viejo copia los datos de todas formas. Esa es la interacción AC en memoria (−15.9 MB, p < 0.001).

## Supuestos del ANOVA

| Prueba | 2³ | 2⁴ | Lectura |
|---|---|---|---|
| Shapiro-Wilk (normalidad de residuos) | p = 0.66 | p = 0.48 | Se cumple |
| Levene (varianza igual entre tratamientos) | p = 0.88 | p = 0.96 | Se cumple |
| Durbin-Watson por orden de corrida | 2.31 | 2.20 | Sin autocorrelación |

Las gráficas de residuos (`figuras/residuos.png`) no muestran patrón contra los ajustados ni contra el
orden de corrida. Con los supuestos cumplidos, el ANOVA paramétrico se publica tal cual.

## Completo (2⁴) contra fraccionado (2⁴⁻¹)

- **Fracción:** generador D = ABC, relación de definición I = ABCD, **resolución IV**.
- **Alias:** cada efecto principal queda confundido con una interacción triple (A = BCD, B = ACD, C = ABD,
  D = ABC) y las dobles quedan confundidas por pares (AB = CD, AC = BD, AD = BC).
- **Ahorro:** 8 de 16 tratamientos, es decir 24 corridas en lugar de 48 (−50 %).

La fracción se tomó de los mismos datos (las celdas con ABCD = +1):

| Efecto en la fracción | Alias | Estimado en la fracción | Completo: efecto | Completo: alias |
|---|---|---|---|---|
| A | BCD | −0.596 | −0.594 | −0.002 |
| B | ACD | +1.756 | +1.757 | −0.002 |
| AB | CD | −0.005 | −0.011 | +0.006 |

Los efectos principales salen prácticamente iguales con la mitad de las corridas. **AB = CD muestra el
costo:** la fracción estima −0.005, que es la suma de AB (−0.011) y CD (+0.006). Por separado, en la
fracción no se pueden distinguir.

## Dos factores con interacción: versión (2) × tamaño (3)

ANOVA de dos vías con interacción (C y D por defecto, 3 réplicas):

| Fuente | F | p |
|---|---|---|
| Versión | 11 158 | < 0.001 |
| Tamaño | 198 980 | < 0.001 |
| Versión × tamaño | 218 | < 0.001 |

| Filas | e2 (s) | e3 (s) | Ahorro de e3 |
|---|---|---|---|
| 3 600 | 0.252 | 0.174 | 31 % |
| 36 000 | 2.106 | 1.185 | 44 % |
| 216 000 | 12.192 | 6.698 | 45 % |

**La interacción es significativa:** la ventaja de e3 crece con el tamaño y se estabiliza cerca del
45 %. Con pocos datos pesa más el costo fijo (arrancar Python e importar pandas), que no cambia entre
versiones. Tukey HSD separa las 6 celdas entre sí (las 15 comparaciones con p ajustado < 0.05).

## Óptimo y corrida de confirmación

El tamaño no se elige, así que el óptimo se buscó entre A, C y D con 216 000 filas:

- **Combinación óptima:** e3, Copy-on-Write encendido, recolector activo. El modelo predice 6.62 s.
- **Confirmación** (5 corridas nuevas): media de 6.57 s, dentro del intervalo de predicción al 95 %
  para la media de 5 corridas (6.53 a 6.71 s). **El óptimo se confirma.** Las 5 corridas usaron 283 MB y
  no tuvieron errores.
- **Mejora:** 46 % más rápido que la peor combinación (e2 sin Copy-on-Write) y 1.6 % más rápido que e3
  por defecto.

## Conclusión

1. **La versión es la palanca:** el código de e3 es 45 % más rápido que el de e2 con datos grandes, sin
   cambiar ni un byte de las salidas.
2. **Copy-on-Write conviene activarlo en e3**, más por memoria (−15 %) que por tiempo (−1.6 %, una
   diferencia estadísticamente significativa pero pequeña en la práctica).
3. **Desactivar el recolector de basura no sirve:** no acelera el pipeline y sube la memoria.
4. Con la configuración por defecto, el sistema ya está cerca de su mejor punto.

## Limitaciones

- **Una sola máquina** y una sola sesión de medición. Los tiempos absolutos cambian en otro equipo; los
  efectos relativos deberían sostenerse.
- **C y D son configuraciones del intérprete, no del algoritmo:** muestran cuánto se gana sin tocar el
  código.
- **B es un factor de ruido, no una decisión:** se incluyó para medir cómo cambia la ventaja de e3 con la
  carga.
- **Los datos son sintéticos:** con registros reales la distribución de defectos puede cambiar el
  tiempo de validación.

## Reproducir

```bash
pip install -r requirements-e3.txt
git worktree add --detach /tmp/wt-e2 e2
python src/e2/experimento_factorial.py correr --src-e2 /tmp/wt-e2/src            # ~10 min
python src/e2/experimento_factorial.py analizar
python src/e2/experimento_factorial.py correr --src-e2 /tmp/wt-e2/src --confirmar
python src/e2/experimento_factorial.py analizar
```

Sin volver a medir, `analizar` reproduce `resultados.json` y las figuras a partir de `corridas.csv`.
