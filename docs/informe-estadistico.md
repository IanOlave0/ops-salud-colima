---
title: "Informe técnico ejecutivo · Análisis Estadístico para Ciencia de Datos"
subtitle: "Observatorio de presión operativa en salud de primer nivel, Colima · Unidades 3, 4 y 5"
author: "Ian Olave y Carlos Ramirez"
date: "9 de diciembre de 2026"
lang: es
---

**Repositorio:** <https://github.com/IanOlave0/ops-salud-colima> · **Docente:** Mtro. Joel

**Alcance.** El inventario por turno es **sintético** (`es_sintetico=1`, semilla 42),
porque la autorización para usar registros reales sigue en trámite. Los resultados
prueban que los métodos funcionan y quedan listos para datos reales. No describen
el desabasto de ninguna clínica.

## Resumen ejecutivo

El observatorio responde una pregunta: **¿cuándo se queda sin un insumo crítico una
clínica de primer nivel?** Aplicamos tres análisis, uno por unidad del temario.

| Unidad | Pregunta | Resultado principal | ¿Se cumplieron los supuestos? |
|---|---|---|---|
| U3 · Series de tiempo | ¿Cuánto paracetamol habrá en 14 días? | Holt-Winters gana con RMSE 24.8 unidades (MAPE 8.4 %), contra 51.7 del SARIMA | En parte: residuos con algo de autocorrelación y varianza no constante, por las semanas sin surtido |
| U4 · Diseño de experimentos | ¿Qué hace más rápido el pipeline de limpieza sin cambiar sus resultados? | La versión del código explica el ahorro: 45 % menos tiempo. El óptimo predicho (6.62 s) se confirmó (6.57 s) | Sí: normalidad, varianza igual e independencia |
| U5 · Multivariado | ¿El riesgo cambia entre turnos, familias de insumo y unidades? | El turno cambia la demanda (Pillai 1.124, η² 0.56), pero no el riesgo de desabasto | No: sin normalidad multivariada ni covarianzas iguales. Se usó Pillai y se confirmó con PERMANOVA |

**Tres hallazgos para el cliente**, en lenguaje claro:

1. **El inventario sigue un ciclo semanal predecible.** Con el modelo Holt-Winters,
   el error típico del paracetamol en la unidad U01 a 14 días es de unas 25
   unidades, la mitad de lo que ahí se consume en un día (unas 50). La
   incertidumbre es amplia: en el peor caso razonable la existencia podría bajar de
   50 unidades desde el 31 de octubre. El modelo no puede anticipar una semana en
   que el pedido no llega. Por eso entregamos también un escenario sin surtido: las 387 unidades
   actuales alcanzan para unos 7 días.
2. **La crisis de desabasto no depende del turno.** Los turnos son muy distintos en
   pacientes y consumo, pero las semanas de crisis afectan a los tres turnos por
   igual (12, 12 y 12 casos). Para anticiparlas conviene vigilar la cobertura de
   cada insumo, no reforzar un turno.
3. **El observatorio ya corre cerca de su mejor configuración.** La mejora vino de
   reescribir el código (45 % más rápido). Ajustar el intérprete aporta poco en
   tiempo (1.6 %), aunque baja la memoria un 15 %.

## 1. Pronóstico de la existencia (unidad 3)

**Datos.** Existencia diaria de paracetamol 500 mg en la unidad U01, del 1 de julio
al 28 de octubre de 2026 (120 días). Se eligió por una regla fija: es el insumo con
más turnos en desabasto (39). Se usaron 106 días para entrenar y los últimos 14
para probar.

**Descomposición.** Se eligió la **aditiva**. La serie tiene ceros, y la
multiplicativa no está definida con ceros. Además, la amplitud del ciclo no crece
con el nivel (correlación media contra rango semanal = −0.64). La STL con periodo 7
da una fuerza estacional de 0.53: el pedido llega el lunes y la existencia baja
durante la semana.

**Caracterización.** La serie va de 0 a 495 unidades (media 261), con 15 días en
cero. La tendencia es débil (fuerza STL 0.38), el ciclo semanal es claro y el cambio
más visible son las dos semanas sin surtido.

![Existencia diaria de paracetamol en U01](E1/pronostico/figuras/serie.png){width=70%}

**Estacionariedad y autocorrelación.**

