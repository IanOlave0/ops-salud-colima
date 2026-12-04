#!/usr/bin/env python3
"""Prueba de restauración del respaldo de la capa Bronce.

La capa Bronce pública vive versionada en Git y su respaldo es el remoto de
GitHub (más cada clon de los integrantes). Esta prueba restaura ese respaldo en
una carpeta temporal, como lo haría alguien que perdió su copia, y comprueba que
cada archivo de ``datos_crudos/`` trae el mismo SHA-256 que la referencia local.

Uso:

    python src/calidad/probar_respaldo.py                 # compara origin/main contra main local
    python src/calidad/probar_respaldo.py --ref e2        # o contra una etiqueta
    python src/calidad/probar_respaldo.py --salida docs/E1/calidad/respaldo.json

La capa Bronce privada (registros reales de la unidad) no está en Git ni debe
estarlo; su respaldo es responsabilidad de la unidad de salud (ver plan SQA §11).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

BRONCE = "datos_crudos"


def _git(*args: str, cwd: Path | None = None) -> str:
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True,
                          text=True).stdout


def hashes_en_ref(ref: str, repo: Path = Path(".")) -> dict[str, str]:
    """SHA-256 de cada archivo de Bronce tal como está guardado en ``ref``."""
    rutas = [r for r in _git("ls-tree", "-r", "--name-only", ref, "--", BRONCE, cwd=repo)
             .splitlines() if not r.endswith(".gitkeep")]
    salida = {}
    for r in rutas:
        datos = subprocess.run(["git", "show", f"{ref}:{r}"], cwd=repo, check=True,
                               capture_output=True).stdout
        salida[r] = hashlib.sha256(datos).hexdigest()
    return salida


def hashes_en_carpeta(raiz: Path) -> dict[str, str]:
    return {str(p.relative_to(raiz)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted((raiz / BRONCE).rglob("*"))
            if p.is_file() and p.name != ".gitkeep"}


def comparar(esperado: dict[str, str], restaurado: dict[str, str]) -> dict[str, list[str]]:
    return {
        "faltan": sorted(set(esperado) - set(restaurado)),
        "sobran": sorted(set(restaurado) - set(esperado)),
        "distintos": sorted(k for k in set(esperado) & set(restaurado)
                            if esperado[k] != restaurado[k]),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--remoto", default="origin")
    parser.add_argument("--rama", default="main", help="rama del remoto que se restaura")
    parser.add_argument("--ref", default="main", help="referencia local contra la que se compara")
    parser.add_argument("--salida", type=Path)
    args = parser.parse_args(argv)

    url = _git("remote", "get-url", args.remoto).strip()
    esperado = hashes_en_ref(args.ref)
    with tempfile.TemporaryDirectory() as tmp:
        destino = Path(tmp) / "restaurado"
        _git("clone", "--quiet", "--depth", "1", "--branch", args.rama, url, str(destino))
        commit = _git("rev-parse", "HEAD", cwd=destino).strip()
        restaurado = hashes_en_carpeta(destino)
    dif = comparar(esperado, restaurado)
    ok = not any(dif.values())
    resultado = {
        "fecha": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "respaldo": f"{args.remoto}/{args.rama}",
        "commit_restaurado": commit,
        "referencia_local": args.ref,
        "commit_referencia": _git("rev-parse", args.ref).strip(),
        "archivos": len(esperado),
        "coinciden": len(esperado) - len(dif["faltan"]) - len(dif["distintos"]),
        **dif,
        "resultado": "ok" if ok else "diferencias",
        "hashes": restaurado,
    }
    if args.salida:
        args.salida.parent.mkdir(parents=True, exist_ok=True)
        args.salida.write_text(json.dumps(resultado, indent=2, ensure_ascii=False) + "\n",
                               encoding="utf-8")
    print(f"Respaldo {resultado['respaldo']} ({commit[:7]}) vs {args.ref}: "
          f"{resultado['coinciden']}/{resultado['archivos']} archivos idénticos")
    for k in ("faltan", "sobran", "distintos"):
        if dif[k]:
            print(f"  {k}: {dif[k]}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
