# Solicitud del Sello TDL

**Observatorio de presión operativa en salud de primer nivel, Colima.**
Evidencia reunida el 3 de diciembre de 2026. Cada cifra sale de un comando que
cualquiera puede repetir.

| Criterio | Umbral | Medido | Cumple | Evidencia | Cómo repetirlo |
|---|---|---|---|---|---|
| Disponibilidad de la captura | ≥ 95 % en los últimos 14 días | **99.3 %** (A = MTBF / (MTBF + MTTR)); 92.9 % contando ranuras diarias | Sí, con la fórmula del temario | `docs/E1/calidad/fiabilidad.md`, `fiabilidad.json` | `python src/calidad/fiabilidad.py` |
| Completitud de la capa Oro (ISO/IEC 25012) | ≥ 95 % | **100 %** en las tres tablas; 97.8 % de semanas; 97.2 % de celdas de inventario sin imputar | Sí | `docs/E2/calidad/iso25012.md` | `python src/calidad/iso25012.py --minimo-completitud 0.95` (también en CI) |
| Cobertura de pruebas automáticas | ≥ 60 % | **68 %** de las líneas de `src/` (157 pruebas) | Sí | Job `pruebas` del CI | `coverage run --source=src -m unittest discover -s tests && coverage report` |
| Secretos expuestos en el repositorio | 0 | **0** en todo el historial (todas las ramas) | Sí | `docs/E1/calidad/seguridad/gitleaks-historial.json`; job `seguridad` | `gitleaks git . --redact --log-opts="--all"` |
| Hallazgos críticos de auditoría abiertos | 0 | **0** (no hubo hallazgos críticos) | Sí, con salvedad | `docs/E3/calidad/cierre-auditoria.md` | Revisar la tabla de cierre |
| Reproducibilidad | Un tercero clona y obtiene lo mismo | El CI parte de una máquina limpia, regenera Plata, Oro y el dataset, y los SHA-256 coinciden con `dataset/manifest.json` | Sí | Job `puerta-datos` del CI | Ver abajo |

## Salvedades que el comité debe conocer

1. **No hubo auditoría cruzada.** El cero de hallazgos críticos viene de una
   auditoría interna, no de otro equipo. Hay 3 hallazgos mayores o menores abiertos
   con plan (AI-03, AI-08, AI-11) y 2 parciales (AI-02, AI-09).
2. **La disponibilidad depende de cómo se cuente.** Con la fórmula de tiempo cumple
   con margen (99.3 %). Contando ranuras diarias queda en 92.9 %, por la única
   ejecución que GitHub no corrió a tiempo. Ya se corrigió el horario (AI-05); su efecto
   se verá en la bitácora de E4.
3. **Los resultados de inventario son sintéticos.** El sello certifica el sistema y su
   proceso, no hallazgos sobre una clínica real.
4. **Los entregables de Calidad se hicieron tarde,** después de E3 (AI-01).

## Reproducibilidad paso a paso

```bash
git clone https://github.com/IanOlave0/ops-salud-colima.git && cd ops-salud-colima
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
python src/generar_sintetico.py --seed 42          # mismo archivo que el versionado
python src/preprocesar_inventario.py --input datos_crudos/inventario_turno_sintetico.csv
python src/integrar_publicos.py
python src/e2/ejecutar_e2.py
python src/e3/multivariado.py
python src/e3/publicar_dataset.py --verificar      # "OK: el dataset coincide con manifest.json"
python -m unittest discover -s tests               # 157 pruebas
```

Probado dos veces el 3 de diciembre: en un clon limpio en la laptop de Ian (Debian,
Python 3.13) y en el runner de GitHub Actions (Ubuntu, Python 3.12). En los dos, el
archivo sintético regenerado es idéntico al versionado y el dataset coincide con su
manifiesto.
