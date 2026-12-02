#!/usr/bin/env python3
"""E3: análisis multivariado del inventario por turno.

Pregunta (``docs/E0/propuesta.md`` §E3): ¿el riesgo se comporta distinto entre
familias de insumo, turnos y unidades?

Unidad de análisis: insumo × unidad × turno × semana ISO completa. Se agregan los
registros por turno de la capa Plata a semanas completas para reducir la
dependencia temporal entre filas; la semana además entra como bloque en el
MANOVA y como estrato en las permutaciones del PERMANOVA.

Métodos: normalidad multivariada (Mardia + Q-Q de Mahalanobis), Box's M, PCA
sobre variables estandarizadas, MANOVA (Pillai y Wilks), PERMANOVA como
respaldo sin supuesto de normalidad, LDA y k-means sobre el plano PC1–PC2.

Las salidas son deterministas (semilla fija, sin marcas de tiempo) y quedan en
``datos_oro/e3/`` (regenerables, no versionadas) y ``docs/E3/figuras/``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

RAIZ_REPO = Path(__file__).resolve().parents[2]
if str(RAIZ_REPO) not in sys.path:
    sys.path.insert(0, str(RAIZ_REPO))

VERSION = "e3-multivariado-v1"
SEMILLA = 42
N_PERMUTACIONES = 999

PLATA = Path("datos_plata/sintetico/inventario_turno_plata.csv")
DIR_ORO = Path("datos_oro/e3")
DIR_FIGURAS = Path("docs/E3/figuras")

LLAVES = ["insumo_id", "unidad_id", "turno", "anio", "semana"]
GRUPOS = ["familia", "turno", "unidad_id"]
VARIABLES = [
    "consumo_medio",
    "cv_consumo",
    "pacientes_medio",
    "carga_por_personal",
    "consumo_por_paciente",
    "cobertura_mediana_dias",
    "tasa_desabasto",
]
ETIQUETAS_VARIABLES = {
    "consumo_medio": "Consumo medio por turno",
    "cv_consumo": "Variabilidad del consumo (CV)",
    "pacientes_medio": "Pacientes por turno",
    "carga_por_personal": "Pacientes por persona de personal",
    "consumo_por_paciente": "Consumo por paciente",
    "cobertura_mediana_dias": "Días de cobertura (mediana)",
    "tasa_desabasto": "Tasa de desabasto",
}
NOMBRES_TURNO = {"M": "Matutino", "V": "Vespertino", "N": "Nocturno"}
NOMBRES_FAMILIA = {"medicamento": "Medicamento", "material_curacion": "Material de curación"}
DIAS_SEMANA_COMPLETA = 7

# Nombres de negocio de los componentes. Se decidieron leyendo las cargas de la
# corrida con semilla 42; ``variable_ancla`` es la variable de mayor carga
# absoluta y signo positivo. Si los datos cambian y el ancla deja de serlo, el
# script falla para que alguien vuelva a leer las cargas antes de publicar.
NOMBRES_COMPONENTES: dict[str, dict[str, str]] = {
    "PC1": {
        "nombre": "Consumo por paciente frente a afluencia",
        "variable_ancla": "consumo_por_paciente",
        "lectura": "Alto: pocos pacientes por turno y mucho consumo por paciente "
                   "(perfil nocturno). Bajo: turnos concurridos y con más carga por persona.",
    },
    "PC2": {
        "nombre": "Presión de desabasto",
        "variable_ancla": "tasa_desabasto",
        "lectura": "Alto: consumo errático, cobertura que se agota y turnos con desabasto. "
                   "Bajo: inventario estable con días de cobertura de sobra.",
    },
    "PC3": {
        "nombre": "Volumen del insumo",
        "variable_ancla": "consumo_medio",
        "lectura": "Alto: insumos de mucho movimiento (material de curación). "
                   "Bajo: insumos de rotación menor.",
    },
}

# Paleta categórica validada (dataviz, modo claro): turno M, V, N.
COLORES_TURNO = {"M": "#257de0", "V": "#f47230", "N": "#00b894"}
MARCADORES_TURNO = {"M": "o", "V": "s", "N": "^"}


class ErrorDatos(ValueError):
    """La entrada no cumple lo que el análisis necesita."""


# --------------------------------------------------------------------------
# Matriz multivariada
# --------------------------------------------------------------------------

def sha256_archivo(ruta: Path) -> str:
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def construir_matriz(plata: pd.DataFrame) -> pd.DataFrame:
    """Agrega Plata a insumo × unidad × turno × semana ISO completa."""
    requeridas = {
        "unidad_id", "fecha", "turno", "insumo_id", "familia", "consumo",
        "pacientes_atendidos", "personal_disponible", "dias_cobertura",
        "desabasto", "es_sintetico",
    }
    faltan = requeridas - set(plata.columns)
    if faltan:
        raise ErrorDatos(f"Faltan columnas en Plata: {sorted(faltan)}")

    d = plata.copy()
    d["fecha"] = pd.to_datetime(d["fecha"])
    iso = d["fecha"].dt.isocalendar()
    d["anio"] = iso["year"].astype(int)
    d["semana"] = iso["week"].astype(int)

    # Solo semanas completas: una semana parcial mezcla días distintos entre celdas.
    dias = d.groupby(["anio", "semana"])["fecha"].nunique()
    completas = dias[dias == DIAS_SEMANA_COMPLETA].index
    d = d.set_index(["anio", "semana"]).loc[completas].reset_index()
    if d.empty:
        raise ErrorDatos("No hay semanas ISO completas en la entrada")

    d["carga"] = d["pacientes_atendidos"] / d["personal_disponible"].where(
        d["personal_disponible"] > 0
    )

    if "insumo_nombre" not in d.columns:
        d["insumo_nombre"] = d["insumo_id"]
    g = d.groupby(LLAVES + ["familia", "insumo_nombre"], sort=True)
    m = g.agg(
        dias=("fecha", "nunique"),
        consumo_medio=("consumo", "mean"),
        consumo_sd=("consumo", "std"),
        consumo_total=("consumo", "sum"),
        pacientes_medio=("pacientes_atendidos", "mean"),
        pacientes_total=("pacientes_atendidos", "sum"),
        carga_por_personal=("carga", "mean"),
        cobertura_mediana_dias=("dias_cobertura", "median"),
        tasa_desabasto=("desabasto", "mean"),
        es_sintetico=("es_sintetico", "max"),
    ).reset_index()

    m["cv_consumo"] = np.where(
        m["consumo_medio"] > 0, m["consumo_sd"] / m["consumo_medio"], 0.0
    )
    m["consumo_por_paciente"] = m["consumo_total"] / m["pacientes_total"].where(
        m["pacientes_total"] > 0
    )
    m = m[LLAVES + ["familia", "insumo_nombre", "dias", "es_sintetico"] + VARIABLES]
    if m[VARIABLES].isna().any().any():
        nulos = m[VARIABLES].isna().sum()
        raise ErrorDatos(f"Variables con nulos tras agregar: {nulos[nulos > 0].to_dict()}")
    return m.sort_values(LLAVES).reset_index(drop=True)


def estandarizar(X: np.ndarray) -> np.ndarray:
    sd = X.std(axis=0, ddof=1)
    if np.any(sd == 0):
        raise ErrorDatos("Hay una variable constante; no se puede estandarizar")
    return (X - X.mean(axis=0)) / sd


# --------------------------------------------------------------------------
# Supuestos
# --------------------------------------------------------------------------

def mardia(X: np.ndarray) -> dict[str, float]:
    """Prueba de Mardia de asimetría y curtosis multivariadas."""
    X = np.asarray(X, dtype=float)
    n, p = X.shape
    Xc = X - X.mean(axis=0)
    S = Xc.T @ Xc / n
    D = Xc @ np.linalg.solve(S, Xc.T)
    b1 = float((D ** 3).sum() / n ** 2)
    b2 = float(np.mean(np.diag(D) ** 2))
    est_asim = n * b1 / 6
    gl = p * (p + 1) * (p + 2) / 6
    p_asim = float(stats.chi2.sf(est_asim, gl))
    z_curt = (b2 - p * (p + 2)) / np.sqrt(8 * p * (p + 2) / n)
    p_curt = float(2 * stats.norm.sf(abs(z_curt)))
    return {
        "n": int(n), "p": int(p),
        "asimetria_b1": b1, "asimetria_chi2": float(est_asim),
        "asimetria_gl": float(gl), "asimetria_p": p_asim,
        "curtosis_b2": b2, "curtosis_esperada": float(p * (p + 2)),
        "curtosis_z": float(z_curt), "curtosis_p": p_curt,
        "normal_multivariada": bool(p_asim >= 0.05 and p_curt >= 0.05),
    }


def qq_mahalanobis(X: np.ndarray) -> pd.DataFrame:
    """Distancias de Mahalanobis² ordenadas contra cuantiles χ²(p)."""
    X = np.asarray(X, dtype=float)
    n, p = X.shape
    Xc = X - X.mean(axis=0)
    S = np.cov(X, rowvar=False)
    d2 = np.einsum("ij,ij->i", Xc, np.linalg.solve(S, Xc.T).T)
    d2 = np.sort(d2)
    q = stats.chi2.ppf((np.arange(1, n + 1) - 0.5) / n, p)
    return pd.DataFrame({"cuantil_chi2": q, "distancia2": d2})


def box_m(X: np.ndarray, grupos: np.ndarray) -> dict[str, float]:
    """Prueba M de Box de homogeneidad de matrices de covarianza."""
    X = np.asarray(X, dtype=float)
    grupos = np.asarray(grupos)
    n, p = X.shape
    niveles = np.unique(grupos)
    g = len(niveles)
    covs, ns = [], []
    for nivel in niveles:
        Xi = X[grupos == nivel]
        Si = np.cov(Xi, rowvar=False) if len(Xi) > 1 else np.zeros((p, p))
        if len(Xi) <= p or np.linalg.matrix_rank(Si) < p:
            return {
                "grupos": int(g), "aplicable": False,
                "motivo": f"El grupo {nivel!r} ({len(Xi)} filas) tiene covarianza singular",
            }
        covs.append(Si)
        ns.append(len(Xi))
    ns = np.array(ns)
    Sp = sum((ni - 1) * Si for ni, Si in zip(ns, covs)) / (n - g)
    _, logdet_p = np.linalg.slogdet(Sp)
    M = (n - g) * logdet_p - sum(
        (ni - 1) * np.linalg.slogdet(Si)[1] for ni, Si in zip(ns, covs)
    )
    c = ((2 * p ** 2 + 3 * p - 1) / (6 * (p + 1) * (g - 1))) * (
        np.sum(1 / (ns - 1)) - 1 / (n - g)
    )
    chi2 = M * (1 - c)
    gl = p * (p + 1) * (g - 1) / 2
    pval = float(stats.chi2.sf(chi2, gl))
    return {
        "grupos": int(g), "aplicable": True, "M": float(M), "chi2": float(chi2), "gl": float(gl),
        "p": pval, "covarianzas_homogeneas": bool(pval >= 0.001),
    }


# --------------------------------------------------------------------------
# PCA
# --------------------------------------------------------------------------

def pca(X: np.ndarray, variables: list[str]) -> dict[str, Any]:
    """PCA sobre la matriz de correlaciones (variables estandarizadas).

    El signo de cada componente se fija para que su carga de mayor valor
    absoluto sea positiva; así la salida no depende del solver.
    """
    Z = estandarizar(np.asarray(X, dtype=float))
    n = Z.shape[0]
    _, s, Vt = np.linalg.svd(Z, full_matrices=False)
    V = Vt.T
    for j in range(V.shape[1]):
        i = int(np.argmax(np.abs(V[:, j])))
        if V[i, j] < 0:
            V[:, j] *= -1
    valores = s ** 2 / (n - 1)
    puntajes = Z @ V
    nombres = [f"PC{j + 1}" for j in range(V.shape[1])]
    cargas = pd.DataFrame(V, index=variables, columns=nombres)
    correl = pd.DataFrame(V * np.sqrt(valores), index=variables, columns=nombres)
    var = pd.DataFrame({
        "componente": nombres,
        "valor_propio": valores,
        "varianza_explicada": valores / valores.sum(),
        "varianza_acumulada": np.cumsum(valores) / valores.sum(),
    })
    return {
        "Z": Z, "puntajes": pd.DataFrame(puntajes, columns=nombres),
        "cargas": cargas, "correlaciones": correl, "varianza": var,
        "n_kaiser": int((valores > 1).sum()),
    }


def verificar_nombres(cargas: pd.DataFrame) -> dict[str, dict[str, str]]:
    """Comprueba que la variable ancla siga entre las dos de mayor carga y positiva."""
    for comp, info in NOMBRES_COMPONENTES.items():
        col = cargas[comp]
        top2 = list(col.abs().sort_values(ascending=False).index[:2])
        ancla = info["variable_ancla"]
        if ancla not in top2 or col[ancla] <= 0:
            raise ErrorDatos(
                f"{comp}: {ancla!r} ya no está entre las dos cargas mayores con signo "
                f"positivo (top 2: {top2}). Revisen las cargas y actualicen "
                "NOMBRES_COMPONENTES antes de publicar."
            )
    return NOMBRES_COMPONENTES


# --------------------------------------------------------------------------
# Pruebas de grupos
# --------------------------------------------------------------------------

def _formula(variables: list[str], derecha: str) -> str:
    return " + ".join(variables) + " ~ " + derecha


TERMINOS_MANOVA = {
    "familia": "C(familia)",
    "turno": "C(turno)",
    "unidad": "C(unidad_id)",
    "familia_x_turno": "C(familia):C(turno)",
    "semana_bloque": "C(semana)",
}


def manova(matriz: pd.DataFrame, variables: list[str]) -> dict[str, Any]:
    """MANOVA de efectos principales + familia×turno, con semana como bloque."""
    from statsmodels.multivariate.manova import MANOVA

    datos = matriz.copy()
    datos[variables] = estandarizar(datos[variables].to_numpy(float))
    derecha = " + ".join(TERMINOS_MANOVA.values())
    prueba = MANOVA.from_formula(_formula(variables, derecha), data=datos).mv_test()
    salida: dict[str, Any] = {"formula": _formula(variables, derecha), "efectos": {}}
    p = len(variables)
    for clave, termino in TERMINOS_MANOVA.items():
        tabla = prueba.results[termino]["stat"]
        fila_p = tabla.loc["Pillai's trace"]
        fila_w = tabla.loc["Wilks' lambda"]
        gl_h = float(fila_p["Num DF"]) / p
        s = min(p, gl_h)
        pillai = float(fila_p["Value"])
        salida["efectos"][clave] = {
            "pillai": pillai,
            "pillai_F": float(fila_p["F Value"]),
            "pillai_gl_num": float(fila_p["Num DF"]),
            "pillai_gl_den": float(fila_p["Den DF"]),
            "pillai_p": float(fila_p["Pr > F"]),
            "wilks": float(fila_w["Value"]),
            "wilks_F": float(fila_w["F Value"]),
            "wilks_p": float(fila_w["Pr > F"]),
            # Eta² parcial multivariado a partir de Pillai: V / s.
            "eta2_parcial": pillai / s,
        }
    return salida


def anovas_separados(matriz: pd.DataFrame, variables: list[str]) -> pd.DataFrame:
    """Un ANOVA por variable (mismo modelo), para contrastar con el MANOVA."""
    import statsmodels.formula.api as smf
    from statsmodels.stats.anova import anova_lm

    filas = []
    derecha = " + ".join(TERMINOS_MANOVA.values())
    for v in variables:
        modelo = smf.ols(f"{v} ~ {derecha}", data=matriz).fit()
        tabla = anova_lm(modelo, typ=2)
        for clave, termino in TERMINOS_MANOVA.items():
            if clave == "semana_bloque":
                continue
            filas.append({
                "variable": v, "efecto": clave,
                "F": float(tabla.loc[termino, "F"]),
                "p": float(tabla.loc[termino, "PR(>F)"]),
            })
    df = pd.DataFrame(filas)
    df["p_bonferroni"] = np.minimum(df["p"] * len(df), 1.0)
    return df


def _pseudo_f(Z: np.ndarray, etiquetas: np.ndarray) -> float:
    """Pseudo-F de PERMANOVA con distancia euclidiana (equivale a SS en Z)."""
    n = len(Z)
    niveles, inv = np.unique(etiquetas, return_inverse=True)
    g = len(niveles)
    sst = float(((Z - Z.mean(axis=0)) ** 2).sum())
    ssw = 0.0
    for k in range(g):
        Zk = Z[inv == k]
        ssw += float(((Zk - Zk.mean(axis=0)) ** 2).sum())
    ssa = sst - ssw
    return (ssa / (g - 1)) / (ssw / (n - g))


def _permutar(etiquetas: np.ndarray, estratos: np.ndarray | None,
              rng: np.random.Generator) -> np.ndarray:
    if estratos is None:
        return rng.permutation(etiquetas)
    out = etiquetas.copy()
    for e in np.unique(estratos):
        idx = np.flatnonzero(estratos == e)
        out[idx] = etiquetas[rng.permutation(idx)]
    return out


def permanova(Z: np.ndarray, etiquetas, estratos=None,
              n_perm: int = N_PERMUTACIONES, semilla: int = SEMILLA) -> dict[str, float]:
    """PERMANOVA de un factor; permutaciones restringidas dentro de estratos."""
    Z = np.asarray(Z, dtype=float)
    etiquetas = np.asarray(etiquetas)
    estratos = None if estratos is None else np.asarray(estratos)
    rng = np.random.default_rng(semilla)
    f_obs = _pseudo_f(Z, etiquetas)
    mayores = sum(
        _pseudo_f(Z, _permutar(etiquetas, estratos, rng)) >= f_obs
        for _ in range(n_perm)
    )
    sst = float(((Z - Z.mean(axis=0)) ** 2).sum())
    g = len(np.unique(etiquetas))
    n = len(Z)
    r2 = f_obs * (g - 1) / (f_obs * (g - 1) + (n - g))
    return {
        "pseudo_F": float(f_obs), "R2": float(r2),
        "p": float((mayores + 1) / (n_perm + 1)),
        "permutaciones": int(n_perm), "ss_total": sst,
    }


def lda(Z: np.ndarray, etiquetas, variables: list[str],
        semilla: int = SEMILLA) -> dict[str, Any]:
    """LDA: exactitud con validación cruzada y variables que más separan."""
    from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
    from sklearn.model_selection import StratifiedKFold, cross_val_score

    etiquetas = np.asarray(etiquetas)
    modelo = LinearDiscriminantAnalysis()
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=semilla)
    exactitud = cross_val_score(modelo, Z, etiquetas, cv=cv)
    modelo.fit(Z, etiquetas)
    niveles, conteos = np.unique(etiquetas, return_counts=True)
    coef = pd.Series(modelo.scalings_[:, 0], index=variables)
    if coef.loc[coef.abs().idxmax()] < 0:
        coef = -coef
    return {
        "clases": [str(x) for x in niveles],
        "exactitud_cv_media": float(exactitud.mean()),
        "exactitud_cv_sd": float(exactitud.std(ddof=1)),
        "exactitud_azar": float(conteos.max() / conteos.sum()),
        "varianza_entre_grupos_LD": [float(x) for x in modelo.explained_variance_ratio_],
        "coeficientes_LD1": {k: float(v) for k, v in coef.items()},
        "orden_variables_LD1": list(coef.abs().sort_values(ascending=False).index),
        "_modelo": modelo,
    }


def clusters(puntajes: np.ndarray, k_min: int = 2, k_max: int = 5,
             semilla: int = SEMILLA) -> dict[str, Any]:
    """k-means sobre PC1–PC2; k elegido por silueta."""
    from sklearn.cluster import KMeans
    from sklearn.metrics import silhouette_score

    P = np.asarray(puntajes, dtype=float)
    siluetas = {}
    modelos = {}
    for k in range(k_min, k_max + 1):
        km = KMeans(n_clusters=k, n_init=20, random_state=semilla).fit(P)
        siluetas[k] = float(silhouette_score(P, km.labels_))
        modelos[k] = km
    mejor = max(siluetas, key=lambda k: (round(siluetas[k], 6), -k))
    km = modelos[mejor]
    # Renumera los clusters por PC1 creciente para que la etiqueta sea estable.
    orden = np.argsort(km.cluster_centers_[:, 0])
    remapa = {int(viejo): nuevo + 1 for nuevo, viejo in enumerate(orden)}
    etiquetas = np.array([remapa[int(x)] for x in km.labels_])
    centros = km.cluster_centers_[orden]
    return {
        "k": int(mejor), "siluetas": {str(k): v for k, v in siluetas.items()},
        "etiquetas": etiquetas,
        "centros": [[float(a), float(b)] for a, b in centros],
    }


# --------------------------------------------------------------------------
# Figuras
# --------------------------------------------------------------------------

def _estilo_ejes(ax) -> None:
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color("#9c9c9c")
    ax.tick_params(colors="#555555", labelsize=9)
    ax.grid(color="#e6e6e6", linewidth=0.8)
    ax.set_axisbelow(True)


def _dispersion_por_grupo(ax, x, y, turnos, familias) -> None:
    for t in ["M", "V", "N"]:
        for fam, relleno in [("medicamento", True), ("material_curacion", False)]:
            sel = (turnos == t) & (familias == fam)
            if not sel.any():
                continue
            color = COLORES_TURNO[t]
            ax.scatter(
                x[sel], y[sel], s=34, marker=MARCADORES_TURNO[t],
                facecolors=color if relleno else "white", edgecolors=color,
                linewidths=1.4, alpha=0.85,
                label=f"{NOMBRES_TURNO[t]} · {NOMBRES_FAMILIA[fam]}",
            )


def guardar_figuras(dir_fig: Path, matriz: pd.DataFrame, res_pca: dict,
                    nombres: dict, qq: pd.DataFrame, res_lda: dict,
                    res_clusters: dict) -> list[str]:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({"font.size": 10, "svg.hashsalt": "e3", "path.simplify": True})
    dir_fig.mkdir(parents=True, exist_ok=True)
    meta = {"Software": None, "Creation Time": None}
    escritas = []

    def nombre_eje(comp: str) -> str:
        var = res_pca["varianza"].set_index("componente").loc[comp, "varianza_explicada"]
        etiqueta = nombres.get(comp, {}).get("nombre")
        base = f"{comp} ({var:.0%})"
        return f"{base}: {etiqueta}" if etiqueta else base

    def guardar(fig, archivo: str) -> None:
        ruta = dir_fig / archivo
        fig.savefig(ruta, dpi=150, bbox_inches="tight", metadata=meta)
        plt.close(fig)
        escritas.append(str(ruta))

    turnos = matriz["turno"].to_numpy()
    familias = matriz["familia"].to_numpy()
    P = res_pca["puntajes"]

    # 1. Gráfica de sedimentación
    var = res_pca["varianza"]
    fig, ax = plt.subplots(figsize=(6.4, 3.8))
    x = np.arange(1, len(var) + 1)
    ax.bar(x, var["valor_propio"], color="#257de0", width=0.6)
    ax.plot(x, var["valor_propio"], color="#1757ac", linewidth=2, marker="o", markersize=6)
    ax.axhline(1, color="#9c9c9c", linestyle="--", linewidth=1)
    ax.text(len(var) + 0.4, 1.03, "Kaiser (λ = 1)", color="#555555", fontsize=8, ha="right")
    for xi, (lam, acum) in enumerate(zip(var["valor_propio"], var["varianza_acumulada"]), 1):
        if xi <= 3:
            ax.text(xi, lam + 0.06, f"{acum:.0%} acum.", ha="center", fontsize=8, color="#333333")
    ax.set_ylim(0, float(var["valor_propio"].max()) * 1.18)
    ax.set_xticks(x, var["componente"])
    ax.set_ylabel("Valor propio")
    ax.set_title("Gráfica de sedimentación", loc="left", fontsize=11)
    _estilo_ejes(ax)
    guardar(fig, "scree.png")

    # 2. Q-Q de Mahalanobis
    fig, ax = plt.subplots(figsize=(5.2, 5.0))
    ax.scatter(qq["cuantil_chi2"], qq["distancia2"], s=14, color="#257de0", alpha=0.7)
    lim = [0, float(max(qq["cuantil_chi2"].max(), qq["distancia2"].max())) * 1.03]
    lim = [0, float(qq["cuantil_chi2"].max()) * 1.1]
    ax.plot(lim, lim, color="#555555", linewidth=1.2, linestyle="--", label="Referencia χ²")
    ax.set_xlim(lim)
    ax.legend(frameon=False, fontsize=8, loc="upper left")
    ax.set_xlabel(f"Cuantil χ²({len(VARIABLES)})")
    ax.set_ylabel("Distancia de Mahalanobis²")
    ax.set_title("Q-Q de Mahalanobis (normalidad multivariada)", loc="left", fontsize=11)
    _estilo_ejes(ax)
    guardar(fig, "qq_mahalanobis.png")

    # 3. Biplot
    fig, ax = plt.subplots(figsize=(8.4, 6.4))
    _dispersion_por_grupo(ax, P["PC1"].to_numpy(), P["PC2"].to_numpy(), turnos, familias)
    for col in ax.collections:
        col.set_alpha(0.35)
    corr = res_pca["correlaciones"]
    escala = 0.85 * min(np.abs(P["PC1"]).max(), np.abs(P["PC2"]).max())
    puntas = {v: (corr.loc[v, "PC1"] * escala, corr.loc[v, "PC2"] * escala) for v in corr.index}
    for dx, dy in puntas.values():
        ax.annotate("", xy=(dx, dy), xytext=(0, 0),
                    arrowprops={"arrowstyle": "-|>", "color": "#222222", "lw": 1.6})
    # Flechas casi superpuestas comparten una sola etiqueta (una por línea).
    grupos_etq: list[list[str]] = []
    for v, (dx, dy) in puntas.items():
        for grupo in grupos_etq:
            gx, gy = puntas[grupo[0]]
            if np.hypot(dx - gx, dy - gy) < 0.15 * escala:
                grupo.append(v)
                break
        else:
            grupos_etq.append([v])
    for grupo in grupos_etq:
        dx = float(np.mean([puntas[v][0] for v in grupo]))
        dy = float(np.mean([puntas[v][1] for v in grupo]))
        ax.text(dx * 1.1, dy * 1.1, "\n".join(ETIQUETAS_VARIABLES[v] for v in grupo),
                fontsize=8.5, color="#111111", ha="left" if dx >= 0 else "right",
                va="bottom" if dy >= 0 else "top",
                bbox={"boxstyle": "round,pad=0.25", "fc": "white", "ec": "#cccccc", "alpha": 0.95})
    ax.axhline(0, color="#bbbbbb", linewidth=0.8)
    ax.axvline(0, color="#bbbbbb", linewidth=0.8)
    ax.set_xlabel(nombre_eje("PC1"))
    ax.set_ylabel(nombre_eje("PC2"))
    ax.set_title("Biplot: unidades de análisis y cargas de las variables", loc="left", fontsize=11)
    ax.legend(fontsize=7.5, frameon=False, loc="upper left", bbox_to_anchor=(1.0, 1.0),
              title="Turno · familia\n(relleno = medicamento)", title_fontsize=8)
    _estilo_ejes(ax)
    guardar(fig, "biplot.png")

    # 4. Mapa PC1–PC2 con perfiles (clusters)
    fig, ax = plt.subplots(figsize=(7.6, 6.2))
    _dispersion_por_grupo(ax, P["PC1"].to_numpy(), P["PC2"].to_numpy(), turnos, familias)
    for i, (cx, cy) in enumerate(res_clusters["centros"], 1):
        ax.scatter([cx], [cy], s=160, marker="X", color="#222222", edgecolors="white",
                   linewidths=1.5, zorder=5)
        ax.text(cx, cy + 0.25, f"Perfil {i} · {res_clusters['nombres'][i - 1]}",
                fontsize=9, fontweight="bold",
                ha="center", va="bottom", color="#222222",
                bbox={"boxstyle": "round,pad=0.2", "fc": "white", "ec": "#bbbbbb"})
    ax.axhline(0, color="#bbbbbb", linewidth=0.8)
    ax.axvline(0, color="#bbbbbb", linewidth=0.8)
    ax.set_xlabel(nombre_eje("PC1"))
    ax.set_ylabel(nombre_eje("PC2"))
    ax.set_title("Mapa de riesgo operativo (PC1–PC2) · datos sintéticos", loc="left", fontsize=11)
    ax.legend(fontsize=7.5, frameon=False, loc="upper left", bbox_to_anchor=(1.0, 1.0),
              title="Turno · familia\n(relleno = medicamento)", title_fontsize=8)
    _estilo_ejes(ax)
    guardar(fig, "mapa_pca.png")

    # 5. LDA por turno
    modelo = res_lda["_modelo"]
    L = modelo.transform(res_pca["Z"])
    fig, ax = plt.subplots(figsize=(6.8, 5.0))
    for t in ["M", "V", "N"]:
        sel = turnos == t
        y = L[sel, 1] if L.shape[1] > 1 else np.zeros(sel.sum())
        ax.scatter(L[sel, 0], y, s=26, marker=MARCADORES_TURNO[t], color=COLORES_TURNO[t],
                   alpha=0.8, label=NOMBRES_TURNO[t])
    ax.set_xlabel("LD1")
    ax.set_ylabel("LD2")
    ax.set_title(
        f"Análisis discriminante por turno · exactitud CV {res_lda['exactitud_cv_media']:.0%}",
        loc="left", fontsize=11)
    ax.legend(frameon=False, fontsize=8)
    _estilo_ejes(ax)
    guardar(fig, "lda_turno.png")
    return escritas


# --------------------------------------------------------------------------
# Textos para el cliente
# --------------------------------------------------------------------------

def frases_cliente(res: dict[str, Any]) -> list[str]:
    var = res["pca"]["varianza"]
    acum2 = var[1]["varianza_acumulada"]
    ef = res["manova"]["efectos"]
    orden = sorted(
        ["turno", "familia", "unidad"], key=lambda k: ef[k]["eta2_parcial"], reverse=True
    )
    nombres_ef = {"turno": "el turno", "familia": "la familia de insumo", "unidad": "la unidad"}
    frases = [
        f"Dos ejes resumen el {acum2:.0%} de la información de las siete variables "
        "operativas; el mapa muestra cada insumo, turno y semana sobre esos dos ejes.",
        f"Lo que más separa los perfiles es {nombres_ef[orden[0]]} "
        f"(explica cerca del {ef[orden[0]]['eta2_parcial']:.0%} de la variación "
        "multivariada una vez descontada la semana).",
    ]
    for k in orden[1:]:
        e = ef[k]
        if e["pillai_p"] < 0.05:
            frases.append(
                f"{nombres_ef[k].capitalize()} también cambia el perfil, con un efecto menor "
                f"(cerca del {e['eta2_parcial']:.0%})."
            )
        else:
            frases.append(
                f"No encontramos evidencia de que {nombres_ef[k]} cambie el perfil "
                f"(p = {e['pillai_p']:.2f})."
            )
    cl = res["clusters"]
    if cl["k"] >= 2:
        medias = cl["medias_variables"]
        riesgo = max(medias, key=lambda c: medias[c]["tasa_desabasto"])
        perfil = next(p for p in cl["perfiles"] if str(p["cluster"]) == riesgo)
        por_turno = cl["composicion"]["turno"][riesgo]
        frases.append(
            f"El mapa separa un perfil de crisis: {perfil['insumo_unidad_semanas']} semanas en que "
            f"un insumo se quedó casi sin cobertura en una unidad ({perfil['n']} de "
            f"{res['matriz']['filas']} puntos del mapa), con "
            f"{medias[riesgo]['tasa_desabasto']:.0%} "
            "de los turnos con desabasto. Aparece igual en mañana, tarde y noche "
            f"({por_turno.get('M', 0)}/{por_turno.get('V', 0)}/{por_turno.get('N', 0)}): "
            "el desabasto es un evento del insumo en la semana, no de un turno."
        )
    frases.append(
        "Importante: estos resultados salen de datos sintéticos que imitan la operación de "
        "una clínica. Prueban que el método funciona; no describen todavía una clínica real."
    )
    return frases


# --------------------------------------------------------------------------
# Escritura
# --------------------------------------------------------------------------

def _escribir_atomico(ruta: Path, contenido: str) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=ruta.parent, prefix=f".{ruta.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            f.write(contenido)
        os.replace(tmp, ruta)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def _csv(df: pd.DataFrame) -> str:
    return df.to_csv(index=False, float_format="%.6f", lineterminator="\n")


def _limpio(obj: Any) -> Any:
    """Redondea floats para un JSON estable entre plataformas."""
    if isinstance(obj, float):
        return round(obj, 6)
    if isinstance(obj, dict):
        return {k: _limpio(v) for k, v in obj.items() if not str(k).startswith("_")}
    if isinstance(obj, list):
        return [_limpio(v) for v in obj]
    return obj


def analizar(matriz: pd.DataFrame) -> dict[str, Any]:
    """Corre todo el análisis sobre la matriz agregada. Sin efectos de disco."""
    X = matriz[VARIABLES].to_numpy(float)
    res_pca = pca(X, VARIABLES)
    nombres = verificar_nombres(res_pca["cargas"])
    Z = res_pca["Z"]
    estratos = matriz["semana"].to_numpy()

    res_perm = {
        "familia": permanova(Z, matriz["familia"], estratos),
        "turno": permanova(Z, matriz["turno"], estratos),
        "unidad": permanova(Z, matriz["unidad_id"], estratos),
    }
    res_lda = lda(Z, matriz["turno"], VARIABLES)
    res_cl = clusters(res_pca["puntajes"][["PC1", "PC2"]].to_numpy())
    puntajes = pd.concat(
        [matriz[LLAVES + ["familia", "insumo_nombre"]].reset_index(drop=True),
         res_pca["puntajes"]], axis=1
    )
    puntajes["cluster"] = res_cl["etiquetas"]
    perfiles = (
        puntajes.groupby("cluster")
        .agg(n=("PC1", "size"), PC1_media=("PC1", "mean"), PC2_media=("PC2", "mean"))
        .reset_index()
    )
    eventos = (
        puntajes.drop_duplicates(["cluster", "insumo_id", "unidad_id", "anio", "semana"])
        .groupby("cluster").size()
    )
    perfiles["insumo_unidad_semanas"] = perfiles["cluster"].map(eventos).astype(int)
    medias = (
        pd.concat([puntajes[["cluster"]], matriz[VARIABLES]], axis=1)
        .groupby("cluster")[VARIABLES].mean()
    )
    composicion = {}
    for col in ["turno", "familia", "unidad_id", "insumo_id"]:
        tab = pd.crosstab(puntajes["cluster"], puntajes[col])
        composicion[col] = {
            str(c): {str(k): int(v) for k, v in fila.items()} for c, fila in tab.iterrows()
        }

    riesgo = int(medias["tasa_desabasto"].idxmax())
    res_cl["nombres"] = [
        "crisis de desabasto" if c == riesgo else "operación habitual"
        for c in sorted(medias.index)
    ]
    perfiles["nombre"] = res_cl["nombres"]
    puntajes["perfil"] = puntajes["cluster"].map(lambda c: res_cl["nombres"][c - 1])
    anovas = anovas_separados(matriz, VARIABLES)
    resultado = {
        "matriz": {
            "filas": int(len(matriz)), "variables": VARIABLES,
            "etiquetas_variables": ETIQUETAS_VARIABLES,
            "unidad_analisis": "insumo × unidad × turno × semana ISO completa",
            "semanas": sorted(int(s) for s in matriz["semana"].unique()),
            "correlaciones": matriz[VARIABLES].corr().round(6).to_dict(),
            "covarianzas": matriz[VARIABLES].cov().round(6).to_dict(),
        },
        "normalidad": {
            "mardia": mardia(X),
            "box_m_turno": box_m(X, matriz["turno"].to_numpy()),
        },
        "pca": {
            "estandarizado": True,
            "n_kaiser": res_pca["n_kaiser"],
            "varianza": res_pca["varianza"].to_dict(orient="records"),
            "cargas": res_pca["cargas"].round(6).to_dict(),
            "nombres_componentes": nombres,
        },
        "manova": manova(matriz, VARIABLES),
        "anovas_separados": {
            "pruebas": int(len(anovas)),
            "significativas_sin_corregir": int((anovas["p"] < 0.05).sum()),
            "significativas_bonferroni": int((anovas["p_bonferroni"] < 0.05).sum()),
            "detalle": anovas.to_dict(orient="records"),
        },
        "permanova": res_perm,
        "lda_turno": res_lda,
        "clusters": {
            "metodo": "k-means sobre PC1–PC2, k por silueta",
            "k": res_cl["k"], "siluetas": res_cl["siluetas"],
            "perfiles": perfiles.to_dict(orient="records"),
            "medias_variables": {str(k): v for k, v in medias.round(6).to_dict(orient="index").items()},
            "composicion": composicion,
        },
    }
    resultado["frases_cliente"] = frases_cliente(resultado)
    return {
        "resultado": resultado, "pca": res_pca, "puntajes": puntajes,
        "lda": res_lda, "clusters": res_cl, "qq": qq_mahalanobis(X), "nombres": nombres,
    }


def ejecutar(entrada: Path, dir_oro: Path, dir_fig: Path | None) -> dict[str, Any]:
    if not entrada.exists():
        raise ErrorDatos(
            f"No existe {entrada}. Regenérenla con:\n"
            "  python src/generar_sintetico.py --seed 42\n"
            "  python src/preprocesar_inventario.py --input datos_crudos/inventario_turno_sintetico.csv"
        )
    plata = pd.read_csv(entrada)
    if not (plata["es_sintetico"] == 1).all():
        raise ErrorDatos(
            "E3 solo se publica sobre el inventario sintético; la entrada mezcla filas reales."
        )
    matriz = construir_matriz(plata)
    a = analizar(matriz)

    res_pca = a["pca"]
    cargas = res_pca["cargas"].reset_index().rename(columns={"index": "variable"})
    cargas.insert(1, "etiqueta", cargas["variable"].map(ETIQUETAS_VARIABLES))
    correl = res_pca["correlaciones"].reset_index().rename(columns={"index": "variable"})
    correl = correl.melt(id_vars="variable", var_name="componente", value_name="correlacion")
    cargas_largo = cargas.melt(id_vars=["variable", "etiqueta"], var_name="componente",
                               value_name="carga").merge(correl, on=["variable", "componente"])
    varianza = res_pca["varianza"].copy()
    varianza["nombre"] = varianza["componente"].map(
        lambda c: a["nombres"].get(c, {}).get("nombre", ""))

    salidas = {
        "matriz_multivariada.csv": _csv(matriz),
        "pca_puntajes.csv": _csv(a["puntajes"]),
        "pca_cargas.csv": _csv(cargas_largo),
        "pca_varianza.csv": _csv(varianza),
    }
    for nombre, contenido in salidas.items():
        _escribir_atomico(dir_oro / nombre, contenido)

    figuras = []
    if dir_fig is not None:
        figuras = guardar_figuras(dir_fig, matriz, res_pca, a["nombres"], a["qq"],
                                  a["lda"], a["clusters"])

    reporte = {
        "version": VERSION,
        "semilla": SEMILLA,
        "es_sintetico": True,
        "entrada": {"ruta": str(entrada.as_posix()) if not entrada.is_absolute()
                    else entrada.name, "sha256": sha256_archivo(entrada)},
        "salidas": sorted(salidas) + ["resultados_e3.json"],
        "figuras": [Path(f).name for f in figuras],
        **a["resultado"],
    }
    reporte = _limpio(reporte)
    _escribir_atomico(
        dir_oro / "resultados_e3.json",
        json.dumps(reporte, ensure_ascii=False, indent=2, sort_keys=False) + "\n",
    )
    return reporte


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--input", type=Path, default=PLATA)
    ap.add_argument("--salida", type=Path, default=DIR_ORO)
    ap.add_argument("--figuras", type=Path, default=DIR_FIGURAS)
    ap.add_argument("--sin-figuras", action="store_true")
    args = ap.parse_args(argv)

    os.chdir(RAIZ_REPO)
    try:
        r = ejecutar(args.input, args.salida, None if args.sin_figuras else args.figuras)
    except ErrorDatos as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1

    var = r["pca"]["varianza"]
    print(f"Matriz: {r['matriz']['filas']} filas × {len(VARIABLES)} variables")
    m = r["normalidad"]["mardia"]
    print(f"Mardia: asimetría p={m['asimetria_p']:.3g} · curtosis p={m['curtosis_p']:.3g}"
          f" → normal={m['normal_multivariada']}")
    print(f"PCA: PC1 {var[0]['varianza_explicada']:.1%} · PC2 {var[1]['varianza_explicada']:.1%}"
          f" · acumulada {var[1]['varianza_acumulada']:.1%} · Kaiser={r['pca']['n_kaiser']}")
    for k, e in r["manova"]["efectos"].items():
        print(f"MANOVA {k:16s} Pillai={e['pillai']:.3f} p={e['pillai_p']:.3g}"
              f" Wilks={e['wilks']:.3f} η²p={e['eta2_parcial']:.3f}")
    for k, e in r["permanova"].items():
        print(f"PERMANOVA {k:8s} F={e['pseudo_F']:.2f} R²={e['R2']:.3f} p={e['p']:.3f}")
    print(f"LDA turno: exactitud CV {r['lda_turno']['exactitud_cv_media']:.1%}"
          f" (azar {r['lda_turno']['exactitud_azar']:.1%})")
    print(f"Clusters: k={r['clusters']['k']}")
    print(f"Salidas en {args.salida}/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
