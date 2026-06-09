#!/usr/bin/env bash
#
# scripts/run_pipeline.sh
#
# Atajo de una línea para ejecutar el pipeline completo:
#   1. comprueba que las fuentes están en sources/
#   2. ejecuta pipeline/main.py
#
# Uso:
#     bash scripts/run_pipeline.sh [argumentos para main.py]
#
# Ejemplos:
#     bash scripts/run_pipeline.sh
#     bash scripts/run_pipeline.sh --skip-extraction
#     bash scripts/run_pipeline.sh --dry-run

set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_DIR"

echo "▶ Comprobando fuentes..."
if ! bash scripts/check_sources.sh; then
  echo
  echo "✗ No se puede continuar sin las fuentes obligatorias."
  exit 1
fi

echo "▶ Ejecutando pipeline..."
echo
python3 pipeline/main.py "$@"
