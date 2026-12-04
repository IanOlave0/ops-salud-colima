#!/usr/bin/env python3
"""Publica el dataset limpio de E3 en ``dataset/`` (sólo datos sintéticos o públicos).

Plata y Oro siguen fuera de Git para proteger datos reales. Este script corre las
etapas existentes en un directorio temporal y copia a ``dataset/`` una selección
fija de tablas:

- ``inventario_turno_sintetico.csv``: Plata del inventario sintético (semilla 42).
- ``colima_semanal.csv``: Plata pública (dengue DGE + clima Open-Meteo, Colima).
- ``farmacias_municipio.csv``: Oro E2 (DENUE + Marco Geoestadístico, INEGI).

Candados antes de escribir: todas las filas del inventario deben ser sintéticas,
su cuarentena debe estar vacía y las columnas de cada tabla deben ser exactamente
las esperadas. Si algo falla, ``dataset/`` no se toca.

Uso:
    python src/e3/publicar_dataset.py              # regenera dataset/
    python src/e3/publicar_dataset.py --verificar  # compara contra manifest.json
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any

import pandas as pd

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))

from src import integrar_publicos, preprocesar_inventario  # noqa: E402

DATASET = RAIZ / "dataset"
VERSION_DATASET = "e3"

CRUDOS = RAIZ / "datos_crudos"
INVENTARIO = CRUDOS / "inventario_turno_sintetico.csv"
DENGUE = CRUDOS / "dengue_estados_semanal.csv"
CLIMA = CRUDOS / "clima_ciudades_semanal.csv"
E2_CRUDOS = CRUDOS / "e2"
E2_ENTRADAS = {
    "snapshot": E2_CRUDOS / "denue_cuantificar_zona.csv",
    "metadata": E2_CRUDOS / "denue_snapshot.json",
    "marco": E2_CRUDOS / "marco_geoestadistico_zonas.geojson",
    "marco_metadata": E2_CRUDOS / "marco_snapshot.json",
}
CODIGO = [
    RAIZ / "src" / "preprocesar_inventario.py",
    RAIZ / "src" / "integrar_publicos.py",
    RAIZ / "src" / "e2" / "integrar_geoespacial.py",
    RAIZ / "src" / "e2" / "ejecutar_e2.py",
    Path(__file__).resolve(),
]

# Columnas publicables, fijas a propósito: una columna nueva en el pipeline no
# se publica hasta que alguien la revise y la agregue aquí.
COLUMNAS = {
    "inventario_turno_sintetico.csv": [
        "unidad_id", "fecha", "turno", "insumo_id", "insumo_nombre", "familia",
        "existencia_inicial", "entradas", "consumo", "existencia_final",
        "desabasto", "pacientes_atendidos", "personal_disponible", "es_sintetico",
        "fuente", "imputado_consumo", "imputado_personal", "atipico_pacientes",
        "atipico_consumo", "consumo_analisis", "pacientes_analisis",
        "consumo_minmax", "consumo_zscore", "pacientes_minmax",
        "pacientes_zscore", "jornada", "dias_cobertura", "nivel_stock",
    ],
    "colima_semanal.csv": [
        "anio", "semana", "entidad", "probables_2025", "probables_2026",
        "dng_2025", "dng_2026", "dcsa_dg_2025", "dcsa_dg_2026",
        "confirmados_2025", "confirmados_2026", "defunciones_2025",
        "defunciones_2026", "url", "extraido_en_dengue", "ciudad", "lat", "lon",
        "temp_media_c", "precipitacion_mm", "humedad_media_pct", "dias_lluvia",
        "dias_lluvia_intensa", "extraido_en_clima", "clima_disponible",
        "temp_media_c_imputado", "temp_media_c_analisis", "temp_media_c_minmax",
        "temp_media_c_zscore", "precipitacion_mm_imputado",
        "precipitacion_mm_analisis", "precipitacion_mm_minmax",
        "precipitacion_mm_zscore", "humedad_media_pct_imputado",
        "humedad_media_pct_analisis", "humedad_media_pct_minmax",
        "humedad_media_pct_zscore", "probables_2026_minmax",
        "probables_2026_zscore", "posible_atipico", "probables_2026_nuevos",
        "riesgo_dengue",
    ],
    "farmacias_municipio.csv": [
        "zona_codigo", "municipio", "pob_total", "farmacias_464111",
        "farmacias_464112", "farmacias_total", "estado_query", "area_km2",
        "farmacias_por_km2", "denue_edicion", "denue_query_id", "denue_sha256",
        "denue_zip_sha256", "denue_ingestado_en", "marco_version", "marco_sha256",
        "marco_fuente_sha256", "transformacion_version",
    ],
}
TABLAS_PUBLICAS = ("colima_semanal.csv", "farmacias_municipio.csv")


class ErrorPublicacion(RuntimeError):
    """El candado impidió publicar; ``dataset/`` no se modificó."""


def sha256(ruta: Path) -> str:
    return hashlib.sha256(Path(ruta).read_bytes()).hexdigest()


def _relativa(ruta: Path) -> str:
    return Path(ruta).resolve().relative_to(RAIZ).as_posix()


def verificar_inventario(ruta: Path, reporte: dict[str, Any]) -> None:
    """Candado: sólo inventario sintético, sin rechazos ocultos."""
    df = pd.read_csv(ruta, dtype=str, keep_default_na=False)
    marcas = set(df["es_sintetico"].str.strip())
    if marcas != {"1"}:
        raise ErrorPublicacion(
            "el inventario contiene filas no sintéticas (es_sintetico="
            f"{sorted(marcas)}); los datos reales nunca se publican"
        )
    fuentes = set(df["fuente"].str.strip())
    if fuentes != {"sintetico"}:
        raise ErrorPublicacion(f"fuente del inventario inesperada: {sorted(fuentes)}")
    if int(reporte.get("filas_cuarentena", 0)) != 0:
        raise ErrorPublicacion(
            f"el inventario dejó {reporte['filas_cuarentena']} filas en cuarentena; "
            "revíselas antes de publicar"
        )


def verificar_columnas(nombre: str, ruta: Path) -> None:
    """Candado: la tabla tiene exactamente las columnas revisadas."""
    encabezado = pd.read_csv(ruta, nrows=0).columns.tolist()
    esperado = COLUMNAS[nombre]
    if encabezado != esperado:
        nuevas = [c for c in encabezado if c not in esperado]
        faltan = [c for c in esperado if c not in encabezado]
        raise ErrorPublicacion(
            f"{nombre}: columnas distintas a las revisadas "
            f"(nuevas: {nuevas or 'ninguna'}; faltan: {faltan or 'ninguna'}; "
            "o cambió el orden)"
        )


def generar(destino: Path, inventario: Path = INVENTARIO) -> dict[str, Path]:
    """Corre las etapas en ``destino`` y devuelve las tablas a publicar."""
    from src.e2.ejecutar_e2 import ejecutar as ejecutar_e2  # requiere GeoPandas

    destino.mkdir(parents=True, exist_ok=True)
    silencio = io.StringIO()
    with contextlib.redirect_stdout(silencio):
        reporte_inv = preprocesar_inventario.ejecutar(
            entrada=inventario,
            plata=destino / "inv_plata.csv",
            reducido=destino / "inv_reducido.csv",
            cuarentena=destino / "inv_cuarentena.csv",
            reporte=destino / "inv_reporte.json",
        )
        integrar_publicos.ejecutar(
            dengue=DENGUE,
            clima=CLIMA,
            plata=destino / "pub_plata.csv",
            oro=destino / "pub_oro.csv",
            cuarentena=destino / "pub_cuarentena.csv",
            reporte=destino / "pub_reporte.json",
        )
        ejecutar_e2(
            **E2_ENTRADAS,
            plata=destino / "e2_plata.csv",
            oro=destino / "e2_oro.csv",
            mapa=destino / "e2_mapa.png",
        )
    tablas = {
        "inventario_turno_sintetico.csv": destino / "inv_plata.csv",
        "colima_semanal.csv": destino / "pub_plata.csv",
        "farmacias_municipio.csv": destino / "e2_oro.csv",
    }
    verificar_inventario(tablas["inventario_turno_sintetico.csv"], reporte_inv)
    for nombre, ruta in tablas.items():
        verificar_columnas(nombre, ruta)
    return tablas


def construir_manifiesto(tablas: dict[str, Path], inventario: Path) -> dict[str, Any]:
    entradas = [inventario, inventario.with_name("_reporte_sintetico.json"), DENGUE, CLIMA]
    entradas += list(E2_ENTRADAS.values())
    archivos = {}
    for nombre, ruta in tablas.items():
        df = pd.read_csv(ruta, nrows=0)
        with open(ruta, encoding="utf-8") as f:
            filas = sum(1 for _ in f) - 1
        archivos[nombre] = {
            "sha256": sha256(ruta),
            "filas": filas,
            "columnas": len(df.columns),
        }
    return {
        "dataset": "Observatorio de presión operativa en salud de primer nivel, Colima",
        "version": VERSION_DATASET,
        "licencia": "ver LICENSE.md (CC BY 4.0 para lo propio; terceros con sus términos)",
        "archivos": archivos,
        "entradas_bronce_sha256": {_relativa(p): sha256(p) for p in entradas},
        "codigo_sha256": {_relativa(p): sha256(p) for p in CODIGO},
        "regenerar": "python src/e3/publicar_dataset.py",
        "verificar": "python src/e3/publicar_dataset.py --verificar",
    }


def publicar(inventario: Path = INVENTARIO, dataset: Path = DATASET) -> dict[str, Any]:
    """Regenera y reemplaza las tablas y el manifiesto de ``dataset``."""
    dataset.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="dataset_") as tmp:
        tablas = generar(Path(tmp) / "etapas", inventario)
        manifiesto = construir_manifiesto(tablas, inventario)
        # Se copia todo a temporales dentro de dataset/ y luego se reemplaza;
        # el manifiesto va al final para que nunca describa archivos viejos.
        temporales: list[tuple[Path, Path]] = []
        try:
            for nombre, ruta in tablas.items():
                tmp_dest = dataset / f".{nombre}.tmp"
                shutil.copyfile(ruta, tmp_dest)
                temporales.append((tmp_dest, dataset / nombre))
            tmp_manifiesto = dataset / ".manifest.json.tmp"
            tmp_manifiesto.write_text(
                json.dumps(manifiesto, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
            temporales.append((tmp_manifiesto, dataset / "manifest.json"))
            for origen, final in temporales:
                os.replace(origen, final)
        finally:
            for origen, _ in temporales:
                origen.unlink(missing_ok=True)
    return manifiesto


def verificar(dataset: Path = DATASET) -> list[str]:
    """Regenera en temporal y compara contra ``manifest.json``; no escribe nada."""
    manifiesto = json.loads((dataset / "manifest.json").read_text(encoding="utf-8"))
    problemas: list[str] = []
    for nombre, datos in manifiesto["archivos"].items():
        if sha256(dataset / nombre) != datos["sha256"]:
            problemas.append(f"{nombre}: el archivo no coincide con manifest.json")
    bronce_igual = all(
        (RAIZ / ruta).is_file() and sha256(RAIZ / ruta) == esperado
        for ruta, esperado in manifiesto["entradas_bronce_sha256"].items()
    )
    with tempfile.TemporaryDirectory(prefix="dataset_verif_") as tmp:
        tablas = generar(Path(tmp))
        for nombre, ruta in tablas.items():
            if nombre in TABLAS_PUBLICAS and not bronce_igual:
                continue
            if sha256(ruta) != manifiesto["archivos"][nombre]["sha256"]:
                problemas.append(f"{nombre}: la regeneración no da el mismo SHA-256")
    if not bronce_igual:
        problemas.append(
            "AVISO: el Bronce público cambió desde el snapshot (la captura diaria lo "
            "actualiza); las tablas públicas no se compararon. Para reproducirlas, "
            "use el commit del tag e3."
        )
    return problemas


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--verificar", action="store_true")
    parser.add_argument("--inventario", type=Path, default=INVENTARIO,
                        help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    try:
        if args.verificar:
            problemas = verificar()
            errores = [p for p in problemas if not p.startswith("AVISO")]
            for p in problemas:
                print(p)
            print("FALLA" if errores else "OK: el dataset coincide con manifest.json")
            return 1 if errores else 0
        manifiesto = publicar(args.inventario.resolve())
    except ErrorPublicacion as exc:
        print(f"NO SE PUBLICÓ: {exc}", file=sys.stderr)
        return 2
    for nombre, datos in manifiesto["archivos"].items():
        print(f"{nombre}: {datos['filas']} filas · sha256 {datos['sha256'][:12]}…")
    print(f"Dataset en {DATASET}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
