"""Dataset publicado de E3: candados de privacidad, columnas e integridad."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import pandas as pd

from src.e3.publicar_dataset import (
    COLUMNAS,
    DATASET,
    INVENTARIO,
    ErrorPublicacion,
    generar,
    publicar,
    sha256,
    verificar_columnas,
    verificar_inventario,
)


class CandadosDatasetTest(unittest.TestCase):
    def test_rechaza_inventario_no_sintetico_sin_escribir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            real = pd.read_csv(INVENTARIO, dtype=str, keep_default_na=False)
            real["es_sintetico"] = "0"
            entrada = tmp / "entrada" / "inventario.csv"
            entrada.parent.mkdir()
            real.to_csv(entrada, index=False, lineterminator="\n")
            destino = tmp / "dataset"
            with self.assertRaises(ErrorPublicacion):
                publicar(inventario=entrada, dataset=destino)
            self.assertEqual(list(destino.iterdir()), [])

    def test_rechaza_cuarentena_no_vacia(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ruta = Path(tmp) / "inv.csv"
            pd.DataFrame({"es_sintetico": ["1"], "fuente": ["sintetico"]}).to_csv(ruta, index=False)
            with self.assertRaises(ErrorPublicacion):
                verificar_inventario(ruta, {"filas_cuarentena": 3})
            verificar_inventario(ruta, {"filas_cuarentena": 0})

    def test_rechaza_columnas_no_revisadas(self) -> None:
        nombre = "farmacias_municipio.csv"
        with tempfile.TemporaryDirectory() as tmp:
            ruta = Path(tmp) / nombre
            pd.DataFrame(columns=COLUMNAS[nombre] + ["telefono"]).to_csv(ruta, index=False)
            with self.assertRaises(ErrorPublicacion):
                verificar_columnas(nombre, ruta)
            pd.DataFrame(columns=COLUMNAS[nombre]).to_csv(ruta, index=False)
            verificar_columnas(nombre, ruta)


class IntegridadDatasetTest(unittest.TestCase):
    def setUp(self) -> None:
        self.manifiesto = json.loads((DATASET / "manifest.json").read_text(encoding="utf-8"))

    def test_archivos_coinciden_con_manifiesto(self) -> None:
        for nombre, datos in self.manifiesto["archivos"].items():
            ruta = DATASET / nombre
            self.assertEqual(sha256(ruta), datos["sha256"], f"{nombre} se editó a mano")
            self.assertEqual(pd.read_csv(ruta, nrows=0).columns.tolist(), COLUMNAS[nombre])

    def test_inventario_publicado_es_sintetico(self) -> None:
        df = pd.read_csv(DATASET / "inventario_turno_sintetico.csv")
        self.assertEqual(set(df["es_sintetico"]), {1})
        self.assertEqual(set(df["fuente"]), {"sintetico"})

    def test_inventario_se_regenera_igual(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tablas = generar(Path(tmp))
            self.assertEqual(
                sha256(tablas["inventario_turno_sintetico.csv"]),
                self.manifiesto["archivos"]["inventario_turno_sintetico.csv"]["sha256"],
            )


if __name__ == "__main__":
    unittest.main()
