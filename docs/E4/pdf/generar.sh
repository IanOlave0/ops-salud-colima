#!/usr/bin/env bash
# Genera docs/reporte-final.pdf a partir de docs/reporte-final.md.
# Requiere pandoc y weasyprint (pip install weasyprint).
set -euo pipefail
cd "$(dirname "$0")/../.."
pandoc reporte-final.md --standalone --resource-path=. \
  --lua-filter=E4/pdf/enlaces.lua --css=E4/pdf/estilo.css \
  --pdf-engine=weasyprint -o reporte-final.pdf
echo "OK: docs/reporte-final.pdf"
