"""
extraer_gaba.py
===============
Extrae la lista de intercambios de alimentos del PDF:
  GABAS_Guias_Alimentarias_Ecuador_2018-214-221.pdf

Salida: lista de dicts con campos:
  categoria, subcategoria, nombre, medida_comun, peso_g,
  energia_kcal, proteina_g, grasa_g, carbohidrato_g

Uso:
    python extraer_gaba.py                   # imprime JSON en consola
    python extraer_gaba.py --csv out.csv     # también guarda CSV
    python extraer_gaba.py --debug           # activa trazas de depuración
"""

import re
import sys
import json
import csv
from pathlib import Path
import argparse
import pdfplumber

# ──────────────────────────────────────────────────────────────────────────────
# CONFIGURACIÓN
# ──────────────────────────────────────────────────────────────────────────────
# Fuente por defecto: la tabla de densidades GABAS, que se espera en
# sources/02-densidades/ dentro de este repositorio. Puede sobrescribirse
# con --pdf.
SOURCES_DIR = Path(__file__).resolve().parents[3] / "sources"
PDF_PATH = str(SOURCES_DIR / "02-densidades" / "densidades-gaba-ecuador.pdf")

# Patrones para detectar filas de categoría / subcategoría / encabezado
RE_MAIN_CAT   = re.compile(r"^\d+\.\s+[A-ZÁÉÍÓÚÑ]")          # "1. Alimentos…"
RE_SUB_CAT    = re.compile(r"^\d+\.\d+\.\s+")                  # "1.1. Cereales"
RE_HEADER_KW  = re.compile(
    r"(porci[oó]n|medida\s+com[uú]n|peso|energ[ií]a|prote[ií]na|grasa|carbohidrato)",
    re.IGNORECASE
)
RE_NUMBER     = re.compile(r"^\d{1,4}([,\.]\d{1,2})?$")  # "120,00" o "3.20" o "135"

# Columnas numéricas esperadas (índices desde el final de cada fila normalizada)
#  norm_row → [nombre, medida_comun, peso, energia, proteina, grasa, carbo]
NUM_FIELDS = ["peso_g", "energia_kcal", "proteina_g", "grasa_g", "carbohidrato_g"]


# ──────────────────────────────────────────────────────────────────────────────
# UTILIDADES
# ──────────────────────────────────────────────────────────────────────────────
def clean(text):
    """Limpia saltos de línea y espacios extra de una celda."""
    if text is None:
        return ""
    return " ".join(str(text).split())


def is_number(val):
    return bool(RE_NUMBER.match(val.strip()))


def to_float(val):
    """Convierte '120,00' o '120.00' a float. Devuelve None si falla."""
    try:
        return float(val.replace(",", "."))
    except (ValueError, AttributeError):
        return None


def is_header_row(row):
    """Devuelve True si la fila parece un encabezado de tabla."""
    joined = " ".join(clean(c) for c in row if c)
    return bool(RE_HEADER_KW.search(joined))


def is_main_category(text):
    return bool(RE_MAIN_CAT.match(text))


def is_sub_category(text):
    return bool(RE_SUB_CAT.match(text))


def normalize_row(row):
    """
    Devuelve una lista limpia de celdas no vacías.
    Las tablas del PDF tienen columnas vacías/None intercaladas;
    las eliminamos para trabajar con posiciones relativas al final.
    """
    return [clean(c) for c in row if clean(c)]


# ──────────────────────────────────────────────────────────────────────────────
# PARSEO DE UNA TABLA
# ──────────────────────────────────────────────────────────────────────────────
def extract_8col_row(raw_row):
    """
    Tablas de 8 columnas con estructura:
      [nombre, None/vacío, medida_comun, peso, energia, proteina, grasa, carbo]
    Devuelve dict con los campos o None si no aplica.
    """
    if len(raw_row) != 8:
        return None
    cells = [clean(c) for c in raw_row]
    # La segunda celda suele ser vacía (columna decorativa)
    nombre       = cells[0]
    medida_comun = cells[2]
    peso         = cells[3]
    energia      = cells[4]
    proteina     = cells[5]
    grasa        = cells[6]
    carbo        = cells[7]
    if not nombre or is_main_category(nombre) or is_sub_category(nombre):
        return None
    return {
        "nombre"        : nombre,
        "medida_comun"  : medida_comun,
        "peso_g"        : to_float(peso)    if is_number(peso)     else None,
        "energia_kcal"  : to_float(energia) if is_number(energia)  else None,
        "proteina_g"    : to_float(proteina) if is_number(proteina) else None,
        "grasa_g"       : to_float(grasa)   if is_number(grasa)    else None,
        "carbohidrato_g": to_float(carbo)   if is_number(carbo)    else None,
    }


