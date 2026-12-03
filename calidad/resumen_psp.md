# Resumen PSP por entrega

Generado por `python src/e3/psp.py resumir` a partir de `calidad/tiempo-*.csv` y `calidad/defectos-*.csv`. No editar a mano.

- **Tiempo reconstruido:** Sesiones de commits con huecos < 90 min; 30 min previos al primer commit de cada sesion. Cota inferior.
- **Yield:** defectos eliminados antes de pruebas (planeacion, diseno, codigo, revision) / total.
- **Exactitud de estimaciones:** no medible: no se registraron estimaciones de tiempo antes de cada entrega.
- **Ojo:** donde el tiempo es reconstruido, las horas son una cota inferior (un commit grande cuenta solo 30 min) y por eso los defectos por hora salen inflados. Comparen entregas con cuidado y prefieran las horas declaradas cuando existan.

## Carlos

| Entrega | Horas | % reconstruido | Defectos | Defectos/h | Yield antes de pruebas | Min. medios de corrección |
|---|---|---|---|---|---|---|
| e0 | 5.5 | 0% | 3 | 0.55 | 33% | 15.0 |
| e1 | 0.5 | 100% | 3 | 6.0 | 100% | — |
| e2 | 0.62 | 100% | 4 | 6.49 | 100% | — |
| e3 | 2.25 | 100% | 10 | 4.44 | 100% | — |

**Tiempo por fase (minutos)**

| Entrega | planeacion | diseno | codigo | revision | pruebas | documentacion | entorno |
|---|---|---|---|---|---|---|---|
| e0 | 120 | 0 | 0 | 0 | 0 | 210 | 0 |
| e1 | 0 | 0 | 30 | 0 | 0 | 0 | 0 |
| e2 | 0 | 0 | 34 | 0 | 0 | 3 | 0 |
| e3 | 0 | 0 | 30 | 0 | 30 | 4 | 71 |

**Defectos: fase en que se eliminaron**

| Entrega | planeacion | diseno | codigo | revision | pruebas | documentacion | entorno |
|---|---|---|---|---|---|---|---|
| e0 | 1 | 0 | 0 | 0 | 0 | 2 | 0 |
| e1 | 0 | 0 | 0 | 3 | 0 | 0 | 0 |
| e2 | 0 | 0 | 0 | 4 | 0 | 0 | 0 |
| e3 | 0 | 0 | 0 | 10 | 0 | 0 | 0 |

## Ian

| Entrega | Horas | % reconstruido | Defectos | Defectos/h | Yield antes de pruebas | Min. medios de corrección |
|---|---|---|---|---|---|---|
| e0 | 5.5 | 0% | 7 | 1.27 | 0% | 12.1 |
| e1 | 0.5 | 100% | 0 | 0.0 | — | — |
| e2 | 1.5 | 100% | 5 | 3.33 | 100% | 5.2 |
| e3 | 3.32 | 100% | 9 | 2.71 | 0% | 7.6 |

**Tiempo por fase (minutos)**

| Entrega | planeacion | diseno | codigo | revision | pruebas | documentacion | entorno |
|---|---|---|---|---|---|---|---|
| e0 | 70 | 0 | 175 | 0 | 0 | 50 | 35 |
| e1 | 0 | 0 | 30 | 0 | 0 | 0 | 0 |
| e2 | 0 | 0 | 30 | 0 | 26 | 34 | 0 |
| e3 | 0 | 0 | 80 | 0 | 7 | 112 | 0 |

**Defectos: fase en que se eliminaron**

| Entrega | planeacion | diseno | codigo | revision | pruebas | documentacion | entorno |
|---|---|---|---|---|---|---|---|
| e0 | 0 | 0 | 0 | 0 | 7 | 0 | 0 |
| e1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| e2 | 0 | 0 | 0 | 5 | 0 | 0 | 0 |
| e3 | 0 | 0 | 0 | 0 | 9 | 0 | 0 |
