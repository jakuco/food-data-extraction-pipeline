"""
matching_v15.py
==============================================================================
Homologación de Alimentos — v15

  FIXES SOBRE LA VERSIÓN DEL USUARIO:
  ─────────────────────────────────────────────────────────────────────────────
  FIX-1 · NameError resuelto: resolver_ingrediente se definía en sección 9
          pero se llamaba en sección 5. Movida a sección 3 (Funciones).
          Adicionalmente se redefine después del fuzzy (Prioridad 4) con
          acceso al mapa de resultados fuzzy/substring.

  FIX-2 · tabla1 restructurada: una fila por ingrediente único de las
          recetas (no por alimento del CSV).
          Columnas: ingredient, ingredient_clean, alimento_homologado,
          metodo, num_recetas, recetas_que_lo_usan.

  FIX-3 · Export EcuadorianRecipes_homologado.json con alimento_homologado
          ya resuelto en cada ingrediente directamente.

  DICCIONARIOS: conservados exactamente como los tiene el usuario.
==============================================================================
"""

from pathlib import Path
import re
import json
import numpy as np
import pandas as pd
from unidecode import unidecode
from rapidfuzz import process, fuzz
# Rutas resueltas a partir de la ubicación de este fichero, para que el
# script funcione sin depender del directorio de trabajo actual.
DATA_DIR = Path(__file__).resolve().parents[2] / "data"


# ══════════════════════════════════════════════════════════════════════════════
# 1. CONFIGURACIÓN GLOBAL
# ══════════════════════════════════════════════════════════════════════════════

SCORE_MIN_ES  = 78
SCORE_MIN_EN  = 73
SCORE_MIN_GEN = 76
DENSIDAD_BEBIDA_DEFAULT = 1.0

SCORE_EXACT_MATCH = 200.0
SCORE_VETADO      = 0.0


# ══════════════════════════════════════════════════════════════════════════════
# 2. DICCIONARIOS — exactamente como los tiene el usuario
# ══════════════════════════════════════════════════════════════════════════════

CULINARY_DEFAULTS: dict[str, str] = {

    "fideo"                 : "Pasta, fideos promedio, Supermaxi",
    # Ají
    "ají" : "Ají, rojo, rocoto, crudo",
    "aji" : "Ají, rojo, rocoto, crudo",
    # Atún
    "atún": "Atún, en aceite, enlatado, promedio",
    # Maíz / Choclo
    "choclo"                : "Choclo, elote, mazorca, blanco, fresco, crudo",
    "maiz"                  : "Choclo, elote, mazorca, blanco, fresco, crudo",
    "maiz tierno"           : "Choclo, elote, mazorca, blanco, fresco, crudo",
    "elote"                 : "Choclo, elote, mazorca, blanco, fresco, crudo",
    "choclo amarillo"       : "Choclo, elote, mazorca, amarillo, fresco, crudo",
    "choclo desgranado"     : "Choclo, elote, mazorca, blanco, fresco, crudo",
    # Leche
    "leche"                 : "Leche, de vaca, fluida, entera 3.25% grasa",
    "leche entera"          : "Leche, de vaca, fluida, entera 3.25% grasa",
    "leche vaca entera"     : "Leche, de vaca, fluida, entera 3.25% grasa",
    "leche vaca"            : "Leche, de vaca, fluida, entera 3.25% grasa",
    "leche vaca descremada" : "Leche, de vaca, fluida, descremada 0% grasa",
    "leche descremada"      : "Leche, de vaca, fluida, descremada 0% grasa",
    "leche semidescremada"  : "Leche, de vaca, fluida, semidescremada 2% grasa",
    # Queso
    "queso"                 : "Queso, fresco, leche entera",
    "queso fresco"          : "Queso, fresco, leche entera",
    "queso blanco"          : "Queso, fresco, leche entera",
    "queso tierno"          : "Queso, fresco, leche entera",
    "queso de mano"         : "Queso, fresco, leche entera",
    # Nabo
    "nabo"                  : "Nabo, crudo",
    "nabo crudo"            : "Nabo, crudo",
    # Huevo
    "huevo"                 : "Huevo, de gallina, entero, crudo",
    "huevos"                : "Huevo, de gallina, entero, crudo",
    "huevo entero"          : "Huevo, de gallina, entero, crudo",
    # Papa
    "papa"                  : "Papa, sin cáscara, cruda",
    "papas"                 : "Papa, sin cáscara, cruda",
    # Zanahoria
    "zanahoria"             : "Zanahoria, cruda",
    "zanahorias"            : "Zanahoria, cruda",
    # Cebolla blanca
    "cebolla blanca"        : "Cebolla, blanca, larga, cruda",
    "cebolla perla"         : "Cebolla, blanca, perla",
    # Cebolla roja
    "cebolla colorada"      : "Cebolla, roja, paiteña, cruda",
    # Ajo
    "ajo"                   : "Ajo, crudo",
    # Tomate
    "tomate rojo rinon"     : "Tomate, rojo riñón, crudo",
    "tomate"                : "Tomate, rojo riñón, crudo",
    # Aguacate
    "aguacate"              : "Aguacate, sin cáscara, crudo",
    # Calabaza / Zapallo
    "calabaza"              : "Zapallo, ayote, guico, calabaza, amarillo, maduro, crudo",
    "zapallo"               : "Zapallo, ayote, guico, calabaza, amarillo, maduro, crudo",
    "ayote"                 : "Zapallo, ayote, guico, calabaza, amarillo, maduro, crudo",
    "zapallo calabaza"      : "Zapallo, ayote, guico, calabaza, amarillo, maduro, crudo",
    "guicoy"                : "Zapallo, ayote, guico, calabaza, amarillo, maduro, crudo",
    # Plátano
    "platano verde"         : "Plátano, verde, crudo",
    "platano maduro"        : "Plátano, maduro, frito",
    # Arroz
    "arroz blanco"          : "Arroz blanco, crudo",
    "arroz"                 : "Arroz blanco, crudo",
    # Pollo
    "pollo"                 : "Pollo, carne, crudo, sin piel",
    "pechuga pollo"         : "Pollo, pechuga, crudo, sin piel",
    "muslo pollo"           : "Pollo, muslo, crudo, sin piel",
    # Res / carne
    "carne res"             : "Carne de res, cruda, sin grasa",
    "carne molida"          : "Carne de res, molida, cruda",
    "carne de res"          : "Carne de res, cruda, sin grasa",
    # Cerdo
    "carne cerdo"           : "Cerdo, carne, cruda",
    # Leguminosas
    "habas"                 : "Haba seca, crudo",
    "haba"                  : "Haba seca, crudo",
    "haba seca"             : "Haba seca, crudo",
    "habas secas"           : "Haba seca, crudo",
    "habas tiernas"         : "Haba tierna, cruda",
    "haba tierna"           : "Haba tierna, cruda",
    "frejol"                : "Frejol, seco, crudo",
    "frejoles"              : "Frejol, seco, crudo",
    "lenteja"               : "Lenteja, seca, cruda",
    "lentejas"              : "Lenteja, seca, cruda",
    "garbanzo"              : "Garbanzo, seco, crudo",
    "garbanzos"             : "Garbanzo, seco, crudo",
    "arveja"                : "Arveja, seca, cruda",
    "arvejas"               : "Arveja, seca, cruda",
    "frejol negro"          : "Frejol negro, seco, crudo",
    "frejol rojo"           : "Frejol rojo, seco, crudo",
    # Cebolla genérica
    "cebolla"               : "Cebolla, blanca, larga, cruda",
    # Mantequilla
    "mantequilla"           : "Mantequilla, con sal",
    # Pimientos
    "pimiento"              : "Pimiento, verde, fresco, crudo",
    "pimiento verde"        : "Pimiento, verde, fresco, crudo",
    # Harina genérica
    "harina"                : "Harina de trigo, refinada, fortificada",
    # Avena
    "avena"                 : "Avena, hojuelas, sin fortificar, Mosh",
    # Almendras
    "almendra"              : "Almendra, seca",
    "almendras"             : "Almendra, seca",
    # Plátano
    "verde"                 : "Plátano, verde, crudo",
    "maduro"                : "Plátano, maduro, frito",
    # Nata / Crema de leche
    "nata"                  : "Crema de leche, espesa",
    "crema de leche"        : "Crema de leche, espesa",
    # Lácteos
    "leche evaporada"       : "Leche, de vaca, evaporada, enlatada",
    # Frutas
    "naranjilla"            : "Naranjilla común, pelada, cruda",
    # Endulzantes
    "miel"                  : "Miel de abeja, promedio",
    "panela"                : "Panela, raspadura, regular",
    # Carnes
    "carne de cerdo"        : "Cerdo, carne magra, (lomo, espaldilla y costilla), cruda",
    "muslo pollo"           : "Pollo, muslos, sin piel, a la parrilla, crudo",
    "muslos de pollo"       : "Pollo, muslos, sin piel, a la parrilla, crudo",
    # Hierbas
    "cilantro"              : "Culantro, cilantro, fresco, crudo",
    # Cítricos
    "naranja"               : "Naranja, dulce, común, fresca",
}

