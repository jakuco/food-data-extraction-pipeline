"""
excel_json.py  v6
=================
Lee un archivo Excel (.xlsx) de recetas y genera un JSON estructurado.

Historial de correcciones:
  v3 – Split por punto/coma, temperatura/estado en form, cantidades "de casi", paréntesis, unidades ampliadas
  v4 – Preposiciones iniciales, zumo/gotas, fino/dulce en form, aguas→agua
  v5 – Fracciones Unicode normalizadas antes de QTY_RE, "y medio de" residual, strip de "de" garantizado
  v6 – Listas separadas por ":", "-", " y "; enteros y empaque en amount/unit;
       instrucciones incrustadas → form/notes; pesos al final del string → amount/unit;
       sinónimos regionales (cebolla larga → cebollín)

Uso:
    pip install pandas openpyxl
    python excel_json.py                          # valores por defecto
    python excel_json.py recetas.xlsx             # archivo custom
    python excel_json.py recetas.xlsx salida.json
"""

import re
import sys
import json
import math
import pandas as pd
from collections import defaultdict


# ═══════════════════════════════════════════════════════════════════════════════
# CONFIGURACIÓN
# ═══════════════════════════════════════════════════════════════════════════════

INPUT_FILE  = sys.argv[1] if len(sys.argv) > 1 else "EcuadorianRecipes.xlsx"
OUTPUT_FILE = sys.argv[2] if len(sys.argv) > 2 else "EcuadorianRecipes.json"


# ═══════════════════════════════════════════════════════════════════════════════
# TABLAS DE DATOS
# ═══════════════════════════════════════════════════════════════════════════════

UNICODE_FRACTIONS = {
    '½': 0.5,   '¼': 0.25,  '¾': 0.75,
    '⅓': 1/3,   '⅔': 2/3,   '⅛': 0.125,
    '⅜': 0.375, '⅝': 0.625, '⅞': 0.875,
}

# Mapa de fracción unicode → string decimal para normalización de línea (U1)
_FRAC_STR = {
    '½': '0.5', '¼': '0.25', '¾': '0.75',
    '⅓': '0.333', '⅔': '0.667', '⅛': '0.125',
    '⅜': '0.375', '⅝': '0.625', '⅞': '0.875',
}

def _normalise_fractions(text: str) -> str:
    """
    U1: Reemplaza fracciones Unicode por su equivalente decimal en el string,
    conservando cualquier entero que las preceda ("1½" → "1.5", "½" → "0.5").
    No toca fracciones ya escritas con "/" (ej. "1/2").
    Debe llamarse ANTES de aplicar QTY_RE.
    """
    for uc, dec in _FRAC_STR.items():
        if uc not in text:
            continue
        # "1½ taza" → "1.5 taza" — solo si hay dígito justo antes (sin /)
        text = re.sub(
            r'(\d+)\s*' + re.escape(uc),
            lambda m, d=dec: str(round(float(m.group(1)) + float(d), 6)),
            text
        )
        # fracción unicode sola que quedó
        text = text.replace(uc, dec)
    return text

# F3: palabras numéricas en texto → float
WORD_AMOUNTS = {
    'medio': 0.5,  'media': 0.5,
    'un': 1.0,     'una': 1.0,   'uno': 1.0,
    'dos': 2.0,    'tres': 3.0,  'cuatro': 4.0,
    'cinco': 5.0,  'seis': 6.0,  'siete': 7.0,
    'ocho': 8.0,   'nueve': 9.0, 'diez': 10.0,
    'doce': 12.0,  'quince': 15.0,
}

SYNONYMS = {
    # regionales (v6 — F5)
    'cebolla larga'         : 'cebollín',
    'cebolla en rama'       : 'cebollín',
    'cebolla blanca'        : 'cebollín',
    'cebolla de rama'       : 'cebollín',
    'cebolla verde'         : 'cebollín',
    'cebollita larga'       : 'cebollín',
    # generales
    'culantro'          : 'cilantro',
    'yogurt'            : 'yogur',
    'yogurt natural'    : 'yogur',
    'sal marina'        : 'sal',
    'aceite de olivo'   : 'aceite de oliva',
    'aceite girasol'    : 'aceite de girasol',
    'limon'             : 'limón',
    'camaron'           : 'camarón',
    'azucar'            : 'azúcar',
    'oregano'           : 'orégano',
    'pure de tomate'    : 'puré de tomate',
    'salsa china'       : 'salsa de soja',
    'sangre de chancho' : 'sangre de cerdo',
    'pierna de chancho' : 'pierna de cerdo',
    'pierna de puerco'  : 'pierna de cerdo',
    'pernil de cerdo'   : 'pierna de cerdo',
    'porotos blancos'   : 'poroto blanco',
    'porotos rojos'     : 'poroto rojo',
    'morron'            : 'pimiento morrón',
    'morrón'            : 'pimiento morrón',
    'mondongo de vaca'  : 'mondongo',
    'naranja para jugo' : 'naranja',
    'naranjas jugosas'  : 'naranja',
    'acento'            : 'sazonador',
    'sazon'             : 'sazonador',
    'sazón'             : 'sazonador',
    'sabora'            : 'sazonador',
    'salsa ketchu'      : 'salsa ketchup',
    'salsa kétchup'     : 'salsa ketchup',
}

# Plurales irregulares → singular
PLURALS = {
    'ajos':'ajo',           'cebollas':'cebolla',     'tomates':'tomate',
    'huevos':'huevo',       'papas':'papa',            'zanahorias':'zanahoria',
    'aguacates':'aguacate', 'limones':'limón',         'ajíes':'ají',
    'pimientos':'pimiento', 'camarones':'camarón',     'plátanos':'plátano',
    'chorizos':'chorizo',   'quesos':'queso',          'chiles':'chile',
    'dientes':'diente',     'ramas':'rama',            'tallos':'tallo',
    'tripas':'tripa',       'vainitas':'vainita',      'tabletas':'tableta',
    'trozos':'trozo',       'filetes':'filete',        'vainas':'vaina',
    'tocinos':'tocino',     'salchichas':'salchicha',  'rábanos':'rábano',
    'gajos':'gajo',         'cogollos':'cogollo',      'brotes':'brote',
    'cebollines':'cebollin','cebollinos':'cebollino',
    # R4: plurales específicos de sustancias
    'aguas':'agua',         'harinas':'harina',        'sales':'sal',
    'aceites':'aceite',     'leches':'leche',
}

