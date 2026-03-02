import re
import json
import pandas as pd
import math

# ── Formas/presentaciones del ingrediente ────────────────────────────────────
FORMS = re.compile(
    r'\s*\b(molido[s]?|molida[s]?|en\s+polvo|triturado[s]?|triturada[s]?|'
    r'rallado[s]?|rallada[s]?|tostado[s]?|tostada[s]?|'
    r'cocido[s]?|cocida[s]?|cocinado[s]?|cocinada[s]?|'
    r'pelado[s]?|pelada[s]?|picado[s]?|picada[s]?|'
    r'troceado[s]?|troceada[s]?|cortado[s]?|cortada[s]?|'
    r'machacado[s]?|machacada[s]?|majado[s]?|majada[s]?|'
    r'prensado[s]?|prensada[s]?|exprimido[s]?|exprimida[s]?|'
    r'entero[s]?|entera[s]?|fresco[s]?|fresca[s]?|'
    r'seco[s]?|seca[s]?|crudo[s]?|cruda[s]?|'
    r'maduro[s]?|madura[s]?|derretido[s]?|derretida[s]?|'
    r'frito[s]?|frita[s]?|asado[s]?|asada[s]?|hervido[s]?|hervida[s]?|'
    r'en\s+rama[s]?|en\s+grano[s]?|en\s+trozo[s]?|en\s+pasta|en\s+jugo|'
    r'en\s+cuadro[s]?|en\s+cuadrito[s]?|en\s+cubo[s]?|en\s+cubito[s]?|'
    r'en\s+rodaja[s]?|en\s+rebanada[s]?|en\s+juliana[s]?|en\s+julina[s]?|en\s+lamina[s]?|en\s+lámina[s]?|'
    r'en\s+cuarto[s]?|en\s+mitad|en\s+tira[s]?|en\s+loncha[s]?|'
    r'partido[s]?|partida[s]?|desmenuzado[s]?|desmenuzada[s]?|'
    r'remojado[s]?|remojada[s]?|aliñado[s]?|aliñada[s]?|licuado[s]?|licuada[s]?|'
    r'cubeteado[s]?|cubeteada[s]?|'
    r'finamente|grueso[s]?|gruesa[s]?|bien\s+(?=maduro|madura|cocido|cocida|frito|frita)|picadito[s]?|picadita[s]?|lonjeado[s]?|lonjeada[s]?|adobado[s]?|adobada[s]?)\b',
    re.IGNORECASE
)

# Plurales irregulares → singular
PLURALS = {
    'ajos': 'ajo', 'cebollas': 'cebolla', 'tomates': 'tomate',
    'huevos': 'huevo', 'papas': 'papa', 'zanahorias': 'zanahoria',
    'aguacates': 'aguacate', 'limones': 'limón', 'ajíes': 'ají',
    'pimientos': 'pimiento', 'camarones': 'camarón', 'plátanos': 'plátano',
    'chorizos': 'chorizo', 'quesos': 'queso', 'chiles': 'chile',
    'dientes': 'diente', 'ramas': 'rama', 'tallos': 'tallo',
    'tripas': 'tripa', 'vieiras': 'vieira', 'vainitas': 'vainita',
    'tabletas': 'tableta', 'trozos': 'trozo', 'filetes': 'filete',
    'vainas': 'vaina', 'tocinos': 'tocino', 'salchichas': 'salchicha',
    'rábanos': 'rábano', 'tomates': 'tomate',
}

# Sinónimos → forma canónica (se aplican al nombre ya limpio)
SYNONYMS = {
    'sangre de chancho':    'sangre de cerdo',
    'salsa kétchup':        'salsa ketchup',
    'salsa china':          'salsa de soja',
    'tocino o bacon':       'tocino',
    'tocino ahumado':       'tocino',
    'yogurt':               'yogur',
    'yogurt natural':       'yogur',
    'culantro':             'cilantro',
    'pierna de chancho':    'pierna de cerdo',
    'pierna de puerco':     'pierna de cerdo',
    'presa de pollo':       'presa de pollo',
    'presas de pollo':      'presa de pollo',
    'porotos blancos':      'poroto blanco',
    'porotos rojos':        'poroto rojo',
    'queso de res':         'cuajada',
    'sal marina':           'sal',
    'pimenton dulce':       'pimentón dulce',
    'acento':               'sazonador',
    'sazón':                'sazonador',
    'sabora':               'sazonador',
    'sazonador de pollo':   'sazonador',
    'pure de tomate':       'puré de tomate',
    'pernil de cerdo':      'pierna de cerdo',
    'pollo en presas':      'pollo',
    'pollo con piel':       'pollo',
    'pollo adobado':        'pollo',
    'romero o tomillo':     'romero',
    'anos de pimienta dulce': 'pimienta dulce',
    'oregano':              'orégano',
    'limon':                'limón',
    'camaron':              'camarón',
    'azucar':               'azúcar',
    'aceite de freir':      'aceite para freír',
    'aceite de olivo':      'aceite de oliva',
    'aceite girasol':       'aceite de girasol',
    'morrón':               'pimiento morrón',
    'mondongo de vaca':     'mondongo',
    'naranja para jugo':    'naranja',
    'naranjas jugosas':     'naranja',
    'maní ligeramente':     'maní',
    'menudo de borrego':    'menudencias de borrego',

    'queso o mortadela':    'queso',
    'toque de cerveza':     'cerveza',
    'tripa de res':         'tripa',
    'tripas de res':        'tripa',
}

