"""
Extractor de tabla de composición química de alimentos
=======================================================
Fuente: "Tabla de composición química de los alimentos: basada en
        nutrientes de interés para la población ecuatoriana"
        Revista Bitácora Académica USFQ, Diciembre 2021, Volumen 11
        ISSN 2737-6028 · http://bitacora.usfq.edu.ec
        Autores: Herrera · Chisaguano · Jumbo · Castro · Anchundia

Uso:
    python extract_alimentos.py <archivo.pdf>
    python extract_alimentos.py <archivo.pdf> --output datos.json
    python extract_alimentos.py <archivo.pdf> --output datos.csv
    python extract_alimentos.py <archivo.pdf> --page-start 10 --page-end 68

Dependencias:
    pip install pdfplumber
"""

import argparse
import csv
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import pdfplumber


# ──────────────────────────────────────────────────────────────────────────────
# Constantes
# ──────────────────────────────────────────────────────────────────────────────

_HEADER_MARKERS = {"etneuF", "Alimento", "Nombre en Inglés", "(Kcal)", "(g)", "(mg)"}

_NOISE_PATTERN = re.compile(
    r"Revista|Bitácora|USFQ|Herrera|Chisaguano|Jumbo|Castro|Anchundia|Vol\."
    r"|Tabla de composición"
    r"|basada en nutrientes"
    r"|población ecuatoriana",
    re.IGNORECASE,
)

_N_COLS = 22
_SEP    = "─" * 68

# Límites x aproximados de cada columna en la página (puntos PDF)
# Calibrados sobre el formato estándar de la revista
_COL_BOUNDS = [
    (55,  67),   #  0: fuente
    (68, 165),   #  1: alimento
    (166, 265),  #  2: nombre_en_ingles
    (266, 290),  #  3: energia_kcal
    (291, 318),  #  4: proteina_g
    (319, 346),  #  5: grasa_total_g
    (347, 372),  #  6: carbohidratos_g
    (373, 400),  #  7: fibra_g
    (401, 428),  #  8: ags_g
    (429, 456),  #  9: agm_g
    (457, 484),  # 10: agpi_g
    (485, 512),  # 11: colesterol_mg
    (510, 538),  # 12: calcio_mg
    (538, 566),  # 13: fosforo_mg
    (567, 594),  # 14: hierro_mg
    (591, 622),  # 15: potasio_mg
    (620, 648),  # 16: sodio_mg
    (649, 676),  # 17: zinc_mg
    (677, 704),  # 18: vitamina_c_mg
    (705, 732),  # 19: vitamina_a_ug_ere
    (730, 758),  # 20: folatos_ug
    (759, 800),  # 21: vitamina_b12_ug
]


# ──────────────────────────────────────────────────────────────────────────────
# Utilidades
# ──────────────────────────────────────────────────────────────────────────────

def _clean(v) -> str:
    if v is None:
        return ""
    return " ".join(str(v).split())

def _to_float(value: str):
    v = value.replace(",", ".").strip()
    if not v:
        return None
    try:
        return float(v)
    except ValueError:
        return None

def _has_number(s: str) -> bool:
    return bool(re.search(r"\d", s))

def _is_header_row(cells: list) -> bool:
    return any(c in _HEADER_MARKERS for c in cells)

def _is_subcategory_row(cells: list) -> bool:
    if not cells[0]:
        return False
    return all(not c for c in cells[1:])

def _is_orphan_row(cells: list) -> bool:
    """Fila sin nombre pero con valor numérico en la columna de energía (col 3)."""
    return not cells[1] and not cells[2] and _has_number(cells[3])

# Marcadores que identifican páginas de DATOS (no secciones)
_DATA_PAGE_MARKERS = re.compile(r"\betneuF\b|\bAlimento\b|\bNombre en Inglés\b")

def _detect_section_category(page_text: str):
    if not page_text:
        return None
    # Página de datos: tiene encabezados de tabla (palabras exactas, no substrings)
    if _DATA_PAGE_MARKERS.search(page_text):
        return None
    meaningful = [
        line.strip()
        for line in page_text.splitlines()
        if line.strip() and len(line.strip()) > 4 and not _NOISE_PATTERN.search(line)
    ]
    return " ".join(meaningful) if meaningful else None


# ──────────────────────────────────────────────────────────────────────────────
# Reconstrucción de filas huérfanas
# ──────────────────────────────────────────────────────────────────────────────

