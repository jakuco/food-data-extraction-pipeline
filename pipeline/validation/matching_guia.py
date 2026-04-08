"""
matching_guia.py  v1
==============================================================================
Homologación de ingredientes de las recetas de la Guía Nacional de Nutrición
(JSON generado por pdf_parser.py) contra el dataset de alimentos (CSV).

Pipeline de 4 prioridades (mismo orden que matching_completo.py):
  P1 · BASIC_INGREDIENTS   — staples y condimentos básicos (match exacto)
  P2 · CULINARY_DEFAULTS   — ingredientes emblemáticos con mapeo curado
  P3 · Fuzzy Match         — rapidfuzz sobre el catálogo de alimentos.csv
  P4 · Substring Fallback  — búsqueda por subcadena sobre alimentos.csv

Salidas:
  data/homologacion_guia_recetas.csv   — por ingrediente único
  data/recetas_guia_homologadas.json   — JSON enriquecido con alimento_homologado

Uso:
    pip install pandas rapidfuzz unidecode
    python matching_guia.py
    python matching_guia.py recetas_guia.json alimentos.csv   # paths custom
==============================================================================
"""

import re
import sys
import json
import numpy as np
import pandas as pd
from unidecode import unidecode
from rapidfuzz import fuzz

# ══════════════════════════════════════════════════════════════════════════════
# 1. CONFIGURACIÓN
# ══════════════════════════════════════════════════════════════════════════════

RECETAS_JSON  = sys.argv[1] if len(sys.argv) > 1 else "recetas_guia.json"
ALIMENTOS_CSV = sys.argv[2] if len(sys.argv) > 2 else "../data/alimentos.csv"
OUT_CSV       = "homologacion_guia_recetas.csv"
OUT_JSON      = "recetas_guia_homologadas.json"

SCORE_MIN     = 76     # umbral mínimo fuzzy (igual que SCORE_MIN_GEN del original)
SCORE_EXACT   = 200.0


# ══════════════════════════════════════════════════════════════════════════════
# 2. DICCIONARIOS
# Conservados del matching_completo.py + extensiones para ingredientes
# específicos de la guía (pescados, tubérculos, plantas andinas, etc.)
# ══════════════════════════════════════════════════════════════════════════════

