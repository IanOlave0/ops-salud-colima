# Retrospectiva PSP, E0 a E3

Datos: registros individuales `calidad/tiempo-*.csv` y `calidad/defectos-*.csv` y
su resumen `calidad/resumen_psp.md` (generado con `python src/e3/psp.py resumir`,
PR #7). Escrita el 3 de diciembre de 2026.

## Advertencia sobre los datos

Sólo E0 tiene tiempo registrado en el momento. En E1, E2 y E3 nadie lo registró:
las horas de Ian se **reconstruyeron desde Git** y las de Carlos las **declaró él
después del trabajo**. En la reconstrucción, los commits de cada persona se
agrupan en sesiones (huecos de menos de 90 min) y cada sesión suma 30 min previos
al primer commit. Es una **cota inferior**: un commit grande hecho después de horas
de trabajo cuenta 30 min. Por eso:

- las horas reconstruidas de Ian están subestimadas (su E1 sale en 0.5 h aunque fue el pipeline completo);
- los defectos por hora salen inflados y **no se pueden comparar** con E0;
- **la exactitud de las estimaciones no se puede medir**: no se registró ninguna estimación.

Los defectos de E1 a E3 también se reconstruyeron desde commits y PR, cada uno con su
evidencia. Carlos revisó las filas que se le atribuyen el 3 de diciembre (PR #11). El 4 de
diciembre sustituyó sus horas reconstruidas de E1 a E3 por sus horas reales, marcadas
`declarado`: se anotaron después del trabajo, no el mismo día. Las de Ian siguen
reconstruidas.

## Tiempo

| Entrega | Ian (h) | Carlos (h) | Origen (Ian / Carlos) |
|---|---|---|---|
| E0 | 5.5 | 5.5 | Declarado |
| E1 | 0.5 | 1.25 | Reconstruido, cota inferior / Declarado después |
| E2 | 1.5 | 3.5 | Reconstruido, cota inferior / Declarado después |
| E3 | 3.3 | 3.75 | Reconstruido, cota inferior / Declarado después |

**Las columnas no son comparables:** una es cota inferior y la otra es memoria
declarada después. No sirven para comparar cuánto trabajó cada uno.

**Tiempo por fase en E0 (único dato registrado en su momento).** Ian: 53 % código, 21 %
planeación, 15 % documentación y 11 % entorno. Carlos: 64 % documentación, 36 % planeación. Ninguno
registró tiempo de diseño ni de revisión: el diseño se hizo mientras se programaba.

## Defectos inyectados y eliminados por fase

**Ian** (21 defectos)

| Entrega | Inyectados en diseño | Inyectados en código | Eliminados en revisión | Eliminados en pruebas | Yield antes de pruebas |
|---|---|---|---|---|---|
| E0 | 0 | 7 | 0 | 7 | 0 % |
| E1 | 0 | 0 | 0 | 0 | — |
| E2 | 0 | 5 | 5 | 0 | 100 % |
| E3 | 1 | 8 | 0 | 9 | 0 % |

**Carlos** (20 defectos)

| Entrega | Inyectados en planeación o documentación | Inyectados en diseño, código o pruebas | Eliminados en planeación o documentación | Eliminados en revisión | Yield antes de pruebas |
|---|---|---|---|---|---|
| E0 | 3 | 0 | 3 | 0 | 33 % |
| E1 | 0 | 3 | 0 | 3 | 100 % |
| E2 | 0 | 4 | 0 | 4 | 100 % |
| E3 | 3 | 7 | 0 | 10 | 100 % |

**Tipos más frecuentes** (escala de tipos de PSP): función (14), documentación (7),
datos (6) y verificación (6).

**Costo de corrección.** Sólo hay minutos en 20 de los 41 defectos. En Ian bajó de 12.1 min
por defecto en E0 a 5.2 en E2 y 7.6 en E3. En Carlos sólo hay dato en E0 (15 min).

## Rendimiento de las revisiones

El *yield* de PSP es la fracción de defectos que se quitan **antes** de probar.

- **Los defectos de Carlos se encontraron en revisión** (100 % de E1 a E3): Ian
  revisó sus PR y las ramas de E1 y E2 antes de integrarlas.
- **Los defectos de Ian se encontraron en pruebas** (0 % en E0 y E3): nadie revisó
  sus PR antes de fusionarlos. De los 6 PR fusionados, sólo 2 tienen revisión
  registrada en GitHub (hallazgo AI-11).
- La excepción es E2 (100 %): los 5 defectos de la fuente DENUE se encontraron en una
  revisión propia de Ian antes de fusionar.

La conclusión es directa: **la revisión funciona cuando se hace**. Los defectos de
Ian en E3 (memoria inflada, consumo marcado como atípico, Box's M infinito) se
encontraron corriendo pruebas y métricas, más caro que en una revisión.

## Qué cambió de E0 a E3

| Aspecto | E0 | E3 |
|---|---|---|
| Registro de tiempo | Declarado, por actividad | Ninguno en el momento (Ian: reconstruido; Carlos: declarado después) |
| Registro de defectos | Al momento, con causa | Reconstruido desde commits |
| Dónde se encuentran los defectos de Ian | Pruebas | Pruebas |
| Dónde se encuentran los defectos de Carlos | Documentación | Revisión |
| Defectos con evidencia enlazada (commit o PR) | 0 % | 100 % |
| Defectos por inyección en diseño | 0 | 3 (los primeros registrados) |

Mejoró la **trazabilidad** de los defectos. Empeoró la **disciplina de registro**:
el registro de E0 se abandonó en cuanto llegó la presión de E1.

## Qué hacemos en E4

1. **Estimar antes de empezar** cada tarea de E4 (minutos y tamaño) y anotar el real al terminar. Es la única forma de medir exactitud.
2. **Registrar tiempo el mismo día**, con la fase.
3. **Revisión obligatoria de cada PR** por la otra persona, con la lista del plan SQA §5, antes de fusionar.
4. **Registrar el defecto cuando se encuentra**, no al final.
5. Repetir `python src/e3/psp.py resumir` al cierre de E4 y comparar el yield de Ian.
