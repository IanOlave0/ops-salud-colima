# tests/test_e3_metricas.py
import unittest
import pandas as pd
from src.e3.evaluar_errores import calcular_metricas

class TestMetricasE3(unittest.TestCase):
    def setUp(self):
        # NOTA: Aseguramos que TODOS los dataframes tengan las 4 llaves
        self.df_verdad = pd.DataFrame({
            "unidad_id": [1, 1, 2],
            "fecha": ["2026-01-01", "2026-01-02", "2026-01-01"],
            "turno": ["M", "M", "V"],
            "insumo_id": ["A", "A", "B"],
            "consumo": [10, 20, 15],
            "personal_disponible": [5, 4, 3],
            "pacientes_atendidos": [10, 20, 15]
        })
        
        self.df_plata = pd.DataFrame({
            "unidad_id": [1, 1, 2],
            "fecha": ["2026-01-01", "2026-01-02", "2026-01-01"],
            "turno": ["M", "M", "V"],
            "insumo_id": ["A", "A", "B"],
            "consumo": [10, 18, 15],
            "personal_disponible": [5, 4, 3],
            "pacientes_atendidos": [10, 50, 15],
            "imputado_consumo": [0, 1, 0],
            "imputado_personal": [0, 0, 0],
            "atipico_pacientes": [0, 1, 0]
        })

        self.df_cuarentena = pd.DataFrame({
            "unidad_id": [2],
            "fecha": ["2026-01-01"],
            "turno": ["V"],
            "insumo_id": ["B"]
        })

    def test_mae_rmse(self):
        m = calcular_metricas(self.df_verdad, self.df_plata, self.df_cuarentena)
        # MAE: |20 - 18| / 1 = 2.0
        self.assertEqual(m["mae_consumo"], 2.0)
        self.assertEqual(m["rmse_consumo"], 2.0)
        self.assertEqual(m["mae_personal"], 0.0)

    def test_atipicos(self):
        m = calcular_metricas(self.df_verdad, self.df_plata, self.df_cuarentena)
        # Verdad: pacientes=40 > 20*2 -> Es atípico. Plata: atipico_pacientes=1.
        self.assertEqual(m["precision_atipicos"], 1.0)
        self.assertEqual(m["recall_atipicos"], 1.0)
        self.assertEqual(m["f1_atipicos"], 1.0)

    def test_cuarentena_fp(self):
        m = calcular_metricas(self.df_verdad, self.df_plata, self.df_cuarentena)
        # Como en sintéticos no debería haber inválidos, el registro en cuarentena es FP
        self.assertEqual(m["fp_cuarentena"], 1)

if __name__ == "__main__":
    unittest.main()