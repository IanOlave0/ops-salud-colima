# Licencia del dataset

Este dataset combina trabajo propio con datos públicos de terceros. Cada parte
conserva su licencia.

## 1. Trabajo propio: CC BY 4.0

Se publica bajo **Creative Commons Atribución 4.0 Internacional (CC BY 4.0)**
(https://creativecommons.org/licenses/by/4.0/deed.es):

- todo `inventario_turno_sintetico.csv`, que es sintético de principio a fin;
- en `colima_semanal.csv` y `farmacias_municipio.csv`, las columnas derivadas:
  imputaciones, banderas, variables `*_analisis`, escalados, categorías,
  densidades, áreas calculadas y columnas de linaje;
- esta documentación (`README.md`, `LICENSE.md`, `manifest.json`).

Puede copiar, redistribuir y adaptar este material para cualquier fin, siempre
que dé crédito, enlace la licencia e indique si hizo cambios. Atribución
sugerida:

> Ian Olave y Carlos Ramirez, *Observatorio de presión operativa
> en salud de primer nivel, Colima*, dataset versión e3, CC BY 4.0.

El código que genera el dataset está bajo licencia MIT (ver `LICENSE` en la raíz
del repositorio).

## 2. Datos de terceros: conservan los términos de su fuente

Los valores originales que vienen de estas fuentes **no se re-licencian**. Para
usarlos, aplique los términos de cada fuente y cítela:

| Fuente | Columnas | Términos | Atribución requerida |
|---|---|---|---|
| Open-Meteo, Historical Weather API | clima de `colima_semanal.csv` (`temp_media_c`, `precipitacion_mm`, `humedad_media_pct`, `dias_lluvia*`) | Datos bajo CC BY 4.0 (https://open-meteo.com/en/licence) | "Weather data by Open-Meteo.com", con enlace a la licencia |
| Secretaría de Salud, Dirección General de Epidemiología (DGE) | dengue de `colima_semanal.csv` (`probables_*`, `dng_*`, `dcsa_dg_*`, `confirmados_*`, `defunciones_*`) | Información pública de libre uso; la cita de la fuente es el requisito | "Fuente: Secretaría de Salud, DGE, Panorama Epidemiológico de Dengue", con la liga de la columna `url` y la fecha de consulta (`extraido_en_dengue`) |
| INEGI, DENUE 05/2026 | conteos de farmacias de `farmacias_municipio.csv` | Términos de Libre Uso de la Información del INEGI (https://www.inegi.org.mx/inegi/terminos.html) | "Fuente: INEGI, Directorio Estadístico Nacional de Unidades Económicas (DENUE) 05/2026" |
| INEGI, Marco Geoestadístico 2025-12 | `municipio`, `pob_total` y los polígonos de los que sale `area_km2` | Términos de Libre Uso de la Información del INEGI | "Fuente: INEGI, Marco Geoestadístico" |

Ninguna de estas instituciones avala, patrocina ni revisó este proyecto, y los
análisis no representan su postura.

Términos consultados el 2 de diciembre de 2026. Pueden cambiar: revise la página
de cada fuente antes de un uso distinto al académico.
