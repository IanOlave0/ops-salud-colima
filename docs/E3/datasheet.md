# Datasheet for Datasets — Observatorio de Salud Colima

Este documento sigue el formato estandarizado propuesto por Gebru et al. (2021) para documentar la creación, composición y distribución del dataset del Observatorio de Presión Operativa en Salud de Primer Nivel para el estado de Colima.

## 1. Motivación
- **Propósito:** Proveer a terceros un conjunto de datos curado, limpio y agregado para el análisis y modelado predictivo del riesgo de desabasto de insumos médicos en clínicas de atención primaria, incorporando variables contextuales epidemiológicas y climáticas.
- **Creadores:** Ian Olave y Carlos [Apellido] (Proyecto académico, Ingeniería de Datos).
- **Contacto:** [Correo institucional o perfil de GitHub de los creadores].
- **Financiamiento:** Proyecto desarrollado en el marco de la Unidad 4 (Entregas E0 a E3).

## 2. Composición
- **Instancias:** El dataset contiene dos grandes bloques:
  1.  **Inventario por turno:** Registros operativos (existencia inicial, entradas, consumo, existencia final, desabasto, pacientes atendidos, personal disponible) a nivel de unidad y turno.
  2.  **Contexto semanal:** Agregados semanales de casos de dengue y variables meteorológicas (temperatura, precipitación) para el estado de Colima.
- **Datos sensibles:** El dataset **NO** contiene información personal de pacientes ni nombres reales de las clínicas. Las unidades están codificadas (ej. U01, U02) para proteger su identidad.
- **Variables derivadas:** Incluye banderas de trazabilidad (`imputado_consumo`, `imputado_personal`, `atipico_pacientes`, `atipico_consumo`), transformaciones (Z-score, Min-Max) y categorizaciones (nivel de stock).

## 3. Proceso de Recolección
- **Datos de inventario:** Generados sintéticamente mediante un script determinista (semillas del 42 al 47) que simula la operación de clínicas de primer nivel. En etapas posteriores, estos datos podrán ser sustituidos por registros reales, manteniendo el flag `es_sintetico` para trazabilidad.
- **Datos geográficos (E2):** Extraídos del DENUE (INEGI) y del Marco Geoestadístico (INEGI) mediante la API oficial y descargas directas.
- **Datos de salud y clima:** Extraídos automáticamente de la Dirección General de Epidemiología (DGE) y de la API de Open-Meteo. Todo mediante scripts de ETL (`src/extract_dengue.py`, `src/extract_clima.py`).
- **Fechas de recolección:** Documentadas mediante hashes SHA-256 y marcas de tiempo en los archivos JSON de metadatos.

## 4. Preprocesamiento / Limpieza
El pipeline de limpieza (E1) aplica las siguientes reglas estrictas:
- **Validación y Cuarentena:** Se rechazan registros con claves duplicadas, valores negativos, inconsistencias contables (existencia_final != existencia_inicial + entradas - consumo) o tipos de datos inválidos. Las filas inválidas se aíslan en un directorio de `cuarentena` (no se eliminan, para mantener auditoría).
- **Imputación de Consumo:** Se utiliza el balance de inventario (`existencia_inicial + entradas - existencia_final`). Si no es posible, se usa la mediana por (unidad, insumo, turno).
- **Imputación de Personal:** Se utiliza la mediana por (unidad, turno), con respaldos a nivel de turno y global.
- **Tratamiento de Atípicos:** Detección mediante el algoritmo MAD (Median Absolute Deviation) con umbral de 3.5. Los valores extremos no se eliminan; se winsorizan en variables de análisis (`consumo_analisis`, `pacientes_analisis`) y se marcan con banderas booleanas.
- **Documentación:** Se generan reportes JSON con el diagnóstico de mecanismos de faltantes (MCAR, MAR, MNAR) y la justificación de cada transformación aplicada.

## 5. Usos Recomendados
- Entrenamiento y validación de modelos de Machine Learning (clasificación o regresión) para predecir el desabasto de insumos.
- Análisis de correlación entre variables climáticas/epidemiológicas y la presión operativa de las clínicas.
- Evaluación comparativa de algoritmos de imputación de datos faltantes.
- Desarrollo de tableros de visualización geoespacial (ej. densidad de farmacias por municipio).

## 6. Usos NO Recomendados
- **NO** usar para auditorías clínicas o financieras: los datos de inventario actuales son sintéticos y no reflejan la operación real de una clínica.
- **NO** usar para vigilancia de personas ni para inferir ubicaciones exactas de pacientes.
- **NO** usar para tomar decisiones operativas en tiempo real (la granularidad es por turno y el pipeline no es un sistema transaccional en vivo).
- **NO** asumir que el conteo de farmacias (DENUE) representa la capacidad real de abastecimiento de una clínica.

## 7. Distribución y Mantenimiento
- **Licencia:** Creative Commons Atribución 4.0 Internacional (CC BY 4.0).
- **Atribución requerida:** "Fuente: INEGI (DENUE y Marco Geoestadístico), Secretaría de Salud (DGE) y Open-Meteo. Elaboración propia del Observatorio de Salud Colima."
- **Mantenimiento:** El dataset es mantenido por Ian Olave y Carlos [Apellido]. Las actualizaciones de datos públicos y la validación del pipeline se ejecutan automáticamente a través de GitHub Actions (workflows de CI/CD). Los artefactos derivados se versionan mediante tags (E1, E2, E3).