# Ingredientes que son en realidad utensilios o no-alimentos → descartar
DISCARD_PATTERNS = re.compile(
    r'palitos?\s+de\s+madera|yute|recipiente|papel\s+(aluminio|film|manteca)|plástico\s+film|plástico|mortero|'
    r'bolsa\s+plástica|paila|mondadientes|pincho[s]?|brocheta[s]?|'
    r'para\s+(la\s+)?decoraci[oó]n\s*$|para\s+servir\s*$|para\s+acompañar\s*$|'
    r'para\s+(el|la)\s+\w+\s*$|hilo\s+de\s+cocina|pala\s+de\s+madera|'
    r'^paja$|^etc$|^en\s+rect[aá]ngulo|cantidades\s+iguales|bolsa\s+.*hielo|'
    r'funda\s+de\s+hielo|cubitos?\s+de\s+hielo|bolas?\s+de\s+helado|'
    r'moldes?\s+de\s+flan|para\s+relleno\s*$|para\s+crema\s+chantilly',
    re.IGNORECASE
)

# Trailing junk a limpiar del final del nombre
TRAILING_JUNK_NAME = re.compile(
    r'\s*(al\s+gusto|a\s+gusto|c/n|cantidad\s+necesaria|opcional.*$|'
    r'según\s+su\s+gusto|según\s+gusto|a\s+su\s+gusto|'
    r'para\s+(la\s+)?decoraci[oó]n|para\s+servir|para\s+acompañar|'
    r'sin\s+semillas?|sin\s+piel(\s+y\s+sin\s+hueso[s]?)?|sin\s+hueso[s]?|sin\s+grasa|'
    r'pequeño[s]?|pequeña[s]?|mediano[s]?|mediana[s]?|grande[s]?|'
    r'\(.*?\))\s*$',
    re.IGNORECASE
)

# ── Patrón: "10 dientes de ajo (5 enteros y 5 machacados)" ───────────────────
DISTRIBUTED_FORMS = re.compile(
    r'^(.+?)\s*\(\s*(\d+)\s+(\w+)\s+y\s+(\d+)\s+(\w+)\s*\)$',
    re.IGNORECASE
)

def split_distributed_forms(line):
    m = DISTRIBUTED_FORMS.match(line.strip())
    if not m:
        return []
    base_part        = m.group(1).strip()
    amt1, frm1       = m.group(2), m.group(3)
    amt2, frm2       = m.group(4), m.group(5)
    if not FORMS.search(frm1) and not FORMS.search(frm2):
        return []
    base = parse_ingredient(base_part)
    if not base:
        return []
    def clean_form(f):
        fm = FORMS.search(f)
        return fm.group(1).strip().lower() if fm else f.lower()
    return [
        {**base, "amount": amt1, "form": clean_form(frm1)},
        {**base, "amount": amt2, "form": clean_form(frm2)},
    ]


# ── Conversión de cantidades a float ─────────────────────────────────────────
UNICODE_FRACTIONS = {
    '½': 1/2, '¼': 1/4, '¾': 3/4,
    '⅓': 1/3, '⅔': 2/3, '⅛': 1/8,
    '⅜': 3/8, '⅝': 5/8, '⅞': 7/8,
}

def amount_to_float(raw: str) -> float | None:
    if not raw:
        return None
    raw = raw.strip()
    raw = re.sub(r'\s+y\s+medi[oa]\s*$', ' 0.5', raw, flags=re.IGNORECASE)
    for uc, val in UNICODE_FRACTIONS.items():
        if uc in raw:
            integer_part = raw.replace(uc, '').strip().rstrip(',.')
            try:
                return (float(integer_part) if integer_part else 0.0) + val
            except ValueError:
                return val
    frac = re.match(r'^(\d+)\s*/\s*(\d+)$', raw)
    if frac:
        return int(frac.group(1)) / int(frac.group(2))
    try:
        return float(raw.replace(',', '.'))
    except ValueError:
        return None


