---
title: "Reporte final · Observatorio de presión operativa en salud de primer nivel, Colima"
subtitle: "Entrega E4 · Trusted Data Lab"
author: "Ian Olave y Carlos Ramirez"
date: "4 de diciembre de 2026"
lang: es
---

**Repositorio:** <https://github.com/IanOlave0/ops-salud-colima> · **Etiquetas:** `e0`
a `e3`, y `e4` para esta entrega.

**Alcance de las conclusiones.** El inventario por turno es **sintético**
(`es_sintetico=1`): la autorización para usar registros reales sigue en trámite.
Los resultados de inventario validan el sistema y los métodos; no describen el
desabasto de ninguna clínica. Este es un trabajo académico, no un análisis oficial.

**Cómo leer este reporte.** La parte I documenta el observatorio para que un
tercero lo reproduzca y lo opere. La base es el reporte técnico de Carlos
([`docs/E4/reporte-tecnico.md`](E4/reporte-tecnico.md)); aquí se completa con la
guía de operación. La parte II es la relatoría final de E0 a E4. La parte III es el
modelo de negocio y de sostenibilidad.

# Parte I · Documentación técnica

## 1. Pregunta

¿Se puede anticipar con un turno de ventaja el riesgo de que se agote un insumo
crítico, con registros operativos y señales externas como el clima? El proyecto
construyó el flujo de datos y los análisis; **no entrega todavía un modelo
validado que responda la pregunta con datos reales**.

## 2. Arquitectura

```text
 Fuentes                Bronce              Plata                Oro               Salida
 DGE (PDF semanal) ──►  datos_crudos/  ──►  datos_plata/   ──►  datos_oro/   ──►  tablero/
 Open-Meteo (API)  ──►  (en Git, con       (validada,          (indicadores)      dataset/
 INEGI DENUE+Marco ──►   url y fecha)       tipada)                               docs/
 Generador sintético──►                     │
                                            └──► cuarentena/ (fila + motivo)
```

| Capa | Contenido | Dónde | ¿En Git? |
|---|---|---|---|
| Bronce | Series públicas crudas, agregados DENUE e inventario sintético | `datos_crudos/` | Sí |
| Plata | Tablas validadas y tipadas | `datos_plata/` | No, se regenera |
| Cuarentena | Filas rechazadas con su motivo | `cuarentena/` | No |
| Oro | Indicadores para análisis ([diccionario](diccionario-oro.md)) | `datos_oro/` | No, se regenera |
| Publicación | Dataset limpio con manifiesto SHA-256 | `dataset/` | Sí |

Plata, Oro y cuarentena nunca se versionan: así ningún dato real de una clínica
puede llegar a Git. Todo se regenera desde Bronce con los comandos de la sección 9.

| Carpeta | Qué contiene |
|---|---|
| `src/` | Extractores, generador sintético, limpieza e integración (E0 y E1) |
| `src/e1/`, `src/e2/`, `src/e3/` | Pronóstico; DENUE y experimento factorial; benchmark, errores, multivariado, dataset y PSP |
| `src/calidad/` | Fiabilidad de la captura, ISO/IEC 25012 sobre Oro y prueba de respaldo |
| `tests/` | 181 pruebas `unittest` que corren sin red |
| `laboratorio/` | Notebooks de pronóstico, factorial y multivariado |
| `tablero/` | Tablero estático con cuatro vistas; sólo lee `datos_oro/` |
| `calidad/` | Registros PSP de tiempo y defectos, bitácora de captura |
| `.github/workflows/` | `bronce.yml` (captura diaria) y `pruebas.yml` (CI con cuatro puertas) |

## 3. Fuentes

| Fuente | Uso | Captura | Licencia |
|---|---|---|---|
| DGE, boletín semanal de dengue (PDF) | Serie epidemiológica por entidad | Automática, GitHub Actions | Información pública de gobierno |
| Open-Meteo (archivo histórico) | Clima semanal por ciudad | Automática, GitHub Actions | CC BY 4.0, uso no comercial en el plan gratuito |
| INEGI: DENUE (05/2026) y Marco Geoestadístico | Farmacias por municipio | Descarga del equipo | Términos de INEGI, con atribución |
| Generador propio (semilla 42) | Inventario: 3 600 filas, 2 unidades, 120 días | Determinista | CC BY 4.0 |