BASIC_INGREDIENTS: dict[str, str] = {
    # Sal
    "sal"                   : "Sal de mesa",
    "sal fina"              : "Sal de mesa",
    "sal en grano"          : "Sal de mesa",
    "sal yodada"            : "Sal de mesa",
    "sal gruesa"            : "Sal de mesa",
    "sal marina"            : "Sal marina",
    "sal al gusto"          : "Sal de mesa",
    "sal pimienta"          : "Sal de mesa",
    # Pimienta
    "pimienta"              : "Pimienta negra, molida",
    "pimienta negra"        : "Pimienta negra, molida",
    "pimienta blanca"       : "Pimienta blanca, molida",
    "pimienta molida"       : "Pimienta negra, molida",
    "pimienta de olor"      : "Pimienta dulce (allspice), molida",
    # Comino
    "comino"                : "Comino, en polvo",
    "comino molido"         : "Comino, en polvo",
    # Especias
    "oregano"               : "Orégano, seco",
    "oregano seco"          : "Orégano, seco",
    "canela"                : "Canela, en polvo",
    "canela en polvo"       : "Canela, en polvo",
    "canela en rama"        : "Canela, en rama",
    "clavo"                 : "Clavo de olor, entero",
    "clavo de olor"         : "Clavo de olor, entero",
    "nuez moscada"          : "Nuez moscada, molida",
    "paprika"               : "Pimentón dulce (paprika), polvo",
    "pimenton"              : "Pimentón dulce (paprika), polvo",
    "curcuma"               : "Cúrcuma, en polvo",
    "azafran"               : "Azafrán, molido",
    # Agua
    "agua"                  : "Agua potable",
    "agua caliente"         : "Agua potable",
    "agua tibia"            : "Agua potable",
    "agua fria"             : "Agua potable",
    "agua hervida"          : "Agua potable",
    # Hierbas
    "laurel"                : "Laurel, hoja seca",
    "tomillo"               : "Tomillo, seco",
    "romero"                : "Romero, seco",
    "perejil"               : "Perejil, fresco, crudo",
    "perejil fresco"        : "Perejil, fresco, crudo",
    "perejil seco"          : "Perejil, seco",
    "cilantro"              : "Culantro, cilantro, fresco, crudo",
    "culantro"              : "Culantro, cilantro, fresco, crudo",
    "albahaca"              : "Albahaca, fresca, cruda",
    "albahaca seca"         : "Albahaca, seca",
    "hierba buena"          : "Menta, fresca",
    "hierbabuena"           : "Menta, fresca",
    "menta"                 : "Menta, fresca",
    # Aceites
    "aceite"                : "Aceite, de palma",
    "aceite vegetal"        : "Aceite, de palma",
    "aceite de oliva"       : "Aceite de oliva, virgen extra",
    "aceite oliva"          : "Aceite de oliva, virgen extra",
    "aceite girasol"        : "Aceite de girasol",
    "aceite de achiote"     : "Achiote, aceite, Alesol",
    "aceite maiz"           : "Aceite de maíz",
    # Azúcares
    "azucar"                : "Azúcar blanca, granulada",
    "azucar blanca"         : "Azúcar blanca, granulada",
    "azucar morena"         : "Azúcar morena",
    "panela"                : "Panela, raspadura, regular",
    "miel"                  : "Miel de abeja",
    # Vinagres y condimentos
    "vinagre"               : "Vinagre, blanco destilado",
    "vinagre blanco"        : "Vinagre, blanco destilado",
    "vinagre de manzana"    : "Vinagre de sidra de manzana",
    # Levadura y polvos
    "levadura"              : "Levadura seca activa",
    "polvo de hornear"      : "Polvo para hornear (baking powder)",
    "bicarbonato"           : "Bicarbonato de sodio",
}