def parse_ingredient(line):
    line = line.strip()
    if not line:
        return None

    # Pre-limpieza: quitar punto final antes del check de descarte
    line = re.sub(r'\.\s*$', '', line).strip()

    # Descartar utensilios y no-alimentos
    if DISCARD_PATTERNS.search(line):
        return None

    # Descartar tokens de 1-2 caracteres o conectores puros
    if re.match(r'^[oye]$|^\w{1,2}$', line.strip(), re.IGNORECASE):
        return None

    # Limpiar 'y'/'o' sueltos al inicio (residuos del split)
    line = re.sub(r'^y\s+', '', line, flags=re.IGNORECASE).strip()
    # 'o N X' al inicio → eliminar (son alternativas de otra línea)
    if re.match(r'^o\s+[\d½¼¾]', line, re.IGNORECASE):
        return None
    # 'o X' al inicio siendo residuo de split → eliminar el 'o'
    line = re.sub(r'^o\s+de\s+', '', line, flags=re.IGNORECASE).strip()

    # Quitar paréntesis completos ANTES de cualquier otro procesamiento
    line = re.sub(r'\s*\([^)]*\)', '', line).strip()  # (8 lb aprox), (intestinos), etc.
    line = re.sub(r'\s*\([^)]*$', '', line).strip()    # paréntesis sin cerrar al final
    line = re.sub(r'^\(', '', line).strip()              # paréntesis que abre al inicio

    # Limpiar puntos pegados a palabras: "Sal. pimienta" → "Sal pimienta"
    line = re.sub(r'(\w)\.(\ )', r'\1\2', line)
    line = re.sub(r'(\w)\.$', r'\1', line)

    # Manejar guion " - " como separador nombre/forma de preparación
    _dash_suffix = None
    if ' - ' in line:
        _parts = line.split(' - ', 1)
        line = _parts[0].strip()
        _dash_suffix = _parts[1].strip() if len(_parts) > 1 else None

    # Limpiar puntuación suelta al inicio y al final
    line = re.sub(r'^[^a-zA-Z0-9½¼¾⅓⅔⅛⅜⅝⅞]+', '', line)
    line = re.sub(r'[\s:;,\./]+$', '', line)  # also strip trailing slash
    line = line.strip()
    if not line:
        return None

    # Limpiar fracciones duplicadas: "½ ½ de X" → "½ de X"
    line = re.sub(r'^([½¼¾⅓⅔⅛⅜⅝⅞])\s+\1\s+', r'\1 ', line)

    # "El zumo de X" / "zumo de X" → tratar como "jugo de X"
    line = re.sub(r'^[Ee]l\s+zumo\s+de\s+', 'jugo de ', line)
    line = re.sub(r'^[Ee]l\s+', '', line)
    line = re.sub(r'^zumo\s+de\s+', 'jugo de ', line, flags=re.IGNORECASE)

    # "Una/Un/Media/Medio taza/vaso de X" → "0.5/1 taza/vaso de X"
    line = re.sub(r'^[Mm]edia\s+', '0.5 ', line)
    line = re.sub(r'^[Mm]edio\s+', '0.5 ', line)
    line = re.sub(r'^[Uu]na?\s+', '1 ', line)

    # "tzs" / "Tazas" sin "de" → normalizar a "tazas de"
    # "6 tazas agua" → "6 tazas de agua"
    line = re.sub(r'\btzs?\b', 'tazas', line, flags=re.IGNORECASE)
    line = re.sub(r'^(\d[\d\s½¼¾]*)\s+(tazas?)\s+(?!de\s)([a-záéíóúüñ])', r'\1 \2 de \3', line, flags=re.IGNORECASE)

    # "s agua" → residuo de "tzs agua" → "agua"
    line = re.sub(r'^s\s+', '', line, flags=re.IGNORECASE).strip()

    # "tasa" → "taza" (error tipográfico), con o sin número/fracción delante
    line = re.sub(r'\btasa\b', 'taza', line, flags=re.IGNORECASE)

    # "Pizca de X" / "Una pizca de X" / "Un poquito de X" → "1 pizca de X"
    line = re.sub(r'^[Uu]na?\s+pizca\s+', '1 pizca ', line, flags=re.IGNORECASE)
    line = re.sub(r'^[Pp]izca\s+', '1 pizca ', line, flags=re.IGNORECASE)
    line = re.sub(r'^[Uu]n\s+poquito\s+', '1 pizca ', line, flags=re.IGNORECASE)
    line = re.sub(r'^[Pp]oquito\s+', '1 pizca ', line, flags=re.IGNORECASE)
    line = re.sub(r'^[Uu]n\s+poco\s+', '1 pizca ', line, flags=re.IGNORECASE)

    # "pimienta para moler la pimienta" → descartar (instrucción, no ingrediente)
    if re.search(r'para\s+moler', line, re.IGNORECASE):
        return None

    # "N de taza de X" → "N taza de X" (ej: "¾ de taza de arroz")
    line = re.sub(r'^([½¼¾⅓⅔⅛⅜⅝⅞\d][½¼¾\d\s,.]*)\s+de\s+(tazas?|vaso)\s+', r'\1 \2 ', line, flags=re.IGNORECASE)

    # "Tripa(intestinos) de X" → "tripa de X" — paréntesis aclaratorio pegado
    line = re.sub(r'\([^)]*\)', '', line).strip()

    # "vaso de X" / "taza de X" sin número al inicio → agregar "1"
    vaso_match = re.match(r'^(vaso)\s+de\s+(.+)$', line, re.IGNORECASE)
    if vaso_match:
        line = f'1 vaso de {vaso_match.group(2)}'
    taza_match = re.match(r'^(tazas?)\s+de\s+(.+)$', line, re.IGNORECASE)
    if taza_match:
        line = f'1 {taza_match.group(1)} de {taza_match.group(2)}'

    units = (
        r'kg[s]?|g(?=\s|$)|gr[s]?|gramos?|lb[s]?|libras?|litros?|lts?(?:\.)?|ml|cc|'
        r'tazas?|tz\.?|cucharadas?\s*(?:soperas?)?|cucharaditas?|cdas?\.?|cditas?\.?|'
        r'unidades?|dientes?|ramas?|ramitas?|ramitos?|latas?|paquetes?|sobres?|pizcas?|puñados?|atados?|'
        r'tallos?|hojas?|lonjas?|rebanadas?|rodajas?|vasos?|trozos?|filetes?|piezas?|presas?|'
        r'cabezas?|pepas?|cogollos?|ra[íi]ces?|ra[íi]z|sartas?|tarros?|tabletas?|rajas?|rajitas?|'
        r'tenazas?|tapitas?|porciones?|ralladuras?|trozos?|onzas?|oz'
    )
    num = (
        r'(?:'
        r'[\d]+(?:[.,]\d+)?\s*(?:½|¼|¾|⅓|⅔|⅛|⅜|⅝|⅞)'
        r'|[\d]+(?:[.,]\d+)?(?:\s*/\s*[\d]+)?'
        r'|½|¼|¾|⅓|⅔|⅛|⅜|⅝|⅞'
        r')'
    )
    pattern = re.compile(
        r'^(' + num + r')'
        r'(?:'
          r'\s+y\s+(?:medio|media|' + num + r')'
          r'(?:\s+(?:' + units + r'))?'
        r'|'
          r'(?:\s+(?:' + units + r'))?'
        r')'
        r'\s*',
        re.IGNORECASE
    )

    m = pattern.match(line)
    if m:
        raw_qty    = line[:m.end()].strip()
        ingredient = line[m.end():].strip()
        ingredient = re.sub(r'^de\s+', '', ingredient, flags=re.IGNORECASE)

        if re.match(r'^y\s+(medio|media)\b', ingredient, re.IGNORECASE):
            ym = re.match(r'^(y\s+(?:medio|media))\s*', ingredient, re.IGNORECASE)
            if ym:
                raw_qty    = raw_qty + ' ' + ym.group(1)
                ingredient = ingredient[ym.end():].strip()
                ingredient = re.sub(r'^de\s+', '', ingredient, flags=re.IGNORECASE)

        split = re.match(
            r'^(' + num + r'(?:\s+y\s+(?:medio|media|' + num + r'))?)\s*(' + units + r')?$',
            raw_qty, re.IGNORECASE
        )
        if split:
            amount = split.group(1).strip() if split.group(1) else None
            unit   = split.group(2).strip() if split.group(2) else None
        else:
            amount = raw_qty if raw_qty else None
            unit   = None
    else:
        ingredient = line
        amount     = None
        unit       = None

    # Detectar "con o sin X" ANTES de limpiezas que destruirían el patrón
    form = None  # se inicializa aquí, FORMS lo sobreescribirá después si aplica
    _con_o_sin = re.search(r'\s+con\s+o\s+sin\s+(\w+)', ingredient, re.IGNORECASE)
    if _con_o_sin:
        form = f'con o sin {_con_o_sin.group(1)}'
        ingredient = ingredient[:_con_o_sin.start()].strip()

    # Limpiar trailing junk del nombre (iterativo para capturar compuestos como "sin piel y sin hueso")
    prev = None
    while prev != ingredient:
        prev = ingredient
        ingredient = TRAILING_JUNK_NAME.sub('', ingredient).strip()

    # Limpiar "sin X (y sin Y)" al final que no capturó TRAILING_JUNK_NAME
    ingredient = re.sub(r'\s+sin\s+\w+(\s+y\s+sin\s+\w+)*\s*$', '', ingredient, flags=re.IGNORECASE).strip()

    # Quitar paréntesis aclaratorios: "tocte (nuez)" → "tocte", "yuca (pulpa amarilla)" → "yuca"
    ingredient = re.sub(r'\s*\(.*?\)\s*', ' ', ingredient).strip()
    # Paréntesis no cerrado al final: "yuca (pulpa amarilla" → "yuca"
    ingredient = re.sub(r'\s*\([^)]*$', '', ingredient).strip()
    # Paréntesis que abre al inicio: "(plátanos" → "plátanos"
    ingredient = re.sub(r'^\(', '', ingredient).strip()

    # "verde/verdes" solo o seguido de prep → "plátano verde"
    if re.match(r'^(?:plátanos?\s+)?verdes?(?:\s+.*)?$|^verde(?:\s+.*)?$', ingredient, re.IGNORECASE):
        if not re.match(r'^verde\s+(?:limón|aceituna|albahaca|chile|té|pesto|oliva)', ingredient, re.IGNORECASE):
            ingredient = 'plátano verde'
    # "platanos" sin tilde → "plátano"
    ingredient = re.sub(r'^platanos?\b', 'plátano', ingredient, flags=re.IGNORECASE)

    # "en N" / "en N partes" al final → quitar (instrucción de corte)
    ingredient = re.sub(r'\s+en\s+\d+\s*$', '', ingredient, flags=re.IGNORECASE).strip()
    # "pelados y por la mitad" / "y por la mitad" al final → quitar (prep instruction)
    ingredient = re.sub(r'\s+(?:pelados?\s+)?y\s+por\s+la\s+mitad\s*$', '', ingredient, flags=re.IGNORECASE).strip()

    # "X gramos/gr/kg/lb" al final del nombre (ej: "spaghetti 350 gramos") → quitar
    ingredient = re.sub(
        r'\s+\d+(?:[.,]\d+)?\s*(?:gr[s]?|gramos?|kg[s]?|lb[s]?|ml|litros?|g(?=\s|$))\s*$',
        '', ingredient, flags=re.IGNORECASE
    ).strip()

    # Extraer "con [qty] [unit] X" → campo with
    with_ingredient = None
    _con_m1 = re.search(
        r'\s+(?:licuado|disuelto|mezclado|batido|diluido)'
        r'(?:\s+en\s+(una?|[\d½¼¾⅓⅔⅛⅜⅝⅞]+)\s+(tazas?|vasos?|litros?|ml|cc|cucharadas?|cucharaditas?))?\s*'
        r'\s+con\s+(.+)$',
        ingredient, re.IGNORECASE
    )
    if _con_m1:
        _wqty  = _con_m1.group(1)
        _wunit = _con_m1.group(2)
        _wing_raw = _con_m1.group(3).strip()
        if _wqty and _wqty.lower() in {'una', 'un'}:
            _wqty = '1'
        # Si el with_ingredient tiene cantidad propia (ej: '¼ de taza de agua'), parsear
        _wing_parsed = parse_ingredient(_wing_raw)
        if _wing_parsed and _wing_parsed['ingredient'] and (_wing_parsed['amount'] or _wing_parsed['unit']):
            with_ingredient = {
                'ingredient': _wing_parsed['ingredient'],
                'amount':     _wing_parsed['amount'] or amount_to_float(_wqty),
                'unit':       _wing_parsed['unit'] or (_wunit.lower() if _wunit else None),
            }
        else:
            with_ingredient = {
                'ingredient': _wing_raw,
                'amount':     amount_to_float(_wqty),
                'unit':       _wunit.lower() if _wunit else None,
            }
        ingredient = ingredient[:_con_m1.start()].strip()
    else:
        _con_m2 = re.search(
            r'\s+con\s+([\d½¼¾⅓⅔⅛⅜⅝⅞].+)$',
            ingredient, re.IGNORECASE
        )
        if _con_m2:
            _cp = parse_ingredient(_con_m2.group(1).strip())
            if _cp and _cp['ingredient']:
                with_ingredient = {
                    'ingredient': _cp['ingredient'],
                    'amount':     _cp['amount'],
                    'unit':       _cp['unit'],
                }
                ingredient = ingredient[:_con_m2.start()].strip()

    form_match = FORMS.search(ingredient)
    if form_match:
        # Solo sobreescribir form si no fue ya fijado por con_o_sin
        if form is None:
            form = form_match.group(1).strip().lower()
        ingredient = FORMS.sub('', ingredient).strip()
        ingredient = re.sub(r'\s+y\s*$|\s{2,}', ' ', ingredient).strip()
        # Si solo queda un conector tras limpiar → no hay sustantivo real
        if ingredient.strip().lower() in {'o', 'y', 'e', 'de', ''}:
            return None
    # else: form ya definido arriba (None o 'con o sin X')

    # "julinas/julinas" → typo de juliana, extraer como form
    if re.search(r'\bjulinas?\b', ingredient, re.IGNORECASE):
        ingredient = re.sub(r'\s*\bjulinas?\b', '', ingredient, flags=re.IGNORECASE).strip()
        if form is None:
            form = 'en julianas'

    # "bien" y "muy" sueltos → quitar
    ingredient = re.sub(r'\s+bien\s*$', '', ingredient, flags=re.IGNORECASE).strip()
    ingredient = re.sub(r'\s+bien\s+', ' ', ingredient, flags=re.IGNORECASE).strip()
    ingredient = re.sub(r'\s+muy\s*$', '', ingredient, flags=re.IGNORECASE).strip()
    ingredient = re.sub(r'\s+muy\s+', ' ', ingredient, flags=re.IGNORECASE).strip()

    # "de casi N kilo/kg" al final → quitar
    ingredient = re.sub(r'\s+de\s+casi\s+[\d½¼¾]+\s+\w+\s*$', '', ingredient, flags=re.IGNORECASE).strip()
    # "de buen tamaño" al final → quitar
    ingredient = re.sub(r'\s+de\s+buen\s+tamaño\s*$', '', ingredient, flags=re.IGNORECASE).strip()

    # "en N trozos/partes/pedazos" al final → quitar, ya está capturado en form
    ingredient = re.sub(r'\s+en\s+\d+\s+(?:trozos?|partes?|pedazos?|porciones?)\s*$', '', ingredient, flags=re.IGNORECASE).strip()

    # "jugo/zumo de N limones/naranjas" → singular canónico
    jugo_n = re.match(r'^jugo\s+de\s+(?:\d+\s+)?(\w+?)s?\s*$', ingredient, re.IGNORECASE)
    if jugo_n and jugo_n.group(1).lower() in {'limón','limon','naranja','tomate','piña','maracuyá','maracuya'}:
        ingredient = f'jugo de {jugo_n.group(1).lower()}'

    # "kilo de X" al inicio del nombre (unidad que no fue capturada) → quitar
    ingredient = re.sub(r'^(?:un\s+)?(?:kilo[s]?|kg|gramos?)\s+de\s+', '', ingredient, flags=re.IGNORECASE).strip()

    # "X disuelta/disuelto en..." → quitar instrucción de preparación
    ingredient = re.sub(r'\s+disuelt[ao]\s+en\s+.*$', '', ingredient, flags=re.IGNORECASE).strip()

    # "anos de X" → residuo de "granos" donde "gr" fue capturado como unidad
    if ingredient.lower().startswith('anos de '):
        ingredient = 'granos de ' + ingredient[8:]
        unit = None  # restore: no era gr

    # Limpiar adjetivos de tamaño al inicio: "medianas de jengibre" → "jengibre"
    ingredient = re.sub(r'^(pequeño[s]?|pequeña[s]?|mediano[s]?|mediana[s]?|grande[s]?)\s+(de\s+)?', '', ingredient, flags=re.IGNORECASE).strip()

    # Limpiar "y" u "o" sueltos al inicio (residuos de FORMS stripping)
    ingredient = re.sub(r'^y\s+', '', ingredient, flags=re.IGNORECASE).strip()
    ingredient = re.sub(r'^o\s+', '', ingredient, flags=re.IGNORECASE).strip()

    # Si tras la limpieza el nombre empieza con una forma conocida → no hay sustantivo real
    if FORMS.match(ingredient.strip()):
        return None

    # Limpiar trailing "de", "y", "con" que quedan sueltos
    ingredient = re.sub(r'\s+(de|y|con|en)\s*$', '', ingredient, flags=re.IGNORECASE).strip()

    # Limpiar fragmentos de preparación que quedaron en el nombre tras FORMS:
    # "ajo y fino" → "ajo"  ("y picado muy fino" fue mal partido)
    ingredient = re.sub(r'\s+y\s+(?:muy\s+)?(?:fino|grueso|pequeño|grande)\s*$', '', ingredient, flags=re.IGNORECASE).strip()
    ingredient = re.sub(r'\s+y\s+(?:picado|cortado|troceado|rallado)\s+(?:muy\s+)?\w+\s*$', '', ingredient, flags=re.IGNORECASE).strip()

    # Propagar sufijo del guion al form si form aún es None
    if _dash_suffix is not None and form is None:
        # Limpiar el sufijo: quitar adverbios redundantes
        _clean_suffix = re.sub(r'^bien\s+', '', _dash_suffix, flags=re.IGNORECASE).strip()
        form = _clean_suffix

    if not ingredient:
        return None

    # Descartar si el nombre es solo una forma (sin sustantivo real)
    # ej: "rallado o desmenuzado" — no tiene ingrediente base
    _only_form = FORMS.search(ingredient)
    if _only_form and _only_form.start() == 0 and len(ingredient.strip()) < 25:
        # El nombre empieza con una forma conocida y es corto → probablemente incompleto
        _stripped = FORMS.sub('', ingredient).strip()
        _stripped = re.sub(r'^(o|y|e|de)\s+', '', _stripped, flags=re.IGNORECASE).strip()
        if len(_stripped) <= 3:  # solo quedó ruido
            return None

    # Normalizar plurales
    ingredient_lower = ingredient.strip().lower()
    if ingredient_lower in PLURALS:
        ingredient = PLURALS[ingredient_lower]

    # Aplicar sinónimos canónicos
    ingredient_lower = ingredient.strip().lower()
    if ingredient_lower in SYNONYMS:
        ingredient = SYNONYMS[ingredient_lower]

    # Convertir amount a float
    amount_float = amount_to_float(amount)

    # Fracción sola sin unidad → unit = "unidad"
    if amount_float is not None and unit is None and amount_float < 1:
        unit = 'unidad'

    # Extraer alternativas: "X o Y" → ingredient: X, alternatives: [Y]
    alternatives = None
    if ' o ' in ingredient.lower():
        parts = re.split(r'\s+o\s+', ingredient, flags=re.IGNORECASE)
        parts = [p.strip() for p in parts if p.strip()]
        if len(parts) >= 2:
            ingredient = parts[0]
            alternatives = parts[1:]
            # Si el ingrediente principal quedó vacío o es ruido, descartar
            if not ingredient or re.match(r'^(o|y|e|de|del|la|el)$', ingredient, re.IGNORECASE):
                return None

    return {
        "ingredient":   ingredient,
        "amount":       amount_float,
        "unit":         unit,
        "form":         form,
        "alternatives": alternatives,
        "with":         with_ingredient,
        "notes":        None,  # populated by parse_ingredients with current_section
    }


