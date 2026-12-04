# Plan de aseguramiento de la calidad del software (SQA)

**Observatorio de presión operativa en salud de primer nivel, Colima**
Estructura basada en IEEE Std 730-2014. Versión 1.0, 3 de diciembre de 2026.

> **Nota de honestidad.** Este plan correspondía a E1 (13 de noviembre). Se
> escribió el 3 de diciembre, después de E3. Describe lo que el equipo ya hacía
> en la práctica (PR con pruebas, cuarentena, registros PSP) y lo que se agregó
> al escribirlo (CI con cuatro puertas, medición de fiabilidad y de datos). Cada
> sección marca qué existía antes y qué es nuevo. El retraso es el hallazgo AI-01
> de la auditoría interna (`docs/E2/calidad/auditoria-interna.md`).

## 1. Propósito y alcance

**Propósito.** Que cualquier dato o hallazgo que publique el observatorio se pueda
rastrear, repetir y defender. El plan define qué se revisa, quién lo revisa, con
qué herramienta y qué pasa cuando algo falla.

**Alcance.** Todo lo que está en el repositorio:

| Producto | Ubicación | Responsable principal |
|---|---|---|
| Extractores de la capa Bronce (DGE, Open-Meteo, DENUE, Marco) | `src/extract_*.py`, `src/e2/descargar_*.py` | Ian |
| Pipeline Bronce → Plata → Oro y puertas de calidad | `src/preprocesar_inventario.py`, `src/integrar_publicos.py`, `src/e2/` | Ian |
| Análisis estadísticos (pronóstico, experimento, multivariado) | `src/e1/`, `src/e2/experimento_factorial.py`, `src/e3/multivariado.py` | Ian |
| Evaluador de errores, datasheet, ética | `src/e3/evaluar_errores.py`, `docs/E3/datasheet.md`, `docs/etica-datos.md` | Carlos |
| Dataset publicado | `dataset/` | Ambos |
| Flujos de GitHub Actions | `.github/workflows/` | Ian |
| Registros PSP | `calidad/` | Cada integrante el suyo |

**Fuera de alcance.** Los registros reales de la unidad de salud. No están en el
repositorio y su resguardo depende de la unidad (ver §11, riesgo R-02).

## 2. Documentos de referencia

- IEEE Std 730-2014, *Software Quality Assurance Processes*.
- ISO/IEC 25010:2023 (calidad del producto) e ISO/IEC 25012:2008 (calidad de los datos).
- ISO 9001:2026 (sistemas de gestión de la calidad; ver `docs/E2/calidad/antecedentes-normativos.md`).
- Guía del Proyecto Integrador TDL (rúbricas E0 a E4).
- Requerimientos del observatorio: `docs/E1/calidad/requerimientos.md`.
- Objetivos de calidad OC-1 a OC-3: `docs/E0/propuesta.md` §6.

## 3. Roles y responsabilidades

El equipo son dos personas. La calidad es obligación de los dos.

| Rol | Persona | Responsabilidad de calidad |
|---|---|---|
| Data Engineer | Ian Olave | Mantiene las puertas de calidad y el CI. Corrige los hallazgos de código y datos |
| Revisión, documentación y ética | Carlos Ramírez | Revisa PR de Ian, mide errores, mantiene datasheet y declaración ética |
| Quality Lead (rota por entrega) | El integrante que **no** escribió el cambio | Revisa el PR con la lista de comprobación de §5 antes de aprobarlo |

**Independencia del revisor.** Nadie aprueba su propio PR. En un equipo de dos esto
significa que cada cambio lo aprueba la otra persona. Cuando eso no fue posible
(PR de Ian fusionados sin revisión de Carlos por tiempo) queda registrado como
desviación en la auditoría. La herramienta (CI) no sustituye la revisión humana:
el CI comprueba lo que se puede automatizar y la revisión comprueba el sentido.

**Diferencia entre aseguramiento y control.** El *control* de calidad son las
pruebas, el linter y las puertas que revisan un producto ya hecho. El
*aseguramiento* es este plan: decidir de antemano cómo se trabaja para que los
defectos no lleguen, y comprobar que el equipo sigue ese proceso (auditorías y
retrospectiva PSP).