def extract_7col_row(raw_row):
    """
    Tablas de 7 columnas con estructura:
      [nombre, medida_comun, peso, energia, proteina, grasa, carbo]
    """
    if len(raw_row) != 7:
        return None
    cells = [clean(c) for c in raw_row]
    nombre        = cells[0]
    medida_comun  = cells[1]
    peso          = cells[2]
    energia       = cells[3]
    proteina      = cells[4]
    grasa         = cells[5]
    carbo         = cells[6]
    if not nombre or is_main_category(nombre) or is_sub_category(nombre):
        return None
    return {
        "nombre"        : nombre,
        "medida_comun"  : medida_comun,
        "peso_g"        : to_float(peso)     if is_number(peso)     else None,
        "energia_kcal"  : to_float(energia)  if is_number(energia)  else None,
        "proteina_g"    : to_float(proteina) if is_number(proteina) else None,
        "grasa_g"       : to_float(grasa)    if is_number(grasa)    else None,
        "carbohidrato_g": to_float(carbo)    if is_number(carbo)    else None,
    }


def parse_table(table, state, debug=False):
    """
    Procesa las filas de una tabla pdfplumber.
    `state` es un dict mutable que lleva la categoría/subcategoría actual
    y los últimos valores numéricos vistos (para rellenar filas vacías).

    Devuelve lista de dicts de alimentos extraídos de esta tabla.
    """
    records = []

    for raw_row in table:
        norm = normalize_row(raw_row)

        if debug:
            print(f"  [RAW ] {raw_row}")
            print(f"  [NORM] {norm}")

        if not norm:
            continue  # fila completamente vacía

        joined = " ".join(norm)

        # ── 1. Detectar categoría principal (ej. "1. Alimentos feculentos") ──
        if len(norm) == 1 and is_main_category(norm[0]):
            state["categoria"] = norm[0]
            state["subcategoria"] = ""
            if debug:
                print(f"  → CATEGORÍA PRINCIPAL: {norm[0]}")
            continue

        # ── 2. Detectar subcategoría (ej. "1.1. Cereales") ──
        if is_sub_category(norm[0]):
            # La subcategoría puede venir sola o junto con los encabezados de col
            state["subcategoria"] = norm[0]
            # Resetear valores numéricos de relleno al cambiar de sub-grupo
            state["last_nums"] = {}
            if debug:
                print(f"  → SUBCATEGORÍA: {norm[0]}")
            continue

        # ── 3. Descartar filas de encabezado ──
        if is_header_row(raw_row):
            if debug:
                print(f"  → ENCABEZADO (descartado)")
            continue

        # ── 4. Descartar si la primer celda parece encabezado mezclado ──
        # (pasa en pág 4 donde el encabezado quedó en una sola celda larga)
        if RE_HEADER_KW.search(norm[0]) and len(norm) <= 2:
            if debug:
                print(f"  → ENCABEZADO COMPACTO (descartado)")
            continue

        # ── 5. Intentar extraer un alimento ──
        # Estrategia A: columnas fijas (más fiable)
        fields = extract_8col_row(raw_row) or extract_7col_row(raw_row)

        if fields:
            # Si la fila tiene valores numéricos propios, los guardamos
            new_nums = {k: v for k, v in fields.items()
                        if k in NUM_FIELDS and v is not None}
            if new_nums:
                state["last_nums"].update(new_nums)
        else:
            # Estrategia B: fallback por tail numérico (filas irregulares)
            nums_found = {}
            num_cols_rev = list(reversed(NUM_FIELDS))
            tail = list(reversed(norm))
            extracted = 0
            for i, field in enumerate(num_cols_rev):
                if i < len(tail) and is_number(tail[i]):
                    nums_found[field] = to_float(tail[i])
                    extracted += 1
                else:
                    break
            if nums_found:
                state["last_nums"].update(nums_found)
            text_part = norm[:len(norm) - extracted]
            if not text_part:
                if debug:
                    print(f"  → SIN TEXTO (descartado)")
                continue
            fields = {
                "nombre"        : text_part[0],
                "medida_comun"  : text_part[1] if len(text_part) > 1 else "",
                **nums_found,
            }

        # Rellenar con últimos valores para campos ausentes
        nums_to_use = {**state["last_nums"],
                       **{k: v for k, v in fields.items()
                          if k in NUM_FIELDS and v is not None}}

        nombre       = fields["nombre"]
        medida_comun = fields.get("medida_comun", "")

        record = {
            "categoria"     : state.get("categoria", ""),
            "subcategoria"  : state.get("subcategoria", ""),
            "nombre"        : nombre,
            "medida_comun"  : medida_comun,
            "peso_g"        : nums_to_use.get("peso_g"),
            "energia_kcal"  : nums_to_use.get("energia_kcal"),
            "proteina_g"    : nums_to_use.get("proteina_g"),
            "grasa_g"       : nums_to_use.get("grasa_g"),
            "carbohidrato_g": nums_to_use.get("carbohidrato_g"),
        }

        if debug:
            print(f"  → RECORD: {record}")

        records.append(record)

    return records