Los extractores respetan `robots.txt`, se identifican con un User-Agent honesto y
esperan al menos 1 s entre peticiones al mismo dominio ([propuesta §4.4](E0/propuesta.md)).
Licencias, privacidad y sesgos: [`etica-datos.md`](etica-datos.md). No se publican
datos personales ni ubicaciones individuales. El conteo de farmacias describe oferta
registrada, no inventario ni riesgo de desabasto.

## 4. Limpieza, integración y puertas de calidad

**Inventario** ([detalle](E1/limpieza.md)):

- Verifica la procedencia (bandera uniforme y SHA-256) antes de procesar.
- Manda a cuarentena claves duplicadas, balances inconsistentes, tipos o valores
  inválidos y faltantes en columnas no imputables. Un esquema roto detiene todo.
- Imputa `consumo` con el balance de inventario (108 celdas) y personal con la
  mediana por unidad y turno (96), con banderas. No imputa claves ni `desabasto`.
- Marca atípicos con mediana ± 3.5 · 1.4826 · MAD y winsoriza sólo en columnas de
  análisis; los originales se conservan y no se borran filas. Desde E3, el consumo
  limitado por stock no se marca ni se recorta.
- La publicación es transaccional: si falla un reemplazo, se restauran los destinos
  anteriores.

**Fuentes públicas** ([detalle](E1/integracion.md)): unión por `(anio, semana)`
filtrada a Colima; los duplicados se resuelven con el `extraido_en` más reciente;
el clima faltante se marca antes de imputar; los atípicos sólo se marcan.

**Fuente geoespacial** ([detalle](E2/fuentes-denue.md)): descarga masiva oficial
de DENUE (sin token) con su SHA-256 anclado; sólo se guardan conteos por municipio
y actividad SCIAN. Área en EPSG:6933 y densidad por km².

**Puertas:** validación Bronce → Plata con cuarentena, cobertura mínima de 36
periodos en la captura, y CI en cada push y PR con cuatro trabajos: linter `ruff`,
pruebas con cobertura ≥ 60 %, puerta de datos (pipeline completo desde un clon
limpio, manifiesto del dataset y completitud de Oro ≥ 95 %) y seguridad (`gitleaks`
sobre todo el historial y `pip-audit`).

## 5. Análisis estadísticos

### 5.1 Pronóstico ([detalle](E1/pronostico.md))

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

### 5.2 Experimento factorial ([detalle](E2/experimento.md))

2⁴ con 3 bloques (48 corridas): versión del código, tamaño, Copy-on-Write y
recolector de basura. Además, un diseño 2 × 3 y 5 corridas de confirmación.

- La versión e3 es 45 % más rápida que e2 con datos grandes.
- Copy-on-Write baja 15 % la memoria en e3.
- En el óptimo se predijeron 6.62 s y se midieron 6.57 s.
- La fracción 2⁴⁻¹ (resolución IV) ahorra 50 % de corridas, pero confunde AB con CD.

**Supuestos:** normalidad, igualdad de varianzas e independencia se cumplen. Es
una sola máquina.

### 5.3 Multivariado ([detalle](E3/multivariado.md))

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

![Biplot PC1–PC2 del análisis multivariado](E3/figuras/biplot.png){width=75%}

## 6. Rendimiento y errores

| Medida (216 000 filas salvo indicación) | e2 | e3 |
|---|---|---|
| Tiempo | 12.33 s | 6.76 s |
| Memoria pico | 445 MB | 346 MB |
| Falsos positivos de atípicos de consumo por semilla (validación, 120 días) | 39.8 | 32.2 |
| Filas con desabasto alteradas | 38 | 0 |

La optimización dio salidas idénticas byte a byte; la regla de consumo cambió la
salida a propósito. Fuentes: [optimización](E3/optimizacion.md) y
[métricas](E3/errores/e3.json).

## 7. Sistema de calidad