## 4. Estándares, prácticas y métricas

**Estándares del código**

- Python 3.12 en CI (3.13 en local). Linter `ruff` con reglas E, W, F y B (`ruff.toml`). *Nuevo.*
- Cada script ejecutable acepta `--help` sin efectos secundarios. *Nuevo; ver hallazgo AI-06.*
- Los datos reales nunca entran a Git (`.gitignore`); sólo filas con `es_sintetico=1` se publican. *Existía desde E1.*
- Commits con prefijo convencional (`feat`, `fix`, `docs`, `chore`) y en español. *Existía.*

**Estándares de los datos**

- Todo registro rechazado va a `cuarentena/` con su motivo; nada se borra en silencio. *Existía desde E1.*
- Imputaciones y atípicos se marcan con banderas; el valor original se conserva. *Existía.*
- Cada tabla Oro tiene diccionario (`docs/diccionario-oro.md`). *Nuevo; hallazgo AI-04.*

**Métricas y metas**

| Métrica | Meta | Cómo se mide | Dónde |
|---|---|---|---|
| OC-1 Cobertura de la serie | ≥ 95 % de semanas publicadas | semanas en Oro / semanas publicadas por la DGE | `docs/E2/calidad/iso25012.json` |
| OC-2 Exactitud de extracción | 100 % en 3 semanas × 5 entidades | comparación manual contra el PDF | `calidad/auditoria_exactitud_dengue.csv` |
| OC-3 Disponibilidad de la captura | ≥ 95 % | A = MTBF / (MTBF + MTTR) con la bitácora de Actions | `docs/E1/calidad/fiabilidad.md` |
| Cobertura de pruebas | ≥ 60 % de líneas de `src/` | `coverage report --fail-under=60` | CI, job `pruebas` |
| Completitud Oro | ≥ 95 % de celdas no nulas por tabla | `src/calidad/iso25012.py --minimo-completitud 0.95` | CI, job `puerta-datos` |
| Secretos expuestos | 0 | `gitleaks git` sobre todo el historial | CI, job `seguridad` |
| Vulnerabilidades conocidas | 0 sin atender | `pip-audit -r requirements-e3.txt` | CI, job `seguridad` |
| Defectos por entrega y yield | se reportan, sin meta fija | `src/e3/psp.py resumir` | `calidad/resumen_psp.md` |

## 5. Revisiones

**Revisión de cada PR** (el Quality Lead de la entrega), con esta lista:

1. ¿El CI está en verde en los cuatro jobs?
2. ¿Hay prueba nueva para el comportamiento nuevo o el defecto corregido?
3. ¿Algún cambio altera la salida de Plata u Oro? Si sí, ¿se midió y se explicó?
4. ¿Se escriben datos reales, nombres o tokens en algún archivo versionado?
5. ¿La documentación (README, ficha, diccionario) refleja el cambio?
6. ¿Las cifras del texto salen de un archivo de resultados del repositorio?
7. ¿El defecto encontrado quedó en el registro PSP de quien lo inyectó?

**Revisión de entrega.** Antes de cada etiqueta `eN`, los dos leen la ficha
`docs/EN/ENTREGA.md` y comprueban que cada enlace de evidencia abre.

## 6. Pruebas y puertas de calidad

El observatorio tiene tres puertas (guía del proyecto, sección 4):

| Puerta | Qué revisa | Implementación | Si falla |
|---|---|---|---|
| 1 · Validación de datos | Esquema, tipos, rangos, unicidad, reglas de negocio | `src/preprocesar_inventario.py`, `src/integrar_publicos.py` | El registro va a cuarentena con su motivo |
| 2 · Integración continua | Linter, pruebas, cobertura ≥ 60 %, puerta de datos, secretos y dependencias | `.github/workflows/pruebas.yml` (cuatro jobs) | El PR no se fusiona |
| 3 · Supuestos estadísticos | Estacionariedad y residuos, supuestos del ANOVA, normalidad multivariada | `src/e1/`, `src/e2/experimento_factorial.py`, `src/e3/multivariado.py` | Se usa un método que no dependa del supuesto, o no se publica |