# ── Split de líneas compuestas ────────────────────────────────────────────────

TRAILING_JUNK = re.compile(
    r'\s*(al\s+gusto|a\s+gusto|c/n|cantidad\s+necesaria|en\s+polvo|negra|blanca)$',
    re.IGNORECASE
)

KNOWN_INGREDIENTS = [
    'sal', 'pimienta', 'comino', 'cilantro', 'orégano', 'achiote',
    'perejil', 'ajo', 'cebolla', 'aceite', 'agua', 'azúcar', 'limón',
    'romero', 'tomillo', 'albahaca', 'laurel', 'jengibre',
]

# Ingredientes que cuando van con "o" son alternativas, no compuestos
ALTERNATIVE_INGREDIENTS = {
    # Hierbas y especias
    'romero', 'tomillo', 'albahaca', 'perejil', 'cilantro', 'orégano',
    'sal', 'pimienta', 'repollo', 'col', 'chillangua', 'laurel',
    # Lácteos y quesos
    'queso', 'quesillo', 'mozzarella', 'parmesano', 'crema de leche', 'leche', 'yogur', 'yogurt',
    # Proteínas
    'chorizo', 'chicharrón', 'mortadela', 'tocino', 'jamón',
    'corvina', 'atún', 'tilapia', 'albacora', 'dorado', 'bagre',
    'langostino', 'camarón', 'almeja', 'concha', 'cangrejo', 'pulpo',
    'cabrito', 'cordero', 'cerdo', 'pollo', 'gallina', 'res',
    # Vegetales y frutas
    'pimiento rojo', 'pimiento verde', 'ají', 'chile',
    'naranja', 'limón', 'mandarina', 'maracuyá', 'piña', 'mora',
    'banana', 'guineo', 'manzana', 'durazno',
    # Endulzantes y líquidos
    'panela', 'piloncillo', 'azúcar', 'miel',
    'agua', 'caldo de pollo', 'caldo de res', 'caldo de verduras',
    'cerveza', 'chicha', 'vino', 'ron', 'aguardiente', 'coñac', 'brandy',
    # Grasas y aceites
    'aceite', 'achiote', 'mantequilla', 'margarina', 'manteca',
    # Granos y cereales
    'maíz', 'choclo', 'arroz', 'fréjol', 'frejol', 'poroto', 'garbanzo',
    # Otros
    'maní', 'tocte', 'nuez', 'almendra', 'avellana',
    'pasta de tomate', 'salsa de tomate', 'puré de tomate',
    'crema batida', 'chantilly', 'nata',
}

