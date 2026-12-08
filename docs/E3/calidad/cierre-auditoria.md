# Cierre de la auditoría

Estado al 3 de diciembre de 2026 de los 11 hallazgos de la auditoría interna
(`docs/E2/calidad/auditoria-interna.md`). No hubo auditoría cruzada, así que no hay
hallazgos recibidos de otro equipo.

**Hallazgos críticos abiertos: 0** (no hubo ninguno).

| ID | Severidad | Acción correctiva | Evidencia | Estado |
|---|---|---|---|---|
| AI-01 | Mayor | Plan SQA (IEEE 730), requerimientos, fiabilidad medida y revisión de seguridad | `docs/E1/calidad/` | **Cerrado** (tarde: 3 dic) |
| AI-02 | Mayor | CI con cuatro jobs en cada push y PR: linter, pruebas con cobertura ≥ 60 %, puerta de datos, gitleaks y pip-audit | `.github/workflows/pruebas.yml`; corrida verde en la rama `feature/calidad-ian` | **Parcial:** CI cerrado; la protección de `main` espera decisión del equipo (ver abajo) |
| AI-03 | Mayor | Nueva columna `probables_2026_nuevos` (casos nuevos por semana) y `riesgo_dengue` calculado sobre ella. Dataset y manifiesto regenerados; sólo cambian esas dos columnas | `src/integrar_publicos.py`, 6 pruebas en `TestRiesgoDengue`; ahora 39 semanas `medio` y 6 `alto` (semanas 41 a 46) en vez de 43 `alto` | **Cerrado** |
| AI-04 | Menor | Diccionario único de la capa Oro | `docs/diccionario-oro.md`; comprensibilidad 45 / 45 (incluye la columna nueva de AI-03) | **Cerrado** |
| AI-05 | Mayor | Cron en el minuto 17 y corrida de respaldo 12 h después | `.github/workflows/bronce.yml` | **Cerrado; eficacia verificada en parte** (8 dic): 4 de 4 ranuras atendidas desde el cambio, latencia máxima 14 h; la mediana sigue en ~8 h. Ver `docs/E1/calidad/fiabilidad.md` |
| AI-06 | Menor | `argparse` en `extract_clima.py` y `validar.py` | 17 / 17 scripts con `--help` | **Cerrado** |
| AI-07 | Mayor | Auditoría manual de 3 semanas × 5 entidades contra los PDF de la DGE | `calidad/auditoria_exactitud_dengue.csv`: 150 / 150 | **Cerrado** |
| AI-08 | Menor | Dividir las funciones de validación en una por regla | Medición en `docs/E2/calidad/iso25010.md` | **Abierto con plan:** después de E4, para no tocar código validado de E3 |
| AI-09 | Mayor | Registros PSP en formato único, tiempo reconstruido desde Git (marcado como tal) y defectos de E1 a E3 con su evidencia | PR #7, `calidad/resumen_psp.md` | **Parcial:** Carlos revisó sus filas el 3 de diciembre (PR #11); el 4 de diciembre declaró sus horas de E1 a E3 (anotadas después); las de Ian siguen reconstruidas (cota inferior) y no hay estimaciones |
| AI-10 | Menor | README con E3, CI y comandos de calidad | `README.md` | **Cerrado** |
| AI-11 | Menor | Aprobación obligatoria antes de fusionar | Depende de la protección de rama (AI-02) | **Abierto:** misma decisión que AI-02 |

**Resumen:** 7 cerrados, 2 parciales, 2 abiertos con plan, 0 críticos.

## Decisión pendiente: proteger `main` (AI-02 y AI-11)

Proteger `main` con "exigir el CI en verde y una aprobación" impediría que el bot de
la captura haga push directo de los datos nuevos. Hay dos caminos:

1. **Proteger y cambiar el bot:** la captura abre un PR con los datos y alguien lo
   fusiona. Más control, pero la captura deja de ser automática de punta a punta.
2. **Regla sólo para PR (recomendada):** una regla de rama (*ruleset*) que exija el CI
   y una aprobación para fusionar PR, sin bloquear el push del bot, que sólo toca tres
   archivos de datos.

La decisión es del equipo y se registra aquí cuando se tome.

## Cómo se verificó cada cierre

- **AI-02:** el job `seguridad` corre gitleaks sobre el historial completo; los cuatro jobs pasaron en GitHub el 3 de diciembre.
- **AI-04:** `python src/calidad/iso25012.py` → `Comprensibilidad: 44/44`.
- **AI-06:** se corrió `--help` en cada script; ninguno ejecutó su tarea.
- **AI-07:** los valores se leyeron de la imagen de la página 8 de cada PDF, no del texto que usa el parser, para que la comparación sea independiente del extractor.
