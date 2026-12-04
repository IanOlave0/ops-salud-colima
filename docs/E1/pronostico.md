# E1 · Pronóstico de la existencia de un insumo crítico

**Pregunta:** ¿cuánto inventario habrá en los próximos 14 días y cuándo baja del nivel de seguridad?

**Relación con la propuesta de E0:** E0 planteó la variable principal como binaria (riesgo de desabasto
en el siguiente turno) y los días de inventario restante como variable auxiliar. Este pronóstico modela
esa variable auxiliar como serie de tiempo: si sabemos cuánta existencia habrá, sabemos cuándo cruza el
nivel de seguridad o cero, que es el evento de desabasto.

**Datos:** inventario por turno **sintético** (Plan B, `es_sintetico=1`, semilla 42), limpio en la capa
Plata. El método queda listo para los registros reales; los números no describen una clínica real.

| Pieza | Archivo |
|---|---|
| Código (única fuente de cálculo) | `src/e1/pronostico.py` |
| Notebook con la lectura de cada paso | `laboratorio/e1_pronostico.ipynb` |
| Resultados y figuras | `docs/E1/pronostico/resultados.json`, `docs/E1/pronostico/figuras/` |
| Salida para el tablero (regenerable, no versionada) | `datos_oro/e1/pronostico.csv` |
| Pruebas | `tests/test_e1_pronostico.py` |

```bash
python src/generar_sintetico.py --seed 42
python src/preprocesar_inventario.py --input datos_crudos/inventario_turno_sintetico.csv
python src/e1/pronostico.py
```

## Serie

- **Variable:** existencia al cierre de cada día (turno nocturno) de **paracetamol 500 mg en la U01**,
  del 1 de julio al 28 de octubre de 2026 (120 días).
- **Por qué este insumo:** una regla fija del código elige el insumo de la unidad con más turnos en
  desabasto. El paracetamol tiene 39.
- **Partición:** 106 días de entrenamiento y los últimos 14 de prueba (dos ciclos semanales).

**Caracterización:**
- **Estacionalidad semanal clara:** el pedido llega el lunes y la existencia baja durante la semana.
- **Dos cambios estructurales:** dos semanas sin surtido en julio, en las que la existencia llega a cero y
  se queda ahí (15 días en cero).
- **Sin tendencia sostenida.**

## Descomposición

**Se eligió la aditiva**, por dos razones:
1. La serie tiene ceros, y una descomposición multiplicativa no está definida con ceros.
2. La amplitud del ciclo no crece con el nivel: la correlación entre la media y el rango semanal es
   −0.64, cuando un patrón multiplicativo daría una positiva.

Lo que muestra la STL (periodo 7):
- Fuerza estacional de 0.53.
- El componente estacional suma +174 unidades el lunes y resta −177 el domingo.

## Estacionariedad y autocorrelación

| ADF | Estadístico | p | Lectura |
|---|---|---|---|
| Nivel | −1.06 | 0.73 | No estacionaria (raíz unitaria: cada surtido reinicia el nivel) |
| Primera diferencia | −3.48 | 0.008 | Estacionaria |
| Diferencia estacional (lag 7) | | 0.006 | Estacionaria |

Para el SARIMA se toman d = 1 y D = 1.

- **ACF del nivel:** picos en 7, 14, 21 y 28, que son la firma del ciclo semanal.
- **PACF:** picos en 1 y en 7–8. El día anterior y el de hace una semana explican el de hoy.
- **ACF tras la diferencia estacional:** pico negativo en 7. Sugiere un término MA estacional.
- **Correlación cruzada con una segunda variable (pacientes):** el consumo correlaciona con los pacientes
  **el mismo día** (r = 0.39, banda ±0.18). En los demás rezagos solo −4 (r = −0.24) y +2 (r = 0.21) pasan
  apenas la banda, sin un patrón claro. Los pacientes explican el consumo del día, pero no lo adelantan.
  Se excluyeron los días con desabasto, donde el consumo está limitado por el stock.