# Colores que al ir con "y" indican dos ingredientes del mismo tipo
COLOR_SPLIT = re.compile(
    r'^(.+?)\s+(rojo|verde|amarillo|blanco|negro|morado|naranja)\s+y\s+(rojo|verde|amarillo|blanco|negro|morado|naranja)$',
    re.IGNORECASE
)

QUALIFIERS = re.compile(
    r'\b(al\s+gusto|a\s+gusto|c/n|cantidad\s+necesaria|según\s+gusto|a\s+su\s+gusto)\b',
    re.IGNORECASE
)

def split_compound_ingredients(line: str, _qualifier: str = None) -> list[str]:
    line = line.strip()
    if not line:
        return []
    # "con o sin" siempre se devuelve completo sin importar si empieza con número
    if re.search(r'\bcon\s+o\s+sin\b', line, re.IGNORECASE):
        return [line]
    if re.match(r'^[\d½¼¾⅓⅔⅛⅜⅝⅞]', line):
        return [line]
    # Capturar calificador ANTES de eliminarlo
    qualifier_m = TRAILING_JUNK.search(line)
    qualifier = qualifier_m.group(0).strip() if qualifier_m else None
    line = TRAILING_JUNK.sub('', line).strip()
    if not line:
        return []

    # "X con o sin Y" → no es una alternativa real, devolver completo
    if re.search(r'\bcon\s+o\s+sin\b', line, re.IGNORECASE):
        return [line]

    # Líneas con " - " → devolver completas para que parse_ingredient maneje el guion
    if ' - ' in line:
        return [line]

    # "pimiento rojo y verde" → ["pimiento rojo", "pimiento verde"]
    color_m = COLOR_SPLIT.match(line)
    if color_m:
        base  = color_m.group(1).strip()
        col1  = color_m.group(2).strip()
        col2  = color_m.group(3).strip()
        return [f'{base} {col1}', f'{base} {col2}']

    # Split por "X o Y": si ambos están en ALTERNATIVE_INGREDIENTS → separar
    # Si no → devolver línea completa para que parse_ingredient() maneje el " o "
    or_match = re.match(r'^(.+?)\s+o\s+(.+)$', line, re.IGNORECASE)
    if or_match:
        left  = or_match.group(1).strip().lower()
        right = or_match.group(2).strip().lower()
        if left in ALTERNATIVE_INGREDIENTS and right in ALTERNATIVE_INGREDIENTS:
            return [or_match.group(1).strip(), or_match.group(2).strip()]
        # No confirmado → devolver completo para que parse_ingredient() lo resuelva
        return [line]

    parts = re.split(r',\s*|\s+y\s+|\s+e\s+', line)
    result = []
    for part in parts:
        part = TRAILING_JUNK.sub('', part).strip()
        if not part or len(part) <= 1 or part.lower() in {'y', 'e', 'o', 'al', 'de'}:
            continue
        found = False
        for known in KNOWN_INGREDIENTS:
            m = re.match(rf'^(.+?)\s+({known})$', part, re.IGNORECASE)
            if m and m.group(1).strip().lower() in KNOWN_INGREDIENTS:
                result.append(m.group(1).strip())
                result.append(m.group(2).strip())
                found = True
                break
        if not found:
            result.append(part)
    return result

