"""Pruebas del experimento factorial de E2 (diseño y análisis; no miden tiempo real)."""

from __future__ import annotations

import math
import unittest

import numpy as np
import pandas as pd

from src.e2 import experimento_factorial as ef


class TestDiseno(unittest.TestCase):
    def test_matriz_2k_ortogonal_y_balanceada(self):
        m = ef.matriz_2k(4)
        self.assertEqual(m.shape, (16, 4))
        np.testing.assert_array_equal(m.T.to_numpy() @ m.to_numpy(), 16 * np.eye(4))
        self.assertTrue((m.sum() == 0).all())
        self.assertEqual(len(m.drop_duplicates()), 16)

    def test_fraccion_d_igual_abc(self):
        f = ef.fraccion("D=ABC")
        self.assertEqual(len(f), 8)
        np.testing.assert_array_equal(f["D"], f["A"] * f["B"] * f["C"])
        self.assertTrue((f[["A", "B", "C", "D"]].prod(axis=1) == 1).all())

    def test_alias(self):
        a = ef.alias("D=ABC")
        self.assertEqual(a["relacion_definicion"], "I = ABCD")
        self.assertEqual(a["resolucion"], 4)
        self.assertEqual(a["alias"]["A"], "BCD")
        self.assertEqual(a["alias"]["AB"], "CD")
        self.assertEqual(a["alias"]["AD"], "BC")

    def test_plan_reproducible_y_completo(self):
        p1, p2 = ef.plan_corridas(7), ef.plan_corridas(7)
        pd.testing.assert_frame_equal(p1, p2)
        self.assertFalse(p1.equals(ef.plan_corridas(8)))
        fac = p1[p1["experimento"] == "factorial_2k"]
        for _, g in fac.groupby("bloque"):
            self.assertEqual(len(g[["A", "B", "C", "D"]].drop_duplicates()), 16)
        dos = p1[p1["experimento"] == "dos_factores"]
        self.assertEqual(len(dos), 2 * 3 * ef.BLOQUES)
        self.assertEqual(sorted(dos["tamano"].unique()), ["base", "x10", "x60"])


def _corridas_simuladas(semilla: int = 0) -> pd.DataFrame:
    """Corridas con efectos conocidos en log(segundos): A=-0.6, B=+1.8, AB=-0.2, C=D=0."""
    rng = np.random.default_rng(semilla)
    plan = ef.plan_corridas(1)
    filas = []
    for r in plan.itertuples():
        if r.experimento == "factorial_2k":
            log_s = 1.0 + (-0.6 * r.A + 1.8 * r.B - 0.2 * r.A * r.B) / 2 + 0.05 * r.bloque
        else:
            tam = {"base": -1.0, "x10": 1.0, "x60": 2.8}[r.tamano]
            log_s = tam + (-0.3 if r.A == 1 else 0.0) * (1 + tam / 3)
        log_s += rng.normal(0, 0.02)
        filas.append({
            "experimento": r.experimento, "bloque": r.bloque, "orden": r.orden,
            "A": r.A, "B": r.B, "C": r.C, "D": r.D,
            "version": ef.NIVELES["A"][r.A], "tamano": r.tamano, "filas": 1,
            "segundos": math.exp(log_s), "log_segundos": log_s,
            "rss_pico_mb": 100 + 50 * (r.B == 1) - 10 * (r.A == 1), "sha_plata": "x", "error": 0,
        })
    return pd.DataFrame(filas)


class TestAnalisis(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = ef.analizar(_corridas_simuladas())
        cls.r = cls.a["resultado"]

    def _efecto(self, tabla, termino):
        return next(e["efecto"] for e in tabla if e["termino"] == termino)

    def test_recupera_efectos_2k(self):
        e = self.r["factorial_2x4"]["efectos_log"]
        self.assertAlmostEqual(self._efecto(e, "A"), -0.6, delta=0.03)
        self.assertAlmostEqual(self._efecto(e, "B"), 1.8, delta=0.03)
        self.assertAlmostEqual(self._efecto(e, "AB"), -0.2, delta=0.03)
        self.assertAlmostEqual(self._efecto(e, "C"), 0.0, delta=0.03)
        e3 = self.r["factorial_2x3"]["efectos_log"]
        self.assertAlmostEqual(self._efecto(e3, "B"), 1.8, delta=0.04)

    def test_fraccion_confunde_alias(self):
        comp = {c["efecto_fraccion"]: c for c in self.r["fraccion_vs_completo"]}
        # En la fracción, el estimado de AB es AB + CD del diseño completo.
        self.assertAlmostEqual(comp["AB"]["estimado_fraccion"], comp["AB"]["completo_suma"], delta=0.04)
        self.assertEqual(comp["AB"]["alias"], "CD")
        self.assertAlmostEqual(comp["A"]["estimado_fraccion"], -0.6, delta=0.04)

    def test_optimo_y_dos_factores(self):
        c = self.r["confirmacion"]
        self.assertEqual(c["optimo"]["A"], 1)  # e3 es más rápido
        self.assertEqual(c["optimo"]["B"], 1)  # el tamaño se fija en 216 000 filas
        acel = self.r["dos_factores"]["aceleracion_e3_vs_e2_por_tamano"]
        self.assertGreater(acel["x60"], acel["base"])
        fuentes = [f["fuente"] for f in self.r["dos_factores"]["anova"]]
        self.assertIn("version × tamano", fuentes)

    def test_diseno_en_resultado(self):
        d = self.r["diseno"]
        self.assertEqual(len(d["matriz_2k_completa"]), 16)
        self.assertEqual(len(d["matriz_2k_fraccionada"]), 8)
        self.assertEqual(d["ahorro"]["ahorro_pct"], 50.0)

    def test_corridas_incompletas_falla(self):
        with self.assertRaises(ValueError):
            ef.analizar(_corridas_simuladas().iloc[5:])


if __name__ == "__main__":
    unittest.main()
