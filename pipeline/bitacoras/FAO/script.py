"""
extract_density_db.py
Extrae la tabla de densidades de alimentos del PDF density_DB_v2_0.
La tabla de datos está en las páginas 8 a 23 del documento (índices 7 a 22).
Genera un CSV con las columnas: food_name, density_g_ml, specific_gravity, biblio_id, updated_v2.

Dependencias:
    pip install pdfplumber

Uso:
    python extract_density_db.py                          # usa el PDF por defecto
    python extract_density_db.py mi_archivo.pdf           # especifica otro PDF
    python extract_density_db.py input.pdf output.csv     # especifica PDF y CSV de salida
"""

import sys
import re
import csv
import pdfplumber

# ── Rango de páginas con datos (1-based, inclusive) ──────────────────────────
PAGE_START = 8
PAGE_END   = 23


# ── Índices de columna dentro de cada fila extraída ──────────────────────────
COL_FOOD_NAME       = 0
COL_DENSITY         = 3
COL_SPECIFIC_GRAVITY = 6
COL_BIBLIO_ID       = 9
COL_UPDATED         = 12

# Número mínimo de columnas que debe tener una fila de datos válida
MIN_COLS = 13

# Filas que son encabezados de página o de sección (se descartan)
HEADER_PATTERNS = [
    r"food name and description",
    r"density in g/ml",
    r"including mass",
    r"and bulk density",
    r"specific",
    r"gravity",
    r"biblioid",
    r"update",
    r"version",
]


def is_header_row(row: list) -> bool:
    """Devuelve True si la fila es parte del encabezado de la tabla."""
    text = " ".join(str(c) for c in row if c).lower()
    return any(re.search(p, text) for p in HEADER_PATTERNS)


def is_section_header(row: list) -> bool:
    """
    Devuelve True si la fila es un encabezado de sección
    (p.ej. 'Beverages, non-alcoholic (...)').
    Heurística: tiene nombre en col 0 o 1 pero sin densidad ni gravedad.
    """
    name = (row[COL_FOOD_NAME] or "").strip()
    density = (row[COL_DENSITY] or "").strip() if len(row) > COL_DENSITY else ""
    gravity = (row[COL_SPECIFIC_GRAVITY] or "").strip() if len(row) > COL_SPECIFIC_GRAVITY else ""
    biblio  = (row[COL_BIBLIO_ID] or "").strip()  if len(row) > COL_BIBLIO_ID  else ""
    return bool(name) and not density and not gravity and not biblio


def clean_text(value) -> str:
    """Limpia un valor de celda: None → '', quita saltos de línea internos."""
    if value is None:
        return ""
    return " ".join(str(value).split())   # colapsa whitespace/newlines


def extract_rows(pdf_path: str) -> list[dict]:
    """
    Abre el PDF y extrae todas las filas de datos de la tabla de densidades.
    Retorna una lista de dicts con las claves:
        food_name, density_g_ml, specific_gravity, biblio_id, updated_v2
    """
    records = []

    with pdfplumber.open(pdf_path) as pdf:
        total = len(pdf.pages)
        start_idx = PAGE_START - 1          # convertir a índice 0-based
        end_idx   = min(PAGE_END, total)    # no pasar del total de páginas

        print(f"  PDF tiene {total} páginas. Procesando páginas {PAGE_START}–{end_idx}.")

        for page_num, page in enumerate(pdf.pages[start_idx:end_idx], start=PAGE_START):
            tables = page.extract_tables()

            if not tables:
                print(f"  [Página {page_num}] Sin tablas detectadas, se omite.")
                continue

            # El PDF tiene una tabla por página
            table = tables[0]

            for row in table:
                # Descartar filas cortas
                if len(row) < MIN_COLS:
                    continue

                # Descartar encabezados de tabla
                if is_header_row(row):
                    continue

                # Descartar encabezados de sección
                if is_section_header(row):
                    continue

                food_name = clean_text(row[COL_FOOD_NAME])

                # Si no hay nombre de alimento, la fila no tiene datos útiles
                if not food_name:
                    continue

                density         = clean_text(row[COL_DENSITY])
                specific_gravity = clean_text(row[COL_SPECIFIC_GRAVITY])
                biblio_id       = clean_text(row[COL_BIBLIO_ID])
                updated         = clean_text(row[COL_UPDATED])

                records.append({
                    "food_name":       food_name,
                    "density_g_ml":    density,
                    "specific_gravity": specific_gravity,
                    "biblio_id":       biblio_id,
                    "updated_v2":      updated,
                })

    return records


def save_csv(records: list[dict], output_path: str) -> None:
    """Guarda los registros en un archivo CSV."""
    fieldnames = ["food_name", "density_g_ml", "specific_gravity", "biblio_id", "updated_v2"]

    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(records)


def main():
    # Argumentos opcionales: [pdf_path] [csv_output]
    pdf_path    = sys.argv[1] if len(sys.argv) > 1 else "density_DB_v2_0_01.pdf"
    output_path = sys.argv[2] if len(sys.argv) > 2 else "density_db.csv"

    print(f"Leyendo: {pdf_path}")
    records = extract_rows(pdf_path)

    print(f"Registros encontrados: {len(records)}")
    save_csv(records, output_path)
    print(f"CSV guardado en: {output_path}")

    # Vista previa de las primeras 5 filas
    print("\n── Vista previa (primeras 5 filas) ──")
    for r in records[:5]:
        print(r)


if __name__ == "__main__":
    main()