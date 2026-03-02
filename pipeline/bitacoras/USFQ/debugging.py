#!/usr/bin/env python3
"""
Detecta códigos faltantes en el JSON/CSV extraído de la tabla de densidades.

Los códigos tienen formato: una o más letras + número secuencial (ej: C001, TP112).
El script agrupa por prefijo de letras y busca huecos en la secuencia numérica.

Uso:
    python find_missing_codes.py datos.json
    python find_missing_codes.py datos.csv
"""

import argparse
import csv
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

CODE_PATTERN = re.compile(r"^([A-Z]+)(\d+)$")


def load_codes(path: str) -> list[str]:
    p = Path(path)
    if not p.exists():
        print(f"Error: no se encontró '{path}'")
        sys.exit(1)

    if p.suffix.lower() == ".csv":
        with open(p, encoding="utf-8") as f:
            reader = csv.DictReader(f)
            return [row["codigo"].strip() for row in reader if row.get("codigo", "").strip()]

    if p.suffix.lower() == ".json":
        with open(p, encoding="utf-8") as f:
            data = json.load(f)
        return [r["codigo"].strip() for r in data if r.get("codigo", "").strip()]

    print(f"Error: formato no soportado '{p.suffix}' (usa .json o .csv)")
    sys.exit(1)


def find_missing(codes: list[str]) -> dict[str, list[int]]:
    """Agrupa por prefijo y devuelve los números faltantes en cada secuencia."""
    groups: dict[str, set[int]] = defaultdict(set)

    for code in codes:
        m = CODE_PATTERN.match(code)
        if m:
            prefix, num = m.group(1), int(m.group(2))
            groups[prefix].add(num)
        else:
            print(f"  ⚠ Código con formato inesperado ignorado: '{code}'")

    missing: dict[str, list[int]] = {}
    for prefix, numbers in sorted(groups.items()):
        start, end = min(numbers), max(numbers)
        full_range = set(range(start, end + 1))
        gaps = sorted(full_range - numbers)
        if gaps:
            missing[prefix] = gaps

    return missing


def main() -> None:
    parser = argparse.ArgumentParser(description="Detecta códigos faltantes en el dataset de alimentos.")
    parser.add_argument("archivo", help="Archivo .json o .csv generado por extract_alimentos.py")
    args = parser.parse_args()

    codes = load_codes(args.archivo)
    print(f"Códigos cargados: {len(codes)}")

    # Agrupar para mostrar rangos por prefijo
    groups: dict[str, set[int]] = defaultdict(set)
    for code in codes:
        m = CODE_PATTERN.match(code)
        if m:
            groups[m.group(1)].add(int(m.group(2)))

    print("\nRango por prefijo:")
    for prefix, nums in sorted(groups.items()):
        print(f"  {prefix:<6} {min(nums):>4} → {max(nums):>4}  ({len(nums)} registros)")

    missing = find_missing(codes)

    if not missing:
        print("\n✓ No se detectaron huecos en ninguna secuencia.")
        return

    total_missing = sum(len(v) for v in missing.values())
    print(f"\n✗ Se encontraron {total_missing} código(s) faltante(s):\n")

    for prefix, gaps in missing.items():
        # Formatear con el mismo ancho de número que los códigos existentes
        width = len(str(max(groups[prefix])))
        formatted = [f"{prefix}{str(n).zfill(width)}" for n in gaps]
        print(f"  Prefijo '{prefix}': {formatted}")


if __name__ == "__main__":
    main()