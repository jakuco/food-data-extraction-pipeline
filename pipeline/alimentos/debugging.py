"""
Herramienta de depuración para comparar el Excel de referencia
contra el JSON/CSV extraído del PDF.

Genera dos archivos:
  1. diferencias.txt  — filas donde hay diferencias de valores
  2. limites.txt      — primer y último alimento de cada categoría

Uso:
    python debug_alimentos.py <referencia.xlsx> <extraido.json|extraido.csv>
    python debug_alimentos.py ref.xlsx datos.json
    python debug_alimentos.py ref.xlsx datos.csv --diffs diffs.txt --limits limites.txt

Dependencias:
    pip install pandas openpyxl
"""

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

# ──────────────────────────────────────────────────────────────────────────────
# Columnas numéricas que se comparan (excluye campos de clasificación y texto)
# ──────────────────────────────────────────────────────────────────────────────
NUMERIC_COLS = [
    "energia_kcal", "proteina_g", "grasa_total_g", "carbohidratos_g",
    "fibra_g", "ags_g", "agm_g", "agpi_g", "colesterol_mg",
    "calcio_mg", "fosforo_mg", "hierro_mg", "potasio_mg", "sodio_mg",
    "zinc_mg", "vitamina_c_mg", "vitamina_a_ug_ere", "folatos_ug",
    "vitamina_b12_ug",
]

TEXT_COLS = ["alimento", "nombre_en_ingles"]

# Tolerancia para comparar floats (diferencias de redondeo menores a esto se ignoran)
TOLERANCE = 0.01

SEP = "─" * 68


# ──────────────────────────────────────────────────────────────────────────────
# Mapeo de columnas del Excel → nombres internos
# ──────────────────────────────────────────────────────────────────────────────

# Cubre encabezados completos, abreviados, con/sin tilde y truncados por columna estrecha
_COL_MAP = {
    "fuente":                "fuente",
    "alimento":              "alimento",
    "nombre inglés":         "nombre_en_ingles",
    "nombre en inglés":      "nombre_en_ingles",
    "nombre ingles":         "nombre_en_ingles",
    "nombre en ingles":      "nombre_en_ingles",
    "nombre in":             "nombre_en_ingles",
    "energia":               "energia_kcal",
    "energía":               "energia_kcal",
    "energia calculada":     "energia_kcal",
    "energía calculada":     "energia_kcal",
    "proteina":              "proteina_g",
    "proteína":              "proteina_g",
    "carbohidratos":         "carbohidratos_g",
    "carbohidra":            "carbohidratos_g",
    "grasa":                 "grasa_total_g",
    "grasa total":           "grasa_total_g",
    "fibra":                 "fibra_g",
    "ags":                   "ags_g",
    "agm":                   "agm_g",
    "agpi":                  "agpi_g",
    "agp":                   "agpi_g",
    "colesterol":            "colesterol_mg",
    "calcio":                "calcio_mg",
    "fosforo":               "fosforo_mg",
    "fósforo":               "fosforo_mg",
    "potasio":               "potasio_mg",
    "hierro":                "hierro_mg",
    "sodio":                 "sodio_mg",
    "zinc":                  "zinc_mg",
    "vitamina c":            "vitamina_c_mg",
    "vitamina a":            "vitamina_a_ug_ere",
    "folatos":               "folatos_ug",
    "vitamina b12":          "vitamina_b12_ug",
    "vitamina b":            "vitamina_b12_ug",
}


def _normalize_col(name: str) -> str:
    """
    Convierte un encabezado del Excel al nombre interno del script.
    Orden de búsqueda: exacta → prefijo largo → prefijo corto.
    """
    key = name.strip().lower()
    if key in _COL_MAP:
        return _COL_MAP[key]
    # Prefijo: la clave del mapa empieza con lo que tenemos (columna truncada)
    # o lo que tenemos empieza con la clave (columna con sufijo extra)
    best, best_len = None, 0
    for pattern, internal in _COL_MAP.items():
        if key.startswith(pattern) or pattern.startswith(key):
            if len(pattern) > best_len:
                best, best_len = internal, len(pattern)
    if best:
        return best
    return key.replace(" ", "_")


# ──────────────────────────────────────────────────────────────────────────────
# Carga de datos
# ──────────────────────────────────────────────────────────────────────────────

def load_excel(path: Path) -> pd.DataFrame:
    """
    Carga el Excel de referencia normalizando columnas al nombre interno,
    tolerando abreviaturas, tildes y columnas truncadas por ancho de celda.
    """
    df = pd.read_excel(path, dtype=str)
    original_cols = list(df.columns)
    df.columns = [_normalize_col(c) for c in df.columns]

    known = set(_COL_MAP.values())
    unknown = [(orig, norm) for orig, norm in zip(original_cols, df.columns) if norm not in known]
    if unknown:
        print(f"  ⚠  Columnas no reconocidas en el Excel:")
        for orig, norm in unknown:
            print(f"       {repr(orig)} → guardada como {repr(norm)}")
    return df


