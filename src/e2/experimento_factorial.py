#!/usr/bin/env python3
"""E2 · Experimento factorial sobre el pipeline de limpieza (ruta ingeniería).

Pregunta: ¿qué combinación de versión del código, tamaño de entrada y
configuración del intérprete hace más rápido el pipeline sin cambiar sus
resultados?

Factores (codificados −1 / +1):

- **A** versión del código: e2 (tag ``e2``) / e3 (código actual)
- **B** tamaño de entrada: 36 000 / 216 000 filas
- **C** Copy-on-Write de pandas: apagado / encendido
- **D** recolector de basura: activo / desactivado durante la corrida

Respuestas: ``log(segundos)`` (principal), memoria pico en MB y ``error``
(el SHA-256 de las salidas no coincide con el de referencia de su versión y
tamaño).

Subcomandos:

- ``correr``: mide las corridas (2⁴ con 3 bloques, versión × 3 tamaños y
  confirmación) y escribe ``docs/E2/experimento/corridas.csv``. Los tiempos
  dependen de la máquina: el CSV crudo se versiona.
- ``analizar``: lee el CSV y escribe ``resultados.json`` y las figuras. Es
  determinista.
"""

from __future__ import annotations

import argparse
import csv
import itertools
import json
import math
import platform
import re
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[2]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

SEMILLA = 2026
BLOQUES = 3
REPLICAS_DOS_FACTORES = 3
REPLICAS_CONFIRMACION = 5
DIR_SALIDA = RAIZ / "docs" / "E2" / "experimento"
CORRIDAS = DIR_SALIDA / "corridas.csv"

FACTORES = ["A", "B", "C", "D"]
NOMBRES = {
    "A": "Versión del código",
    "B": "Tamaño de entrada",
    "C": "Copy-on-Write de pandas",
    "D": "Recolector de basura desactivado",
}
NIVELES = {
    "A": {-1: "e2", 1: "e3"},
    "B": {-1: "x10", 1: "x60"},
    "C": {-1: "apagado", 1: "encendido"},
    "D": {-1: "activo", 1: "desactivado"},
}
TAMANOS_DOS_FACTORES = ["base", "x10", "x60"]  # 3 600, 36 000 y 216 000 filas
GENERADOR = "D=ABC"

COLUMNAS = [
    "experimento", "bloque", "orden", "A", "B", "C", "D", "version", "tamano", "filas",
    "segundos", "log_segundos", "rss_pico_mb", "sha_plata", "error",
]


# --------------------------------------------------------------------------
# Diseño
# --------------------------------------------------------------------------

def matriz_2k(k: int, letras: str = "ABCD") -> pd.DataFrame:
    """Matriz de un 2^k completo en orden estándar (Yates): A alterna más rápido."""
    filas = [tuple(reversed(c)) for c in itertools.product([-1, 1], repeat=k)]
    return pd.DataFrame(filas, columns=list(letras[:k])).astype(int)


def fraccion(generador: str = GENERADOR) -> pd.DataFrame:
    """2^(4-1) con el generador dado (p. ej. D=ABC): base 2^3 + columna generada."""
    nuevo, palabra = generador.split("=")
    base = matriz_2k(len(palabra), palabra)
    base[nuevo] = base[list(palabra)].prod(axis=1)
    return base[sorted(base.columns)]


def _producto(a: str, b: str) -> str:
    """Multiplica dos palabras de efectos: las letras repetidas se cancelan (x² = I)."""
    letras = set(a) ^ set(b)
    return "".join(sorted(letras)) or "I"


def alias(generador: str = GENERADOR, letras: str = "ABCD") -> dict[str, Any]:
    nuevo, palabra = generador.split("=")
    definicion = _producto(nuevo, palabra)  # I = ABCD
    efectos = [
        "".join(c) for r in range(1, len(letras) + 1) for c in itertools.combinations(letras, r)
    ]
    pares: dict[str, str] = {}
    for e in efectos:
        if e == definicion:
            continue
        pares[e] = _producto(e, definicion)
    resolucion = len(definicion)
    return {
        "relacion_definicion": f"I = {definicion}",
        "resolucion": resolucion,
        "alias": pares,
    }


