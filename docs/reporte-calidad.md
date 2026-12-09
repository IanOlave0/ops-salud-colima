---
title: "Reporte de hallazgos y recomendaciones · Calidad en los Sistemas de Información"
subtitle: "Observatorio de presión operativa en salud de primer nivel, Colima · Cierre de E4"
author: "Ian Olave y Carlos Ramirez (Quality Lead)"
date: "9 de diciembre de 2026"
lang: es
---

**Repositorio:** <https://github.com/IanOlave0/ops-salud-colima> · **Docente:** Mtra. Isis

**Alcance.** Este reporte evalúa el observatorio (código, datos y proceso) con base
en normas, y dice qué falta y en qué orden corregirlo. Cifras medidas entre el 3 y
el 8 de diciembre de 2026. El inventario por turno es **sintético**: lo que se
certifica es el sistema y su proceso, no datos de una clínica real.

## Resumen ejecutivo

**El producto es confiable; el proceso todavía no.** El sistema cumple los seis
criterios del Sello TDL con evidencia que cualquiera puede repetir. Las debilidades
están en cómo trabajamos: planeamos y medimos tarde, no estimamos tiempo y no
revisamos todos los cambios.

| Qué se evaluó | Norma | Resultado |
|---|---|---|
| Calidad del producto | ISO/IEC 25010:2023 | **4.0 de 5** en promedio en las nueve características; las más bajas son mantenibilidad y protección (3) |
| Calidad de los datos | ISO/IEC 25012:2008 | Exactitud 150 / 150, completitud de Oro 100 %, consistencia 12 / 12 reglas, trazabilidad 100 % |
| Fiabilidad de la captura | Plan SQA (IEEE 730), objetivo OC-3 | Disponibilidad **99.3 %** en 14 días; **4 de 4** ranuras a tiempo desde la acción correctiva |
| Auditoría | Las dos anteriores | 11 hallazgos, **0 críticos**: 7 cerrados, 2 parciales y 2 abiertos con plan |
| Madurez del proceso | MoProSoft, CMMI V3.0, PSP | CMMI nivel 1 (inicial); la parte técnica ya trabaja a nivel 2 |

**Las tres recomendaciones con más efecto:**

1. **Proteger `main` con una regla solo para PR** (cierra AI-02 y AI-11).
2. **Estimar y registrar el tiempo el mismo día** (cierra AI-09 y sube Estimación de CMMI de 0 a 1).
3. **Dividir las funciones de validación** antes de conectar datos reales (cierra AI-08).

## 1. Método

**Normas usadas.**

- **ISO/IEC 25010:2023** para el producto. Tiene nueve características: la edición
  2023 renombra usabilidad y portabilidad, y agrega protección (*safety*).
- **ISO/IEC 25012:2008** para los datos de la capa Oro.
- **IEEE 730** para el plan SQA, con los objetivos de calidad OC-1 a OC-3 de E0.
- **ISO 9001, MoProSoft (NMX-I-059-NYCE), SPICE, CMMI V3.0 y PSP/TSP** para el proceso.

**Regla.** Cada calificación sale de una medición o de un archivo del repositorio,
no de una opinión. Si no hay evidencia, la nota baja.

**Limitación del método.** La guía pedía una **auditoría cruzada** con otro equipo.
**No se hizo.** Hicimos una auditoría interna con las mismas normas. No es
independiente: quien audita escribió buena parte del código. Para reducir el sesgo,
cada hallazgo tiene evidencia verificable y la firma es de Carlos, que no escribió
las partes auditadas de Ian.

## 2. Calidad del producto (ISO/IEC 25010)

Escala: 5 cumple con margen y se mide solo; 4 cumple; 3 cumple en parte; 2 no
cumple, con plan; 1 sin evidencia.

| Característica | Métrica principal | Medición | Nota |
|---|---|---|---|
| Adecuación funcional | Requerimientos verificados | 24 / 25 = 96 % | 4 |
| Eficiencia de desempeño | Pipeline de inventario, 3 600 filas | 0.17 s y 77.7 MB | 5 |
| Compatibilidad | Mismo SHA-256 del dataset en dos entornos | Iguales (Python 3.13 local y 3.12 en CI) | 4 |
| Capacidad de interacción | Scripts con `--help` que no ejecutan nada | 15 / 17 → **17 / 17** | 4 |
| Fiabilidad | Disponibilidad A = MTBF / (MTBF + MTTR) | 99.3 % (92.9 % por ranuras) | 4 |
| Seguridad | Secretos, vulnerabilidades, datos personales | 0, 0 y 0 | 5 |
| Mantenibilidad | Cobertura; funciones con complejidad D o peor | 68 % (69 % el 8 dic); 5 de ≈ 200 | **3** |
| Flexibilidad | Cambiar de datos sintéticos a reales sin tocar código | Sí (`--fuente real`, 4 pruebas) | 4 |
| Protección | Salidas sintéticas que lo declaran | 100 % | 3 |