LOWER_SET = {
    'sal','pimienta','comino','cilantro','orégano','achiote','perejil',
    'ajo','cebolla','aceite','agua','azúcar','limón','romero','tomillo',
    'albahaca','laurel','jengibre','mayonesa','harina','mantequilla',
    'margarina','leche','crema','queso','tomate','papa','zanahoria',
    'aguacate','pimiento','huevo','arroz','carne','pollo','res','cerdo',
    'atún','camarón','chorizo','tocino','jamón','pasta','fideo','lenteja',
    'fréjol','garbanzo','poroto','maíz','plátano','yuca','miel','vinagre',
    'mostaza','salsa','caldo','vino','cerveza','ron','paprika','cúrcuma',
    'curry','canela','clavo','nuez','maní','almendra','ají','hielo','manteca',
    'zapallo','camote','remolacha','pepino','espinaca','acelga','col',
}

ALTERNATIVES_SET = {
    'romero','tomillo','albahaca','perejil','cilantro','orégano','sal',
    'pimienta','repollo','col','laurel','culantro','queso','quesillo',
    'mozzarella','parmesano','leche','yogur','chorizo','chicharrón',
    'mortadela','tocino','jamón','corvina','atún','tilapia','dorado',
    'bagre','langostino','camarón','almeja','concha','cangrejo',
    'pimiento rojo','pimiento verde','ají','chile','naranja','limón',
    'mandarina','maracuyá','piña','mora','banana','guineo','manzana',
    'panela','azúcar','miel','agua','cerveza','chicha','vino','ron',
    'aceite','mantequilla','margarina','manteca','maíz','arroz',
    'fréjol','poroto','garbanzo','maní','tocte','nuez','almendra',
    'zapallo','camote','papa','yuca',
}


# ═══════════════════════════════════════════════════════════════════════════════
# EXPRESIONES REGULARES
# ═══════════════════════════════════════════════════════════════════════════════

# ── F5: unidades ampliadas ────────────────────────────────────────────────────
_UNITS = (
    # masa — NOTA: gr/g usan \b para no mutilar palabras como "granos"
    r'kilogramos?|kilos?|kg[s]?'
    r'|granos?'             # ANTES de gramos/gr para capturar "granos" completo (F1 v7)
    r'|gramos?'             # "gramo", "gramos"
    r'|\bgr\b'              # "gr" sólo como palabra completa (F1 v7: evita mutilar "granos")
    r'|\bg(?=\s|$|de\b)'    # "g" solo ante espacio/fin/de
    r'|libras?|lb[s]?'
    # volumen
    r'|litros?|lts?\.?|lt\.?'
    r'|mililitros?|ml|cc'
    # volumen cocina
    r'|tazas?|tz\.?|tzs?\.?'
    r'|cucharadas?\s*soperas?|cucharadas?|cdas?\.?'
    r'|cucharaditas?|cditas?\.?|cdta[s]?\.?'
    r'|vasos?'
    # conteo
    r'|unidades?|dientes?'
    r'|ramas?|ramitas?|ramitos?'
    r'|latas?|paquetes?|sobrecito[s]?|sobres?'
    r'|pizcas?|puñados?|atados?'
    r'|tallos?|hojas?|hojitas?'
    r'|lonjas?|rebanadas?|rodajas?'
    r'|filetes?|piezas?|presas?'
    r'|cabezas?|pepas?'
    r'|ra[íi]ces?|ra[íi]z'
    r'|sartas?|tarros?|tabletas?|rajas?|rajitas?'
    r'|porciones?|ralladuras?|onzas?|oz'
    r'|manojos?|tajadas?'
    # F5: nuevas unidades
    r'|vainas?'
    r'|trozos?'
    r'|gajos?'
    r'|cogollos?'
    r'|brotes?'
    r'|astillas?'
    # R2: nuevas unidades
    r'|zumos?'          # "zumo de limón" → unit:"zumo", ingredient:"limón"
    r'|gotas?'          # "gotas de vainilla"
    r'|chorrito[s]?'    # "un chorrito de aceite"
    r'|cucharón|cucharones'
    # v6 F2: empaque y conteo adicional
    r'|mazorcas?'       # "2 mazorcas de choclo"
    r'|sobrecito[s]?'   # "1 sobrecito de sazón"
    r'|postas?'         # "2 postas de pescado"
    r'|lonchas?'        # "3 lonchas de jamón"
    r'|pedazo[s]?'      # "2 pedazos de queso"
)

_NUM = (
    r'(?:'
    r'[\d]+(?:[.,]\d+)?\s*[½¼¾⅓⅔⅛⅜⅝⅞]'   # "1½"  (por si llegan sin normalizar)
    r'|[\d]+(?:[.,]\d+)?(?:\s*/\s*[\d]+)?'    # "1", "1.5", "0.5", "3/4"
    r'|[½¼¾⅓⅔⅛⅜⅝⅞]'                         # fracción sola sin normalizar
    r')'
)

# U2: limpia "y medio de" / "y media de" redundante que queda tras extraer la cantidad
Y_MEDIO_RESIDUAL_RE = re.compile(
    r'^y\s+medi[oa]\s+(?:de\s+)?',
    re.IGNORECASE
)

QTY_RE = re.compile(
    r'^(' + _NUM + r'(?:\s+y\s+(?:medi[oa]|' + _NUM + r'))?)'
    r'(?:\s+(' + _UNITS + r'))?'
    r'\s*',
    re.IGNORECASE
)

UNITS_ONLY_RE = re.compile(r'^(' + _UNITS + r')$', re.IGNORECASE)