def plan_corridas(semilla: int = SEMILLA) -> pd.DataFrame:
    """Orden aleatorio por bloque: 2⁴ × 3 bloques + versión × 3 tamaños × 3 réplicas."""
    rng = np.random.default_rng(semilla)
    filas = []
    tratamientos = matriz_2k(4)
    for bloque in range(1, BLOQUES + 1):
        lote = []
        for _, t in tratamientos.iterrows():
            lote.append({"experimento": "factorial_2k", **{f: int(t[f]) for f in FACTORES}})
        # Un tratamiento de cada celda del diseño de dos factores por bloque.
        for version, tamano in itertools.product([-1, 1], TAMANOS_DOS_FACTORES):
            lote.append({"experimento": "dos_factores", "A": version, "B": 0, "C": -1, "D": -1,
                         "tamano": tamano})
        orden = rng.permutation(len(lote))
        for posicion, i in enumerate(orden, 1):
            filas.append({**lote[i], "bloque": bloque, "orden": posicion})
    df = pd.DataFrame(filas)
    df["tamano"] = df.apply(
        lambda r: r["tamano"] if r["experimento"] == "dos_factores" else NIVELES["B"][r["B"]],
        axis=1)
    return df


# --------------------------------------------------------------------------
# Medición
# --------------------------------------------------------------------------

def _config(fila: dict[str, Any]) -> dict[str, bool]:
    return {"copy_on_write": fila["C"] == 1, "gc_desactivado": fila["D"] == 1}


def correr(src_e2: Path, src_e3: Path, salida: Path, confirmacion: dict[str, int] | None = None,
           semilla: int = SEMILLA) -> pd.DataFrame:
    from src.e3 import benchmark as bm

    fuentes = {-1: src_e2.resolve(), 1: src_e3.resolve()}
    for s in fuentes.values():
        if not (s / "preprocesar_inventario.py").is_file():
            raise SystemExit(f"{s} no contiene preprocesar_inventario.py")

    plan = plan_corridas(semilla) if confirmacion is None else pd.DataFrame([
        {"experimento": "confirmacion", "bloque": 0, "orden": i + 1, **confirmacion,
         "tamano": NIVELES["B"][confirmacion["B"]]}
        for i in range(REPLICAS_CONFIRMACION)
    ])
    registros = []
    with tempfile.TemporaryDirectory(prefix="factorial_") as tmp:
        tmp = Path(tmp)
        entradas = {}
        for tamano in sorted(plan["tamano"].unique()):
            unidades, dias = bm.TAMANOS[tamano]
            entradas[tamano] = bm.preparar_entrada(tmp / f"in_{tamano}", unidades, dias)
        # Calentamiento y SHA de referencia por versión y tamaño (configuración por defecto).
        referencia = {}
        for version in sorted(plan["A"].unique()):
            for tamano in sorted(plan["tamano"].unique()):
                destino = tmp / f"ref_{version}_{tamano}"
                r = bm.correr(fuentes[version], entradas[tamano], destino)
                referencia[(version, tamano)] = r["sha256"]
                shutil.rmtree(destino)
        plan = plan.sort_values(["bloque", "orden"]).reset_index(drop=True)
        for i, fila in plan.iterrows():
            fila = fila.to_dict()
            destino = tmp / f"run_{i}"
            r = bm.correr(fuentes[fila["A"]], entradas[fila["tamano"]], destino, config=_config(fila))
            shutil.rmtree(destino)
            ref = referencia[(fila["A"], fila["tamano"])]
            registros.append({
                **{c: fila.get(c) for c in ["experimento", "bloque", "orden", "A", "B", "C", "D"]},
                "version": NIVELES["A"][fila["A"]], "tamano": fila["tamano"],
                "filas": bm.TAMANOS[fila["tamano"]][0] * bm.TAMANOS[fila["tamano"]][1] * 15,
                "segundos": round(r["segundos"], 4),
                "log_segundos": round(math.log(r["segundos"]), 6),
                "rss_pico_mb": round(r["rss_pico_mb"], 1),
                "sha_plata": r["sha256"]["plata"][:12],
                "error": int(r["sha256"] != ref),
            })
            print(f"[{fila['experimento']} b{fila['bloque']} #{fila['orden']}] "
                  f"{registros[-1]['version']} {fila['tamano']} C={fila['C']} D={fila['D']}: "
                  f"{r['segundos']:.3f} s, {r['rss_pico_mb']:.0f} MB, error={registros[-1]['error']}",
                  file=sys.stderr, flush=True)
    df = pd.DataFrame(registros, columns=COLUMNAS)
    salida.parent.mkdir(parents=True, exist_ok=True)
    if confirmacion is not None and salida.exists():
        df = pd.concat([pd.read_csv(salida), df], ignore_index=True)
    df.to_csv(salida, index=False, lineterminator="\n")
    entorno = {
        "python": platform.python_version(), "pandas": pd.__version__,
        "sistema": f"{platform.system()} {platform.release()}",
        "procesador": platform.processor() or platform.machine(), "semilla": semilla,
    }
    (salida.parent / "entorno.json").write_text(json.dumps(entorno, indent=2) + "\n", encoding="utf-8")
    return df