def _words_to_row(line_words: list) -> list:
    """
    Convierte palabras de una línea a las 22 columnas usando su posición x.
    """
    col_texts = defaultdict(list)
    for w in line_words:
        cx = (w["x0"] + w["x1"]) / 2
        for i, (lo, hi) in enumerate(_COL_BOUNDS):
            if lo <= cx <= hi:
                col_texts[i].append(w["text"])
                break
    row = [""] * _N_COLS
    for i, parts in col_texts.items():
        row[i] = " ".join(parts)
    return row


def _reconstruct_orphan(page, energy_val: str) -> list | None:
    """
    Busca en las palabras de la página la línea que contiene energy_val
    y reconstruye la fila completa de 22 columnas.

    Maneja nombres partidos en múltiples líneas:
    - Líneas ENCIMA de la energía (grupo más cercano): prefijo del nombre
    - Línea de la energía: fuente + parte central del nombre + todos los datos
    - Líneas DEBAJO de la energía: sufijo del nombre
    """
    import re as _re
    from collections import defaultdict as _dd

    def _is_num(s):
        return bool(_re.match(r'^[\d,\.]+$', s))

    words = page.extract_words()

    for energy_word in (w for w in words if w["text"] == energy_val):
        line_top = energy_word["top"]

        # ── Línea principal (energía ± 8pt) ──────────────────────────────
        line_words = [w for w in words if abs(w["top"] - line_top) < 8]
        row = _words_to_row(line_words)

        # ── Continuación DEBAJO (+4 a +22pt) en zona texto ─────────────
        # Solo tomar palabras cuya línea NO tenga datos numéricos (x>266),
        # para no capturar la última línea del nombre del alimento anterior.
        below_all = [
            w for w in words
            if line_top + 4 < w["top"] < line_top + 22
            and w["x0"] < 266
            and not _is_num(w["text"])
        ]
        below = [
            w for w in below_all
            if not any(
                _is_num(ow["text"]) and ow["x0"] > 266
                for ow in words
                if abs(ow["top"] - w["top"]) < 5
            )
        ]
        b1 = sorted([w for w in below if w["x0"] < 166],  key=lambda w: (w["top"], w["x0"]))
        b2 = sorted([w for w in below if w["x0"] >= 166], key=lambda w: (w["top"], w["x0"]))
        if b1:
            row[1] = (row[1] + " " + " ".join(w["text"] for w in b1)).strip()
        if b2:
            row[2] = (row[2] + " " + " ".join(w["text"] for w in b2)).strip()

        # ── Prefijo ENCIMA (-4 a -25pt): solo si la línea más cercana
        #    no tiene datos numéricos (que indicaría que es una fila completa
        #    del alimento anterior, no la primera línea del nombre actual) ──
        above_all = [
            w for w in words
            if line_top - 25 < w["top"] < line_top - 4
            and w["x0"] < 266
            and not _is_num(w["text"])
        ]
        if above_all:
            groups = _dd(list)
            for w in above_all:
                groups[round(w["top"] / 3) * 3].append(w)
            closest_top = max(groups.keys())
            # Verificar que esa línea NO sea una fila de datos completa
            # (una fila completa tiene números en x > 266)
            closest_full_line = [w for w in words if abs(w["top"] - closest_top) < 6]
            line_has_data = any(
                _is_num(w["text"]) and w["x0"] > 266
                for w in closest_full_line
            )
            if not line_has_data:
                closest = groups[closest_top]
                a1 = sorted([w for w in closest if w["x0"] < 166],  key=lambda w: w["x0"])
                a2 = sorted([w for w in closest if w["x0"] >= 166], key=lambda w: w["x0"])
                if a1:
                    row[1] = (" ".join(w["text"] for w in a1) + " " + row[1]).strip()
                if a2:
                    row[2] = (" ".join(w["text"] for w in a2) + " " + row[2]).strip()

        if row[1] or row[3]:   # nombre o energía presentes → válida
            return row

    return None


# ──────────────────────────────────────────────────────────────────────────────
# Normalización de tabla por página
# ──────────────────────────────────────────────────────────────────────────────

def _fuente_from_energy_line(page, energy_val: str) -> str:
    """
    Busca la fuente (número de referencia) en la misma línea donde
    aparecen los datos numéricos, identificada por el valor de energía.
    Cubre el caso donde pdfplumber desplaza la columna fuente una fila.
    """
    if not energy_val:
        return ""
    words = page.extract_words()
    for ew in (w for w in words if w["text"] == energy_val):
        lt = ew["top"]
        line = [w for w in words if abs(w["top"] - lt) < 5]
        fuentes = [w["text"] for w in line if _COL_BOUNDS[0][0] <= w["x0"] <= _COL_BOUNDS[0][1]]
        if fuentes:
            return fuentes[0]
    return ""


