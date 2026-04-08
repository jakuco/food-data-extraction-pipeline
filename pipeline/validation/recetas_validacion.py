"""
pdf_parser.py  v5
=================
Lee el PDF de la Guía Nacional de Nutrición y extrae recetas estructuradas en JSON.

Mejoras integradas:
  - Manejo de fracciones LaTeX ($\frac{1}{2}$)
  - Extracción de formas/estados de los ingredientes (picado, tostado, cocido)
  - Detección de columnas basada en gaps X + verificación de bullets a ambos lados
  - Títulos multi-línea fusionados correctamente
  - Limpieza de ruido de gráficos en nutritional_comment
  - emblematic_food y serving_size sin texto extra

Uso:
    pip install pdfplumber
    python pdf_parser.py guia.pdf
    python pdf_parser.py guia.pdf salida.json
"""

import re
from pathlib import Path
import sys
import json
import pdfplumber

# ═══════════════════════════════════════════════════════════════════════════════
# CONFIGURACIÓN
# ═══════════════════════════════════════════════════════════════════════════════

INPUT_FILE  = sys.argv[1] if len(sys.argv) > 1 else str(
    Path(__file__).resolve().parents[2] / "sources" / "03-guias" / "guia-nutricional-msp-2018.pdf"
)
OUTPUT_FILE = sys.argv[2] if len(sys.argv) > 2 else "recetas_guia.json"

PAGE_RANGES = [
    (28, 29),
    (30, 31),
    (35, 40),
    (49, 70),
    (77, 88),
    (95, 100),
]

def build_page_pairs(ranges):
    pairs = []
    for start, end in ranges:
        p = start
        while p + 1 <= end:
            pairs.append((p, p + 1))
            p += 2
    return pairs

PAGE_PAIRS = build_page_pairs(PAGE_RANGES)


# ═══════════════════════════════════════════════════════════════════════════════
# TABLAS DE DATOS
# ═══════════════════════════════════════════════════════════════════════════════

_FRAC_STR = {
    '½': '0.5', '¼': '0.25', '¾': '0.75',
    '⅓': '0.333', '⅔': '0.667', '⅛': '0.125',
    '⅜': '0.375', '⅝': '0.625', '⅞': '0.875',
}

SYNONYMS = {
    'cebolla larga': 'cebollín', 'cebolla en rama': 'cebollín',
    'cebolla blanca': 'cebollín', 'cebolla de rama': 'cebollín',
    'cebolla verde': 'cebollín', 'cebollita larga': 'cebollín',
    'aceite neutro': 'aceite', 'aceite vegetal': 'aceite',
    'aceite para freir': 'aceite', 'aceite para freír': 'aceite',
    'aceite de freir': 'aceite', 'aceite de freír': 'aceite',
    'aceite vegetal para freir': 'aceite', 'aceite vegetal para freír': 'aceite',
    'aceite de color': 'aceite de achiote', 'aceite con achiote': 'aceite de achiote',
    'culantro': 'cilantro', 'yogurt': 'yogur', 'yogurt natural': 'yogur',
    'sal marina': 'sal', 'aceite de olivo': 'aceite de oliva',
    'aceite girasol': 'aceite de girasol', 'limon': 'limón',
    'camaron': 'camarón', 'azucar': 'azúcar', 'oregano': 'orégano',
    'pure de tomate': 'puré de tomate', 'salsa china': 'salsa de soja',
    # plurales frecuentes en recetas
    'ajos': 'ajo', 'cebollas': 'cebolla', 'tomates': 'tomate',
    'papas': 'papa', 'zanahorias': 'zanahoria', 'huevos': 'huevo',
    'pimientos': 'pimiento', 'ajíes': 'ají', 'ajies': 'ají',
    'limones': 'limón', 'chiles': 'chile',
    # 'verde' solo se sustituye si es el nombre COMPLETO (ver parse_ingredient)
}

LOWER_SET = {
    'sal', 'pimienta', 'comino', 'cilantro', 'orégano', 'achiote', 'perejil',
    'ajo', 'cebolla', 'aceite', 'agua', 'azúcar', 'limón', 'romero', 'tomillo',
    'albahaca', 'laurel', 'jengibre', 'mayonesa', 'harina', 'mantequilla',
    'margarina', 'leche', 'crema', 'queso', 'tomate', 'papa', 'zanahoria',
    'aguacate', 'pimiento', 'huevo', 'arroz', 'carne', 'pollo', 'res', 'cerdo',
    'atún', 'camarón', 'chorizo', 'tocino', 'jamón', 'pasta', 'fideo', 'lenteja',
    'fréjol', 'garbanzo', 'poroto', 'maíz', 'plátano', 'yuca', 'miel', 'vinagre',
    'mostaza', 'salsa', 'caldo', 'vino', 'cerveza', 'ron', 'paprika', 'cúrcuma',
    'curry', 'canela', 'clavo', 'nuez', 'maní', 'almendra', 'ají', 'hielo',
    'manteca', 'zapallo', 'camote', 'remolacha', 'pepino', 'espinaca', 'acelga',
    'col', 'coco',
}

FORMAS = [
    'tostado', 'entero', 'machacado', 'picado', 'cocidos', 'cocido',
    'rallado', 'seco', 'desmenuzado', 'fresco', 'maduro', 'tierno',
    'colmado', 'colmada', 'colmados', 'colmadas',
    'pequeño', 'pequeña', 'pequeños', 'pequeñas',
    'grande', 'grandes', 'mediano', 'mediana',
    'licuado', 'licuada', 'licuados', 'licuadas',
    'molido', 'molida', 'molidos', 'molidas',
    'troceado', 'troceada', 'fileteado', 'fileteada',
]