**Antes del 3 de diciembre** el CI sólo corría las pruebas, sólo en `main` y en PR.
Ahora corre en cada push a cualquier rama. Las pruebas son offline: no dependen
de la red ni de los sitios de las fuentes.

## 7. Reporte de problemas y acciones correctivas

**Sistema de reporte.** El registro de defectos PSP de cada integrante
(`calidad/defectos-<nombre>.csv`) es el sistema de reporte de problemas. Cada fila
tiene número, fecha, tipo, fase en que se inyectó, fase en que se eliminó, minutos
de corrección, descripción y evidencia (commit o PR). Las observaciones de los
docentes llegan como issues con la etiqueta de su materia; cada issue se cierra
con el commit que lo atiende.

**Flujo de una acción correctiva:**

1. Se registra el defecto o hallazgo con evidencia.
2. Se clasifica: crítico (publica datos falsos o personales, o rompe la captura),
   mayor (afecta un resultado o un criterio de la rúbrica), menor (forma).
3. Se corrige en una rama con una prueba que lo reproduce.
4. El Quality Lead verifica la corrección en el PR.
5. Se actualiza el estado en `docs/E3/calidad/cierre-auditoria.md`.

Ningún hallazgo crítico puede quedar abierto al etiquetar una entrega.

## 8. Herramientas

| Herramienta | Uso |
|---|---|
| `unittest` + `coverage` | Pruebas offline y cobertura |
| `ruff` | Linter |
| `radon` | Complejidad ciclomática e índice de mantenibilidad (medición puntual, no en CI) |
| `gitleaks` 8.30.1 | Secretos en el historial (binario verificado por SHA-256 en CI) |
| `pip-audit` | Vulnerabilidades de dependencias |
| GitHub Actions | Captura programada y CI |
| `src/calidad/fiabilidad.py` | MTBF, MTTR y disponibilidad |
| `src/calidad/iso25012.py` | Calidad de los datos Oro |
| `src/calidad/probar_respaldo.py` | Restauración del respaldo de Bronce |
| `src/e3/psp.py` | Registros y resumen PSP |

## 9. Control de versiones y configuración

- Repositorio único en GitHub. `main` es la rama estable; cada cambio entra por PR
  desde una rama `feature/<entrega>-<tema>-<persona>`.
- Las entregas se marcan con etiquetas `e0` a `e4`. Una etiqueta no se mueve.
- El único que escribe directo a `main` es el bot de la captura Bronce
  (`bronce.yml`), y sólo los tres archivos de datos públicos.
- Las dependencias se fijan por rango en `requirements*.txt`.
- **Pendiente:** `main` no tiene protección de rama, así que GitHub no impide un
  push directo ni un merge con el CI en rojo. Ver hallazgo AI-02.

## 10. Registros

Se conservan en el repositorio: registros PSP (`calidad/`), bitácora de la captura
(`calidad/bitacora_captura.json`), auditoría de exactitud
(`calidad/auditoria_exactitud_dengue.csv`), reportes de cuarentena (regenerables)
y resultados de cada medición (`docs/E*/calidad/*.json`).

## 11. Gestión de riesgos

| ID | Riesgo | Prob. | Impacto | Mitigación |
|---|---|---|---|---|
| R-01 | La DGE cambia el formato del PDF y el parser deja de leer entidades | Media | Alto | El parser exige 32 entidades y 10 columnas; si no, la semana se reporta como fallida y no se inventa. Auditoría manual de exactitud |
| R-02 | Filtración de registros reales de la unidad | Baja | Crítico | Nunca entran a Git; publicación sólo de filas sintéticas; gitleaks en CI |
| R-03 | GitHub retrasa o descarta la ejecución programada | Alta | Medio | Cron fuera de la hora en punto y corrida de respaldo 12 h después (AI-05) |
| R-04 | La unidad no autoriza los datos reales | Alta | Alto | Plan B sintético con el mismo esquema, declarado en cada resultado |
| R-05 | Dependencia con vulnerabilidad | Media | Medio | pip-audit en cada push |
| R-06 | Un solo integrante entiende una parte del sistema | Media | Alto | Revisión cruzada de PR y defensa individual |
