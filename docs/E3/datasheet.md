# Datasheet for Datasets — Observatorio de presión operativa en salud de primer nivel, Colima

Ficha del dataset publicado en [`dataset/`](../../dataset/README.md), versión
`e3`. Sigue el formato de Gebru et al. (2021), *Datasheets for Datasets*,
Communications of the ACM 64(12). Primera versión: Carlos Ramirez (PR #2).
Revisión con el dataset publicado: Ian Olave.

## 1. Motivación

**¿Para qué se creó?** Para estudiar si el riesgo de desabasto de insumos
médicos en unidades de primer nivel se puede anticipar un turno antes, a partir
de inventario, consumo, pacientes, personal y contexto (clima, dengue, oferta de
farmacias). Mientras no hay autorización para usar registros reales, el dataset
permite construir y probar el pipeline completo (limpieza, integración,
evaluación de errores y modelos) con datos que tienen el mismo esquema.

**¿Quién lo creó?** Ian Olave y Carlos Ramirez, estudiantes del Tecnológico
Nacional de México, Campus Colima, como proyecto integrador escolar (entregas E0
a E3).

**¿Quién lo financió?** Nadie. Es un proyecto escolar sin financiamiento.

## 2. Composición

**¿Qué contiene?** Tres tablas independientes:

| Archivo | Una fila es | Filas | Columnas | Clave única |
|---|---|---|---|---|
| `inventario_turno_sintetico.csv` | un insumo en un turno de una unidad | 3 600 | 28 | `unidad_id`, `fecha`, `turno`, `insumo_id` |
| `colima_semanal.csv` | una semana epidemiológica de 2026 en Colima | 45 | 42 | `anio`, `semana` |
| `farmacias_municipio.csv` | un municipio de Colima | 10 | 18 | `zona_codigo` |

El diccionario completo de columnas está en `dataset/README.md`.

**¿Es una muestra o está completo?**
- **Inventario:** es sintético y completo para lo que simula: 2 unidades × 120
  días (1 de julio al 28 de octubre de 2026) × 3 turnos × 5 insumos.
- **Serie semanal:** cubre las semanas 1 a 46 de 2026, salvo la **35**, que no
  se pudo extraer. No se inventan semanas.
- **Farmacias:** cubre los 10 municipios del estado.

**¿Qué hay en cada fila?** Valores crudos más columnas derivadas: banderas de
imputación y de atípicos, variables de análisis winsorizadas, escalados
Min-Max y Z-Score, categorías y linaje. Los valores originales nunca se
sobrescriben.

**¿Hay faltantes o defectos?** En el inventario, a propósito: el generador
inyecta faltantes y atípicos de captura (sección 3). Los faltantes de `consumo`
y `personal_disponible` se imputaron y están marcados
(`imputado_consumo` = 108 filas, `imputado_personal` = 96). Hay 46 filas con
`atipico_pacientes` y 30 con `atipico_consumo`. En la serie semanal no hubo
clima faltante en las 45 semanas y 7 semanas tienen `posible_atipico = 1`.

**¿Variable objetivo?** `desabasto` (1 en 211 filas, 5.86 %). Es sintética: sale
de la regla del generador `demanda > disponible`.

**¿Datos personales o sensibles?** No. No hay pacientes, personal, expedientes
ni diagnósticos. Las unidades `U01` y `U02` son ficticias; ninguna clínica real
está en el dataset.

**¿Cómo se relacionan las tablas?** No se unen por clave. El inventario no tiene
municipio ni semana epidemiológica. La serie semanal y las farmacias son
contexto para cuando existan datos reales asignados a una zona.

## 3. Proceso de recolección

**Inventario sintético.** `src/generar_sintetico.py` con semilla 42 (las
semillas 43 a 47 se usan sólo para evaluar errores, no forman parte del
dataset). Cómo se simula:
- **Demanda:** depende de los pacientes del turno (Poisson por turno), de un
  factor semanal y de ruido lognormal.
- **Reabasto:** pedido semanal los lunes, con 8 % de probabilidad de que falle.
- **Eventos:** días con evento meteorológico, con menos pacientes y personal.
- **Desabasto:** `desabasto = 1` cuando la demanda supera la existencia.
- **Defectos inyectados:**
  - faltantes MCAR en 2 % de `consumo` (72 filas);
  - faltantes MAR en 8 % de `personal_disponible` del turno nocturno (96);
  - faltantes MNAR en 10 % de los consumos del percentil 90 o más (36);
  - atípicos de captura en 1 % de `pacientes_atendidos`, multiplicados por 5
    (36).

**Dengue.** Documentos PDF semanales del *Panorama Epidemiológico de Dengue*
de la Dirección General de Epidemiología (gob.mx). Se extraen con
`src/extract_dengue.py`; la liga de cada semana queda en la columna `url`.

**Clima.** API histórico de Open-Meteo para la ciudad de Colima, agregado por
semana (`src/extract_clima.py`). Las dos series se capturan a diario a las 13:00
UTC con GitHub Actions (`.github/workflows/bronce.yml`). Las fechas de extracción
del snapshot van del 10 al 26 de noviembre de 2026 (`extraido_en_*`).

**Farmacias.** Descarga masiva oficial por entidad del DENUE edición 05/2026
(`denue_06_csv.zip`, sin token; ingesta del 24 de noviembre de 2026) y
polígonos municipales del Marco Geoestadístico versión 2025-12, ambos del
INEGI. Se cuentan las actividades SCIAN 464111 y 464112, y sólo se publican
conteos agregados (402 farmacias en total), nunca establecimientos individuales.

**Consideraciones éticas.** Ninguna fuente involucra personas. Los registros
reales de unidades de salud del IMSS están en trámite de autorización y **no**
forman parte de este dataset (`docs/etica-datos.md`, `docs/E0/analisis-etico.md`).

## 4. Preprocesamiento, limpieza y etiquetado

**Inventario** (`src/preprocesar_inventario.py`, `docs/E1/limpieza.md`):
- **Validación y cuarentena.** Se rechazan claves duplicadas, negativos, tipos
  inválidos y filas que no cumplen
  `existencia_final = existencia_inicial + entradas − consumo`. Las filas
  rechazadas van a cuarentena con su motivo. En este dataset la cuarentena quedó
  vacía; el script de publicación se niega a publicar si no lo está.
- **Imputación.** `consumo` se imputa por balance de inventario y, si no se
  puede, con la mediana por (unidad, insumo, turno). `personal_disponible` se
  imputa con la mediana por (unidad, turno), con respaldos por turno y global.
- **Atípicos.** Se marcan con MAD robusto por grupo
  (`|x − mediana| > 3.5·1.4826·MAD`, respaldo IQR si MAD = 0) y se winsorizan
  sólo en las columnas `*_analisis`. **Desde E3**, las filas limitadas por
  stock (`desabasto = 1` o `existencia_final = 0`) no se marcan ni se
  winsorizan: su consumo bajo es la falta de insumo, no un error de captura.
  Antes se recortaban hacia arriba y se borraba la señal de desabasto
  (`docs/E3/optimizacion.md` §7).
- **Transformaciones.** Min-Max, Z-Score, jornada, días de cobertura y nivel de
  stock.

**Serie semanal** (`src/integrar_publicos.py`, `docs/E1/integracion.md`):
- unión exacta por (año, semana);
- los duplicados se resuelven por la extracción más reciente;
- el clima faltante se marca antes de imputarlo;
- los atípicos climáticos se marcan, pero no se recortan.

**Farmacias** (`src/e2/`, `docs/E2/ENTREGA.md`): conteo por municipio y
actividad, área calculada del polígono y densidad por km², con huellas SHA-256
de cada insumo.

**¿Se conservan los datos crudos?** Sí, en `datos_crudos/` (Bronce versionado).
Todo el código de limpieza está en el repositorio, bajo licencia MIT.

## 5. Usos

**Usos ya realizados:**
- limpieza y diagnóstico de faltantes (E1);
- integración geoespacial (E2);
- optimización medida y evaluación de errores contra la verdad del generador
  (`docs/E3/optimizacion.md`);
- análisis multivariado con PCA, MANOVA y PERMANOVA
  (`docs/E3/multivariado.md`).

**Usos recomendados:**
- probar y enseñar métodos de limpieza, imputación y detección de atípicos con
  defectos conocidos;
- prototipar modelos de clasificación del desabasto y su pipeline antes de
  tener datos reales;
- análisis exploratorio de clima y dengue en Colima;
- mapas de oferta de farmacias por municipio.

**Usos NO recomendados:**
- **Concluir algo sobre el desabasto real.** El objetivo del inventario sale de
  una regla del generador; un modelo entrenado aquí aprende esa regla, no el
  comportamiento de una clínica.
- **Auditorías clínicas, financieras u operativas,** o decisiones en tiempo
  real: el inventario es sintético y el pipeline no es un sistema transaccional.
- **Vigilancia de personas** o inferir ubicaciones de pacientes.
- **Tomar el conteo de farmacias del DENUE como capacidad de abasto:** mide
  establecimientos registrados, no inventario.

## 6. Distribución

- **Dónde:** carpeta `dataset/` del repositorio
  https://github.com/IanOlave0/ops-salud-colima, fijada con el tag `e3`.
- **Formato:**
  - CSV UTF-8 con fin de línea `\n`;
  - `manifest.json` con el SHA-256, las filas y las columnas de cada tabla, y
    las huellas del Bronce y del código usados.
- **Licencia:** por partes (`dataset/LICENSE.md`):
  - **lo propio** (inventario sintético, columnas derivadas y documentación)
    bajo CC BY 4.0;
  - **los valores de terceros** conservan los términos de su fuente, que no se
    re-licencian:
    - Open-Meteo: CC BY 4.0;
    - DGE: información pública de libre uso con cita de la fuente;
    - INEGI: Términos de Libre Uso del INEGI.
- **Atribución:** "Fuente: INEGI (DENUE 05/2026 y Marco Geoestadístico),
  Secretaría de Salud (DGE, Panorama Epidemiológico de Dengue) y Open-Meteo.
  Elaboración propia: Ian Olave y Carlos Ramirez." Ninguna institución avala
  el proyecto.

## 7. Mantenimiento

- **Quién:** Ian Olave y Carlos Ramirez.
- **Contacto y errores:** issues del repositorio en GitHub.
- **Actualización:** `dataset/` es un corte. La captura diaria sigue
  actualizando el Bronce público, pero el dataset sólo cambia cuando se
  regenera con `python src/e3/publicar_dataset.py` y se publica una versión
  nueva.
- **Verificación:** `python src/e3/publicar_dataset.py --verificar` regenera las
  tablas y las compara contra `manifest.json`. El inventario siempre coincide.
  Las tablas públicas coinciden con el Bronce del tag `e3`.
- **Versiones anteriores:** los tags `e0`, `e1` y `e2` conservan el código y el
  Bronce de cada entrega. `e3` es la primera versión con dataset publicado.
- **Datos reales:** si el IMSS autoriza el uso de registros reales, **no se
  publicarán** en este dataset. Como mucho, y sólo con autorización expresa, se
  publicarían agregados sin el nombre de la unidad, en una versión separada y
  documentada.

## 8. Limitaciones, ética y datos personales (PII)

Esta sección reúne en un solo lugar lo que las secciones anteriores dicen sobre
privacidad, ética y límites.

**Datos personales (PII).**
- Ninguna columna identifica a personas: no hay nombres, números de seguridad
  social, CURP, expedientes, diagnósticos, recetas ni datos de contacto.
- `pacientes_atendidos` y `personal_disponible` son totales por turno, sin
  individuos.
- Las unidades `U01` y `U02` son ficticias.
- Del DENUE sólo se publican conteos por municipio, nunca establecimientos
  individuales, direcciones ni teléfonos.
- `src/e3/publicar_dataset.py` se niega a publicar filas con `es_sintetico ≠ 1`,
  inventarios con filas en cuarentena o columnas no revisadas.
- Plata y Oro, donde caerían los derivados de datos reales, están excluidos de
  Git.

**Ética.**
- Sólo se usan fuentes públicas y un generador sintético. Los términos de cada
  fuente se respetan y se citan (sección 6 y `dataset/LICENSE.md`).
- Ninguna institución (INEGI, Secretaría de Salud, Open-Meteo, IMSS) avala el
  proyecto, y los análisis no representan su postura.
- Los registros reales de unidades de salud están en trámite de autorización.
  Si llegan, se procesan sólo localmente y no entran a este dataset
  (`docs/etica-datos.md`, `docs/E0/analisis-etico.md`).

**Limitaciones.**
- **Objetivo sintético y circular:** `desabasto` sale de una regla del
  generador; un modelo entrenado aquí aprende esa regla.
- **Errores de detección restantes:** quedan unos 32 falsos positivos de
  `atipico_consumo` por semilla (consumos altos legítimos), y la precisión de
  `atipico_pacientes` es 0.82 en validación (`docs/E3/optimizacion.md` §7).
- **Serie semanal incompleta:** falta la semana 35.
- **Farmacias:** el DENUE mide oferta registrada, no inventario ni capacidad de
  abasto.
- **Mediciones de rendimiento:** se tomaron en una sola máquina; los tiempos
  absolutos cambian en otro equipo.
