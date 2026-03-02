#!/usr/bin/env python3
"""
Extractor de tabla de densidades de alimentos del Ecuador
Revista Bitácora Académica USFQ - Vol. 15, mayo 2024

Extrae: código, nombre en español, nombre en inglés, densidad (g/ml),
        subcategoría, sub-subcategoría y categoría principal del documento.

Uso:
    python extract_alimentos.py <archivo.pdf> [--output datos.json]
    python extract_alimentos.py <archivo.pdf> --output datos.csv
    python extract_alimentos.py <archivo.pdf> --page-start 14 --page-end 53

Dependencias:
    pip install pdfplumber
"""

import argparse
import csv
import json
import re
import sys
from pathlib import Path

try:
    import pdfplumber
except ImportError:
    print("Error: pdfplumber no está instalado. Ejecuta: pip install pdfplumber")
    sys.exit(1)


# ─── Constantes ──────────────────────────────────────────────────────────────

HEADER_VALUES = {"código", "alimento", "nombre en inglés", "densidad", "densidad\n(g/ml)"}
CODE_PATTERN  = re.compile(r"^[A-Z]{1,4}\d{3,4}$")

OVERFLOW_MARGIN_PT     = 30
COVER_TITLE_MIN_HEIGHT = 20

_COVER_NOISE = {
    "revista", "bitácora", "académica", "usfq", "mayo", "vol",
    "andrea", "anchundia", "maribel", "chisaguano", "nancy", "castro",
    "gwenyth", "karen", "levy", "joseph", "eisenber", "william", "cevallos",
    "tabla", "de", "densidades", "alimentos", "del", "ecuador",
}

DEFAULT_PDF_PAGE_START = 1
DEFAULT_PDF_PAGE_END   = None


# ─── Clasificadores de filas ──────────────────────────────────────────────────

def is_header_row(row: list) -> bool:
    values = [str(c or "").strip().lower() for c in row]
    non_empty = [v for v in values if v]
    return bool(non_empty) and all(v in HEADER_VALUES for v in non_empty)


def is_data_row(row: list) -> bool:
    if len(row) < 4:
        return False
    return bool(CODE_PATTERN.match(str(row[0] or "").strip()))


def classify_label_row(row: list) -> str | None:
    """
    Clasifica una fila sin código ni densidad que contiene etiquetas de
    categoría. Devuelve:
      - "subcategoria"     si el nombre está en Title Case  (ej: 'Bebidas no carbonatadas')
      - "subsubcategoria"  si el nombre está en MAYÚSCULAS  (ej: 'JUGOS, BATIDOS...')
      - None               si no es una fila de etiqueta
    """
    if len(row) < 4:
        return None
    code   = str(row[0] or "").strip()
    nombre = str(row[1] or "").strip()
    ingles = str(row[2] or "").strip()
    dens   = str(row[3] or "").strip()

    if code or dens or not nombre or not ingles:
        return None
    if CODE_PATTERN.match(nombre):
        return None

    # MAYÚSCULAS → sub-subcategoría; cualquier otra → subcategoría
    if nombre == nombre.upper() and any(c.isalpha() for c in nombre):
        return "subsubcategoria"
    return "subcategoria"


# ─── Utilidades ───────────────────────────────────────────────────────────────

def parse_density(raw: str) -> float | None:
    if not raw:
        return None
    try:
        return float(raw.strip().replace(",", "."))
    except ValueError:
        return None


def infer_top_category(category: str, subcategory_es: str) -> str:
    """
    Devuelve la categoría principal.
    Si hay categoría de portada, esa es la principal.
    Si no, intenta inferirla desde la subcategoría con el mapeo conocido.
    """
    if category:
        return category

    mapping = {
        "cereales y derivados" : "Cereales, tubérculos y plátanos",
        "tubérculos y plátanos": "Cereales, tubérculos y plátanos",
    }
    key = subcategory_es.lower().strip()
    for k, v in mapping.items():
        if k in key:
            return v
    return subcategory_es


# ─── Detección de título en páginas de portada ────────────────────────────────

