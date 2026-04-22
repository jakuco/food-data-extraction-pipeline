import json
import re
import argparse
from pathlib import Path
import pdfplumber
import pytesseract
from PIL import Image
import sys


# ---------------------------------------------------------------------------
# OCR
# ---------------------------------------------------------------------------

def rasterizar_pagina(pdf_path: str, page_number: int, dpi: int = 200) -> Image.Image:
    import subprocess, tempfile, os, glob
    with tempfile.TemporaryDirectory() as tmpdir:
        prefix = os.path.join(tmpdir, "pg")
        subprocess.run(
            ["pdftoppm", "-jpeg", "-r", str(dpi),
             "-f", str(page_number), "-l", str(page_number), pdf_path, prefix],
            check=True, capture_output=True,
        )
        imgs = glob.glob(f"{prefix}-*.jpg") + glob.glob(f"{prefix}-*.jpeg")
        if not imgs:
            raise FileNotFoundError(f"Sin imagen para página {page_number}")
        return Image.open(imgs[0]).copy()


def ocr_pagina(img: Image.Image, lang: str = "spa") -> str:
    return pytesseract.image_to_string(img, lang=lang)


def ocr_palabras(img: Image.Image, lang: str = "spa") -> list[dict]:
    """
    Devuelve todas las palabras con coordenadas.
    Incluye palabras de conf=0 (encabezados bold que Tesseract lee mal).
    """
    data = pytesseract.image_to_data(img, lang=lang, output_type=pytesseract.Output.DICT)
    return [
        {
            "text":  w.strip(),
            "x":     data["left"][i],
            "y":     data["top"][i],
            "w":     data["width"][i],
            "h":     data["height"][i],
            "conf":  int(data["conf"][i]),
        }
        for i, w in enumerate(data["text"]) if w.strip()
    ]


# ---------------------------------------------------------------------------
# Extracción de ingredientes por coordenadas (layout 2 columnas)
# ---------------------------------------------------------------------------

def _buscar_y(palabras: list[dict], substrings: list[str]) -> int | None:
    """
    Devuelve la Y de la primera palabra (orden top→bottom) cuyo texto
    contenga alguno de los substrings dados.
    """
    for p in sorted(palabras, key=lambda w: w["y"]):
        t = p["text"].lower()
        if any(s in t for s in substrings):
            return p["y"]
    return None


def _buscar_y_inicio_ingredientes(palabras: list[dict], y_proc: int) -> int | None:
    """
    Estrategia robusta para encontrar el inicio del bloque de ingredientes.
    Primero busca el encabezado "Ingredientes" (puede estar con OCR incorrecto).
    Si no lo encuentra, busca la primera fila de datos con patrón cantidad+unidad
    que esté antes de y_proc.
    """
    _RE_ING_HEADER = re.compile(r"ingred", re.IGNORECASE)
    _RE_CANTIDAD   = re.compile(
        r"^\d|^\(C|^C/n", re.IGNORECASE
    )

    # 1. Buscar encabezado por substring (incluye errores OCR comunes)
    candidatos_header = ["ingred", "ineted", "neted", "Ingredi"]
    for p in sorted(palabras, key=lambda w: w["y"]):
        if p["y"] >= y_proc:
            break
        t = p["text"].lower()
        if any(s.lower() in t for s in candidatos_header):
            return p["y"]

    # 2. Fallback: primera palabra que parece cantidad de ingrediente antes de Procedimiento
    #    Buscar la primera fila con patrón numérico a la izquierda de la imagen (x < 40% del ancho)
    img_w = max(p["x"] + p["w"] for p in palabras) if palabras else 1000
    for p in sorted(palabras, key=lambda w: w["y"]):
        if p["y"] >= y_proc:
            break
        if (p["conf"] > 50
                and p["x"] < img_w * 0.35
                and _RE_CANTIDAD.match(p["text"])):
            # Retroceder unos píxeles para no cortar la primera fila
            return p["y"] - 5
    return None