| Prueba | Resultado | Decisión |
|---|---|---|
| ADF en nivel | p = 0.73 | No estacionaria |
| ADF en primera diferencia | p = 0.008 | Estacionaria: d = 1 |
| ADF en diferencia estacional (rezago 7) | p = 0.006 | Estacionaria: D = 1 |
| ACF del nivel | Picos en 7, 14, 21 y 28 | Ciclo semanal |
| PACF | Picos en 1 y en 7–8 | Pesan el día anterior y el de hace una semana |
| Correlación cruzada con pacientes | r = 0.39 el mismo día (banda ±0.18) | Los pacientes explican el consumo del día, pero no lo adelantan |

**Modelos.** Los parámetros se eligieron por AIC dentro de cada familia. El criterio
para elegir el ganador se fijó **antes** de ver resultados: el menor RMSE en los 14
días de prueba.

| Modelo | Especificación | MAE | RMSE | MAPE | MASE |
|---|---|---|---|---|---|
| SES | ETS(A,N,N) | 107.2 | 128.5 | 46.4 % | 0.98 |
| Holt | ETS(A,A,N) | 106.6 | 127.4 | 45.9 % | 0.98 |
| **Holt-Winters** | **ETS(A,N,A)** | **22.3** | **24.8** | **8.4 %** | **0.20** |
| SARIMA | (0,1,0)×(1,1,1)₇ | 44.6 | 51.7 | 14.7 % | 0.41 |
| Referencia: ingenuo estacional | | 74.9 | 97.6 | | |

SES y Holt no tienen componente estacional y fallan por más de 100 unidades.
SARIMA y Holt-Winters mejoran a la referencia ingenua; Holt-Winters reduce su error a la cuarta parte.

En SARIMA, d = 1 y D = 1 salen de las pruebas ADF, y los órdenes restantes del
menor AIC: (0,1,0)×(1,1,1)₇ con 1093.5, seguido de (1,1,0)×(1,1,1)₇ con 1095.2.

![Comparación de los cuatro modelos en los 14 días de prueba](E1/pronostico/figuras/comparacion_modelos.png){width=62%}

**Supuestos sobre los residuos del ganador.**

| Prueba | Resultado | Lectura |
|---|---|---|
| Ljung-Box, rezago 7 | p = 0.08 | No se rechaza la independencia |
| Ljung-Box, rezago 14 | p = 0.03 | Queda algo de autocorrelación |
| ARCH, 7 rezagos | p = 0.025 | Varianza no constante |
| Shapiro-Wilk | p < 0.001 | Los residuos no son normales |

La causa es la misma en los tres casos. En las dos semanas sin surtido de julio el
error absoluto medio es de 84.8 unidades, contra 24.3 en las semanas normales. Un
SARIMA con una variable para esas semanas deja residuos sin autocorrelación
(Ljung-Box p = 0.22 y 0.56), lo que confirma el diagnóstico. Pero pronostica peor
(RMSE 85) y en el futuro no se sabe qué semana fallará el pedido.

**Decisión.** Se publica Holt-Winters porque es el que menos se equivoca. El
intervalo al 95 % debe leerse como aproximado: supone residuos normales y de
varianza constante, y no lo son. Por eso el pronóstico va acompañado del escenario
sin surtido.

**Pronóstico e intervalo de predicción al 95 %** (unidades de paracetamol):

| Fecha | Pronóstico | Intervalo al 95 % |
|---|---|---|
| 29 oct | 337 | 222 a 452 |
| 31 oct | 241 | 41 a 440 |
| 2 nov (llega el pedido) | 495 | 237 a 752 |
| 8 nov | 191 | 0 a 573 |
| 11 nov | 387 | 0 a 818 |

Un límite inferior negativo se lee como cero. El intervalo se ensancha con los días:
la primera semana sirve para decidir, la segunda solo orienta.

![Pronóstico a 14 días con su intervalo](E1/pronostico/figuras/pronostico.png){width=70%}

**Para el cliente:** lo más probable es que la existencia se mantenga arriba de 50
unidades (un día de consumo), pero conviene confirmar el pedido antes del 31 de
octubre. Si el pedido falla, las 387 unidades actuales alcanzan para unos 7 días.

## 2. Experimento factorial sobre el pipeline (unidad 4)

**Pregunta.** ¿Qué combinación de versión del código, tamaño de entrada y
configuración del intérprete hace más rápido el pipeline de limpieza, sin cambiar
sus resultados? Se eligió la ruta de ingeniería: un experimento sobre nuestro propio
sistema, en local y sin red.

| Factor | Nivel − | Nivel + |
|---|---|---|
| A · Versión del código | e2 | e3 |
| B · Tamaño de entrada | 36 000 filas | 216 000 filas |
| C · Copy-on-Write de pandas | apagado | encendido |
| D · Recolector de basura | activo | desactivado |

