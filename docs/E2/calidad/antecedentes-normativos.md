# Antecedentes normativos: ISO/IEC 9126, SQuaRE e ISO 9001

Fechas y ediciones verificadas el 3 de diciembre de 2026.

## De ISO/IEC 9126 a la familia ISO/IEC 25000 (SQuaRE)

ISO/IEC 9126 (1991, revisada en cuatro partes entre 2001 y 2004) definía un modelo
de calidad del software con seis características. Tenía dos problemas: sus partes
de métricas eran informes técnicos que no se aplicaban igual en todos lados, y
estaba separada de ISO/IEC 14598, la norma de *cómo* evaluar. SQuaRE (*Systems and
software Quality Requirements and Evaluation*) juntó modelo, métricas, requisitos y
proceso de evaluación en una sola familia y reemplazó a las dos.

| Parte de SQuaRE | Qué cubre | Qué sustituye |
|---|---|---|
| ISO/IEC 2500n | Gestión de la calidad (guía, planeación) | Partes generales de 9126 y 14598 |
| ISO/IEC 2501n | Modelos de calidad: **25010** (producto y uso), **25012** (datos) | ISO/IEC 9126-1 |
| ISO/IEC 2502n | Medición: 25022, 25023, 25024 (métricas de uso, producto y datos) | ISO/IEC 9126-2, -3 y -4 |
| ISO/IEC 2503n | Requisitos de calidad (25030) | No existía |
| ISO/IEC 2504n | Proceso de evaluación (25040) | ISO/IEC 14598 |

### Cómo cambiaron las características del producto

| ISO/IEC 9126-1 (2001) | ISO/IEC 25010:2011 | ISO/IEC 25010:2023 (vigente) |
|---|---|---|
| Funcionalidad | Adecuación funcional | Adecuación funcional |
| (subcaracterística *seguridad* dentro de funcionalidad) | **Seguridad** como característica propia | Seguridad |
| (subcaracterística *interoperabilidad*) | **Compatibilidad** como característica propia | Compatibilidad |
| Fiabilidad | Fiabilidad | Fiabilidad |
| Usabilidad | Usabilidad | **Capacidad de interacción** |
| Eficiencia | Eficiencia de desempeño | Eficiencia de desempeño |
| Mantenibilidad | Mantenibilidad | Mantenibilidad |
| Portabilidad | Portabilidad | **Flexibilidad** |
| — | — | **Protección** (*safety*), nueva |

Seis características en 9126, ocho en 25010:2011 y nueve en 25010:2023. La calidad
**en uso** (efectividad, eficiencia, satisfacción, ausencia de riesgo, cobertura de
contexto) salió del modelo de producto en 2023 y pasó a ISO/IEC 25019.

**Los datos.** 9126 no tenía un modelo para la calidad de los datos. ISO/IEC 25012
(2008) lo agregó con 15 características, divididas en inherentes (exactitud,
completitud, consistencia, credibilidad, actualidad), inherentes y dependientes del
sistema (accesibilidad, conformidad, confidencialidad, eficiencia, precisión,
trazabilidad, comprensibilidad) y dependientes del sistema (disponibilidad,
portabilidad, recuperabilidad). Es el modelo con el que se evaluó la capa Oro
(`iso25012.md`).

## ISO 9001 y su enfoque a procesos

ISO 9001 no evalúa un producto de software: certifica el **sistema de gestión de la
calidad** de una organización. La edición vigente es **ISO 9001:2026**, publicada el
16 de septiembre de 2026; reemplaza a ISO 9001:2015, cuyos certificados siguen
válidos durante la transición (hasta septiembre de 2029).

El **enfoque a procesos** de ISO 9001 pide:

1. Identificar los procesos, sus entradas, salidas y responsables.
2. Gestionarlos como un sistema con el ciclo **Planificar, Hacer, Verificar, Actuar** (PHVA).
3. Pensar en riesgos: prever lo que puede salir mal antes de que pase.
4. Decidir con evidencia, no con opinión.

### El observatorio visto como procesos

| Proceso | Entrada | Salida | Control (Verificar) |
|---|---|---|---|
| Captura | Sitios de la DGE y Open-Meteo | Bronce | Bitácora de Actions, `validar.py`, disponibilidad |
| Limpieza e integración | Bronce | Plata y cuarentena | Puerta 1 (esquema, reglas, motivo de rechazo) |
| Análisis | Plata y Oro | Pronóstico, experimento, mapa PCA | Puerta 3 (supuestos estadísticos) |
| Publicación | Oro | Dataset y tablero | Manifiesto SHA-256, revisión de PR |
| Mejora | Hallazgos y registros PSP | Acciones correctivas | Auditoría interna, retrospectiva |

El ciclo PHVA del equipo: **Planificar** con el plan SQA y los objetivos OC-1 a OC-3;
**Hacer** en ramas con PR; **Verificar** con CI, mediciones y auditoría; **Actuar** con
el cierre de hallazgos.

## Relación entre las normas

| Pregunta | Norma |
|---|---|
| ¿La organización trabaja con un proceso controlado? | ISO 9001 |
| ¿El software es bueno? | ISO/IEC 25010 (antes 9126) |
| ¿Los datos son buenos? | ISO/IEC 25012 |
| ¿Cómo se mide y cómo se evalúa? | ISO/IEC 2502n y 25040 (antes 9126-2/3/4 y 14598) |

ISO 9001 puede pedir que una organización defina cómo evalúa sus productos; SQuaRE
le da el modelo y las métricas para hacerlo. Una certifica la organización, la otra
evalúa el producto. No se sustituyen.

## Fuentes

- ISO/IEC 25010:2023, página del catálogo: <https://www.iso.org/standard/78176.html>
- ISO 9001:2026, revisión publicada en septiembre de 2026 (resúmenes de organismos certificadores, p. ej. LRQA y TÜV SÜD).
- ISO/IEC 25012:2008, catálogo de ISO.