def extraer_ingredientes_2col(
    palabras:    list[dict],
    y_inicio:    int,
    y_fin:       int,
    img_width:   int,
    tolerancia_y: int = 10,
) -> list[str]:
    """
    Extrae líneas de ingredientes del bloque [y_inicio, y_fin].

    El layout tiene 2 columnas separadas por un separador visual.
    Los umbrales se calculan dinámicamente como porcentaje del ancho de imagen
    para ser robustos ante cualquier resolución DPI:
      - umbral_col2  : 55% del ancho  (divide col1 de col2)
      - zona_sep_ini : 50% del ancho  (inicio zona separador a ignorar)
      - zona_sep_fin : 60% del ancho  (fin zona separador a ignorar)
    """
    umbral_col2  = int(img_width * 0.55)
    sep_x_ini    = int(img_width * 0.50)
    sep_x_fin    = int(img_width * 0.60)

    # Filtrar: buena confianza, en rango Y, excluir separador visual (punto/letra corta en zona media)
    bloque = [
        p for p in palabras
        if p["conf"] >= 0
        and y_inicio <= p["y"] <= y_fin
        and not (sep_x_ini <= p["x"] <= sep_x_fin and len(p["text"]) <= 2)
        and not (p["conf"] < 25 and len(p["text"]) <= 2  # descartar chars sueltos de baja confianza
            and not p["text"].isdigit())           # pero nunca filtrar números
    ]
    if not bloque:
        return []

    # Agrupar por fila usando Y promedio para tolerar variaciones de ±tolerancia_y px
    filas: list[list[dict]] = []
    for p in sorted(bloque, key=lambda w: (w["y"], w["x"])):
        colocado = False
        for fila in filas:
            y_prom = sum(pw["y"] for pw in fila) / len(fila)
            if abs(p["y"] - y_prom) <= tolerancia_y:
                fila.append(p)
                colocado = True
                break
        if not colocado:
            filas.append([p])

    lineas_col1: list[str] = []
    lineas_col2: list[str] = []

    for fila in filas:
        fila_ord = sorted(fila, key=lambda w: w["x"])
        c1 = " ".join(p["text"] for p in fila_ord if p["x"] < umbral_col2)
        c2 = " ".join(p["text"] for p in fila_ord if p["x"] >= umbral_col2)
        if c1.strip():
            lineas_col1.append(c1.strip())
        if c2.strip():
            lineas_col2.append(c2.strip())

    return lineas_col1 + lineas_col2


# ---------------------------------------------------------------------------
# Constantes de parseo
# ---------------------------------------------------------------------------

_RUIDO_HDR = re.compile(
    r"MANUAL\s+PRÁCTICO\s+PARA\s+EL\s+USO\s+DE\s+COCINAS\s+DE\s+INDUCCIÓN",
    re.IGNORECASE,
)
_NUM_PAG  = re.compile(r"^\s*[\(\[]?\d{1,3}[\)\]]?\s*$", re.MULTILINE)
_TITULO   = re.compile(r"^(.+?)\s*\(?\s*(\d+)\s*pax\s*\)?", re.IGNORECASE | re.MULTILINE)
_SEC_ING  = re.compile(r"ingred[ie]+ntes?\s*[:\.,]?",          re.IGNORECASE)
_SEC_PROC = re.compile(r"(?:procedimiento|preparaci[oó]n)\s*[:\.]?", re.IGNORECASE)
_SEC_SUG  = re.compile(r"sugerencia\s+del\s+autor\s*[:\.]?",   re.IGNORECASE)
_POT_LINE = re.compile(
    r"(?:para\s+(?:el\s+)?)?(.+?)\s*[:\-]\s*[Pp]otencia\s+(\d+)\s*\((\d+)\s*min\.?\)",
    re.IGNORECASE,
)

_UNIDADES: dict[str, str] = {
    "gr": "gr", "g": "gr", "kg": "kg", "lb": "lb", "lbs": "lb",
    "ml": "ml", "lt": "litros", "it": "litros", "lit": "litros", "l": "litros",
    "unid": "unidades", "unidades": "unidades",
    "cda": "cuchara",      "cdas": "cucharas",
    "cdta": "cucharadita", "cdtas": "cucharaditas",
    "taza": "taza",        "tazas": "tazas",
    "pza": "pieza",        "pzas": "piezas",
    "diente": "diente",    "dientes": "dientes",
    "hoja": "hoja",        "hojas": "hojas",
    "rama": "rama",        "ramas": "ramas",
    "manojo": "manojo",    "manojos": "manojos",
}

_RE_CANT = re.compile(
    r"^(\d[\d.,/]*)(?:\s*,\s*(\d[\d.]*))?\s*"   # número entero + opcional decimal con coma
    r"(gr\.?|g\.?|kg\.?|lb[s]?\.?|ml\.?|lt\.?|lit\.?|l\.?|unid\.?|unidades?|"
    r"cdas?\.?|cdtas?\.?|tazas?\.?|pzas?\.?|dientes?|hojas?|ramas?|manojos?)\.?\s*"
    r"(.+)",
    re.IGNORECASE,
)


