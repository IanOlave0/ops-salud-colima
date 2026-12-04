# Tendencia: observabilidad de datos aplicada al observatorio

## Qué es

Las pruebas revisan el **código** antes de publicarlo. La observabilidad de datos
vigila los **datos** mientras el sistema corre, porque un pipeline puede pasar
todas sus pruebas y aun así publicar datos malos: la fuente cambió, llegó tarde o
llegó incompleta. Se suele organizar en cinco señales:

1. **Frescura:** ¿los datos llegaron cuando debían?
2. **Volumen:** ¿llegó la cantidad esperada de filas?
3. **Esquema:** ¿cambiaron columnas o tipos?
4. **Distribución:** ¿los valores se salen de lo normal?
5. **Linaje:** ¿de dónde viene cada dato y qué depende de él?

## Por qué importa aquí

El observatorio depende de dos fuentes que no controlamos: los PDF semanales de la
DGE y la API de Open-Meteo. Nuestra única falla de disponibilidad no fue un error de
código. GitHub no corrió la captura a tiempo (AI-05), y lo descubrimos tres semanas
después, al medir la fiabilidad a mano. Con observabilidad nos habríamos enterado el
mismo día.

## Lo que ya tenemos y lo que falta

| Señal | Lo que ya hace el observatorio | Lo que falta |
|---|---|---|
| Frescura | `fiabilidad.py` mide latencia y ranuras perdidas | Correrlo en cada captura y **avisar** si la última ejecución exitosa tiene más de 24 h |
| Volumen | El extractor exige 32 entidades por semana; `validar.py` exige 36 periodos | Comparar filas nuevas contra la semana anterior y avisar si caen |
| Esquema | La puerta 1 valida esquema y tipos; si no cumple, va a cuarentena | Avisar cuando la cuarentena deje de estar vacía (hoy sólo se ve en el reporte) |
| Distribución | Atípicos marcados con IQR y puntaje z robusto | Vigilar la proporción de atípicos por semana; un salto indica un cambio en la fuente |
| Linaje | URL, fecha de extracción y SHA-256 en cada fila de Oro (trazabilidad 100 %) | Ninguno: es la señal más completa |

## Propuesta para E4 (sin herramientas de pago)

Un paso más en `bronce.yml`, después de capturar, que corra un script `observar.py`
con cuatro comprobaciones (última ejecución exitosa < 24 h, filas nuevas ≥ 90 % de la
semana anterior, cuarentena vacía, atípicos < 10 %) y escriba el resultado en el
resumen de la corrida. Si alguna falla, el flujo abre un *issue* con la etiqueta
`calidad`. Eso convierte la bitácora que hoy medimos al final en una alarma diaria,
sin servicios externos y con el mismo `GITHUB_TOKEN` (requeriría agregar el permiso
`issues: write`, el mínimo necesario).

## Relación con lo demás

La observabilidad es la versión continua de dos cosas que ya hicimos una vez: la
evaluación ISO/IEC 25012 (completitud, actualidad, trazabilidad) y la medición de
disponibilidad. También es el área de práctica de **Calidad de Datos (DQ)** que
agregó CMMI V3.0: medir la calidad de los datos de forma continua, no sólo al
entregar.
