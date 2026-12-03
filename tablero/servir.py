"""Sirve el tablero estático de E3 en http://localhost:8000/tablero/.

Si faltan las salidas de E3 (datos_oro/ no se versiona), primero corre el pipeline
offline y determinista:
    generar_sintetico.py -> preprocesar_inventario.py -> e3/multivariado.py

Uso (desde cualquier carpeta):
    python tablero/servir.py                 # regenera solo si faltan
    python tablero/servir.py --regenerar     # fuerza regenerar
    python tablero/servir.py --puerto 8080 --sin-navegador
"""

from __future__ import annotations

import argparse
import functools
import http.server
import subprocess
import sys
import webbrowser
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SALIDAS = RAIZ / "datos_oro" / "e3"
REQUERIDOS = [
    "resultados_e3.json",
    "pca_puntajes.csv",
    "matriz_multivariada.csv",
    "pca_varianza.csv",
    "pca_cargas.csv",
]
PIPELINE = [
    ["src/generar_sintetico.py", "--seed", "42"],
    ["src/preprocesar_inventario.py", "--input", "datos_crudos/inventario_turno_sintetico.csv"],
    ["src/e3/multivariado.py"],
]


def faltantes() -> list[str]:
    return [n for n in REQUERIDOS if not (SALIDAS / n).is_file()]


def regenerar() -> None:
    for paso in PIPELINE:
        print(f"→ python {' '.join(paso)}", flush=True)
        r = subprocess.run([sys.executable, *paso], cwd=RAIZ)
        if r.returncode != 0:
            sys.exit(
                f"\nFalló: python {' '.join(paso)} (código {r.returncode}).\n"
                "Revisa que instalaste las dependencias: pip install -r requirements-e3.txt"
            )


class Manejador(http.server.SimpleHTTPRequestHandler):
    def end_headers(self) -> None:
        # Que el navegador siempre lea las salidas más recientes.
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def log_message(self, formato: str, *args) -> None:  # silencia el log por petición
        pass


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--puerto", type=int, default=8000)
    ap.add_argument("--regenerar", action="store_true", help="vuelve a correr el pipeline aunque existan las salidas")
    ap.add_argument("--sin-navegador", action="store_true", help="no abrir el navegador")
    args = ap.parse_args()

    if args.regenerar or faltantes():
        motivo = "forzado" if args.regenerar else f"faltan {', '.join(faltantes())}"
        print(f"Regenerando salidas de E3 ({motivo})…")
        regenerar()

    url = f"http://localhost:{args.puerto}/tablero/"
    servidor = http.server.ThreadingHTTPServer(
        ("127.0.0.1", args.puerto), functools.partial(Manejador, directory=str(RAIZ))
    )
    print(f"Tablero en {url}  (Ctrl+C para detener)")
    if not args.sin_navegador:
        webbrowser.open(url)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nDetenido.")


if __name__ == "__main__":
    main()