# Modificadores de origen/tipo que se eliminan del nombre del ingrediente
# Ej: "nabo de campo" → "nabo", "tomate de árbol" NO (es nombre propio)
_ORIGEN_SUFFIXES = re.compile(
    r'\s+de\s+(campo|monte|huerta|río|mar|selva|páramo)\b',
    re.IGNORECASE
)

UNITS = {
    'g': 'g', 'gr': 'g', 'gramo': 'g', 'gramos': 'g',
    'kg': 'kg', 'kilo': 'kg', 'kilos': 'kg', 'kilogramo': 'kg',
    'ml': 'ml', 'cc': 'ml',
    'l': 'l', 'litro': 'l', 'litros': 'l',
    'taza': 'taza', 'tazas': 'taza',
    'cucharaditas': 'cucharadita', 'cucharadita': 'cucharadita',
    'cucharadas': 'cucharada', 'cucharada': 'cucharada',
    'cdta': 'cucharadita', 'cda': 'cucharada', 'cdas': 'cucharada', 'cdtas': 'cucharadita',
    'unidades': 'unidad', 'unidad': 'unidad',
    'dientes': 'diente', 'diente': 'diente',
    'ramitas': 'ramita', 'ramita': 'ramita',
    'ramas': 'rama', 'rama': 'rama',
    'latas': 'lata', 'lata': 'lata',
    'sobre': 'sobre', 'sobres': 'sobre',
    'trozos': 'trozo', 'trozo': 'trozo',
    'filetes': 'filete', 'filete': 'filete',
    'pizcas': 'pizca', 'pizca': 'pizca',
    'puñado': 'puñado',
    'libras': 'lb', 'libra': 'lb', 'lb': 'lb',
    'onzas': 'oz', 'onza': 'oz', 'oz': 'oz',
    'porción': 'porción',
    'hojas': 'hoja', 'hoja': 'hoja',
    'gotas': 'gota', 'gota': 'gota',
    'rebanadas': 'rebanada', 'rebanada': 'rebanada',
    'mano': 'mano', 'barra': 'barra', 'bloque': 'bloque',
    'tajadas': 'tajada', 'tajada': 'tajada',
    'cucharadita colmada': 'cucharadita', 'cucharadas colmadas': 'cucharada',
    'cucharada colmada': 'cucharada', 'cucharaditas colmadas': 'cucharadita',
    'cucharada sopera': 'cucharada', 'cucharadas soperas': 'cucharada',
    'cucharadita cafetera': 'cucharadita', 'cucharaditas cafeteras': 'cucharadita',
    'atado': 'atado', 'atados': 'atado',
    'manojo': 'manojo', 'manojos': 'manojo',
    'cabeza': 'cabeza', 'cabezas': 'cabeza',
}

# Ingredientes cuyo nombre completo incluye "hoja de X"
# Para estos, "hoja" NO es la unidad sino parte del nombre
_HOJA_NOMBRE_COMPLETO = {
    'tipo', 'arrayan', 'arrayán', 'cedron', 'cedrón', 'laurel',
    'higo', 'naranja', 'guanabana', 'guanábana', 'coca',
    'santa maría', 'albahaca negra', 'verde',
}

NUTRITION_KEYS = [
    'energy_kcal', 'cho_g', 'protein_g', 'fat_g',
    'fe_mg', 'ca_mg', 'mg_mg', 'zn_mg',
    'na_mg', 'k_mg', 'p_mg', 'retinol_ug',
    'ascorbic_acid_mg', 'fiber_g'
]

# ═══════════════════════════════════════════════════════════════════════════════
# REGEXES GLOBALES
# ═══════════════════════════════════════════════════════════════════════════════

_HEADER_RE = re.compile(
    r'^(GUÍA NACIONAL DE NUTRICIÓN|4\.\d+\s+DESCRIPCIÓN|5\.\d+\s+DESCRIPCIÓN|'
    r'GRÁFICO\s+\d+|CHO$|Proteínas$|Grasas$|\d+%$|'
    r'SOPA DE CAUCA DE MAÍZ - VARIANTES)',
    re.IGNORECASE
)

_SUBGROUP_LABEL_RE = re.compile(r'^[A-ZÁÉÍÓÚÑ][\w\s]{0,25}:\s*$', re.IGNORECASE)

_AL_GUSTO_RE = re.compile(
    r'\b(al\s+gusto|a\s+gusto|c/n|cantidad\s+necesaria|según\s+su?\s+gusto|a\s+su\s+gusto)\b',
    re.IGNORECASE
)

_OR_RE = re.compile(r'\s+o\s+', re.IGNORECASE)

_UNITS_RE = re.compile(
    r'\b(' + '|'.join(sorted(UNITS.keys(), key=len, reverse=True)) + r')\b',
    re.IGNORECASE
)

_CHART_NOISE_RE = re.compile(
    r'\b(CHO|Proteínas|Grasas)\b|\d+%'
    r'|GRÁFICO\s+\d+[\w\s:áéíóúÁÉÍÓÚñÑ]*'
    r'|MACRONUTRIENTES[\s\w]+'
    r'|PORCENTAJE\s+DEL\s+APORTE[\w\s]+',
    re.IGNORECASE
)


