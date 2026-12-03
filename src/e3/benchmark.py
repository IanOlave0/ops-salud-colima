#!/usr/bin/env python3
"""Benchmark reproducible del pipeline E1 de inventario (E3, optimización medida).

Mide tiempo de ejecución y memoria pico de ``preprocesar_inventario.ejecutar``
sobre entradas sintéticas de varios tamaños. Cada repetición corre en un
subproceso nuevo para que la memoria y las cachés no se arrastren entre
corridas. La memoria pico es ``VmHWM`` de ``/proc/self/status`` (Linux), que
incluye el intérprete, pandas y los datos. ``--src`` permite medir cualquier versión del código (p. ej. un
worktree del tag ``e2``) con las **mismas** entradas.

Además del tiempo y la memoria, registra el SHA-256 de cada salida (Plata,
reducido, cuarentena y reporte normalizado). Así se puede comprobar que una
optimización no cambió los resultados.

Uso:
    python src/e3/benchmark.py --version e3
    python src/e3/benchmark.py --version e2 --src /ruta/worktree-e2/src
"""

from __future__ import annotations

import argparse
import json
import platform
import statistics
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))

from src.generar_sintetico import escribir, generar  # noqa: E402

SALIDA_POR_DEFECTO = RAIZ / "docs" / "E3" / "benchmark"

# nombre -> (número de unidades, días). 5 insumos × 3 turnos por día.
TAMANOS: dict[str, tuple[int, int]] = {
    "base": (2, 120),  # dataset sintético publicado: 3 600 filas
    "forma_real": (4, 61),  # 4 UMF, septiembre-octubre: 3 660 filas
    "x10": (20, 120),  # 36 000 filas
    "x60": (120, 120),  # 216 000 filas
}

# Funciones de primer nivel que llama ``ejecutar``; sirven para el desglose.
ETAPAS = (
    "_leer_entrada",
    "_verificar_procedencia",
    "_validar_y_separar",
    "_imputar",
    "_tratar_atipicos",
    "_transformar",
    "exigir_plata",
    "_diagnostico_mecanismos",
    "_preparar_csv_temporal",
    "_publicar_temporales",
)

# Código del subproceso: importa la versión indicada, corre y mide.
HIJO = r"""
import cProfile, hashlib, io, json, pstats, resource, sys, time
from pathlib import Path

src, entrada, destino, perfilar = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4] == "1"
# Configuración opcional del intérprete (experimento factorial de E2):
# {"copy_on_write": bool, "gc_desactivado": bool}. Sin ella no cambia nada.
config = json.loads(sys.argv[5]) if len(sys.argv) > 5 else {}
sys.path.insert(0, src)
import gc
import pandas as pd
if config.get("copy_on_write"):
    pd.set_option("mode.copy_on_write", True)
import preprocesar_inventario as m

destino = Path(destino)
rutas = {
    "plata": destino / "plata.csv",
    "reducido": destino / "reducido.csv",
    "cuarentena": destino / "cuarentena.csv",
    "reporte": destino / "reporte.json",
}
def memoria_kb(campo):
    # VmHWM/VmRSS de /proc se reinician con exec; ru_maxrss en Linux hereda
    # el pico del proceso padre y inflaría la medición.
    try:
        for linea in open("/proc/self/status", encoding="ascii"):
            if linea.startswith(campo + ":"):
                return int(linea.split()[1])
    except OSError:
        pass
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss

rss_import_kb = memoria_kb("VmHWM")

perfil = cProfile.Profile() if perfilar else None
if config.get("gc_desactivado"):
    gc.collect()
    gc.disable()
t0 = time.perf_counter()
if perfil:
    perfil.enable()
m.ejecutar(entrada=Path(entrada), **rutas)
if perfil:
    perfil.disable()
segundos = time.perf_counter() - t0
gc.enable()
rss_pico_kb = memoria_kb("VmHWM")

def sha(ruta):
    return hashlib.sha256(Path(ruta).read_bytes()).hexdigest()

# El reporte incluye rutas absolutas; se normalizan antes de hashear.
texto = rutas["reporte"].read_text(encoding="utf-8")
texto = texto.replace(str(Path(entrada).parent), "<ENTRADA>").replace(str(destino), "<DESTINO>")
salida = {
    "segundos": segundos,
    "rss_import_mb": rss_import_kb / 1024,
    "rss_pico_mb": rss_pico_kb / 1024,
    "sha256": {
        "plata": sha(rutas["plata"]),
        "reducido": sha(rutas["reducido"]),
        "cuarentena": sha(rutas["cuarentena"]),
        "reporte": hashlib.sha256(texto.encode("utf-8")).hexdigest(),
    },
}
if perfil:
    etapas = {}
    for (archivo, _, funcion), datos in pstats.Stats(perfil, stream=io.StringIO()).stats.items():
        if archivo.endswith("preprocesar_inventario.py"):
            etapas[funcion] = etapas.get(funcion, 0.0) + datos[3]
    salida["etapas_cumtime_s"] = etapas
print(json.dumps(salida))
"""


def preparar_entrada(directorio: Path, unidades: int, dias: int) -> Path:
    """Genera el sintético y su reporte de procedencia junto al CSV."""
    ids = tuple(f"U{i:03d}" if unidades > 99 else f"U{i:02d}" for i in range(1, unidades + 1))
    filas, meta = generar(seed=42, inicio=date(2026, 7, 1), dias=dias, unidades=ids)
    entrada = directorio / "inventario_turno_sintetico.csv"
    escribir(filas, meta, salida=entrada)
    return entrada


