#!/usr/bin/env bash
#
# scripts/check_sources.sh
#
# Comprueba que las fuentes necesarias están en sources/ y muestra lo que
# falta. Las fuentes no se versionan (son documentos de terceros): el
# usuario las descarga del bundle y las descomprime aquí.
#
# Uso:
#     bash scripts/check_sources.sh
#
# Salida: 0 si están las fuentes obligatorias, 1 si falta alguna.

set -uo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SOURCES_DIR="$REPO_DIR/sources"

# nombre:ruta:obligatorio
REQUERIDOS=(
  "01-alimentos/tabla-composicion-alimentos-usfq.pdf|01-alimentos/tabla-composicion-alimentos-usfq.pdf|si"
  "02-densidades/densidades-fao-infoods.pdf|02-densidades/densidades-fao-infoods.pdf|si"
  "04-recetas/catalogo-recetas-ecuatorianas.xlsx|04-recetas/catalogo-recetas-ecuatorianas.xlsx|si"
)

OPCIONALES=(
  "02-densidades/densidades-usfq-bitacora.pdf"
  "02-densidades/densidades-gaba-ecuador.pdf"
  "03-guias/guia-nutricional-msp-2018.pdf"
  "03-guias/guia-nutricional-msp-2018-recetas.pdf"
)

COOKBOOKS=(
  "05-cookbooks/recetario-cocina-tradicional-ecuatoriana.pdf"
  "05-cookbooks/cocina-celebraciones.pdf"
  "05-cookbooks/libro-familias-origenes-iii.pdf"
  "05-cookbooks/manual-practico-cocinas-induccion.pdf"
  "05-cookbooks/recetas-quinua-hoy.pdf"
  "05-cookbooks/cocina-manabi-milenaria.pdf"
  "05-cookbooks/alimentacion-saludable-ninos-6-36-meses.pdf"
)

ROJO='\033[0;31m'; VERDE='\033[0;32m'; AMARILLO='\033[0;33m'; GRIS='\033[0;90m'; RESET='\033[0m'

echo
echo "Comprobación de fuentes en: $SOURCES_DIR"
echo "──────────────────────────────────────────────────────────────"

faltan=0

for entrada in "${REQUERIDOS[@]}"; do
  IFS='|' read -r nombre ruta _ <<< "$entrada"
  if [ -f "$SOURCES_DIR/$ruta" ]; then
    printf "  ${VERDE}✓${RESET} %-62s %s\n" "$nombre" "$(du -h "$SOURCES_DIR/$ruta" | cut -f1)"
  else
    printf "  ${ROJO}✗${RESET} %-62s ${ROJO}FALTA${RESET}\n" "$nombre"
    faltan=$((faltan + 1))
  fi
done

echo "  ── opcionales ──────────────────────────────────────────────"
for ruta in "${OPCIONALES[@]}"; do
  if [ -f "$SOURCES_DIR/$ruta" ]; then
    printf "  ${VERDE}✓${RESET} %-62s %s\n" "$ruta" "$(du -h "$SOURCES_DIR/$ruta" | cut -f1)"
  else
    printf "  ${GRIS}·${RESET} %-62s ${GRIS}no presente${RESET}\n" "$ruta"
  fi
done

echo "  ── cookbooks (opcionales) ──────────────────────────────────"
cook_presentes=0
cook_total=0
for ruta in "${COOKBOOKS[@]}"; do
  cook_total=$((cook_total + 1))
  if [ -f "$SOURCES_DIR/$ruta" ]; then
    cook_presentes=$((cook_presentes + 1))
  fi
done
if [ "$cook_presentes" -eq "$cook_total" ]; then
  printf "  ${VERDE}✓${RESET} %-62s %d/%d\n" "05-cookbooks/" "$cook_presentes" "$cook_total"
elif [ "$cook_presentes" -gt 0 ]; then
  printf "  ${AMARILLO}⚠${RESET} %-62s ${AMARILLO}%d/%d${RESET}\n" "05-cookbooks/" "$cook_presentes" "$cook_total"
else
  printf "  ${GRIS}·${RESET} %-62s ${GRIS}0/%d${RESET}\n" "05-cookbooks/" "$cook_total"
fi

echo "──────────────────────────────────────────────────────────────"

if [ "$faltan" -gt 0 ]; then
  echo
  echo "  Faltan $faltan fuentes obligatorias."
  echo
  echo "  Descarga el bundle de fuentes y descomprímelo aquí:"
  echo "      unzip tesis-food-data-sources-v1.0.zip -d sources/"
  echo
  echo "  Ver sources/README.md para el detalle de cada archivo."
  exit 1
fi

echo
echo "  Fuentes obligatorias presentes. Puedes ejecutar:"
echo "      python pipeline/main.py"
echo
exit 0
