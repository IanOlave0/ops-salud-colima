# Ficha técnica — Entrega E1

**Proyecto:** Observatorio de presión operativa en salud de primer nivel — Colima
**Repositorio:** <https://github.com/IanOlave0/ops-salud-colima>
**Capa:** Bronce → Plata → Oro
**Estado de la fuente primaria:** pendiente de autorización; el inventario de
demostración es sintético y está marcado como tal.

## 1. Alcance

E1 tiene dos componentes que comparten la misma política de calidad:

1. **Inventario por turno:** limpieza y preprocesamiento del contrato privado
   usando un conjunto sintético determinista mientras llega la autorización.
2. **Series públicas:** integración semanal dengue + clima para Colima, con
   reportes de cobertura, conflictos, faltantes, atípicos y transformaciones.

No se usan datos reales de la unidad de salud. Los derivados no se versionan.

## 2. Entregables

| # | Entregable | Ruta |
|---|---|---|
| 1 | Generador sintético de inventario | `src/generar_sintetico.py` |
| 2 | Pipeline de limpieza y preprocesamiento | `src/preprocesar_inventario.py` |
| 3 | Integración pública dengue + clima | `src/integrar_publicos.py` |
| 4 | Decisiones de limpieza del inventario | `docs/E1/limpieza.md` |
| 5 | Decisiones de integración pública | `docs/E1/integracion.md` |
| 6 | Puerta de calidad y cuarentena | `cuarentena/{sintetico,publico}/` |
| 7 | Salidas Plata y Oro | `datos_plata/`, `datos_oro/` |
| 8 | Pruebas automatizadas | `tests/` |
| 9 | Relatoría | `docs/relatoria-E1.md` |

## 3. Evidencia de la capa Bronce

| Serie | Archivo | Semanas | Filas |
|---|---|---:|---:|
| Dengue por entidad | `datos_crudos/dengue_estados_semanal.csv` | 43 | 1 376 |
| Clima por ciudad | `datos_crudos/clima_ciudades_semanal.csv` | 97 | 485 |
| Inventario sintético | `datos_crudos/inventario_turno_sintetico.csv` | 120 días × 3 turnos | 3 600 |

## 4. Ejecución

```bash
python3 src/generar_sintetico.py
python3 src/preprocesar_inventario.py \
  --input datos_crudos/inventario_turno_sintetico.csv
python3 src/integrar_publicos.py
python3 src/validar.py
python3 -m unittest discover -s tests -v
```

## 5. Resultados actuales

### Inventario sintético

- 3 600 filas, 2 unidades, 120 días, 5 insumos.
- 108 faltantes de `consumo` recuperados por balance de inventario.
- 96 faltantes de `personal_disponible` imputados por mediana agrupada.
- 46 atípicos de pacientes (39 altos, 7 bajos); 34 de consumo.
- 0 filas en cuarentena en la fuente sintética; la prueba de cuarentena
  construye defectos deliberados.
- Bronce intacto: SHA-256
  `42a410e47814903be196e7f1f2a658cb6fee7bb0b0e60b9010a18cbc85751aac`.

### Integración pública

- 43 semanas de Colima en Plata y Oro.
- 0 semanas sin clima para las 43 semanas de dengue de Colima.
- 0 filas en cuarentena en la corrida actual.
- Atípicos climáticos: 2 IQR, 3 modified Z, 3 en la unión.

## 6. Decisiones de calidad

- La puerta valida la tabla completa, no solo fila por fila. La unicidad se
  comprueba después de resolver conflictos; los duplicados se resuelven por
  `extraido_en` más reciente y se reportan.
- Las cuatro salidas se publican con respaldo y rollback; no se dejan archivos
  de ejecuciones mezcladas.
- Solo se escriben filas válidas en Plata y Oro. Las rechazadas van a
  cuarentena con `motivo`.
- Las banderas de imputación se crean antes de rellenar y los valores
  originales se conservan.
- Los atípicos se marcan sin eliminar; los extremos climáticos pueden ser
  eventos reales.
- La integración no crea semanas ni extrapola ciudades.

## 7. Limitaciones

- El inventario es sintético; no valida supuestos de la operación real.
- La integración pública es semanal y no sustituye el análisis por turno.
- El mecanismo MNAR no es identificable con los agregados observados.
- Min-Max y Z-Score se ajustan con toda la tabla en E1; E2 debe usar solo
  train.
- La autorización de la unidad de salud sigue pendiente.

## 8. Aporte de la rama `feature/e1`

La primera implementación de la integración fue desarrollada por **Carlos Ramirez**
en la rama [`feature/e1`](https://github.com/IanOlave0/ops-salud-colima/tree/feature/e1),
commit `6bd4b2f`. Aportó la ficha técnica, la relatoría, la idea de integrar
dengue con clima y los reportes de conflictos, faltantes, atípicos y escaladores.
Su rama se conserva intacta como evidencia del trabajo. El pipeline vigente en
`main` es el híbrido revisado: conserva esos aportes y corrige la validación de
unicidad, la escritura de filas inválidas y el orden de las banderas de
imputación. El detalle está en `docs/E1/integracion.md` y en el historial del
merge.

## 9. Checklist de cierre

- [x] Generador sintético determinista y marcado.
- [x] Pipeline de limpieza con banderas y cuarentena.
- [x] Integración dengue + clima con reporte de conflictos.
- [x] Puerta de calidad y cuarentena.
- [x] Pruebas automatizadas.
- [x] Ficha técnica y relatoría.
- [x] Tag `e1` reubicado al commit final de la entrega.
- [x] Enlace registrado en el formulario oficial.

## Anexo · Calidad en Sistemas de Información (U3)

Agregado el 3 de diciembre de 2026, **después** del tag `e1`. En la fecha de E1 estos
entregables no existían (hallazgo AI-01 de la auditoría interna).

| Criterio de la rúbrica | Evidencia | Nota del equipo |
|---|---|---|
| Fiabilidad y disponibilidad (25) | [`calidad/fiabilidad.md`](calidad/fiabilidad.md), bitácora `calidad/bitacora_captura.json`, `src/calidad/fiabilidad.py` | Medido con la bitácora real. En la ventana de E1 (10 al 13 de nov.) hay 3 ranuras sin fallas: A = 100 %, MTBF no calculable. Periodo completo: A = 99.6 %, MTBF 537 h, MTTR 2.45 h |
| Seguridad (15) | [`calidad/seguridad.md`](calidad/seguridad.md), `calidad/seguridad/`, [`calidad/respaldo.json`](calidad/respaldo.json) | gitleaks 0 hallazgos, pip-audit 0 vulnerabilidades, sin tokens propios, respaldo de Bronce restaurado 9 / 9 |
| Requerimientos (10) | [`calidad/requerimientos.md`](calidad/requerimientos.md) | 25 requerimientos, cada uno con su comprobación; 24 se comprueban de forma automática |
| Plan SQA (25) | [`calidad/plan-sqa.md`](calidad/plan-sqa.md) | Estructura IEEE 730, adaptado al proyecto; marca qué existía antes y qué es nuevo |
| Integración continua (15) | `.github/workflows/pruebas.yml`, `ruff.toml` | Cuatro jobs en cada push: linter, pruebas con cobertura ≥ 60 %, puerta de datos y seguridad |