Cifras reunidas el 3 de diciembre ([Sello TDL](E3/calidad/sello-tdl.md), que está
**solicitado**, con sus salvedades):

| Criterio | Medido |
|---|---|
| Disponibilidad de la captura, 14 días | 99.3 % por tiempo; 92.9 % por ranuras diarias |
| Completitud de Oro | 100 % en las tres tablas |
| Cobertura de pruebas | 68 % (163 pruebas ese día; hoy son 181) |
| Secretos en el historial | 0 |
| Vulnerabilidades (pip-audit) | 0 |
| Exactitud auditada de dengue | 150 de 150 valores |

Documentos: [plan SQA](E1/calidad/plan-sqa.md),
[fiabilidad](E1/calidad/fiabilidad.md), [seguridad](E1/calidad/seguridad.md),
[ISO/IEC 25010](E2/calidad/iso25010.md), [ISO/IEC 25012](E2/calidad/iso25012.md),
[modelos de proceso](E3/calidad/modelos-proceso.md) y
[PSP](E3/calidad/retrospectiva-psp.md).

## 8. Resultados de la auditoría

La auditoría fue **interna**; no hubo auditoría cruzada con otro equipo. De 11
hallazgos, 0 críticos: 7 cerrados, 2 parciales (AI-02, protección de `main`;
AI-09, registros PSP) y 2 abiertos con plan (AI-08, funciones de validación;
AI-11, aprobación obligatoria). Detalle:
[auditoría](E2/calidad/auditoria-interna.md) y [cierre](E3/calidad/cierre-auditoria.md).

## 9. Guía para reproducir y operar

### 9.1 Requisitos

- Linux con Python 3.12 (el entorno del CI). En Windows algunas pruebas fallaron
  por rutas y dependencias; la referencia es Linux.
- `poppler-utils` (`pdftotext`) para leer los boletines de la DGE.
- Git y, para operar la captura, una cuenta de GitHub. `gh` sólo para medir fiabilidad.

### 9.2 Instalar y comprobar

```bash
git clone https://github.com/IanOlave0/ops-salud-colima.git && cd ops-salud-colima
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt     # incluye requirements-e3, -e2 y la base
sudo apt-get install -y poppler-utils
python -m unittest discover -s tests    # 181 pruebas, sin red, ~40 s
```

Los archivos de dependencias se encadenan: `requirements.txt` (captura) ⊂
`requirements-e2.txt` (GeoPandas) ⊂ `requirements-e3.txt` (estadística y notebooks)
⊂ `requirements-dev.txt` (ruff, coverage, pip-audit).

### 9.3 Regenerar todo desde Bronce

Este es el mismo orden que sigue la puerta de datos del CI. Ninguno de estos pasos
necesita red.

| Paso | Comando | Produce |
|---|---|---|
| 1. Inventario sintético | `python src/generar_sintetico.py --seed 42` | Bronce idéntico al versionado |
| 2. Limpieza | `python src/preprocesar_inventario.py --input datos_crudos/inventario_turno_sintetico.csv` | `datos_plata/sintetico/`, `cuarentena/sintetico/` |
| 3. Integración pública | `python src/integrar_publicos.py` | `datos_plata/publico/`, `datos_oro/indicadores_semanales_colima.csv` |
| 4. Geoespacial | `python src/e2/ejecutar_e2.py` | `datos_oro/e2/publico/`, mapa |
| 5. Pronóstico | `python src/e1/pronostico.py` | `datos_oro/e1/pronostico.csv`, `docs/E1/pronostico/` |
| 6. Multivariado | `python src/e3/multivariado.py` | `datos_oro/e3/`, `docs/E3/figuras/` |
| 7. Dataset | `python src/e3/publicar_dataset.py --verificar` | Falla si `dataset/` no coincide con `manifest.json` |
| 8. Calidad de Oro | `python src/calidad/iso25012.py` | Completitud y consistencia por tabla |
| 9. Tablero | `python tablero/servir.py` | <http://localhost:8000/tablero/> |

Si las salidas no cambian, `git status` debe quedar limpio en las carpetas
versionadas. El tablero no recalcula nada: sólo lee `datos_oro/`. Carga Plotly
desde internet y no tiene URL pública.

