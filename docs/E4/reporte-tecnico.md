# Reporte técnico final · Observatorio de presión operativa en salud de primer nivel, Colima

Equipo: Ian Olave y Carlos Ramirez · 4 de diciembre de 2026

**Alcance de las conclusiones.** El inventario por turno es **sintético**
(`es_sintetico=1`): la autorización para usar registros reales sigue en trámite.
Los resultados de inventario validan el sistema y los métodos; no describen el
desabasto de ninguna clínica. Este es un análisis académico, no oficial.

## 1. Pregunta

¿Se puede anticipar con un turno de ventaja el riesgo de que se agote un insumo
crítico, con registros operativos y señales externas como el clima? El proyecto
construyó el flujo de datos y los análisis; **no entrega todavía un modelo
validado que responda la pregunta con datos reales**.

## 2. Arquitectura

| Capa | Contenido | Dónde | ¿En Git? |
|---|---|---|---|
| Bronce | Series públicas crudas, agregados DENUE e inventario sintético | `datos_crudos/` | Sí |
| Plata | Tablas validadas y tipadas | `datos_plata/` | No, se regenera |
| Cuarentena | Filas rechazadas con motivo | `cuarentena/` | No |
| Oro | Indicadores para análisis ([diccionario](../diccionario-oro.md)) | `datos_oro/` | No |
| Publicación | Dataset limpio con manifiesto | `dataset/` | Sí |

El código está en `src/`, las pruebas en `tests/`, los notebooks en
`laboratorio/` y el tablero estático en `tablero/`.

## 3. Fuentes

| Fuente | Uso | Captura |
|---|---|---|
| DGE, vigilancia de dengue (PDF semanal) | Serie epidemiológica | Automática, GitHub Actions |
| Open-Meteo | Clima | Automática, GitHub Actions |
| INEGI: DENUE (05/2026) y Marco Geoestadístico | Farmacias por municipio | Descarga del equipo |
| Generador propio (`generar_sintetico.py`, semilla 42) | Inventario: 3 600 filas, 2 unidades, 120 días | Determinista |

Licencias, privacidad y sesgos: [`etica-datos.md`](../etica-datos.md). No se
publican datos personales ni ubicaciones individuales. El conteo de farmacias
describe oferta registrada, no inventario ni riesgo de desabasto.

## 4. Limpieza, integración y puertas de calidad

**Inventario** ([detalle](../E1/limpieza.md)):

- Verifica la procedencia (bandera uniforme y SHA-256) antes de procesar.
- Manda a cuarentena claves duplicadas, balances inconsistentes, tipos o valores
  inválidos y faltantes en columnas no imputables. Un esquema roto detiene todo.
- Imputa `consumo` con el balance de inventario (108 celdas) y personal con la
  mediana por unidad y turno (96), con banderas. No imputa claves ni `desabasto`.
- Marca atípicos con mediana ± 3.5 · 1.4826 · MAD y winsoriza sólo en columnas de
  análisis; los originales se conservan y no se borran filas. Desde E3, el consumo
  limitado por stock no se marca ni se recorta.

**Fuentes públicas** ([detalle](../E1/integracion.md)): unión por `(anio, semana)`
filtrada a Colima; los duplicados se resuelven con el `extraido_en` más reciente;
el clima faltante se marca antes de imputar; los atípicos sólo se marcan.

**Puertas:** validación de datos, integración continua (linter, pruebas con
cobertura mínima de 60 %, gitleaks y pip-audit) y verificación de supuestos antes
de publicar un hallazgo.

## 5. Análisis estadísticos

### 5.1 Pronóstico ([detalle](../E1/pronostico.md))

Existencia diaria de paracetamol en la unidad U01; 106 días de entrenamiento y 14
de prueba. Descomposición aditiva (la serie tiene ceros). La serie en nivel no es
estacionaria (ADF p = 0.73) y su primera diferencia sí (p = 0.008).

| Modelo | MAE | RMSE | MAPE |
|---|---|---|---|
| SES | 107.2 | 128.5 | 46.4 % |
| Holt | 106.6 | 127.4 | 45.9 % |
| **Holt-Winters** | **22.3** | **24.8** | **8.4 %** |
| SARIMA | 44.6 | 51.7 | 14.7 % |

**Supuestos:** Ljung-Box no rechaza en el rezago 7 (p = 0.08) pero sí en el 14
(p = 0.03), y la varianza no es constante (ARCH p = 0.025). La causa son las
semanas sin surtido. El pronóstico supone que el pedido llega y por eso se
acompaña de un escenario sin surtido.

### 5.2 Experimento factorial ([detalle](../E2/experimento.md))

2⁴ con 3 bloques (48 corridas): versión del código, tamaño, Copy-on-Write y
recolector de basura. Además, un diseño 2 × 3 y 5 corridas de confirmación.

- La versión e3 es 45 % más rápida que e2 con datos grandes.
- Copy-on-Write baja 15 % la memoria en e3.
- En el óptimo se predijeron 6.62 s y se midieron 6.57 s.
- La fracción 2⁴⁻¹ (resolución IV) ahorra 50 % de corridas, pero confunde AB con CD.

