"""Pruebas del medidor ISO/IEC 25012 (funciones puras, sin la capa Oro real)."""

from __future__ import annotations

import unittest

import pandas as pd

from src.calidad import iso25012 as q


def _dengue(**cambios) -> dict:
    fila = {c: 1 for c in q.COLUMNAS_DENGUE}
    fila.update({"anio": 2026, "semana": 10, "entidad": "Colima"})
    fila.update(cambios)
    return fila


class TestIso25012(unittest.TestCase):
    def test_exactitud_cuenta_cada_valor_y_reporta_diferencias(self):
        auditoria = pd.DataFrame([_dengue()])
        bronce = pd.DataFrame([_dengue(confirmados_2026=2)])
        r = q.exactitud_auditoria(auditoria, bronce)
        self.assertEqual(r["valores"], 10)
        self.assertEqual(r["coinciden"], 9)
        self.assertEqual(r["diferencias"][0]["columna"], "confirmados_2026")

    def test_completitud_de_celdas(self):
        df = pd.DataFrame({"a": [1, None], "b": [1, 2]})
        self.assertEqual(q.completitud_celdas(df), 0.75)

    def test_fidelidad_bronce_oro_solo_colima(self):
        oro = pd.DataFrame([_dengue()])[["anio", "semana", "probables_2026"]]
        bronce = pd.DataFrame([_dengue(), _dengue(entidad="Jalisco", probables_2026=9)])
        self.assertEqual(q.fidelidad_bronce_oro(oro, bronce), 1.0)

    def test_regla_de_consistencia_detecta_total_mal_sumado(self):
        farm = pd.DataFrame({"zona_codigo": ["06001", "06002"],
                             "farmacias_464111": [1, 2], "farmacias_464112": [1, 1],
                             "farmacias_total": [2, 4], "area_km2": [1.0, 1.0],
                             "farmacias_por_km2": [2.0, 4.0]})
        reglas = {r["regla"]: r["violaciones"]
                  for r in q.reglas_consistencia({"farmacias": farm}, None, None)}
        self.assertEqual(reglas["total = 464111 + 464112"], 1)
        self.assertEqual(reglas["zona única"], 0)

    def test_columnas_documentadas_con_comodin(self):
        texto = "| `anio` | entero |\n| `*_zscore` | decimal |"
        self.assertEqual(q.documentadas(["anio", "temp_zscore", "otra"], texto), ["otra"])

    def test_detecta_columnas_con_datos_personales(self):
        self.assertTrue(q.PII.search("correo_contacto"))
        self.assertTrue(q.PII.search("nombre"))
        self.assertIsNone(q.PII.search("insumo_nombre"))


if __name__ == "__main__":
    unittest.main()