# ── F2 + E2: formas, estados, temperaturas ───────────────────────────────────
_FORMS = (
    # R3: adjetivos de textura/sabor (NUEVOS)
    r'fino[s]?|fina[s]?'
    r'|dulce[s]?'
    r'|grueso[s]?|gruesa[s]?'
    r'|suave[s]?'
    r'|espeso[s]?|espesa[s]?'
    # F2: temperatura y estado físico
    r'caliente[s]?'
    r'|tibio[s]?|tibia[s]?'
    r'|frío[s]?|fría[s]?'
    r'|tierno[s]?|tierna[s]?'
    r'|a\s+temperatura\s+ambiente'
    # cocción
    r'|hervido[s]?|hervida[s]?'
    r'|cocido[s]?|cocida[s]?|cocinado[s]?|cocinada[s]?'
    r'|frito[s]?|frita[s]?'
    r'|asado[s]?|asada[s]?'
    r'|tostado[s]?|tostada[s]?'
    # molienda y triturado
    r'|molido[s]?|molida[s]?|en\s+polvo'
    r'|triturado[s]?|triturada[s]?'
    r'|machacado[s]?|machacada[s]?|majado[s]?|majada[s]?'
    r'|prensado[s]?|prensada[s]?'
    # rallado
    r'|rallado[s]?|rallada[s]?'
    # cortes
    r'|picado[s]?|picadito[s]?|picada[s]?|picadita[s]?'
    r'|troceado[s]?|troceada[s]?'
    r'|cortado[s]?|cortada[s]?'
    r'|partido[s]?|partida[s]?'
    r'|desmenuzado[s]?|desmenuzada[s]?'
    r'|en\s+juliana[s]?|en\s+julina[s]?'
    r'|en\s+lámina[s]?|en\s+lamina[s]?'
    r'|en\s+trocito[s]?|en\s+pedazo[s]?'
    r'|en\s+cuadro[s]?|en\s+cuadrito[s]?|en\s+cubo[s]?|en\s+cubito[s]?'
    r'|en\s+rodaja[s]?|en\s+rebanada[s]?'
    r'|en\s+cuarto[s]?|en\s+mitad|en\s+tira[s]?|en\s+loncha[s]?'
    r'|en\s+rama[s]?|en\s+grano[s]?|en\s+trozo[s]?'
    r'|en\s+pasta|en\s+jugo'
    # estado
    r'|pelado[s]?|pelada[s]?'
    r'|exprimido[s]?|exprimida[s]?'
    r'|entero[s]?|entera[s]?'
    r'|fresco[s]?|fresca[s]?'
    r'|seco[s]?|seca[s]?'
    r'|crudo[s]?|cruda[s]?'
    r'|maduro[s]?|madura[s]?'
    r'|derretido[s]?|derretida[s]?'
    r'|desvenado[s]?|desvenada[s]?'
    r'|desgranado[s]?|desgranada[s]?'
    r'|remojado[s]?|remojada[s]?'
    r'|aliñado[s]?|aliñada[s]?'
    r'|licuado[s]?|licuada[s]?'
    r'|adobado[s]?|adobada[s]?'
    r'|lonjeado[s]?|lonjeada[s]?'
    r'|limpios?|limpias?'
    r'|lavado[s]?|lavada[s]?'
    r'|finamente|grueso[s]?|gruesa[s]?'
    # instrucciones "sin X" — E2
    r'|sin\s+piel(?:\s+y\s+sin\s+\w+)?'
    r'|sin\s+semillas?'
    r'|sin\s+hueso[s]?'
    r'|sin\s+vena[s]?(?:\s+y\s+sin\s+\w+)?'
    r'|sin\s+conchas?'
    r'|sin\s+grasa'
    r'|sin\s+cocer'
    r'|sin\s+\w+'
)
FORMS_RE = re.compile(r'\b(' + _FORMS + r')\b', re.IGNORECASE)

# F2 v7: nombres compuestos que contienen palabras que también están en FORMS_RE.
# Si el ingrediente coincide con alguna de estas frases, NO se extraen sus adjetivos como form.
PROTECTED_COMPOUNDS = {
    'pimienta dulce',
    'pimiento dulce',
    'chile dulce',
    'ají dulce',
    'pimentón dulce',
    'paprika dulce',
    'agua fría',        # se quiere como ingrediente con temperatura, no separado
    'leche fría',
}

# ── F3: "de casi N unidad" → promover cantidad ───────────────────────────────
DE_CASI_RE = re.compile(
    r'\bde\s+casi\s+(' + _NUM + r')\s*(' + _UNITS + r')?\b',
    re.IGNORECASE
)

# ── F3: descripciones ambiguas de tamaño/calidad → notes ─────────────────────
AMBIGUOUS_RE = re.compile(
    r'\b('
    r'de\s+buen\s+tamaño'
    r'|de\s+casi\s+[\d½¼¾]+\s*\w*'
    r'|aproximadamente|aprox\.?'
    r'|jugoso[s]?|jugosa[s]?'
    r'|muy\s+maduro[s]?|muy\s+madura[s]?'
    r'|bien\s+maduro[s]?|bien\s+madura[s]?'
    r')\b',
    re.IGNORECASE
)

QUALIFIER_RE = re.compile(
    r'(?<!\w)\s*(al\s+gusto|a\s+gusto|c/n|cantidad\s+necesaria'
    r'|según\s+su?\s+gusto|a\s+su\s+gusto|opcional.*$)\s*$',
    re.IGNORECASE
)

SIZE_RE = re.compile(
    r'\s*(pequeño[s]?|pequeña[s]?|mediano[s]?|mediana[s]?|grande[s]?)\s*$',
    re.IGNORECASE
)

PARENS_RE = re.compile(r'\(([^)]*)\)')

DISCARD_RE = re.compile(
    r'palitos?\s+de\s+madera|yute|recipiente|papel\s+(aluminio|film|manteca)'
    r'|bolsa\s+plástica|paila|mondadientes|pincho[s]?|brocheta[s]?'
    r'|para\s+(la\s+)?decoraci[oó]n\s*$|para\s+servir\s*$'
    r'|para\s+acompañar\s*$|hilo\s+de\s+cocina|pala\s+de\s+madera'
    r'|^paja$|^etc\.?$|funda\s+de\s+hielo|cubitos?\s+de\s+hielo'
    r'|bolas?\s+de\s+helado|moldes?\s+de\s+flan|para\s+moler',
    re.IGNORECASE
)

COLOR_RE = re.compile(
    r'^(.+?)\s+(rojo|verde|amarillo|blanco|negro|morado|naranja)'
    r'\s+y\s+(rojo|verde|amarillo|blanco|negro|morado|naranja)$',
    re.IGNORECASE
)

