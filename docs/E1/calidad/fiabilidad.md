# Fiabilidad y disponibilidad de la captura

Medido el 3 de diciembre de 2026 con la bitácora real de GitHub Actions, no con
valores supuestos. Corte de la bitácora: `2026-12-04T00:37:12Z`.

```bash
python src/calidad/fiabilidad.py --actualizar   # baja el historial con gh y recalcula
python src/calidad/fiabilidad.py                # recalcula con la instantánea versionada
```

- **Bitácora:** `calidad/bitacora_captura.json` (25 ejecuciones del flujo `bronce.yml`,
  del 10 de noviembre al 3 de diciembre).
- **Resultados:** `docs/E1/calidad/fiabilidad.json`.
- **Pruebas del cálculo:** `tests/test_calidad_fiabilidad.py`.

## Definiciones

El objetivo OC-3 de E0 dice: disponibilidad ≥ 95 % y latencia ≤ 24 h. Para medirlo
hace falta decir qué es una falla.

- **Ranura.** El flujo está programado una vez al día (13:00 UTC hasta el 3 de
  diciembre). Cada día tiene una ranura.
- **Ranura atendida.** Hay una ejecución exitosa entre la hora programada y 24 h después.
- **Falla.** Una ranura que no se atiende en ese plazo. Una ejecución que termina
  en error también deja la ranura sin atender.
- **Tiempo caído.** Desde que vence el plazo de la ranura hasta la siguiente
  ejecución exitosa: el tiempo en que los datos tienen más atraso del prometido.
- **MTBF** = tiempo arriba / número de fallas. **MTTR** = tiempo caído / número de fallas.
- **Disponibilidad** A = MTBF / (MTBF + MTTR).

## Resultados

| Métrica | E1 (10–13 nov) | Periodo completo | Últimos 14 días |
|---|---|---|---|
| Ejecuciones terminadas | 4 | 25 | 14 |
| Tasa de éxito por ejecución | 100.0 % | 100.0 % | 100.0 % |
| Ranuras diarias medibles | 3 | 23 | 14 |
| Ranuras atendidas en ≤ 24 h | 3 | 22 | 13 |
| Cumplimiento de ranuras | 100.0 % | 95.7 % | 92.9 % |
| Fallas | 0 | 1 | 1 |
| Horas observadas | 59.0 | 539.6 | 336.0 |
| Horas caídas | 0.0 | 2.45 | 2.45 |
| MTBF (h) | sin fallas | 537.2 | 333.6 |
| MTTR (h) | — | 2.45 | 2.45 |
| **Disponibilidad A** | **100.0 %** | **99.6 %** | **99.3 %** |
| Latencia mediana (h) | 7.1 | 8.0 | 8.8 |
| Latencia máxima (h) | 7.6 | 22.5 | 22.5 |

**Contra el objetivo de E0 (≥ 95 %): cumple** en las tres ventanas.

## Qué pasó en la única falla

La ranura del 2 de diciembre (13:00 UTC) no tuvo ejecución. GitHub corrió la del
1 de diciembre con 22.5 h de retraso (2 de diciembre, 11:29 UTC) y la siguiente
hasta el 3 de diciembre a las 15:26 UTC. Los datos estuvieron 2.45 h más atrasados
de lo prometido. Ninguna ejecución falló: la falla fue del programador de GitHub,
no del extractor.

## Lo que no se ve en la cifra de 99 %

1. **La ventana de E1 es corta.** La guía pedía la bitácora del 6 al 13 de
   noviembre. El flujo programado empezó a correr el 10, así que en E1 sólo hay
   3 ranuras medibles. Con 0 fallas no se puede calcular un MTBF; sólo se sabe que
   es mayor que 59 h.
2. **Una sola falla.** Un MTBF calculado con una falla es un número muy inestable.
   Con la siguiente falla puede bajar a la mitad.
3. **Las dos formas de contar no coinciden.** Con la fórmula de tiempo la
   disponibilidad es 99.3 %. Contando ranuras es 92.9 % en los últimos 14 días,
   **por debajo de 95 %**. El plan SQA usa la fórmula de tiempo porque es la que
   pide el temario (A = MTBF / (MTBF + MTTR)), pero el equipo reporta las dos.
4. **El retraso es sistemático.** La mediana de latencia es de 8 h para un flujo
   programado a las 13:00 UTC. GitHub avisa que las ejecuciones programadas
   pueden retrasarse o descartarse en horas de alta carga, sobre todo al inicio de
   cada hora.

## Acción correctiva (AI-05)

El 3 de diciembre se cambió `bronce.yml`:

- el cron pasa al minuto 17 (`17 13 * * *`), fuera de la hora en punto;
- se agrega una corrida de respaldo 12 h después (`17 1 * * *`). Si la primera se
  pierde, la segunda atiende la ranura antes de que venza. Si no hay datos nuevos,
  la corrida no hace commit.

Su efecto se medirá con la misma herramienta al cierre de E4 (`--actualizar`).

## Verificación de la acción correctiva (8 de diciembre)

Se repitió la medición con `--actualizar`. Corte de la bitácora:
`2026-12-08T23:21:38Z`, con 33 ejecuciones.

| Métrica | Periodo completo | Últimos 14 días |
|---|---|---|
| Ejecuciones terminadas (todas exitosas) | 33 | 18 |
| Ranuras atendidas en ≤ 24 h | 27 de 28 (96.4 %) | 13 de 14 (92.9 %) |
| Fallas | 1 | 1 |
| **Disponibilidad A** | **99.6 %** | **99.3 %** |
| Latencia mediana (h) | 8.1 | 8.75 |

La ventana de 14 días todavía incluye la falla del 2 de diciembre, por eso sus
cifras no cambian. Para ver el efecto del cambio se comparan las ranuras de antes
y de después:

| Ranuras | Atendidas | Latencia mediana | Latencia máxima |
|---|---|---|---|
| 20 nov a 3 dic (cron a las 13:00) | 13 de 14 | 8.75 h | 22.5 h |
| 4 a 7 dic (minuto 17 y respaldo) | **4 de 4** | 8.4 h | 14.0 h |

**Lectura.**

- **El minuto 17 no redujo el retraso.** La mediana sigue en unas 8 h. El retraso
  viene de la cola de GitHub, no de la hora en punto.
- **La corrida de respaldo sí da margen.** El 7 de diciembre la ranura se atendió a
  las 14 h, por la corrida de la madrugada. Desde el cambio, ninguna ranura pasó de
  24 h.
- **Cuatro ranuras son pocas** para afirmar que el problema quedó resuelto. Es una
  señal a favor, no una prueba. La falla del 2 de diciembre sale de la ventana de
  14 días el 17 de diciembre; si no hay otra, el cumplimiento por ranuras llegará a
  100 %.

**Estado de AI-05:** cerrado, con eficacia verificada en parte.
