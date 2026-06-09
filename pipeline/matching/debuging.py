import json
import re
from collections import defaultdict
from pathlib import Path

# ── 1. Cargar JSON ────────────────────────────────────────────────────────────
DATA_DIR = Path(__file__).resolve().parents[2] / "data"
with open(DATA_DIR / "EcuadorianRecipes.json", encoding='utf-8') as f:
    recipes = json.load(f)

# ── 2. Parsear unidad desde el campo quantity ─────────────────────────────────

UNITS_PATTERN = re.compile(
    r'\b(kg[s]?|g(?=\s|$)|gr[s]?|gramos?|lb[s]?|libras?|litros?|lts?\.?|ml|cc|'
    r'tazas?|tz\.?|cucharadas?\s*(?:soperas?)?|cucharaditas?|cdas?\.?|cditas?\.?|'
    r'unidades?|dientes?|ramas?|latas?|paquetes?|sobres?|pizcas?|puñados?|atados?|'
    r'tallos?|hojas?|lonjas?|rebanadas?|rodajas?)\b',
    re.IGNORECASE
)

def extract_unit(quantity):
    if not quantity:
        return None
    m = UNITS_PATTERN.search(quantity)
    return m.group(1).strip().lower() if m else None

# ── 3. Normalización ──────────────────────────────────────────────────────────

REMOVE_WORDS = {
    'cocido','cocida','cocidos','cocidas','cocinado','cocinada','cocinados','cocinadas',
    'pelado','pelada','pelados','peladas','picado','picada','picados','picadas',
    'troceado','troceada','troceados','troceadas','cortado','cortada','cortados','cortadas',
    'machacado','machacada','machacados','machacadas','triturado','triturada','triturados','trituradas',
    'molido','molida','molidos','molidas','rallado','rallada','rallados','ralladas',
    'derretido','derretida','derretidos','derretidas','tostado','tostada','tostados','tostadas',
    'frito','frita','fritos','fritas','asado','asada','asados','asadas',
    'maduro','madura','maduros','maduras','fresco','fresca','frescos','frescas',
    'seco','seca','secos','secas','entero','entera','enteros','enteras',
    'pequeño','pequeña','pequeños','pequeñas','mediano','mediana','medianos','medianas',
    'grande','grandes','fino','fina','finos','finas','crudo','cruda','crudos','crudas',
    'limpio','limpia','limpios','limpias','sin',
    'al','gusto','necesaria','necesario','cantidad','suficiente','aproximadamente','aprox',
    'para','con','en','de','del','la','el','los','las','un','una','y','o','e','polvo',
}

SYNONYMS = {
    'huevos':'huevo','papas':'papa','cebollas':'cebolla','tomates':'tomate',
    'ajos':'ajo','ajíes':'ají','limones':'limón','zanahorias':'zanahoria',
    'aguacates':'aguacate','plátanos':'plátano','chiles':'chile','pimientos':'pimiento',
    'camarones':'camarón','chorizos':'chorizo','quesos':'queso',
    'culantro':'cilantro','cebolla paiteña':'cebolla morada',
    'cebolla colorada':'cebolla morada','cebolla roja':'cebolla morada',
    'atun':'atún','aji':'ají','maicena':'almidón de maíz',
    'fécula de maíz':'almidón de maíz','harina de trigo':'harina',
    'aceite de color':'achiote','aceite de achiote':'achiote',
    # Typos y variantes sin tilde
    'oregano': 'orégano', 'limon': 'limón', 'camaron': 'camarón',
    'jenjibre': 'jengibre', 'brocoly': 'brócoli', 'azucar': 'azúcar',
    # Unificar variantes de aceite
    'aceite de freir': 'aceite para freír',
    'aceite de olivo': 'aceite de oliva',
    'aceite girasol': 'aceite de girasol',
    # Hierbas
    'hiervita': 'yervita',
    'hierva buena': 'hierbabuena', 'hierba buena': 'hierbabuena',
    'hierba luisa': 'hierbaluisa',
    # Quesos
    'queso mozarella': 'queso mozzarella',
    # Pimientos en plural
    'pimientos verde': 'pimiento verde', 'pimientos rojo': 'pimiento rojo',
    'pimientos verdes o rojo': 'pimiento',
    # Cebollas en plural
    'cebollas colorada': 'cebolla morada', 'cebollas paiteña': 'cebolla morada',
    'cebollas morada': 'cebolla morada', 'cebollas blanca': 'cebolla blanca',
    'cebollas perla': 'cebolla perla', 'cebollas de verdeo': 'cebolla de verdeo',
    # Polvo de hornear
    'polvo para hornear': 'polvo de hornear',
    # Agua temperaturas (todos son agua)
    'agua fría': 'agua', 'agua caliente': 'agua', 'agua tibia': 'agua',
    # Pimienta
    'pimienta negra': 'pimienta', 'pimienta dulce': 'pimienta de olor',
    # Residuos de parser
    'chirarán)': 'chirarán', 'guanabana)': 'guanábana',
    '½ limón': 'limón', 'medio limón': 'limón',
    'sal y pimienta': 'sal',
    # Pechugas
    'pechugas de pollo': 'pechuga de pollo',
    # Paprika
    'paprika': 'páprika',
    # Choclo
    'choclos tierno': 'choclo', 'choclo desgranado': 'choclo',
}

