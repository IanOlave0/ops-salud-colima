# src/e3/evaluar_errores.py
import argparse
import json
import subprocess
import tempfile
from pathlib import Path
import numpy as np
import pandas as pd
import sys

# Importamos las funciones reales del proyecto
sys.path.append(str(Path(__file__).resolve().parents[2]))
from src.generar_sintetico import generar_con_verdad, escribir


def calcular_metricas(df_verdad: pd.DataFrame, df_plata: pd.DataFrame, df_cuarentena: pd.DataFrame) -> dict:
    """Calcula las métricas comparando la verdad contra los resultados del pipeline."""
    
    llaves = ["unidad_id", "fecha", "turno", "insumo_id"]
    
    # 1. Unir verdad con plata
    df_merge = pd.merge(df_verdad, df_plata, on=llaves, suffixes=("_verdad", "_plata"))
    
    # 2. MAE y RMSE de imputación (Consumo)
    df_imp_consumo = df_merge[df_merge["imputado_consumo"] == 1]
    if not df_imp_consumo.empty:
        mae_consumo = float(np.mean(np.abs(df_imp_consumo["consumo_verdad"] - df_imp_consumo["consumo_plata"])))
        rmse_consumo = float(np.sqrt(np.mean((df_imp_consumo["consumo_verdad"] - df_imp_consumo["consumo_plata"])**2)))
    else:
        mae_consumo, rmse_consumo = 0.0, 0.0

    # 3. MAE y RMSE de imputación (Personal)
    df_imp_personal = df_merge[df_merge["imputado_personal"] == 1]
    if not df_imp_personal.empty:
        mae_personal = float(np.mean(np.abs(df_imp_personal["personal_disponible_verdad"] - df_imp_personal["personal_disponible_plata"])))
        rmse_personal = float(np.sqrt(np.mean((df_imp_personal["personal_disponible_verdad"] - df_imp_personal["personal_disponible_plata"])**2)))
    else:
        mae_personal, rmse_personal = 0.0, 0.0

    # 4. Precisión, Recall y F1 de atípicos (Pacientes)
    # Sabemos que el generador multiplicó por 5 los atípicos. Si en plata es mucho mayor a la verdad, es atípico.
    # El pipeline marca atípicos en la columna "atipico_pacientes" (1 si es atípico).
    mask_atipico_verdad = df_merge["pacientes_atendidos_plata"] > (df_merge["pacientes_atendidos_verdad"] * 2)
    mask_atipico_plata = df_merge["atipico_pacientes"] == 1

    tp = int((mask_atipico_verdad & mask_atipico_plata).sum())
    fp = int((~mask_atipico_verdad & mask_atipico_plata).sum())
    fn = int((mask_atipico_verdad & ~mask_atipico_plata).sum())
    
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = 2 * (precision * recall) / (precision + recall) if (precision + recall) > 0 else 0.0

    # 5. Falsos positivos de cuarentena
    # Como los datos sintéticos son válidos, cualquier fila en cuarentena es un falso positivo del pipeline
    fp_cuarentena = len(df_cuarentena)

    return {
        "mae_consumo": round(mae_consumo, 4),
        "rmse_consumo": round(rmse_consumo, 4),
        "mae_personal": round(mae_personal, 4),
        "rmse_personal": round(rmse_personal, 4),
        "precision_atipicos": round(precision, 4),
        "recall_atipicos": round(recall, 4),
        "f1_atipicos": round(f1, 4),
        "fp_cuarentena": fp_cuarentena
    }


def evaluar_version(src_dir: str, output_path: Path):
    resultados = []
    
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        
        for semilla in range(42, 48):
            print(f"Evaluando semilla {semilla}...")
            
            # 1. Generar sintéticos usando la función real
            filas, verdad, meta = generar_con_verdad(seed=semilla, dias=30) # 30 días para que sea rápido
            df_verdad = pd.DataFrame(verdad)
            
            # 2. Guardar entrada y reporte usando la función del proyecto
            input_csv = tmp_path / f"bronce_{semilla}.csv"
            reporte_json = tmp_path / f"_reporte_sintetico.json"
            escribir(filas, meta, input_csv, reporte_json)
            
            # 3. Definir rutas de salida para el pipeline
            out_dir = tmp_path / f"salida_{semilla}"
            out_dir.mkdir()
            
            plata_csv = out_dir / "plata.csv"
            reducido_csv = out_dir / "reducido.csv"
            cuarentena_csv = out_dir / "cuarentena.csv"
            reporte_out = out_dir / "reporte.json"
            
            # 4. Correr pipeline de Ian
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
                print(f"Error en semilla {semilla}: {e.stderr.decode()}")
                continue
            
            # 5. Leer resultados
            df_plata = pd.read_csv(plata_csv)
            df_cuarentena = pd.read_csv(cuarentena_csv) if cuarentena_csv.exists() else pd.DataFrame()
            
            # 6. Calcular métricas
            metricas = calcular_metricas(df_verdad, df_plata, df_cuarentena)
            resultados.append(metricas)

    # Promediar resultados
    if resultados:
        df_res = pd.DataFrame(resultados)
        promedios = df_res.mean().round(4).to_dict()
        promedios = {k: float(v) for k, v in promedios.items()}
    else:
        promedios = {"error": "No se completaron evaluaciones"}
    
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(promedios, f, indent=2, ensure_ascii=False)
    
    print(f"Métricas guardadas en {output_path}")
    print(json.dumps(promedios, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--src", default="src", help="Directorio del código a evaluar")
    parser.add_argument("--out", default="docs/E3/errores/version_base.json", help="Ruta de salida")
    args = parser.parse_args()
    
    evaluar_version(args.src, Path(args.out))