def _normalize_table(page, table: list) -> list:
    """
    Aplica correcciones fila a fila:
    - Descarta encabezados y filas triviales
    - Detecta filas huérfanas y las reconstruye desde las palabras de la página
    - Corrige fuente ausente buscándola en la línea de datos numéricos
    - Limpia celdas
    """
    result = []
    for row in table:
        cells = [_clean(c) for c in row]
        while len(cells) < _N_COLS:
            cells.append("")

        if _is_header_row(cells):
            continue

        if _is_orphan_row(cells):
            fixed = _reconstruct_orphan(page, cells[3])
            if fixed:
                result.append(fixed)
            continue

        # Corregir fuente si está vacía pero hay energía: buscar en la línea de datos
        if not cells[0] and cells[3]:
            fuente = _fuente_from_energy_line(page, cells[3])
            if fuente:
                cells[0] = fuente

        result.append(cells)
    return result


# ──────────────────────────────────────────────────────────────────────────────
# Extractor principal
# ──────────────────────────────────────────────────────────────────────────────

def extract_alimentos(pdf_path: Path, page_start: int = 1, page_end: int = None) -> tuple:
    alimentos = []
    current_category    = "Sin categoría"
    current_subcategory = None

    with pdfplumber.open(pdf_path) as pdf:
        total = len(pdf.pages)
        end   = min(page_end, total) if page_end else total

        for idx in range(page_start - 1, end):
            page = pdf.pages[idx]
            text = page.extract_text() or ""

            # Página de sección → actualizar categoría
            cat = _detect_section_category(text)
            if cat:
                current_category    = cat
                current_subcategory = None
                continue

            # Página de datos → procesar tablas
            for table in page.extract_tables():
                if not table:
                    continue
                if len([r for r in table if any(_clean(c) for c in r)]) < 3:
                    continue

                for cells in _normalize_table(page, table):
                    # Subcategoría interna
                    if _is_subcategory_row(cells):
                        current_subcategory = cells[0]
                        continue

                    nombre = cells[1]
                    if not nombre or nombre in {"Alimento", "etneuF"}:
                        continue

                    alimentos.append({
                        "categoria":         current_category,
                        "subcategoria":      current_subcategory,
                        "fuente":            cells[0] or None,
                        "alimento":          nombre,
                        "nombre_en_ingles":  cells[2] or None,
                        "energia_kcal":      _to_float(cells[3]),
                        "proteina_g":        _to_float(cells[4]),
                        "grasa_total_g":     _to_float(cells[5]),
                        "carbohidratos_g":   _to_float(cells[6]),
                        "fibra_g":           _to_float(cells[7]),
                        "ags_g":             _to_float(cells[8]),
                        "agm_g":             _to_float(cells[9]),
                        "agpi_g":            _to_float(cells[10]),
                        "colesterol_mg":     _to_float(cells[11]),
                        "calcio_mg":         _to_float(cells[12]),
                        "fosforo_mg":        _to_float(cells[13]),
                        "hierro_mg":         _to_float(cells[14]),
                        "potasio_mg":        _to_float(cells[15]),
                        "sodio_mg":          _to_float(cells[16]),
                        "zinc_mg":           _to_float(cells[17]),
                        "vitamina_c_mg":     _to_float(cells[18]),
                        "vitamina_a_ug_ere": _to_float(cells[19]),
                        "folatos_ug":        _to_float(cells[20]),
                        "vitamina_b12_ug":   _to_float(cells[21]),
                    })

    alimentos += _MANUAL_ENTRIES
    return alimentos, page_start, end


# ──────────────────────────────────────────────────────────────────────────────
# Entradas manuales (hardcodeadas)
# Formato: mismo dict que produce el extractor.
# Para agregar más, copiar un bloque y ajustar los valores.
# ──────────────────────────────────────────────────────────────────────────────