# ═══════════════════════════════════════════════════════════════════════════════
# NORMALIZACIÓN DE FRACCIONES
# ═══════════════════════════════════════════════════════════════════════════════

def _normalise_fractions(text: str) -> str:
    # Fracciones LaTeX: $\frac{1}{2}$ → 0.5
    text = re.sub(r'\$\\frac\{(\d+)\}\{(\d+)\}\$',
                  lambda m: str(round(int(m.group(1)) / int(m.group(2)), 6)), text)
    # Fracciones Unicode
    for uc in _FRAC_STR:
        text = re.sub(r'\d+\s*/\s*' + re.escape(uc), uc, text)
    for uc in _FRAC_STR:
        text = re.sub(re.escape(uc) + r'\s+' + re.escape(uc), uc, text)
    for uc, dec in _FRAC_STR.items():
        if uc not in text:
            continue
        def _replace(m, d=dec, _text=text):
            start = m.start()
            if start > 0 and _text[start - 1] == '/':
                return m.group(0)
            return str(round(float(m.group(1)) + float(d), 6))
        text = re.sub(r'(\d+)\s*' + re.escape(uc), _replace, text)
        text = text.replace(uc, dec)
    return text


# ═══════════════════════════════════════════════════════════════════════════════
# PARSING DE INGREDIENTES
# ═══════════════════════════════════════════════════════════════════════════════

def _parse_number(s: str):
    if not s:
        return None
    s = s.replace(',', '.')
    if '/' in s:
        parts = s.split('/')
        try:
            return round(float(parts[0]) / float(parts[1]), 6)
        except Exception:
            return None
    try:
        return float(s)
    except Exception:
        return None


# Regex para extraer segunda cantidad entre paréntesis al final del nombre
# Ej: "mellocos (1lb)" → ("mellocos", 1.0, "lb")
#     "papas pequeñas (2 lb)" → ("papas", 2.0, "lb")
_SECOND_AMOUNT_RE = re.compile(
    r'\s*\(\s*(\d+(?:[.,/]\d+)?)\s*' +
    r'(' + '|'.join(sorted(UNITS.keys(), key=len, reverse=True)) + r')?\s*\)\s*$',
    re.IGNORECASE
)


def parse_ingredient(raw_line: str) -> dict | None:
    line = raw_line.strip().lstrip('•·-–—* ').strip()
    if not line:
        return None

    line = _normalise_fractions(line)
    # "2cdas" → "2 cdas"
    line = re.sub(r'(\d+(?:[.,]\d+)?)([a-záéíóúñ]{2,})', r'\1 \2', line, flags=re.IGNORECASE)
    # "N unidad y media de X" → "N.5 unidad de X"
    line = re.sub(
        r'^(\d+)\s+(\w+)\s+y\s+media\s+',
        lambda m: str(float(m.group(1)) + 0.5) + ' ' + m.group(2) + ' ',
        line, flags=re.IGNORECASE
    )
    # "N y medio/media" → "N.5"
    line = re.sub(
        r'^(\d+)\s+y\s+medi[oa]\s+',
        lambda m: str(float(m.group(1)) + 0.5) + ' ',
        line, flags=re.IGNORECASE
    )

    # Normalizar cantidad pegada a unidad sin espacio: "2cdas" → "2 cdas"
    line = re.sub(r'(\d+(?:[.,]\d+)?)([a-záéíóúñ]{2,})', r'\1 \2', line, flags=re.IGNORECASE)

    # Detectar "al gusto"
    form_tags = []
    if _AL_GUSTO_RE.search(line):
        form_tags.append('al gusto')
        line = _AL_GUSTO_RE.sub('', line).strip().rstrip(',').strip()

    # Detectar alternativas "X o Y"
    alternatives = None
    or_parts = _OR_RE.split(line)
    if len(or_parts) > 1:
        alt_parts = [p.strip().lower() for p in or_parts[1:] if p.strip()]
        if alt_parts:
            alternatives = alt_parts
        line = or_parts[0].strip()

    # Parsear número + unidad + nombre
    amount = None
    unit = None
    second_amount = None
    second_unit = None
    name = line

    num_m = re.match(r'^(\d+(?:[.,]\d+)?(?:\s*/\s*\d+)?)\s*', line)
    if num_m:
        amount = _parse_number(num_m.group(1))
        rest = line[num_m.end():]
        # Quitar "de" antes de buscar unidad: "¼ de unidad de X" → "unidad de X"
        rest_stripped = re.sub(r'^de\s+', '', rest.strip(), flags=re.IGNORECASE)
        unit_m = _UNITS_RE.match(rest_stripped)
        if unit_m:
            unit = UNITS.get(unit_m.group(1).lower(), unit_m.group(1))
            rest = rest_stripped[unit_m.end():]
        else:
            rest = rest_stripped
        # Quitar "de" inicial del nombre si quedó
        rest = re.sub(r'^de\s+', '', rest.strip(), flags=re.IGNORECASE)
        name = rest.strip().rstrip('.,;').lower()
        # Si la unidad es "hoja/hojas" y el nombre es un ingrediente
        # cuyo nombre completo incluye "hoja de X", reconstruirlo
        _nn = name.lower().translate(str.maketrans('áéíóúñ','aeioun'))
        _hn = {h.translate(str.maketrans('áéíóúñ','aeioun')) for h in _HOJA_NOMBRE_COMPLETO}
        if unit in ('hoja', 'hojas') and _nn in _hn:
            name = f'hoja de {name}'
            unit = None
    else:
        name = line.lower().strip().rstrip('.,;')

    # Limpiar nombre y extraer formas
    name = re.sub(r'^(de|del|la|el|los|las)\s+', '', name, flags=re.IGNORECASE).strip()
    for f in FORMAS:
        patron = r'\b' + f + r'\b'
        if re.search(patron, name, re.IGNORECASE):
            form_tags.append(f)
            name = re.sub(patron, '', name, flags=re.IGNORECASE).strip()

    name = re.sub(r'\s+', ' ', name).strip().strip(',.')

    # Extraer segunda cantidad entre paréntesis del nombre: "mellocos (1lb)" → "mellocos"
    second_amount = None
    second_unit = None
    m2 = _SECOND_AMOUNT_RE.search(name)
    if m2:
        second_amount = _parse_number(m2.group(1))
        raw_unit2 = m2.group(2)
        second_unit = UNITS.get(raw_unit2.lower(), raw_unit2) if raw_unit2 else None
        name = name[:m2.start()].strip().strip(',.')

    # Limpiar preposiciones, artículos y conjunciones solos
    name = re.sub(r'^(de|del|la|el|los|las|un|una)\s+', '', name, flags=re.IGNORECASE).strip()
    name = re.sub(r'\s+(de|del|y|e|o)$', '', name, flags=re.IGNORECASE).strip()

    # Eliminar modificadores de origen genérico: "nabo de campo" → "nabo"
    name = _ORIGEN_SUFFIXES.sub('', name).strip()

    # Aplicar sinónimos solo si el nombre coincide exactamente
    if name in SYNONYMS:
        name = SYNONYMS[name]
    # Caso especial: "verde" solo → "plátano verde"
    elif name == 'verde':
        name = 'plátano verde'
    if name in LOWER_SET:
        name = name

    # Descartar si el nombre resultante es solo preposición, artículo o muy corto
    _STOPWORDS_NOMBRE = {'de', 'del', 'la', 'el', 'los', 'las', 'un', 'una',
                         'y', 'o', 'e', 'a', 'al', 'con', 'sin', 'en', 'por'}
    if not name or len(name) < 2 or name.lower() in _STOPWORDS_NOMBRE:
        return None

    result = {
        'ingredient': name,
        'original_ingredient': raw_line.strip(),
    }
    if second_amount is not None and amount is not None:
        # Hay dos medidas: guardar como lista
        a1 = {'amount': amount}
        if unit: a1['unit'] = unit
        a2 = {'amount': second_amount}
        if second_unit: a2['unit'] = second_unit
        result['amounts'] = [a1, a2]
    else:
        if amount is not None:
            result['amount'] = amount
        if unit:
            result['unit'] = unit
    if form_tags:
        result['form'] = ', '.join(form_tags)
    if alternatives:
        result['alternatives'] = alternatives

    return {k: v for k, v in result.items() if v is not None}