## Cuatro modelos y selección

Los parámetros se eligen por AIC dentro de cada familia:
- **Holt:** gana la tendencia lineal sobre la amortiguada.
- **Holt-Winters:** gana ETS(A,N,A), sin tendencia (AIC 1199 contra 1207 con tendencia). Coincide con la
  descomposición.
- **SARIMA:** se probó una rejilla con p, q ≤ 2 y P, Q ≤ 1 sobre d = D = 1.

| Modelo | Especificación | MAE | RMSE | MAPE | MASE |
|---|---|---|---|---|---|
| SES | ETS(A,N,N) | 107.2 | 128.5 | 46.4 % | 0.98 |
| Holt | ETS(A,A,N) | 106.6 | 127.4 | 45.9 % | 0.98 |
| **Holt-Winters** | **ETS(A,N,A)** | **22.3** | **24.8** | **8.4 %** | **0.20** |
| SARIMA | (0,1,0)×(1,1,1)₇ | 44.6 | 51.7 | 14.7 % | 0.41 |
| Referencia: ingenuo estacional | | 74.9 | 97.6 | | |

El criterio de selección es el **menor RMSE en los 14 días de prueba**, y se fijó antes de ver los
resultados. **Gana Holt-Winters.** SES y Holt no tienen componente estacional y fallan por más de 100
unidades. El MAPE no tiene días excluidos porque la prueba no tiene ceros.

## Residuos del ganador

| Prueba | Resultado | Lectura |
|---|---|---|
| Ljung-Box, rezago 7 | p = 0.08 | Sin autocorrelación |
| Ljung-Box, rezago 14 | p = 0.03 | Queda algo de autocorrelación |
| ARCH (7 rezagos) | p = 0.025 | Varianza no constante |

**La causa:** en las semanas sin surtido el error absoluto medio es de **84.8 unidades**, contra **24.3**
en las semanas normales. Una falla de pedido rompe el ciclo y ningún modelo estacional la anticipa.

**Sensibilidad:** un SARIMA con una variable de intervención para las semanas sin surtido deja residuos
sin autocorrelación (Ljung-Box p = 0.22 y 0.56). Eso confirma el diagnóstico. Pero pronostica peor
(RMSE 85), y en el futuro no se sabe qué semana fallará.

**Decisión:** se publica Holt-Winters porque es el que menos se equivoca, con dos salvedades:
- el intervalo supone varianza constante;
- el pronóstico supone que el pedido llega.

Por eso al cliente se le da además un **escenario sin surtido**.

## Pronóstico para el cliente

Holt-Winters se reajusta con los 120 días y pronostica del 29 de octubre al 11 de noviembre, con
intervalo al 95 % (`figuras/pronostico.png`).

> Pronóstico de paracetamol 500 mg en la unidad U01 para los próximos 14 días (modelo Holt-Winters). Lo
> más probable es que la existencia se mantenga arriba de 50 unidades (un día de consumo). En el peor
> escenario razonable (límite inferior del intervalo al 95 %), podría bajar de ese nivel desde el 31 de
> octubre: conviene confirmar el pedido antes de esa fecha. El pronóstico supone que el pedido semanal
> llega. Si el pedido falla, las 387 unidades actuales alcanzan para unos 7 días.

**Por qué el intervalo es ancho** (llega a ~890 unidades): el modelo estimó α ≈ 1, así que el nivel sigue
casi por completo al último valor (cada surtido lo reinicia) y la incertidumbre crece rápido.

## Limitaciones

- **Datos sintéticos:** el ciclo semanal sale de la regla de pedido del generador. Con datos reales el
  ciclo puede ser irregular.
- **Fallas de pedido:** la serie no puede anticiparlas. Los residuos no son del todo ruido blanco por esa razón.
- **Un solo insumo en una unidad:** el procedimiento se repite igual para los demás.
- **Recorte en 0:** la existencia no puede ser negativa, así que el pronóstico y el límite inferior se
  recortan en cero en el CSV y en las gráficas.
