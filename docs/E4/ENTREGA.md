# Ficha técnica — Entrega E4

**Proyecto:** Observatorio de presión operativa en salud de primer nivel — Colima
**Equipo:** Ian Olave, Carlos Ramirez
**Repositorio:** <https://github.com/IanOlave0/ops-salud-colima> · **Tag:** `e4`
**Fecha:** 4 de diciembre de 2026
**Fuente primaria:** autorización en trámite; el inventario es **sintético**
(`es_sintetico=1`). Los resultados validan el sistema y los métodos, no describen
el desabasto de ninguna clínica.

## 1. Entregables

| Entregable | Archivo | Estado |
|---|---|---|
| Reporte final (PDF): documentación técnica, relatoría final y modelo de negocio | [`docs/reporte-final.pdf`](../reporte-final.pdf) (fuente: [`reporte-final.md`](../reporte-final.md)) | ✅ |
| Reporte técnico (base de la parte I) | [`docs/E4/reporte-tecnico.md`](reporte-tecnico.md) | ✅ |
| Guía para reproducir y operar | [`reporte-final.md`](../reporte-final.md), parte I §9 | ✅ |
| Relatoría final E0 a E4 | [`reporte-final.md`](../reporte-final.md), parte II | ✅ |
| Modelo de negocio: cliente, precio y costo de operar | [`reporte-final.md`](../reporte-final.md), parte III | ✅ con supuestos declarados |
| Tablero (cuatro vistas, local) | [`tablero/`](../../tablero/) · `python tablero/servir.py` | ✅ |
| Pitch y demo en vivo (Demo Day, 2 de diciembre) | — | ❌ el Demo Day no se realizó |
| Reporte de inteligencia de 2 páginas para el cliente | — | ❌ no incluido en este paquete |
| Video de 2 minutos para portafolio | — | ❌ no incluido en este paquete |

Para regenerar los PDF: `docs/E4/pdf/generar.sh` (los tres) o `docs/E4/pdf/generar.sh informe-estadistico` (uno). Requiere `pandoc` y `weasyprint`.

## 2. Ingeniería de Datos (4.2.3 Presentación de resultados)

| Lo que pide la rúbrica | Evidencia |
|---|---|
| Un tercero puede reproducir el observatorio | Parte I §9.2 y §9.3: instalación y los 9 pasos para regenerar todo desde Bronce, sin red. Son los mismos pasos que corre la puerta de datos del CI ([`pruebas.yml`](../../.github/workflows/pruebas.yml)) |
| Un tercero puede operarlo | Parte I §9.4 a §9.7: captura de datos nuevos, activar Actions en un fork, tareas diarias a mensuales, qué hacer si falla y cómo pasar a datos reales sin publicarlos |
| Arquitectura y fuentes | Parte I §2 y §3; [`etica-datos.md`](../etica-datos.md) |
| Limpieza e integración | Parte I §4; [`E1/limpieza.md`](../E1/limpieza.md), [`E1/integracion.md`](../E1/integracion.md), [`E2/fuentes-denue.md`](../E2/fuentes-denue.md) |
| Rendimiento | Parte I §6; [`E3/optimizacion.md`](../E3/optimizacion.md) |
| Modelo de negocio con números | Parte III: precio por unidad, costo fijo ≈ MXN 3 825 al mes, equilibrio en 4 unidades |

## 3. Análisis Estadístico (informe técnico ejecutivo)

**Informe aparte para la materia:** [`docs/informe-estadistico.pdf`](../informe-estadistico.pdf) (fuente: [`informe-estadistico.md`](../informe-estadistico.md)), agregado el 8 de diciembre de 2026 al moverse la entrega al 9.

| Análisis | Resumen en el reporte | Detalle |
|---|---|---|
| Pronóstico (E1) | Parte I §5.1: Holt-Winters gana (RMSE 24.8); residuos y ARCH con sus límites | [`E1/pronostico.md`](../E1/pronostico.md), [`laboratorio/e1_pronostico.ipynb`](../../laboratorio/e1_pronostico.ipynb) |
| Experimento factorial (E2) | Parte I §5.2: 2⁴ en 3 bloques, confirmación 6.62 s predichos contra 6.57 s medidos | [`E2/experimento.md`](../E2/experimento.md), [`laboratorio/e2_factorial.ipynb`](../../laboratorio/e2_factorial.ipynb) |
| Multivariado (E3) | Parte I §5.3: Pillai y PERMANOVA; el turno cambia la demanda, no el riesgo | [`E3/multivariado.md`](../E3/multivariado.md), [`laboratorio/e3_multivariado.ipynb`](../../laboratorio/e3_multivariado.ipynb) |

Cada análisis declara sus supuestos y si se cumplieron.

## 4. Calidad en los Sistemas de Información (hallazgos y recomendaciones con base en normas)

**Reporte aparte para la materia:** [`docs/reporte-calidad.pdf`](../reporte-calidad.pdf) (fuente: [`reporte-calidad.md`](../reporte-calidad.md)), agregado el 8 de diciembre de 2026. Incluye la verificación de AI-05 con la bitácora al 8 de diciembre.

| Lo que pide la rúbrica | Evidencia |
|---|---|
| Sistema de calidad medido | Parte I §7: disponibilidad 99.3 % por tiempo, completitud de Oro 100 %, cobertura 68 %, 0 secretos, 0 vulnerabilidades |
| Resultados de la auditoría | Parte I §8: 11 hallazgos, 7 cerrados, 2 parciales y 2 abiertos con plan; [`E3/calidad/cierre-auditoria.md`](../E3/calidad/cierre-auditoria.md) |
| Normas | [ISO/IEC 25010](../E2/calidad/iso25010.md), [ISO/IEC 25012](../E2/calidad/iso25012.md), [modelos de proceso](../E3/calidad/modelos-proceso.md) |
| Recomendaciones | Parte I §10 y parte II §4: cerrar AI-02, AI-08, AI-09 y AI-11; estimar y registrar el tiempo el mismo día; revisar cada PR |
| PSP | Parte II §2 y [`calidad/resumen_psp.md`](../../calidad/resumen_psp.md) |
| Sello TDL | Solicitado: [`E3/calidad/sello-tdl.md`](../E3/calidad/sello-tdl.md) |

## 5. Verificación

- 181 pruebas en verde (`python -m unittest discover -s tests`).
- `python src/e3/publicar_dataset.py --verificar`: el dataset coincide con `manifest.json`.
- Los enlaces relativos de `reporte-final.md` apuntan a archivos existentes. En el
  PDF llevan al repositorio en GitHub.

## 6. Lo que no se cumplió

- **Demo Day:** no se realizó, así que no hubo pitch, demo en vivo ni preguntas
  cruzadas.
- **Reporte de inteligencia y video:** no forman parte de este paquete.
- **Auditoría cruzada:** no la hubo; la auditoría fue interna.
- **Datos reales:** la autorización sigue en trámite.
- **Tiempo:** el 3 y el 4 de diciembre no se registraron horas PSP.

## 7. Reparto del trabajo

| Integrante | Aporte en E4 |
|---|---|
| Ian Olave | Tablero rediseñado (PR #13), guía para reproducir y operar, relatoría final, modelo de negocio, PDF y esta ficha |
| Carlos Ramirez | Reporte técnico final y horas PSP declaradas (PR #14), firma de Quality Lead (PR #11) |

## 8. Uso de herramientas de IA

Se usó **Claude Code (Anthropic)** como asistente de programación y redacción,
incluidos el reporte final y esta ficha. El equipo revisó el contenido y responde
por él.