def parse_ingredients_block(block: str) -> list:
    results = []
    # Unir líneas que terminen con " y" (frase cortada por el PDF) con la siguiente
    raw_lines = block.split('\n')
    joined_lines = []
    i = 0
    while i < len(raw_lines):
        line = raw_lines[i]
        # Si la línea termina en " y" o " y " (sin más texto), unir con la siguiente
        if re.search(r'\by\s*$', line.rstrip()) and i + 1 < len(raw_lines):
            next_line = raw_lines[i + 1].strip()
            line = line.rstrip() + ' ' + next_line
            i += 2
        else:
            i += 1
        joined_lines.append(line)
    for line in joined_lines:
        line = line.strip()
        if not line or line.lower().startswith('ingrediente'):
            continue
        # Saltar etiquetas de subgrupo (Panga:, Arroz:, etc.)
        if _SUBGROUP_LABEL_RE.match(line) and not line.startswith('•'):
            continue
        # Solo parsear líneas con bullet o que empiecen con número (cantidad)
        if not line.startswith('•') and not re.match(r'^\d', line):
            continue
        # Para bullets que empiezan con artículo/pronombre ("La cantidad de..."),
        # intentar extraer solo el ingrediente principal antes de "para"/"variará"
        if line.startswith('•') and re.match(r'^•\s*(La|El|Las|Los)\s+', line, re.IGNORECASE):
            # Buscar el ingrediente en el texto: "La cantidad de X para..." → X
            m_ing = re.search(
                r'\bde\s+([a-záéíóúñ]+(?:\s+de\s+[a-záéíóúñ]+)?)'
                r'(?=\s+(?:para|por|variará|que|al|,)|$)',
                line, re.IGNORECASE)
            if m_ing:
                ing_name = m_ing.group(1).strip().lower()
                # Construir línea simplificada con al gusto
                line = f'• {ing_name} al gusto'
        # Lista de ingredientes por coma: sin cantidad inicial + comas
        bullet_content = line.lstrip('• ').strip()
        if (line.startswith('•')
                and ',' in bullet_content
                and not re.match(r'^[\d¼½¾⅓⅔⅛⅜⅝⅞]', bullet_content)):
            # Separar por coma y "y" final
            partes = re.split(r',|\s+y\s+', bullet_content)
            # Verificar que cada parte sea simple (≤3 palabras quitando modificadores)
            partes_limpias = []
            # Detectar forma/modificador en el último elemento (aplica a toda la lista)
            forma_global = None
            for f in FORMAS:
                patron_f = r'\b' + f + r'\b'
                if partes and re.search(patron_f, partes[-1].strip(), re.IGNORECASE):
                    forma_global = f
                    break
            for parte in partes:
                parte = parte.strip().rstrip('.')
                if not parte or len(parte) < 2:
                    continue
                parte = re.sub(r'\bnatural\b', '', parte, flags=re.IGNORECASE).strip()
                partes_limpias.append(parte)
            if partes_limpias and all(len(p.split()) <= 4 for p in partes_limpias):
                for parte in partes_limpias:
                    sub = parse_ingredient(f'• {parte}')
                    if sub and sub.get('ingredient') and len(sub['ingredient']) > 1:
                        # Si hay forma global y el sub no tiene forma, agregarla
                        if forma_global and not sub.get('form'):
                            sub['form'] = forma_global
                        results.append(sub)
                continue
        parsed = parse_ingredient(line)
        if parsed and parsed.get('ingredient') and len(parsed['ingredient']) > 1:
            results.append(parsed)
    return results


