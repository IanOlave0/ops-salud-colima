"""Pruebas del análisis multivariado de E3 (offline, deterministas)."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from src.e3 import multivariado as mv
from src.generar_sintetico import escribir, generar
from src.preprocesar_inventario import ejecutar as preprocesar


def _normal(n=400, p=4, semilla=1):
    rng = np.random.default_rng(semilla)
    A = rng.normal(size=(p, p))
    return rng.multivariate_normal(np.zeros(p), A @ A.T + np.eye(p), size=n)


class TestMardia(unittest.TestCase):
    def test_no_rechaza_normal(self):
        r = mv.mardia(_normal())
        self.assertGreater(r["asimetria_p"], 0.01)
        self.assertGreater(r["curtosis_p"], 0.01)

    def test_rechaza_sesgada(self):
        rng = np.random.default_rng(2)
        r = mv.mardia(rng.exponential(size=(400, 4)) ** 2)
        self.assertLess(r["asimetria_p"], 1e-6)
        self.assertFalse(r["normal_multivariada"])

    def test_curtosis_esperada(self):
        self.assertEqual(mv.mardia(_normal(p=3))["curtosis_esperada"], 15.0)


class TestBoxM(unittest.TestCase):
    def test_homogeneas_vs_distintas(self):
        rng = np.random.default_rng(3)
        X = rng.normal(size=(300, 3))
        g = np.repeat(["a", "b", "c"], 100)
        self.assertTrue(mv.box_m(X, g)["covarianzas_homogeneas"])
        X2 = X.copy()
        X2[g == "c"] *= 4
        self.assertFalse(mv.box_m(X2, g)["covarianzas_homogeneas"])

    def test_grupo_singular_no_aplica(self):
        rng = np.random.default_rng(4)
        X = rng.normal(size=(60, 3))
        X[:30, 2] = 0.0
        r = mv.box_m(X, np.repeat(["a", "b"], 30))
        self.assertFalse(r["aplicable"])


class TestPCA(unittest.TestCase):
    def setUp(self):
        self.X = _normal(p=5)
        self.vars = [f"v{i}" for i in range(5)]
        self.r = mv.pca(self.X, self.vars)

    def test_varianza_suma_uno(self):
        v = self.r["varianza"]
        self.assertAlmostEqual(v["varianza_explicada"].sum(), 1.0, places=10)
        self.assertTrue((np.diff(v["valor_propio"]) <= 1e-12).all())
        # Sobre la matriz de correlaciones, la suma de valores propios es p.
        self.assertAlmostEqual(v["valor_propio"].sum(), 5.0, places=8)

    def test_puntajes_ortogonales(self):
        C = np.corrcoef(self.r["puntajes"].to_numpy(), rowvar=False)
        np.testing.assert_allclose(C, np.eye(5), atol=1e-8)

    def test_signo_determinista(self):
        for comp in self.r["cargas"].columns:
            col = self.r["cargas"][comp]
            self.assertGreater(col[col.abs().idxmax()], 0)
        r2 = mv.pca(-self.X, self.vars)
        np.testing.assert_allclose(
            self.r["cargas"].abs().to_numpy(), r2["cargas"].abs().to_numpy(), atol=1e-10
        )

    def test_variable_constante(self):
        X = self.X.copy()
        X[:, 0] = 1.0
        with self.assertRaises(mv.ErrorDatos):
            mv.pca(X, self.vars)


class TestPermanova(unittest.TestCase):
    def test_detecta_grupos_desplazados(self):
        rng = np.random.default_rng(5)
        Z = rng.normal(size=(150, 4))
        g = np.repeat(["a", "b", "c"], 50)
        Z[g == "c"] += 1.0
        self.assertLess(mv.permanova(Z, g, n_perm=199)["p"], 0.01)

    def test_tasa_de_error_tipo_i(self):
        # Bajo H0 el p-valor es ~uniforme: con 40 conjuntos se esperan ~2 rechazos al 5%.
        rng = np.random.default_rng(6)
        g = np.tile(["a", "b", "c"], 30)
        rechazos = sum(
            mv.permanova(rng.normal(size=(90, 4)), g, n_perm=99, semilla=i)["p"] < 0.05
            for i in range(40)
        )
        self.assertLessEqual(rechazos, 6)

    def test_permutacion_respeta_estratos(self):
        rng = np.random.default_rng(7)
        etq = np.array(list("aabbccaabbcc"))
        estr = np.repeat([1, 2], 6)
        perm = mv._permutar(etq, estr, rng)
        for e in (1, 2):
            self.assertEqual(sorted(perm[estr == e]), sorted(etq[estr == e]))


class TestConstruirMatriz(unittest.TestCase):
    def _plata(self):
        filas = []
        for dia in pd.date_range("2026-07-06", periods=14):  # dos semanas ISO completas
            for t, pac in [("M", 40), ("N", 10)]:
                for ins, fam in [("I1", "medicamento"), ("I2", "material_curacion")]:
                    filas.append({
                        "unidad_id": "U01", "fecha": dia.date().isoformat(), "turno": t,
                        "insumo_id": ins, "insumo_nombre": ins, "familia": fam,
                        "consumo": 10 + dia.day % 3, "pacientes_atendidos": pac,
                        "personal_disponible": 4, "dias_cobertura": 20.0,
                        "desabasto": int(dia.day == 7), "es_sintetico": 1,
                    })
        return pd.DataFrame(filas)

    def test_forma_y_sin_nulos(self):
        m = mv.construir_matriz(self._plata())
        self.assertEqual(len(m), 2 * 2 * 2)  # semanas × turnos × insumos
        self.assertFalse(m[mv.VARIABLES].isna().any().any())
        self.assertTrue((m["dias"] == 7).all())

    def test_descarta_semana_parcial(self):
        p = self._plata()
        extra = p[p["fecha"] == "2026-07-19"].assign(fecha="2026-07-20")
        m = mv.construir_matriz(pd.concat([p, extra]))
        self.assertEqual(sorted(m["semana"].unique()), [28, 29])

    def test_valores(self):
        m = mv.construir_matriz(self._plata())
        fila = m[(m["semana"] == 28) & (m["turno"] == "M") & (m["insumo_id"] == "I1")].iloc[0]
        self.assertAlmostEqual(fila["carga_por_personal"], 10.0)
        self.assertAlmostEqual(fila["tasa_desabasto"], 1 / 7)  # el 7 de julio cae en la semana 28
        self.assertAlmostEqual(fila["pacientes_medio"], 40.0)

    def test_falta_columna(self):
        with self.assertRaises(mv.ErrorDatos):
            mv.construir_matriz(self._plata().drop(columns=["consumo"]))


class TestExtremoAExtremo(unittest.TestCase):
    """Bronce sintético (seed 42) → Plata → análisis E3, dos veces."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        base = Path(cls.tmp.name)
        filas, meta = generar(seed=42)
        bronce = base / "bronce" / "inventario_turno_sintetico.csv"
        escribir(filas, meta, salida=bronce, reporte=base / "bronce" / "_reporte_sintetico.json")
        cls.plata = base / "plata" / "plata.csv"
        preprocesar(
            entrada=bronce, plata=cls.plata, reducido=base / "plata" / "reducido.csv",
            cuarentena=base / "cuar" / "c.csv", reporte=base / "cuar" / "r.json",
        )
        cls.r1 = mv.ejecutar(cls.plata, base / "oro1", None)
        cls.r2 = mv.ejecutar(cls.plata, base / "oro2", None)
        cls.base = base

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_determinista(self):
        a = (self.base / "oro1" / "resultados_e3.json").read_bytes()
        b = (self.base / "oro2" / "resultados_e3.json").read_bytes()
        self.assertEqual(a, b)
        for nombre in ["matriz_multivariada.csv", "pca_puntajes.csv", "pca_cargas.csv",
                       "pca_varianza.csv"]:
            self.assertEqual((self.base / "oro1" / nombre).read_bytes(),
                             (self.base / "oro2" / nombre).read_bytes(), nombre)

    def test_contrato_json(self):
        r = json.loads((self.base / "oro1" / "resultados_e3.json").read_text())
        for clave in ["version", "es_sintetico", "entrada", "matriz", "normalidad", "pca",
                      "manova", "anovas_separados", "permanova", "lda_turno", "clusters",
                      "frases_cliente"]:
            self.assertIn(clave, r)
        self.assertTrue(r["es_sintetico"])
        self.assertGreaterEqual(len(r["matriz"]["variables"]), 5)
        self.assertEqual(set(r["pca"]["nombres_componentes"]), {"PC1", "PC2", "PC3"})
        for efecto in ["familia", "turno", "unidad", "familia_x_turno"]:
            self.assertIn("pillai_p", r["manova"]["efectos"][efecto])
            self.assertIn("wilks", r["manova"]["efectos"][efecto])

    def test_contrato_csv(self):
        p = pd.read_csv(self.base / "oro1" / "pca_puntajes.csv")
        for col in ["insumo_id", "insumo_nombre", "unidad_id", "turno", "familia", "semana",
                    "PC1", "PC2", "cluster", "perfil"]:
            self.assertIn(col, p.columns)
        m = pd.read_csv(self.base / "oro1" / "matriz_multivariada.csv")
        self.assertEqual(len(p), len(m))
        v = pd.read_csv(self.base / "oro1" / "pca_varianza.csv")
        self.assertAlmostEqual(v["varianza_explicada"].sum(), 1.0, places=5)

    def test_hallazgos_estables(self):
        # Con la semilla 42 el turno domina y la unidad no separa perfiles.
        ef = self.r1["manova"]["efectos"]
        self.assertLess(ef["turno"]["pillai_p"], 0.001)
        self.assertGreater(ef["unidad"]["pillai_p"], 0.05)
        self.assertLess(self.r1["permanova"]["turno"]["p"], 0.01)

    def test_rechaza_datos_reales(self):
        plata = pd.read_csv(self.plata)
        plata.loc[0, "es_sintetico"] = 0
        ruta = self.base / "mezcla.csv"
        plata.to_csv(ruta, index=False)
        with self.assertRaises(mv.ErrorDatos):
            mv.ejecutar(ruta, self.base / "oro3", None)


if __name__ == "__main__":
    unittest.main()