_MANUAL_ENTRIES = [
    {
        "categoria":         "Alimentos expresados en 100 ml",          # supuesto: Bebidas en ml
        "subcategoria":      None,
        "fuente":            10,
        "alimento":          "Aguamiel, de agave, fresca",
        "nombre_en_ingles":  "Agave americana, aguamiel, fresh",
        "energia_kcal":      37.28,
        "proteina_g":        0.3,
        "grasa_total_g":     0.01,
        "carbohidratos_g":   12.03,
        "fibra_g":           0.05,
        "ags_g":             None,
        "agm_g":             None,
        "agpi_g":            None,
        "colesterol_mg":     None,
        "calcio_mg":         9.72,
        "fosforo_mg":        4.2,
        "hierro_mg":         0.06,
        "potasio_mg":        14.56,
        "sodio_mg":          5.92,
        "zinc_mg":           0.07,
        "vitamina_c_mg":     14.82,
        "vitamina_a_ug_ere": None,
        "folatos_ug":        None,
        "vitamina_b12_ug":   None,
    },
        {
        "categoria":         "Condimento",          # Fuente: https://www.who.int/es/news-room/fact-sheets/detail/sodium-reduction
        "subcategoria":      None,
        "fuente":            11,
        "alimento":          "Sal de mesa",
        "nombre_en_ingles":  "Table salt",
        "energia_kcal":      0,
        "proteina_g":        0,
        "grasa_total_g":     0,
        "carbohidratos_g":   0,
        "fibra_g":           0,
        "ags_g":             None,
        "agm_g":             None,
        "agpi_g":            None,
        "colesterol_mg":     None,
        "calcio_mg":         0,
        "fosforo_mg":        0,
        "hierro_mg":        0,
        "potasio_mg":       0,
        # El NaCl es ~39 % sodio: 38 700 mg de sodio por cada 100 g de sal.
        # Valor de la Tabla de Composición Nutricional USFQ.
        "sodio_mg":          38700,
        "zinc_mg":           0,
        "vitamina_c_mg":     0,
        "vitamina_a_ug_ere": None,
        "folatos_ug":        None,
        "vitamina_b12_ug":   None,
    },
    # ── Agregar más entradas manuales aquí ────────────────────────────────────
]


# ──────────────────────────────────────────────────────────────────────────────
# Exportadores
# ──────────────────────────────────────────────────────────────────────────────

def _export_json(alimentos: list, path: Path):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(alimentos, f, ensure_ascii=False, indent=2)
    print(f"✓ JSON guardado en: {path}  ({len(alimentos)} registros)")

def _export_csv(alimentos: list, path: Path):
    if not alimentos:
        print("⚠  Sin datos para exportar.")
        return
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(alimentos[0].keys()))
        writer.writeheader()
        writer.writerows(alimentos)
    print(f"✓ CSV guardado en: {path}  ({len(alimentos)} registros)")


# ──────────────────────────────────────────────────────────────────────────────
# Salida en consola
# ──────────────────────────────────────────────────────────────────────────────

def _print_summary(alimentos: list, pdf_name: str, page_start: int, page_end: int):
    print(f"\nProcesando: {pdf_name}")
    print(f"Páginas del documento: {page_start} – {page_end}")
    print(_SEP)
    print(f"  RESUMEN: {len(alimentos)} alimentos extraídos")
    print(_SEP)

    seen  = {}
    order = []
    for a in alimentos:
        key = (a["categoria"], a["subcategoria"])
        if key not in seen:
            seen[key] = 0
            order.append(key)
        seen[key] += 1

    for (cat, sub) in order:
        label = f"  {cat} > {sub}" if sub else f"  {cat}"
        print(f"{label:<64}{seen[(cat, sub)]:>4}")

    print()


# ──────────────────────────────────────────────────────────────────────────────
# CLI
# ──────────────────────────────────────────────────────────────────────────────

def _build_parser():
    p = argparse.ArgumentParser(
        description="Extractor de composición química de alimentos (USFQ)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    p.add_argument("pdf", type=Path, help="PDF con las tablas de alimentos")
    p.add_argument(
        "--output", "-o", type=Path, default=None,
        help="Archivo de salida: .json o .csv (sin esta opción imprime JSON en consola)",
    )
    p.add_argument("--page-start", type=int, default=1,    help="Página inicial (1-based)")
    p.add_argument("--page-end",   type=int, default=None, help="Página final (1-based)")
    return p


def main():
    args = _build_parser().parse_args()

    if not args.pdf.exists():
        print(f"✗ Archivo no encontrado: {args.pdf}", file=sys.stderr)
        sys.exit(1)

    alimentos, p_start, p_end = extract_alimentos(args.pdf, args.page_start, args.page_end)
    _print_summary(alimentos, args.pdf.name, p_start, p_end)

    if args.output is None:
        print(json.dumps(alimentos, ensure_ascii=False, indent=2))
    elif args.output.suffix.lower() == ".csv":
        _export_csv(alimentos, args.output)
    else:
        _export_json(alimentos, args.output)


if __name__ == "__main__":
    main()