# ═══════════════════════════════════════════════════════════════════════════════
# EXTRACCIÓN DE TEXTO DEL PDF — detección de columnas
# ═══════════════════════════════════════════════════════════════════════════════

def _words_to_lines(word_list: list) -> str:
    """Reconstruye texto agrupando palabras por top (línea).
    Si una línea termina en 'y' y la siguiente no tiene bullet,
    la une (continuación cortada por salto de línea en el PDF).
    """
    if not word_list:
        return ""
    lines: dict[int, list] = {}
    for w in word_list:
        top = round(w['top'])
        lines.setdefault(top, []).append(w)
    raw_lines = []
    for top in sorted(lines):
        line_words = sorted(lines[top], key=lambda w: w['x0'])
        raw_lines.append(' '.join(w['text'] for w in line_words))
    # Unir líneas que terminan en " y" con la siguiente si no tiene bullet
    result = []
    i = 0
    while i < len(raw_lines):
        line = raw_lines[i]
        if (re.search(r'\by\s*$', line.rstrip())
                and i + 1 < len(raw_lines)
                and not raw_lines[i + 1].strip().startswith('•')):
            line = line.rstrip() + ' ' + raw_lines[i + 1].strip()
            i += 2
        else:
            i += 1
        result.append(line)
    return '\n'.join(result)


def _detect_columns(page) -> tuple[bool, int]:
    """
    Detecta si la página tiene ingredientes en dos columnas.
    Estrategia robusta basada en posiciones X de bullets:
      1. Agrupar las posiciones X de todos los bullets en grupos separados por >80pts
      2. Si hay 2+ grupos → hay doble columna
      3. El corte es el punto medio entre el X máximo del grupo 1 y el X mínimo del grupo 2
    """
    words = page.extract_words()
    bullet_xs = sorted(set(round(w['x0']) for w in words if w['text'] == '•'))

    if len(bullet_xs) < 2:
        return False, 0

    # Agrupar bullets por cercanía (gap > 80pts = columna distinta)
    col_groups: list[list[int]] = [[bullet_xs[0]]]
    for x in bullet_xs[1:]:
        if x - col_groups[-1][-1] > 80:
            col_groups.append([x])
        else:
            col_groups[-1].append(x)

    if len(col_groups) < 2:
        return False, 0

    # Corte = punto medio entre fin de col1 y inicio de col2
    x_max_col1 = max(col_groups[0])
    x_min_col2 = min(col_groups[1])
    corte = (x_max_col1 + x_min_col2) // 2
    return True, corte


def _extraer_ings_columna_der(texto: str) -> str:
    """
    De la columna derecha extrae solo la sección de ingredientes
    (bullets), descartando cabeceras y pasos numerados.
    """
    lines = texto.split('\n')
    result = []
    in_ings = False
    last_bullet_idx = -1

    for line in lines:
        line = line.strip()
        if not line:
            continue
        if _HEADER_RE.match(line):
            continue
        if re.match(r'^RECETA\s+\d+', line, re.IGNORECASE):
            continue
        if re.match(r'^DE\s+[A-ZÁÉÍÓÚÑ]', line):
            continue
        # Si la línea tiene bullet en medio (texto izq pegado), extraer solo desde el bullet
        if '•' in line and not line.startswith('•'):
            line = line[line.index('•'):].strip()
        # Activar al encontrar subgrupo o bullet
        if _SUBGROUP_LABEL_RE.match(line) or line.startswith('•'):
            in_ings = True
        if not in_ings:
            continue
        # Cortar al llegar a pasos numerados de preparación
        if re.match(r'^\d+\.', line):
            break
        # Descartar fragmentos sin bullet ni subgrupo (restos de col izq)
        if not line.startswith('•') and not _SUBGROUP_LABEL_RE.match(line):
            continue
        result.append(line)
        if line.startswith('•'):
            last_bullet_idx = len(result) - 1

    if last_bullet_idx >= 0:
        return '\n'.join(result[:last_bullet_idx + 1])
    return '\n'.join(result)


