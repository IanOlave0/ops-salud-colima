# E3 · Análisis multivariado: método, supuestos y resultados

**Pregunta (propuesta E0, §E3):** ¿el riesgo se comporta distinto entre familias de insumo, turnos y unidades?

**Datos:** inventario por turno sintético (Plan B, `es_sintetico=1`, semilla 42) en la capa Plata.
Los resultados validan el método; no describen una clínica real.

| Pieza | Archivo |
|---|---|
| Código (única fuente de cálculo) | `src/e3/multivariado.py` |
| Notebook con la lectura de cada paso | `laboratorio/e3_multivariado.ipynb` |
| Pruebas | `tests/test_e3_multivariado.py` |
| Salidas para el tablero (regenerables, no versionadas) | `datos_oro/e3/` |
| Figuras | `docs/E3/figuras/` |

## Cómo se reproduce

```bash
pip install -r requirements-e3.txt
python src/generar_sintetico.py --seed 42
python src/preprocesar_inventario.py --input datos_crudos/inventario_turno_sintetico.csv
python src/e3/multivariado.py
```

La salida es determinista: dos corridas producen los mismos bytes en CSV, JSON y PNG (lo comprueba
`TestExtremoAExtremo.test_determinista`).

## Matriz multivariada

- **Unidad de análisis:** insumo × unidad × turno × semana ISO completa, 480 filas (5 insumos × 2
  unidades × 3 turnos × 16 semanas, de la 28 a la 43). Las semanas 27 y 44 están incompletas y se descartan.
- **Por qué semanal:** las filas por turno de días seguidos no son independientes. Agregar a semana
  reduce esa dependencia, y la semana entra además como bloque en el MANOVA y como estrato en las
  permutaciones.
- **Siete variables:** consumo medio, coeficiente de variación del consumo, pacientes por turno, pacientes
  por persona de personal, consumo por paciente, mediana de días de cobertura y tasa de desabasto.
- Se usa el `consumo` de Plata, no la versión winsorizada, para no depender del tratamiento de atípicos.

## Supuestos (puerta 3)

| Prueba | Resultado | Decisión |
|---|---|---|
| Mardia, asimetría | χ²(84) = 7358, p ≈ 0 | Se rechaza la normalidad multivariada |
| Mardia, curtosis | z = 103.8, p ≈ 0 | |
| Q-Q de Mahalanobis | Cola superior despegada: semanas de crisis de desabasto | No se eliminan: son el fenómeno de interés |
| Box's M por turno | χ²(56) = 2128, p ≈ 0 | Covarianzas distintas entre turnos |

**Consecuencia:** el MANOVA se reporta con la **traza de Pillai** como estadístico principal, que es el
más robusto ante la no normalidad y las covarianzas distintas, y se confirma con un **PERMANOVA**, que no
asume normalidad. Un hallazgo se publica solo si los dos métodos coinciden.

Box's M se calcula por turno y no por las 12 celdas familia × turno × unidad. La familia *medicamento*
tiene un solo insumo (paracetamol), así que cada celda tendría 16 filas y alguna, sin desabasto, tendría
covarianza singular.

## Componentes principales

PCA sobre variables estandarizadas (matriz de correlaciones), con SVD y el signo fijado para que la
carga mayor de cada componente sea positiva.

| Componente | Valor propio | Varianza | Acumulada | Nombre de negocio |
|---|---|---|---|---|
| PC1 | 2.51 | 35.8% | 35.8% | Consumo por paciente frente a afluencia |
| PC2 | 2.47 | 35.4% | 71.2% | Presión de desabasto |
| PC3 | 1.30 | 18.5% | 89.7% | Volumen del insumo |

Kaiser (λ > 1) y el codo coinciden en tres componentes. Lectura de las cargas:

- **PC1:** consumo por paciente (+0.56) contra pacientes (−0.51) y carga por persona (−0.50). Alto = turno
  con pocos pacientes que consumen mucho cada uno (nocturno).