BASIC_INGREDIENTS: dict[str, str] = {
    # Sal
    "sal"               : "Sal de mesa",
    "sal fina"          : "Sal de mesa",
    "sal en grano"      : "Sal de mesa",
    "sal yodada"        : "Sal de mesa",
    "sal gruesa"        : "Sal de mesa",
    "sal marina"        : "Sal marina",
    "sal y pimienta"    : "Sal de mesa",
    "sal al gusto"      : "Sal de mesa",
    "sal pimienta"      : "Sal de mesa",
    # Pimienta
    "pimienta"          : "Pimienta negra, molida",
    "pimienta negra"    : "Pimienta negra, molida",
    "pimienta blanca"   : "Pimienta blanca, molida",
    "pimienta molida"   : "Pimienta negra, molida",
    "pimienta de olor"  : "Pimienta dulce (allspice), molida",
    # Comino
    "comino"            : "Comino, en polvo",
    "comino molido"     : "Comino, en polvo",
    "comino entero"     : "Comino, semilla",
    # Especias secas
    "oregano"           : "Orégano, seco",
    "oregano seco"      : "Orégano, seco",
    "oregano fresco"    : "Orégano, fresco",
    "canela"            : "Canela, en polvo",
    "canela en polvo"   : "Canela, en polvo",
    "canela en rama"    : "Canela, en rama",
    "clavo"             : "Clavo de olor, entero",
    "clavo de olor"     : "Clavo de olor, entero",
    "nuez moscada"      : "Nuez moscada, molida",
    "paprika"           : "Pimentón dulce (paprika), polvo",
    "pimenton"          : "Pimentón dulce (paprika), polvo",
    "curcuma"           : "Cúrcuma, en polvo",
    "azafran"           : "Azafrán, molido",
    # Agua
    "agua"              : "Agua potable",
    "agua caliente"     : "Agua potable",
    "agua tibia"        : "Agua potable",
    "agua fria"         : "Agua potable",
    "agua hervida"      : "Agua potable",
    "agua mineral"      : "Agua mineral, sin gas",
    # Hierbas secas
    "laurel"            : "Laurel, hoja seca",
    "tomillo"           : "Tomillo, seco",
    "romero"            : "Romero, seco",
    "albahaca seca"     : "Albahaca, seca",
    "perejil seco"      : "Perejil, seco",
    # Levadura
    "levadura"          : "Levadura seca activa",
    "levadura seca"     : "Levadura seca activa",
    "polvo de hornear"  : "Polvo para hornear (baking powder)",
    "bicarbonato"       : "Bicarbonato de sodio",
    # Vinagres
    "vinagre"           : "Vinagre, blanco destilado",
    "vinagre blanco"    : "Vinagre, blanco destilado",
    "vinagre de manzana": "Vinagre de sidra de manzana",
    # Aceites
    "aceite"            : "Aceite vegetal, mezcla",
    "aceite vegetal"    : "Aceite vegetal, mezcla",
    "aceite oliva"      : "Aceite de oliva, virgen extra",
    "aceite de oliva"   : "Aceite de oliva, virgen extra",
    "aceite girasol"    : "Aceite de girasol",
    "aceite maiz"       : "Aceite de maíz",
    "aceite de achiote" : "Achiote, aceite, Alesol",
    # Azúcares
    "azucar"            : "Azúcar blanca, granulada",
    "azucar blanca"     : "Azúcar blanca, granulada",
    "azucar morena"     : "Azúcar morena",
    "azucar impalpable" : "Azúcar impalpable (en polvo)",
    "panela"            : "Panela (rapadura), rallada",
    "miel"              : "Miel de abeja",
}

MOCK_INGREDIENTES: dict[str, str] = {
    "atun"     : "Atún, en aceite, enlatado, promedio",
    "limon"    : "Limón, sin cáscara, fresco",
    "mayonesa" : "Mayonesa, tipo regular",
    "cilantro" : "Cilantro, fresco",
    "perejil"  : "Perejil, fresco",
}

SINONIMOS_INGREDIENTES: dict[str, str] = {
    "tomates cubeteados"     : "tomate rojo rinon",
    "pimientos cubeteados"   : "pimiento",
    "tomate"              : "tomate rojo rinon",
    "tomate rojo"         : "tomate rojo rinon",
    "cebolla colorada"    : "cebolla roja paitena",
    "cebolla paitena"     : "cebolla roja paitena",
    "cebolla paiteña"     : "cebolla roja paitena",
    "cebolla morada"      : "cebolla roja paitena",
    "cebolla roja"        : "cebolla roja paitena",
    "aguacate verde"      : "aguacate",
    "palta"               : "aguacate",
    "aji"                 : "aji chile",
    "chile"               : "aji chile",
    "maiz tierno"         : "choclo",
    "choclo desgranado"   : "choclo",
    "papa chola"          : "papa",
    "papa nabo"           : "papa",
    "tomate de arbol"     : "tomate de arbol",
    "naranjilla"          : "naranjilla lulo",
    "frejol"              : "frejol",
    "arveja seca"         : "arveja",
    "arveja tierna"       : "arveja",
    "culantro"            : "cilantro",
    "hierba buena"        : "menta hierba buena",
    "hierbabuena"         : "menta hierba buena",
    "maqueno"             : "platano maqueno",
    "guineo"              : "platano guineo",
    "platano verde"       : "platano verde",
    "platano maduro"      : "platano maduro",
    "yuca mandioca"       : "yuca",
    "camote"              : "batata camote",
    "zambo"               : "zambo zapallo",
    "col morada"          : "col lombarda morada",
    "repollo morado"      : "col lombarda morada",
    "repollo"             : "col repollo",
    "uvilla"              : "uvilla physalis",
    "granadilla"          : "granadilla maracuya",
    "maracuya"            : "maracuya",
    "taxo"                : "taxo curuba",
    "frutilla"            : "fresa frutilla",
    "mora de castilla"    : "mora",
    "leche entera"        : "leche vaca entera",
    "leche descremada"    : "leche vaca descremada",
    "crema de leche"      : "crema leche",
    "mantequilla sin sal" : "mantequilla",
    "aceite de oliva"     : "aceite oliva",
    "harina de trigo"     : "harina trigo",
    "harina blanca"       : "harina trigo",
    "azucar morena"       : "azucar morena",
    "panela"              : "panela rapadura",
    "pimienta negra"      : "pimienta negra",
    "comino molido"       : "comino",
    "oregano seco"        : "oregano",
    "canela en rama"      : "canela",
    "clavo de olor"       : "clavo",
    "pimienta de olor"    : "pimienta dulce allspice",
    "achiote en pasta"    : "achiote pasta",
    "achiote molido"      : "achiote",
    "caldo de pollo"      : "caldo pollo",
    "caldo de res"        : "caldo res",
    "pasta de tomate"     : "pasta tomate",
    "salsa de tomate"     : "salsa tomate",
    "vinagre de manzana"  : "vinagre manzana",
    "salsa de soya"       : "salsa soja soya",
    "salsa inglesa"       : "salsa inglesa worcestershire",
    # Calabaza / zapallo
    "calabaza"            : "zapallo calabaza",
    "zapallo"             : "zapallo calabaza",
    "ayote"               : "zapallo calabaza",
    "guicoy"              : "zapallo calabaza",
    # Variantes de papa
    "papa amarilla"       : "papa",
    "papa pastusa"        : "papa",
    "papa superchola"     : "papa",
    # Variantes de plátano
    # Leguminosas
    "habas fritas"        : "habas",
    "haba fresca"         : "habas tiernas",
    "habas frescas"       : "habas tiernas",
    "habitas"             : "habas",
    "habitas tiernas"     : "habas tiernas",
}

PALABRAS_BEBIDA = [
    "bebida", "infusión", "infusion", "jugo", "néctar",
    "nectar", "té ", "te ", "agua", "gaseosa", "hidratante",
]