DISCARD_PATTERNS = [
    r'palitos?\s+de\s+madera', r'recipiente', r'papel',
    r'^jugo\s+de\s+\d', r'^hielo$',
    r'^hielo$', r'^paja$', r'^etc$', r'^en\s+rect[aá]ngulo',
    r'hilo\s+de\s+cocina', r'pala\s+de\s+madera',
    r'cantidades\s+iguales', r'bolsa\s+.*hielo',
    r'funda\s+de\s+hielo', r'cubitos?\s+de\s+hielo',
    r'bolas?\s+de\s+helado', r'moldes?\s+de\s+flan',
    r'^o\s+[\d½¼¾]', r'^o\s+½',
    r'^para\s+(el|la|crema|relleno)\b',
]

def normalize(name):
    text = name.strip().lower()
    for pat in DISCARD_PATTERNS:
        if re.search(pat, text):
            return None
    text = re.sub(r'\(.*?\)', '', text)
    text = re.split(r'[,;.]', text)[0]
    text = re.sub(
        r'\s+(al\s+gusto|c/n|cantidad\s+necesaria|en\s+polvo\s+al\s+gusto|'
        r'sin\s+\w+|cortad[ao]s?\s+en\s+.+|pelad[ao]s?\s+y\s+.+)$', '', text)
    m = re.match(r'^jugo\s+de\s+(.+)$', text)
    if m:
        text = m.group(1)
    for phrase, canon in SYNONYMS.items():
        if text == phrase:
            text = canon
            break
    tokens = text.split()
    while tokens and tokens[-1] in REMOVE_WORDS:
        tokens.pop()
    while tokens and tokens[0] in {'de','del','la','el','los','las','un','una'}:
        tokens.pop(0)
    text = ' '.join(tokens).strip()
    text = SYNONYMS.get(text, text)
    # Quitar -s final solo si es un plural real (proteger palabras que terminan en s)
    NO_STRIP_S = {
        'res', 'arroz', 'maíz', 'maiz', 'avestruz', 'frijoles', 'pais',
        'anís', 'anis', 'ués', 'plus', 'spaghettis', 'chips', 'rolls',
        'commons', 'fois', 'sous', 'vides',
    }
    if (text.endswith('s') and len(text) > 4
            and not text.endswith('ss')
            and text not in NO_STRIP_S
            and not any(text.endswith(w) for w in ['res', 'ris', 'nis', 'xis'])):
        singular = text[:-1]
        if not singular.endswith('e') or len(singular) > 3:
            text = singular
    return text if text else None

# ── 4. Contar frecuencias ─────────────────────────────────────────────────────

freq    = defaultdict(int)
raw_map = defaultdict(lambda: defaultdict(set))  # norm → { raw → set of units }

for recipe in recipes:
    for ing in recipe['ingredients']:
        raw  = ing['ingredient']
        norm = normalize(raw)
        if norm:
            freq[norm] += 1
            unit = extract_unit(ing.get('quantity'))
            raw_map[norm][raw].add(unit)

# ── 5. Construir resultados ───────────────────────────────────────────────────

def build_entry(norm, count):
    variants = []
    for raw, units in sorted(raw_map[norm].items()):
        unit_list = sorted(u for u in units if u is not None)
        if not unit_list:
            unit_list = [None]
        variants.append({"raw": raw, "units": unit_list})
    return {
        "normalized": norm,
        "total_appearances": count,
        "unique_raw_forms": len(raw_map[norm]),
        "raw_variants": variants,
    }

results_repeated = sorted(
    [build_entry(n, c) for n, c in freq.items() if c > 1],
    key=lambda x: x['total_appearances'], reverse=True
)
results_unique = sorted(
    [build_entry(n, c) for n, c in freq.items() if c == 1],
    key=lambda x: x['normalized']
)

def serialize_entry(entry):
    variants_inline = '[' + ', '.join(
        json.dumps(v, ensure_ascii=False) for v in entry['raw_variants']
    ) + ']'
    base = json.dumps({**entry, 'raw_variants': '__PLACEHOLDER__'}, ensure_ascii=False, indent=2)
    return base.replace('"__PLACEHOLDER__"', variants_inline)

repeated_str = '[' + ',\n'.join(serialize_entry(e) for e in results_repeated) + ']'
unique_str   = '[' + ',\n'.join(serialize_entry(e) for e in results_unique)   + ']'

with open('ingredient_frequencyV2.json', 'w', encoding='utf-8') as f:
    f.write('{\n  "repeated": ' + repeated_str + ',\n  "unique": ' + unique_str + '\n}')

# ── 6. Resumen en consola ─────────────────────────────────────────────────────

all_raw = [ing['ingredient'] for r in recipes for ing in r['ingredients']]
print(f"Total entradas de ingredientes (sin procesar): {len(all_raw)}")
print(f"Ingredientes únicos (sin normalizar):          {len(set(all_raw))}")
print(f"Ingredientes únicos (normalizados):            {len(freq)}")
print(f"Ingredientes que se repiten (count > 1):       {len(results_repeated)}")
print(f"Ingredientes que aparecen 1 sola vez:          {len(results_unique)}")

print(f"\nTop 30 más frecuentes:\n{'─'*65}")
for r in results_repeated[:30]:
    sample = r['raw_variants'][:3]
    parts = []
    for v in sample:
        u = ', '.join(v['units']) if v['units'] != [None] else 'sin unidad'
        parts.append(f"{v['raw']} [{u}]")
    extra = f" (+{r['unique_raw_forms']-3} más)" if r['unique_raw_forms'] > 3 else ''
    print(f"  {r['total_appearances']:>4}x  {r['normalized']:<22}  ← {', '.join(parts)}{extra}")

print(f"\nArchivo generado: ingredient_frequency.json")