def limpiar_texto(t: str) -> str:
    t = _RUIDO_HDR.sub("", t)
    t = _NUM_PAG.sub("", t)
    return t.strip()


def parsear_ingrediente(linea: str) -> dict | None:
    """Convierte una línea limpia a {cantidad, ingrediente}. Filtra ruido OCR."""
    linea = linea.strip().lstrip("·•-*.: ")
    if not linea or re.fullmatch(r"[:\.\-·•]{1,3}", linea):
        return None
    # Unidad huérfana sin número: "lt. Agua" → solo el nombre
    _um = re.match(r"^(?:lt\.?|lit\.?|lb[s]?\.?|gr\.?|kg\.?|ml\.?)\s+(.+)", linea, re.IGNORECASE)
    if _um:
        linea = _um.group(1).strip()
    # Descartar fragmentos cortos que son ruido OCR
    # (1-3 chars en mayúsculas sin vocales = ruido como "AR", "E", ":")
    if len(linea) <= 3 and re.fullmatch(r"[A-Z:.\-·•]+", linea):
        return None
    # Eliminar prefijo de 1 carácter de ruido OCR (ej: "E 700 gr." → "700 gr.")
    linea = re.sub(r"^[A-Za-z]\s+(?=\d)", "", linea).strip()
    if not linea:
        return None

    # Normalizar C/n (con o sin paréntesis, pegado o separado)
    cn = bool(re.match(r"\(?C/n\.?\)?\s*", linea, re.IGNORECASE))
    limpia = re.sub(r"\(?C/n\.?\)?\s*", "", linea, flags=re.IGNORECASE).strip()

    # Normalizar unidades mal leídas por OCR
    limpia = re.sub(r'\ber\.', 'gr.', limpia, flags=re.IGNORECASE)  # "er." → "gr."
    limpia = re.sub(r'\bIt\.', 'lt.', limpia)                       # "It." → "lt."
    limpia = limpia.replace('|t.', 'lt.').replace('|t ', 'lt ')        # "|t." → "lt."
    # Separar dígito pegado a la unidad: "5lt." → "5 lt.", "5gr." → "5 gr."
    limpia = re.sub(
        r"^(\d[\d.]*)(lb[s]?\.?|gr\.?|g\.?|kg\.?|ml\.?|lt\.?|lit\.?|l\.?|unid\.?|"
        r"cdas?\.?|cdtas?\.?|tazas?\.?|pzas?\.?)(\s|$)",
        r"\1 \2\3", limpia, flags=re.IGNORECASE
    )
    # Normalizar "1," sin decimal seguido de texto → quitar coma sobrante: "1, Lit." → "1 Lit."
    limpia = re.sub(r"^(\d+),\s+(?=[A-Za-záéíóú])", r"\1 ", limpia)
    # Normalizar cantidad con coma decimal: "0, 5 gr." → "0.5 gr."
    limpia = re.sub(
        r"^(\d+),\s*(\d+)\s*(gr\.?|g\.?|kg\.?|ml\.?|lit\.?|l\.?|unid\.?|unidades?|"
        r"cdas?\.?|cdtas?\.?|tazas?\.?|pzas?\.?|dientes?|hojas?|ramas?|manojos?)",
        lambda mo: f"{mo.group(1)}.{mo.group(2)} {mo.group(3)}",
        limpia, flags=re.IGNORECASE
    )

    m = _RE_CANT.match(limpia)
    if m:
        # Reconstruir número si tenía decimal con coma (grupos 1 y 2)
        num_parte1 = m.group(1)
        num_parte2 = m.group(2)   # puede ser None si no hay decimal separado
        num = f"{num_parte1}.{num_parte2}" if num_parte2 else num_parte1
        unidad_raw = m.group(3).rstrip(".").lower()
        unidad = _UNIDADES.get(unidad_raw, unidad_raw)
        nombre = m.group(4).strip()
        # Limpiar fragmentos de unidad que quedaron pegados al nombre ("t. Xxx" → "Xxx", ". Xxx" → "Xxx")
        nombre = re.sub(r"^[a-z]{0,2}\.\s*", "", nombre, flags=re.IGNORECASE).strip()
        if not nombre:
            return None
        return {"cantidad": f"{num} {unidad}", "ingrediente": nombre}
    if cn:
        nombre = limpia if limpia else linea.strip()
        return {"cantidad": "Al gusto", "ingrediente": nombre} if nombre else None
    if limpia and len(limpia) > 1:
        return {"cantidad": None, "ingrediente": limpia}
    return None


# ---------------------------------------------------------------------------
# Parser principal de receta
# ---------------------------------------------------------------------------

