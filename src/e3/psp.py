#!/usr/bin/env python3
"""Registros PSP: formato único, reconstrucción de tiempo desde Git y resumen.

Subcomandos:

- ``migrar``: lleva los registros de ``calidad/`` al formato único (plantilla del
  curso + ``entrega``, ``origen`` y ``evidencia``). Es idempotente: un archivo
  que ya tiene el formato nuevo no se toca.
- ``reconstruir``: estima el tiempo de E1–E3 a partir de los commits. Reemplaza
  sólo las filas ``origen=reconstruido_git``; las ``declarado`` nunca se tocan.
- ``resumir``: métricas por persona y entrega para la retrospectiva PSP
  (``calidad/resumen_psp.json`` y ``calidad/resumen_psp.md``).

Método de reconstrucción (cota inferior, no medición):

- Se agrupan los commits de cada persona en sesiones: dos commits seguidos con
  menos de ``HUECO_SESION_MIN`` minutos de diferencia son la misma sesión.
- Cada commit cuenta el tiempo desde el commit anterior de su sesión. El primer
  commit de cada sesión cuenta ``MIN_PREVIOS`` minutos de trabajo previo.
- La fase sale del tipo del commit (feat, fix, docs…) y la entrega de la fecha.

Un commit grande hecho tras horas de trabajo cuenta sólo ``MIN_PREVIOS``
minutos, así que el tiempo reconstruido subestima el real. Las horas
declaradas por cada integrante deben preferirse cuando existan.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
import subprocess
import sys
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

RAIZ_REPO = Path(__file__).resolve().parents[2]
DIR_CALIDAD = Path("calidad")

HUECO_SESION_MIN = 90
MIN_PREVIOS = 30
DESDE = date(2026, 11, 10)  # E0 ya está declarado a mano hasta el 9 de noviembre

COLUMNAS_TIEMPO = [
    "fecha", "inicio", "fin", "interrupcion_min", "minutos", "fase", "actividad",
    "entrega", "origen", "evidencia",
]
COLUMNAS_DEFECTOS = [
    "numero", "fecha", "tipo", "fase_introducido", "fase_eliminado",
    "minutos_correccion", "defecto_origen", "descripcion", "entrega", "origen",
    "evidencia",
]
FASES = ["planeacion", "diseno", "codigo", "revision", "pruebas", "documentacion", "entorno"]
# Fases en que un defecto se quita antes de probar (base del yield de PSP).
FASES_ANTES_DE_PRUEBAS = {"planeacion", "diseno", "codigo", "revision"}
TIPOS_PSP = {
    10: "documentacion", 20: "sintaxis", 30: "construccion", 40: "asignacion",
    50: "interfaz", 60: "verificacion", 70: "datos", 80: "funcion",
    90: "sistema", 100: "entorno",
}
ORIGENES = {"declarado", "reconstruido_git"}
ENTREGAS = ["e0", "e1", "e2", "e3"]

# Fechas de corte de cada entrega (inclusive), según el cronograma del curso.
CORTES = [(date(2026, 11, 9), "e0"), (date(2026, 11, 16), "e1"),
          (date(2026, 11, 30), "e2"), (date(2026, 12, 31), "e3")]

PERSONAS = {
    "IanOlave0": "ian",
    "Ian Olave": "ian",
    "Carlos Ramirez": "carlos",
    "Carlos Apellido": "carlos",
    "carmirez1231-bit": "carlos",
}
EXCLUIR_AUTORES = {"github-actions[bot]"}

FASE_POR_TIPO_COMMIT = {
    "feat": "codigo", "perf": "codigo", "refactor": "codigo", "datos": "codigo",
    "fix": "pruebas", "test": "pruebas",
    "docs": "documentacion",
    "ci": "entorno", "chore": "entorno", "build": "entorno",
}
_RE_COMMIT = re.compile(r"^(?P<tipo>[a-z]+)(?:\((?P<ambito>[^)]*)\))?!?:\s*(?P<resumen>.+)$")


# --------------------------------------------------------------------------
# Utilidades
# --------------------------------------------------------------------------

def entrega_de(d: date) -> str:
    for corte, entrega in CORTES:
        if d <= corte:
            return entrega
    return CORTES[-1][1]


def fase_de_commit(asunto: str) -> str:
    m = _RE_COMMIT.match(asunto.strip())
    if not m:
        return "documentacion" if "doc" in asunto.lower() else "codigo"
    tipo = m.group("tipo")
    if tipo == "datos" and m.group("ambito") == "bronce":
        return "entorno"
    return FASE_POR_TIPO_COMMIT.get(tipo, "codigo")


def leer_csv(ruta: Path) -> tuple[list[str], list[dict[str, str]]]:
    with ruta.open(encoding="utf-8", newline="") as f:
        lector = csv.DictReader(f)
        return list(lector.fieldnames or []), list(lector)


def escribir_csv(ruta: Path, columnas: list[str], filas: list[dict[str, Any]]) -> None:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=columnas, lineterminator="\n", extrasaction="raise")
    w.writeheader()
    for fila in filas:
        w.writerow({c: "" if fila.get(c) is None else fila.get(c) for c in columnas})
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_suffix(ruta.suffix + ".tmp")
    tmp.write_text(buf.getvalue(), encoding="utf-8")
    tmp.replace(ruta)


# --------------------------------------------------------------------------
# Migración del formato viejo
# --------------------------------------------------------------------------

# Fase de las actividades de E0 de Ian, que no traían fase.
_FASE_ACTIVIDAD_IAN = [
    ("definicion del problema", "planeacion"),
    ("revision de fuentes", "planeacion"),
    ("creacion del repositorio", "entorno"),
    ("extractor", "codigo"),
    ("workflow", "entorno"),
    ("redaccion", "documentacion"),
    ("depuracion", "pruebas"),
    ("idempotencia", "codigo"),
    ("verificacion", "pruebas"),
]
_FASE_TEXTO = {
    "análisis": "planeacion", "analisis": "planeacion",
    "documentación": "documentacion", "documentacion": "documentacion",
    "diseño": "diseno", "diseno": "diseno", "código": "codigo", "codigo": "codigo",
    "revisión": "revision", "revision": "revision", "pruebas": "pruebas",
}
# Tipos libres del registro viejo de Ian → tipo PSP.
_TIPO_LIBRE = {
    "parser": "datos", "esquema": "asignacion", "idempotencia": "funcion",
    "cobertura": "datos", "agregacion": "funcion", "disponibilidad": "sistema",
}


def _texto(f: dict[str, Any], campo: str) -> str:
    """Valor de la última columna, recuperando comas sin comillas del formato viejo.

    ``csv.DictReader`` guarda los campos sobrantes en la clave ``None``; en los
    registros viejos esos sobrantes son el resto de la descripción.
    """
    extra = f.get(None) or []
    return ",".join([f[campo], *extra]).strip()


def _fase_actividad(actividad: str) -> str:
    a = actividad.lower()
    for clave, fase in _FASE_ACTIVIDAD_IAN:
        if clave in a:
            return fase
    raise ValueError(f"No sé a qué fase pertenece la actividad: {actividad!r}")


def migrar_tiempo(columnas: list[str], filas: list[dict[str, str]]) -> list[dict[str, Any]]:
    if columnas == COLUMNAS_TIEMPO:
        return filas
    salida = []
    if "minutos" in columnas and "actividad" in columnas:  # formato viejo de Ian
        for f in filas:
            nota = _texto(f, "nota")
            salida.append({
                "fecha": f["fecha"], "inicio": "", "fin": "", "interrupcion_min": "",
                "minutos": int(f["minutos"]), "fase": _fase_actividad(f["actividad"]),
                "actividad": f["actividad"] + (f" ({nota})" if nota else ""),
                "entrega": entrega_de(date.fromisoformat(f["fecha"])),
                "origen": "declarado", "evidencia": "",
            })
    elif "horas" in columnas:  # formato viejo de Carlos
        for f in filas:
            salida.append({
                "fecha": f["fecha"], "inicio": "", "fin": "", "interrupcion_min": "",
                "minutos": round(float(f["horas"]) * 60),
                "fase": _FASE_TEXTO[f["fase"].strip().lower()],
                "actividad": _texto(f, "descripcion"),
                "entrega": entrega_de(date.fromisoformat(f["fecha"])),
                "origen": "declarado", "evidencia": "",
            })
    else:
        raise ValueError(f"Formato de tiempo desconocido: {columnas}")
    return salida


def migrar_defectos(columnas: list[str], filas: list[dict[str, str]]) -> list[dict[str, Any]]:
    if columnas == COLUMNAS_DEFECTOS:
        return filas
    salida = []
    if "causa" in columnas:  # formato viejo de Ian
        for i, f in enumerate(filas, 1):
            tipo_libre = f["tipo"].strip().lower()
            if f.get(None):
                raise ValueError(f"Fila de defectos con columnas de mas: {f}")
            salida.append({
                "numero": i, "fecha": f["fecha"], "tipo": _TIPO_LIBRE[tipo_libre],
                "fase_introducido": "codigo", "fase_eliminado": "pruebas",
                "minutos_correccion": f["minutos_correccion"], "defecto_origen": "",
                "descripcion": (
                    f"{f['descripcion']}. Causa: {f['causa']}. Severidad {f['severidad']}. "
                    f"[Migrado: modulo {f['fase']}, tipo original '{tipo_libre}'; "
                    "fases inferidas: se encontro al correr el extractor]"
                ),
                "entrega": entrega_de(date.fromisoformat(f["fecha"])),
                "origen": "declarado", "evidencia": "",
            })
    elif "tiempo_fix" in columnas:  # formato viejo de Carlos
        for f in filas:
            salida.append({
                "numero": int(f["numero"]), "fecha": f["fecha"],
                "tipo": TIPOS_PSP[int(f["tipo"])],
                "fase_introducido": _FASE_TEXTO[f["fase_inyeccion"].strip().lower()],
                "fase_eliminado": _FASE_TEXTO[f["fase_remocion"].strip().lower()],
                "minutos_correccion": f["tiempo_fix"], "defecto_origen": "",
                "descripcion": _texto(f, "descripcion"),
                "entrega": entrega_de(date.fromisoformat(f["fecha"])),
                "origen": "declarado", "evidencia": "",
            })
    else:
        raise ValueError(f"Formato de defectos desconocido: {columnas}")
    return salida


def migrar(dir_calidad: Path) -> list[str]:
    cambiados = []
    for ruta in sorted(dir_calidad.glob("tiempo-*.csv")):
        cols, filas = leer_csv(ruta)
        if cols != COLUMNAS_TIEMPO:
            escribir_csv(ruta, COLUMNAS_TIEMPO, migrar_tiempo(cols, filas))
            cambiados.append(str(ruta))
    for ruta in sorted(dir_calidad.glob("defectos-*.csv")):
        cols, filas = leer_csv(ruta)
        if cols != COLUMNAS_DEFECTOS:
            escribir_csv(ruta, COLUMNAS_DEFECTOS, migrar_defectos(cols, filas))
            cambiados.append(str(ruta))
    return cambiados


# --------------------------------------------------------------------------
# Reconstrucción desde Git
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class Commit:
    hash: str
    autor: str
    momento: datetime
    asunto: str


def leer_commits(desde: date, hasta: date, repo: Path = RAIZ_REPO) -> list[Commit]:
    salida = subprocess.run(
        ["git", "log", "--no-merges", f"--since={desde.isoformat()} 00:00",
         f"--until={hasta.isoformat()} 23:59:59", "--date=iso-strict",
         "--pretty=%h%x1f%an%x1f%ad%x1f%s"],
        cwd=repo, check=True, capture_output=True, text=True,
    ).stdout
    commits = []
    for linea in salida.splitlines():
        h, autor, fecha, asunto = linea.split("\x1f", 3)
        commits.append(Commit(h, autor, datetime.fromisoformat(fecha), asunto))
    return commits


def sesiones(commits: list[Commit]) -> dict[str, list[list[Commit]]]:
    """Agrupa los commits de cada persona en sesiones de trabajo."""
    por_persona: dict[str, list[Commit]] = defaultdict(list)
    for c in commits:
        if c.autor in EXCLUIR_AUTORES:
            continue
        if c.autor not in PERSONAS:
            raise ValueError(f"Autor sin persona asignada: {c.autor!r}")
        por_persona[PERSONAS[c.autor]].append(c)
    resultado: dict[str, list[list[Commit]]] = {}
    for persona, lista in por_persona.items():
        lista.sort(key=lambda c: c.momento)
        grupos: list[list[Commit]] = []
        for c in lista:
            if grupos and (c.momento - grupos[-1][-1].momento) < timedelta(minutes=HUECO_SESION_MIN):
                grupos[-1].append(c)
            else:
                grupos.append([c])
        resultado[persona] = grupos
    return resultado


def filas_tiempo(grupos: list[list[Commit]]) -> list[dict[str, Any]]:
    filas = []
    for grupo in grupos:
        anterior = grupo[0].momento - timedelta(minutes=MIN_PREVIOS)
        for c in grupo:
            minutos = round((c.momento - anterior).total_seconds() / 60)
            filas.append({
                "fecha": c.momento.date().isoformat(),
                "inicio": anterior.strftime("%H:%M"), "fin": c.momento.strftime("%H:%M"),
                "interrupcion_min": "", "minutos": minutos,
                "fase": fase_de_commit(c.asunto), "actividad": c.asunto,
                "entrega": entrega_de(c.momento.date()),
                "origen": "reconstruido_git", "evidencia": c.hash,
            })
            anterior = c.momento
    return filas


def reconstruir(dir_calidad: Path, desde: date, hasta: date) -> dict[str, int]:
    commits = leer_commits(desde, hasta)
    conteo = {}
    for persona, grupos in sesiones(commits).items():
        ruta = dir_calidad / f"tiempo-{persona}.csv"
        existentes: list[dict[str, Any]] = []
        if ruta.exists():
            cols, existentes = leer_csv(ruta)
            if cols != COLUMNAS_TIEMPO:
                raise ValueError(f"{ruta} no tiene el formato nuevo; corran 'migrar' primero")
        declaradas = [f for f in existentes if f["origen"] != "reconstruido_git"]
        nuevas = filas_tiempo(grupos)
        todas = sorted(declaradas + nuevas, key=lambda f: (f["fecha"], f["fin"] or ""))
        escribir_csv(ruta, COLUMNAS_TIEMPO, todas)
        conteo[persona] = len(nuevas)
    return conteo


# --------------------------------------------------------------------------
# Resumen para la retrospectiva
# --------------------------------------------------------------------------

def _entero(valor: Any) -> int | None:
    if valor in (None, ""):
        return None
    return int(float(valor))


def resumir_persona(tiempo: list[dict[str, Any]], defectos: list[dict[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for entrega in ENTREGAS:
        t = [f for f in tiempo if f["entrega"] == entrega]
        d = [f for f in defectos if f["entrega"] == entrega]
        minutos = sum(_entero(f["minutos"]) or 0 for f in t)
        reconstruidos = sum(_entero(f["minutos"]) or 0 for f in t if f["origen"] == "reconstruido_git")
        por_fase = {fase: sum(_entero(f["minutos"]) or 0 for f in t if f["fase"] == fase) for fase in FASES}
        intro = {fase: sum(1 for f in d if f["fase_introducido"] == fase) for fase in FASES}
        elim = {fase: sum(1 for f in d if f["fase_eliminado"] == fase) for fase in FASES}
        antes = sum(1 for f in d if f["fase_eliminado"] in FASES_ANTES_DE_PRUEBAS)
        fix = [m for m in (_entero(f["minutos_correccion"]) for f in d) if m is not None]
        tipos: dict[str, int] = defaultdict(int)
        for f in d:
            tipos[f["tipo"]] += 1
        out[entrega] = {
            "minutos": minutos,
            "horas": round(minutos / 60, 2),
            "pct_reconstruido": round(reconstruidos / minutos, 3) if minutos else None,
            "minutos_por_fase": por_fase,
            "pct_por_fase": {k: round(v / minutos, 3) if minutos else None for k, v in por_fase.items()},
            "defectos": len(d),
            "defectos_por_hora": round(len(d) / (minutos / 60), 2) if minutos else None,
            "defectos_introducidos_por_fase": intro,
            "defectos_eliminados_por_fase": elim,
            "yield_antes_de_pruebas": round(antes / len(d), 3) if d else None,
            "defectos_con_minutos": len(fix),
            "minutos_correccion_total": sum(fix),
            "minutos_correccion_medio": round(sum(fix) / len(fix), 1) if fix else None,
            "defectos_por_tipo": dict(sorted(tipos.items())),
            "defectos_inducidos_por_correccion": sum(1 for f in d if f["defecto_origen"]),
        }
    return out


def resumir(dir_calidad: Path) -> dict[str, Any]:
    personas = sorted(p.stem.split("-", 1)[1] for p in dir_calidad.glob("tiempo-*.csv"))
    res: dict[str, Any] = {
        "metodo": {
            "reconstruccion": (
                f"Sesiones de commits con huecos < {HUECO_SESION_MIN} min; "
                f"{MIN_PREVIOS} min previos al primer commit de cada sesion. Cota inferior."
            ),
            "yield": "defectos eliminados antes de pruebas (planeacion, diseno, codigo, revision) / total",
            "estimaciones": "no medible: no se registraron estimaciones de tiempo antes de cada entrega",
        },
        "personas": {},
    }
    for persona in personas:
        _, tiempo = leer_csv(dir_calidad / f"tiempo-{persona}.csv")
        ruta_d = dir_calidad / f"defectos-{persona}.csv"
        defectos = leer_csv(ruta_d)[1] if ruta_d.exists() else []
        res["personas"][persona] = resumir_persona(tiempo, defectos)
    return res


def _fmt(v: Any, pct: bool = False) -> str:
    if v is None:
        return "—"
    return f"{v:.0%}" if pct else str(v)


def resumen_md(res: dict[str, Any]) -> str:
    lineas = [
        "# Resumen PSP por entrega",
        "",
        "Generado por `python src/e3/psp.py resumir` a partir de `calidad/tiempo-*.csv` y "
        "`calidad/defectos-*.csv`. No editar a mano.",
        "",
        f"- **Tiempo reconstruido:** {res['metodo']['reconstruccion']}",
        f"- **Yield:** {res['metodo']['yield']}.",
        f"- **Exactitud de estimaciones:** {res['metodo']['estimaciones']}.",
        "- **Ojo:** donde el tiempo es reconstruido, las horas son una cota inferior (un commit "
        f"grande cuenta solo {MIN_PREVIOS} min) y por eso los defectos por hora salen inflados. "
        "Comparen entregas con cuidado y prefieran las horas declaradas cuando existan.",
        "",
    ]
    for persona, por_entrega in res["personas"].items():
        lineas += [f"## {persona.capitalize()}", "",
                   "| Entrega | Horas | % reconstruido | Defectos | Defectos/h | Yield antes de pruebas | Min. medios de corrección |",
                   "|---|---|---|---|---|---|---|"]
        for e in ENTREGAS:
            r = por_entrega[e]
            lineas.append(
                f"| {e} | {r['horas']} | {_fmt(r['pct_reconstruido'], True)} | {r['defectos']} | "
                f"{_fmt(r['defectos_por_hora'])} | {_fmt(r['yield_antes_de_pruebas'], True)} | "
                f"{_fmt(r['minutos_correccion_medio'])} |"
            )
        lineas += ["", "**Tiempo por fase (minutos)**", "",
                   "| Entrega | " + " | ".join(FASES) + " |",
                   "|---|" + "---|" * len(FASES)]
        for e in ENTREGAS:
            mf = por_entrega[e]["minutos_por_fase"]
            lineas.append(f"| {e} | " + " | ".join(str(mf[f]) for f in FASES) + " |")
        lineas += ["", "**Defectos: fase en que se eliminaron**", "",
                   "| Entrega | " + " | ".join(FASES) + " |",
                   "|---|" + "---|" * len(FASES)]
        for e in ENTREGAS:
            el = por_entrega[e]["defectos_eliminados_por_fase"]
            lineas.append(f"| {e} | " + " | ".join(str(el[f]) for f in FASES) + " |")
        lineas.append("")
    return "\n".join(lineas)


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("migrar")
    r = sub.add_parser("reconstruir")
    r.add_argument("--desde", type=date.fromisoformat, default=DESDE)
    r.add_argument("--hasta", type=date.fromisoformat, default=date.today())
    sub.add_parser("resumir")
    ap.add_argument("--calidad", type=Path, default=DIR_CALIDAD)
    args = ap.parse_args(argv)

    import os
    os.chdir(RAIZ_REPO)
    if args.cmd == "migrar":
        cambiados = migrar(args.calidad)
        print("Migrados:" if cambiados else "Nada que migrar.", *cambiados)
    elif args.cmd == "reconstruir":
        for persona, n in reconstruir(args.calidad, args.desde, args.hasta).items():
            print(f"{persona}: {n} filas reconstruidas desde Git")
    else:
        res = resumir(args.calidad)
        (args.calidad / "resumen_psp.json").write_text(
            json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (args.calidad / "resumen_psp.md").write_text(resumen_md(res), encoding="utf-8")
        print(resumen_md(res))
    return 0


if __name__ == "__main__":
    sys.exit(main())
