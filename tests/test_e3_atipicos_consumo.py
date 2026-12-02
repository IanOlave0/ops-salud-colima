"""Paso 5 de E3: el consumo limitado por stock no es un atípico de captura."""

from __future__ import annotations

import unittest

import pandas as pd

from src.preprocesar_inventario import _limitadas_por_stock, _tratar_atipicos


def _grupo(consumos: list[int], desabasto: list[int], existencia_final: list[int]) -> pd.DataFrame:
    n = len(consumos)
    return pd.DataFrame({
        "unidad_id": ["U01"] * n,
        "insumo_id": ["INS01"] * n,
        "turno": ["M"] * n,
        "consumo": consumos,
        "pacientes_atendidos": [40] * n,
        "desabasto": desabasto,
        "existencia_final": existencia_final,
    })


class AtipicosConsumoE3Test(unittest.TestCase):
    def test_desabasto_no_se_marca_ni_se_winsoriza(self) -> None:
        consumos = [18, 19, 20, 17, 18, 21, 19, 18, 20, 0]
        df = _grupo(consumos, [0] * 9 + [1], [100] * 9 + [0])
        salida, detalle = _tratar_atipicos(df)
        self.assertEqual(int(salida["atipico_consumo"].iloc[-1]), 0)
        self.assertEqual(salida["consumo_analisis"].iloc[-1], 0.0)
        self.assertEqual(detalle["consumo"]["n_excluidas"], 1)

    def test_stock_final_cero_tambien_se_excluye(self) -> None:
        df = _grupo([18, 19, 20, 17, 18, 21, 19, 18, 20, 2], [0] * 10, [100] * 9 + [0])
        self.assertEqual(_limitadas_por_stock(df).tolist(), [False] * 9 + [True])
        salida, _ = _tratar_atipicos(df)
        self.assertEqual(int(salida["atipico_consumo"].iloc[-1]), 0)

    def test_consumo_bajo_con_stock_sigue_siendo_atipico(self) -> None:
        """Sin falta de insumo, un consumo anómalo se sigue marcando."""
        df = _grupo([18, 19, 20, 17, 18, 21, 19, 18, 20, 0], [0] * 10, [100] * 10)
        salida, _ = _tratar_atipicos(df)
        self.assertEqual(int(salida["atipico_consumo"].iloc[-1]), 1)
        self.assertGreater(salida["consumo_analisis"].iloc[-1], 0.0)

    def test_pacientes_no_cambia(self) -> None:
        df = _grupo([18, 19, 20, 17, 18, 21, 19, 18, 20, 0], [0] * 9 + [1], [100] * 9 + [0])
        df["pacientes_atendidos"] = [40, 41, 39, 42, 40, 38, 41, 40, 39, 400]
        salida, detalle = _tratar_atipicos(df)
        self.assertEqual(int(salida["atipico_pacientes"].iloc[-1]), 1)
        self.assertEqual(detalle["pacientes_atendidos"]["exclusion"], "ninguna")


if __name__ == "__main__":
    unittest.main()