def detect_cover_title(page) -> str | None:
    """
    Detecta el título de capítulo en una página de portada.
    Las portadas tienen texto grande (>= COVER_TITLE_MIN_HEIGHT pt) sobre
    una imagen, sin tablas de datos.
    """
    for t in page.find_tables():
        rows = t.extract()
        if any(is_data_row([c if c else "" for c in r]) for r in rows if r):
            return None

    title_words = [
        w for w in page.extract_words()
        if w.get("height", 0) >= COVER_TITLE_MIN_HEIGHT
        and w["text"].lower().strip("•.,") not in _COVER_NOISE
        and w["text"].strip()
    ]

    if not title_words:
        return None

    title_words.sort(key=lambda w: (round(w["top"]), w["x0"]))
    return " ".join(w["text"] for w in title_words).strip()


# ─── Recuperación de filas fuera del bbox (fix pdfplumber) ───────────────────

def _row_from_text_line(line: str) -> list[str] | None:
    line = line.strip()
    m_code = re.match(r'^([A-Z]{1,4}\d{3,4})\s+', line)
    if not m_code:
        return None
    code = m_code.group(1)
    rest = line[m_code.end():]
    m_dens = re.search(r'(\d+[.,]\d+)\s*$', rest)
    if not m_dens:
        return None
    density_raw = m_dens.group(1)
    middle = rest[: m_dens.start()].strip()
    half = len(middle) // 2
    return [code, middle[:half].strip(), middle[half:].strip(), density_raw]


def extract_overflow_rows(page, table_bboxes: list) -> list[list[str]]:
    overflow: list[list[str]] = []
    for bbox in table_bboxes:
        x0, top, x1, bottom = bbox
        extended_bottom = min(bottom + OVERFLOW_MARGIN_PT, page.height)
        if extended_bottom <= bottom:
            continue
        strip = page.crop((x0, bottom, x1, extended_bottom))
        strip_table = strip.extract_table()
        if strip_table:
            for row in strip_table:
                row = [c if c else "" for c in row]
                if is_data_row(row):
                    overflow.append(row)
        else:
            for line in (strip.extract_text() or "").splitlines():
                row = _row_from_text_line(line)
                if row and is_data_row(row):
                    overflow.append(row)
    return overflow


# ─── Extracción principal ─────────────────────────────────────────────────────

def extract_records(
    pdf_path: str,
    page_start: int = DEFAULT_PDF_PAGE_START,
    page_end: int | None = DEFAULT_PDF_PAGE_END,
) -> list[dict]:
    """
    Recorre las páginas del PDF y extrae todos los registros con:
      - categoria:         título del capítulo (portada)  ej: 'Bebidas'
      - subcategoria:      fila en Title Case              ej: 'Bebidas no carbonatadas'
      - subsubcategoria:   fila en MAYÚSCULAS              ej: 'JUGOS, BATIDOS DE FRUTA...'
    """
    records: list[dict] = []
    seen_codes: set[str] = set()

    current_category       = ""
    current_subcat_es      = ""
    current_subcat_en      = ""
    current_subsubcat_es   = ""
    current_subsubcat_en   = ""

    def append_row(row: list[str]) -> None:
        code = str(row[0]).strip()
        if code in seen_codes:
            return
        seen_codes.add(code)
        # subcategoria_es: la más específica disponible
        subcat_es = current_subcat_es or current_category
        subcat_en = current_subcat_en
        records.append({
            "codigo"             : code,
            "nombre_es"          : str(row[1]).strip(),
            "nombre_en"          : str(row[2]).strip(),
            "densidad_g_ml"      : parse_density(str(row[3]).strip()),
            "subcategoria_es"    : subcat_es,
            "subcategoria_en"    : subcat_en,
            "subsubcategoria_es" : current_subsubcat_es,
            "subsubcategoria_en" : current_subsubcat_en,
            "categoria"          : infer_top_category(current_category, subcat_es),
        })

    with pdfplumber.open(pdf_path) as pdf:
        total_pages = len(pdf.pages)
        end = min(page_end + 1, total_pages) if page_end is not None else total_pages

        for page_idx in range(page_start, end):
            page = pdf.pages[page_idx]

            # ── 1. Página de portada ─────────────────────────────────────────
            cover_title = detect_cover_title(page)
            if cover_title:
                current_category     = cover_title
                current_subcat_es    = ""
                current_subcat_en    = ""
                current_subsubcat_es = ""
                current_subsubcat_en = ""
                continue

            # ── 2. Tablas de datos ───────────────────────────────────────────
            found_tables = page.find_tables()
            table_bboxes = [t.bbox for t in found_tables]

            for table_obj in found_tables:
                for row in table_obj.extract():
                    row = [c if c else "" for c in row]

                    if is_header_row(row):
                        continue

                    label_type = classify_label_row(row)
                    if label_type == "subcategoria":
                        current_subcat_es    = str(row[1]).strip()
                        current_subcat_en    = str(row[2]).strip()
                        current_subsubcat_es = ""   # reset sub-sub al cambiar sub
                        current_subsubcat_en = ""
                        continue
                    if label_type == "subsubcategoria":
                        current_subsubcat_es = str(row[1]).strip()
                        current_subsubcat_en = str(row[2]).strip()
                        continue

                    if is_data_row(row):
                        append_row(row)

            # ── 3. Filas fuera del bbox ──────────────────────────────────────
            for row in extract_overflow_rows(page, table_bboxes):
                append_row(row)

    records.sort(key=lambda r: (
        re.match(r'^([A-Z]+)', r["codigo"]).group(1),
        int(re.search(r'\d+', r["codigo"]).group()),
    ))
    return records