CULINARY_DEFAULTS: dict[str, str] = {
    # Achiote
    "achiote"               : "Achiote, aceite, Alesol",
    "achiote en pasta"      : "Achiote, pasta",
    "achiote molido"        : "Achiote, semilla, crudo",
    # Ajo / cebolla
    "ajo"                   : "Ajo, fresco, crudo",
    
    "cebolla blanca"        : "Cebolla, blanca, larga, cruda",
    "cebolla roja"          : "Cebolla, roja, paiteña, cruda",
    "cebolla morada"        : "Cebolla, roja, paiteña, cruda",
    "cebolla colorada"      : "Cebolla, roja, paiteña, cruda",

    "cebollín"              : "Cebolla, en rama (cebollín), cruda",
    "cebolla en rama"       : "Cebolla, en rama (cebollín), cruda",
    "cebolla larga"         : "Cebolla, en rama (cebollín), cruda",
    # Tomate
    "tomate"                : "Tomate, rojo riñón, crudo",
    "tomate rojo"           : "Tomate, rojo riñón, crudo",
    "tomate rojo rinon"     : "Tomate, rojo riñón, crudo",
    "tomate de arbol"       : "Tomate de árbol, crudo",
    # Pimiento / ají
    "pimiento"              : "Pimiento, verde, fresco, crudo",
    "pimiento verde"        : "Pimiento, verde, fresco, crudo",
    "pimiento rojo"         : "Pimiento, rojo, crudo",
    "aji"                   : "Ají, rojo, rocoto, crudo",
    "aji dulce"             : "Ají dulce, crudo",
    "aji chile"             : "Ají, rojo, rocoto, crudo",
    # Papa / tubérculos
    "papa"                  : "Papa, con cascara, cruda",
    "papa chola"            : "Papa, cruda, sin cáscara",
    "yuca"                  : "Yuca, mandioca, raíz",
    "camote"                : "Camote (batata), crudo",
    "zanahoria"             : "Zanahoria, blanca, cruda",
    "remolacha"             : "Remolacha, cruda",
    "nabo"                  : "Nabo, raíz, crudo",
    # Plátano / verde
    "platano verde"         : "Plátano, verde, crudo",
    "verde"                 : "Plátano, verde, crudo",
    "platano verde crudo"   : "Plátano, verde, crudo",
    "platano maduro"        : "Plátano maduro, crudo",
    "maduro"                : "Plátano maduro, crudo",
    "guineo"                : "Plátano guineo, crudo",
    "maqueno"               : "Plátano maqueno, crudo",
    # Maíz / choclo
    "maiz"                  : "Choclo, elote, mazorca, blanco, fresco, crudo",
    "maiz tierno"           : "Choclo, elote, mazorca, blanco, fresco, crudo",
    "choclo desgranado"     : "Choclo, elote, mazorca, blanco, fresco, crudo",
    # Arroz
    "arroz"                 : "Arroz blanco, grano largo crudo",
    "arroz blanco"          : "Arroz blanco, grano largo crudo",
    # Leguminosas
    "fréjol de palo"        : "Fréjol de árbol, gandul, grano seco, crudo",
    "frejol de palo"        : "Fréjol de árbol, gandul, grano seco, crudo",
    "frejol"                : "Frejol, seco, crudo",
    "frejoles"              : "Frejol, seco, crudo",
    "lenteja"               : "Lenteja, grano seco, crudo",
    "garbanzo"              : "Garbanzo, seco, crudo",
    "arveja"                : "Arveja, grano tierno, cruda",
    "haba"                  : "Haba seca, crudo",
    "habas"                 : "Haba seca, crudo",
    "habas tiernas"         : "Haba, grano verde, tierna",
    "quesillo sin sal"      :"Queso, tipo cuajada, fresco, tierno",
    # Proteínas animales
    "huevo"                 : "Huevo de gallina, entero, crudo",
    "huevos"                : "Huevo de gallina, entero, crudo",
    "pollo"                 : "Pollo, carne, crudo, sin piel",
    "carne"                 : "Carne de res, cruda, sin grasa",
    "carne res"             : "Carne de res, cruda, sin grasa",
    "carne de res"          : "Carne de res, cruda, sin grasa",
    "carne cerdo"           : "Cerdo, carne, cruda",
    "cerdo"                 : "Cerdo, carne, cruda",
    "carne de borrego"      : "Borrego, pierna, sin hueso, crudo",
    # Pescados — específicos de la guía afroecuatoriana / costera
    "pescado"               : "Pescado, promedio, crudo",
    "pescado dorado"        : "Dorado, fresco, crudo",
    "coco"                  : "Coco, maduro, pulpa",
    "pescado dorado mediano": "Dorado, fresco, crudo",
    "pescado albacora"      : "Atún, blanco, albacora, crudo",
    "corvina"               : "Corvina, cruda",
    "tilapia"               : "Tilapia, cruda",
    "trucha"                : "Trucha, cruda",
    "bocachico"             : "Bocachico, crudo",
    "bagre"                 : "Bagre, crudo",
    "sardina"               : "Sardina, en agua, enlatada",
    "atun"                  : "Atún, en aceite, enlatado, promedio",
    # Mariscos
    "camaron"               : "Camarón, crudo",
    "camarones"             : "Camarón, crudo",
    "concha"                : "Ostra/concha, cruda",
    "cangrejo"              : "Cangrejo, crudo",
    "langostino"            : "Langostino, crudo",
    # Lácteos
    "leche"                 : "Leche, de vaca, fluida, entera 3.25% grasa",
    "leche entera"          : "Leche, de vaca, fluida, entera 3.25% grasa",
    "leche descremada"      : "Leche, de vaca, fluida, descremada 0% grasa",
    "queso"                 : "Queso, fresco, leche entera",
    "queso fresco"          : "Queso, fresco, leche entera",
    "mantequilla"           : "Mantequilla, sin sal",
    "crema de leche"        : "Crema de leche (nata), entera",
    "mellocos"              : "Olluco, melloco, con cáscara",
    "choclos"               : "Choclo,elote, mazorca, blanco, fresco, crudo",
    "naranjillas"           : "Naranjilla común, pelada, cruda",
    # Frutos / vegetales de la guía
    "aguacate"              : "Aguacate, sin cáscara, crudo",
    "coco seco rallado"     : "Coco, rallado, seco",
    "coco rallado"          : "Coco, rallado, seco",
    "zapallo"               : "Zapallo, ayote, guico, calabaza, amarillo, maduro, crudo",
    "calabaza"              : "Zapallo, ayote, guico, calabaza, amarillo, maduro, crudo",
    "zambo"                 : "Zambo (zapallo), crudo",
    "col"                   : "Col, repollo, blanco, común, cruda",
    "repollo"               : "Col, repollo, blanco, común, cruda",
    "espinaca"              : "Espinaca, cruda",
    "acelga"                : "Acelga, cruda",
    "pepino"                : "Pepino, crudo",
    "puerro"                : "Puerro, crudo",
    "quesillo"              : "Queso, tipo cuajada, fresco, tierno",
    "tomates rinones"       : "Tomate, rojo, riñon, crudo, promedio",
    "cebollas paitena"      : "Cebolla, roja, paiteña, cruda",
    "limones sutil"         : "Limón, sin cáscara, fresco",
    # Harinas y almidones
    "harina"                : "Harina de trigo, refinada, fortificada",
    "harina de trigo"       : "Harina de trigo, refinada, fortificada",
    "harina de maiz"        : "Harina de maíz, promedio, Maizabrosa",
    "almidón de maiz"       : "Almidón de maíz (maicena)",
    "maicena"               : "Almidón de maíz (maicena)",
    # Bebidas y otros
    "chicha"                : "Chicha de jora",
    "guarapo"               : "Guarapo de caña",
    "cerveza"               : "Cerveza, tipo lager",
    "caldo"                 : "Caldo, de res, casero",
    "caldo de pollo"        : "Caldo, de pollo, casero",
    "caldo de res"          : "Caldo, de res, casero",

    # CUY
    "cuy"                   : "Cuy, cobayo, carne, cruda",
    "gallina"               : "Pollo, pierna, con piel, cruda",
    "dulce de cabuya"       : "Aguamiel, de agave, fresca",
}

