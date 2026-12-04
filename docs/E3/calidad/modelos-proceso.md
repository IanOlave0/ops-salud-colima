# Nuestro proceso frente a los modelos

Autoevaluación del 3 de diciembre de 2026. Evaluamos el proceso **del equipo de dos
personas durante E0 a E3**, no el código. Cada nivel se apoya en evidencia del
repositorio; cuando no hay evidencia, el nivel baja.

## 1. MoProSoft (NMX-I-059-NYCE)

MoProSoft organiza los procesos de una empresa pequeña de software en tres
categorías. La capacidad de cada proceso se evalúa de 0 a 5: 0 incompleto,
1 realizado, 2 gestionado, 3 establecido, 4 predecible, 5 en optimización.

| Categoría | Proceso | Nivel | Evidencia | Brecha concreta para subir un nivel |
|---|---|---|---|---|
| Alta Dirección | Gestión de Negocio | 0 | Hay cliente y pregunta (`docs/E0/propuesta.md`), pero no plan estratégico ni modelo de negocio | El modelo de negocio de E4: quién paga, cuánto y el costo de operar |
| Gestión | Gestión de Procesos | 1 | El plan SQA define cómo trabajamos, pero se escribió al final (AI-01) | Usar el plan **antes** de E4 y revisar si se siguió |
| Gestión | Gestión de Proyectos | 0 | Un solo proyecto; no aplica una cartera | No aplica a un equipo escolar de un proyecto |
| Gestión | Gestión de Recursos: conocimiento | 2 | Todo el conocimiento está versionado: docs, relatorías, diccionarios, PSP | Un índice único de la documentación |
| Gestión | Gestión de Recursos: humanos e infraestructura | 1 | Roles en el plan SQA; infraestructura gratuita (GitHub, Actions) | Asignar roles por entrega desde el inicio, no después |
| Operación | Administración de Proyectos Específicos | 1 | Hubo un plan de trabajo de E2 (documento local, no versionado) y el cronograma de la guía | Estimar tiempo antes de cada entrega y comparar con lo real (PSP); seguimiento semanal escrito |
| Operación | Desarrollo y Mantenimiento de Software | 1 (con prácticas de 2) | Requerimientos, pruebas automáticas (155), CI, ramas y PR, control de versiones, cuarentena | Revisiones de PR obligatorias (sólo 2 de 6 PR tuvieron revisión) y requerimientos **antes** de construir |

**Lectura.** Operación es la categoría más fuerte porque el trabajo técnico está
bien probado. Gestión y Alta Dirección son débiles: planeamos poco y medimos el
proceso tarde. Es el patrón típico de un equipo que empieza por el código.

## 2. CMMI V3.0

CMMI (ISACA, versión 3.0 de abril de 2023) organiza el modelo en áreas de práctica.
Cada práctica tiene un nivel (1 a 5) y la madurez de la organización va de 0 a 5:
inicial, gestionado, definido, cuantitativamente gestionado y en optimización.
V3.0 agregó áreas de Gestión de Datos (DM) y **Calidad de Datos (DQ)**, que aplican
directo a un observatorio.

