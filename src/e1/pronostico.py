#!/usr/bin/env python3
"""E1 · Pronóstico de la existencia diaria de un insumo crítico (series de tiempo).

Pregunta: ¿cuánto inventario habrá en los próximos 14 días y cuándo baja del
nivel de seguridad?

Serie: existencia al cierre del día (``existencia_final`` del turno nocturno)
de un insumo en una unidad, desde la Plata sintética. El insumo se elige con
una regla fija: el de la unidad con más turnos en desabasto.

Pasos: caracterización, descomposición (aditiva contra multiplicativa, STL),
estacionariedad (ADF), ACF/PACF, correlación cruzada con el consumo, cuatro
modelos (SES, Holt, Holt-Winters y SARIMA), selección por RMSE en 14 días de
prueba, residuos del ganador (Ljung-Box, ARCH) y pronóstico con intervalo al 95 %.

Salidas deterministas: ``datos_oro/e1/pronostico.csv`` (para el tablero),
``docs/E1/pronostico/resultados.json`` y figuras en ``docs/E1/pronostico/figuras/``.
"""

from __future__ import annotations

import argparse
import itertools
import json
import math
import os
import sys
import warnings
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[2]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

VERSION = "e1-pronostico-v1"
PLATA = Path("datos_plata/sintetico/inventario_turno_plata.csv")
DIR_DOCS = Path("docs/E1/pronostico")
ORO = Path("datos_oro/e1/pronostico.csv")
PERIODO = 7
DIAS_PRUEBA = 14
HORIZONTE = 14
ALFA = 0.05
REZAGOS = 28


class ErrorSerie(ValueError):
    """La entrada no permite construir la serie."""


# --------------------------------------------------------------------------
# Serie
# --------------------------------------------------------------------------

def elegir_insumo(plata: pd.DataFrame, unidad: str) -> str:
    """Insumo de la unidad con más turnos en desabasto (empate: el id menor)."""
    u = plata[plata["unidad_id"] == unidad]
    if u.empty:
        raise ErrorSerie(f"No hay filas de la unidad {unidad}")
    conteo = u.groupby("insumo_id")["desabasto"].sum()
    return str(conteo[conteo == conteo.max()].index.min())


def construir_serie(plata: pd.DataFrame, insumo: str | None = None, unidad: str = "U01") -> pd.DataFrame:
    """Serie diaria: existencia al cierre, consumo, pacientes, entradas y semanas sin surtido."""
    if not (plata["es_sintetico"] == 1).all():
        raise ErrorSerie("El pronóstico de E1 solo se publica sobre el inventario sintético")
    insumo = insumo or elegir_insumo(plata, unidad)
    d = plata[(plata["unidad_id"] == unidad) & (plata["insumo_id"] == insumo)].copy()
    d["fecha"] = pd.to_datetime(d["fecha"])
    cierre = d[d["turno"] == "N"].set_index("fecha")["existencia_final"]
    dia = d.groupby("fecha").agg(
        consumo=("consumo", "sum"), pacientes=("pacientes_atendidos", "sum"),
        entradas=("entradas", "sum"), desabasto_turnos=("desabasto", "sum"),
    )
    s = pd.concat([cierre.rename("existencia"), dia], axis=1).sort_index()
    s = s.asfreq("D")
    if s["existencia"].isna().any():
        raise ErrorSerie(f"Faltan {int(s['existencia'].isna().sum())} días en la serie")
    # Un lunes sin entradas es una semana sin surtido (falla del pedido).
    lunes = s.index.weekday == 0
    s["semana_sin_surtido"] = 0
    for f in s.index[lunes & (s["entradas"] == 0).to_numpy()]:
        s.loc[f: f + pd.Timedelta(days=6), "semana_sin_surtido"] = 1
    s.attrs.update({"insumo_id": insumo, "unidad_id": unidad,
                    "insumo_nombre": str(d["insumo_nombre"].iloc[0])})
    return s


# --------------------------------------------------------------------------
# Métricas
# --------------------------------------------------------------------------

def metricas(real, pred, entrenamiento=None, periodo: int = PERIODO) -> dict[str, Any]:
    """MAE, RMSE, MAPE (sin los días con valor real 0) y MASE contra el ingenuo estacional."""
    real = np.asarray(real, float)
    pred = np.asarray(pred, float)
    err = real - pred
    no_cero = real != 0
    salida = {
        "MAE": float(np.mean(np.abs(err))),
        "RMSE": float(np.sqrt(np.mean(err ** 2))),
        "MAPE": float(np.mean(np.abs(err[no_cero] / real[no_cero]))) if no_cero.any() else None,
        "dias_excluidos_mape": int((~no_cero).sum()),
    }
    if entrenamiento is not None:
        e = np.asarray(entrenamiento, float)
        escala = np.mean(np.abs(e[periodo:] - e[:-periodo]))
        salida["MASE"] = float(salida["MAE"] / escala) if escala > 0 else None
    return salida