# --------------------------------------------------------------------------
# Análisis
# --------------------------------------------------------------------------

_RE_F = __import__("re").compile(r"\bf([ABCD])\b")


def _limpio(termino: str) -> str:
    """fA:fB → AB (en los modelos los factores se llaman fA… para no chocar con C())."""
    return _RE_F.sub(r"\1", termino).replace(":", "")


def _datos(df: pd.DataFrame) -> pd.DataFrame:
    return df.rename(columns={f: f"f{f}" for f in FACTORES}).reset_index(drop=True)


def _ols(formula: str, datos: pd.DataFrame):
    import statsmodels.formula.api as smf
    return smf.ols(formula, data=datos).fit()


def efectos(modelo, terminos: list[str]) -> pd.DataFrame:
    """Efecto = 2 × coeficiente en codificación ±1. En log: cambio % = e^efecto − 1."""
    filas = []
    for t in terminos:
        coef = float(modelo.params[t])
        ic = modelo.conf_int().loc[t]
        filas.append({
            "termino": _limpio(t), "efecto": 2 * coef,
            "ic_inf": 2 * float(ic[0]), "ic_sup": 2 * float(ic[1]),
            "p": float(modelo.pvalues[t]),
            "cambio_pct": math.expm1(2 * coef),
        })
    return pd.DataFrame(filas).sort_values("efecto", key=np.abs, ascending=False).reset_index(drop=True)


def _terminos(letras: str, orden_max: int | None = None) -> list[str]:
    orden_max = orden_max or len(letras)
    return [":".join(f"f{x}" for x in c)
            for r in range(1, orden_max + 1) for c in itertools.combinations(letras, r)]


def anova(modelo) -> pd.DataFrame:
    from statsmodels.stats.anova import anova_lm
    tabla = anova_lm(modelo, typ=2)
    tabla["contribucion_pct"] = 100 * tabla["sum_sq"] / tabla["sum_sq"].sum()
    tabla.index = [_limpio(i).replace("C(bloque, Sum)", "bloque") for i in tabla.index]
    return tabla


def supuestos(modelo, datos: pd.DataFrame, grupos: list[str]) -> dict[str, Any]:
    from scipy import stats
    from statsmodels.stats.stattools import durbin_watson

    res = modelo.resid
    grupo = datos[grupos].astype(str).agg("|".join, axis=1)
    por_grupo = [res[grupo == g].to_numpy() for g in sorted(grupo.unique())]
    sw = stats.shapiro(res)
    lev = stats.levene(*por_grupo, center="median")
    orden = datos.sort_values(["bloque", "orden"]).index
    return {
        "shapiro_W": float(sw.statistic), "shapiro_p": float(sw.pvalue),
        "levene_W": float(lev.statistic), "levene_p": float(lev.pvalue),
        "durbin_watson_orden_corrida": float(durbin_watson(res.loc[orden])),
        "normalidad_ok": bool(sw.pvalue >= 0.05),
        "varianza_homogenea_ok": bool(lev.pvalue >= 0.05),
    }