**Hallazgo principal: mantenibilidad.** `_validar_plata_detalle` tiene complejidad
ciclomática 64 (F) y `preprocesar_inventario.py` tiene índice de mantenibilidad C.
Está cubierto por pruebas (87 % del archivo), así que se puede dividir con red de
seguridad.

**Protección.** Hoy el riesgo está contenido porque todo resultado de inventario es
sintético y lo dice. Con datos reales, un pronóstico equivocado puede llevar a
pedir tarde: hará falta una advertencia en el tablero y revisión humana antes de
actuar.

Detalle: [`docs/E2/calidad/iso25010.md`](E2/calidad/iso25010.md).

## 3. Calidad de los datos (ISO/IEC 25012)

| Característica | Medición | Cumple |
|---|---|---|
| Exactitud | 150 / 150 valores de dengue leídos a mano en los PDF de la DGE | Sí (OC-2) |
| Completitud | 100 % de celdas en las tres tablas Oro; 45 / 46 semanas (97.8 %); 97.2 % de celdas de inventario **sin imputar** | Sí (OC-1 y Sello) |
| Consistencia | 12 / 12 reglas sin violaciones | Sí |
| Credibilidad | 100 % de filas con documento oficial o SHA-256 de su fuente | Sí |
| Actualidad | Última semana en Oro = última publicada (46) | Sí |
| Trazabilidad | 100 % de filas rastreables hasta su fuente | Sí |
| Comprensibilidad | Columnas Oro en el diccionario | 36 / 44 → **45 / 45** |
| Confidencialidad y conformidad | Columnas con datos personales (LFPDPPP) | 0 |

**Lo que las métricas no vieron.** La columna `riesgo_dengue` era exacta, completa y
consistente, pero no informaba nada: clasificaba un conteo **acumulado** y salía
`alto` en 43 de 45 semanas (hallazgo AI-03, ya corregido). La lección es que la
calidad de datos también exige revisar el **significado** de cada columna, no solo
contar nulos y reglas.

**Sobre el 100 % de completitud.** Es alto porque los faltantes se imputan antes de
llegar a Oro. Por eso reportamos también la completitud antes de imputar (97.2 %).

Detalle: [`docs/E2/calidad/iso25012.md`](E2/calidad/iso25012.md).

## 4. Fiabilidad de la captura

Medida con la bitácora real de GitHub Actions (33 ejecuciones, corte del 8 de
diciembre). Todas las ejecuciones terminaron bien. La única falla fue del
programador de GitHub: la ranura del 2 de diciembre no tuvo ejecución a tiempo.

| Ventana | Disponibilidad A | Ranuras a tiempo | Latencia mediana |
|---|---|---|---|
| Periodo completo | 99.6 % | 27 / 28 (96.4 %) | 8.1 h |
| Últimos 14 días | 99.3 % | 13 / 14 (92.9 %) | 8.75 h |
| Desde la acción correctiva (4 a 7 dic) | 100 % | 4 / 4 | 8.4 h |

**Eficacia de la acción correctiva (AI-05).** Mover el cron al minuto 17 **no**
redujo el retraso típico, que sigue en unas 8 h. La corrida de respaldo sí dio
margen: la latencia máxima bajó de 22.5 h a 14 h. Cuatro ranuras son pocas para
darlo por resuelto; es una señal a favor.

Detalle: [`docs/E1/calidad/fiabilidad.md`](E1/calidad/fiabilidad.md).

## 5. Hallazgos de la auditoría y su estado

Severidad: **crítico** publica datos falsos o personales, o deja al sistema sin
capturar; **mayor** incumple un requisito u objetivo, o vuelve engañoso un
resultado; **menor** afecta forma, documentación o mantenimiento.

| ID | Hallazgo | Norma o criterio | Sev. | Estado al 8 dic |
|---|---|---|---|---|
| AI-01 | Los entregables de Calidad de E1 no existían | IEEE 730; rúbrica E1 | Mayor | Cerrado (tarde, 3 dic) |
| AI-02 | No había CI y `main` no está protegida | ISO/IEC 25010, mantenibilidad | Mayor | **Parcial:** CI con 4 puertas activo; `main` sigue sin protección |
| AI-03 | `riesgo_dengue` clasificaba un acumulado | ISO/IEC 25012, exactitud semántica | Mayor | Cerrado |
| AI-04 | 8 columnas Oro sin diccionario | ISO/IEC 25012, comprensibilidad | Menor | Cerrado |
| AI-05 | Captura con 8 h de retraso y una ranura perdida | OC-3; ISO/IEC 25010, fiabilidad | Mayor | Cerrado; eficacia verificada en parte |
| AI-06 | `--help` ejecutaba la captura completa | ISO/IEC 25010, capacidad de interacción | Menor | Cerrado |
| AI-07 | La exactitud (OC-2) nunca se midió | ISO/IEC 25012, exactitud | Mayor | Cerrado (150 / 150) |
| AI-08 | Funciones de validación demasiado complejas | ISO/IEC 25010, mantenibilidad | Menor | **Abierto con plan** |
| AI-09 | Registros PSP incompletos y sin estimaciones | PSP | Mayor | **Parcial:** horas de Ian reconstruidas; E4 sin registro |
| AI-10 | README desactualizado | ISO/IEC 25010, capacidad de interacción | Menor | Cerrado |
| AI-11 | 4 de los 6 PR auditados se fusionaron sin revisión | IEEE 730, revisiones | Menor | **Abierto:** depende de AI-02 |