def correr(src: Path, entrada: Path, destino: Path, perfilar: bool = False,
           config: dict[str, bool] | None = None) -> dict[str, Any]:
    destino.mkdir(parents=True, exist_ok=True)
    argumentos = [sys.executable, "-I", "-c", HIJO, str(src), str(entrada), str(destino),
                  "1" if perfilar else "0"]
    if config:
        argumentos.append(json.dumps(config))
    proceso = subprocess.run(
        argumentos,
        capture_output=True,
        text=True,
        check=False,
    )
    if proceso.returncode != 0:
        raise RuntimeError(f"El pipeline falló ({entrada}):\n{proceso.stderr[-2000:]}")
    return json.loads(proceso.stdout.strip().splitlines()[-1])


def medir(src: Path, nombre: str, repeticiones: int, perfilar: bool) -> dict[str, Any]:
    unidades, dias = TAMANOS[nombre]
    with tempfile.TemporaryDirectory(prefix=f"bench_{nombre}_") as tmp:
        tmp_path = Path(tmp)
        entrada = preparar_entrada(tmp_path / "entrada", unidades, dias)
        filas = sum(1 for _ in entrada.open(encoding="utf-8")) - 1
        correr(src, entrada, tmp_path / "calentamiento")
        corridas = [correr(src, entrada, tmp_path / f"r{i}") for i in range(repeticiones)]
        resultado: dict[str, Any] = {
            "filas": filas,
            "unidades": unidades,
            "dias": dias,
            "repeticiones": repeticiones,
            "segundos": [round(c["segundos"], 4) for c in corridas],
            "segundos_mediana": round(statistics.median(c["segundos"] for c in corridas), 4),
            "rss_pico_mb_mediana": round(statistics.median(c["rss_pico_mb"] for c in corridas), 1),
            "rss_import_mb_mediana": round(statistics.median(c["rss_import_mb"] for c in corridas), 1),
            "sha256": corridas[0]["sha256"],
            "deterministico": all(c["sha256"] == corridas[0]["sha256"] for c in corridas),
        }
        if perfilar:
            perfil = correr(src, entrada, tmp_path / "perfil", perfilar=True)
            resultado["etapas_cumtime_s"] = {
                etapa: round(perfil["etapas_cumtime_s"].get(etapa, 0.0), 4) for etapa in ETAPAS
            }
            resultado["segundos_con_perfilador"] = round(perfil["segundos"], 4)
    return resultado


def entorno() -> dict[str, str]:
    import numpy
    import pandas

    return {
        "python": platform.python_version(),
        "pandas": pandas.__version__,
        "numpy": numpy.__version__,
        "sistema": f"{platform.system()} {platform.release()}",
        "procesador": platform.processor() or platform.machine(),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--version", required=True, help="etiqueta del resultado, p. ej. e2 o e3")
    parser.add_argument("--src", type=Path, default=RAIZ / "src", help="carpeta src/ de la versión a medir")
    parser.add_argument("--tamanos", default=",".join(TAMANOS), help="lista separada por comas")
    parser.add_argument("--repeticiones", type=int, default=5)
    parser.add_argument("--sin-perfil", action="store_true", help="omite la corrida con cProfile")
    parser.add_argument("--salida", type=Path, default=SALIDA_POR_DEFECTO)
    args = parser.parse_args(argv)

    src = args.src.resolve()
    if not (src / "preprocesar_inventario.py").is_file():
        parser.error(f"{src} no contiene preprocesar_inventario.py")
    nombres = [n.strip() for n in args.tamanos.split(",") if n.strip()]
    desconocidos = [n for n in nombres if n not in TAMANOS]
    if desconocidos:
        parser.error(f"tamaños desconocidos: {', '.join(desconocidos)}")

    resultados: dict[str, Any] = {}
    for nombre in nombres:
        print(f"[{args.version}] {nombre}...", file=sys.stderr, flush=True)
        resultados[nombre] = medir(src, nombre, args.repeticiones, not args.sin_perfil)
        r = resultados[nombre]
        print(
            f"  {r['filas']} filas · mediana {r['segundos_mediana']} s · "
            f"RSS pico {r['rss_pico_mb_mediana']} MB · determinístico={r['deterministico']}",
            file=sys.stderr,
            flush=True,
        )

    documento = {"version": args.version, "entorno": entorno(), "tamanos": resultados}
    args.salida.mkdir(parents=True, exist_ok=True)
    ruta_json = args.salida / f"{args.version}.json"
    ruta_json.write_text(json.dumps(documento, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    ruta_csv = args.salida / f"{args.version}.csv"
    with ruta_csv.open("w", encoding="utf-8", newline="\n") as f:
        f.write("version,tamano,filas,segundos_mediana,segundos_min,segundos_max,rss_pico_mb,rss_import_mb\n")
        for nombre, r in resultados.items():
            f.write(
                f"{args.version},{nombre},{r['filas']},{r['segundos_mediana']},"
                f"{min(r['segundos'])},{max(r['segundos'])},"
                f"{r['rss_pico_mb_mediana']},{r['rss_import_mb_mediana']}\n"
            )
    print(f"Resultados: {ruta_json} y {ruta_csv}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
