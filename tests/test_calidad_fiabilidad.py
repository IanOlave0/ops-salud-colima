"""Pruebas del cálculo de fiabilidad y disponibilidad (sin red ni gh)."""

from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone

from src.calidad import fiabilidad as f

UTC = timezone.utc


def _run(dia: int, hora: int, conclusion: str = "success", mes: int = 11) -> dict:
    t = datetime(2026, mes, dia, hora, 0, tzinfo=UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {"createdAt": t, "startedAt": t, "updatedAt": t, "status": "completed",
            "event": "schedule", "conclusion": conclusion}


class TestFiabilidad(unittest.TestCase):
    def test_sin_fallas_disponibilidad_completa(self):
        bit = {"corte": "2026-11-14T00:00:00Z",
               "ejecuciones": [_run(10, 20), _run(11, 20), _run(12, 20), _run(13, 20)]}
        r = f.calcular(bit)
        e1 = r["ventanas"]["e1"]
        self.assertEqual(e1["fallas"], 0)
        self.assertEqual(e1["disponibilidad"], 1.0)
        self.assertEqual(e1["ranuras_medibles"], 3)
        self.assertIsNone(e1["mtbf_h"])
        self.assertEqual(r["fallas"], [])

    def test_ranura_perdida_cuenta_caida_hasta_la_siguiente_exitosa(self):
        # La ranura del 11 vence el 12 a las 13:00; la siguiente exitosa es el 12 a las 15:00.
        bit = {"corte": "2026-11-14T00:00:00Z",
               "ejecuciones": [_run(10, 20), _run(11, 20, "failure"), _run(12, 15),
                               _run(13, 14)]}
        e1 = f.calcular(bit)["ventanas"]["e1"]
        self.assertEqual(e1["fallas"], 1)
        self.assertEqual(e1["horas_caidas"], 2.0)
        self.assertEqual(e1["mttr_h"], 2.0)
        self.assertAlmostEqual(e1["disponibilidad"], (59 - 2) / 59, places=4)
        self.assertEqual(e1["tasa_exito_ejecucion"], 0.75)
        self.assertAlmostEqual(e1["mtbf_h"] / (e1["mtbf_h"] + e1["mttr_h"]),
                               e1["disponibilidad"], places=3)

    def test_ejecucion_fallida_no_atiende_la_ranura(self):
        ej = f.cargar_ejecuciones({"ejecuciones": [_run(10, 20, "failure")]})
        ev = f.evaluar(ej, datetime(2026, 11, 12, tzinfo=UTC))
        self.assertEqual(ev["detalle"][0]["estado"], "falla")

    def test_ranura_con_plazo_vigente_no_es_falla(self):
        ev = f.evaluar([], datetime(2026, 11, 10, 18, tzinfo=UTC))
        self.assertEqual([d["estado"] for d in ev["detalle"]], ["en_plazo"])

    def test_ejecucion_en_curso_se_ignora(self):
        r = _run(10, 20)
        r["status"] = "in_progress"
        self.assertEqual(f.cargar_ejecuciones({"ejecuciones": [r]}), [])

    def test_ventana_de_14_dias(self):
        corte = f.PRIMERA_RANURA + timedelta(days=30)
        ejec = [_run(10, 20)]
        dia = f.PRIMERA_RANURA
        while dia < corte:
            dia += timedelta(days=1)
            ejec.append({**_run(1, 20), "createdAt": (dia + timedelta(hours=7)).isoformat(),
                         "startedAt": (dia + timedelta(hours=7)).isoformat(),
                         "updatedAt": (dia + timedelta(hours=7)).isoformat()})
        r = f.calcular({"corte": corte.isoformat(), "ejecuciones": ejec})
        self.assertEqual(r["ventanas"]["ultimos_14_dias"]["horas_observadas"], 336.0)
        self.assertEqual(r["ventanas"]["completa"]["fallas"], 0)


if __name__ == "__main__":
    unittest.main()