# ─── Salida ───────────────────────────────────────────────────────────────────

def save_json(records: list[dict], path: str) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)
    print(f"✓ JSON guardado en: {path}  ({len(records)} registros)")


def save_csv(records: list[dict], path: str) -> None:
    if not records:
        print("Sin registros para exportar.")
        return
    fieldnames = list(records[0].keys())
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(records)
    print(f"✓ CSV guardado en: {path}  ({len(records)} registros)")


def print_summary(records: list[dict]) -> None:
    if not records:
        print("No se encontraron registros.")
        return

    by_cat: dict[str, list] = {}
    for r in records:
        key = f"{r['categoria']} > {r['subcategoria_es']}"
        if r['subsubcategoria_es']:
            key += f" > {r['subsubcategoria_es']}"
        by_cat.setdefault(key, []).append(r)

    print(f"\n{'─'*70}")
    print(f"  RESUMEN: {len(records)} alimentos extraídos")
    print(f"{'─'*70}")
    for cat, items in by_cat.items():
        print(f"  {cat[:65]:<65} {len(items):>3}")
    print(f"{'─'*70}\n")

    print("Vista previa (primeros 3 registros):")
    for r in records[:3]:
        print(
            f"  [{r['codigo']}] {r['nombre_es'][:40]:<40} "
            f"| {r['densidad_g_ml']} g/ml | cat={r['categoria']} | sub={r['subcategoria_es']}"
        )
    print()


# ─── CLI ──────────────────────────────────────────────────────────────────────

def pdf_page_to_index(page_number: int) -> int:
    return max(0, page_number - 1)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Extrae la tabla de densidades de alimentos del Ecuador (Bitácora USFQ).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("pdf", help="Ruta al archivo PDF")
    parser.add_argument("--output", "-o", default="datos_alimentos.json",
                        help="Archivo de salida (.json o .csv). Por defecto: datos_alimentos.json")
    parser.add_argument("--page-start", type=int, default=14, metavar="N",
                        help="Primera página del documento a leer (default: 14)")
    parser.add_argument("--page-end", type=int, default=53, metavar="N",
                        help="Última página del documento a leer (default: 53)")
    parser.add_argument("--quiet", "-q", action="store_true",
                        help="No mostrar resumen en consola")

    args = parser.parse_args()

    pdf_path = Path(args.pdf)
    if not pdf_path.exists():
        print(f"Error: No se encontró el archivo '{pdf_path}'")
        sys.exit(1)

    idx_start = pdf_page_to_index(args.page_start)
    idx_end   = pdf_page_to_index(args.page_end)

    print(f"Procesando: {pdf_path.name}")
    print(f"Páginas del documento: {args.page_start} – {args.page_end}")

    records = extract_records(str(pdf_path), page_start=idx_start, page_end=idx_end)

    if not args.quiet:
        print_summary(records)

    output_path = args.output
    if output_path.lower().endswith(".csv"):
        save_csv(records, output_path)
    else:
        if not output_path.lower().endswith(".json"):
            output_path += ".json"
        save_json(records, output_path)


if __name__ == "__main__":
    main()