FUSED_RE = re.compile(
    r'^(.+?)\s+(?:y\s+)?(?:en\s+)?(\d+)\s+([A-ZÁÉÍÓÚ]\w+(?:\s+\w+)*)$'
)

COMPOUND_RE = re.compile(
    r'^(sal|pimienta|comino|orégano|cilantro|perejil|romero|tomillo|achiote|ajo|cebolla)'
    r'\s+y\s+'
    r'(sal|pimienta|comino|orégano|cilantro|perejil|romero|tomillo|achiote|ajo|cebolla)$',
    re.IGNORECASE
)

# F1 v6: separadores de lista ampliados — punto, punto-y-coma, coma, ":", " - "
# NO separamos por " y " globalmente (rompería "sin piel y sin hueso").
# El split por " y " se hace sólo en split_line cuando ambos lados son ingredientes simples.
LINE_SPLIT_RE = re.compile(
    r'(?<!\d)\.(?!\d)\s+'      # punto no decimal + espacio
    r'|;\s*'                    # punto y coma
    r'|:\s*'                    # dos puntos  (v6 F1)
    r'|\s+-\s+'                 # guion rodeado de espacios  (v6 F1)
    r'|,\s+(?=[a-záéíóúüñA-ZÁÉÍÓÚ])',  # coma + letra
)

# F3 v6: instrucciones de preparación incrustadas → extraer a form/notes
# Captura desde la palabra conectora hasta el final del string.
PREP_INSTRUCTION_RE = re.compile(
    r'\s+('
    r'disuelto\s+en\b.*'
    r'|disuelta\s+en\b.*'
    r'|en\s+almíbar\b.*'
    r'|en\s+almibar\b.*'
    r'|por\s+\d+\s+horas?\b.*'
    r'|por\s+\d+\s+minutos?\b.*'
    r'|previamente\b.*'
    r'|bien\s+lavad[ao]s?\b.*'
    r'|pero\s+firmes?\b.*'
    r'|con\s+leche\b.*'
    r'|con\s+agua\b.*'
    r'|con\s+sal\b.*'
    r'|a\s+punto\s+de\s+nieve\b.*'
    r'|a\s+baño\s+(?:maría|maria)\b.*'
    r')',
    re.IGNORECASE
)

# F4 v6: peso/volumen al FINAL del nombre — "leche evaporada 315g", "lechón 10kg"
TRAILING_WEIGHT_RE = re.compile(
    r'\s+(\d+(?:[.,]\d+)?)\s*(g|(?<!\w)gr(?!\w)|gramos?|kg|kilogramos?|ml|litros?|lts?|lb)\s*$',
    re.IGNORECASE
)


# ═══════════════════════════════════════════════════════════════════════════════
# FUNCIONES DE CONVERSIÓN
# ═══════════════════════════════════════════════════════════════════════════════

def amount_to_float(raw: str):
    if not raw:
        return None
    raw = raw.strip()

    ym = re.match(r'^(\d+(?:[.,]\d+)?)\s+y\s+medi[oa]$', raw, re.IGNORECASE)
    if ym:
        return float(ym.group(1).replace(',', '.')) + 0.5
    if re.match(r'^y\s+medi[oa]$', raw, re.IGNORECASE):
        return 0.5

    for uc, val in UNICODE_FRACTIONS.items():
        if uc in raw:
            integer_part = raw.replace(uc, '').strip().rstrip(',.')
            try:
                base = float(integer_part.replace(',', '.')) if integer_part else 0.0
                return round(base + val, 6)
            except ValueError:
                return val

    frac = re.match(r'^(\d+)\s*/\s*(\d+)$', raw)
    if frac and int(frac.group(2)) != 0:
        return int(frac.group(1)) / int(frac.group(2))

    low = raw.lower().strip()
    if low in WORD_AMOUNTS:
        return WORD_AMOUNTS[low]

    try:
        return float(raw.replace(',', '.'))
    except ValueError:
        return None


def normalise_unit(u: str) -> str:
    u = u.lower().strip().rstrip('.')
    MAP = {
        # masa
        'kg':'kg','kilo':'kg','kilos':'kg','kilogramo':'kg','kilogramos':'kg',
        'gr':'g','grs':'g','gramo':'g','gramos':'g','g':'g',
        'grano':'grano','granos':'grano',   # F1 v7: unidad de conteo (granos de pimienta)
        'lb':'lb','lbs':'lb','libra':'lb','libras':'lb',
        # volumen
        'lt':'l','lts':'l','litro':'l','litros':'l','l':'l',
        'ml':'ml','mililitro':'ml','mililitros':'ml','cc':'ml',
        # cocina
        'taza':'taza','tazas':'taza','tz':'taza','tzs':'taza',
        'cucharada':'cucharada','cucharadas':'cucharada',
        'cucharada sopera':'cucharada','cucharadas soperas':'cucharada',
        'cda':'cucharada','cdas':'cucharada','cda.':'cucharada',
        'cucharadita':'cucharadita','cucharaditas':'cucharadita',
        'cdita':'cucharadita','cditas':'cucharadita',
        'cdta':'cucharadita','cdtas':'cucharadita','cdta.':'cucharadita',
        'vaso':'vaso','vasos':'vaso',
        # conteo
        'diente':'diente','dientes':'diente',
        'rama':'rama','ramas':'rama','ramita':'rama','ramitas':'rama',
        'hoja':'hoja','hojas':'hoja','hojita':'hoja','hojitas':'hoja',
        'tallo':'tallo','tallos':'tallo',
        'lata':'lata','latas':'lata',
        'paquete':'paquete','paquetes':'paquete',
        'sobre':'sobre','sobres':'sobre','sobrecito':'sobrecito','sobrecitos':'sobrecito',
        'pizca':'pizca','pizcas':'pizca',
        'puñado':'puñado','puñados':'puñado',
        'atado':'atado','atados':'atado',
        'manojo':'manojo','manojos':'manojo',
        'lonja':'lonja','lonjas':'lonja',
        'rebanada':'rebanada','rebanadas':'rebanada',
        'rodaja':'rodaja','rodajas':'rodaja',
        'filete':'filete','filetes':'filete',
        'pieza':'pieza','piezas':'pieza',
        'presa':'presa','presas':'presa',
        'cabeza':'cabeza','cabezas':'cabeza',
        'onza':'oz','onzas':'oz','oz':'oz',
        'porción':'porción','porciones':'porción',
        'unidad':'unidad','unidades':'unidad',
        'tajada':'tajada','tajadas':'tajada',
        'raja':'raja','rajas':'raja',
        'astilla':'astilla','astillas':'astilla',
        # F5: nuevas
        'vaina':'vaina','vainas':'vaina',
        'trozo':'trozo','trozos':'trozo',
        'gajo':'gajo','gajos':'gajo',
        'cogollo':'cogollo','cogollos':'cogollo',
        'brote':'brote','brotes':'brote',
        # R2: nuevas
        'zumo':'zumo','zumos':'zumo',
        'gota':'gota','gotas':'gota',
        'chorrito':'chorrito','chorritos':'chorrito',
        'cucharón':'cucharón','cucharones':'cucharón',
        # v6 F2: empaque y conteo adicional
        'mazorca':'mazorca','mazorcas':'mazorca',
        'sobrecito':'sobrecito','sobrecitos':'sobrecito',
        'posta':'posta','postas':'posta',
        'loncha':'loncha','lonchas':'loncha',
        'pedazo':'pedazo','pedazos':'pedazo',
    }
    return MAP.get(u, u)