PALABRAS_COMPUESTOS: list[str] = [
    "humita", "humitas", "tortilla", "tortillas", "cereal", "cereales",
    "galleta", "galletas", "helado", "helados", "mezcla para", "preparado para",
    "postre", "pastel", "pasteles", "bizcocho", "bizcochos",
    "pan de", "sopa de", "colada de", "colada morada", "champus",
    "caldo de", "crema de", "salsa de", "pure de", "mousse", "flan",
    "pudding", "granola", "muesli", "empanada", "empanadas",
    "tamale", "tamales", "bolon", "llapingacho", "tigrillo",
    "ceviche", "locro", "menestra", "seco de", "estofado",
]

_RE_COMPUESTOS = re.compile(
    "|".join(r"\b" + re.escape(p) + r"\b" for p in PALABRAS_COMPUESTOS),
    flags=re.IGNORECASE,
)

_TOKENS_CRUDO  = {"crudo", "cruda", "crudos", "crudas", "fresco", "fresca",
                  "frescos", "frescas", "natural", "sin cocinar", "raw"}
_TOKENS_COCIDO = {"cocido", "cocida", "cocidos", "cocidas", "hervido", "hervida",
                  "frito", "frita", "asado", "asada", "preparado", "preparada",
                  "enlatado", "enlatada", "conserva"}

LECHE_TERMINOS_PENALIZADOS = ["materna", "infantil", "formula", "bebe",
                               "lactante", "neonatal", "prematura"]
LECHE_FACTOR_PENALIZACION  = 0.30

STOP_WORDS_COMERCIALES: list[str] = [
    r"fuze\s*tea", r"vivant(\s+storm)?", r"\breal\b", r"supermaxi",
    r"schullo", r"mcdougal", r"nutrial", r"livekuna", r"natures?\s+heart",
    r"toni\b", r"reyleche", r"nutri\b", r"el\s+rodeo", r"la\s+vaquita",
    r"valdez", r"san\s+carlos", r"la\s+troncal", r"alesol",
    r"andean\s+chips", r"highland\s+farm", r"carli\s+snacks",
    r"fritolay", r"frito\s+lay", r"yupi\b", r"ryskos", r"\bpam\b",
    r"waykana", r"orangine", r"ki[oó]n\b", r"\bcult\b", r"ginger\s+ale",
    r"antarctica", r"misha\b", r"coca\s+cola(\s+zero)?",
    r"imperial\b", r"fioravanti", r"\bpepsi\b", r"big\s+cola",
    r"colombiana", r"\bfruit\b", r"seagrams", r"\bbuzz\b",
    r"postobon", r"mountain\s+dew", r"quintuple", r"\btropical\b",
    r"sporade", r"powerade", r"g\s+active", r"gatorade(\s+perform)?",
    r"snapple", r"huesitos", r"saviloe", r"houssy",
    r"aloe\s+vera\s+king", r"natura\b", r"refresh\b", r"liv\s+juice",
    r"\bliv\b", r"tippy\s+tea", r"purple\s+maize", r"pony\s+malta",
    r"wa\b", r"liv\s+tea", r"inca\s+kola", r"hatsu\s+tea",
    r"forestea", r"eco\s+b", r"nicetea", r"tesalia\s+ice",
    r"citric\b", r"scorpii", r"bar\s+helper", r"britvic", r"clamato",
    r"welchito", r"herdez", r"aqua\s+live", r"gofit\b",
    r"tampico", r"pura\s+crema", r"vive\s+soy", r"coconut\b",
    r"oriental\b", r"nido\b", r"grand\s+mother",
    r"kellogg?'?s?", r"quaker\b", r"maggi\b", r"nestle\b",
    r"nutella\b", r"ferrero\b", r"nabisco\b", r"doritos\b",
    r"maxipan\b", r"bianchi\b", r"chocolisto\b", r"milo\b",
    r"red\s+bull", r"v220\b", r"del\s+valle", r"welch'?s?\b",
    r"parmalat\b", r"arcor\b", r"cerelac\b", r"all.?bran\b",
    r"special\s+k\b", r"trix\b", r"nesquik\b", r"cheetos\b",
    r"k.?chitos\b", r"tostachos\b", r"dippas\b", r"gudiz\b",
    r"palomitas\b", r"sun\s+chips\b",
    r"sabor\s+a(\s+\w+){0,3}", r"con\s+sabor(\s+a)?",
    r"sin\s+azucar\s+adicionada", r"bajo\s+en\s+calorias",
    r"libre\s+de\s+calorias", r"sin\s+calorias",
    r"con\s+vitaminas?\s+[a-z0-9\s,y]+",
    r"con\s+minerales", r"con\s+probioticos",
    r"larga\s+vida(\s+uht)?", r"ultrapasteurizada",
    r"pasteurizada", r"deslactosada", r"horneado",
    r"sin\s+colorantes", r"sin\s+azucar",
    r"endulzad[oa]\s+con\s+\w+", r"no\s+contiene\s+colorantes",
    r"con\s+prebioticos", r"con\s+electrolitos",
    r"baja\s+en\s+calorias", r"\boriginal\b", r"promedio",
]


# ══════════════════════════════════════════════════════════════════════════════
# 3. FUNCIONES
# ══════════════════════════════════════════════════════════════════════════════

_STOPWORDS_CULINARIAS: set[str] = {
    "de", "del", "la", "el", "los", "las", "un", "una", "unos", "unas",
    "en", "con", "para", "por", "a", "al", "y", "o", "u", "e",
    "sin", "sobre", "entre", "hasta", "desde", "como",
    "taza", "tazas", "cucharada", "cucharadas", "cucharadita", "cucharaditas",
    "gramo", "gramos", "kg", "kilo", "kilos", "litro", "litros", "ml",
    "onza", "onzas", "libra", "libras", "pizca", "pizcas",
    "lata", "latas", "paquete", "paquetes", "trozo", "trozos",
    "porcion", "porciones", "unidad", "unidades",
    "picado", "picada", "picados", "picadas",
    "cortado", "cortada", "cortados", "cortadas",
    "rallado", "rallada", "rallados", "ralladas",
    "finamente", "grueso", "gruesa", "fino", "fina",
    "troceado", "troceada", "rebanado", "rebanada",
    "machacado", "machacada", "exprimido", "exprimida",
    "desmenuzado", "desmenuzada", "desgranado", "desgranada",
    "pelado", "pelada", "pelados", "peladas",
    "lavado", "lavada", "escurrido", "escurrida",
    "suave", "duro", "dura", "tierno", "tierna",
    "al", "gusto", "opcional", "necesario", "necesaria",
    "uno", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve", "diez",
    "media", "medio", "cuarto", "tercio",
}

_MODIFICADORES_COMPUESTOS = [
    r"\bal\s+gusto\b", r"\ba\s+gusto\b",
    r"\bsi\s+(se\s+)?desea\b",
    r"\bseg[uú]n\s+gusto\b",
    r"\bpara\s+(la\s+)?decoraci[oó]n\b",
    r"\bpara\s+servir\b",
    r"\bseg[uú]n\s+necesidad\b",
    r"\blo\s+necesario\b",
    r"\bcantidad\s+suficiente\b",
    r"\bcs?\b",
    r"\d+\s*(g|kg|ml|l|oz|lb)\b",
    r"\b\d+\b",
]
_RE_MODIFICADORES = re.compile(
    "|".join(f"(?:{p})" for p in _MODIFICADORES_COMPUESTOS),
    flags=re.IGNORECASE,
)


def clean_tokens(text: str) -> str:
    if not isinstance(text, str) or not text.strip():
        return ""
    t = unidecode(text).lower().strip()
    t = re.sub(r"[^a-z0-9\s]", " ", t)
    t = _RE_MODIFICADORES.sub(" ", t)
    t = re.sub(r"\s+", " ", t).strip()
    tokens = [tok for tok in t.split() if tok not in _STOPWORDS_CULINARIAS]
    resultado = " ".join(tokens).strip()
    return resultado if resultado else t.strip()


