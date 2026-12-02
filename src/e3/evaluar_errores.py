# src/e3/evaluar_errores.py
"""Evaluador de métricas de error para el pipeline de inventario (E3).

Genera datos sintéticos para las semillas 42-47, ejecuta el pipeline de
preprocesamiento y compara la Capa Plata contra la "verdad" del generador.
Calcula MAE/RMSE de imputación, Precisión/Recall/F1 de atípicos y tasas de
falsos positivos. Guarda los resultados por semilla y los promedios de validación.
"""

import argparse
import json
import subprocess
import tempfile
import sys
from pathlib import Path
import numpy as np
import pandas as pd

sys.path.append(str(Path(__file__).resolve().parents[2]))
from src.generar_sintetico import generar_con_verdad, escribir


def calcular_metricas(df_verdad: pd.DataFrame, df_plata: pd.DataFrame, df_cuarentena: pd.DataFrame) -> dict:
    """Calcula las métricas comparando la verdad contra los resultados del pipeline."""
    llaves = ["unidad_id", "fecha", "turno", "insumo_id"]
    df_merge = pd.merge(df_verdad, df_plata, on=llaves, suffixes=("_verdad", "_plata"))

    # 1. MAE y RMSE de imputación (Consumo)
    df_imp_consumo = df_merge[df_merge["imputado_consumo"] == 1]
    if not df_imp_consumo.empty:
        mae_consumo = float(np.mean(np.abs(df_imp_consumo["consumo_verdad"] - df_imp_consumo["consumo_plata"])))
        rmse_consumo = float(np.sqrt(np.mean((df_imp_consumo["consumo_verdad"] - df_imp_consumo["consumo_plata"])**2)))
    else:
        mae_consumo, rmse_consumo = 0.0, 0.0

    # 2. MAE y RMSE de imputación (Personal)
    df_imp_personal = df_merge[df_merge["imputado_personal"] == 1]
    if not df_imp_personal.empty:
        mae_personal = float(np.mean(np.abs(df_imp_personal["personal_disponible_verdad"] - df_imp_personal["personal_disponible_plata"])))
        rmse_personal = float(np.sqrt(np.mean((df_imp_personal["personal_disponible_verdad"] - df_imp_personal["personal_disponible_plata"])**2)))
    else:
        mae_personal, rmse_personal = 0.0, 0.0

    # 3. Precisión, Recall y F1 de atípicos (Pacientes)
    # Comparación exacta: entrada (plata) vs verdad
    mask_atipico_verdad = df_merge["pacientes_atendidos_plata"] != df_merge["pacientes_atendidos_verdad"]
    mask_atipico_plata = df_merge["atipico_pacientes"] == 1

    tp = int((mask_atipico_verdad & mask_atipico_plata).sum())
    fp = int((~mask_atipico_verdad & mask_atipico_plata).sum())
    fn = int((mask_atipico_verdad & ~mask_atipico_plata).sum())
    
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = 2 * (precision * recall) / (precision + recall) if (precision + recall) > 0 else 0.0

    # 4. Falsos positivos de atipico_consumo
    # El generador no inyecta atípicos en consumo, por lo que todos son FP
    fp_atipico_consumo = int((df_merge["atipico_consumo"] == 1).sum())
    tasa_fp_atipico_consumo = fp_atipico_consumo / len(df_merge) if len(df_merge) > 0 else 0.0

    # 5. Falsos positivos de cuarentena
    fp_cuarentena = len(df_cuarentena)

    return {
        "mae_consumo": round(mae_consumo, 4),
        "rmse_consumo": round(rmse_consumo, 4),
        "mae_personal": round(mae_personal, 4),
        "rmse_personal": round(rmse_personal, 4),
        "precision_atipicos": round(precision, 4),
        "recall_atipicos": round(recall, 4),
        "f1_atipicos": round(f1, 4),
        "fp_atipico_consumo": fp_atipico_consumo,
        "tasa_fp_atipico_consumo": round(tasa_fp_atipico_consumo, 4),
        "fp_cuarentena": fp_cuarentena
    }


def evaluar_version(src_dir: str, version: str, dias: int, output_path: Path):
    resultados = {}
    
    for semilla in range(42, 48):
        print(f"Evaluando semilla {semilla}...")
        filas, verdad, meta = generar_con_verdad(seed=semilla, dias=dias)
        df_verdad = pd.DataFrame(verdad)

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            input_csv = tmp_path / f"bronce_{semilla}.csv"
            reporte_json = tmp_path / f"_reporte_sintetico.json"
            escribir(filas, meta, input_csv, reporte_json)

            out_dir = tmp_path / f"salida_{semilla}"
            out_dir.mkdir()
            
            plata_csv = out_dir / "plata.csv"
            reducido_csv = out_dir / "reducido.csv"
            cuarentena_csv = out_dir / "cuarentena.csv"
            reporte_out = out_dir / "reporte.json"

            cmd = [
                sys.executable, str(Path(src_dir) / "preprocesar_inventario.py"),
                "--input", str(input_csv),
                "--plata", str(plata_csv),
                "--reducido", str(reducido_csv),
                "--cuarentena", str(cuarentena_csv),
                "--reporte", str(reporte_out)
            ]

            try:
                subprocess.run(cmd, check=True, capture_output=True)
            except subprocess.CalledProcessError as e:
                print(f"Error fatal en semilla {semilla}:\n{e.stderr.decode()}", file=sys.stderr)
                sys.exit(1)  # Detener ejecución si una semilla falla

            df_plata = pd.read_csv(plata_csv)
            df_cuarentena = pd.read_csv(cuarentena_csv) if cuarentena_csv.exists() else pd.DataFrame()
            metricas = calcular_metricas(df_verdad, df_plata, df_cuarentena)
            resultados[str(semilla)] = metricas

    # Cálculo de promedios
    df_res = pd.DataFrame(resultados).T
    
    # Promedio global (42-47)
    prom_global = df_res.mean().round(4).to_dict()
    
    # Promedio de validación (43-47)
    validacion_keys = [str(s) for s in range(43, 48)]
    prom_validacion = df_res.loc[validacion_keys].mean().round(4).to_dict()

    final_json = {
        "meta": {
            "version": version,
            "src": src_dir,
            "semillas": list(range(42, 48)),
            "semillas_validacion": validacion_keys,
            "dias": dias
        },
        "resultados_por_semilla": resultados,
        "promedio_global": {k: float(v) for k, v in prom_global.items()},
        "promedio_validacion": {k: float(v) for k, v in prom_validacion.items()}
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(final_json, f, indent=2, ensure_ascii=False)
    
    print(f"Métricas guardadas en {output_path}")
    print(json.dumps(final_json["promedio_validacion"], indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Evaluador de errores E3")
    parser.add_argument("--src", default="src", help="Directorio del código a evaluar")
    parser.add_argument("--version", default="e2", help="Versión a evaluar (ej. e2, optimizada)")
    parser.add_argument("--dias", type=int, default=30, help="Días de simulación")
    parser.add_argument("--out", default=None, help="Ruta de salida. Por defecto docs/E3/errores/<version>.json")
    args = parser.parse_args()

    out_path = Path(args.out) if args.out else Path(f"docs/E3/errores/{args.version}.json")
    evaluar_version(args.src, args.version, args.dias, out_path)