# ═══════════════════════════════════════════════════════════════════════════════
# EXTRACCIÓN DE PARÉNTESIS  (E4)
# ═══════════════════════════════════════════════════════════════════════════════

def extract_parens(text: str):
    notes = []
    def _repl(m):
        content = m.group(1).strip()
        if content:
            notes.append(content)
        return ' '
    cleaned = PARENS_RE.sub(_repl, text).strip()
    cleaned = re.sub(r'\s{2,}', ' ', cleaned)
    return cleaned, ('; '.join(notes) if notes else None)


# ═══════════════════════════════════════════════════════════════════════════════
# F4: LIMPIEZA FINAL DEL NOMBRE
# ═══════════════════════════════════════════════════════════════════════════════

def clean_ingredient_name(name: str) -> str:
    """Elimina paréntesis huérfanos, corchetes, guiones y puntuación residual."""
    name = re.sub(r'[)\]]+', '', name)   # cierre huérfano
    name = re.sub(r'[(\[]+', '', name)   # apertura huérfana
    name = re.sub(r'^\s*[-–—]+\s*', '', name)
    name = re.sub(r'\s*[-–—]+\s*$', '', name)
    name = re.sub(r'^[\s:;,./\\*•·]+', '', name)
    name = re.sub(r'[\s:;,./\\*•·]+$', '', name)
    name = re.sub(r'\s{2,}', ' ', name)
    return name.strip()


# ═══════════════════════════════════════════════════════════════════════════════
# LIMPIEZA DE LÍNEA CRUDA  (E5)
# ═══════════════════════════════════════════════════════════════════════════════

def clean_raw_line(line: str) -> str:
    line = line.replace('\t', ' ')
    line = re.sub(r'\s+', ' ', line)
    line = re.sub(r'^[\s•·\-–—*#>]+', '', line)
    line = re.sub(r'[\s:;,./\\]+$', '', line)
    return line.strip()


# ═══════════════════════════════════════════════════════════════════════════════
# F1: SPLIT DE LÍNEAS COMPUESTAS
# ═══════════════════════════════════════════════════════════════════════════════

def try_split_fused(line: str):
    m = FUSED_RE.search(line)
    if m:
        pre = m.group(1).strip()
        num = m.group(2)
        cap = m.group(3).strip()
        if FORMS_RE.search(pre) and not UNITS_ONLY_RE.match(cap.split()[0]):
            return pre, f'{num} {cap}'
    return None


def split_line(line: str) -> list:
    """
    Divide una línea cruda en partes atómicas.
    F1: separa por punto, punto-y-coma y coma; y por ' y ' cuando une ingredientes de lista.
    """
    line = clean_raw_line(line)
    if not line:
        return []

    # U1: normalizar fracciones unicode antes de los guards de split
    line = _normalise_fractions(line)

    fused = try_split_fused(line)
    if fused:
        return list(fused)

    if re.match(r'^[\d½¼¾⅓⅔⅛⅜⅝⅞]', line):
        return [line]

    if re.search(r'\bcon\s+o\s+sin\b', line, re.IGNORECASE):
        return [line]

    cm = COLOR_RE.match(line)
    if cm:
        return [f'{cm.group(1)} {cm.group(2)}', f'{cm.group(1)} {cm.group(3)}']

    or_m = re.match(r'^(.+?)\s+o\s+(.+)$', line, re.IGNORECASE)
    if or_m:
        l_part = or_m.group(1).strip().lower()
        r_part = or_m.group(2).strip().lower()
        if l_part in ALTERNATIVES_SET and r_part in ALTERNATIVES_SET:
            return [or_m.group(1).strip(), or_m.group(2).strip()]
        return [line]

    # F1 v6: split por punto, punto-y-coma, dos-puntos, coma, guion-espaciado
    parts = LINE_SPLIT_RE.split(line)
    if len(parts) > 1:
        result = []
        for p in parts:
            p = p.strip()
            if not p or len(p) <= 1 or p.lower() in {'y', 'e', 'o', 'al', 'de'}:
                continue
            # F1 v6: "A y B" → separar sólo cuando ambos son ingredientes simples
            # (sin número, sin formas, sin preposición compuesta)
            and_m = re.match(r'^([^,;.:]+?)\s+y\s+([^,;.:]+)$', p, re.IGNORECASE)
            if and_m:
                left  = and_m.group(1).strip()
                right = and_m.group(2).strip()
                if (not re.match(r'^[\d0-9]', left)
                        and not re.match(r'^[\d0-9]', right)
                        and not FORMS_RE.search(right)
                        and not re.search(r'\bsin\b|\bcon\b|\bde\b|\ben\b', right, re.IGNORECASE)
                        and len(left) > 2 and len(right) > 2):
                    result.extend([left, right])
                    continue
            result.append(p)
        if result:
            return result

    return [line]


# ═══════════════════════════════════════════════════════════════════════════════
# PARSE_INGREDIENT — núcleo
# ═══════════════════════════════════════════════════════════════════════════════