def deduplicate_ingredients(ingredients: list) -> list:
    """Consolida nodos duplicados dentro de una receta.
    - Mismo nombre + mismo form → sumar amounts, conservar uno.
    - Mismo nombre + form distinto → usos distintos, conservar ambos.
    """
    from collections import defaultdict
    groups = defaultdict(list)
    for ing in ingredients:
        key = (ing['ingredient'].lower().strip(), ing.get('form') or '')
        groups[key].append(ing)

    result = []
    for key, group in groups.items():
        if len(group) == 1:
            result.append(group[0])
        else:
            base = dict(group[0])
            for extra in group[1:]:
                if base['amount'] is not None and extra['amount'] is not None:
                    base['amount'] = round(base['amount'] + extra['amount'], 4)
                elif extra['amount'] is not None:
                    base['amount'] = extra['amount']
                if extra.get('alternatives'):
                    if base['alternatives']:
                        base['alternatives'] = list(set(base['alternatives'] + extra['alternatives']))
                    else:
                        base['alternatives'] = extra['alternatives']
            result.append(base)

    order = {(i['ingredient'].lower().strip(), i.get('form') or ''): idx
             for idx, i in enumerate(ingredients)}
    result.sort(key=lambda x: order.get(
        (x['ingredient'].lower().strip(), x.get('form') or ''), 999))
    # Omit keys with None values to keep the JSON payload lean
    return [{k: v for k, v in ing.items() if v is not None} for ing in result]