**Supuestos:** normalidad, igualdad de varianzas e independencia se cumplen. Es
una sola máquina.

### 5.3 Multivariado ([detalle](../E3/multivariado.md))

480 filas (insumo, unidad, turno y semana), siete variables. Mardia rechaza la
normalidad y Box's M la igualdad de covarianzas; por eso se usa la traza de Pillai
y se confirma con PERMANOVA.

| Efecto | Pillai | p | η² parcial |
|---|---|---|---|
| Turno | 1.124 | < 0.001 | 0.56 |
| Familia | 0.052 | 0.001 | 0.05 |
| Unidad | 0.014 | 0.47 | 0.01 |

PC1 (consumo por paciente frente a afluencia) y PC2 (presión de desabasto)
explican 71.2 %. El turno cambia la demanda, no el riesgo de desabasto. El efecto
de familia compara un medicamento con cuatro materiales y no se puede generalizar.
Parte de las diferencias viene de las reglas del generador.

![Biplot](../E3/figuras/biplot.png)

## 6. Rendimiento y errores

| Medida (216 000 filas salvo indicación) | e2 | e3 |
|---|---|---|
| Tiempo | 12.33 s | 6.76 s |
| Memoria pico | 445 MB | 346 MB |
| Falsos positivos de atípicos de consumo por semilla (validación, 120 días) | 39.8 | 32.2 |
| Filas con desabasto alteradas | 38 | 0 |

La optimización dio salidas idénticas byte a byte; la regla de consumo cambió la
salida a propósito. Fuentes: [optimización](../E3/optimizacion.md) y
[métricas](../E3/errores/e3.json).

## 7. Sistema de calidad

Cifras reunidas el 3 de diciembre ([Sello TDL](../E3/calidad/sello-tdl.md), que
está **solicitado**, con sus salvedades):

| Criterio | Medido |
|---|---|
| Disponibilidad de la captura, 14 días | 99.3 % por tiempo; 92.9 % por ranuras diarias |
| Completitud de Oro | 100 % en las tres tablas |
| Cobertura de pruebas | 68 % (163 pruebas) |
| Secretos en el historial | 0 |
| Vulnerabilidades (pip-audit) | 0 |
| Exactitud auditada de dengue | 150 de 150 valores |

Además: [plan SQA](../E1/calidad/plan-sqa.md),
[fiabilidad](../E1/calidad/fiabilidad.md),
[ISO/IEC 25010](../E2/calidad/iso25010.md),
[ISO/IEC 25012](../E2/calidad/iso25012.md),
[modelos de proceso](../E3/calidad/modelos-proceso.md) y
[PSP](../E3/calidad/retrospectiva-psp.md).

## 8. Resultados de la auditoría

La auditoría fue **interna**; no hubo auditoría cruzada con otro equipo. De 11
hallazgos, 0 críticos: 7 cerrados, 2 parciales (AI-02, protección de `main`;
AI-09, registros PSP) y 2 abiertos con plan (AI-08, funciones de validación;
AI-11, aprobación obligatoria). Detalle:
[auditoría](../E2/calidad/auditoria-interna.md) y
[cierre](../E3/calidad/cierre-auditoria.md).

## 9. Reproducir y operar

Con Python 3.12, desde un clon limpio en Linux (el entorno del CI):

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-e3.txt
python src/generar_sintetico.py --seed 42
python src/preprocesar_inventario.py --input datos_crudos/inventario_turno_sintetico.csv
python src/integrar_publicos.py
python src/e2/ejecutar_e2.py
python src/e3/multivariado.py
python src/e3/publicar_dataset.py --verificar
python -m unittest discover -s tests
python tablero/servir.py      # http://localhost:8000/tablero/
```

- **Captura:** `.github/workflows/bronce.yml` corre a las 13:17 UTC, con respaldo a
  las 01:17 UTC, y guarda Bronce en el repositorio. En local requiere
  `poppler-utils`.
- **Si falla:** revisar la corrida en GitHub Actions; la cuarentena registra el
  motivo de cada fila rechazada.
- **Windows:** en una prueba local algunas pruebas fallaron (faltaban
  dependencias y había diferencias de rutas); la referencia es Linux.
- **Tablero:** es local, no tiene URL pública, y carga Plotly desde internet.

## 10. Limitaciones y siguientes pasos

- Obtener la autorización y repetir los análisis con datos reales.
- Validar un modelo de riesgo a un turno, que responda la pregunta inicial.
- Publicar el tablero y conseguir una auditoría externa.
- Cerrar AI-02, AI-08, AI-09 y AI-11.

## 11. Lecciones aprendidas

- Medir antes y después con las mismas entradas evitó optimizar a ciegas.
- Revisar supuestos cambió qué estadístico reportar.
- La revisión entre compañeros detuvo defectos, pero no siempre se hizo.
- El tiempo hay que estimarlo antes y registrarlo el mismo día.
- La autorización de datos reales debe gestionarse desde el inicio.

## 12. Uso de IA generativa

Se usó **Claude Code (Anthropic)** para asistencia en programación, pruebas,
revisión y redacción, incluido este reporte. El equipo responde por el contenido.