def parse_ingredient(line: str) -> dict | None:
    line = clean_raw_line(line)
    if not line:
        return None

    # U1: normalizar fracciones Unicode → decimal ANTES de cualquier regex numérico
    line = _normalise_fractions(line)

    line = re.sub(r'\.\s*$', '', line).strip()
    if DISCARD_RE.search(line):
        return None
    if re.match(r'^[oye]$|^\w{1,2}$', line, re.IGNORECASE):
        return None

    # F3 v7: capturar el texto original ANTES de cualquier normalización,
    # para preservarlo en el campo "original_ingredient" (trazabilidad).
    original_ingredient = line.strip()

    # ── Normalizaciones de inicio ─────────────────────────────────────────────
    line = re.sub(r'^[Ee]l\s+zumo\s+de\s+', 'jugo de ', line)
    line = re.sub(r'^[Zz]umo\s+de\s+',      'jugo de ', line)
    line = re.sub(r'^[Ll]as?\s+',            '',         line)
    line = re.sub(r'^[Ee][lL]\s+',           '',         line)
    line = re.sub(r'^[Uu]na?\s+pizca\s+', '1 pizca ', line, flags=re.IGNORECASE)
    line = re.sub(r'^[Pp]izca\s+',         '1 pizca ', line, flags=re.IGNORECASE)
    line = re.sub(r'^[Uu]n\s+poquito\s+',  '1 pizca ', line, flags=re.IGNORECASE)
    line = re.sub(r'^[Uu]na?\s+',          '1 ',       line)
    line = re.sub(r'^[Mm]edia\s+',         '0.5 ',     line)
    line = re.sub(r'^[Mm]edio\s+',         '0.5 ',     line)
    # "Jugo de N limones/naranjas" → "N jugo de limón" so QTY_RE can extract N
    def _jugo_singular(m):
        word = m.group(2).lower()
        # normalize to singular canonical form
        singular = re.sub(r'es$', '', re.sub(r's$', '', word))
        # fix truncations
        _fix = {'limone': 'limón', 'naranje': 'naranja', 'toronje': 'toronja',
                'maracuyá': 'maracuyá', 'maracuya': 'maracuyá'}
        singular = _fix.get(singular, singular)
        return f'{m.group(1)} jugo de {singular}'
    line = re.sub(
        r'^[Jj]ugo\s+de\s+(\d+(?:\.\d+)?)\s+(limón|limones?|naranja[s]?|maracuyá[s]?|toronja[s]?)\b',
        _jugo_singular, line, flags=re.IGNORECASE
    )
    # F3: "jugo de medio limón"
    line = re.sub(
        r'\bmedio\s+(limón|limones?|naranja[s]?|maracuyá[s]?|toronja[s]?)\b',
        r'0.5 \1', line, flags=re.IGNORECASE
    )
    line = re.sub(r'\btzs?\b', 'tazas', line, flags=re.IGNORECASE)
    line = re.sub(r'\btasa\b',  'taza',  line, flags=re.IGNORECASE)
    line = re.sub(
        r'^(\d[\d\s½¼¾⅓⅔⅛⅜⅝⅞,.]*)\s+(tazas?)\s+(?!de\s)([a-záéíóúüñA-Z])',
        r'\1 \2 de \3', line, flags=re.IGNORECASE
    )

    # ── E4: extraer notas de paréntesis ───────────────────────────────────────
    line, notes = extract_parens(line)
    if not line:
        return None

    # ── Calificador trailing ──────────────────────────────────────────────────
    qualifier = None
    qm = QUALIFIER_RE.search(line)
    if qm:
        qualifier = qm.group(1).strip()
        line = QUALIFIER_RE.sub('', line).strip()

    # ── F3: "de casi N unidad" → promover cantidad ────────────────────────────
    promoted_amount = None
    promoted_unit   = None
    dc = DE_CASI_RE.search(line)
    if dc:
        promoted_amount = dc.group(1)
        promoted_unit   = dc.group(2) if dc.lastindex and dc.lastindex >= 2 else None
        line = (line[:dc.start()] + ' ' + line[dc.end():]).strip()
        line = re.sub(r'\s{2,}', ' ', line).strip()

    # ── F3: descripciones ambiguas → notes ───────────────────────────────────
    ambiguous = []
    def _amb_repl(m):
        ambiguous.append(m.group(1))
        return ' '
    line = AMBIGUOUS_RE.sub(_amb_repl, line).strip()
    if ambiguous:
        extra = '; '.join(ambiguous)
        notes = (notes + '; ' + extra) if notes else extra

    line = SIZE_RE.sub('', line).strip()
    if not line:
        return None

    # ── Extraer cantidad + unidad ─────────────────────────────────────────────
    m = QTY_RE.match(line)
    amount_str = unit = None
    rest = line

    if m:
        amount_str = m.group(1).strip()
        unit       = m.group(2).strip().lower() if m.group(2) else None
        rest       = line[m.end():].strip()

        # Heurística: "375 de margarina" — número grande sin unidad + "de X"
        # → asumir gramos ANTES de hacer el de-strip
        if unit is None and re.match(r'^de\s+', rest, re.IGNORECASE):
            try:
                _val = float(amount_str.replace(',', '.'))
                if _val > 50:
                    unit = 'g'
            except ValueError:
                pass

        # U3: eliminar "de " que sigue a la unidad (siempre, no solo a veces)
        rest = re.sub(r'^de\s+', '', rest, flags=re.IGNORECASE).strip()
        # U2: eliminar "y medio de" / "y media de" redundante al inicio del rest
        rest = Y_MEDIO_RESIDUAL_RE.sub('', rest).strip()

        # "y medio/media" legítimo que amplía la cantidad (ej: "1 taza y media")
        ym_unit  = re.match(r'^y\s+medi[oa]\s+(' + _UNITS + r')\s+', rest, re.IGNORECASE)
        ym_plain = re.match(r'^y\s+medi[oa]\s+', rest, re.IGNORECASE)
        if ym_unit and unit is None:
            amount_str += ' y medio'
            unit = ym_unit.group(1).lower()
            rest = rest[ym_unit.end():].strip()
            # U3: de-strip tras unidad secundaria
            rest = re.sub(r'^de\s+', '', rest, flags=re.IGNORECASE).strip()
        elif ym_plain:
            amount_str += ' y medio'
            rest = rest[ym_plain.end():].strip()
            rest = re.sub(r'^de\s+', '', rest, flags=re.IGNORECASE).strip()

        # U3: unidad pegada sin "de" — strip garantizado tras extraerla
        if unit is None and rest:
            uc = re.match(r'^(' + _UNITS + r')\s*', rest, re.IGNORECASE)
            if uc:
                unit = uc.group(1).lower()
                rest = rest[uc.end():].strip()
                rest = re.sub(r'^de\s+', '', rest, flags=re.IGNORECASE).strip()
                # U2: por si quedó "y medio de" después de esta unidad secundaria
                rest = Y_MEDIO_RESIDUAL_RE.sub('', rest).strip()
    else:
        # Sin número: ¿empieza con unidad?
        uf = re.match(r'^(' + _UNITS + r')\s+(?:de\s+)?(.+)$', line, re.IGNORECASE)
        if uf:
            unit = uf.group(1).lower()
            rest = uf.group(2).strip()
            # U2: limpiar "y medio de" residual
            rest = Y_MEDIO_RESIDUAL_RE.sub('', rest).strip()

    # F4: si "de casi" promovió una cantidad y no teníamos ninguna → usarla
    if promoted_amount and amount_str is None:
        amount_str = promoted_amount
        if promoted_unit and unit is None:
            unit = promoted_unit

    # ── F3 v6: extraer instrucciones de preparación incrustadas → notes ───────
    pi_m = PREP_INSTRUCTION_RE.search(rest)
    if pi_m:
        instruction = pi_m.group(1).strip()
        rest = rest[:pi_m.start()].strip()
        notes = (notes + '; ' + instruction) if notes else instruction

    # ── F4 v6: peso/volumen al FINAL del nombre → amount/unit si no asignados ─
    tw_m = TRAILING_WEIGHT_RE.search(rest)
    if tw_m:
        if amount_str is None:
            amount_str = tw_m.group(1).replace(',', '.')
        if unit is None:
            unit = tw_m.group(2).lower()
        rest = rest[:tw_m.start()].strip()

    # ── Sinónimos (primera pasada: nombre completo) ───────────────────────────
    # Intentar lookup ANTES de extraer formas para capturar "cebolla en rama", etc.
    _pre_low = rest.lower().strip()
    if _pre_low in SYNONYMS:
        rest = SYNONYMS[_pre_low]

    # ── F2 + E2: extraer formas/estados/temperaturas ──────────────────────────
    # F2 v7: skip form extraction for protected compound names
    form_parts = []
    ingredient = rest

    _is_protected = ingredient.lower().strip() in PROTECTED_COMPOUNDS

    if not _is_protected:
        prev = None
        while prev != ingredient:
            prev = ingredient
            fm = FORMS_RE.search(ingredient)
            if fm:
                form_parts.append(fm.group(1).strip().lower())
                ingredient = (ingredient[:fm.start()] + ' ' + ingredient[fm.end():]).strip()
                ingredient = re.sub(r'\s{2,}', ' ', ingredient)

    all_form = form_parts[:]
    if qualifier:
        all_form.append(qualifier)
    if notes:
        all_form.append(notes)
    form = ', '.join(all_form) if all_form else None

    # ── Limpiar nombre del ingrediente ────────────────────────────────────────
    ingredient = re.sub(r'\s+(y|e|o|de|con|en)\s*$', '', ingredient, flags=re.IGNORECASE).strip()
    ingredient = re.sub(r'^(y|e|o|de)\s+',            '', ingredient, flags=re.IGNORECASE).strip()
    ingredient = re.sub(r'\s+bien\s*$',  '', ingredient, flags=re.IGNORECASE).strip()
    ingredient = re.sub(r'\s+muy\s*$',   '', ingredient, flags=re.IGNORECASE).strip()
    ingredient = SIZE_RE.sub('', ingredient).strip()
    ingredient = QUALIFIER_RE.sub('', ingredient).strip()
    ingredient = re.sub(r'\s+-\s+.+$', '', ingredient).strip()
    ingredient = re.sub(
        r'\s+\d+(?:[.,]\d+)?\s*(?:gramos?|\bgr\b|kg[s]?|ml)\s*$',
        '', ingredient, flags=re.IGNORECASE).strip()
    ingredient = re.sub(
        r'\s+en\s+\d+\s+(?:trozos?|partes?|pedazos?|porciones?)\s*$',
        '', ingredient, flags=re.IGNORECASE).strip()
    ingredient = re.sub(r'\s+y\s+por\s+la\s+mitad\s*$', '', ingredient, flags=re.IGNORECASE).strip()
    # "julinas" typo → form
    if re.search(r'\bjulinas?\b', ingredient, re.IGNORECASE):
        ingredient = re.sub(r'\s*\bjulinas?\b', '', ingredient, flags=re.IGNORECASE).strip()
        extra = 'en julianas'
        form = (extra + ', ' + form) if form else extra

    # ── F4: eliminar paréntesis huérfanos y puntuación residual ───────────────
    ingredient = clean_ingredient_name(ingredient)

    # ── R1: limpiar preposiciones residuales al inicio ────────────────────────
    # Ej: "de vino dulce" → "vino dulce", "con aceite" → "aceite"
    ingredient = re.sub(r'^(de|con|para|sin|y|e)\s+', '', ingredient, flags=re.IGNORECASE).strip()

    # ── Plurales → singular ───────────────────────────────────────────────────
    low = ingredient.lower().strip()
    if low in PLURALS:
        ingredient = PLURALS[low]
        low = ingredient.lower()

    # ── Sinónimos ─────────────────────────────────────────────────────────────
    if low in SYNONYMS:
        ingredient = SYNONYMS[low]
        low = ingredient.lower()

    # ── Normalizar capitalización ─────────────────────────────────────────────
    # Si el nombre está en LOWER_SET → forzar minúscula
    if low in LOWER_SET:
        ingredient = low
    # Si empieza con mayúscula pero no es nombre propio conocido → bajar primera letra
    elif ingredient and ingredient[0].isupper():
        lowered = ingredient[0].lower() + ingredient[1:]
        # Solo aplicar si el resultado completo está en LOWER_SET o es claramente común
        if lowered.lower() in LOWER_SET:
            ingredient = lowered

    # ── Alternativas ("X o Y") ────────────────────────────────────────────────
    alternatives = None
    if ' o ' in ingredient.lower():
        parts = re.split(r'\s+o\s+', ingredient, flags=re.IGNORECASE)
        parts = [p.strip() for p in parts if p.strip()]
        if len(parts) >= 2:
            ingredient = parts[0]
            alternatives = parts[1:]

    # ── Validaciones finales ──────────────────────────────────────────────────
    if not ingredient or len(ingredient.strip()) <= 1:
        return None
    if DISCARD_RE.search(ingredient):
        return None

    return {
        "ingredient"          : ingredient.strip(),
        "original_ingredient" : original_ingredient,
        "amount"              : amount_to_float(amount_str),
        "unit"                : normalise_unit(unit) if unit else None,
        "form"                : form,
        "alternatives"        : alternatives,
    }