# --------------------------------------------------------------------------
# Diagnóstico
# --------------------------------------------------------------------------

def descomposicion(y: pd.Series) -> dict[str, Any]:
    from statsmodels.tsa.seasonal import STL

    semanas = y.groupby(np.arange(len(y)) // PERIODO)
    nivel, rango = semanas.mean(), semanas.max() - semanas.min()
    corr = float(np.corrcoef(nivel, rango)[0, 1])
    stl = STL(y, period=PERIODO, robust=True).fit()
    var_res = float(np.var(stl.resid))
    fuerza_est = max(0.0, 1 - var_res / float(np.var(stl.seasonal + stl.resid)))
    fuerza_tend = max(0.0, 1 - var_res / float(np.var(stl.trend + stl.resid)))
    patron = pd.Series(stl.seasonal.to_numpy(), index=y.index).groupby(y.index.day_name()).mean()
    return {
        "ceros": int((y == 0).sum()),
        "multiplicativa_posible": bool((y > 0).all()),
        "corr_nivel_amplitud_semanal": corr,
        "modelo_elegido": "aditivo",
        "fuerza_estacional_stl": fuerza_est,
        "fuerza_tendencia_stl": fuerza_tend,
        "patron_semanal_medio": {k: float(v) for k, v in patron.items()},
        "_stl": stl,
    }


def adf(y: pd.Series) -> dict[str, Any]:
    from statsmodels.tsa.stattools import adfuller

    def prueba(x):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", FutureWarning)
            r = adfuller(x.dropna(), autolag="AIC")
        return {"estadistico": float(r[0]), "p": float(r[1]), "rezagos": int(r[2]),
                "estacionaria": bool(r[1] < 0.05)}

    out = {
        "nivel": prueba(y),
        "diferencia_1": prueba(y.diff()),
        "diferencia_7": prueba(y.diff(PERIODO)),
        "diferencia_1_y_7": prueba(y.diff().diff(PERIODO)),
    }
    out["d"] = 0 if out["nivel"]["estacionaria"] else 1
    # La diferencia estacional se usa si quita el ciclo semanal y deja la serie estacionaria.
    out["D"] = 1 if out["diferencia_7"]["estacionaria"] else 0
    return out


def autocorrelacion(y: pd.Series, aux: pd.DataFrame) -> dict[str, Any]:
    from statsmodels.tsa.stattools import acf, pacf

    n = len(y)
    banda = 1.96 / math.sqrt(n)
    a = acf(y, nlags=REZAGOS, fft=False)
    p = pacf(y, nlags=REZAGOS, method="ywm")
    ys = y.diff(PERIODO).dropna()
    a7 = acf(ys, nlags=REZAGOS, fft=False)
    p7 = pacf(ys, nlags=REZAGOS, method="ywm")

    def signif(v):
        return [int(k) for k in range(1, len(v)) if abs(v[k]) > banda]

    # Correlación cruzada consumo_t contra pacientes_{t-k} (k > 0: los pacientes adelantan al consumo).
    # Se excluyen los días con desabasto, donde el consumo está censurado por el stock.
    sin_censura = aux["desabasto_turnos"] == 0
    consumo = aux["consumo"].where(sin_censura)
    ccf = {}
    for k in range(-7, 8):
        par = pd.concat([consumo, aux["pacientes"].shift(k)], axis=1).dropna()
        ccf[k] = float(par.corr().iloc[0, 1])
    return {
        "banda_95": banda,
        "acf": [float(v) for v in a], "pacf": [float(v) for v in p],
        "acf_dif7": [float(v) for v in a7], "pacf_dif7": [float(v) for v in p7],
        "rezagos_significativos_acf": signif(a), "rezagos_significativos_pacf": signif(p),
        "rezagos_significativos_acf_dif7": signif(a7),
        "rezagos_significativos_pacf_dif7": signif(p7),
        "ccf_consumo_pacientes": ccf,
        "dias_excluidos_ccf_por_desabasto": int((~sin_censura).sum()),
    }


# --------------------------------------------------------------------------
# Modelos
# --------------------------------------------------------------------------

def _ets(y, trend=None, damped=False, seasonal=None):
    from statsmodels.tsa.exponential_smoothing.ets import ETSModel
    m = ETSModel(y.astype(float), error="add", trend=trend, damped_trend=damped,
                 seasonal=seasonal, seasonal_periods=PERIODO if seasonal else None)
    return m.fit(disp=False, maxiter=2000)


def _sarima(y, order, sorder):
    from statsmodels.tsa.statespace.sarimax import SARIMAX
    m = SARIMAX(y.astype(float), order=order, seasonal_order=(*sorder, PERIODO))
    return m.fit(disp=False, maxiter=500)


def ajustar_modelos(train: pd.Series, d: int, D: int) -> dict[str, Any]:
    """SES, Holt, Holt-Winters y SARIMA; las variantes de cada familia se eligen por AIC."""
    modelos: dict[str, Any] = {}
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        modelos["SES"] = {"ajuste": _ets(train), "especificacion": "ETS(A,N,N)"}
        holt = {f"ETS(A,A{'d' if dmp else ''},N)": _ets(train, "add", dmp) for dmp in (False, True)}
        k = min(holt, key=lambda x: holt[x].aic)
        modelos["Holt"] = {"ajuste": holt[k], "especificacion": k,
                           "aic_variantes": {n: float(m.aic) for n, m in holt.items()}}
        hw = {"ETS(A,N,A)": _ets(train, None, False, "add"),
              "ETS(A,A,A)": _ets(train, "add", False, "add"),
              "ETS(A,Ad,A)": _ets(train, "add", True, "add")}
        k = min(hw, key=lambda x: hw[x].aic)
        modelos["Holt-Winters"] = {"ajuste": hw[k], "especificacion": k,
                                   "aic_variantes": {n: float(m.aic) for n, m in hw.items()}}
        rejilla = []
        for p, q, P, Q in itertools.product(range(3), range(3), range(2), range(2)):
            try:
                r = _sarima(train, (p, d, q), (P, D, Q))
                rejilla.append(((p, d, q), (P, D, Q), float(r.aic), r))
            except Exception:  # combinaciones que no convergen se descartan
                continue
        rejilla.sort(key=lambda t: t[2])
        o, so, aic, r = rejilla[0]
        modelos["SARIMA"] = {
            "ajuste": r, "especificacion": f"SARIMA{o}x{so}{PERIODO}",
            "orden": list(o), "orden_estacional": list(so),
            "top5_aic": [{"orden": list(t[0]), "estacional": list(t[1]), "aic": t[2]} for t in rejilla[:5]],
        }
    return modelos


def pronosticar(ajuste, pasos: int) -> pd.DataFrame:
    """Media e intervalo al 95 % (ETS y SARIMAX comparten la interfaz get_prediction/get_forecast)."""
    if hasattr(ajuste, "get_forecast"):
        f = ajuste.get_forecast(pasos)
        sf = f.summary_frame(alpha=ALFA)
        return pd.DataFrame({"media": sf["mean"], "inf": sf["mean_ci_lower"], "sup": sf["mean_ci_upper"]})
    n = ajuste.nobs
    sf = ajuste.get_prediction(start=n, end=n + pasos - 1).summary_frame(alpha=ALFA)
    return pd.DataFrame({"media": sf["mean"], "inf": sf["pi_lower"], "sup": sf["pi_upper"]})


def residuos(ajuste, d_total: int) -> dict[str, Any]:
    from scipy import stats
    from statsmodels.stats.diagnostic import acorr_ljungbox, het_arch

    r = pd.Series(np.asarray(ajuste.resid, float))
    r = r.iloc[max(d_total, 1):]  # los primeros residuos dependen de la inicialización
    lb = acorr_ljungbox(r, lags=[7, 14], return_df=True)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", FutureWarning)
        arch = het_arch(r, nlags=7)
    sw = stats.shapiro(r)
    return {
        "ljung_box": {str(int(k)): {"Q": float(v["lb_stat"]), "p": float(v["lb_pvalue"])}
                      for k, v in lb.iterrows()},
        "ljung_box_aprobado": bool((lb["lb_pvalue"] >= 0.05).all()),
        "arch_LM": float(arch[0]), "arch_p": float(arch[1]),
        "varianza_estable": bool(arch[1] >= 0.05),
        "shapiro_p": float(sw.pvalue), "media": float(r.mean()), "de": float(r.std()),
        "_serie": r,
    }


# --------------------------------------------------------------------------
# Análisis completo
# --------------------------------------------------------------------------

def analizar(serie: pd.DataFrame) -> dict[str, Any]:
    y = serie["existencia"].astype(float)
    if len(y) < 4 * PERIODO + DIAS_PRUEBA:
        raise ErrorSerie(f"Serie demasiado corta: {len(y)} días")
    train, test = y.iloc[:-DIAS_PRUEBA], y.iloc[-DIAS_PRUEBA:]

    desc = descomposicion(y)
    est = adf(y)
    auto = autocorrelacion(y, serie)
    modelos = ajustar_modelos(train, est["d"], est["D"])

    pruebas = {}
    pred_prueba = {}
    for nombre, m in modelos.items():
        f = pronosticar(m["ajuste"], DIAS_PRUEBA)
        f.index = test.index
        pred_prueba[nombre] = f
        pruebas[nombre] = {
            "especificacion": m["especificacion"], "aic": float(m["ajuste"].aic),
            **metricas(test, f["media"], train),
            "cobertura_ip95": float(((test >= f["inf"]) & (test <= f["sup"])).mean()),
        }
    ingenuo = train.iloc[-PERIODO:].to_numpy()
    ingenuo = np.tile(ingenuo, DIAS_PRUEBA // PERIODO + 1)[:DIAS_PRUEBA]
    referencia = metricas(test, ingenuo, train)
    ganador = min(pruebas, key=lambda k: pruebas[k]["RMSE"])

    # Residuos del ganador en el entrenamiento y reajuste con toda la serie.
    m_g = modelos[ganador]
    d_total = est["d"] + PERIODO * est["D"] if ganador == "SARIMA" else PERIODO
    res = residuos(m_g["ajuste"], d_total)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        if ganador == "SARIMA":
            final = _sarima(y, tuple(m_g["orden"]), tuple(m_g["orden_estacional"]))
        else:
            spec = m_g["especificacion"]
            trend = None if spec.split(",")[1].startswith("N") else "add"
            final = _ets(y, trend, "Ad" in spec, "add" if spec.endswith("A)") else None)
    fut = pronosticar(final, HORIZONTE)
    fut.index = pd.date_range(y.index[-1], periods=HORIZONTE + 1, freq="D")[1:]
    res_final = residuos(final, d_total)

    # Sensibilidad: SARIMA con variable de intervención para las semanas sin surtido.
    sens = sensibilidad_intervencion(serie, train, test)
    r_train = pd.Series(np.asarray(m_g["ajuste"].resid, float), index=train.index)
    sin = serie["semana_sin_surtido"].iloc[:len(train)] == 1
    res["error_abs_medio_semanas_sin_surtido"] = float(r_train[sin].abs().mean())
    res["error_abs_medio_semanas_normales"] = float(r_train[~sin].abs().mean())

    # Nivel de seguridad: consumo medio de un día en las últimas dos semanas.
    seguridad = float(serie["consumo"].iloc[-DIAS_PRUEBA:].mean())
    bajo_media = fut.index[fut["media"] < seguridad]
    bajo_inf = fut.index[fut["inf"] < seguridad]
    nombre = serie.attrs["insumo_nombre"]
    cliente = {
        "insumo": nombre, "unidad": serie.attrs["unidad_id"],
        "nivel_seguridad_unidades": seguridad,
        "primer_dia_media_bajo_seguridad": bajo_media[0].date().isoformat() if len(bajo_media) else None,
        "primer_dia_ip_inferior_bajo_seguridad": bajo_inf[0].date().isoformat() if len(bajo_inf) else None,
    }
    existencia_hoy = float(y.iloc[-1])
    cliente["existencia_ultimo_dia"] = existencia_hoy
    cliente["escenario_sin_surtido_dias_hasta_cero"] = (
        int(existencia_hoy // seguridad) if seguridad > 0 else None)
    cliente["frase"] = _frase(cliente, fut, ganador)

    resultado = {
        "version": VERSION,
        "es_sintetico": True,
        "serie": {
            **serie.attrs, "variable": "existencia al cierre del día (turno nocturno)",
            "inicio": y.index[0].date().isoformat(), "fin": y.index[-1].date().isoformat(),
            "dias": int(len(y)), "dias_entrenamiento": int(len(train)), "dias_prueba": DIAS_PRUEBA,
            "media": float(y.mean()), "de": float(y.std()), "min": float(y.min()), "max": float(y.max()),
            "dias_en_cero": int((y == 0).sum()),
            "semanas_sin_surtido": int(serie["semana_sin_surtido"].sum() // PERIODO),
            "turnos_con_desabasto": int(serie["desabasto_turnos"].sum()),
        },
        "descomposicion": {k: v for k, v in desc.items() if not k.startswith("_")},
        "estacionariedad": est,
        "autocorrelacion": auto,
        "modelos": {
            n: {k: v for k, v in m.items() if k != "ajuste"} | {"parametros": _params(m["ajuste"])}
            for n, m in modelos.items()
        },
        "prueba": pruebas,
        "referencia_ingenuo_estacional": referencia,
        "criterio_seleccion": "menor RMSE en los 14 días de prueba",
        "ganador": ganador,
        "residuos_ganador_entrenamiento": {k: v for k, v in res.items() if not k.startswith("_")},
        "residuos_ganador_serie_completa": {k: v for k, v in res_final.items() if not k.startswith("_")},
        "sensibilidad_intervencion": sens,
        "pronostico": [
            {"fecha": f.date().isoformat(), "media": float(r.media), "inf": float(r.inf), "sup": float(r.sup)}
            for f, r in fut.iterrows()
        ],
        "cliente": cliente,
    }
    return {"resultado": resultado, "y": y, "train": train, "test": test, "serie": serie,
            "pred_prueba": pred_prueba, "futuro": fut, "stl": desc["_stl"],
            "res": res["_serie"], "ganador": ganador}


def sensibilidad_intervencion(serie: pd.DataFrame, train: pd.Series, test: pd.Series) -> dict[str, Any]:
    """SARIMA con una variable 0/1 de semana sin surtido: ¿explica la estructura de los residuos?"""
    from statsmodels.stats.diagnostic import acorr_ljungbox, het_arch

    X = serie[["semana_sin_surtido"]].astype(float)
    xtr, xte = X.iloc[:len(train)], X.iloc[len(train):]
    mejor = None
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        from statsmodels.tsa.statespace.sarimax import SARIMAX
        for p_, q_, P_, Q_ in itertools.product(range(2), range(2), range(2), range(2)):
            try:
                r = SARIMAX(train, exog=xtr, order=(p_, 1, q_),
                            seasonal_order=(P_, 1, Q_, PERIODO)).fit(disp=False, maxiter=500)
            except Exception:
                continue
            if mejor is None or r.aic < mejor[0]:
                mejor = (float(r.aic), (p_, 1, q_), (P_, 1, Q_), r)
        aic, o, so, r = mejor
        f = r.get_forecast(len(test), exog=xte).predicted_mean
        res = pd.Series(np.asarray(r.resid, float)).iloc[1 + PERIODO:]
        lb = acorr_ljungbox(res, lags=[7, 14], return_df=True)
        arch = het_arch(res, nlags=7)
    return {
        "especificacion": f"SARIMAX{o}x{so}{PERIODO} + semana_sin_surtido",
        "aic": aic, "coef_intervencion": float(r.params["semana_sin_surtido"]),
        **metricas(test, f, train),
        "ljung_box_p": {str(int(k)): float(v) for k, v in lb["lb_pvalue"].items()},
        "ljung_box_aprobado": bool((lb["lb_pvalue"] >= 0.05).all()),
        "arch_p": float(arch[1]),
    }


def _params(ajuste) -> dict[str, float]:
    p = ajuste.params
    nombres = getattr(ajuste.model, "param_names", None) or getattr(p, "index", [])
    valores = np.asarray(p, float)
    return {str(n): float(v) for n, v in zip(nombres, valores) if "initial" not in str(n)}


def _frase(c: dict[str, Any], fut: pd.DataFrame, modelo: str) -> str:
    seg = round(c["nivel_seguridad_unidades"])
    texto = (f"Pronóstico de {c['insumo']} en la unidad {c['unidad']} para los próximos {len(fut)} días "
             f"(modelo {modelo}). ")
    if c["primer_dia_media_bajo_seguridad"]:
        texto += (f"Lo más probable es que la existencia baje de {seg} unidades (un día de consumo) "
                  f"el {c['primer_dia_media_bajo_seguridad']}. ")
    else:
        texto += f"Lo más probable es que la existencia se mantenga arriba de {seg} unidades (un día de consumo). "
    if c["primer_dia_ip_inferior_bajo_seguridad"]:
        texto += (f"En el peor escenario razonable (límite inferior del intervalo al 95 %) podría pasar "
                  f"desde el {c['primer_dia_ip_inferior_bajo_seguridad']}: conviene confirmar el pedido antes de esa fecha. ")
    dias = c.get("escenario_sin_surtido_dias_hasta_cero")
    if dias is not None:
        texto += (f"El pronóstico supone que el pedido semanal llega; si el pedido falla, las "
                  f"{round(c['existencia_ultimo_dia'])} unidades actuales alcanzan para unos {dias} días.")
    return texto


# --------------------------------------------------------------------------
# Figuras
# --------------------------------------------------------------------------

AZUL, NARANJA, AQUA, GRIS = "#257de0", "#f47230", "#00b894", "#9c9c9c"
COLORES_MODELO = {"SES": "#6a4ce2", "Holt": AQUA, "Holt-Winters": NARANJA, "SARIMA": "#ee7fac"}


def _ejes(ax) -> None:
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color(GRIS)
    ax.tick_params(colors="#555555", labelsize=9)
    ax.grid(color="#e6e6e6", linewidth=0.8)
    ax.set_axisbelow(True)


def figuras(a: dict[str, Any], dir_fig: Path) -> list[str]:
    warnings.filterwarnings("ignore", category=DeprecationWarning)
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.dates as mdates
    import matplotlib.pyplot as plt
    from scipy import stats

    dir_fig.mkdir(parents=True, exist_ok=True)
    meta = {"Software": None, "Creation Time": None}
    hechas = []
    r = a["resultado"]
    y, serie = a["y"], a["serie"]
    fmt = mdates.DateFormatter("%d %b")

    def guardar(fig, nombre):
        fig.savefig(dir_fig / nombre, dpi=150, bbox_inches="tight", metadata=meta)
        plt.close(fig)
        hechas.append(nombre)

    def sombrear(ax):
        sin = serie["semana_sin_surtido"] == 1
        bloques = (sin != sin.shift()).cumsum()[sin]
        for i, (_, g) in enumerate(bloques.groupby(bloques)):
            ax.axvspan(g.index[0].to_pydatetime(), (g.index[-1] + pd.Timedelta(hours=23)).to_pydatetime(),
                       color="#fde2d4", zorder=0,
                       label="semana sin surtido" if i == 0 else None)

    # 1. Serie
    fig, ax = plt.subplots(figsize=(9, 3.8))
    sombrear(ax)
    ax.plot(y.index, y, color=AZUL, linewidth=1.6, label="existencia al cierre")
    ax.plot(y.index, y.rolling(PERIODO, center=True).mean(), color="#1757ac", linewidth=2.2,
            linestyle="--", label="media móvil de 7 días")
    ax.set_ylabel("unidades")
    ax.set_title(f"{r['serie']['insumo_nombre']} · {r['serie']['unidad_id']}: existencia diaria (sintética)",
                 loc="left", fontsize=11)
    ax.xaxis.set_major_formatter(fmt)
    ax.legend(frameon=False, fontsize=8, ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.12))
    _ejes(ax)
    guardar(fig, "serie.png")

    # 2. STL
    stl = a["stl"]
    fig, axs = plt.subplots(4, 1, figsize=(9, 7.5), sharex=True)
    for ax, (nombre, v) in zip(axs, [("observado", stl.observed), ("tendencia", stl.trend),
                                     ("estacional (7 días)", stl.seasonal), ("residuo", stl.resid)]):
        if nombre == "residuo":
            ax.scatter(v.index, v, s=8, color=AZUL)
            ax.axhline(0, color=GRIS)
        else:
            ax.plot(v.index, v, color=AZUL, linewidth=1.4)
        ax.set_ylabel(nombre, fontsize=9)
        _ejes(ax)
    axs[-1].xaxis.set_major_formatter(fmt)
    axs[0].set_title("Descomposición aditiva (STL, periodo 7)", loc="left", fontsize=11)
    guardar(fig, "descomposicion.png")

    # 3. ACF / PACF / CCF
    au = r["autocorrelacion"]
    fig, axs = plt.subplots(2, 2, figsize=(10, 6.4))
    for ax, clave, titulo in [(axs[0, 0], "acf", "ACF · nivel"), (axs[0, 1], "pacf", "PACF · nivel"),
                              (axs[1, 0], "acf_dif7", "ACF · diferencia estacional (lag 7)")]:
        v = au[clave]
        ax.vlines(range(len(v)), 0, v, color=AZUL, linewidth=2)
        ax.scatter(range(len(v)), v, color=AZUL, s=12)
        ax.axhspan(-au["banda_95"], au["banda_95"], color="#dbe8f8", zorder=0)
        ax.axhline(0, color=GRIS, linewidth=0.8)
        for k in (7, 14, 21, 28):
            ax.axvline(k, color=GRIS, linestyle=":", linewidth=0.8)
        ax.set_title(titulo, loc="left", fontsize=10)
        ax.set_xlabel("rezago (días)")
        _ejes(ax)
    ax = axs[1, 1]
    c = au["ccf_consumo_pacientes"]
    ks = sorted(int(k) for k in c)
    ax.vlines(ks, 0, [c[k] for k in ks], color=NARANJA, linewidth=2)
    ax.scatter(ks, [c[k] for k in ks], color=NARANJA, s=12)
    ax.axhspan(-au["banda_95"], au["banda_95"], color="#fde2d4", zorder=0)
    ax.axhline(0, color=GRIS, linewidth=0.8)
    ax.set_title("Correlación cruzada: consumo contra pacientes", loc="left", fontsize=10)
    ax.set_xlabel("rezago k (pacientes en t−k)")
    _ejes(ax)
    fig.tight_layout()
    guardar(fig, "acf_pacf_ccf.png")

    # 4. Comparación en prueba
    train, test = a["train"], a["test"]
    fig, ax = plt.subplots(figsize=(9, 4.2))
    ax.plot(train.index[-28:], train.iloc[-28:], color=GRIS, linewidth=1.4, label="entrenamiento")
    ax.plot(test.index, test, color="#222222", linewidth=2, marker="o", markersize=4, label="real (prueba)")
    for nombre, f in a["pred_prueba"].items():
        rmse = r["prueba"][nombre]["RMSE"]
        ax.plot(f.index, f["media"], color=COLORES_MODELO[nombre], linewidth=1.8,
                linestyle="-" if nombre == a["ganador"] else "--", label=f"{nombre} (RMSE {rmse:.0f})")
    ax.axvline((test.index[0] - pd.Timedelta(hours=12)).to_pydatetime(), color=GRIS, linestyle=":")
    ax.set_ylabel("unidades")
    ax.set_title("Cuatro modelos contra los 14 días de prueba", loc="left", fontsize=11)
    ax.xaxis.set_major_formatter(fmt)
    ax.legend(frameon=False, fontsize=8, loc="upper left", bbox_to_anchor=(1.0, 1.0))
    _ejes(ax)
    guardar(fig, "comparacion_modelos.png")

    # 5. Residuos del ganador
    res = a["res"]
    fig, axs = plt.subplots(2, 2, figsize=(9.5, 6.6))
    axs[0, 0].plot(range(len(res)), res, color=AZUL, linewidth=1)
    axs[0, 0].axhline(0, color=GRIS)
    axs[0, 0].set(title="Residuos en el tiempo", xlabel="día de entrenamiento")
    from statsmodels.tsa.stattools import acf
    v = acf(res, nlags=21, fft=False)
    axs[0, 1].vlines(range(len(v)), 0, v, color=AZUL, linewidth=2)
    axs[0, 1].axhspan(-1.96 / math.sqrt(len(res)), 1.96 / math.sqrt(len(res)), color="#dbe8f8", zorder=0)
    axs[0, 1].set(title="ACF de los residuos", xlabel="rezago")
    (osm, osr), (pend, inter, _) = stats.probplot(res, dist="norm")
    axs[1, 0].scatter(osm, osr, s=12, color=AZUL)
    axs[1, 0].plot(osm, pend * np.asarray(osm) + inter, color=GRIS, linestyle="--")
    axs[1, 0].set(title="Q-Q normal", xlabel="cuantil normal", ylabel="residuo")
    axs[1, 1].hist(res, bins=15, color=AZUL, edgecolor="white")
    axs[1, 1].set(title="Histograma", xlabel="residuo")
    for ax in axs.flat:
        _ejes(ax)
        ax.title.set_fontsize(10)
        ax.title.set_ha("left")
    fig.suptitle(f"Residuos del ganador ({a['ganador']})", x=0.01, ha="left", fontsize=11)
    fig.tight_layout()
    guardar(fig, "residuos_ganador.png")

    # 6. Pronóstico para el cliente
    fut = a["futuro"]
    seg = r["cliente"]["nivel_seguridad_unidades"]
    fig, ax = plt.subplots(figsize=(9, 4.2))
    ax.plot(y.index[-35:], y.iloc[-35:], color=AZUL, linewidth=1.8, label="existencia observada")
    ax.fill_between(fut.index, fut["inf"].clip(lower=0), fut["sup"], color="#fde2d4",
                    label="intervalo de predicción 95 %")
    ax.plot(fut.index, fut["media"].clip(lower=0), color=NARANJA, linewidth=2.2, marker="o", markersize=4,
            label=f"pronóstico ({a['ganador']})")
    ax.axhline(seg, color="#b42318", linestyle="--", linewidth=1.2)
    ax.text(y.index[-35], seg, f"  nivel de seguridad: {seg:.0f} u (1 día de consumo)", va="bottom",
            fontsize=8, color="#b42318")
    ax.set_ylabel("unidades")
    ax.set_ylim(bottom=0)
    ax.set_title(f"{r['serie']['insumo_nombre']}: existencia de los próximos {HORIZONTE} días",
                 loc="left", fontsize=11)
    ax.xaxis.set_major_formatter(fmt)
    ax.legend(frameon=False, fontsize=8, ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.12))
    _ejes(ax)
    guardar(fig, "pronostico.png")
    return hechas


# --------------------------------------------------------------------------
# Escritura
# --------------------------------------------------------------------------

def _json(obj: Any) -> Any:
    if isinstance(obj, (float, np.floating)):
        v = float(obj)
        return None if math.isnan(v) else round(v, 6)
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, dict):
        return {str(k): _json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_json(v) for v in obj]
    return obj


def ejecutar(entrada: Path = PLATA, dir_docs: Path | None = DIR_DOCS, oro: Path = ORO) -> dict[str, Any]:
    if not entrada.exists():
        raise ErrorSerie(
            f"No existe {entrada}. Regenérenla con:\n"
            "  python src/generar_sintetico.py --seed 42\n"
            "  python src/preprocesar_inventario.py --input datos_crudos/inventario_turno_sintetico.csv")
    serie = construir_serie(pd.read_csv(entrada))
    a = analizar(serie)
    r = a["resultado"]
    tabla = pd.concat([
        pd.DataFrame({"fecha": a["y"].index, "observado": a["y"].to_numpy(), "tipo": "observado"}),
        pd.DataFrame({"fecha": a["futuro"].index, "pronostico": a["futuro"]["media"].clip(lower=0).to_numpy(),
                      "ip95_inf": a["futuro"]["inf"].clip(lower=0).to_numpy(),
                      "ip95_sup": a["futuro"]["sup"].to_numpy(), "tipo": "pronostico"}),
    ], ignore_index=True)
    tabla["fecha"] = tabla["fecha"].dt.date.astype(str)
    tabla["insumo"] = r["serie"]["insumo_nombre"]
    tabla["unidad"] = r["serie"]["unidad_id"]
    tabla["modelo"] = a["ganador"]
    tabla["nivel_seguridad"] = r["cliente"]["nivel_seguridad_unidades"]
    tabla = tabla[["fecha", "tipo", "observado", "pronostico", "ip95_inf", "ip95_sup",
                   "nivel_seguridad", "insumo", "unidad", "modelo"]]
    oro.parent.mkdir(parents=True, exist_ok=True)
    tabla.to_csv(oro, index=False, float_format="%.3f", lineterminator="\n")
    if dir_docs is not None:
        r["figuras"] = figuras(a, dir_docs / "figuras")
        dir_docs.mkdir(parents=True, exist_ok=True)
        (dir_docs / "resultados.json").write_text(
            json.dumps(_json(r), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return _json(r)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--input", type=Path, default=PLATA)
    args = ap.parse_args(argv)
    os.chdir(RAIZ)
    try:
        r = ejecutar(args.input)
    except ErrorSerie as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1
    s = r["serie"]
    print(f"Serie: {s['insumo_nombre']} {s['unidad_id']} · {s['dias']} días · {s['dias_en_cero']} en cero")
    e = r["estacionariedad"]
    print(f"ADF nivel p={e['nivel']['p']:.3g} · Δ7 p={e['diferencia_7']['p']:.3g} → d={e['d']} D={e['D']}")
    for n, m in r["prueba"].items():
        mape = f"{m['MAPE']:.1%}" if m["MAPE"] is not None else "—"
        print(f"{n:13s} {m['especificacion']:24s} MAE={m['MAE']:7.2f} RMSE={m['RMSE']:7.2f} "
              f"MAPE={mape:>6s} MASE={m['MASE']:.2f} IP95={m['cobertura_ip95']:.0%}")
    ref = r["referencia_ingenuo_estacional"]
    print(f"Ingenuo estacional       MAE={ref['MAE']:7.2f} RMSE={ref['RMSE']:7.2f}")
    lb = r["residuos_ganador_entrenamiento"]
    print(f"Ganador: {r['ganador']} · Ljung-Box aprobado={lb['ljung_box_aprobado']} "
          f"{lb['ljung_box']} · ARCH p={lb['arch_p']:.3f}")
    print(r["cliente"]["frase"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