**Diseño.** Respuesta principal: log(segundos), para leer cada efecto como cambio
porcentual y estabilizar la varianza. Se aleatorizó el orden dentro de cada bloque
(semilla 2026), con 3 réplicas y cada réplica como bloque de tiempo. En total: 48
corridas del 2⁴, 18 del diseño de dos factores y 5 de confirmación. **Ninguna de las
71 corridas cambió las salidas** (SHA-256 igual al de referencia).

**Factorial 2³ (A, B y C).** R² = 0.99996.

| Efecto | Cambio en el tiempo | p | % de la variación |
|---|---|---|---|
| B · tamaño | +479 % | < 0.001 | 89.6 % |
| A · versión | −45.0 % | < 0.001 | 10.4 % |
| C · Copy-on-Write | −1.6 % | < 0.001 | 0.008 % |
| AB | −1.3 % | 0.002 | 0.005 % |
| AC | −0.9 % | 0.017 | 0.002 % |

**Factorial 2⁴.** El recolector de basura (D) no cambia el tiempo (p = 0.33), pero
desactivarlo sube la memoria 6.5 MB en promedio (p < 0.001). En memoria aparece una
interacción útil: Copy-on-Write baja 15 % la memoria en e3 y casi nada en e2 (AC,
−15.9 MB, p < 0.001), porque el código viejo copia los datos de todas formas.

**Supuestos del ANOVA.** Se cumplen todos.

| Prueba | 2³ | 2⁴ |
|---|---|---|
| Shapiro-Wilk (normalidad de residuos) | p = 0.66 | p = 0.48 |
| Levene (varianza igual) | p = 0.88 | p = 0.96 |
| Durbin-Watson por orden de corrida | 2.31 | 2.20 |
| Bloque | | p = 0.43, no significativo |

**Completo contra fraccionado.** La fracción 2⁴⁻¹ con D = ABC (I = ABCD,
resolución IV) usa 8 de los 16 tratamientos y 24 de las 48 corridas (50 % menos).
Sus alias son:

| Efectos principales | Interacciones dobles |
|---|---|
| A = BCD, B = ACD, C = ABD, D = ABC | AB = CD, AC = BD, AD = BC |

La fracción estima casi igual los efectos
principales (A: −0.596 contra −0.594 del completo). El costo se ve en AB = CD: la
fracción da −0.005, que es la suma de AB (−0.011) y CD (+0.006), y no puede
separarlos.

**Dos factores con interacción (versión × tamaño, 2 × 3).** La interacción es
significativa (F = 218, p < 0.001): la ventaja de e3 crece con el tamaño (31 %, 44 %
y 45 %) porque con pocos datos pesa más el arranque de Python. Tukey HSD separa las
6 celdas.

**Óptimo y confirmación.** Con 216 000 filas, la mejor combinación es e3 con
Copy-on-Write y el recolector activo. El modelo predijo 6.62 s; cinco corridas
nuevas dieron 6.57 s, dentro del intervalo de predicción al 95 % (6.53 a 6.71 s).

![Corrida de confirmación contra el intervalo de predicción](E2/experimento/figuras/confirmacion.png){width=55%}

## 3. Análisis multivariado (unidad 5)

**Matriz.** 480 filas: insumo × unidad × turno × semana completa (5 × 2 × 3 × 16).
Se agregó por semana para reducir la dependencia entre turnos de días seguidos.
Siete variables: consumo medio, variación del consumo, pacientes, pacientes por
persona, consumo por paciente, días de cobertura y tasa de desabasto.

**Supuestos.**

| Prueba | Resultado | Consecuencia |
|---|---|---|
| Mardia, asimetría y curtosis | p ≈ 0 en ambas | Sin normalidad multivariada |
| Q-Q de Mahalanobis | Cola superior despegada: semanas de crisis | No se eliminan: son el fenómeno que interesa |
| Box's M por turno | p ≈ 0 | Covarianzas distintas |

Por eso el MANOVA se reporta con la **traza de Pillai**, la más robusta a estas
violaciones, y se confirma con un **PERMANOVA**, que no supone normalidad. Un
hallazgo se publica solo si los dos coinciden.

**Componentes principales** (variables estandarizadas). Kaiser y el codo coinciden
en tres componentes, que explican 89.7 %.

| Componente | Varianza | Nombre | Cargas principales |
|---|---|---|---|
| PC1 | 35.8 % | Consumo por paciente frente a afluencia | consumo por paciente +0.56; pacientes −0.51 |
| PC2 | 35.4 % | Presión de desabasto | desabasto +0.55; variación +0.55; cobertura −0.42 |
| PC3 | 18.5 % | Volumen del insumo | consumo medio +0.68 |