# ═══════════════════════════════════════════════════════════════════════════════
# PARSE_INGREDIENTS — bloque completo de una receta
# ═══════════════════════════════════════════════════════════════════════════════

def parse_ingredients(raw: str) -> list:
    result = []
    for raw_line in raw.split('\n'):
        for part in split_line(raw_line):
            parsed = parse_ingredient(part)
            if not parsed or not parsed['ingredient']:
                continue
            compound = COMPOUND_RE.match(parsed['ingredient'].lower().strip())
            if compound:
                for name in [compound.group(1), compound.group(2)]:
                    result.append({**parsed, 'ingredient': name})
            else:
                result.append(parsed)
    return _deduplicate(result)


def _deduplicate(ingredients: list) -> list:
    groups   = defaultdict(list)
    ordering = {}
    for idx, ing in enumerate(ingredients):
        key = (ing['ingredient'].lower().strip(), ing.get('form') or '')
        groups[key].append(ing)
        ordering.setdefault(key, idx)

    result = []
    for key, group in groups.items():
        base = dict(group[0])
        for extra in group[1:]:
            if base['amount'] is not None and extra['amount'] is not None:
                base['amount'] = round(base['amount'] + extra['amount'], 6)
            elif extra['amount'] is not None:
                base['amount'] = extra['amount']
            # original_ingredient: keep first occurrence (base already has it)
        result.append(base)

    result.sort(key=lambda x: ordering.get(
        (x['ingredient'].lower().strip(), x.get('form') or ''), 9999))
    return result