**Lo que la auditoría encontró bien:** ningún registro se borra en silencio (cada
rechazo lleva uno de 41 motivos probados); el pipeline se reproduce byte a byte
desde un clon limpio; cero secretos, vulnerabilidades y datos personales.

Detalle: [auditoría](E2/calidad/auditoria-interna.md) y
[cierre](E3/calidad/cierre-auditoria.md).

## 6. Madurez del proceso

| Modelo | Resultado | Lo que más frena |
|---|---|---|
| MoProSoft | Operación en nivel 1 con prácticas de nivel 2; Gestión y Alta Dirección en 0 y 1 | Se planeó y midió al final |
| CMMI V3.0 | **Nivel de madurez 1.** TS, PI, VV, CM, DQ y DM en nivel 2 | Estimación (0), Planificación, Monitoreo y Revisiones por Pares (1) |
| PSP | Tiempo de E0 declarado; E1 a E3 reconstruido desde Git (Ian) o declarado después (Carlos) | No hay ninguna estimación, así que la exactitud de estimación no se puede medir |

**Recomendación no cumplida.** En E3 nos recomendamos empezar a estimar y registrar
tiempo en E4. **No lo hicimos:** el 3 y 4 de diciembre no hay registro. Lo
reportamos porque es el mismo patrón que encontró la auditoría.

Detalle: [modelos de proceso](E3/calidad/modelos-proceso.md) y
[retrospectiva PSP](E3/calidad/retrospectiva-psp.md).

## 7. Sello TDL

| Criterio | Umbral | Medido | Cumple |
|---|---|---|---|
| Disponibilidad de la captura | ≥ 95 % en 14 días | 99.3 % | Sí |
| Completitud de Oro | ≥ 95 % | 100 % | Sí |
| Cobertura de pruebas | ≥ 60 % | 69 % (181 pruebas, 8 dic) | Sí |
| Secretos en el repositorio | 0 | 0 | Sí |
| Hallazgos críticos abiertos | 0 | 0 | Sí, con la salvedad de que la auditoría fue interna |
| Reproducibilidad | Un tercero obtiene lo mismo | SHA-256 iguales en el CI | Sí |

Estado: **solicitado**, con sus salvedades declaradas
([`sello-tdl.md`](E3/calidad/sello-tdl.md)).

## 8. Recomendaciones

En orden de prioridad. Cada una dice qué norma la respalda y cómo saber que se
cumplió.

| # | Recomendación | Norma | Cierra | Cómo se verifica |
|---|---|---|---|---|
| 1 | Proteger `main` con una regla solo para PR: CI en verde y una aprobación para fusionar, sin bloquear el push del bot de captura | ISO/IEC 25010, mantenibilidad; IEEE 730; CMMI Gestión de la Configuración y Revisiones por Pares | AI-02, AI-11 | La API de GitHub ya no responde *Branch not protected*; el siguiente PR muestra la aprobación |
| 2 | Estimar cada tarea antes de empezar y registrar el tiempo el mismo día | PSP; CMMI Estimación; MoProSoft, Administración de Proyectos Específicos | AI-09 | `calidad/tiempo-*.csv` con estimado y real por tarea |
| 3 | Dividir la validación de Plata en una función por regla, con las pruebas actuales como red | ISO/IEC 25010, mantenibilidad | AI-08 | `radon cc`: ninguna función en D o peor; las 181 pruebas siguen en verde |
| 4 | Seguir midiendo la captura y revisar el 17 de diciembre, cuando la falla del 2 de diciembre salga de la ventana | OC-3; ISO/IEC 25010, fiabilidad | AI-05 | `fiabilidad.py --actualizar`: 14 / 14 ranuras |
| 5 | Antes de usar datos reales: advertencia de uso en el tablero y revisión humana de cada alerta | ISO/IEC 25010, protección; LFPDPPP | Riesgo nuevo | Texto visible en el tablero y paso de revisión en la guía de operación |
| 6 | Pedir una auditoría a alguien externo al equipo | CMMI PQA; ISO 9001 §9.2, auditores imparciales | Salvedad del Sello | Reporte firmado por un tercero |

## 9. Reproducir las mediciones

```bash
pip install -r requirements-dev.txt
python -m unittest discover -s tests                         # 181 pruebas
coverage run --source=src -m unittest discover -s tests && coverage report
ruff check src tests && radon cc src -a -s
python src/calidad/iso25012.py --minimo-completitud 0.95     # datos (también en CI)
python src/calidad/fiabilidad.py --actualizar                # captura (requiere gh)
gitleaks git . --redact --log-opts="--all"                   # secretos
pip-audit -r requirements-e3.txt                             # vulnerabilidades
```

**Uso de IA.** Se usó Claude Code (Anthropic) como asistente para correr mediciones
y redactar. El equipo revisó las cifras y responde por ellas.