def parsear_receta(
    texto:    str,
    palabras: list[dict] | None = None,
    img_width: int | None = None,
) -> dict:
    texto = limpiar_texto(texto)
    r: dict = {
        "nombre":               None,
        "porciones":            None,
        "ingredientes":         [],
        "preparacion":          [],
        "sugerencias":          [],
        "sugerencias_potencia": "",
    }

    # --- Título y porciones ---
    m = _TITULO.search(texto)
    if m:
        r["nombre"]    = m.group(1).strip()
        r["porciones"] = int(m.group(2))
    else:
        for linea in texto.splitlines():
            l = linea.strip()
            if l and not _SEC_ING.match(l):
                r["nombre"] = l
                break

    # --- Ingredientes por coordenadas (robusto ante OCR incorrecto del encabezado) ---
    if palabras and img_width:
        y_proc = _buscar_y(palabras, ["procedimiento", "preparaci"])
        y_ing  = _buscar_y_inicio_ingredientes(palabras, y_proc) if y_proc else None

        if y_ing is not None and y_proc is not None:
            # Si y_ing es el encabezado añadir margen; si ya es la primera fila de datos, no
            margen = int(img_width * 0.015) if any(
                s in (p["text"].lower()) for p in palabras
                if p["y"] == y_ing
                for s in ["ingred", "ineted", "neted"]
            ) else 0
            lineas = extraer_ingredientes_2col(
                palabras,
                y_inicio=y_ing + margen,
                y_fin=y_proc - 5,
                img_width=img_width,
            )
            ings_tmp = []
            for linea in lineas:
                ing = parsear_ingrediente(linea)
                if ing:
                    ings_tmp.append(ing)

            # Fusionar fragmentos de continuación: línea que empieza con "(" o "romero"
            # es la segunda parte del ingrediente anterior (OCR partió la línea)
            ingredientes_fusionados = []
            for ing in ings_tmp:
                nombre = ing["ingrediente"]
                if (ingredientes_fusionados
                        and ing["cantidad"] is None
                        and re.match(r"^[\(\w]", nombre)
                        and ingredientes_fusionados[-1]["ingrediente"].endswith(",")):
                    # Fusionar con el ingrediente anterior
                    ingredientes_fusionados[-1]["ingrediente"] += " " + nombre
                else:
                    ingredientes_fusionados.append(ing)
            r["ingredientes"] = ingredientes_fusionados

    # --- Fallback a texto plano si coordenadas no dieron resultado ---
    if not r["ingredientes"]:
        pos_ing  = _SEC_ING.search(texto)
        pos_proc = _SEC_PROC.search(texto)
        if pos_ing and pos_proc and pos_ing.start() < pos_proc.start():
            _col2 = re.compile(
                r"\s{2,}[·•]?\s*(?=\d[\d.,]*\s*"
                r"(?:gr|kg|ml|lit|l|unid|cdas?|cdtas?|tazas?|pzas?|dientes?|hojas?|ramas?|manojos?)"
                r"|\(C/n\))",
                re.IGNORECASE,
            )
            for linea in texto[pos_ing.end(): pos_proc.start()].splitlines():
                partes: list[str] = []
                for p in _col2.split(linea):
                    partes.extend(re.split(r"\s*[·•]\s+(?=\d|\(C)", p))
                for parte in partes:
                    ing = parsear_ingrediente(parte)
                    if ing:
                        r["ingredientes"].append(ing)

    # --- Preparación ---
    pos_proc = _SEC_PROC.search(texto)
    pos_sug  = _SEC_SUG.search(texto)
    if pos_proc:
        fin    = pos_sug.start() if pos_sug else len(texto)
        bloque = texto[pos_proc.end(): fin].strip()
        parrafos = [p.replace("\n", " ").strip()
                    for p in re.split(r"\n{2,}", bloque) if p.strip()]
        r["preparacion"] = parrafos or [bloque.replace("\n", " ").strip()]

    # --- Sugerencias del autor ---
    if pos_sug:
        lineas_pot: list[str] = []
        lineas_lib: list[str] = []
        for linea in texto[pos_sug.end():].splitlines():
            mp = _POT_LINE.search(linea)
            if mp:
                lineas_pot.append(
                    f"Para {mp.group(1).strip()}: Potencia {mp.group(2)} ({mp.group(3)} min.)"
                )
            else:
                limpia = linea.strip().lstrip("·•-* ")
                # Descartar fragmentos de ruido: 1-2 chars o solo puntuación
                if limpia and len(limpia) > 2 and not re.fullmatch(r"[^a-záéíóúñA-Z]+", limpia):
                    lineas_lib.append(limpia)
        r["sugerencias_potencia"] = "\n".join(lineas_pot)
        if lineas_lib:
            r["sugerencias"].append("\n".join(lineas_lib))

    # Limpiar campos vacíos
    if not r["sugerencias"]:          del r["sugerencias"]
    if not r["sugerencias_potencia"]: del r["sugerencias_potencia"]
    if r["porciones"] is None:        del r["porciones"]

    return {"receta": r}


