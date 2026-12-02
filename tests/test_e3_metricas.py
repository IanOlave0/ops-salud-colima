# tests/test_e3_metricas.py
import unittest
import pandas as pd
from src.e3.evaluar_errores import calcular_metricas

class TestMetricasE3(unittest.TestCase):
    def setUp(self):
        self.df_verdad = pd.DataFrame({
            "unidad_id": [1, 1, 2],
            "fecha": ["2026-01-01", "2026-01-02", "2026-01-01"],
            "turno": ["M", "M", "V"],
            "insumo_id": ["A", "A", "B"],
            "consumo": [10, 20, 15],
            "personal_disponible": [5, 4, 3],
            "pacientes_atendidos": [10, 20, 15]
        })
        
        # En plata, el registro 2 fue imputado (18 en vez de 20)
        # El registro 2 tiene pacientes_atendidos=50 (comparado con 20 real, es un atípico)
        # El registro 3 tiene atipico_consumo=1 (Falso positivo, porque el generador no inyecta ahí)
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
            "atipico_pacientes": [0, 1, 0],
            "atipico_consumo": [0, 0, 1]  # Falso positivo inyectado
        })

        self.df_cuarentena = pd.DataFrame({
            "unidad_id": [2],
            "fecha": ["2026-01-01"],
            "turno": ["V"],
            "insumo_id": ["B"]
        })

    def test_mae_rmse(self):
        m = calcular_metricas(self.df_verdad, self.df_plata, self.df_cuarentena)
        self.assertEqual(m["mae_consumo"], 2.0)
        self.assertEqual(m["rmse_consumo"], 2.0)
        self.assertEqual(m["mae_personal"], 0.0)

    def test_atipicos(self):
        m = calcular_metricas(self.df_verdad, self.df_plata, self.df_cuarentena)
        # Verdad: 20 != 50 -> Es atípico. Plata: atipico_pacientes=1.
        self.assertEqual(m["precision_atipicos"], 1.0)
        self.assertEqual(m["recall_atipicos"], 1.0)
        self.assertEqual(m["f1_atipicos"], 1.0)
        # Falsos positivos de consumo: 1 de 3 filas
        self.assertEqual(m["fp_atipico_consumo"], 1)
        self.assertAlmostEqual(m["tasa_fp_atipico_consumo"], 0.3333, places=4)

    def test_cuarentena_fp(self):
        m = calcular_metricas(self.df_verdad, self.df_plata, self.df_cuarentena)
        self.assertEqual(m["fp_cuarentena"], 1)

if __name__ == "__main__":
    unittest.main()