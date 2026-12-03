"""Pruebas del pronóstico de E1 (serie, métricas y extremo a extremo)."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from src.e1 import pronostico as pr
from src.generar_sintetico import escribir, generar
from src.preprocesar_inventario import ejecutar as preprocesar


def _plata(dias=21, desabasto_ins2=3):
    filas = []
    for i, fecha in enumerate(pd.date_range("2026-07-06", periods=dias)):  # empieza en lunes
        for ins in ["INS01", "INS02"]:
            for t in ["M", "V", "N"]:
                filas.append({
                    "unidad_id": "U01", "fecha": fecha.date().isoformat(), "turno": t,
                    "insumo_id": ins, "insumo_nombre": ins, "consumo": 10,
                    "pacientes_atendidos": 20, "entradas": 70 if (t == "M" and fecha.weekday() == 0 and i != 7) else 0,
                    "existencia_final": 100 - 10 * (i % 7),
                    "desabasto": int(ins == "INS02" and t == "N" and i < desabasto_ins2),
                    "es_sintetico": 1,
                })
    return pd.DataFrame(filas)


class TestSerie(unittest.TestCase):
    def test_elige_insumo_con_mas_desabasto(self):
        self.assertEqual(pr.elegir_insumo(_plata(), "U01"), "INS02")
        self.assertEqual(pr.elegir_insumo(_plata(desabasto_ins2=0), "U01"), "INS01")  # empate → id menor

    def test_construir_serie(self):
        s = pr.construir_serie(_plata())
        self.assertEqual(len(s), 21)
        self.assertEqual(s.index.freqstr, "D")
        self.assertFalse(s["existencia"].isna().any())
        self.assertEqual(s["consumo"].iloc[0], 30)  # 3 turnos × 10
        # El lunes del día 7 no hubo entradas: esa semana queda marcada sin surtido.
        self.assertEqual(int(s["semana_sin_surtido"].sum()), 7)
        self.assertEqual(s.attrs["insumo_id"], "INS02")

    def test_rechaza_datos_reales(self):
        p = _plata()
        p.loc[0, "es_sintetico"] = 0
        with self.assertRaises(pr.ErrorSerie):
            pr.construir_serie(p)

    def test_dia_faltante(self):
        p = _plata()
        p = p[p["fecha"] != "2026-07-10"]
        with self.assertRaises(pr.ErrorSerie):
            pr.construir_serie(p)


class TestMetricas(unittest.TestCase):
    def test_valores_a_mano(self):
        m = pr.metricas([10, 20, 0, 40], [12, 18, 5, 40], entrenamiento=None)
        self.assertAlmostEqual(m["MAE"], (2 + 2 + 5 + 0) / 4)
        self.assertAlmostEqual(m["RMSE"], np.sqrt((4 + 4 + 25 + 0) / 4))
        self.assertAlmostEqual(m["MAPE"], (0.2 + 0.1 + 0.0) / 3)  # el día en cero no entra
        self.assertEqual(m["dias_excluidos_mape"], 1)

    def test_mase(self):
        train = np.arange(14, dtype=float)  # ingenuo estacional (lag 7): error 7 siempre
        m = pr.metricas([1.0, 2.0], [0.0, 0.0], train, periodo=7)
        self.assertAlmostEqual(m["MASE"], 1.5 / 7)


class TestExtremoAExtremo(unittest.TestCase):
    """Bronce sintético (seed 42) → Plata → pronóstico, dos veces."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        base = Path(cls.tmp.name)
        filas, meta = generar(seed=42)
        bronce = base / "b" / "inventario_turno_sintetico.csv"
        escribir(filas, meta, salida=bronce, reporte=base / "b" / "_reporte_sintetico.json")
        plata = base / "p" / "plata.csv"
        preprocesar(entrada=bronce, plata=plata, reducido=base / "p" / "r.csv",
                    cuarentena=base / "c" / "c.csv", reporte=base / "c" / "r.json")
        cls.r1 = pr.ejecutar(plata, base / "docs1", base / "oro1.csv")
        cls.r2 = pr.ejecutar(plata, None, base / "oro2.csv")
        cls.base = base

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_determinista(self):
        sin_figuras = {k: v for k, v in self.r1.items() if k != "figuras"}
        self.assertEqual(json.dumps(sin_figuras, sort_keys=True), json.dumps(self.r2, sort_keys=True))
        self.assertEqual((self.base / "oro1.csv").read_bytes(), (self.base / "oro2.csv").read_bytes())

    def test_contrato(self):
        r = self.r1
        self.assertEqual(set(r["prueba"]), {"SES", "Holt", "Holt-Winters", "SARIMA"})
        for m in r["prueba"].values():
            for k in ["MAE", "RMSE", "MAPE", "MASE"]:
                self.assertIn(k, m)
        self.assertEqual(r["ganador"], min(r["prueba"], key=lambda k: r["prueba"][k]["RMSE"]))
        self.assertEqual(len(r["pronostico"]), pr.HORIZONTE)
        self.assertIn("frase", r["cliente"])
        self.assertTrue(r["es_sintetico"])
        oro = pd.read_csv(self.base / "oro1.csv")
        self.assertEqual((oro["tipo"] == "pronostico").sum(), pr.HORIZONTE)
        self.assertTrue((oro["ip95_inf"].dropna() >= 0).all())

    def test_serie_y_estacionalidad(self):
        r = self.r1
        self.assertEqual(r["serie"]["dias"], 120)
        self.assertEqual(r["descomposicion"]["modelo_elegido"], "aditivo")
        # El ciclo semanal del surtido aparece en la ACF.
        self.assertIn(7, r["autocorrelacion"]["rezagos_significativos_acf"])


if __name__ == "__main__":
    unittest.main()