SINONIMOS: dict[str, str] = {
    # Normalización de variantes regionales → clave en CULINARY_DEFAULTS
    # NOTA: No usar "verde" solo sin contexto (es demasiado ambiguo)
    # Es mejor dejar que "pimiento verde", "platano verde", etc. se resuelvan
    # directamente en CULINARY_DEFAULTS
    "maduro"                : "platano maduro",
    "culantro"              : "cilantro",
    "ají dulce"             : "aji dulce",
    "aji"                   : "aji chile",
    "choclo amarillo"       : "choclo",
    "maíz"                  : "maiz",
    "coco seco"             : "coco seco rallado",
    "pescado dorado mediano": "pescado dorado",
    "pimiento verde o aji dulce": "pimiento verde",
    "cebolla colorada"      : "cebolla colorada",
    "cebollín"              : "cebolla en rama",
    "aguacate verde"        : "aguacate",
    "palta"                 : "aguacate",
    "camaron"               : "camaron",
    "camarón"               : "camaron",
}


# ══════════════════════════════════════════════════════════════════════════════
# 3. FUNCIONES DE LIMPIEZA Y MATCHING
# (portadas directamente de matching_completo.py)
# ══════════════════════════════════════════════════════════════════════════════

_STOPWORDS: set[str] = {
    "de", "del", "la", "el", "los", "las", "un", "una", "unos", "unas",
    "en", "con", "para", "por", "a", "al", "y", "o", "u", "e",
    "sin", "sobre", "como", "al", "gusto", "opcional",
    "taza", "tazas", "cucharada", "cucharadas", "cucharadita", "cucharaditas",
    "gramo", "gramos", "kg", "kilo", "kilos", "litro", "litros", "ml",
    "lata", "latas", "paquete", "paquetes", "trozo", "trozos",
    "unidad", "unidades", "ramita", "ramitas", "diente", "dientes",
    "picado", "picada", "rallado", "rallada", "pelado", "pelada",
    "lavado", "lavada", "fresco", "fresca", "seco", "seca",
    "medio", "media", "cuarto",
}

