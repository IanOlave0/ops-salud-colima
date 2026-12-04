#!/usr/bin/env python3
"""Fiabilidad y disponibilidad de la captura Bronce, medidas con la bitácora de Actions.

Uso:

    python src/calidad/fiabilidad.py --actualizar   # baja el historial con `gh` y recalcula
    python src/calidad/fiabilidad.py                # recalcula con la instantánea versionada

La bitácora es el historial de ejecuciones del flujo ``bronce.yml`` que guarda
GitHub Actions. Se versiona una instantánea en ``calidad/bitacora_captura.json``
para que cualquiera pueda recalcular las cifras sin acceso a la API.

Definiciones (las mismas del plan SQA, ``docs/E1/calidad/plan-sqa.md``):

- **Ranura diaria.** El flujo está programado una vez al día a las 13:00 UTC.
  Cada día UTC tiene una ranura. El objetivo OC-3 de E0 pide latencia ≤ 24 h:
  la ranura se *atiende* si hay una ejecución exitosa entre la hora programada
  y 24 h después.
- **Falla.** Una ranura que no se atiende dentro de su plazo.
- **Tiempo caído.** Desde que vence el plazo de una ranura no atendida hasta la
  siguiente ejecución exitosa. Es el tiempo en que los datos llevan más de 24 h
  de atraso respecto a lo prometido.
- **MTBF** = tiempo arriba / fallas; **MTTR** = tiempo caído / fallas;
  **A** = MTBF / (MTBF + MTTR), que equivale a tiempo arriba / tiempo observado.
- **Tasa de éxito por ejecución** = ejecuciones exitosas / ejecuciones terminadas.

El periodo observado empieza cuando vence la primera ranura medible (la del
10 de noviembre, primer día con ejecución programada) y termina en el corte de
la instantánea.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, time, timedelta, timezone
from pathlib import Path
from statistics import median
from typing import Any

BITACORA = Path("calidad/bitacora_captura.json")
SALIDA = Path("docs/E1/calidad/fiabilidad.json")
FLUJO = "bronce.yml"
HORA_PROGRAMADA = time(13, 0, tzinfo=timezone.utc)
PLAZO = timedelta(hours=24)
PRIMERA_RANURA = datetime(2026, 11, 10, 13, 0, tzinfo=timezone.utc)
OBJETIVO_DISPONIBILIDAD = 0.95


def _ts(texto: str) -> datetime:
    return datetime.fromisoformat(texto.replace("Z", "+00:00"))


@dataclass(frozen=True)
class Ejecucion:
    inicio: datetime
    fin: datetime
    evento: str
    conclusion: str

    @property
    def exitosa(self) -> bool:
        return self.conclusion == "success"


def _horas(delta: timedelta) -> float:
    return delta.total_seconds() / 3600


def _div(a: float, b: float, decimales: int) -> float | None:
    """a / b redondeado, o None si b es cero (p. ej. MTBF sin fallas)."""
    return round(a / b, decimales) if b else None


def descargar(limite: int = 500) -> dict[str, Any]:
    """Baja el historial del flujo con la CLI de GitHub."""
    campos = "databaseId,conclusion,status,createdAt,startedAt,updatedAt,event,headSha"
    salida = subprocess.run(
        ["gh", "run", "list", "--workflow", FLUJO, "--limit", str(limite), "--json", campos],
        check=True, capture_output=True, text=True,
    ).stdout
    ejecuciones = sorted(json.loads(salida), key=lambda r: r["createdAt"])
    return {
        "flujo": FLUJO,
        "fuente": f"gh run list --workflow {FLUJO} --json {campos}",
        "corte": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "ejecuciones": ejecuciones,
    }


def cargar_ejecuciones(bitacora: dict[str, Any]) -> list[Ejecucion]:
    filas = []
    for r in bitacora["ejecuciones"]:
        if r.get("status") not in (None, "completed"):
            continue  # en curso: todavía no cuenta
        filas.append(Ejecucion(_ts(r["startedAt"] or r["createdAt"]), _ts(r["updatedAt"]),
                               r["event"], r["conclusion"] or "desconocida"))
    return sorted(filas, key=lambda e: e.inicio)


def ranuras(desde: datetime, corte: datetime) -> list[datetime]:
    """Ranuras diarias cuya hora programada ya pasó al momento del corte."""
    salida, r = [], desde
    while r <= corte:
        salida.append(r)
        r += timedelta(days=1)
    return salida


def evaluar(ejecuciones: list[Ejecucion], corte: datetime,
            desde: datetime = PRIMERA_RANURA) -> dict[str, Any]:
    exitos = [e.inicio for e in ejecuciones if e.exitosa]
    detalle, caidas = [], []
    for r in ranuras(desde, corte):
        plazo = r + PLAZO
        atendida = next((t for t in exitos if r <= t < plazo), None)
        if atendida is not None:
            detalle.append({"ranura": r, "estado": "atendida",
                            "latencia_h": (atendida - r).total_seconds() / 3600})
        elif plazo > corte:
            detalle.append({"ranura": r, "estado": "en_plazo", "latencia_h": None})
        else:
            fin = next((t for t in exitos if t >= plazo), corte)
            fin = min(fin, corte)
            caidas.append((plazo, fin))
            detalle.append({"ranura": r, "estado": "falla", "latencia_h": None,
                            "caida_desde": plazo, "caida_hasta": fin})
    return {"detalle": detalle, "caidas": caidas}


def resumir(evaluacion: dict[str, Any], ejecuciones: list[Ejecucion],
            inicio: datetime, fin: datetime,
            todas_las_ejecuciones: bool = False) -> dict[str, Any]:
    """Métricas dentro de la ventana [inicio, fin].

    Las ejecuciones que cuentan para la tasa de éxito son las que pudieron
    atender alguna ranura de la ventana (desde 24 h antes de su inicio), o
    todas hasta ``fin`` si ``todas_las_ejecuciones`` es verdadero.
    """
    observado = _horas(fin - inicio)
    caido = sum(_horas(min(b, fin) - max(a, inicio)) for a, b in evaluacion["caidas"]
                if min(b, fin) > max(a, inicio))
    fallas = sum(1 for d in evaluacion["detalle"] if d["estado"] == "falla"
                 and inicio <= d["caida_desde"] <= fin)
    medibles = [d for d in evaluacion["detalle"] if d["estado"] != "en_plazo"
                and inicio <= d["ranura"] + PLAZO <= fin]
    atendidas = [d for d in medibles if d["estado"] == "atendida"]
    terminadas = [e for e in ejecuciones if e.inicio <= fin
                  and (todas_las_ejecuciones or e.inicio >= inicio - PLAZO)]
    exitosas = sum(e.exitosa for e in terminadas)
    arriba = observado - caido
    disponibilidad = _div(arriba, observado, 4)
    latencias = [d["latencia_h"] for d in atendidas]
    return {
        "inicio": inicio.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "fin": fin.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "horas_observadas": round(observado, 2),
        "ejecuciones": len(terminadas),
        "ejecuciones_exitosas": exitosas,
        "tasa_exito_ejecucion": _div(exitosas, len(terminadas), 4),
        "ranuras_medibles": len(medibles),
        "ranuras_atendidas": len(atendidas),
        "cumplimiento_ranuras": _div(len(atendidas), len(medibles), 4),
        "fallas": fallas,
        "horas_caidas": round(caido, 2),
        "mtbf_h": _div(arriba, fallas, 2),
        "mttr_h": _div(caido, fallas, 2),
        "disponibilidad": disponibilidad,
        "cumple_objetivo": disponibilidad is not None and disponibilidad >= OBJETIVO_DISPONIBILIDAD,
        "latencia_mediana_h": round(median(latencias), 2) if latencias else None,
        "latencia_max_h": round(max(latencias), 2) if latencias else None,
    }


def calcular(bitacora: dict[str, Any]) -> dict[str, Any]:
    corte = _ts(bitacora["corte"])
    ejecuciones = cargar_ejecuciones(bitacora)
    ev = evaluar(ejecuciones, corte)
    primera = PRIMERA_RANURA + PLAZO
    ventanas = {
        # E1 pedía la bitácora del 6 al 13 de noviembre; el flujo programado
        # empezó a correr el 10, así que la ventana real de E1 es más corta.
        "e1": resumir(ev, ejecuciones, primera,
                      datetime(2026, 11, 14, 0, 0, tzinfo=timezone.utc)),
        "completa": resumir(ev, ejecuciones, primera, corte, todas_las_ejecuciones=True),
        "ultimos_14_dias": resumir(ev, ejecuciones, max(primera, corte - timedelta(days=14)),
                                   corte),
    }
    return {
        "corte": bitacora["corte"],
        "definiciones": {
            "ranura": "una por día a las 13:00 UTC",
            "plazo_h": PLAZO.total_seconds() / 3600,
            "falla": "ranura sin ejecución exitosa dentro del plazo",
            "objetivo": f"disponibilidad >= {OBJETIVO_DISPONIBILIDAD:.0%} (OC-3 y Sello TDL)",
        },
        "ventanas": ventanas,
        "fallas": [
            {"ranura": d["ranura"].strftime("%Y-%m-%dT%H:%MZ"),
             "caida_desde": d["caida_desde"].strftime("%Y-%m-%dT%H:%MZ"),
             "caida_hasta": d["caida_hasta"].strftime("%Y-%m-%dT%H:%MZ")}
            for d in ev["detalle"] if d["estado"] == "falla"
        ],
        "ranuras": [
            {"ranura": d["ranura"].strftime("%Y-%m-%d"), "estado": d["estado"],
             "latencia_h": None if d["latencia_h"] is None else round(d["latencia_h"], 2)}
            for d in ev["detalle"]
        ],
    }


def _pct(x: float | None) -> str:
    return "—" if x is None else f"{x:.1%}"


def tabla_markdown(resultado: dict[str, Any]) -> str:
    v = resultado["ventanas"]
    filas = [
        ("Ejecuciones terminadas", "ejecuciones", str),
        ("Tasa de éxito por ejecución", "tasa_exito_ejecucion", _pct),
        ("Ranuras diarias medibles", "ranuras_medibles", str),
        ("Ranuras atendidas en ≤ 24 h", "ranuras_atendidas", str),
        ("Cumplimiento de ranuras", "cumplimiento_ranuras", _pct),
        ("Fallas", "fallas", str),
        ("Horas observadas", "horas_observadas", str),
        ("Horas caídas", "horas_caidas", str),
        ("MTBF (h)", "mtbf_h", lambda x: "sin fallas" if x is None else str(x)),
        ("MTTR (h)", "mttr_h", lambda x: "—" if x is None else str(x)),
        ("Disponibilidad A", "disponibilidad", _pct),
        ("Latencia mediana (h)", "latencia_mediana_h", str),
        ("Latencia máxima (h)", "latencia_max_h", str),
    ]
    lineas = ["| Métrica | E1 (10–13 nov) | Periodo completo | Últimos 14 días |",
              "|---|---|---|---|"]
    for nombre, clave, fmt in filas:
        lineas.append(f"| {nombre} | {fmt(v['e1'][clave])} | {fmt(v['completa'][clave])} "
                      f"| {fmt(v['ultimos_14_dias'][clave])} |")
    return "\n".join(lineas)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--actualizar", action="store_true",
                        help="baja el historial con gh antes de calcular")
    parser.add_argument("--bitacora", type=Path, default=BITACORA)
    parser.add_argument("--salida", type=Path, default=SALIDA)
    args = parser.parse_args(argv)

    if args.actualizar:
        args.bitacora.parent.mkdir(parents=True, exist_ok=True)
        args.bitacora.write_text(json.dumps(descargar(), indent=2, ensure_ascii=False) + "\n",
                                 encoding="utf-8")
    if not args.bitacora.exists():
        print(f"No existe {args.bitacora}; corre con --actualizar.", file=sys.stderr)
        return 1
    resultado = calcular(json.loads(args.bitacora.read_text(encoding="utf-8")))
    args.salida.parent.mkdir(parents=True, exist_ok=True)
    args.salida.write_text(json.dumps(resultado, indent=2, ensure_ascii=False) + "\n",
                           encoding="utf-8")
    print(tabla_markdown(resultado))
    for f in resultado["fallas"]:
        print(f"Falla: ranura {f['ranura']}, caída {f['caida_desde']} → {f['caida_hasta']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
