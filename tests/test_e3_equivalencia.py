"""Huellas de referencia de las salidas del pipeline (E3).

Historial de las huellas:

- Paso 4 (optimización): Plata, reducido, cuarentena y reporte eran idénticos
  byte a byte al código del tag ``e2`` (commit ``66045c8``). Huellas de
  entonces: plata ``f987a8c0…``, reducido ``b74650cf…``, reporte ``6e483a0c…``.
- Paso 5 (reducción de errores): las filas limitadas por stock ya no se marcan
  como atípicas de consumo ni se winsorizan. Cambian Plata, reducido y reporte;
  la cuarentena es la misma. Ver ``docs/E3/optimizacion.md``.

Si esta prueba falla sin un cambio de comportamiento intencional y documentado,
hay que corregir el código, no actualizar la huella.
"""

from __future__ import annotations

import csv
import hashlib
import tempfile
import unittest
from pathlib import Path

import numpy as np

from src.generar_sintetico import generar
import pandas as pd

from src.preprocesar_inventario import (
    COLUMNAS_ENTRADA,
    _preparar_csv_temporal,
    ejecutar,
)

# Valores corruptos que ejercitan todas las reglas de validación.
VALORES_RAROS = [
    "", " ", "-3", "abc", "1.5", " 7 ", "2026-13-01", "20260701", "X",
    "99999999999999999999999", "0", "2", "None", "+5", "05",
]
COLUMNAS_CORRUPTIBLES = [c for c in COLUMNAS_ENTRADA if c != "es_sintetico"]

ESPERADO = {
    "plata": "4daeecb8467e58a30f1c3aefcb053ad6986ad448dc80866fe97a66016aed0670",
    "reducido": "30baf83d232baec04dd37225b27dc157ba2ac5787c6ee3515ba07c6e72fdff2f",
    "cuarentena": "e265e0a57a24bb6795320a7b46479d66f52132ea5350bea761f8d18be5a65ead",
    "reporte": "e76cc47686fe60413b48741eaf2aff9e777a97c2a66d512b72549b6ba3c5b819",
}


def construir_entrada(destino: Path) -> Path:
    """Inventario real simulado (es_sintetico=0) con defectos deterministas."""
    filas, _ = generar(seed=7, dias=15, unidades=("U01", "U02", "U03"))
    filas = [{c: str(f[c]) for c in COLUMNAS_ENTRADA} for f in filas]
    for fila in filas:
        fila["es_sintetico"] = "0"
    rng = np.random.default_rng(2026)
    for _ in range(120):
        i = int(rng.integers(len(filas)))
        columna = COLUMNAS_CORRUPTIBLES[int(rng.integers(len(COLUMNAS_CORRUPTIBLES)))]
        filas[i][columna] = VALORES_RAROS[int(rng.integers(len(VALORES_RAROS)))]
    filas += [dict(filas[int(i)]) for i in rng.integers(len(filas), size=6)]

    entrada = destino / "entrada" / "inventario.csv"
    entrada.parent.mkdir(parents=True)
    with entrada.open("w", encoding="utf-8", newline="") as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=COLUMNAS_ENTRADA, lineterminator="\n")
        escritor.writeheader()
        escritor.writerows(filas)
    return entrada


def huellas(ejecutar_fn, destino: Path) -> dict[str, str]:
    """Corre el pipeline y devuelve el SHA-256 de cada salida."""
    entrada = construir_entrada(destino)
    salida = destino / "salida"
    rutas = {
        "plata": salida / "plata.csv",
        "reducido": salida / "reducido.csv",
        "cuarentena": salida / "cuarentena.csv",
        "reporte": salida / "reporte.json",
    }
    ejecutar_fn(entrada=entrada, fuente="real", **rutas)
    resultado = {}
    for nombre, ruta in rutas.items():
        datos = ruta.read_bytes()
        if nombre == "reporte":  # contiene rutas absolutas temporales
            datos = datos.replace(str(destino).encode(), b"<TMP>")
        resultado[nombre] = hashlib.sha256(datos).hexdigest()
    return resultado


class EquivalenciaE3Test(unittest.TestCase):
    def test_salidas_coinciden_con_referencia(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            obtenido = huellas(ejecutar, Path(tmp))
        self.assertEqual(obtenido, ESPERADO)

    def test_csv_por_bloques_igual_a_pandas(self) -> None:
        """Flotantes raros, NaN y varios bloques dan los mismos bytes."""
        valores = [0.1, -0.0, 1e-7, 123456789.1234567, float("nan"),
                   float("inf"), -float("inf"), 2.5, -3.0000005]
        n = 45_123  # más de dos bloques de escritura
        df = pd.DataFrame({
            "texto": [f"a,{i}" if i % 7 == 0 else f"b{i}" for i in range(n)],
            "entero": range(n),
            "flotante": [valores[i % len(valores)] for i in range(n)],
        })
        with tempfile.TemporaryDirectory() as tmp:
            for datos in (df, df.iloc[0:0]):
                destino = Path(tmp) / f"nuevo_{len(datos)}.csv"
                temporal = _preparar_csv_temporal(datos, destino)
                referencia = Path(tmp) / f"ref_{len(datos)}.csv"
                datos.to_csv(referencia, index=False, encoding="utf-8",
                             lineterminator="\n", float_format="%.6f")
                self.assertEqual(temporal.read_bytes(), referencia.read_bytes())


if __name__ == "__main__":
    unittest.main()