_MODIFICADORES_RE = re.compile(
    r"\b(al\s+gusto|a\s+gusto|opcional|sin\s+\w+|con\s+\w+|\d+\s*(g|kg|ml|l|oz))\b",
    flags=re.IGNORECASE,
)

_PALABRAS_COMPUESTOS = [
    "humita", "tortilla", "cereal", "galleta", "helado", "mezcla para",
    "postre", "pastel", "bizcocho", "pan de", "sopa de", "colada",
    "caldo de", "crema de", "salsa de", "pure de", "mousse", "flan",
    "granola", "empanada", "tamale", "bolon", "llapingacho", "tigrillo",
    "ceviche", "locro", "menestra", "seco de", "estofado",
]
_RE_COMPUESTOS = re.compile(
    "|".join(r"\b" + re.escape(p) + r"\b" for p in _PALABRAS_COMPUESTOS),
    flags=re.IGNORECASE,
)

_TOKENS_CRUDO  = {"crudo", "cruda", "crudos", "crudas", "fresco", "fresca", "raw"}
_TOKENS_COCIDO = {"cocido", "cocida", "hervido", "frito", "asado",
                  "enlatado", "enlatada", "conserva"}


def limpiar(texto) -> str:
    if not isinstance(texto, str) or not texto.strip():
        return ""
    t = unidecode(texto).lower().strip()
    t = re.sub(r"[^a-z0-9\s]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def tokenizar(texto: str) -> str:
    if not isinstance(texto, str) or not texto.strip():
        return ""
    t = unidecode(texto).lower().strip()
    t = re.sub(r"[^a-z0-9\s]", " ", t)
    t = _MODIFICADORES_RE.sub(" ", t)
    t = re.sub(r"\s+", " ", t).strip()
    tokens = [tok for tok in t.split() if tok not in _STOPWORDS]
    return " ".join(tokens).strip() or t.strip()


def aplicar_sinonimos(texto_limpio: str) -> str:
    if not texto_limpio:
        return texto_limpio
    if texto_limpio in SINONIMOS:
        return SINONIMOS[texto_limpio]
    for clave in sorted(SINONIMOS, key=len, reverse=True):
        if re.search(r"\b" + re.escape(clave) + r"\b", texto_limpio):
            return SINONIMOS[clave]
    return texto_limpio


def _puntaje_crudez(texto: str) -> int:
    tokens = set(texto.split())
    if tokens & _TOKENS_CRUDO:
        return 2
    if tokens & _TOKENS_COCIDO:
        return -2
    return 0


def _es_base(texto: str) -> bool:
    tokens = texto.split()
    if len(tokens) > 4:
        return False
    indicadores = ["relleno", "guiso", "estofado", "frito", "asado",
                   "caldo", "sopa", "crema", "salsa", "pure", "pasta"]
    return not any(ind in texto for ind in indicadores)


def score_compuesto(query: str, candidate: str) -> float:
    tsr = fuzz.token_set_ratio(query, candidate)
    pr  = fuzz.partial_ratio(query, candidate)
    r   = fuzz.ratio(query, candidate)
    return 0.50 * tsr + 0.30 * pr + 0.20 * r


def _prefix_bonus(query: str, candidate: str) -> float:
    tokens = query.split()
    if not tokens:
        return 0.0
    primero = tokens[0]
    if candidate.startswith(primero):
        return 10.0
    elif primero in candidate.split()[:3]:
        return 5.0
    return 0.0


def _exact_score(query: str, candidate: str) -> float:
    if not query or not candidate:
        return 0.0
    q_t = set(query.split())
    c_t = set(candidate.split())
    if query == candidate:
        return SCORE_EXACT
    if q_t and q_t.issubset(c_t) and len(c_t) <= len(q_t) + 3:
        return SCORE_EXACT - 10.0
    return 0.0


def fuzzy_match(query: str, catalogo: list[str], score_min: float
                ) -> tuple[str | None, float, int | None]:
    if not query:
        return None, 0.0, None
    es_base = _es_base(query)
    mejor_match, mejor_score, mejor_idx = None, 0.0, None
    for idx, candidato in enumerate(catalogo):
        if not candidato:
            continue
        exact = _exact_score(query, candidato)
        if exact >= SCORE_EXACT:
            return candidato, exact, idx
        if es_base and _RE_COMPUESTOS.search(candidato):
            sc = 0.0
        else:
            sc = score_compuesto(query, candidato)
            sc += _prefix_bonus(query, candidato)
            if exact > 0:
                sc += exact * 0.3
            sc = min(sc, 100.0)
        if sc > mejor_score:
            mejor_score = sc
            mejor_match = candidato
            mejor_idx   = idx
    if mejor_score >= score_min:
        return mejor_match, mejor_score, mejor_idx
    return None, 0.0, None


def buscar_subcadena(ing_clean: str, df_cat: pd.DataFrame) -> str | None:
    if not ing_clean:
        return None
    token_ver = tokenizar(ing_clean)
    for query in dict.fromkeys([q for q in [ing_clean, token_ver] if q]):
        patron = r"\b" + re.escape(query) + r"\b"
        mask   = df_cat["alimento_clean"].str.contains(patron, regex=True, na=False)
        cands  = df_cat[mask].copy()
        if cands.empty:
            continue
        if _es_base(ing_clean):
            sin_comp = cands[~cands["alimento_clean"].apply(
                lambda c: bool(_RE_COMPUESTOS.search(c))
            )]
            if not sin_comp.empty:
                cands = sin_comp
        cands["_crudez"]  = cands["alimento_clean"].apply(_puntaje_crudez)
        cands["_empieza"] = cands["alimento_clean"].str.startswith(query)
        cands["_score"]   = cands["alimento_clean"].apply(
            lambda c: score_compuesto(query, c) + _prefix_bonus(query, c)
        )
        cands["_len"] = cands["alimento_clean"].str.len()
        cands = cands.sort_values(
            ["_crudez", "_empieza", "_score", "_len"],
            ascending=[False, False, False, True],
        )
        return cands.iloc[0]["alimento"]
    return None


# ══════════════════════════════════════════════════════════════════════════════
# 4. CARGA DE DATOS
# ══════════════════════════════════════════════════════════════════════════════

print("=" * 68)
print("CARGANDO ARCHIVOS...")
print("=" * 68)

with open(RECETAS_JSON, "r", encoding="utf-8") as f:
    recetas_raw = json.load(f)

# Aplanar ingredientes
filas = []
for receta in recetas_raw:
    for ing in receta.get("ingredients", []):
        filas.append({
            "id_receta"        : receta.get("id"),
            "titulo_receta"    : receta.get("title", ""),
            "ingredient"       : ing.get("ingredient", ""),
            "original_ingredient": ing.get("original_ingredient", ""),
            "amount"           : ing.get("amount"),
            "unit"             : ing.get("unit"),
            "form"             : ing.get("form"),
        })

df_ings = pd.DataFrame(filas)
df_ings["ingredient_clean"]  = df_ings["ingredient"].apply(limpiar)
df_ings["ingredient_clean"]  = df_ings["ingredient_clean"].apply(aplicar_sinonimos)
df_ings["ingredient_tokens"] = df_ings["ingredient_clean"].apply(tokenizar)

ings_unicos = (
    df_ings[["ingredient", "ingredient_clean", "ingredient_tokens"]]
    .drop_duplicates(subset="ingredient_clean")
    .reset_index(drop=True)
)
print(f"✅ {RECETAS_JSON:<35} → {len(recetas_raw):>4} recetas | "
      f"{len(ings_unicos)} ingredientes únicos")

df_alimentos = pd.read_csv(ALIMENTOS_CSV)
df_alimentos["alimento_clean"]  = df_alimentos["alimento"].apply(limpiar)
df_alimentos["alimento_tokens"] = df_alimentos["alimento_clean"].apply(tokenizar)
cat_limpio  = df_alimentos["alimento_clean"].tolist()
cat_tokens  = df_alimentos["alimento_tokens"].tolist()
cat_orig    = df_alimentos["alimento"].tolist()
print(f"✅ {ALIMENTOS_CSV:<35} → {len(df_alimentos):>4} alimentos")


# ══════════════════════════════════════════════════════════════════════════════
# 5. PIPELINE DE HOMOLOGACIÓN
# ══════════════════════════════════════════════════════════════════════════════

print("\n" + "=" * 68)
print("PIPELINE DE HOMOLOGACIÓN")
print("=" * 68)

mapa: dict[str, str]  = {}   # ingredient_clean → alimento_homologado
metodo: dict[str, str] = {}  # ingredient_clean → método usado
score_map: dict[str, float] = {}

# ── P1: BASIC_INGREDIENTS ────────────────────────────────────────────────────
n_basic = 0
for _, row in ings_unicos.iterrows():
    ic = row["ingredient_clean"]
    for variante in [ic, aplicar_sinonimos(ic)]:
        if variante in BASIC_INGREDIENTS:
            mapa[ic]    = BASIC_INGREDIENTS[variante]
            metodo[ic]  = "P1-Basic"
            n_basic += 1
            break
print(f"  [P1] Basic Ingredients   → {n_basic:>4} matches")

# ── P2: CULINARY_DEFAULTS ────────────────────────────────────────────────────
n_default = 0
for _, row in ings_unicos.iterrows():
    ic = row["ingredient_clean"]
    if ic in mapa:
        continue
    for variante in [ic, aplicar_sinonimos(ic)]:
        if variante in CULINARY_DEFAULTS:
            mapa[ic]   = CULINARY_DEFAULTS[variante]
            metodo[ic] = "P2-Default"
            n_default += 1
            break
print(f"  [P2] Culinary Defaults   → {n_default:>4} matches")

# ── P3: FUZZY MATCH ──────────────────────────────────────────────────────────
ics_pendientes = [
    row for _, row in ings_unicos.iterrows()
    if row["ingredient_clean"] not in mapa
]
n_fuzzy = 0
for row in ics_pendientes:
    ic  = row["ingredient_clean"]
    tok = row["ingredient_tokens"]
    match, sc, _ = fuzzy_match(tok, cat_tokens, SCORE_MIN)
    if match:
        # Recuperar nombre original del alimento
        idx_cat = cat_tokens.index(match)
        mapa[ic]      = cat_orig[idx_cat]
        metodo[ic]    = "P3-Fuzzy"
        score_map[ic] = round(sc, 2)
        n_fuzzy += 1
print(f"  [P3] Fuzzy Match         → {n_fuzzy:>4} matches  (umbral={SCORE_MIN})")

# ── P4: SUBSTRING FALLBACK ───────────────────────────────────────────────────
ics_pendientes = [
    row for _, row in ings_unicos.iterrows()
    if row["ingredient_clean"] not in mapa
]
n_sub = 0
for row in ics_pendientes:
    ic     = row["ingredient_clean"]
    result = buscar_subcadena(ic, df_alimentos)
    if result:
        mapa[ic]   = result
        metodo[ic] = "P4-Substring"
        n_sub += 1
print(f"  [P4] Substring Fallback  → {n_sub:>4} matches")

sin_match = [
    row["ingredient_clean"] for _, row in ings_unicos.iterrows()
    if row["ingredient_clean"] not in mapa
]
print(f"\n  ❌ Sin match             → {len(sin_match):>4} ingredientes")
if sin_match:
    for ic in sin_match:
        ing_orig = ings_unicos.loc[
            ings_unicos["ingredient_clean"] == ic, "ingredient"
        ].iloc[0]
        print(f"      · '{ing_orig}'  ({ic})")


# ══════════════════════════════════════════════════════════════════════════════
# 6. FUNCIÓN RESOLVER (para enriquecer el JSON)
# ══════════════════════════════════════════════════════════════════════════════

def resolver(ing_raw: str) -> str | None:
    if not ing_raw:
        return None
    ic = limpiar(ing_raw)
    ic = aplicar_sinonimos(ic)
    return mapa.get(ic)


# ══════════════════════════════════════════════════════════════════════════════
# 7. TABLA RESUMEN POR INGREDIENTE ÚNICO
# ══════════════════════════════════════════════════════════════════════════════

# Contar recetas por ingrediente
conteo = (
    df_ings.groupby("ingredient_clean")
    .agg(
        num_recetas       =("id_receta", "nunique"),
        recetas_que_lo_usan=("titulo_receta", lambda x: " | ".join(sorted(x.dropna().unique())[:3])),
    )
    .reset_index()
)

tabla_resumen = ings_unicos.copy()
tabla_resumen["alimento_homologado"] = tabla_resumen["ingredient_clean"].map(mapa)
tabla_resumen["metodo"]              = tabla_resumen["ingredient_clean"].map(metodo).fillna("Sin Match")
tabla_resumen["score_fuzzy"]         = tabla_resumen["ingredient_clean"].map(score_map)
tabla_resumen = tabla_resumen.merge(conteo, on="ingredient_clean", how="left")

cols = ["ingredient", "ingredient_clean", "alimento_homologado",
        "metodo", "score_fuzzy", "num_recetas", "recetas_que_lo_usan"]
tabla_resumen = tabla_resumen[[c for c in cols if c in tabla_resumen.columns]]

total  = len(tabla_resumen)
ok     = tabla_resumen["alimento_homologado"].notna().sum()
print(f"\n  Cobertura total: {ok}/{total} ({100*ok/total:.1f}%)")
print(f"  Por método:")
for met, cnt in tabla_resumen["metodo"].value_counts().items():
    print(f"    {met:<25} {cnt:>4} ({100*cnt/total:.1f}%)")


# ══════════════════════════════════════════════════════════════════════════════
# 8. EXPORTAR
# ══════════════════════════════════════════════════════════════════════════════

import os
os.makedirs("data", exist_ok=True)

tabla_resumen.to_csv(OUT_CSV, index=False, encoding="utf-8-sig")
print(f"\n  💾 CSV  → {OUT_CSV}")

# JSON enriquecido con alimento_homologado por ingrediente
recetas_enriquecidas = []
n_ok, n_null = 0, 0

for receta in recetas_raw:
    receta_copia = {k: v for k, v in receta.items() if k != "ingredients"}
    ings_enriquecidos = []
    for ing in receta.get("ingredients", []):
        ing_copia = dict(ing)
        hom = resolver(ing.get("ingredient", ""))
        ing_copia["alimento_homologado"] = hom
        n_ok   += 1 if hom else 0
        n_null += 0 if hom else 1
        ings_enriquecidos.append(ing_copia)
    receta_copia["ingredients"] = ings_enriquecidos
    recetas_enriquecidas.append(receta_copia)

with open(OUT_JSON, "w", encoding="utf-8") as f:
    json.dump(recetas_enriquecidas, f, ensure_ascii=False, indent=2)

total_ings = n_ok + n_null
print(f"  💾 JSON → {OUT_JSON}")
print(f"      Homologados : {n_ok}/{total_ings} ({100*n_ok/max(total_ings,1):.1f}%)")
print(f"      Sin match   : {n_null}")

print("\n" + "=" * 68)
print("✅ Proceso completado")
print("=" * 68)