def parse_ingredients(raw: str) -> list:
    result = []
    current_section = None  # tracks active subtitle/section header

    for line in raw.split('\n'):
        stripped = line.strip()

        # Detect section subtitles: lines ending with ':' (e.g. "Para relleno:")
        if stripped.endswith(':') and stripped:
            # Update section state, skip processing as ingredient
            current_section = stripped.rstrip(':').strip() or None
            continue

        distributed = split_distributed_forms(stripped)
        if distributed:
            for node in distributed:
                node['notes'] = current_section
            result.extend(distributed)
            continue
        raw_line = line  # keep original for qualifier search
        _line_qualifier = QUALIFIERS.search(raw_line)
        _lq = _line_qualifier.group(1).strip() if _line_qualifier else None
        for part in split_compound_ingredients(line):
            parsed = parse_ingredient(part)
            if parsed:
                # Post-split: if ingredient name itself is compound "X y Y" of known ingredients
                ing_name = parsed['ingredient'].lower().strip()
                compound_split = re.match(
                    r'^(sal|pimienta|comino|orégano|cilantro|perejil|romero|tomillo|achiote|ajo|cebolla)'
                    r'\s+y\s+'
                    r'(sal|pimienta|comino|orégano|cilantro|perejil|romero|tomillo|achiote|ajo|cebolla)$',
                    ing_name, re.IGNORECASE
                )
                if compound_split:
                    # Search qualifier in ORIGINAL raw line, not the part
                    _qm = QUALIFIERS.search(raw_line)
                    _qualifier = _qm.group(1).strip() if _qm else None
                    for part_name in [compound_split.group(1), compound_split.group(2)]:
                        node = {**parsed, 'ingredient': part_name}
                        if _qualifier and node.get('form') is None:
                            node['form'] = _qualifier
                        node['notes'] = current_section
                        result.append(node)
                else:
                    # Propagate line qualifier to form if form is None
                    if _lq and parsed.get('form') is None:
                        parsed = dict(parsed)
                        parsed['form'] = _lq
                    parsed['notes'] = current_section
                    result.append(parsed)
    return deduplicate_ingredients(result)