| Área de práctica | Nivel alcanzado | Evidencia | Brecha |
|---|---|---|---|
| Desarrollo y Gestión de Requisitos (RDM) | 1 | `requerimientos.md` con comprobación por requisito | Escribirlos antes y rastrear cambios |
| Solución Técnica (TS) | 2 | Diseño documentado por entrega (`docs/E1/limpieza.md`, `integracion.md`, `multivariado.md`) | Comparar alternativas de diseño por escrito |
| Integración del Producto (PI) | 2 | Pipeline Bronce → Plata → Oro integrado y probado en CI | — |
| Verificación y Validación (VV) | 2 | 155 pruebas, cobertura 68 %, puerta de datos, auditoría de exactitud | Validación con el cliente real (sin datos autorizados) |
| Revisiones por Pares (PR) | 1 | 2 de 6 PR con revisión registrada | Revisión obligatoria (AI-11) |
| Gestión de la Configuración (CM) | 2 | Git, etiquetas por entrega, manifiesto SHA-256 del dataset | Proteger `main` (AI-02) |
| Aseguramiento de Calidad del Proceso (PQA) | 1 | Auditoría interna (no independiente) | Auditoría por alguien externo al equipo |
| Planificación (PLAN) | 1 | Plan de trabajo E2; cronograma de la guía | Un plan por entrega con tareas y responsables |
| Monitoreo y Control (MC) | 1 | Ficha de entrega con checklist | Revisar avance contra el plan a mitad de cada entrega |
| Estimación (EST) | 0 | No se registró ninguna estimación | Estimar con PROBE antes de E4 |
| Gestión de Riesgos y Oportunidades (RSK) | 1 | Tabla de riesgos en el plan SQA y en la propuesta | Revisarla en cada entrega |
| Gestión del Desempeño y Medición (MPM) | 1 | Métricas de calidad definidas y medidas una vez | Medirlas en cada entrega, no sólo al final |
| Análisis Causal y Resolución (CAR) | 2 | Cada defecto tiene causa y acción (registros PSP, AI-05 con causa raíz) | Buscar patrones entre defectos |
| Calidad de Datos (DQ) | 2 | Puerta de calidad, cuarentena con motivo, ISO/IEC 25012 medida en CI | Umbrales de calidad acordados con el cliente |
| Gestión de Datos (DM) | 2 | Capas, linaje, diccionario de Oro, datasheet | Política de retención de los datos reales |

**Nivel de madurez: 1 (inicial).** Para el nivel 2 (gestionado) todas sus áreas
deben estar en nivel 2. Nos frenan sobre todo **Estimación (0)**, **Planificación**,
**Monitoreo y Control** y **Revisiones por Pares**. La parte técnica (TS, PI, VV, CM)
ya trabaja a nivel 2.

## 3. Tabla comparativa de modelos

| | ISO 9001:2026 | MoProSoft | SPICE (ISO/IEC 15504, hoy ISO/IEC 33000) | CMMI V3.0 | PSP / TSP |
|---|---|---|---|---|---|
| **Qué evalúa** | Sistema de gestión de la calidad de cualquier organización | Procesos de empresas pequeñas de software | Capacidad de procesos | Madurez de la organización y capacidad de prácticas | Desempeño de cada ingeniero (PSP) y del equipo (TSP) |
| **Origen** | ISO, internacional | México (NMX-I-059-NYCE, 2005) | ISO/IEC | CMU-SEI; hoy ISACA | Watts Humphrey, SEI |
| **Para quién** | Cualquier sector | Empresas mexicanas pequeñas y medianas | Cualquier organización de software o sistemas | Organizaciones medianas y grandes | Personas y equipos de 2 a 20 |
| **Escala** | Certifica o no certifica | Capacidad 0 a 5 por proceso | Capacidad 0 a 5 por proceso | Madurez 0 a 5; nivel de práctica 1 a 5 | Sin niveles; métricas personales |
| **Costo de adopción** | Medio a alto (auditoría de certificación) | Bajo; pensado para PyMEs | Alto | Alto (evaluación con equipo certificado) | Bajo: una hoja de registro |
| **Qué nos aporta** | Enfoque a procesos y PHVA | Un mapa realista para un equipo pequeño | El marco de medición que usa MoProSoft | Áreas de datos (DM, DQ) y nombres precisos para nuestras brechas | Registros de tiempo y defectos que sí podemos llevar |
| **Aplicable a nuestro equipo** | Como guía, sin certificar | Sí, procesos de Operación | Sólo como referencia | Sí, para autoevaluar; una evaluación formal no | Sí, es el que usamos |

**Conclusión.** Para dos estudiantes, **PSP** es el modelo que se puede aplicar de
verdad y **MoProSoft** es el más realista para la organización. CMMI sirve para
nombrar con precisión lo que falta. El paso con más efecto y menos costo es empezar
a **estimar y registrar tiempo** en E4, porque mueve a la vez PSP, la
Administración de Proyectos Específicos de MoProSoft y el área de Estimación de CMMI.