def limpiar_texto(texto) -> str:
    if not isinstance(texto, str) or not texto.strip():
        return ""
    t = unidecode(texto).lower().strip()
    t = re.sub(r"[^a-z0-9\s]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def aplicar_sinonimos(texto_limpio: str) -> str:
    if not texto_limpio:
        return texto_limpio
    if texto_limpio in SINONIMOS_INGREDIENTES:
        return SINONIMOS_INGREDIENTES[texto_limpio]
    for clave in sorted(SINONIMOS_INGREDIENTES, key=len, reverse=True):
        if re.search(r"\b" + re.escape(clave) + r"\b", texto_limpio):
            return SINONIMOS_INGREDIENTES[clave]
    return texto_limpio


_PATRON_MARCAS = re.compile(
    "|".join(f"(?:{p})" for p in STOP_WORDS_COMERCIALES),
    flags=re.IGNORECASE | re.UNICODE,
)


def limpiar_marcas(texto_limpio: str) -> str:
    if not texto_limpio:
        return ""
    resultado = _PATRON_MARCAS.sub(" ", texto_limpio)
    return re.sub(r"\s+", " ", resultado).strip()


def _es_ingrediente_base(ingredient_clean: str) -> bool:
    tokens = ingredient_clean.split()
    if len(tokens) > 4:
        return False
    indicadores_plato = ["relleno", "guiso", "estofado", "frito", "asado",
                         "caldo", "sopa", "crema", "salsa", "pure", "pasta"]
    return not any(ind in ingredient_clean for ind in indicadores_plato)


def _candidato_es_compuesto(candidate_clean: str) -> bool:
    return bool(_RE_COMPUESTOS.search(candidate_clean))


def _exact_match_score(query: str, candidate: str) -> float:
    if not query or not candidate:
        return 0.0
    q_tokens = set(query.split())
    c_tokens = set(candidate.split())
    if query == candidate:
        return SCORE_EXACT_MATCH
    if q_tokens and q_tokens.issubset(c_tokens) and len(c_tokens) <= len(q_tokens) + 3:
        return SCORE_EXACT_MATCH - 10.0
    q_first = query.split()[0] if query.split() else ""
    c_first = candidate.split()[0] if candidate.split() else ""
    if q_first and q_first == c_first and len(q_first) > 3:
        return 50.0
    return 0.0


def score_compuesto(query: str, candidate: str) -> float:
    tsr = fuzz.token_set_ratio(query, candidate)
    pr  = fuzz.partial_ratio(query, candidate)
    r   = fuzz.ratio(query, candidate)
    return 0.50 * tsr + 0.30 * pr + 0.20 * r


def _calcular_prefix_bonus(ingredient_clean: str, candidate_clean: str) -> float:
    if not ingredient_clean or not candidate_clean:
        return 0.0
    tokens_ing = ingredient_clean.split()
    if not tokens_ing:
        return 0.0
    primer_token = tokens_ing[0]
    if candidate_clean.startswith(primer_token):
        return 10.0
    elif primer_token in candidate_clean.split()[:3]:
        return 5.0
    return 0.0


def _penalizar_leche_inapropiada(score: float, candidate: str,
                                  ingredient_clean: str) -> float:
    if not re.search(r"\bleche\b", ingredient_clean):
        return score
    for termino in LECHE_TERMINOS_PENALIZADOS:
        if termino in candidate.lower() and termino not in ingredient_clean:
            return score * LECHE_FACTOR_PENALIZACION
    return score


def _puntaje_crudez(alimento_clean: str) -> int:
    tokens = set(alimento_clean.split())
    if tokens & _TOKENS_CRUDO:
        return 2
    if tokens & _TOKENS_COCIDO:
        return -2
    return 0


def fuzzy_match_avanzado(
    query: str,
    lista_catalogo: list[str],
    score_minimo: float,
    ingredient_clean_orig: str = "",
    aplicar_filtro_compuestos: bool = True,
) -> tuple[str | None, float, int | None]:
    if not query:
        return None, 0.0, None
    es_base = _es_ingrediente_base(ingredient_clean_orig or query)
    mejor_match, mejor_score, mejor_idx = None, 0.0, None
    for idx, candidato in enumerate(lista_catalogo):
        if not candidato:
            continue
        exact_sc = _exact_match_score(query, candidato)
        if exact_sc >= SCORE_EXACT_MATCH:
            return candidato, exact_sc, idx
        if aplicar_filtro_compuestos and es_base and _candidato_es_compuesto(candidato):
            sc = SCORE_VETADO
        else:
            sc = score_compuesto(query, candidato)
            sc += _calcular_prefix_bonus(query, candidato)
            if exact_sc > 0:
                sc += exact_sc * 0.3
            sc = _penalizar_leche_inapropiada(sc, candidato, ingredient_clean_orig or query)
            sc = min(sc, 100.0)
        if sc > mejor_score:
            mejor_score = sc
            mejor_match = candidato
            mejor_idx   = idx
    if mejor_score >= score_minimo:
        return mejor_match, mejor_score, mejor_idx
    return None, 0.0, None


def fuzzy_match_serie(
    serie_query: pd.Series,
    lista_catalogo: list,
    score_minimo: int,
    scorer=None,
) -> pd.DataFrame:
    resultados = []
    for query in serie_query:
        if not query:
            resultados.append((None, 0.0, None))
            continue
        match, score, idx = fuzzy_match_avanzado(query, lista_catalogo, score_minimo)
        resultados.append((match, score, idx))
    return pd.DataFrame(resultados,
                        columns=["texto_match", "score_match", "idx_catalogo"],
                        index=serie_query.index)


def aplicar_nivel_fuzzy(tabla, query_col, catalogo_limpio, catalogo_orig,
                        get_densidad, score_minimo, etiqueta_fuente,
                        metodo_label) -> int:
    mask = tabla["metodo_asignacion"] == "Sin Match"
    if mask.sum() == 0:
        return 0
    serie   = tabla.loc[mask, query_col]
    matches = fuzzy_match_serie(serie, catalogo_limpio, score_minimo)
    mapa    = dict(zip(catalogo_limpio, catalogo_orig))
    nuevos  = 0
    for idx in serie.index:
        m = matches.loc[idx]
        i = m["idx_catalogo"]
        if i is None or (isinstance(i, float) and np.isnan(i)):
            continue
        try:
            densidad = float(get_densidad(int(i)))
        except (TypeError, ValueError):
            densidad = np.nan
        if np.isnan(densidad):
            continue
        tabla.at[idx, "densidad_final_g_ml"] = densidad
        tabla.at[idx, "nombre_homologado"]   = str(mapa.get(m["texto_match"], m["texto_match"]))
        tabla.at[idx, "score_match"]         = float(m["score_match"])
        tabla.at[idx, "fuente_catalogo"]     = etiqueta_fuente
        tabla.at[idx, "metodo_asignacion"]   = metodo_label
        nuevos += 1
    return nuevos


def buscar_por_subcadena(
    ingredient_clean: str,
    form_clean,
    catalogo_df: pd.DataFrame,
) -> str | None:
    if not ingredient_clean:
        return None
    token_version = clean_tokens(ingredient_clean)
    queries_a_probar = list(dict.fromkeys([q for q in [ingredient_clean, token_version] if q]))
    candidatos_final = pd.DataFrame()
    for query in queries_a_probar:
        patron = r"\b" + re.escape(query) + r"\b"
        mask   = catalogo_df["alimento_clean"].str.contains(patron, regex=True, na=False)
        candidatos = catalogo_df[mask].copy()
        if not candidatos.empty:
            candidatos_final = candidatos
            break
    if candidatos_final.empty:
        return None
    candidatos = candidatos_final
    for termino in ["sabor a", "relleno de"]:
        tc = limpiar_texto(termino)
        if tc not in ingredient_clean:
            sin_t = candidatos[
                ~candidatos["alimento_clean"].str.contains(re.escape(tc), regex=True, na=False)
            ]
            if not sin_t.empty:
                candidatos = sin_t
    if _es_ingrediente_base(ingredient_clean):
        sin_compuestos = candidatos[~candidatos["alimento_clean"].apply(_candidato_es_compuesto)]
        if not sin_compuestos.empty:
            candidatos = sin_compuestos
    form_valido = isinstance(form_clean, str) and form_clean.strip()
    if form_valido:
        form_norm = limpiar_texto(form_clean)
        con_form  = candidatos[
            candidatos["alimento_clean"].str.contains(re.escape(form_norm), regex=True, na=False)
        ]
        if not con_form.empty:
            candidatos = con_form
    candidatos = candidatos.copy()
    candidatos["_crudez"]     = candidatos["alimento_clean"].apply(_puntaje_crudez)
    candidatos["_empieza"]    = candidatos["alimento_clean"].str.startswith(queries_a_probar[0])
    query_ref = queries_a_probar[0]
    candidatos["_score_comp"] = candidatos["alimento_clean"].apply(
        lambda c: score_compuesto(query_ref, c) + _calcular_prefix_bonus(query_ref, c)
    )
    candidatos["_len"] = candidatos["alimento_clean"].str.len()
    candidatos = candidatos.sort_values(
        ["_crudez", "_empieza", "_score_comp", "_len"],
        ascending=[False, False, False, True],
    )
    return candidatos.iloc[0]["alimento"]


# ── [FIX-1] resolver_ingrediente — definida AQUÍ, antes de cualquier uso ──
# Versión inicial (sin Prioridad 4). Se redefine después del fuzzy
# con acceso al mapa de resultados fuzzy/substring.
def resolver_ingrediente(ing_raw: str) -> str | None:
    """Resuelve ingredient → alimento_homologado. Prioridad: Basic > Default > Mock > Fuzzy."""
    if not ing_raw:
        return None
    ic1 = limpiar_texto(ing_raw)
    ic2 = aplicar_sinonimos(ic1)
    ic3 = clean_tokens(ic2)
    for k in [ic2, ic1, ic3]:
        if k in BASIC_INGREDIENTS:
            return BASIC_INGREDIENTS[k]
    for k in [ic2, ic1, ic3]:
        if k in CULINARY_DEFAULTS:
            return CULINARY_DEFAULTS[k]
    for k in [ic2, ic1, ic3]:
        if k in MOCK_INGREDIENTES:
            return MOCK_INGREDIENTES[k]
    return None  # Prioridad 4 (fuzzy) se añade después


# ══════════════════════════════════════════════════════════════════════════════
# 4. CARGA Y PREPARACIÓN DE DATOS
# ══════════════════════════════════════════════════════════════════════════════

print("=" * 68)
print("CARGANDO ARCHIVOS...")
print("=" * 68)

df_alimentos = pd.read_csv(DATA_DIR / "alimentos.csv")
df_alimentos["alimento_clean"]     = df_alimentos["alimento"].apply(limpiar_texto)
df_alimentos["nombre_en_clean"]    = df_alimentos["nombre_en_ingles"].apply(limpiar_texto)
df_alimentos["alimento_generico"]  = df_alimentos["alimento_clean"].apply(limpiar_marcas)
df_alimentos["nombre_en_generico"] = df_alimentos["nombre_en_clean"].apply(limpiar_marcas)
df_alimentos["alimento_tokens"]    = df_alimentos["alimento"].apply(clean_tokens)
df_alimentos["categoria"]          = df_alimentos["categoria"].fillna("").str.strip()
df_alimentos["subcategoria"]       = df_alimentos["subcategoria"].fillna("").str.strip()
print(f"✅ alimentos.csv          → {len(df_alimentos):>5} filas")

with open(DATA_DIR / "EcuadorianRecipes.json", "r", encoding="utf-8") as f:
    recetas_raw = json.load(f)

df_recetas = pd.json_normalize(
    recetas_raw,
    record_path=["ingredients"],
    meta=["id", "title", "category"],
    errors="ignore",
)
df_recetas["ingredient_clean"]  = df_recetas["ingredient"].apply(limpiar_texto)
df_recetas["ingredient_clean"]  = df_recetas["ingredient_clean"].apply(aplicar_sinonimos)
df_recetas["ingredient_tokens"] = df_recetas["ingredient_clean"].apply(clean_tokens)
df_recetas["form_clean"] = df_recetas["form"].apply(
    lambda x: limpiar_texto(x) if isinstance(x, str) else None
)

ings_unicos = (df_recetas[["ingredient", "ingredient_clean"]]
               .drop_duplicates(subset="ingredient_clean")
               .reset_index(drop=True))
cat_ing_limpio = ings_unicos["ingredient_clean"].tolist()
cat_ing_orig   = ings_unicos["ingredient"].tolist()
mapa_ing       = dict(zip(cat_ing_limpio, cat_ing_orig))
print(f"✅ EcuadorianRecipes.json → {len(df_recetas):>5} filas | "
      f"{len(ings_unicos)} ingredientes únicos")

df_bitacora = pd.read_csv(DATA_DIR / "bitacora_USFQ.csv")
df_bitacora["nombre_es_clean"] = df_bitacora["nombre_es"].apply(limpiar_texto)
df_bitacora["nombre_en_clean"] = df_bitacora["nombre_en"].apply(limpiar_texto)
df_bitacora["densidad_g_ml"]   = pd.to_numeric(df_bitacora["densidad_g_ml"], errors="coerce")
df_bitacora = df_bitacora.drop_duplicates(subset="nombre_es_clean").reset_index(drop=True)
cat_bit_es_lim  = df_bitacora["nombre_es_clean"].tolist()
cat_bit_es_orig = df_bitacora["nombre_es"].fillna("").tolist()
cat_bit_en_lim  = df_bitacora["nombre_en_clean"].fillna("").tolist()
cat_bit_en_orig = df_bitacora["nombre_en"].fillna("").tolist()
print(f"✅ bitacora_USFQ.csv      → {len(df_bitacora):>5} filas")

df_fao = pd.read_csv(DATA_DIR / "bitacora_FAO.csv")
df_fao["food_name_clean"] = df_fao["food_name"].apply(limpiar_texto)
df_fao["density_g_ml"]    = pd.to_numeric(df_fao["density_g_ml"], errors="coerce")
df_fao = df_fao.drop_duplicates(subset="food_name_clean").reset_index(drop=True)
cat_fao_lim  = df_fao["food_name_clean"].tolist()
cat_fao_orig = df_fao["food_name"].tolist()
print(f"✅ bitacora_FAO.csv       → {len(df_fao):>5} filas")

sinonimos_activos = (
    df_recetas[["ingredient", "ingredient_clean"]]
    .assign(orig_clean=df_recetas["ingredient"].apply(limpiar_texto))
    .query("ingredient_clean != orig_clean")
    .drop_duplicates(subset="orig_clean")
)
print(f"\n  Sinónimos activados: {len(sinonimos_activos)}")
for _, row in sinonimos_activos.iterrows():
    print(f"    '{row['ingredient']}' → '{row['ingredient_clean']}'")


# ══════════════════════════════════════════════════════════════════════════════
# 5. TABLA 1 — ALIMENTOS vs. RECETAS
# ══════════════════════════════════════════════════════════════════════════════

print("\n" + "=" * 68)
print("TABLA 1 — Alimentos vs. Recetas")
print("=" * 68)

# ── Paso 0: Interceptores ─────────────────────────────────────────────────
print("  [0a] Interceptando BASIC_INGREDIENTS...")
mapa_basic_activo: dict[str, str] = {}
mapa_basic_orig:   dict[str, str] = {}
for ic, io in mapa_ing.items():
    if ic in BASIC_INGREDIENTS:
        mapa_basic_activo[ic] = BASIC_INGREDIENTS[ic]
        mapa_basic_orig[io]   = BASIC_INGREDIENTS[ic]
print(f"       → {len(mapa_basic_activo)} staples")

print("  [0b] Aplicando CULINARY_DEFAULTS...")
mapa_default_activo: dict[str, str] = {}
mapa_default_orig:   dict[str, str] = {}
for ic, io in mapa_ing.items():
    if ic in mapa_basic_activo:
        continue
    if ic in CULINARY_DEFAULTS:
        mapa_default_activo[ic] = CULINARY_DEFAULTS[ic]
        mapa_default_orig[io]   = CULINARY_DEFAULTS[ic]
print(f"       → {len(mapa_default_activo)} defaults")

print("  [0c] Interceptando Mock Data...")
mapa_mock_activo: dict[str, str] = {}
mapa_mock_orig:   dict[str, str] = {}
for ic, io in mapa_ing.items():
    if ic in mapa_basic_activo or ic in mapa_default_activo:
        continue
    if ic in MOCK_INGREDIENTES:
        mapa_mock_activo[ic] = MOCK_INGREDIENTES[ic]
        mapa_mock_orig[io]   = MOCK_INGREDIENTES[ic]
print(f"       → {len(mapa_mock_activo)} mocks: {list(mapa_mock_activo.keys())}")

mapa_interceptados: dict[str, str] = {
    **mapa_basic_activo, **mapa_default_activo, **mapa_mock_activo,
}
ings_interceptados_orig: set[str] = set(
    {**mapa_basic_orig, **mapa_default_orig, **mapa_mock_orig}.keys()
)

# ── FIX-A: Excluir interceptados del catálogo fuzzy ───────────────────────
cat_ing_tokens_todos = [clean_tokens(ic) for ic in cat_ing_limpio]
tokens_interceptados: set[str] = set(clean_tokens(ic) for ic in mapa_interceptados.keys())
ics_interceptados: set[str] = set(mapa_interceptados.keys())

cat_ing_limpio_fuzzy, cat_ing_tokens_fuzzy, cat_ing_orig_fuzzy = [], [], []
for ic, it, io in zip(cat_ing_limpio, cat_ing_tokens_todos, cat_ing_orig):
    if ic in ics_interceptados or it in tokens_interceptados:
        continue
    cat_ing_limpio_fuzzy.append(ic)
    cat_ing_tokens_fuzzy.append(it)
    cat_ing_orig_fuzzy.append(io)

print(f"\n  [FIX-A] Catálogo fuzzy: {len(cat_ing_tokens_todos)} → "
      f"{len(cat_ing_tokens_fuzzy)} "
      f"({len(cat_ing_tokens_todos)-len(cat_ing_tokens_fuzzy)} excluidos)")

# ── Paso A: Fuzzy Match ────────────────────────────────────────────────────
print("  [A] Fuzzy matching...")
matches_recetas = fuzzy_match_serie(
    df_alimentos["alimento_tokens"], cat_ing_tokens_fuzzy, SCORE_MIN_ES,
)
mapa_token_a_ic_fuzzy: dict[str, str] = {}
for ic, it in zip(cat_ing_limpio_fuzzy, cat_ing_tokens_fuzzy):
    if it not in mapa_token_a_ic_fuzzy:
        mapa_token_a_ic_fuzzy[it] = ic

tabla1 = df_alimentos[["alimento", "nombre_en_ingles", "alimento_clean"]].copy()
tabla1["ingredient_match"] = matches_recetas["texto_match"].map(
    lambda x: mapa_ing.get(mapa_token_a_ic_fuzzy.get(x, x)) if x else None
)
tabla1["score_receta"] = matches_recetas["score_match"].replace(0.0, np.nan)
tabla1["en_recetas"]   = tabla1["ingredient_match"].notna()
tabla1["metodo_t1"]    = tabla1["en_recetas"].map({True: "Fuzzy Match", False: "Sin Match"})
n_fuzzy = int(tabla1["en_recetas"].sum())
print(f"       → {n_fuzzy} matches ({100*n_fuzzy/len(tabla1):.1f}%)")

# ── FIX-B: Invalidar compuestos que robaron interceptados ─────────────────
n_invalidados = 0
for idx in tabla1[tabla1["en_recetas"]].index:
    ing_orig = tabla1.at[idx, "ingredient_match"]
    if ing_orig not in ings_interceptados_orig:
        continue
    if _candidato_es_compuesto(limpiar_texto(tabla1.at[idx, "alimento"])):
        tabla1.at[idx, "ingredient_match"] = None
        tabla1.at[idx, "score_receta"]      = np.nan
        tabla1.at[idx, "en_recetas"]        = False
        tabla1.at[idx, "metodo_t1"]         = "Sin Match"
        n_invalidados += 1
if n_invalidados:
    print(f"  [FIX-B] {n_invalidados} matches compuesto→interceptado invalidados")

# ── Metadata de recetas ───────────────────────────────────────────────────
recetas_meta = (
    df_recetas.groupby("ingredient_clean")
    .agg(
        num_recetas        =("title", "nunique"),
        recetas_que_lo_usan=("title", lambda x: " | ".join(sorted(x.unique())[:3])),
    )
    .reset_index()
)
recetas_meta["ingredient_orig"] = recetas_meta["ingredient_clean"].map(mapa_ing)
mapa_meta = (
    recetas_meta.dropna(subset=["ingredient_orig"])
    .set_index("ingredient_orig")[["num_recetas", "recetas_que_lo_usan"]]
    .to_dict("index")
)
tabla1["num_recetas"] = tabla1["ingredient_match"].map(
    lambda x: mapa_meta[x]["num_recetas"] if x in mapa_meta else np.nan
)
tabla1["recetas_que_lo_usan"] = tabla1["ingredient_match"].map(
    lambda x: mapa_meta[x]["recetas_que_lo_usan"] if x in mapa_meta else None
)

# ── FIX-C: Inyectar interceptados en tabla1 ───────────────────────────────
print("  [FIX-C] Inyectando interceptados...")
df_alimentos_sub = df_alimentos[["alimento", "alimento_clean"]].copy()
n_inyectados_csv, n_inyectados_staple = 0, 0

for ic, nombre_homologado in mapa_interceptados.items():
    io = mapa_ing.get(ic)
    if io is None:
        continue
    metodo_intercepcion = (
        "Interceptado-Staple [R4]"  if ic in mapa_basic_activo  else
        "Interceptado-Default [R1]" if ic in mapa_default_activo else
        "Interceptado-Mock"
    )
    num_r     = mapa_meta.get(io, {}).get("num_recetas", np.nan)
    recetas_r = mapa_meta.get(io, {}).get("recetas_que_lo_usan", None)
    nombre_clean = limpiar_texto(nombre_homologado)
    fila_csv     = df_alimentos[df_alimentos["alimento_clean"] == nombre_clean]
    if not fila_csv.empty:
        idx_csv = fila_csv.index[0]
        tabla1.at[idx_csv, "ingredient_match"]   = io
        tabla1.at[idx_csv, "score_receta"]        = np.nan
        tabla1.at[idx_csv, "en_recetas"]          = True
        tabla1.at[idx_csv, "metodo_t1"]           = metodo_intercepcion
        tabla1.at[idx_csv, "num_recetas"]         = num_r
        tabla1.at[idx_csv, "recetas_que_lo_usan"] = recetas_r
        n_inyectados_csv += 1
    else:
        nueva_fila = {
            "alimento": nombre_homologado, "nombre_en_ingles": "",
            "ingredient_match": io, "score_receta": np.nan,
            "en_recetas": True, "metodo_t1": metodo_intercepcion,
            "num_recetas": num_r, "recetas_que_lo_usan": recetas_r,
        }
        tabla1 = pd.concat([tabla1, pd.DataFrame([nueva_fila])], ignore_index=True)
        n_inyectados_staple += 1
print(f"       → {n_inyectados_csv} desde CSV + {n_inyectados_staple} virtuales")

# ── Paso B: Substring Fallback ────────────────────────────────────────────
print("  [B] Substring Fallback...")
ings_matcheados = pd.DataFrame({
    "ingredient_clean": [
        limpiar_texto(v)
        for v in tabla1.loc[tabla1["en_recetas"], "ingredient_match"].dropna()
    ]
}).drop_duplicates()

ings_sin_match = (
    df_recetas[["ingredient", "ingredient_clean", "form_clean"]]
    .drop_duplicates(subset="ingredient_clean")
    .merge(ings_matcheados, on="ingredient_clean", how="left", indicator=True)
    .query('_merge == "left_only"')
    .drop(columns=["_merge"])
    .reset_index(drop=True)
)
print(f"       → {len(ings_sin_match)} ingredientes sin match fuzzy")

mapa_substring_lista: dict[str, list[tuple[int, str]]] = {}
for _, row in ings_sin_match.iterrows():
    ic = row["ingredient_clean"]
    if ic in mapa_interceptados:
        continue
    resultado = buscar_por_subcadena(ic, row["form_clean"], df_alimentos_sub)
    if resultado:
        if resultado not in mapa_substring_lista:
            mapa_substring_lista[resultado] = []
        mapa_substring_lista[resultado].append((len(ic), ic))

mapa_inv_substring: dict[str, str] = {
    alimento_orig: max(candidatos, key=lambda t: t[0])[1]
    for alimento_orig, candidatos in mapa_substring_lista.items()
}
print(f"       → {len(mapa_inv_substring)} alimentos resueltos por subcadena")

n_substring_nuevos = 0
for idx in tabla1[~tabla1["en_recetas"]].index:
    alimento_val = tabla1.at[idx, "alimento"]
    if alimento_val not in mapa_inv_substring:
        continue
    ic_ganador = mapa_inv_substring[alimento_val]
    fila_ing   = ings_sin_match[ings_sin_match["ingredient_clean"] == ic_ganador]
    if fila_ing.empty:
        continue
    ing_orig = fila_ing.iloc[0]["ingredient"]
    tabla1.at[idx, "ingredient_match"]   = ing_orig
    tabla1.at[idx, "score_receta"]        = np.nan
    tabla1.at[idx, "en_recetas"]          = True
    tabla1.at[idx, "metodo_t1"]           = "Substring Fallback"
    if ing_orig in mapa_meta:
        tabla1.at[idx, "num_recetas"]         = mapa_meta[ing_orig]["num_recetas"]
        tabla1.at[idx, "recetas_que_lo_usan"] = mapa_meta[ing_orig]["recetas_que_lo_usan"]
    n_substring_nuevos += 1

# ── Completar resolver_ingrediente con Prioridad 4 (fuzzy/substring) ──────
# Construir mapa de resultados fuzzy/substring para ingredientes no-interceptados
_mapa_fuzzy: dict[str, str] = {}
for _, row in tabla1[tabla1["en_recetas"]].iterrows():
    io   = row["ingredient_match"]
    alim = row["alimento"]
    if not io or not alim or str(alim) == "nan":
        continue
    ic1 = limpiar_texto(io)
    ic2 = aplicar_sinonimos(ic1)
    ic3 = clean_tokens(ic2)
    en_dic = (any(k in BASIC_INGREDIENTS for k in [ic2, ic1, ic3]) or
              any(k in CULINARY_DEFAULTS  for k in [ic2, ic1, ic3]) or
              any(k in MOCK_INGREDIENTES  for k in [ic2, ic1, ic3]))
    if not en_dic:
        _mapa_fuzzy[io] = alim


def resolver_ingrediente(ing_raw: str) -> str | None:  # noqa: F811 — redefinición intencional
    """
    Versión final con las 4 prioridades completas.
    Se redefine aquí para tener acceso a _mapa_fuzzy (disponible solo
    después del fuzzy/substring). Prioridad: Basic > Default > Mock > Fuzzy.
    """
    if not ing_raw:
        return None
    ic1 = limpiar_texto(ing_raw)
    ic2 = aplicar_sinonimos(ic1)
    ic3 = clean_tokens(ic2)
    for k in [ic2, ic1, ic3]:
        if k in BASIC_INGREDIENTS:
            return BASIC_INGREDIENTS[k]
    for k in [ic2, ic1, ic3]:
        if k in CULINARY_DEFAULTS:
            return CULINARY_DEFAULTS[k]
    for k in [ic2, ic1, ic3]:
        if k in MOCK_INGREDIENTES:
            return MOCK_INGREDIENTES[k]
    for k in [ing_raw, ing_raw.lower(), ic1, ic2, ic3]:
        if k in _mapa_fuzzy:
            return _mapa_fuzzy[k]
    return None


# ── [FIX-2] Restructurar tabla1: una fila por ingrediente ─────────────────
tabla1.drop(columns=["alimento_clean"], errors="ignore", inplace=True)

filas_homologacion = []
for ing_orig in sorted(set(df_recetas["ingredient"].dropna().tolist())):
    ic1 = limpiar_texto(ing_orig)
    ic2 = aplicar_sinonimos(ic1)
    ic3 = clean_tokens(ic2)
    hom = resolver_ingrediente(ing_orig)
    metodo = (
        "Staple [R4]"       if any(k in BASIC_INGREDIENTS for k in [ic2, ic1, ic3]) else
        "Default [R1]"      if any(k in CULINARY_DEFAULTS  for k in [ic2, ic1, ic3]) else
        "Mock"              if any(k in MOCK_INGREDIENTES   for k in [ic2, ic1, ic3]) else
        "Fuzzy / Substring" if hom else
        "Sin Match"
    )
    recetas_del_ing = (
        df_recetas[df_recetas["ingredient"] == ing_orig]["title"]
        .dropna().unique().tolist()
    )
    filas_homologacion.append({
        "ingredient"          : ing_orig,
        "ingredient_clean"    : ic2,
        "alimento_homologado" : hom,
        "metodo"              : metodo,
        "num_recetas"         : len(recetas_del_ing) or None,
        "recetas_que_lo_usan" : " | ".join(sorted(recetas_del_ing)[:3]) or None,
    })

tabla1 = pd.DataFrame(filas_homologacion)
n_con_hom = tabla1["alimento_homologado"].notna().sum()
n_sin_hom  = tabla1["alimento_homologado"].isna().sum()

print(f"\n  ✅ Tabla 1 ({len(tabla1)} ingredientes únicos)")
print(f"       Con alimento_homologado : {n_con_hom}")
print(f"       Sin Match               : {n_sin_hom}")

# ── Reporte de cobertura ──────────────────────────────────────────────────
print("\n" + "=" * 68)
print("REPORTE — Cobertura de Ingredientes por Receta")
print("=" * 68)

total_por_receta = (
    df_recetas.groupby(["id", "title"])
    .agg(total_ingredientes=("ingredient", "nunique"))
    .reset_index()
    .rename(columns={"id": "id_receta", "title": "titulo_receta"})
)
ings_con_hom = set(
    tabla1.loc[tabla1["alimento_homologado"].notna(), "ingredient"]
    .str.lower().str.strip()
)
df_recetas["hizo_match"] = df_recetas["ingredient"].str.lower().str.strip().isin(ings_con_hom)
matcheados_por_receta = (
    df_recetas[df_recetas["hizo_match"]]
    .groupby(["id", "title"])
    .agg(ingredientes_matcheados=("ingredient", "nunique"))
    .reset_index()
    .rename(columns={"id": "id_receta", "title": "titulo_receta"})
)
cobertura_recetas = pd.merge(
    total_por_receta, matcheados_por_receta,
    on=["id_receta", "titulo_receta"], how="left",
)
cobertura_recetas["ingredientes_matcheados"] = (
    cobertura_recetas["ingredientes_matcheados"].fillna(0).astype(int)
)
cobertura_recetas["pct_cobertura"] = (
    cobertura_recetas["ingredientes_matcheados"]
    / cobertura_recetas["total_ingredientes"] * 100
).round(1)
recetas_completas = (
    cobertura_recetas[
        cobertura_recetas["ingredientes_matcheados"] == cobertura_recetas["total_ingredientes"]
    ]
    .sort_values("total_ingredientes", ascending=False)
    .reset_index(drop=True)
)
total_recetas_evaluadas = len(total_por_receta)
total_recetas_completas = len(recetas_completas)
print(f"  Total de recetas evaluadas       : {total_recetas_evaluadas}")
print(f"  Recetas con 100% de ingredientes : {total_recetas_completas} "
      f"({100*total_recetas_completas/total_recetas_evaluadas:.1f}%)")
pd.set_option("display.max_colwidth", 45)
pd.set_option("display.width", 200)
print(recetas_completas[["id_receta", "titulo_receta", "total_ingredientes"]].head(10)
      .to_string(index=False))


# ══════════════════════════════════════════════════════════════════════════════
# 6. TABLA 2 — ALIMENTOS vs. DENSIDADES
# ══════════════════════════════════════════════════════════════════════════════

print("\n" + "=" * 68)
print("TABLA 2 — Alimentos vs. Densidades  [Árbol de 4 niveles]")
print("=" * 68)

tabla2 = df_alimentos[[
    "alimento", "nombre_en_ingles", "categoria", "subcategoria",
    "alimento_clean", "nombre_en_clean", "alimento_generico", "nombre_en_generico"
]].copy()
tabla2["densidad_final_g_ml"] = pd.array([np.nan] * len(tabla2), dtype="Float64")
tabla2["nombre_homologado"]   = pd.array([None]   * len(tabla2), dtype=object)
tabla2["score_match"]         = pd.array([np.nan] * len(tabla2), dtype="Float64")
tabla2["fuente_catalogo"]     = "—"
tabla2["metodo_asignacion"]   = "Sin Match"

print("\n  ┌─ NIVEL 1: Match Directo ────────────────────────────────────────")
n1a = aplicar_nivel_fuzzy(tabla2, "alimento_clean", cat_bit_es_lim, cat_bit_es_orig,
    lambda i: df_bitacora.loc[i, "densidad_g_ml"],
    SCORE_MIN_ES, "Nacional-ES", "Nivel 1: Match Directo (Nacional-ES)")
print(f"  │  [1a] Nacional-ES  → {n1a:>4} matches")
n1b = aplicar_nivel_fuzzy(tabla2, "nombre_en_clean", cat_bit_en_lim, cat_bit_en_orig,
    lambda i: df_bitacora.loc[i, "densidad_g_ml"],
    SCORE_MIN_EN, "Nacional-EN", "Nivel 1: Match Directo (Nacional-EN)")
print(f"  │  [1b] Nacional-EN  → {n1b:>4} matches")
n1c = aplicar_nivel_fuzzy(tabla2, "nombre_en_clean", cat_fao_lim, cat_fao_orig,
    lambda i: df_fao.loc[i, "density_g_ml"],
    SCORE_MIN_EN, "FAO-EN", "Nivel 1: Match Directo (FAO-EN)")
print(f"  │  [1c] FAO-EN       → {n1c:>4} matches")
print(f"  └─ Subtotal → {n1a+n1b+n1c:>4} | "
      f"Pendientes: {(tabla2['metodo_asignacion']=='Sin Match').sum()}")

print("\n  ┌─ NIVEL 2: Match sin Marcas ─────────────────────────────────────")
n2a = aplicar_nivel_fuzzy(tabla2, "alimento_generico", cat_bit_es_lim, cat_bit_es_orig,
    lambda i: df_bitacora.loc[i, "densidad_g_ml"],
    SCORE_MIN_GEN, "Nacional-ES", "Nivel 2: Match sin Marcas (Nacional-ES)")
print(f"  │  [2a] Nacional-ES  → {n2a:>4} matches")
n2b = aplicar_nivel_fuzzy(tabla2, "nombre_en_generico", cat_bit_en_lim, cat_bit_en_orig,
    lambda i: df_bitacora.loc[i, "densidad_g_ml"],
    SCORE_MIN_GEN, "Nacional-EN", "Nivel 2: Match sin Marcas (Nacional-EN)")
print(f"  │  [2b] Nacional-EN  → {n2b:>4} matches")
n2c = aplicar_nivel_fuzzy(tabla2, "nombre_en_generico", cat_fao_lim, cat_fao_orig,
    lambda i: df_fao.loc[i, "density_g_ml"],
    SCORE_MIN_GEN, "FAO-EN", "Nivel 2: Match sin Marcas (FAO-EN)")
print(f"  │  [2c] FAO-EN       → {n2c:>4} matches")
print(f"  └─ Subtotal → {n2a+n2b+n2c:>4} | "
      f"Pendientes: {(tabla2['metodo_asignacion']=='Sin Match').sum()}")

print("\n  ┌─ NIVEL 3: Promedio Subcategoría/Categoría ──────────────────────")
resueltos = tabla2["metodo_asignacion"] != "Sin Match"
promedio_subcat = (tabla2[resueltos & (tabla2["subcategoria"] != "")]
    .groupby(["categoria", "subcategoria"])["densidad_final_g_ml"].mean())
promedio_cat = tabla2[resueltos].groupby("categoria")["densidad_final_g_ml"].mean()
n3 = 0
for idx in tabla2[tabla2["metodo_asignacion"] == "Sin Match"].index:
    cat, subcat = tabla2.at[idx, "categoria"], tabla2.at[idx, "subcategoria"]
    dens = np.nan
    if subcat and (cat, subcat) in promedio_subcat.index:
        dens = float(promedio_subcat.loc[(cat, subcat)])
    if np.isnan(dens) and cat in promedio_cat.index:
        dens = float(promedio_cat.loc[cat])
    if not np.isnan(dens):
        tabla2.at[idx, "densidad_final_g_ml"] = dens
        tabla2.at[idx, "nombre_homologado"]   = f"[Promedio {subcat or cat}]"
        tabla2.at[idx, "score_match"]         = np.nan
        tabla2.at[idx, "fuente_catalogo"]     = "Imputado"
        tabla2.at[idx, "metodo_asignacion"]   = "Nivel 3: Promedio Subcategoría"
        n3 += 1
print(f"  │  Imputados → {n3:>4}")
print(f"  └─ Pendientes: {(tabla2['metodo_asignacion']=='Sin Match').sum()}")

print("\n  ┌─ NIVEL 4: Regla Bebidas ────────────────────────────────────────")
patron_bebida = re.compile(
    "|".join(re.escape(p) for p in PALABRAS_BEBIDA), flags=re.IGNORECASE
)
n4 = 0
for idx in tabla2[tabla2["metodo_asignacion"] == "Sin Match"].index:
    cat      = tabla2.at[idx, "categoria"]
    alimento = tabla2.at[idx, "alimento"]
    if "100 ml" in cat.lower() or patron_bebida.search(cat) or patron_bebida.search(alimento):
        tabla2.at[idx, "densidad_final_g_ml"] = DENSIDAD_BEBIDA_DEFAULT
        tabla2.at[idx, "nombre_homologado"]   = "[Regla bebida: 1.0 g/ml]"
        tabla2.at[idx, "score_match"]         = np.nan
        tabla2.at[idx, "fuente_catalogo"]     = "Regla Física"
        tabla2.at[idx, "metodo_asignacion"]   = "Nivel 4: Regla Bebida"
        n4 += 1
print(f"  │  Aplicados → {n4:>4}")
print(f"  └─ Sin resolver: {(tabla2['metodo_asignacion']=='Sin Match').sum()}")

tabla2.drop(columns=["alimento_clean", "nombre_en_clean",
                     "alimento_generico", "nombre_en_generico"], inplace=True)
cols_t2 = ["alimento", "nombre_en_ingles", "categoria", "subcategoria",
           "nombre_homologado", "densidad_final_g_ml",
           "fuente_catalogo", "score_match", "metodo_asignacion"]
tabla2 = tabla2[[c for c in cols_t2 if c in tabla2.columns]]
total_resueltos = (tabla2["metodo_asignacion"] != "Sin Match").sum()
print(f"\n  Cobertura Tabla 2: {total_resueltos} / {len(tabla2)} "
      f"({100*total_resueltos/len(tabla2):.1f}%)")


# ══════════════════════════════════════════════════════════════════════════════
# 9. EXPORTAR
# ══════════════════════════════════════════════════════════════════════════════

tabla1.to_csv(DATA_DIR / "homologacion_alimentos_recetas.csv",    index=False, encoding="utf-8-sig")
tabla2.to_csv(DATA_DIR / "homologacion_alimentos_densidades.csv", index=False, encoding="utf-8-sig")

# ── Exportar mapa robusto (todas las variantes de clave) ─────────────────
mapa_robusto: dict[str, str] = {}
for ing_orig in set(df_recetas["ingredient"].dropna().tolist()):
    hom = resolver_ingrediente(ing_orig)
    if hom:
        ic1 = limpiar_texto(ing_orig)
        ic2 = aplicar_sinonimos(ic1)
        ic3 = clean_tokens(ic2)
        for variante in [ing_orig, ing_orig.lower(), ic1, ic2, ic3]:
            if variante:
                mapa_robusto[variante] = hom

# Se ordenan las claves para que el fichero sea idéntico entre ejecuciones
# (el orden de inserción depende del recorrido de las colecciones de origen).
with open(DATA_DIR / "mapa_ingredient_homologado.json", "w", encoding="utf-8") as f:
    json.dump(dict(sorted(mapa_robusto.items())), f, ensure_ascii=False, indent=2)

# ── [FIX-3] Enriquecer JSON de recetas directamente ──────────────────────
recetas_enriquecidas = []
n_homologados, n_nulos = 0, 0

for receta in recetas_raw:
    receta_copia = {k: v for k, v in receta.items() if k != "ingredients"}
    ingredientes_enriquecidos = []
    for ing_obj in receta.get("ingredients", []):
        ing_obj_copia = dict(ing_obj)
        hom = resolver_ingrediente(ing_obj.get("ingredient", ""))
        ing_obj_copia["alimento_homologado"] = hom
        n_homologados += 1 if hom else 0
        n_nulos       += 0 if hom else 1
        ingredientes_enriquecidos.append(ing_obj_copia)
    receta_copia["ingredients"] = ingredientes_enriquecidos
    recetas_enriquecidas.append(receta_copia)

with open(DATA_DIR / "EcuadorianRecipes_homologado.json", "w", encoding="utf-8") as f:
    json.dump(recetas_enriquecidas, f, ensure_ascii=False, indent=4)

total_ings = n_homologados + n_nulos
print("\n" + "=" * 68)
print("✅ Archivos exportados:")
print("   → data/homologacion_alimentos_recetas.csv      (por ingrediente)")
print("   → data/homologacion_alimentos_densidades.csv")
print("   → data/mapa_ingredient_homologado.json")
print("   → data/EcuadorianRecipes_homologado.json       (JSON con alimento_homologado)")
print(f"      Homologados: {n_homologados}/{total_ings} "
      f"({100*n_homologados/max(total_ings,1):.1f}%)")
print(f"      Sin match  : {n_nulos}")
print("=" * 68) 