# ---------------------------------------------------------------------------
# Agrupación de páginas
# ---------------------------------------------------------------------------

def es_continuacion(texto: str) -> bool:
    t = limpiar_texto(texto)
    return not _TITULO.search(t) and not _SEC_ING.search(t)


# ---------------------------------------------------------------------------
# Flujo principal
# ---------------------------------------------------------------------------

def extraer_recetas(
    pdf_path: str,
    desde:    int,
    hasta:    int,
    output:   str,
    dpi:      int  = 200,
    lang:     str  = "spa",
    verbose:  bool = False,
) -> list[dict]:
    path = Path(pdf_path)
    if not path.exists():
        print(f"[ERROR] No se encontró: {pdf_path}", file=sys.stderr)
        sys.exit(1)

    recetas: list[dict]  = []
    texto_acc            = ""
    palabras_acc: list[dict] = []
    img_width_acc: int | None = None

    with pdfplumber.open(pdf_path) as pdf:
        total = len(pdf.pages)
        print(f"[INFO] PDF: {path.name}  |  {total} páginas")
        print(f"[INFO] Procesando páginas {desde}–{hasta}  (DPI={dpi}, lang={lang})")

        for num in range(desde, hasta + 1):
            idx = num - 1
            if idx >= total:
                print(f"[WARN] Página {num} fuera del rango. Deteniendo.")
                break
            if verbose:
                print(f"  → Página {num}…", end=" ", flush=True)

            texto_nativo = pdf.pages[idx].extract_text() or ""
            if len(texto_nativo.strip()) > 50:
                texto_pag       = texto_nativo
                pals_pag        = []
                img_width_pag   = None
                if verbose: print("texto nativo")
            else:
                img             = rasterizar_pagina(pdf_path, num, dpi=dpi)
                img_width_pag   = img.size[0]          # ancho en píxeles → escala dinámica
                texto_pag       = ocr_pagina(img, lang=lang)
                pals_pag        = ocr_palabras(img, lang=lang)
                if verbose: print(f"OCR (img {img.size[0]}×{img.size[1]})")

            if es_continuacion(texto_pag) and texto_acc:
                texto_acc    += "\n" + texto_pag
                palabras_acc += pals_pag
                # Mantener el primer img_width (el de la primera página de la receta)
            else:
                if texto_acc:
                    rec = parsear_receta(texto_acc, palabras_acc or None, img_width_acc)
                    if rec["receta"]["nombre"]:
                        recetas.append(rec)
                texto_acc       = texto_pag
                palabras_acc    = pals_pag
                img_width_acc   = img_width_pag

        if texto_acc:
            rec = parsear_receta(texto_acc, palabras_acc or None, img_width_acc)
            if rec["receta"]["nombre"]:
                recetas.append(rec)

    print(f"[INFO] Recetas extraídas: {len(recetas)}")
    out = Path(output)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(recetas, f, ensure_ascii=False, indent=2)
    print(f"[INFO] Guardado en: {out}")
    return recetas


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    p = argparse.ArgumentParser(
        description="Extrae recetas de un PDF de cocina y las guarda en JSON."
    )
    p.add_argument("pdf",                          help="Ruta al archivo PDF")
    p.add_argument("--desde",   type=int, default=1,          help="Página inicial (default: 1)")
    p.add_argument("--hasta",   type=int, default=None,       help="Página final (default: última)")
    p.add_argument("--output", "-o", default="recetas.json",  help="JSON de salida")
    p.add_argument("--dpi",     type=int, default=200,        help="Resolución OCR (default: 200)")
    p.add_argument("--lang",    default="spa",                help="Idioma Tesseract (default: spa)")
    p.add_argument("--verbose", "-v", action="store_true",    help="Progreso página a página")
    args = p.parse_args()

    hasta = args.hasta
    if hasta is None:
        with pdfplumber.open(args.pdf) as pdf:
            hasta = len(pdf.pages)

    extraer_recetas(
        args.pdf, args.desde, hasta, args.output,
        args.dpi, args.lang, args.verbose,
    )


if __name__ == "__main__":
    main()