def _extraer_titulo_pagina(words: list) -> str:
    """Busca RECETA N: en todas las palabras de la página y reconstruye el título."""
    lines: dict[int, list] = {}
    for w in words:
        t = round(w['top'])
        lines.setdefault(t, []).append(w)

    receta_line_top = None
    receta_x_zone = None
    for t in sorted(lines):
        lw = sorted(lines[t], key=lambda w: w['x0'])
        txt = ' '.join(w['text'] for w in lw)
        if re.search(r'RECETA\s+\d+', txt, re.IGNORECASE):
            receta_line_top = t
            rw = [w for w in lw if re.search(r'RECETA', w['text'], re.IGNORECASE)]
            if rw:
                receta_x_zone = rw[0]['x0']
            break
    if receta_line_top is None:
        return ''
    titulo_parts = []
    x_tolerance = 120
    skipped = 0
    for t in sorted(lines):
        if t < receta_line_top - 5:
            continue
        lw = sorted(lines[t], key=lambda w: w['x0'])
        zona_words = [w for w in lw
                      if receta_x_zone is None
                      or abs(w['x0'] - receta_x_zone) < x_tolerance
                      or w['x0'] < receta_x_zone + x_tolerance]
        if not zona_words:
            continue
        txt = ' '.join(w['text'] for w in zona_words).strip()
        if not txt:
            continue
        if re.search(r'RECETA\s+\d+', txt, re.IGNORECASE):
            titulo_parts.append(txt)
            skipped = 0
        elif titulo_parts:
            if (re.match(r'^[A-ZÁÉÍÓÚÑ][A-ZÁÉÍÓÚÑ\s\-]+$', txt)
                    and not _HEADER_RE.match(txt)
                    and not txt.startswith('•')
                    and len(txt.split()) <= 8
                    and len(titulo_parts) < 5):
                titulo_parts.append(txt)
                skipped = 0
            else:
                skipped += 1
                if skipped >= 2:
                    break
    return '\n'.join(titulo_parts)


def clean_page_text(text: str) -> str:
    lines = text.split('\n')
    cleaned = []
    for line in lines:
        line = line.strip()
        if not line:
            continue
        if re.match(r'^\d{1,3}$', line):
            continue
        if _HEADER_RE.match(line):
            continue
        # Separar líneas que mezclan texto de título/cuadro con bullets
        # Ej: "RECETA 21: JUGO DE QUINUA • 1 ½ cucharada sopera de quinua."
        # Ej: "DE CEBADA CON NARANJILLA • ½ taza de panela"
        if '•' in line and not line.startswith('•'):
            bullet_pos = line.index('•')
            pre_bullet = line[:bullet_pos].strip()
            bullet_part = line[bullet_pos:].strip()
            if bullet_part:
                # Si la parte antes del bullet es título/cuadro, separarla
                cleaned.append(bullet_part)
                if pre_bullet:
                    cleaned.append(pre_bullet)
                continue
        cleaned.append(line)
    return '\n'.join(cleaned)


def extract_page_text(pdf, page_num: int) -> str:
    """
    Extrae texto de una página manejando layouts de 1 o 2 columnas.
    En doble columna: extrae izquierda completa + solo ingredientes de la derecha.
    """
    page  = pdf.pages[page_num - 1]
    words = page.extract_words()
    has_cols, corte = _detect_columns(page)

    if has_cols:
        izq_words = [w for w in words if w['x0'] < corte]
        der_words  = [w for w in words if w['x0'] >= corte]

        texto_izq = _words_to_lines(izq_words)
        texto_der = _words_to_lines(der_words)
        ings_der  = _extraer_ings_columna_der(texto_der)

        # Si el título (RECETA N:) no está en la columna izquierda,
        # buscarlo en toda la página
        titulo_full = _extraer_titulo_pagina(words)
        if titulo_full and 'RECETA' not in texto_izq.upper():
            text = titulo_full + '\n' + texto_izq + ('\n' + ings_der if ings_der else '')
        else:
            text = texto_izq + ('\n' + ings_der if ings_der else '')
    else:
        text = page.extract_text() or ''

    return clean_page_text(text)


# ═══════════════════════════════════════════════════════════════════════════════
# PARSING DE PÁGINA DE RECETA (info + ingredientes + preparación)
# ═══════════════════════════════════════════════════════════════════════════════

