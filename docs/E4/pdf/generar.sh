#!/usr/bin/env bash
# Genera los PDF de docs/ a partir de su Markdown.
# Uso: docs/E4/pdf/generar.sh [nombre ...]   (sin argumentos: los tres reportes)
# Ejemplo: docs/E4/pdf/generar.sh informe-estadistico
# Requiere pandoc y weasyprint (pip install weasyprint).
set -euo pipefail
cd "$(dirname "$0")/../.."
nombres=("$@")
[ ${#nombres[@]} -eq 0 ] && nombres=(reporte-final informe-estadistico reporte-calidad)
for n in "${nombres[@]}"; do
  pandoc "$n.md" --standalone --resource-path=. \
    --lua-filter=E4/pdf/enlaces.lua --css=E4/pdf/estilo.css \
    --pdf-engine=weasyprint -o "$n.pdf"
  echo "OK: docs/$n.pdf"
done