# ═══════════════════════════════════════════════════════════════════════════════
# POST-PROCESAMIENTO — artefactos residuales
# ═══════════════════════════════════════════════════════════════════════════════

def post_clean(ingredients: list) -> list:
    cleaned = []
    for i in ingredients:
        i   = dict(i)
        ing = i['ingredient'].strip()

        # "Sal gusto" → form: "al gusto"
        if ing.lower().endswith(' gusto') and not i.get('form'):
            i['ingredient'] = re.sub(r'\s+gusto$', '', ing, flags=re.IGNORECASE).strip()
            i['form'] = 'al gusto'
            ing = i['ingredient']

        # "X la gusto" → form: "al gusto"
        m_la = re.match(r'^(.+?)\s+la\s+gusto$', ing, re.IGNORECASE)
        if m_la:
            i['ingredient'] = m_la.group(1).strip()
            i['form'] = 'al gusto'
            ing = i['ingredient']

        # F4: segunda pasada de limpieza de puntuación residual
        ing = clean_ingredient_name(ing)
        i['ingredient'] = ing

        if not ing or len(ing) <= 1:
            continue
        if ing.lower() in {'o','y','e','de','del','s','al','la','lo','un','una'}:
            continue

        low = ing.lower()
        if low in SYNONYMS:
            # F3 v7: preserve original before overwriting with synonym
            if not i.get('original_ingredient'):
                i['original_ingredient'] = ing
            i['ingredient'] = SYNONYMS[low]
            low = i['ingredient'].lower()
        if low in LOWER_SET:
            i['ingredient'] = low

        cleaned.append(i)
    return cleaned


# ═══════════════════════════════════════════════════════════════════════════════
# HELPERS
# ═══════════════════════════════════════════════════════════════════════════════

def nan_to_none(val):
    if isinstance(val, float) and math.isnan(val):
        return None
    return val


# ═══════════════════════════════════════════════════════════════════════════════
# MAIN — lectura del Excel y generación del JSON
# ═══════════════════════════════════════════════════════════════════════════════

print(f"📂 Leyendo: {INPUT_FILE}")
xl = pd.read_excel(INPUT_FILE, sheet_name=None)

recipes = []
for sheet_name, df in xl.items():
    for _, row in df.iterrows():
        raw_ings = str(row.get('Ingredients', ''))
        parsed   = parse_ingredients(raw_ings)
        parsed   = post_clean(parsed)

        recipe = {
            "id"              : int(row['ID']),
            "category"        : sheet_name,
            "title"           : nan_to_none(row.get('Title')),
            "description"     : nan_to_none(row.get('Description')),
            "preparation_time": nan_to_none(row.get('Preparation_time')),
            "portions"        : nan_to_none(row.get('Portions')),
            "ingredients"     : parsed,
            "preparation"     : nan_to_none(row.get('Preparation')),
        }
        recipes.append(recipe)

# ── Serialización ─────────────────────────────────────────────────────────────
output_parts = []
for recipe in recipes:
    ing_inline = '[' + ', '.join(
        json.dumps(i, ensure_ascii=False) for i in recipe['ingredients']
    ) + ']'
    body = json.dumps(
        {**recipe, 'ingredients': '__ING__'},
        ensure_ascii=False, indent=2
    ).replace('"__ING__"', ing_inline)
    output_parts.append(body)

with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
    f.write('[\n' + ',\n'.join(output_parts) + '\n]')

# ── Estadísticas ──────────────────────────────────────────────────────────────
total_ings  = sum(len(r['ingredients']) for r in recipes)
with_form   = sum(1 for r in recipes for i in r['ingredients'] if i.get('form'))
with_alt    = sum(1 for r in recipes for i in r['ingredients'] if i.get('alternatives'))
with_amount = sum(1 for r in recipes for i in r['ingredients'] if i.get('amount') is not None)

print(f"✅ {len(recipes)} recetas exportadas → {OUTPUT_FILE}")
print(f"   {total_ings} ingredientes totales")
print(f"   {with_amount} con amount  |  {with_form} con form  |  {with_alt} con alternatives")