### 9.4 Captura de datos nuevos (requiere red)

```bash
python src/extract_dengue.py      # incremental: sólo semanas nuevas de la DGE
python src/extract_clima.py
python src/validar.py             # falla si alguna serie tiene < 36 periodos
python src/e2/descargar_denue.py  # sólo al cambiar la edición de DENUE
python src/e2/descargar_marco.py
```

Después se repiten los pasos 3 a 9 de la tabla anterior.

### 9.5 Operación automática en GitHub

1. Hacer un *fork* o subir el repositorio a una cuenta propia.
2. En un *fork*, GitHub trae Actions desactivado: activarlo en la pestaña
   *Actions*. `bronce.yml` ya declara `permissions: contents: write` porque hace
   commit de los datos nuevos.
3. `bronce.yml` corre todos los días a las 13:17 UTC (07:17 en Colima) y otra vez a
   las 01:17 UTC como respaldo. No usa secretos.
4. `pruebas.yml` corre en cada push y PR. Un PR no se fusiona con una puerta en rojo.

### 9.6 Operación diaria y mantenimiento

| Frecuencia | Tarea | Cómo |
|---|---|---|
| Diaria | Revisar que la captura terminó en verde | Pestaña *Actions*, flujo `bronce.yml` |
| Semanal | Revisar la cuarentena y sus motivos | `cuarentena/*/_reporte.json` |
| Mensual | Medir fiabilidad de la captura | `python src/calidad/fiabilidad.py --actualizar` |
| Mensual | Probar la restauración del respaldo | `python src/calidad/probar_respaldo.py` |
| Mensual | Revisar vulnerabilidades | `pip-audit -r requirements-e3.txt` |
| Por entrega | Registros PSP | `python src/e3/psp.py resumir` |

**Si algo falla:**

| Síntoma | Causa probable | Qué hacer |
|---|---|---|
| `extract_dengue.py` reporta semanas sin tabla | La DGE cambió el formato del PDF | Revisar `_reporte_dengue.json`; ajustar el parser y agregar una prueba |
| `validar.py` falla por < 36 periodos | La fuente dejó de publicar o la captura falló varios días | Reintentar con el flujo manual (*Run workflow*) y revisar el log |
| Filas en cuarentena | Datos que rompen el contrato | Leer el motivo por fila; corregir en la fuente, nunca en Plata |
| `publicar_dataset.py --verificar` falla | Cambió una salida | Si el cambio es intencional, regenerar el manifiesto y documentarlo en el PR |

### 9.7 Cambiar a datos reales

Cuando llegue la autorización de la unidad de salud:

1. Exportar los registros por turno (censo de pacientes, receta colectiva, DROA)
   al esquema de [`docs/E0/esquema-inventario.md`](E0/esquema-inventario.md),
   sin datos personales.
2. Guardarlos fuera de Git y correr
   `python src/preprocesar_inventario.py --input <ruta_privada>`. Una fuente real
   no hereda los metadatos sintéticos.
3. Repetir el pronóstico y el multivariado. **No** correr `publicar_dataset.py`:
   sólo acepta filas con `es_sintetico=1` y así debe seguir.

## 10. Limitaciones y siguientes pasos

- Obtener la autorización y repetir los análisis con datos reales.
- Validar un modelo de riesgo a un turno, que responda la pregunta inicial.
- Publicar el tablero y conseguir una auditoría externa.
- Cerrar AI-02, AI-08, AI-09 y AI-11.

## 11. Lecciones técnicas

- Medir antes y después con las mismas entradas evitó optimizar a ciegas.
- Revisar supuestos cambió qué estadístico reportar.
- La revisión entre compañeros detuvo defectos, pero no siempre se hizo.
- El tiempo hay que estimarlo antes y registrarlo el mismo día.
- La autorización de datos reales debe gestionarse desde el inicio.

# Parte II · Relatoría final (E0 a E4)

## 1. Qué nos propusimos

Construir en cinco semanas un observatorio reproducible que capture datos públicos
de Colima, los limpie por capas con puertas de calidad, y anticipe el riesgo de
desabasto de insumos con pronóstico, experimento y análisis multivariado. Las metas
medibles de E0 eran: captura automática con disponibilidad ≥ 95 %, al menos 36
periodos de historia y Oro completo.