# ── Utilidades ────────────────────────────────────────────────────────────────

def nan_to_none(val):
    if isinstance(val, float) and math.isnan(val):
        return None
    return val


# ── Cargar Excel y generar JSON ───────────────────────────────────────────────

xl = pd.read_excel('EcuadorianRecipes.xlsx', sheet_name=None)

recipes = []
for sheet_name, df in xl.items():
    for _, row in df.iterrows():
        recipe = {
            "id":               int(row['ID']),
            "category":         sheet_name,
            "title":            nan_to_none(row['Title']),
            "description":      nan_to_none(row['Description']),
            "preparation_time": nan_to_none(row['Preparation_time']),
            "portions":         nan_to_none(row['Portions']),
            "ingredients":      parse_ingredients(str(row['Ingredients'])),
            "preparation":      nan_to_none(row['Preparation']),
        }
        recipes.append(recipe)

# Serializar: ingredients en una línea, resto indentado
output = []
for recipe in recipes:
    ingredients_inline = '[' + ', '.join(
        json.dumps(i, ensure_ascii=False) for i in recipe['ingredients']
    ) + ']'
    recipe_str = json.dumps({**recipe, 'ingredients': '__PLACEHOLDER__'}, ensure_ascii=False, indent=2)
    recipe_str = recipe_str.replace('"__PLACEHOLDER__"', ingredients_inline)
    output.append(recipe_str)

with open('EcuadorianRecipes.json', 'w', encoding='utf-8') as f:
    f.write('[\n' + ',\n'.join(output) + '\n]')

print(f"Total recetas exportadas: {len(recipes)}")

# ── Formas/presentaciones del ingrediente ────────────────────────────────────
FORMS = re.compile(
    r'\s*\b(molido[s]?|molida[s]?|en\s+polvo|triturado[s]?|triturada[s]?|'
    r'rallado[s]?|rallada[s]?|tostado[s]?|tostada[s]?|'
    r'cocido[s]?|cocida[s]?|cocinado[s]?|cocinada[s]?|'
    r'pelado[s]?|pelada[s]?|picado[s]?|picada[s]?|'
    r'troceado[s]?|troceada[s]?|cortado[s]?|cortada[s]?|'
    r'machacado[s]?|machacada[s]?|majado[s]?|majada[s]?|'
    r'prensado[s]?|prensada[s]?|exprimido[s]?|exprimida[s]?|'
    r'entero[s]?|entera[s]?|fresco[s]?|fresca[s]?|'
    r'seco[s]?|seca[s]?|crudo[s]?|cruda[s]?|'
    r'maduro[s]?|madura[s]?|derretido[s]?|derretida[s]?|'
    r'frito[s]?|frita[s]?|asado[s]?|asada[s]?|hervido[s]?|hervida[s]?|'
    r'en\s+rama[s]?|en\s+grano[s]?|en\s+trozo[s]?|en\s+pasta|en\s+jugo)\b',
    re.IGNORECASE
)

# Plurales irregulares → singular
PLURALS = {
    'ajos': 'ajo', 'cebollas': 'cebolla', 'tomates': 'tomate',
    'huevos': 'huevo', 'papas': 'papa', 'zanahorias': 'zanahoria',
    'aguacates': 'aguacate', 'limones': 'limón', 'ajíes': 'ají',
    'pimientos': 'pimiento', 'camarones': 'camarón', 'plátanos': 'plátano',
    'chorizos': 'chorizo', 'quesos': 'queso', 'chiles': 'chile',
    'dientes': 'diente', 'ramas': 'rama', 'tallos': 'tallo',
}

# ── Patrón: "10 dientes de ajo (5 enteros y 5 machacados)" ───────────────────
# Detecta cantidad total + ingrediente + paréntesis con distribución de formas
DISTRIBUTED_FORMS = re.compile(
    r'^(.+?)\s*\(\s*(\d+)\s+(\w+)\s+y\s+(\d+)\s+(\w+)\s*\)$',
    re.IGNORECASE
)

def split_distributed_forms(line):
    """
    '10 dientes de ajo (5 enteros y 5 machacados)'
    → [{ingredient:'ajo', amount:'5', unit:'dientes', form:'entero'},
       {ingredient:'ajo', amount:'5', unit:'dientes', form:'machacado'}]
    Retorna [] si no aplica el patrón.
    """
    m = DISTRIBUTED_FORMS.match(line.strip())
    if not m:
        return []

    base_part  = m.group(1).strip()   # "10 dientes de ajo"
    amt1, frm1 = m.group(2), m.group(3)  # "5", "enteros"
    amt2, frm2 = m.group(4), m.group(5)  # "5", "machacados"

    # Verificar que frm1 y frm2 son formas conocidas
    if not FORMS.search(frm1) and not FORMS.search(frm2):
        return []

    # Parsear la parte base para obtener ingredient y unit
    base = parse_ingredient(base_part)
    if not base:
        return []

    def clean_form(f):
        fm = FORMS.search(f)
        return fm.group(1).strip().lower() if fm else f.lower()

    return [
        {**base, "amount": amt1, "form": clean_form(frm1)},
        {**base, "amount": amt2, "form": clean_form(frm2)},
    ]