# ──────────────────────────────────────────────────────────────────────────────
# FUNCIÓN PRINCIPAL
# ──────────────────────────────────────────────────────────────────────────────
def extract(pdf_path=PDF_PATH, debug=False):
    """
    Abre el PDF, recorre todas las páginas y tablas, y devuelve
    una lista de registros de alimentos.
    """
    all_records = []

    # Estado compartido entre páginas (la subcategoría puede cruzar páginas)
    state = {
        "categoria"   : "",
        "subcategoria": "",
        "last_nums"   : {},   # últimos valores numéricos para relleno forward-fill
    }

    with pdfplumber.open(pdf_path) as pdf:
        for page_num, page in enumerate(pdf.pages, start=1):
            tables = page.extract_tables()

            if debug:
                print(f"\n{'='*60}")
                print(f"PÁGINA {page_num}  —  {len(tables)} tabla(s)")
                print(f"{'='*60}")

            for t_idx, table in enumerate(tables):
                if debug:
                    print(f"\n  --- Tabla {t_idx} ({len(table)} filas) ---")

                records = parse_table(table, state, debug=debug)
                all_records.extend(records)

    return all_records


# ──────────────────────────────────────────────────────────────────────────────
# POST-PROCESADO: limpieza de registros inválidos
# ──────────────────────────────────────────────────────────────────────────────
# Palabras clave que indican que una fila no es un alimento real
NOISE_PATTERNS = [
    re.compile(r"^(elaboraci[oó]n|fuente|mesa\s+t[eé]cnica)", re.IGNORECASE),
    re.compile(r"^\d{3,}$"),           # solo número de página
    re.compile(r"^[©®\s]+$"),          # solo símbolos
]

def strip_numeric_prefix(text):
    """Elimina prefijos tipo '1. ', '1.1. ', '4.2. ' al inicio del texto."""
    return re.sub(r"^\d+(\.\d+)*\.\s*", "", text).strip()


def is_noise(record):
    nombre = record["nombre"]
    for pat in NOISE_PATTERNS:
        if pat.match(nombre):
            return True
    # Si nombre es muy corto y sin medida ni valores: basura
    if len(nombre) <= 2 and not record["medida_comun"] and not record["peso_g"]:
        return True
    return False


def clean_records(records):
    # Eliminar ruido
    records = [r for r in records if not is_noise(r)]

    # ── Corregir herencia de categoría ──
    # Las secciones 3 y 4 no tienen encabezado principal visible en el PDF;
    # inferimos la categoría desde la subcategoría.
    CAT_MAP = {
        "3.": "3. Frutas",
        "4.": "4. Carnes, aves, pescados y mariscos, huevos, leguminosas secas y lácteos",
    }
    for r in records:
        sub = r["subcategoria"]
        for prefix, cat_name in CAT_MAP.items():
            if sub.startswith(prefix):
                r["categoria"] = cat_name

    # ── Limpiar prefijos numéricos ──
    for r in records:
        r["categoria"]    = strip_numeric_prefix(r["categoria"])
        r["subcategoria"] = strip_numeric_prefix(r["subcategoria"])
    # Solo aplica cuando la celda tiene MÁS de 60 chars (encabezado pegado es largo)
    noise_in_sub = re.compile(
        r"\s{2,}(porci[oó]n|medida\s+com[uú]n|peso|energ[ií]a|prote[ií]na|grasa|carbohidrato).*",
        re.IGNORECASE | re.DOTALL
    )
    # Caso especial: 4.1 queda con el encabezado completo en una sola línea
    for r in records:
        if "Porción" in r["subcategoria"] and "mariscos" in r["subcategoria"]:
            r["subcategoria"] = "Carnes magras, pescados, mariscos y huevo"

    return records


# ──────────────────────────────────────────────────────────────────────────────
# CLI
# ──────────────────────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(description="Extractor GABA Ecuador")
    parser.add_argument("--pdf",   default=PDF_PATH, help="Ruta al PDF")
    parser.add_argument("--csv",   default=None,     help="Guardar resultado en CSV")
    parser.add_argument("--debug", action="store_true", help="Activar trazas de depuración")
    args = parser.parse_args()

    print(f"[INFO] Extrayendo desde: {args.pdf}", file=sys.stderr)
    raw = extract(args.pdf, debug=args.debug)
    records = clean_records(raw)
    print(f"[INFO] Registros extraídos: {len(raw)}  →  limpios: {len(records)}", file=sys.stderr)

    # ── Salida JSON a consola ──
    print(json.dumps(records, ensure_ascii=False, indent=2))

    # ── Salida CSV opcional ──
    if args.csv:
        fields = ["categoria", "subcategoria", "nombre", "medida_comun",
                  "peso_g", "energia_kcal", "proteina_g", "grasa_g", "carbohidrato_g"]
        with open(args.csv, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            writer.writerows(records)
        print(f"[INFO] CSV guardado en: {args.csv}", file=sys.stderr)


if __name__ == "__main__":
    main()