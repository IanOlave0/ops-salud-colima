"""Pruebas de la comparación de hashes del respaldo (sin red)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from src.calidad import probar_respaldo as pr


class TestRespaldo(unittest.TestCase):
    def test_comparar_detecta_faltantes_sobrantes_y_distintos(self):
        esperado = {"a": "1", "b": "2", "c": "3"}
        restaurado = {"a": "1", "b": "X", "d": "4"}
        self.assertEqual(pr.comparar(esperado, restaurado),
                         {"faltan": ["c"], "sobran": ["d"], "distintos": ["b"]})

    def test_hashes_en_carpeta_ignora_gitkeep(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            (raiz / pr.BRONCE / "e2").mkdir(parents=True)
            (raiz / pr.BRONCE / ".gitkeep").write_text("")
            (raiz / pr.BRONCE / "e2" / "x.csv").write_text("a,b\n")
            h = pr.hashes_en_carpeta(raiz)
            self.assertEqual(list(h), ["datos_crudos/e2/x.csv"])
            self.assertEqual(len(h["datos_crudos/e2/x.csv"]), 64)


if __name__ == "__main__":
    unittest.main()