PC1 y PC2 tienen valores propios casi iguales (2.51 y 2.47), así que los ejes
podrían rotar con otros datos. El código falla a propósito si un nombre deja de
corresponder a sus cargas.

**MANOVA y PERMANOVA.**

| Efecto | Pillai | Wilks | p (Pillai) | η² parcial | PERMANOVA p |
|---|---|---|---|---|---|
| Turno | 1.124 | 0.031 | < 0.001 | 0.56 | 0.001 |
| Familia | 0.052 | 0.948 | 0.001 | 0.05 | 0.001 |
| Unidad | 0.014 | 0.986 | 0.47 | 0.01 | 0.60 |
| Familia × turno | 0.044 | 0.956 | 0.12 | 0.02 | |

La lambda de Wilks es la parte de la variación que el efecto **no** explica: 0.031
en turno indica una separación muy fuerte, y valores cercanos a 1 en los demás,
diferencias pequeñas o nulas. Wilks y Pillai cuentan la misma historia.

Los dos métodos coinciden en los tres factores. Hacer siete ANOVA separados serían
28 pruebas, con 76 % de probabilidad de al menos un falso positivo.

**Perfiles.** k-means sobre PC1 y PC2 (silueta 0.66) separa dos grupos. La **crisis** son 12 semanas de un
insumo en una unidad, que dan 36 puntos (uno por turno): cobertura mediana de 0.1
días y desabasto en 71 % de los turnos, repartidos 12, 12 y 12 entre turnos. Los
otros 444 puntos son **operación habitual**. El LDA por
turno acierta 99.8 % (azar 33.3 %), pero se apoya en pacientes y carga, no en las
variables de riesgo.

![Biplot PC1–PC2](E3/figuras/biplot.png){width=55%}

**Cómo leer el mapa, para el cliente.** El eje horizontal ordena los turnos según
cuántos pacientes atienden y cuánto consume cada uno. El eje vertical es el riesgo:
cuanto más arriba, menos cobertura y más desabasto. Lo que hay que vigilar es qué
insumos suben en ese eje, sea cual sea el turno.

## 4. Limitaciones

- **Datos sintéticos.** Parte de lo que se encuentra viene de las reglas del
  generador: el ciclo semanal, la afluencia por turno y las semanas sin surtido.
  Con datos reales hay que repetir los tres análisis. El código ya acepta
  `--fuente real`.
- **Pronóstico.** Un insumo en una unidad. No anticipa fallas de pedido, y el
  intervalo es aproximado porque los residuos no son normales ni homocedásticos.
- **Experimento.** Una sola máquina y una sesión de medición. Los tiempos absolutos
  cambian en otro equipo; los efectos relativos deberían sostenerse.
- **Multivariado.** Familias desbalanceadas (1 medicamento frente a 4 materiales):
  el efecto de familia no se puede generalizar. Pillai y PERMANOVA mitigan las
  violaciones de supuestos, no las eliminan.

## 5. Reproducir

Todo corre en local, sin red, en unos minutos. Cada análisis tiene un script (la
única fuente de cálculo), un notebook con la lectura de cada paso y pruebas
automáticas (181 en verde el 8 de diciembre).

```bash
pip install -r requirements-e3.txt
python src/generar_sintetico.py --seed 42
python src/preprocesar_inventario.py --input datos_crudos/inventario_turno_sintetico.csv
python src/e1/pronostico.py                      # unidad 3
python src/e2/experimento_factorial.py analizar  # unidad 4, desde las corridas guardadas
python src/e3/multivariado.py                    # unidad 5
```

| Unidad | Detalle | Notebook |
|---|---|---|
| U3 | [`docs/E1/pronostico.md`](E1/pronostico.md) | [`laboratorio/e1_pronostico.ipynb`](../laboratorio/e1_pronostico.ipynb) |
| U4 | [`docs/E2/experimento.md`](E2/experimento.md) | [`laboratorio/e2_factorial.ipynb`](../laboratorio/e2_factorial.ipynb) |
| U5 | [`docs/E3/multivariado.md`](E3/multivariado.md) | [`laboratorio/e3_multivariado.ipynb`](../laboratorio/e3_multivariado.ipynb) |

**Uso de IA.** Se usó Claude Code (Anthropic) como asistente de programación y
redacción. El equipo revisó los métodos y las cifras, y responde por ellos.