def parse_info_page(text: str) -> dict:
    data = {}

    # ── Título ─────────────────────────────────────────────────────────────────
    all_title_m = list(re.finditer(r'RECETA\s+\d+[:\s]+(.+)', text, re.IGNORECASE))
    title_m = max(all_title_m, key=lambda m: len(m.group(1))) if all_title_m else None
    if title_m:
        block = text[title_m.start():]
        parts = []
        for line in block.split('\n'):
            line = line.strip()
            if not line:
                continue
            line = re.split(r'\s*[•·]\s*', line)[0].strip()
            if not line:
                continue
            if re.match(r'^(N[°o]|Tiempo|Método|INFORMACIÓN|Ingredientes)', line, re.IGNORECASE):
                break
            if re.match(r'^\d+\.', line):
                break
            if parts and re.search(r'RECETA\s+\d+', line, re.IGNORECASE):
                break
            if not parts:
                m = re.search(r'RECETA\s+\d+[:\s]+(.+)', line, re.IGNORECASE)
                if m:
                    parts.append(m.group(1).strip())
            elif re.match(r'^[A-ZÁÉÍÓÚÑa-záéíóúñ\s\-]+$', line) and len(parts) < 4:
                parts.append(line)
            else:
                break
        raw = ' '.join(p for p in parts if p).strip()
        raw = re.sub(r'\s+', ' ', raw)
        if raw and not re.search(r'\b\d{2,3}\b', raw):
            data['title'] = raw.title()

    # ── Porciones ──────────────────────────────────────────────────────────────
    por_m = re.search(r'N[°o]?\s*(DE\s+)?porciones[:\s]+(\d+)', text, re.IGNORECASE)
    if por_m:
        data['portions'] = int(por_m.group(2))

    # ── Tiempo de preparación ──────────────────────────────────────────────────
    time_m = re.search(
        r'Tiempo\s+de\s+preparaci[oó]n[:\s]+(\d[\w\s]+?)(?:\s{2,}|Método|Alimentos|$)',
        text, re.IGNORECASE
    )
    if time_m:
        data['preparation_time'] = ' '.join(time_m.group(1).split())

    # ── Método de cocción ──────────────────────────────────────────────────────
    met_m = re.search(
        r'M[eé]todo\s+de\s+cocci[oó]n[:\s]+'
        r'((?:Cocido|Asado|Hervido|Fre[íi]do|Horneado)[\w\s]*?)'
        r'(?:\n|\s{2,}|Alimentos|Origen|Tama|$)',
        text, re.IGNORECASE
    )
    if met_m:
        data['cooking_method'] = ' '.join(met_m.group(1).split())

    # ── Alimento emblemático ────────────────────────────────────────────────────
    emb_m = re.search(
        r'Alimentos\s+emblem[aá]ticos\s+de\s+la\s+receta[:\s]+(.+?)'
        r'(?:\s{2,}|Origen|Forma\s+de\s+consumo|\n)',
        text, re.IGNORECASE
    )
    if emb_m:
        data['emblematic_food'] = emb_m.group(1).strip()

    # ── Tamaño de porción ──────────────────────────────────────────────────────
    size_m = re.search(
        r'Tama[ñn]o\s+(de\s+la\s+|por\s+)?porci[oó]n[:\s]+(.+?)'
        r'(?:\n|INFORMACIÓN|Época|Edades|$)',
        text, re.IGNORECASE
    )
    if size_m:
        data['serving_size'] = size_m.group(2).strip()

    # ── Recomendado para ───────────────────────────────────────────────────────
    rec_m = re.search(r'Recomendado\s+para[:\s]+(.+?)(?:\n|Contrain)', text, re.IGNORECASE)
    if rec_m:
        val = rec_m.group(1).strip()
        if val:
            data['recommended_for'] = val

    # ── Contraindicaciones ─────────────────────────────────────────────────────
    contra_m = re.search(r'Contraindicaci[oó]n[es]*[:\s]+(.+?)(?:\n|Tama)', text, re.IGNORECASE)
    if contra_m:
        val = contra_m.group(1).strip()
        if val:
            data['contraindications'] = val

    # ── Ingredientes ───────────────────────────────────────────────────────────
    all_bullet_lines = []
    ing_m = re.search(
        r'Ingredientes[:\s]*\n(.+?)(?=Forma\s+de\s+preparaci[oó]n|N[°o]?\s*(DE\s+)?porciones)',
        text, re.IGNORECASE | re.DOTALL
    )
    if ing_m:
        ing_block = ing_m.group(1)
        # Reconstruir truncados: "• N unidad pequeña\nde X" → "• N unidad pequeña de X"
        ing_block = re.sub(
            r'(•[^\n]+(?:pequeña|pequeño|grande|mediano|mediana)[^\n]*)\n(de\s+\w)',
            lambda m: m.group(1) + ' ' + m.group(2),
            ing_block, flags=re.IGNORECASE
        )
        lines_block = [l for l in ing_block.split('\n')
                       if not re.match(r'^\s*RECETA\s+\d+', l, re.IGNORECASE)]
        all_bullet_lines.extend(lines_block)
    # Recolectar bullets de todo el texto (col derecha tardía, post-metadata)
    already = set(l.strip() for l in all_bullet_lines if l.strip().startswith('•'))
    for line in text.split('\n'):
        line = line.strip()
        if line.startswith('•') and line not in already:
            all_bullet_lines.append(line)
            already.add(line)
    data['ingredients'] = parse_ingredients_block('\n'.join(all_bullet_lines))

    # ── Preparación ────────────────────────────────────────────────────────────
    prep_m = re.search(
        r'Forma\s+de\s+preparaci[oó]n[:\s]*\n(.+?)'
        r'(?=N[°o]?\s*(DE\s+)?porciones|INFORMACIÓN)',
        text, re.IGNORECASE | re.DOTALL
    )
    if prep_m:
        prep_lines = []
        for line in prep_m.group(1).split('\n'):
            line = line.strip()
            if line and not _HEADER_RE.match(line):
                prep_lines.append(line)
        data['preparation'] = '\n'.join(prep_lines)

    return data


# ═══════════════════════════════════════════════════════════════════════════════
# PARSING DE PÁGINA DE NUTRICIÓN
# ═══════════════════════════════════════════════════════════════════════════════

def _clean_chart_noise(text: str) -> str:
    text = _CHART_NOISE_RE.sub('', text)
    text = re.sub(r'-\s*\n\s*', '', text)
    return ' '.join(text.split())