def load_extracted(path: Path) -> pd.DataFrame:
    """Carga el JSON o CSV extraído del PDF."""
    if path.suffix.lower() == ".json":
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        df = pd.DataFrame(data)
    else:
        df = pd.read_csv(path, dtype=str)
        df.columns = [c.strip().lower() for c in df.columns]
    return df


def normalize(df: pd.DataFrame) -> pd.DataFrame:
    """
    Normaliza un DataFrame para comparación:
    - Elimina columna 'fuente' si existe
    - Convierte columnas numéricas a float
    - Limpia espacios en texto
    - Resetea índice
    """
    df = df.copy()
    if "fuente" in df.columns:
        df = df.drop(columns=["fuente"])

    for col in TEXT_COLS:
        if col in df.columns:
            df[col] = df[col].fillna("").str.strip()

    for col in NUMERIC_COLS:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # Reemplazar NaN por None para comparación uniforme
    df = df.where(pd.notna(df), other=None)
    return df.reset_index(drop=True)


# ──────────────────────────────────────────────────────────────────────────────
# Comparación
# ──────────────────────────────────────────────────────────────────────────────

def values_differ(a, b, col: str) -> bool:
    """True si los dos valores son significativamente diferentes."""
    if a is None and b is None:
        return False
    if a is None or b is None:
        return True
    if col in NUMERIC_COLS:
        try:
            return abs(float(a) - float(b)) > TOLERANCE
        except (TypeError, ValueError):
            return str(a).strip() != str(b).strip()
    return str(a).strip() != str(b).strip()


def compare(ref: pd.DataFrame, ext: pd.DataFrame) -> list[dict]:
    """
    Compara fila a fila por nombre de alimento.
    Devuelve lista de diferencias encontradas.
    """
    # Columnas comunes a comparar
    ref_cols = set(ref.columns)
    ext_cols = set(ext.columns)
    compare_cols = [c for c in (TEXT_COLS + NUMERIC_COLS) if c in ref_cols and c in ext_cols]

    # Indexar extraído por nombre de alimento para búsqueda rápida
    ext_by_name = {}
    for _, row in ext.iterrows():
        name = str(row.get("alimento", "")).strip()
        if name:
            ext_by_name.setdefault(name, []).append(row)

    diffs = []

    for ref_idx, ref_row in ref.iterrows():
        ref_name = str(ref_row.get("alimento", "")).strip()
        if not ref_name:
            continue

        matches = ext_by_name.get(ref_name)

        if not matches:
            diffs.append({
                "fila_ref": ref_idx + 2,   # +2 para número de fila Excel (1-based + header)
                "alimento": ref_name,
                "tipo": "FALTANTE_EN_EXTRAIDO",
                "columna": "—",
                "valor_ref": "—",
                "valor_extraido": "—",
            })
            continue

        # Tomar el primer match (si hay duplicados, comparar con el primero)
        ext_row = matches[0]

        for col in compare_cols:
            rv = ref_row.get(col)
            ev = ext_row.get(col)
            if values_differ(rv, ev, col):
                diffs.append({
                    "fila_ref": ref_idx + 2,
                    "alimento": ref_name,
                    "tipo": "VALOR_DISTINTO",
                    "columna": col,
                    "valor_ref": rv,
                    "valor_extraido": ev,
                })

    # Alimentos en extraído que no están en referencia
    ref_names = set(str(r).strip() for r in ref["alimento"] if pd.notna(r))
    for ext_idx, ext_row in ext.iterrows():
        ext_name = str(ext_row.get("alimento", "")).strip()
        if ext_name and ext_name not in ref_names:
            diffs.append({
                "fila_ref": "—",
                "alimento": ext_name,
                "tipo": "EXTRA_EN_EXTRAIDO",
                "columna": "—",
                "valor_ref": "—",
                "valor_extraido": "—",
            })

    return diffs


# ──────────────────────────────────────────────────────────────────────────────
# Límites por categoría
# ──────────────────────────────────────────────────────────────────────────────

def build_limits(ext: pd.DataFrame) -> list[dict]:
    """
    Para cada categoría (y subcategoría si existe) devuelve
    el primer y último alimento en orden de aparición.
    """
    limits = []
    groups = []
    seen = {}

    for _, row in ext.iterrows():
        cat = str(row.get("categoria", "")).strip() or "Sin categoría"
        sub = row.get("subcategoria")
        sub = str(sub).strip() if sub and str(sub).strip() not in ("None", "nan", "") else None
        key = (cat, sub)
        if key not in seen:
            seen[key] = {"categoria": cat, "subcategoria": sub, "primero": None, "ultimo": None}
            groups.append(key)
        nombre = str(row.get("alimento", "")).strip()
        if nombre:
            entry = seen[key]
            if entry["primero"] is None:
                entry["primero"] = nombre
            entry["ultimo"] = nombre

    return [seen[k] for k in groups]