- **PC2:** desabasto y variabilidad del consumo (+0.55 cada una) contra días de cobertura (−0.42). Es el eje de riesgo.
- **PC3:** consumo medio (+0.68). Separa insumos de mucha y poca rotación.

PC1 y PC2 tienen valores propios casi iguales: el plano es estable, pero los ejes podrían rotar con
otros datos. Por eso el script **falla a propósito** si la variable ancla de un nombre deja de estar
entre las dos cargas mayores con signo positivo (`verificar_nombres`).

## MANOVA

Modelo: `7 variables ~ familia + turno + unidad + familia:turno + C(semana)`.

| Efecto | Pillai | p (Pillai) | Wilks | η² parcial |
|---|---|---|---|---|
| Turno | 1.124 | < 0.001 | 0.031 | 0.56 |
| Familia | 0.052 | 0.001 | 0.948 | 0.05 |
| Unidad | 0.014 | 0.47 | 0.986 | 0.01 |
| Familia × turno | 0.044 | 0.12 | 0.956 | 0.02 |
| Semana (bloque) | 0.366 | < 0.001 | 0.680 | 0.05 |

**Por qué no siete ANOVA:** serían 28 pruebas (7 variables × 4 efectos). Con todas las nulas ciertas,
la probabilidad de al menos un falso positivo sería del 76%. Bonferroni controla eso, pero pierde
potencia: 8 pruebas significativas sin corregir y 5 con corrección. Además, los ANOVA separados ignoran
la correlación entre variables y cuentan siete veces un mismo fenómeno. El MANOVA hace una prueba por
efecto sobre el vector completo, usando la matriz de covarianzas.

## PERMANOVA (respaldo sin normalidad)

Pseudo-F sobre distancias euclidianas de las variables estandarizadas, con 999 permutaciones dentro de
cada semana.

| Factor | Pseudo-F | R² | p |
|---|---|---|---|
| Turno | 87.7 | 0.269 | 0.001 |
| Familia | 4.9 | 0.010 | 0.001 |
| Unidad | 0.65 | 0.001 | 0.60 |

Coincide con el MANOVA en los tres factores.

## Análisis discriminante y perfiles

- **LDA por turno:** exactitud con validación cruzada del 99.8% (azar: 33.3%), sobre todo por pacientes y
  carga por persona. Es en gran parte un artefacto del generador, que fija una afluencia base por turno.
  Las variables de riesgo quedan al final del ranking.
- **k-means sobre PC1–PC2** (k por silueta: k = 2, silueta 0.66):
  - **Crisis de desabasto:** 12 semanas de insumo y unidad (36 puntos), con cobertura mediana de 0.1 días
    y desabasto en el 71% de los turnos. Aparece igual en los tres turnos (12/12/12).
  - **Operación habitual:** 444 puntos, cobertura mediana de 20 días y desabasto en menos del 1%.

## Conclusión

1. El **turno** cambia mucho el perfil operativo, pero cambia la demanda (afluencia, consumo por
   paciente), no el riesgo de desabasto.
2. La **familia** tiene un efecto pequeño. En este diseño equivale a "paracetamol frente al resto" y no
   se puede generalizar a medicamentos.
3. La **unidad** no muestra diferencia.
4. El **riesgo** vive en su propio eje (PC2): las crisis son semanas puntuales de un insumo en una unidad
   y afectan a los tres turnos por igual. Para anticiparlas conviene vigilar la cobertura del insumo, no el turno.

## Limitaciones

- Datos sintéticos: parte de las diferencias vienen del generador (afluencia base por turno, MAR nocturno).
- Familias desbalanceadas: 1 insumo de medicamento frente a 4 de material de curación.
- La no normalidad y las covarianzas distintas se mitigan con Pillai y PERMANOVA, no se eliminan.
- Las 16 semanas por celda siguen teniendo cierta autocorrelación; el bloque por semana la reduce, no la anula.
