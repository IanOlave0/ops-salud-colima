#!/usr/bin/env python3
"""Calidad de los datos de la capa Oro medida con ISO/IEC 25012.

Uso (después de correr el pipeline, que regenera ``datos_oro/``):

    python src/calidad/iso25012.py
    python src/calidad/iso25012.py --minimo-completitud 0.95   # falla si no se cumple

Mide sobre las tres tablas Oro del observatorio:

- ``datos_oro/indicadores_semanales_colima.csv`` (E1, público semanal),
- ``datos_oro/e2/publico/indicadores_farmacias_zona.csv`` (E2, farmacias por municipio),
- ``datos_oro/e3/matriz_multivariada.csv`` (E3, inventario sintético agregado).

Cada característica se mide con una fórmula fija y se guarda en
``docs/E2/calidad/iso25012.json``. Las que dependen de evidencia externa
(disponibilidad) se leen de su propio archivo de resultados.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import pandas as pd

ORO = {
    "semanal": Path("datos_oro/indicadores_semanales_colima.csv"),
    "farmacias": Path("datos_oro/e2/publico/indicadores_farmacias_zona.csv"),
    "multivariada": Path("datos_oro/e3/matriz_multivariada.csv"),
}
PLATA_SEMANAL = Path("datos_plata/publico/colima_semanal.csv")
PLATA_INVENTARIO = Path("datos_plata/sintetico/inventario_turno_plata.csv")
BRONCE_DENGUE = Path("datos_crudos/dengue_estados_semanal.csv")
REPORTE_DENGUE = Path("datos_crudos/_reporte_dengue.json")
AUDITORIA = Path("calidad/auditoria_exactitud_dengue.csv")
FIABILIDAD = Path("docs/E1/calidad/fiabilidad.json")
DICCIONARIOS = [Path("docs/diccionario-oro.md"), Path("dataset/README.md"),
                Path("docs/E1/integracion.md"),
                Path("docs/E2/ENTREGA.md"), Path("docs/E3/multivariado.md"),
                Path("docs/E3/datasheet.md")]
SALIDA = Path("docs/E2/calidad/iso25012.json")

MUNICIPIOS_COLIMA = 10
COLUMNAS_DENGUE = ["probables_2025", "probables_2026", "dng_2025", "dng_2026",
                   "dcsa_dg_2025", "dcsa_dg_2026", "confirmados_2025", "confirmados_2026",
                   "defunciones_2025", "defunciones_2026"]
PII = re.compile(r"(^nombre$|paciente_nombre|telefono|tel[eé]fono|correo|email|curp|rfc|"
                 r"direccion|domicilio|^nss$|fecha_nacimiento)", re.IGNORECASE)


def _ratio(a: float, b: float) -> float | None:
    return round(a / b, 4) if b else None


def completitud_celdas(df: pd.DataFrame) -> float:
    return round(float(1 - df.isna().sum().sum() / df.size), 4)


def exactitud_auditoria(auditoria: pd.DataFrame, bronce: pd.DataFrame) -> dict[str, Any]:
    """Valores leídos a mano de los PDF de la DGE contra los que extrajo el parser."""
    m = auditoria.merge(bronce, on=["semana", "entidad"], suffixes=("_pdf", "_bronce"),
                        how="left")
    total = coinciden = 0
    diferencias = []
    for c in COLUMNAS_DENGUE:
        iguales = m[f"{c}_pdf"] == m[f"{c}_bronce"]
        total += len(m)
        coinciden += int(iguales.sum())
        for _, r in m.loc[~iguales].iterrows():
            diferencias.append({"semana": int(r["semana"]), "entidad": r["entidad"],
                                "columna": c, "pdf": r[f"{c}_pdf"], "bronce": r[f"{c}_bronce"]})
    return {"valores": total, "coinciden": coinciden, "exactitud": _ratio(coinciden, total),
            "semanas": sorted(auditoria["semana"].unique().tolist()),
            "entidades": sorted(auditoria["entidad"].unique().tolist()),
            "diferencias": diferencias}


def fidelidad_bronce_oro(oro: pd.DataFrame, bronce: pd.DataFrame) -> float | None:
    """Fracción de valores de dengue en Oro iguales a su fila de Bronce (Colima)."""
    cols = [c for c in COLUMNAS_DENGUE if c in oro.columns]
    b = bronce[bronce["entidad"] == "Colima"]
    m = oro.merge(b, on=["anio", "semana"], suffixes=("_oro", "_bronce"), how="left")
    iguales = sum(int((m[f"{c}_oro"] == m[f"{c}_bronce"]).sum()) for c in cols)
    return _ratio(iguales, len(m) * len(cols))


def reglas_consistencia(tablas: dict[str, pd.DataFrame],
                        plata_semanal: pd.DataFrame | None,
                        plata_inv: pd.DataFrame | None) -> list[dict[str, Any]]:
    reglas: list[tuple[str, str, Callable[[pd.DataFrame], pd.Series]]] = [
        ("semanal", "clave (anio, semana) única",
         lambda d: ~d.duplicated(["anio", "semana"], keep=False)),
        ("semanal", "humedad en [0, 100]", lambda d: d["humedad_media_pct"].between(0, 100)),
        ("semanal", "precipitación ≥ 0", lambda d: d["precipitacion_mm"] >= 0),
        ("semanal", "casos y defunciones ≥ 0",
         lambda d: (d[["probables_2026", "confirmados_2026", "defunciones_2026"]] >= 0).all(axis=1)),
        ("farmacias", "zona única", lambda d: ~d["zona_codigo"].duplicated(keep=False)),
        ("farmacias", "total = 464111 + 464112",
         lambda d: d["farmacias_total"] == d["farmacias_464111"] + d["farmacias_464112"]),
        ("farmacias", "densidad = total / área",
         lambda d: (d["farmacias_por_km2"] - d["farmacias_total"] / d["area_km2"]).abs() < 1e-6),
        ("multivariada", "tasa de desabasto en [0, 1]", lambda d: d["tasa_desabasto"].between(0, 1)),
        ("multivariada", "es_sintetico = 1", lambda d: d["es_sintetico"] == 1),
        ("multivariada", "clave (insumo, unidad, turno, año, semana) única",
         lambda d: ~d.duplicated(["insumo_id", "unidad_id", "turno", "anio", "semana"], keep=False)),
    ]
    extra = {}
    if plata_semanal is not None:
        extra["plata_semanal"] = plata_semanal
        reglas.append(("plata_semanal", "confirmados = no grave + con alarma/grave (2025 y 2026)",
                       lambda d: (d["confirmados_2026"] == d["dng_2026"] + d["dcsa_dg_2026"])
                       & (d["confirmados_2025"] == d["dng_2025"] + d["dcsa_dg_2025"])))
    if plata_inv is not None:
        extra["plata_inventario"] = plata_inv
        reglas.append(("plata_inventario", "existencia final = inicial + entradas − consumo",
                       lambda d: d["existencia_final"]
                       == d["existencia_inicial"] + d["entradas"] - d["consumo"]))
    todas = {**tablas, **extra}
    salida = []
    for tabla, nombre, regla in reglas:
        if tabla not in todas:
            continue
        ok = regla(todas[tabla])
        salida.append({"tabla": tabla, "regla": nombre, "filas": int(len(ok)),
                       "violaciones": int((~ok).sum())})
    return salida


def documentadas(columnas: list[str], textos: str) -> list[str]:
    """Columnas que aparecen como `nombre` en algún diccionario o documento."""
    faltan = []
    for c in columnas:
        patron = re.compile(r"`" + re.escape(c) + r"`")
        comodin = any(f"`*_{suf}`" in textos and c.endswith(f"_{suf}")
                      for suf in ("imputado", "analisis", "minmax", "zscore"))
        if not patron.search(textos) and not comodin:
            faltan.append(c)
    return faltan


@dataclass
class Entradas:
    """Tablas que se miden, cargadas una sola vez."""
    raiz: Path
    tablas: dict[str, pd.DataFrame]
    plata_sem: pd.DataFrame | None
    plata_inv: pd.DataFrame | None
    bronce: pd.DataFrame
    reporte_dengue: dict[str, Any]


def _leer_si_existe(ruta: Path) -> pd.DataFrame | None:
    return pd.read_csv(ruta) if ruta.exists() else None


def cargar(raiz: Path = Path(".")) -> Entradas:
    tablas = {k: pd.read_csv(raiz / p, dtype={"zona_codigo": str})
              for k, p in ORO.items() if (raiz / p).exists()}
    return Entradas(raiz, tablas, _leer_si_existe(raiz / PLATA_SEMANAL),
                    _leer_si_existe(raiz / PLATA_INVENTARIO), pd.read_csv(raiz / BRONCE_DENGUE),
                    json.loads((raiz / REPORTE_DENGUE).read_text(encoding="utf-8")))


def _media(serie: pd.Series) -> float:
    return round(float(serie.mean()), 4)


def _exactitud(e: Entradas) -> dict[str, Any]:
    r = exactitud_auditoria(pd.read_csv(e.raiz / AUDITORIA), e.bronce)
    if "semanal" in e.tablas:
        r["fidelidad_bronce_oro"] = fidelidad_bronce_oro(e.tablas["semanal"], e.bronce)
    return r


def _completitud(e: Entradas) -> dict[str, Any]:
    t = e.tablas
    comp: dict[str, Any] = {"celdas": {k: completitud_celdas(d) for k, d in t.items()}}
    if "semanal" in t:
        comp["semanas_oro_vs_publicadas"] = _ratio(len(t["semanal"]),
                                                   e.reporte_dengue["semanas_publicadas"])
        comp["semanas_con_clima_observado"] = _media(t["semanal"]["clima_disponible"])
    if "farmacias" in t:
        comp["municipios_con_consulta_completa"] = _ratio(
            int((t["farmacias"]["estado_query"] == "completo").sum()), MUNICIPIOS_COLIMA)
    if e.plata_inv is not None:
        celdas = 2 * len(e.plata_inv)
        imputadas = int(e.plata_inv["imputado_consumo"].sum()
                        + e.plata_inv["imputado_personal"].sum())
        comp["inventario_sin_imputar"] = _ratio(celdas - imputadas, celdas)
    comp["oro_minima_celdas"] = min(comp["celdas"].values()) if comp["celdas"] else None
    return comp


def _consistencia(e: Entradas) -> dict[str, Any]:
    reglas = reglas_consistencia(e.tablas, e.plata_sem, e.plata_inv)
    return {"reglas": reglas, "reglas_cumplidas": sum(x["violaciones"] == 0 for x in reglas),
            "reglas_totales": len(reglas)}


def _credibilidad(e: Entradas) -> dict[str, Any]:
    cred: dict[str, Any] = {}
    if e.plata_sem is not None:
        cred["semanal_con_documento_oficial"] = _media(
            e.plata_sem["url"].astype(str).str.startswith("https://www.gob.mx/"))
    if "farmacias" in e.tablas:
        f = e.tablas["farmacias"]
        cred["farmacias_con_hash_de_fuente"] = _media(f["denue_sha256"].notna()
                                                      & f["marco_sha256"].notna())
    if "multivariada" in e.tablas:
        cred["multivariada_declarada_sintetica"] = _media(
            e.tablas["multivariada"]["es_sintetico"] == 1)
    return cred


def _actualidad(e: Entradas) -> dict[str, Any]:
    act: dict[str, Any] = {"semanas_publicadas_por_dge": e.reporte_dengue["semanas_publicadas"]}
    if "semanal" in e.tablas:
        act["ultima_semana_en_oro"] = int(e.tablas["semanal"]["semana"].max())
    if e.plata_sem is not None:
        act["ultima_extraccion_dengue"] = str(e.plata_sem["extraido_en_dengue"].max())
    return act


def _comprensibilidad(e: Entradas) -> dict[str, Any]:
    textos = "\n".join((e.raiz / p).read_text(encoding="utf-8")
                       for p in DICCIONARIOS if (e.raiz / p).exists())
    columnas = sorted({col for d in e.tablas.values() for col in d.columns})
    sin_doc = documentadas(columnas, textos)
    return {"columnas_oro": len(columnas), "documentadas": len(columnas) - len(sin_doc),
            "proporcion": _ratio(len(columnas) - len(sin_doc), len(columnas)),
            "sin_documentar": sin_doc}


def _trazabilidad(e: Entradas) -> dict[str, Any]:
    t, traz = e.tablas, {}
    if "semanal" in t and e.plata_sem is not None:
        m = t["semanal"].merge(e.plata_sem[["anio", "semana", "url", "extraido_en_dengue"]],
                               on=["anio", "semana"], how="left")
        traz["semanal_hasta_documento_y_fecha"] = _media(m["url"].notna()
                                                         & m["extraido_en_dengue"].notna())
    if "farmacias" in t:
        lin = ["denue_query_id", "denue_sha256", "denue_ingestado_en", "marco_sha256",
               "transformacion_version"]
        traz["farmacias_con_linaje"] = _media(t["farmacias"][lin].notna().all(axis=1))
    if "multivariada" in t and e.plata_inv is not None:
        sem = pd.to_datetime(e.plata_inv["fecha"]).dt.isocalendar()
        claves = set(zip(e.plata_inv["insumo_id"], e.plata_inv["unidad_id"],
                         e.plata_inv["turno"], sem["year"].astype(int), sem["week"].astype(int)))
        mv = t["multivariada"]
        traz["multivariada_hasta_plata"] = round(sum(
            k in claves for k in zip(mv["insumo_id"], mv["unidad_id"], mv["turno"],
                                     mv["anio"], mv["semana"])) / len(mv), 4)
    return traz


def _disponibilidad(e: Entradas) -> dict[str, Any] | None:
    if not (e.raiz / FIABILIDAD).exists():
        return None
    fia = json.loads((e.raiz / FIABILIDAD).read_text(encoding="utf-8"))
    v = fia["ventanas"]["ultimos_14_dias"]
    return {"fuente": str(FIABILIDAD), "corte": fia["corte"],
            "disponibilidad_14_dias": v["disponibilidad"],
            "cumplimiento_ranuras_14_dias": v["cumplimiento_ranuras"]}


def medir(raiz: Path = Path(".")) -> dict[str, Any]:
    e = cargar(raiz)
    t = e.tablas
    pii = [col for d in t.values() for col in d.columns if PII.search(col)]
    c: dict[str, Any] = {
        # Inherentes
        "exactitud": _exactitud(e),
        "completitud": _completitud(e),
        "consistencia": _consistencia(e),
        "credibilidad": _credibilidad(e),
        "actualidad": _actualidad(e),
        # Inherentes y dependientes del sistema
        "conformidad": {"columnas_con_datos_personales": pii, "cumple_lfpdppp": not pii},
        "confidencialidad": {
            "inventario_oro_100pct_sintetico": bool(
                "multivariada" in t and (t["multivariada"]["es_sintetico"] == 1).all()),
            "plata_y_oro_fuera_de_git": True,  # verificado en .gitignore; ver iso25012.md
        },
        "comprensibilidad": _comprensibilidad(e),
        "trazabilidad": _trazabilidad(e),
        "eficiencia": {k: {"filas": int(len(d)), "bytes": (raiz / ORO[k]).stat().st_size,
                           "bytes_por_fila": round((raiz / ORO[k]).stat().st_size / len(d), 1)}
                       for k, d in t.items()},
        "portabilidad": {"formato": "CSV UTF-8 con encabezado",
                         "tablas_legibles": len(t), "tablas": len(ORO)},
    }
    # Dependiente del sistema
    disp = _disponibilidad(e)
    if disp is not None:
        c["disponibilidad"] = disp
    return {"tablas": {k: str(ORO[k]) for k in t},
            "tablas_faltantes": [str(p) for k, p in ORO.items() if k not in t],
            "caracteristicas": c}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--salida", type=Path, default=SALIDA)
    parser.add_argument("--minimo-completitud", type=float, default=None,
                        help="sale con error si alguna tabla Oro queda por debajo")
    args = parser.parse_args(argv)

    r = medir()
    args.salida.parent.mkdir(parents=True, exist_ok=True)
    args.salida.write_text(json.dumps(r, indent=2, ensure_ascii=False, default=str) + "\n",
                           encoding="utf-8")
    c = r["caracteristicas"]
    print(f"Exactitud (auditoría manual): {c['exactitud']['coinciden']}/"
          f"{c['exactitud']['valores']}")
    print(f"Completitud de celdas Oro: {c['completitud']['celdas']}")
    print(f"Consistencia: {c['consistencia']['reglas_cumplidas']}/"
          f"{c['consistencia']['reglas_totales']} reglas sin violaciones")
    print(f"Comprensibilidad: {c['comprensibilidad']['documentadas']}/"
          f"{c['comprensibilidad']['columnas_oro']} columnas documentadas")
    print(f"Trazabilidad: {c['trazabilidad']}")
    if r["tablas_faltantes"]:
        print(f"Tablas Oro faltantes: {r['tablas_faltantes']}", file=sys.stderr)
    if args.minimo_completitud is not None:
        minimo = c["completitud"]["oro_minima_celdas"]
        if r["tablas_faltantes"] or minimo is None or minimo < args.minimo_completitud:
            print(f"FALLA: completitud Oro {minimo} < {args.minimo_completitud}",
                  file=sys.stderr)
            return 1
        if any(x["violaciones"] for x in c["consistencia"]["reglas"]):
            print("FALLA: hay reglas de consistencia violadas", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