def analizar(corridas: pd.DataFrame) -> dict[str, Any]:
    fac = corridas[corridas["experimento"] == "factorial_2k"].copy()
    for f in FACTORES:
        fac[f] = fac[f].astype(int)
    fac["bloque"] = fac["bloque"].astype(int)
    if len(fac) != 16 * BLOQUES:
        raise ValueError(f"Se esperaban {16 * BLOQUES} corridas del 2⁴ y hay {len(fac)}")

    bloque = " + C(bloque, Sum)"
    # --- 2³: A, B, C con D en su nivel por defecto (gc activo)
    d3 = _datos(fac[fac["D"] == -1])
    t3 = _terminos("ABC")
    m3 = _ols("log_segundos ~ fA*fB*fC" + bloque, d3)
    ef3 = efectos(m3, t3)
    an3 = anova(m3)
    sup3 = supuestos(m3, d3, ["fA", "fB", "fC"])

    # --- 2⁴ completo
    t4 = _terminos("ABCD")
    d4 = _datos(fac)
    m4 = _ols("log_segundos ~ fA*fB*fC*fD" + bloque, d4)
    ef4 = efectos(m4, t4)
    an4 = anova(m4)
    sup4 = supuestos(m4, d4, [f"f{f}" for f in FACTORES])
    m4_mem = _ols("rss_pico_mb ~ fA*fB*fC*fD" + bloque, d4)
    ef4_mem = efectos(m4_mem, t4)
    ef4_mem["cambio_pct"] = np.nan  # la memoria va en MB, no en log
    ef4_mem = ef4_mem.rename(columns={"efecto": "efecto_mb"})

    # --- 2⁴⁻¹ (D = ABC) tomado de los mismos datos
    frac = _datos(fac[fac[FACTORES].prod(axis=1) == 1])
    tf = ["fA", "fB", "fC", "fD", "fA:fB", "fA:fC", "fA:fD"]
    mf = _ols("log_segundos ~ fA + fB + fC + fD + fA:fB + fA:fC + fA:fD" + bloque, frac)
    eff = efectos(mf, tf).set_index("termino")
    completo = ef4.set_index("termino")
    tabla_alias = alias()["alias"]
    comparacion = []
    for t in ["A", "B", "C", "D", "AB", "AC", "AD"]:
        a = tabla_alias[t]
        comparacion.append({
            "efecto_fraccion": t, "alias": a,
            "estimado_fraccion": float(eff.loc[t, "efecto"]),
            "completo_efecto": float(completo.loc[t, "efecto"]),
            "completo_alias": float(completo.loc[a, "efecto"]),
            "completo_suma": float(completo.loc[t, "efecto"] + completo.loc[a, "efecto"]),
        })

    # --- Dos factores: versión (2) × tamaño (3)
    dos = _datos(corridas[corridas["experimento"] == "dos_factores"])
    dos["bloque"] = dos["bloque"].astype(int)
    m2 = _ols("log_segundos ~ C(version) * C(tamano, levels=['base','x10','x60'])"
              " + C(bloque, Sum)", dos)
    from statsmodels.stats.anova import anova_lm
    an2 = anova_lm(m2, typ=2)
    an2["contribucion_pct"] = 100 * an2["sum_sq"] / an2["sum_sq"].sum()
    an2.index = [re.sub(r"C\(tamano[^)]*\)", "tamano", i).replace("C(version)", "version")
                 .replace("C(bloque, Sum)", "bloque").replace(":", " × ") for i in an2.index]
    sup2 = supuestos(m2, dos, ["version", "tamano"])
    medias2 = dos.groupby(["tamano", "version"])["segundos"].agg(["mean", "std"]).reset_index()
    aceleracion = {}
    for tam in TAMANOS_DOS_FACTORES:
        g = dos[dos["tamano"] == tam].groupby("version")["log_segundos"].mean()
        aceleracion[tam] = float(1 - math.exp(g["e3"] - g["e2"]))
    from statsmodels.stats.multicomp import pairwise_tukeyhsd
    celdas = dos["version"] + "·" + dos["tamano"]
    tukey = pairwise_tukeyhsd(dos["log_segundos"], celdas)
    tk = pd.DataFrame(tukey._results_table.data[1:], columns=tukey._results_table.data[0])

    # --- Óptimo y confirmación (B = +1: el tamaño no se elige, se fija en 216 000 filas)
    controlables = list(itertools.product([-1, 1], repeat=3))
    grid = pd.DataFrame([{"A": a, "B": 1, "C": c, "D": d, "bloque": 1} for a, c, d in controlables])
    pred = m4.get_prediction(_datos(grid)).summary_frame(alpha=0.05)
    # Predicción en el bloque promedio: con codificación de suma, quitar el efecto del bloque 1.
    efecto_b1 = float(m4.params.get("C(bloque, Sum)[S.1]", 0.0))
    grid["log_pred"] = pred["mean"].to_numpy() - efecto_b1
    grid["segundos_pred"] = np.exp(grid["log_pred"])
    mejor = grid.loc[grid["log_pred"].idxmin()]
    peor = grid.loc[grid["log_pred"].idxmax()]
    defecto = grid[(grid["A"] == 1) & (grid["C"] == -1) & (grid["D"] == -1)].iloc[0]
    sigma2 = float(m4.scale)
    i_mejor = int(grid["log_pred"].idxmin())
    se_media = float(pred["mean_se"].iloc[i_mejor])
    t_crit = _t(0.975, int(m4.df_resid))
    conf = corridas[corridas["experimento"] == "confirmacion"]
    confirmacion: dict[str, Any] = {
        "optimo": {f: int(mejor[f]) for f in FACTORES},
        "optimo_niveles": {f: NIVELES[f][int(mejor[f])] for f in FACTORES},
        "segundos_predichos": float(mejor["segundos_pred"]),
        "mejora_vs_peor_pct": float(1 - math.exp(mejor["log_pred"] - peor["log_pred"])),
        "mejora_vs_defecto_e3_pct": float(1 - math.exp(mejor["log_pred"] - defecto["log_pred"])),
        "peor": {f: NIVELES[f][int(peor[f])] for f in FACTORES},
        "corridas_confirmacion": int(len(conf)),
    }
    if len(conf):
        m = len(conf)
        se_pi = math.sqrt(se_media ** 2 + sigma2 / m)
        lo, hi = mejor["log_pred"] - t_crit * se_pi, mejor["log_pred"] + t_crit * se_pi
        media_obs = float(conf["log_segundos"].mean())
        confirmacion.update({
            "intervalo_prediccion_media_95_s": [math.exp(lo), math.exp(hi)],
            "segundos_observados_media": float(math.exp(media_obs)),
            "segundos_observados": [float(x) for x in conf["segundos"]],
            "dentro_del_intervalo": bool(lo <= media_obs <= hi),
            "errores_confirmacion": int(conf["error"].sum()),
        })

    resultado = {
        "corridas": {
            "factorial_2k": int(len(fac)), "dos_factores": int(len(dos)),
            "confirmacion": int(len(conf)), "errores_totales": int(corridas["error"].sum()),
            "errores_por_factor_C": {NIVELES["C"][k]: int(v) for k, v in
                                     fac.groupby("C")["error"].sum().items()},
        },
        "diseno": {
            "factores": {f: {"nombre": NOMBRES[f], "niveles": {str(k): v for k, v in NIVELES[f].items()}}
                         for f in FACTORES},
            "bloques": BLOQUES, "semilla": SEMILLA,
            "matriz_2k_completa": matriz_2k(4).to_dict(orient="records"),
            "matriz_2k_fraccionada": fraccion().to_dict(orient="records"),
            **alias(),
            "ahorro": {"tratamientos_completo": 16, "tratamientos_fraccion": 8,
                       "corridas_completo": 16 * BLOQUES, "corridas_fraccion": 8 * BLOQUES,
                       "ahorro_pct": 50.0},
        },
        "factorial_2x3": {
            "efectos_log": ef3.to_dict(orient="records"),
            "anova": _tabla(an3), "supuestos": sup3,
            "r2": float(m3.rsquared),
        },
        "factorial_2x4": {
            "efectos_log": ef4.to_dict(orient="records"),
            "anova": _tabla(an4), "supuestos": sup4, "r2": float(m4.rsquared),
            "efectos_memoria_mb": ef4_mem.drop(columns=["cambio_pct"]).to_dict(orient="records"),
        },
        "fraccion_vs_completo": comparacion,
        "dos_factores": {
            "anova": _tabla(an2), "supuestos": sup2, "r2": float(m2.rsquared),
            "medias_segundos": medias2.to_dict(orient="records"),
            "aceleracion_e3_vs_e2_por_tamano": aceleracion,
            "tukey": tk.astype({"meandiff": float, "p-adj": float, "lower": float, "upper": float,
                                "reject": bool}).to_dict(orient="records"),
        },
        "confirmacion": confirmacion,
    }
    return {
        "resultado": resultado, "fac": fac, "d3": d3, "dos": dos, "conf": conf,
        "d4": d4, "m3": m3, "m4": m4, "m2": m2, "ef3": ef3, "ef4": ef4, "grid": grid,
    }