# ──────────────────────────────────────────────────────────────────────────────
# Escritura de resultados
# ──────────────────────────────────────────────────────────────────────────────

def write_diffs(diffs: list[dict], path: Path):
    lines = []
    lines.append(SEP)
    lines.append(f"  DIFERENCIAS: {len(diffs)} encontradas")
    lines.append(SEP)

    if not diffs:
        lines.append("  ✓ Sin diferencias — los datos coinciden perfectamente.")
    else:
        # Agrupar por tipo
        faltantes  = [d for d in diffs if d["tipo"] == "FALTANTE_EN_EXTRAIDO"]
        extras     = [d for d in diffs if d["tipo"] == "EXTRA_EN_EXTRAIDO"]
        distintos  = [d for d in diffs if d["tipo"] == "VALOR_DISTINTO"]

        if faltantes:
            lines.append(f"\n  FALTANTES EN EXTRAÍDO ({len(faltantes)}):")
            for d in faltantes:
                lines.append(f"    fila {d['fila_ref']:>4} | {d['alimento']}")

        if extras:
            lines.append(f"\n  EXTRAS EN EXTRAÍDO ({len(extras)}) — no están en el Excel:")
            for d in extras:
                lines.append(f"    {d['alimento']}")

        if distintos:
            lines.append(f"\n  VALORES DISTINTOS ({len(distintos)}):")
            # Agrupar por alimento para legibilidad
            by_food = {}
            for d in distintos:
                by_food.setdefault(d["alimento"], []).append(d)
            for food, ds in by_food.items():
                fila = ds[0]["fila_ref"]
                lines.append(f"\n    fila {fila:>4} | {food}")
                for d in ds:
                    ref_val = f"{d['valor_ref']}" if d["valor_ref"] is not None else "null"
                    ext_val = f"{d['valor_extraido']}" if d["valor_extraido"] is not None else "null"
                    lines.append(f"             {d['columna']:<24} ref={ref_val:<12} extraído={ext_val}")

    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")
    print(f"✓ Diferencias guardadas en: {path}  ({len(diffs)} diferencias)")


def write_limits(limits: list[dict], path: Path):
    lines = []
    for entry in limits:
        cat = entry["categoria"]
        sub = entry["subcategoria"]
        header = f"{cat} > {sub}" if sub else cat
        lines.append(header)
        lines.append(f"  {entry['primero'] or '—'}")
        lines.append(f"  {entry['ultimo']  or '—'}")
        lines.append("")

    path.write_text("\n".join(lines), encoding="utf-8")
    print(f"✓ Límites por categoría guardados en: {path}  ({len(limits)} grupos)")


# ──────────────────────────────────────────────────────────────────────────────
# Consola
# ──────────────────────────────────────────────────────────────────────────────

def print_summary(ref: pd.DataFrame, ext: pd.DataFrame, diffs: list[dict]):
    print(SEP)
    print(f"  Excel de referencia : {len(ref)} filas")
    print(f"  Extraído del PDF    : {len(ext)} filas")
    print(f"  Diferencias         : {len(diffs)}")
    tipos = {}
    for d in diffs:
        tipos[d["tipo"]] = tipos.get(d["tipo"], 0) + 1
    for t, n in tipos.items():
        print(f"    {t:<28} {n:>4}")
    print(SEP)


# ──────────────────────────────────────────────────────────────────────────────
# CLI
# ──────────────────────────────────────────────────────────────────────────────

def _build_parser():
    p = argparse.ArgumentParser(
        description="Depurador: compara Excel de referencia vs extraído del PDF",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    p.add_argument("excel",     type=Path, help="Excel de referencia (.xlsx)")
    p.add_argument("extraido",  type=Path, help="Datos extraídos (.json o .csv)")
    p.add_argument(
        "--diffs",  type=Path, default=Path("diferencias.txt"),
        help="Archivo de salida para diferencias (default: diferencias.txt)",
    )
    p.add_argument(
        "--limits", type=Path, default=Path("limites.txt"),
        help="Archivo de salida para límites por categoría (default: limites.txt)",
    )
    return p


def main():
    args = _build_parser().parse_args()

    for f in (args.excel, args.extraido):
        if not f.exists():
            print(f"✗ Archivo no encontrado: {f}", file=sys.stderr)
            sys.exit(1)

    print(f"\nCargando referencia : {args.excel.name}")
    ref_raw = load_excel(args.excel)
    ref     = normalize(ref_raw)

    print(f"Cargando extraído   : {args.extraido.name}")
    ext_raw = load_extracted(args.extraido)
    ext     = normalize(ext_raw)

    print("Comparando...\n")
    diffs = compare(ref, ext)
    print_summary(ref, ext, diffs)

    write_diffs(diffs, args.diffs)
    limits = build_limits(ext_raw)
    write_limits(limits, args.limits)


if __name__ == "__main__":
    main()