def parse_nutrition_page(text: str) -> dict:
    data = {}

    # Normalizar comas decimales
    text_n = re.sub(r'(\d),(\d)', r'\1.\2', text)

    # Tabla de 14 valores en línea horizontal
    # Acepta números con punto o coma decimal, y "-----" como valor nulo (→ 0)
    _NUM_OR_NULL = r'(\d+[.,]?\d*|[-]{2,})'
    num_line_m = re.search(
        (_NUM_OR_NULL + r'\s+') * 13 + _NUM_OR_NULL,
        text_n
    )
    if num_line_m:
        try:
            raw_vals = [num_line_m.group(i + 1) for i in range(14)]
            values = []
            for v in raw_vals:
                if re.match(r'^-+$', v):
                    values.append(0.0)   # "-----" → sin dato, guardamos 0
                else:
                    values.append(float(v.replace(',', '.')))
            data['nutrition'] = dict(zip(NUTRITION_KEYS, values))
        except (ValueError, IndexError):
            pass

    # Comentario
    comment_m = re.search(
        r'Comentario[:\s]+(.+?)(?=Bene[f]?[íi]?cios?|Fuente\s+Fotograf|$)',
        text, re.IGNORECASE | re.DOTALL
    )
    if comment_m:
        data['nutritional_comment'] = _clean_chart_noise(comment_m.group(1))

    # Beneficio para la salud
    benefit_m = re.search(
        r'Bene[f]?[íi]?cios?\s+para\s+la\s+salud[:\s]+(.+?)(?=Fuente\s+Fotograf|$)',
        text, re.IGNORECASE | re.DOTALL
    )
    if benefit_m:
        data['health_benefit'] = _clean_chart_noise(benefit_m.group(1))

    # Fuente de la receta
    source_m = re.search(r'Fuente\s+Receta[:\s]+(.+?)(?:\n|$)', text, re.IGNORECASE)
    if source_m:
        data['recipe_source'] = source_m.group(1).strip()

    return data


# ═══════════════════════════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════════════════════════

print(f"📂 Leyendo: {INPUT_FILE}")
print(f"📄 Pares de páginas a procesar: {len(PAGE_PAIRS)}")

recipes = []

with pdfplumber.open(INPUT_FILE) as pdf:
    total_pages = len(pdf.pages)
    print(f"   Total páginas en el PDF: {total_pages}\n")

    for idx, (p_info, p_nutrition) in enumerate(PAGE_PAIRS, start=1):
        if p_info > total_pages or p_nutrition > total_pages:
            print(f"⚠️  Par ({p_info}-{p_nutrition}) fuera del rango ({total_pages} págs.), saltando.")
            continue

        print(f"  Receta {idx:02d}: págs {p_info}-{p_nutrition} ...", end=' ')

        text_info = extract_page_text(pdf, p_info)
        text_nutr = extract_page_text(pdf, p_nutrition)

        info_data = parse_info_page(text_info)
        nutr_data = parse_nutrition_page(text_nutr)

        portions = info_data.get('portions')
        if portions is None:
            por_m2 = re.search(r'N[°o]?\s*(DE\s+)?porciones[:\s]+(\d+)', text_nutr, re.IGNORECASE)
            if por_m2:
                portions = int(por_m2.group(2))

        recipe = {
            'id'               : idx,
            'page_info'        : p_info,
            'page_nutrition'   : p_nutrition,
            'title'            : info_data.get('title', f'Receta {idx}'),
            'portions'         : portions,
            'preparation_time' : info_data.get('preparation_time'),
            'cooking_method'   : info_data.get('cooking_method'),
            'serving_size'     : info_data.get('serving_size'),
            'emblematic_food'  : info_data.get('emblematic_food'),
            'recommended_for'  : info_data.get('recommended_for'),
            'contraindications': info_data.get('contraindications'),
            'ingredients'      : info_data.get('ingredients', []),
            'preparation'      : info_data.get('preparation'),
            'nutrition'        : nutr_data.get('nutrition'),
            'nutritional_comment': nutr_data.get('nutritional_comment'),
            'health_benefit'   : nutr_data.get('health_benefit'),
            'recipe_source'    : nutr_data.get('recipe_source'),
        }

        recipe = {k: v for k, v in recipe.items() if v is not None}
        recipes.append(recipe)

        n_ings = len(recipe.get('ingredients', []))
        has_nutr = '✓' if recipe.get('nutrition') else '✗'
        print(f"✅ '{recipe.get('title', '?')}' ({n_ings} ings | nutr={has_nutr})")

# ── Serialización ─────────────────────────────────────────────────────────────
output_parts = []
for recipe in recipes:
    ings = recipe.get('ingredients', [])
    ing_inline = '[' + ', '.join(json.dumps(i, ensure_ascii=False) for i in ings) + ']'
    body = json.dumps(
        {**recipe, 'ingredients': '__ING__'},
        ensure_ascii=False, indent=2
    ).replace('"__ING__"', ing_inline)
    output_parts.append(body)

with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
    f.write('[\n' + ',\n'.join(output_parts) + '\n]')

# ── Estadísticas ───────────────────────────────────────────────────────────────
total_ings   = sum(len(r.get('ingredients', [])) for r in recipes)
with_nutr    = sum(1 for r in recipes if r.get('nutrition'))
with_comment = sum(1 for r in recipes if r.get('nutritional_comment'))
no_ings      = [r.get('title', '?') for r in recipes if not r.get('ingredients')]

print(f"\n{'─'*65}")
print(f"✅  {len(recipes)} recetas exportadas → {OUTPUT_FILE}")
print(f"   {total_ings} ingredientes totales (prom {total_ings/max(len(recipes),1):.1f})")
print(f"   {with_nutr} con nutrición  |  {with_comment} con comentario")
if no_ings:
    print(f"   ⚠️  Sin ingredientes: {no_ings}")