def _t(q: float, gl: int) -> float:
    from scipy import stats
    return float(stats.t.ppf(q, gl))


def _tabla(df: pd.DataFrame) -> list[dict[str, Any]]:
    out = df.reset_index().rename(columns={"index": "fuente", "PR(>F)": "p"})
    return out.replace({np.nan: None}).to_dict(orient="records")


# --------------------------------------------------------------------------
# Figuras
# --------------------------------------------------------------------------

AZUL, NARANJA, GRIS = "#257de0", "#f47230", "#9c9c9c"


def _ejes(ax) -> None:
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color(GRIS)
    ax.tick_params(colors="#555555", labelsize=9)
    ax.grid(color="#e6e6e6", linewidth=0.8)
    ax.set_axisbelow(True)


def figuras(a: dict[str, Any], dir_fig: Path) -> list[str]:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from scipy import stats

    dir_fig.mkdir(parents=True, exist_ok=True)
    meta = {"Software": None, "Creation Time": None}
    escritas = []

    def guardar(fig, nombre):
        fig.savefig(dir_fig / nombre, dpi=150, bbox_inches="tight", metadata=meta)
        plt.close(fig)
        escritas.append(nombre)

    # Pareto de efectos (2⁴, escala log)
    ef = a["ef4"].iloc[::-1]
    fig, ax = plt.subplots(figsize=(7, 5.2))
    colores = [AZUL if p < 0.05 else "#c9d9ee" for p in ef["p"]]
    ax.barh(ef["termino"], ef["efecto"].abs(), color=colores, height=0.6)
    for y, (v, p) in enumerate(zip(ef["efecto"], ef["p"])):
        if p < 0.05:
            ax.text(abs(v), y, f"  {'−' if v < 0 else '+'}{abs(math.expm1(v)):.1%}",
                    va="center", fontsize=8, color="#333333")
    ax.set_xlabel("|efecto| sobre log(segundos)")
    ax.set_title("Pareto de efectos, 2⁴ completo (azul: p < 0.05)", loc="left", fontsize=11)
    _ejes(ax)
    guardar(fig, "pareto_efectos.png")

    # Gráficas de interacción (2⁴) para los pares con A
    fac = a["fac"]
    pares = [("A", "B"), ("A", "C"), ("A", "D"), ("B", "C"), ("B", "D"), ("C", "D")]
    fig, axs = plt.subplots(2, 3, figsize=(11, 6.4), sharey=True)
    for ax, (f1, f2) in zip(axs.flat, pares):
        medias = fac.groupby([f1, f2])["segundos"].mean().unstack()
        for nivel, color, marca in [(-1, AZUL, "o"), (1, NARANJA, "s")]:
            ax.plot([NIVELES[f1][-1], NIVELES[f1][1]], medias[nivel].to_numpy(), color=color,
                    marker=marca, linewidth=2, markersize=7, label=f"{f2} = {NIVELES[f2][nivel]}")
        ax.set_title(f"{f1} × {f2}", loc="left", fontsize=10)
        ax.set_xlabel(NOMBRES[f1], fontsize=8)
        ax.legend(fontsize=7, frameon=False)
        _ejes(ax)
    axs[0, 0].set_ylabel("segundos (media)")
    axs[1, 0].set_ylabel("segundos (media)")
    fig.suptitle("Gráficas de interacción (2⁴)", x=0.01, ha="left", fontsize=11)
    fig.tight_layout()
    guardar(fig, "interacciones.png")

    # Diagnóstico de residuos (2⁴)
    m4 = a["m4"]
    res, ajust = m4.resid, m4.fittedvalues
    fig, axs = plt.subplots(2, 2, figsize=(9.5, 7))
    axs[0, 0].scatter(ajust, res, s=18, color=AZUL)
    axs[0, 0].axhline(0, color=GRIS)
    axs[0, 0].set(xlabel="ajustados (log s)", ylabel="residuo", title="Residuos contra ajustados")
    (osm, osr), (pend, inter, _) = stats.probplot(res, dist="norm")
    axs[0, 1].scatter(osm, osr, s=18, color=AZUL)
    axs[0, 1].plot(osm, pend * np.asarray(osm) + inter, color=GRIS, linestyle="--")
    axs[0, 1].set(xlabel="cuantil normal", ylabel="residuo", title="Q-Q normal")
    orden = a["d4"].sort_values(["bloque", "orden"]).index
    axs[1, 0].plot(range(1, len(orden) + 1), res.loc[orden].to_numpy(), marker="o", markersize=4,
                   color=AZUL, linewidth=1)
    axs[1, 0].axhline(0, color=GRIS)
    for b in range(1, BLOQUES):
        axs[1, 0].axvline(16 * b + 0.5, color=GRIS, linestyle=":")
    axs[1, 0].set(xlabel="orden de corrida (bloques separados)", ylabel="residuo",
                  title="Residuos por orden de corrida")
    axs[1, 1].hist(res, bins=12, color=AZUL, edgecolor="white")
    axs[1, 1].set(xlabel="residuo", ylabel="frecuencia", title="Histograma de residuos")
    for ax in axs.flat:
        _ejes(ax)
        ax.title.set_fontsize(10)
        ax.title.set_ha("left")
    fig.tight_layout()
    guardar(fig, "residuos.png")

    # Dos factores: interacción versión × tamaño
    dos = a["dos"]
    fig, ax = plt.subplots(figsize=(6.4, 4.4))
    for version, color, marca in [("e2", AZUL, "o"), ("e3", NARANJA, "s")]:
        g = dos[dos["version"] == version].groupby("tamano")["segundos"]
        medias = g.mean().reindex(TAMANOS_DOS_FACTORES)
        de = g.std().reindex(TAMANOS_DOS_FACTORES)
        ax.errorbar(["3 600", "36 000", "216 000"], medias, yerr=de, color=color, marker=marca,
                    linewidth=2, markersize=7, capsize=3, label=version)
    ax.set_yscale("log")
    ax.set_xlabel("filas de entrada")
    ax.set_ylabel("segundos (media ± DE, escala log)")
    acel = a["resultado"]["dos_factores"]["aceleracion_e3_vs_e2_por_tamano"]
    ax.set_title(f"Versión × tamaño: e3 ahorra {acel['base']:.0%} con 3 600 filas "
                 f"y {acel['x60']:.0%} con 216 000", loc="left", fontsize=11)
    ax.legend(frameon=False)
    _ejes(ax)
    guardar(fig, "dos_factores.png")

    # Confirmación
    c = a["resultado"]["confirmacion"]
    if c.get("corridas_confirmacion"):
        grid = a["grid"].sort_values("segundos_pred")
        etiquetas = [f"{NIVELES['A'][r.A]}·CoW {NIVELES['C'][r.C][:3]}·gc {NIVELES['D'][r.D][:3]}"
                     for r in grid.itertuples()]
        fig, ax = plt.subplots(figsize=(7.2, 4.6))
        ax.barh(etiquetas[::-1], grid["segundos_pred"].to_numpy()[::-1], color="#c9d9ee", height=0.6,
                label="predicho por el modelo")
        lo, hi = c["intervalo_prediccion_media_95_s"]
        y = len(etiquetas) - 1
        ax.errorbar([c["segundos_observados_media"]], [y], xerr=[[c["segundos_observados_media"] - lo],
                    [hi - c["segundos_observados_media"]]], fmt="D", color=NARANJA, capsize=4,
                    markersize=8, label="confirmación: media observada e IP 95 %")
        ax.set_xlabel("segundos con 216 000 filas")
        ax.set_title("Combinaciones controlables y corrida de confirmación", loc="left", fontsize=11)
        ax.legend(fontsize=8, frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=2)
        _ejes(ax)
        guardar(fig, "confirmacion.png")

    # Memoria pico: Copy-on-Write por versión, con 216 000 filas
    x60 = fac[fac["B"] == 1]
    fig, ax = plt.subplots(figsize=(6.4, 4.4))
    for nivel, color, marca in [(-1, AZUL, "o"), (1, NARANJA, "s")]:
        g = x60[x60["C"] == nivel].groupby("A")["rss_pico_mb"]
        ax.errorbar(["e2", "e3"], g.mean().to_numpy(), yerr=g.std().to_numpy(), color=color,
                    marker=marca, linewidth=2, markersize=7, capsize=3,
                    label=f"Copy-on-Write {NIVELES['C'][nivel]}")
    ax.set_ylabel("memoria pico (MB, media ± DE)")
    ax.set_xlabel("versión del código")
    ax.set_title("Memoria con 216 000 filas: Copy-on-Write ahorra más en e3", loc="left", fontsize=11)
    ax.legend(frameon=False, fontsize=8)
    _ejes(ax)
    guardar(fig, "memoria.png")
    return escritas


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def _json(obj: Any) -> Any:
    if isinstance(obj, float):
        return None if math.isnan(obj) else round(obj, 6)
    if isinstance(obj, (np.floating,)):
        return _json(float(obj))
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, dict):
        return {str(k): _json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_json(v) for v in obj]
    return obj


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("correr")
    c.add_argument("--src-e2", type=Path, required=True, help="src/ de un worktree del tag e2")
    c.add_argument("--src-e3", type=Path, default=RAIZ / "src")
    c.add_argument("--confirmar", action="store_true",
                   help="corre sólo la confirmación del óptimo que predice resultados.json")
    sub.add_parser("analizar")
    args = ap.parse_args(argv)

    if args.cmd == "correr":
        if args.confirmar:
            r = json.loads((DIR_SALIDA / "resultados.json").read_text(encoding="utf-8"))
            correr(args.src_e2, args.src_e3, CORRIDAS, confirmacion=r["confirmacion"]["optimo"])
        else:
            correr(args.src_e2, args.src_e3, CORRIDAS)
        return 0

    a = analizar(pd.read_csv(CORRIDAS))
    r = a["resultado"]
    r["figuras"] = figuras(a, DIR_SALIDA / "figuras")
    (DIR_SALIDA / "resultados.json").write_text(
        json.dumps(_json(r), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Corridas: {r['corridas']}")
    print(a["ef4"][["termino", "efecto", "p", "cambio_pct"]].head(8).round(4).to_string(index=False))
    print("Óptimo:", r["confirmacion"]["optimo_niveles"],
          f"{r['confirmacion']['segundos_predichos']:.2f} s predichos")
    if r["confirmacion"].get("corridas_confirmacion"):
        print("Confirmación dentro del IP:", r["confirmacion"]["dentro_del_intervalo"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