## 2. Qué hicimos

| Etapa | Fecha (tag) | Qué se hizo | Quién | Horas registradas |
|---|---|---|---|---|
| E0 | 9-nov (`e0`) | Propuesta, entrevista, extractores DGE y Open-Meteo, captura diaria en Actions | Ian: extractores y automatización. Carlos: análisis ético, plan de datos | Ian 5.5 · Carlos 5.5 |
| E1 | 13-nov (`e1`) | Generador sintético, limpieza con cuarentena, integración dengue–clima | Carlos: prototipo (`feature/e1`). Ian: versión híbrida | Ian 0.5 · Carlos 1.25 |
| E2 | 23-nov (`e2`) | DENUE y Marco Geoestadístico, mapa de farmacias | Carlos: GeoPandas, SCIAN, ética. Ian: descarga y correcciones | Ian 1.5 · Carlos 3.5 |
| E3 | 3-dic (`e3`, tres días tarde) | Optimización medida, evaluador de errores, multivariado, dataset publicado | Carlos: evaluador y datasheet (PR #2). Ian: PR #1 y #3 a #6 | Ian 3.32 · Carlos 3.75 |
| Estadística y Calidad | 3 y 4-dic | Pronóstico (PR #9), factorial (#8), PSP (#7), CI y Sello TDL (#10), firma de Quality Lead (#11) | Ian; Carlos firma y revisa | Sin registro |
| E4 | 4-dic | Tablero rediseñado (#13), reporte técnico (#14), este reporte final | Ian y Carlos | Sin registro |

Las horas salen de [`calidad/resumen_psp.md`](../calidad/resumen_psp.md). Las de
Ian en E1 a E3 se reconstruyeron desde Git y son una **cota inferior**; las de
Carlos se declararon después del trabajo. El 3 y el 4 de diciembre no se registró
tiempo. Totales registrados: Carlos 14.0 h e Ian 10.8 h.

**El Demo Day del 2 de diciembre no se realizó**, así que no hubo pitch ni demo en
vivo frente al jurado.

## 3. Qué decidimos y por qué

| Decisión | Por qué | Alternativa descartada |
|---|---|---|
| Inventario sintético con el mismo esquema que el real (E1) | La autorización no llegó y E1 no podía esperar | Detener el proyecto o usar sólo series públicas |
| Plata, Oro y cuarentena fuera de Git | Ningún dato real de clínica puede terminar publicado por error | Versionar todo y depender de la disciplina del equipo |
| Descarga masiva de DENUE en vez de la API (E2) | No hacía falta token ni guardar credenciales | Esperar el token de la API |
| Medir errores contra la verdad del generador (E3) | Salidas iguales prueban que nada cambió, no que sean correctas | Comparar sólo contra la versión anterior |
| Pillai y PERMANOVA (E3) | Mardia rechazó la normalidad multivariada | Wilks suponiendo normalidad |

## 4. Qué salió mal y cómo lo corregimos

Los números son los del registro de defectos de cada integrante
([Ian](../calidad/defectos-ian.csv), [Carlos](../calidad/defectos-carlos.csv)).

| Defecto | Etapa | Problema | Corrección |
|---|---|---|---|
| Ian #1 (25 min) | E0 | 12 semanas fallaban: los PDF de la DGE parten nombres ("COLI M A") | Normalizar espacios antes de comparar entidades |
| Ian #7 (20 min) | E0 | Una ciudad desapareció del CSV por un fallo de la API | Reintentos y conservar el último dato bueno |
| Carlos #4 a #6 | E1 | Prototipo: unicidad fila por fila, CSV escrito antes de validar, banderas después de imputar | Versión híbrida `26823f0` |
| Carlos #7 a #10 | E2 | Conteos incompletos, duplicados, geometrías y linaje | Corregidos en `bbbd944` |
| Ian #15 | E1 → E3 | El consumo con desabasto se marcaba como atípico y borraba la señal | Regla nueva en E3; filas alteradas de 38 a 0 |
| Carlos #11 | E3 | El datasheet se subió vacío | Detectado en la revisión del PR #2 |

**Lo que sigue mal:** E3 se etiquetó tres días tarde, no hubo auditoría cruzada,
no se registraron estimaciones de tiempo, varios PR entraron sin aprobación
registrada (AI-11) y la autorización de datos reales no llegó.

## 5. Qué aprendimos de cada materia

**Ingeniería de Datos.** Separar el pipeline en capas hizo posible regenerar todo
desde Bronce y dejar los datos reales fuera de Git por diseño. Un ejemplo: el CI
corre el pipeline completo desde un clon limpio en cada PR. Una puerta que no se
ejecuta sola no protege a nadie.

**Análisis Estadístico.** Los supuestos deciden qué se puede afirmar. En el
pronóstico, Holt-Winters ganó en error, pero sus residuos no son ruido blanco en el
rezago 14 por las semanas sin surtido. Por eso se reporta con un escenario sin
surtido y no como una cifra segura.

**Calidad en los Sistemas de Información.** La calidad se mide o no existe. La
disponibilidad de la captura salió de la bitácora de Actions (99.3 % por tiempo,
92.9 % por ranuras) y no de una impresión. Pero PSP sólo funciona si el tiempo se
anota el mismo día; reconstruirlo desde Git da una cota inferior.

## 6. Reflexiones individuales

### Ian Olave

En Ingeniería de Datos aprendí que el diseño protege más que las reglas: dejar
Plata y Oro fuera de Git evita un error que no depende de acordarse. En Estadística
aprendí a leer los supuestos antes que el resultado; el MANOVA cambió de estadístico
por la prueba de Mardia. En Calidad aprendí que mis horas reconstruidas desde Git
no son evidencia suficiente. Para el siguiente proyecto voy a estimar y registrar
el tiempo el mismo día y a pedir revisión de cada PR antes de fusionar.

### Carlos Ramirez

En Ingeniería de Datos aprendí que un script que corre no garantiza datos
confiables: mi prototipo de E1 escribía el CSV antes de validar y calculaba las
banderas después de imputar, y en E2 hubo duplicados y problemas de linaje. Por eso
importan las capas, la cuarentena y conservar el origen de cada dato. En Estadística,
al construir el evaluador de errores, aprendí que un solo promedio esconde
problemas: hacen falta resultados por semilla, validación y falsos positivos, y con
datos sintéticos sólo se evalúa el método. En Calidad aprendí que la revisión de
otra persona detiene defectos que el autor no ve, y que dejé el tiempo para después.
Voy a estimar antes de empezar, registrar el mismo día y revisar cada cambio.

## 7. Evidencias

- Etiquetas: [`e0`](https://github.com/IanOlave0/ops-salud-colima/tree/e0),
  [`e1`](https://github.com/IanOlave0/ops-salud-colima/tree/e1),
  [`e2`](https://github.com/IanOlave0/ops-salud-colima/tree/e2),
  [`e3`](https://github.com/IanOlave0/ops-salud-colima/tree/e3).
- Relatorías de etapa: [E1](relatoria-E1.md), [E2](relatoria-E2.md), [E3](relatoria-E3.md).
- Pull requests #1 a #14: <https://github.com/IanOlave0/ops-salud-colima/pulls?q=is%3Apr>
- Notebooks: [`laboratorio/`](../laboratorio/). Figuras: [`docs/E1/pronostico/figuras/`](E1/pronostico/figuras/),
  [`docs/E2/experimento/figuras/`](E2/experimento/figuras/), [`docs/E3/figuras/`](E3/figuras/).
- Registros PSP: [`calidad/`](../calidad/).

# Parte III · Modelo de negocio y sostenibilidad

**Todas las cifras de esta parte son supuestos del equipo**, salvo donde se indica
la fuente. Sirven para mostrar la estructura del negocio y deben confirmarse con
la unidad de salud antes de cobrar. Montos en pesos mexicanos (MXN) al mes, con
USD 1 = MXN 18 como supuesto.

## 1. Quién paga y por qué

- **Cliente:** la administración de la unidad de salud o la jefatura de abasto que
  decide los pedidos (ficha de E0).
- **Problema validado en la entrevista de E0:** el desabasto se detecta de forma
  reactiva, por reporte de turno, y los pedidos se basan en pacientes, conteo de
  stock y experiencia. La persona entrevistada dijo que con aviso de un turno o una
  semana evitarían el desabasto ([entrevista](E0/Entrevista.md)).
- **Qué compra:** un aviso anticipado de riesgo por insumo, un tablero semanal y
  datos con calidad medida (cuarentena, completitud y bitácora).
- **Por qué pagaría:** el precio tiene que ser menor que lo que cuesta un desabasto
  (compras urgentes, consultas que no se atienden). **No medimos ese costo.** Medirlo
  es la primera meta del piloto.

## 2. Precio (supuesto)

| Concepto | Precio |
|---|---|
| Implementación por unidad (una vez): mapear registros al esquema, convenio y capacitación | MXN 5 000 |
| Suscripción por unidad | MXN 1 500 al mes |

## 3. Costo de operar

| Concepto | Costo al mes | Base |
|---|---|---|
| GitHub (repositorio, Actions, Pages) | MXN 0 | Plan gratuito para repositorios públicos |
| Open-Meteo con uso comercial | ≈ MXN 1 800 (USD 99) | El plan gratuito no permite uso comercial. El extractor usa el archivo histórico; el plan Professional cuesta USD 99 y el Standard USD 29, según la página de precios de Open-Meteo. Verificar qué plan incluye el archivo |
| Mantenimiento técnico: 8 h × MXN 250 | MXN 2 000 | Supuesto: revisar corridas, cuarentena y dependencias |
| Dominio | ≈ MXN 25 | Supuesto: MXN 300 al año |
| **Costo fijo** | **≈ MXN 3 825** | |
| Soporte por unidad: 2 h × MXN 250 | MXN 500 por unidad | Supuesto |

**Costo que absorbe el cliente:** pasar el reporte de turno al esquema. Con 10 min
por turno son unas 15 h al mes de personal de la unidad (supuesto). Si no se
automatiza desde sus sistemas, este costo puede pesar más que la suscripción.

## 4. Punto de equilibrio

Cada unidad deja MXN 1 500 − 500 = MXN 1 000 al mes para cubrir el costo fijo.

| Unidades | Ingreso | Costo | Resultado mensual |
|---|---|---|---|
| 2 (piloto) | 3 000 | 4 825 | −1 825 |
| 4 | 6 000 | 5 825 | +175 |
| 5 | 7 500 | 6 325 | +1 175 |
| 10 | 15 000 | 8 825 | +6 175 |

El equilibrio está en **4 unidades**. Si el piloto muestra que el clima no aporta
al pronóstico, se puede quitar Open-Meteo: el costo fijo baja a unos MXN 2 025 y el
equilibrio a 3 unidades. La implementación (MXN 5 000 por unidad) cubre las horas
de arranque y no se cuenta en la tabla.

## 5. Sostenibilidad: cómo llegar ahí

1. **Piloto sin costo (0 a 6 meses).** Convenio académico con una unidad,
   autorización por escrito y datos sin identificadores. Metas: validar el modelo
   a un turno con datos reales y medir cuántos desabastos hay y cuánto cuestan.
2. **Cobro (desde el mes 7), sólo si el piloto valida el modelo.** Ofrecer la
   suscripción a 4 o más unidades. Para una dependencia de gobierno la compra pasa
   por su proceso de adquisiciones, que puede tardar.
3. **Mientras tanto:** buscar convocatorias de emprendimiento e incubación, que la
   guía del proyecto ofrece apoyar. El código seguiría abierto (MIT); lo que se
   cobra es la operación, el soporte y la integración con los datos de cada unidad.

**Riesgos:** que la autorización no llegue, que el modelo no supere a la
experiencia del personal, y que la captura manual sea demasiado pesada para la
unidad. Cualquiera de los tres detiene el cobro.

## Uso de IA generativa

Se usó **Claude Code (Anthropic)** para asistencia en programación, pruebas,
revisión y redacción, incluido este reporte. El equipo revisó el contenido y
responde por él.
