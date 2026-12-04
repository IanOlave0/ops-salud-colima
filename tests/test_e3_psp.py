"""Pruebas de los registros PSP (offline, sin depender del historial real de Git)."""

from __future__ import annotations

import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from src.e3 import psp

TZ = timezone(timedelta(hours=-6))


def _c(h, autor, hh, mm, asunto, dia=23):
    return psp.Commit(h, autor, datetime(2026, 11, dia, hh, mm, tzinfo=TZ), asunto)


class TestSesiones(unittest.TestCase):
    def test_agrupa_por_hueco_y_persona(self):
        commits = [
            _c("a", "IanOlave0", 10, 0, "feat: x"),
            _c("b", "IanOlave0", 11, 0, "fix: y"),        # 60 min: misma sesión
            _c("c", "IanOlave0", 13, 0, "docs: z"),       # 120 min: sesión nueva
            _c("d", "Carlos Apellido", 10, 30, "feat: w"),
            _c("e", "github-actions[bot]", 10, 40, "datos(bronce): x"),
        ]
        s = psp.sesiones(commits)
        self.assertEqual([[c.hash for c in g] for g in s["ian"]], [["a", "b"], ["c"]])
        self.assertEqual([[c.hash for c in g] for g in s["carlos"]], [["d"]])

    def test_minutos_por_commit(self):
        grupos = psp.sesiones([_c("a", "IanOlave0", 10, 0, "feat: x"),
                               _c("b", "IanOlave0", 10, 45, "fix: y")])["ian"]
        filas = psp.filas_tiempo(grupos)
        self.assertEqual([f["minutos"] for f in filas], [psp.MIN_PREVIOS, 45])
        self.assertEqual(filas[0]["inicio"], "09:30")
        self.assertEqual(filas[1]["fase"], "pruebas")
        self.assertTrue(all(f["origen"] == "reconstruido_git" for f in filas))

    def test_autor_desconocido_falla(self):
        with self.assertRaises(ValueError):
            psp.sesiones([_c("a", "Alguien", 10, 0, "feat: x")])


class TestMapeos(unittest.TestCase):
    def test_fase_de_commit(self):
        casos = {
            "feat(e3): x": "codigo", "perf(e3): x": "codigo", "fix(e2): x": "pruebas",
            "docs: x": "documentacion", "ci: x": "entorno", "chore: x": "entorno",
            "datos(e2): x": "codigo", "datos(bronce): x": "entorno",
            "documentacion completa": "documentacion",
        }
        for asunto, fase in casos.items():
            self.assertEqual(psp.fase_de_commit(asunto), fase, asunto)

    def test_entrega_de(self):
        self.assertEqual(psp.entrega_de(date(2026, 11, 9)), "e0")
        self.assertEqual(psp.entrega_de(date(2026, 11, 13)), "e1")
        self.assertEqual(psp.entrega_de(date(2026, 11, 23)), "e2")
        self.assertEqual(psp.entrega_de(date(2026, 11, 30)), "e2")
        self.assertEqual(psp.entrega_de(date(2026, 12, 1)), "e3")


class TestMigracion(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_formato_viejo_sin_perder_filas_ni_comas(self):
        (self.d / "tiempo-carlos.csv").write_text(
            "fecha,fase,horas,descripcion\n"
            "2026-11-09,Análisis,0.5,Revisión de coherencia entre propuesta, entrevista y plan\n"
            "2026-11-09,Documentación,2.0,Reescritura\n", encoding="utf-8")
        (self.d / "tiempo-ian.csv").write_text(
            "fecha,actividad,minutos,nota\n"
            "2026-11-09,Extractor de clima (Open-Meteo),20,Agregacion semanal\n", encoding="utf-8")
        (self.d / "defectos-carlos.csv").write_text(
            "fecha,numero,tipo,fase_inyeccion,fase_remocion,tiempo_fix,descripcion\n"
            "2026-11-09,1,10,Documentación,Documentación,20,Archivos, no coincidian\n",
            encoding="utf-8")
        (self.d / "defectos-ian.csv").write_text(
            "fecha,fase,tipo,descripcion,causa,severidad,minutos_correccion\n"
            "2026-11-09,extraccion,parser,Fallaban semanas,Espacios en nombres,alta,25\n",
            encoding="utf-8")

        cambiados = psp.migrar(self.d)
        self.assertEqual(len(cambiados), 4)
        self.assertEqual(psp.migrar(self.d), [])  # idempotente

        cols, t = psp.leer_csv(self.d / "tiempo-carlos.csv")
        self.assertEqual(cols, psp.COLUMNAS_TIEMPO)
        self.assertEqual([r["minutos"] for r in t], ["30", "120"])
        self.assertEqual(t[0]["actividad"], "Revisión de coherencia entre propuesta, entrevista y plan")
        self.assertEqual(t[0]["fase"], "planeacion")

        _, ti = psp.leer_csv(self.d / "tiempo-ian.csv")
        self.assertEqual(ti[0]["fase"], "codigo")
        self.assertEqual(ti[0]["origen"], "declarado")

        _, dc = psp.leer_csv(self.d / "defectos-carlos.csv")
        self.assertEqual(dc[0]["tipo"], "documentacion")
        self.assertEqual(dc[0]["descripcion"], "Archivos, no coincidian")

        _, di = psp.leer_csv(self.d / "defectos-ian.csv")
        self.assertEqual(di[0]["tipo"], "datos")
        self.assertEqual(di[0]["numero"], "1")
        self.assertIn("Espacios en nombres", di[0]["descripcion"])


class TestResumen(unittest.TestCase):
    def test_metricas(self):
        tiempo = [
            {"entrega": "e3", "minutos": "90", "fase": "codigo", "origen": "declarado"},
            {"entrega": "e3", "minutos": "30", "fase": "pruebas", "origen": "reconstruido_git"},
        ]
        defectos = [
            {"entrega": "e3", "tipo": "funcion", "fase_introducido": "codigo",
             "fase_eliminado": "revision", "minutos_correccion": "10", "defecto_origen": ""},
            {"entrega": "e3", "tipo": "datos", "fase_introducido": "codigo",
             "fase_eliminado": "pruebas", "minutos_correccion": "", "defecto_origen": "1"},
            {"entrega": "e3", "tipo": "funcion", "fase_introducido": "diseno",
             "fase_eliminado": "pruebas", "minutos_correccion": "20", "defecto_origen": ""},
        ]
        r = psp.resumir_persona(tiempo, defectos)["e3"]
        self.assertEqual(r["minutos"], 120)
        self.assertEqual(r["pct_reconstruido"], 0.25)
        self.assertEqual(r["defectos_por_hora"], 1.5)
        self.assertAlmostEqual(r["yield_antes_de_pruebas"], 0.333)
        self.assertEqual(r["minutos_correccion_medio"], 15.0)
        self.assertEqual(r["defectos_con_minutos"], 2)
        self.assertEqual(r["defectos_por_tipo"], {"datos": 1, "funcion": 2})
        self.assertEqual(r["defectos_inducidos_por_correccion"], 1)
        self.assertIsNone(psp.resumir_persona([], [])["e1"]["yield_antes_de_pruebas"])


if __name__ == "__main__":
    unittest.main()
