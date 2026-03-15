"""
homologacion_densidades.py  — v3
==============================================================================
Cascada de prioridades:
  1. USFQ  (bitácora nacional ecuatoriana) — match ES + EN
  2. GABAS (MSP Ecuador 2018)              — densidad calculada de medidas de cocina
  3. FAO   (internacional)                 — match EN
  4. Imputación fina por subcategoría USFQ + subtipos propios de categoría

Correcciones acumuladas:
  v2-FIX-1 · SCORE_USFQ_EN 73→82
  v2-FIX-2 · Veto semántico inteligente
  v2-FIX-3 · Eliminación de duplicados

  v3-FIX-1 · EXCEPCIONES_FORZADAS: 7 alimentos forzados a imputación
  v3-FIX-2 · SCORE_FAO 73→76
  v3-FIX-3 · Reclasificación Snacks en imputación (bebidas/chicharrones/salsas)

  v3-FIX-4 · Subdivisión en subtipos para mejorar la imputación y el análisis
             de sensibilidad en 4 categorías heterogéneas:
             • Cereales → granos/harinas · panes/preparados · tubérculos · plátanos
             • Frutas   → frescas · procesadas · deshidratadas
             • Azúcares → helados · chocolates en polvo · mieles/mermeladas ·
                          azúcares/panelas · edulcorantes · confitería y otros
             • Lácteos  → fluidos · cremas · polvo · quesos · yogures

  v3-FIX-7 · Subdivisión adicional en 3 categorías de riesgo alto/moderado
             (motivada por análisis de sensibilidad: riesgo reducido por homogeneidad):
             • Cereales - tubérculos → crudos · cocidos · harinas y almidones
             • Frutas - procesadas   → jugos y zumos · pulpas · frutas en almíbar
             • Lácteos - quesos      → frescos/ricotta (1.8-2.0) · maduros (0.9-1.3) ·
                                       cremas y blandos (1.0)

Archivos requeridos (en data/):
  alimentos.csv · bitacora_USFQ.csv · bitacoraGABA.csv · bitacora_FAO.csv

Salida:
  data/homologacion_densidades.csv          (con ic95_bajo, ic95_alto, mae_loo)
  data/reporte_sensibilidad_densidades.csv  (tabla por categoría/subtipo)
==============================================================================
"""

from pathlib import Path
import re
import numpy as np
import pandas as pd
from unidecode import unidecode
from rapidfuzz import fuzz
# Rutas resueltas a partir de la ubicación de este fichero, para que el
# script funcione sin depender del directorio de trabajo actual.
DATA_DIR = Path(__file__).resolve().parents[2] / "data"

# ══════════════════════════════════════════════════════════════════════════════
# 1. CONFIGURACIÓN
# ══════════════════════════════════════════════════════════════════════════════

SCORE_USFQ_ES = 78
SCORE_USFQ_EN = 82   # v2-FIX-1: subido de 73
SCORE_GABAS   = 78
SCORE_FAO     = 76   # v3-FIX-2: subido de 73

VOLUMENES_ML: dict[str, float] = {
    "vaso de 7 onzas": 207.0,
    "taza"           : 240.0,
    "cucharada"      : 15.0,
    "cucharadita"    : 5.0,
}

FRACCIONES: dict[str, float] = {
    "1/4": 0.25, "1/3": 0.333, "1/2": 0.5,
    "2/3": 0.667, "3/4": 0.75,
    "1": 1.0, "2": 2.0, "3": 3.0, "4": 4.0, "5": 5.0, "6": 6.0,
}

MAPEO_CAT_CSV_A_SUBCAT_USFQ: dict[str, list[str]] = {
    "Cereales, tubérculos y plátanos": ["Cereales y derivados", "Tubérculos y Plátanos"],
    "Frutas"                         : ["Frutas"],
    "Vegetales"                      : ["Vegetales"],
    "Leguminosas"                    : ["Leguminosas y semillas"],
    "Carnes y embutidos"             : ["Carnes, pescados y huevos", "Embutidos", "Otros: vísceras"],
    "Pescados y mariscos"            : ["Pescados y mariscos", "Carnes, pescados y huevos"],
    "Lácteos"                        : ["Lácteos", "Fórmulas lácteas"],
    "Grasas y frutos secos"          : ["Grasas", "Semillas"],
    "Azúcares"                       : ["Azúcares", "Especias Dulces"],
    "Snacks"                         : ["Preparaciones", "Cereales y derivados"],
    "Alimentos expresados en 100 ml" : ["Bebidas no carbonatadas", "Bebidas carbonatadas", "Preparaciones"],
}

_TOKENS_CRUDO  = {"crudo","cruda","crudos","crudas","fresco","fresca","frescos","frescas","raw"}
_TOKENS_COCIDO = {"cocido","cocida","cocidos","cocidas","hervido","hervida","frito","frita",
                  "asado","asada","preparado","preparada","enlatado","enlatada"}

_VETO_STOPWORDS: set[str] = {
    "de","del","la","el","los","las","un","una","con","sin","al","por",
    "en","y","o","a","e","crudo","cruda","crudos","crudas","cocido","cocida",
    "cocidos","cocidas","fresco","fresca","frescos","frescas","entero","entera",
    "molido","molida","asado","asada","frito","frita","hervido","hervida",
    "pelado","pelada","natural","regular","comun","promedio","tipo","sabor",
    "seco","seca","tostado","tostada","polvo","fluida","bajo","baja",
    "enteras","enteros","secos","secas","deshidratado","deshidratada",
    "enlatado","enlatada","escurrido","escurrida","cascara","piel","hueso",
    "grasa","sal",
}
_VETO_SCORE_LIBRE = 90

# v3-FIX-1
EXCEPCIONES_FORZADAS: set[str] = {
    # Originales v3-FIX-1
    "harina de amaranto camari",
    "harina de arveja seca",
    "semillas de sambo enteras camari",
    "semillas de ajonjoli enteras secas",
    "mantequilla de mani con sal",
    "huevo de codorniz entero fresco crudo",
    "huevo de gallina entero crudo",
    # v3-FIX-6: Falsos positivos detectados en revisión manual del CSV
    # -- Leguminosa matcheó con cereal por token "cocido con sal"
    "chocho cocido con sal",
    # -- Pescado matcheó con aceite por token "girasol"
    "atun lomitos en aceite girasol isabel",
    # -- Café en categoría Snacks — debe imputarse como bebida
    "cafe sin azucar",
    # -- Corte de carne distinto: rabo/cola ≠ costilla
    "cerdo cola o rabo cocido",
    # -- Parte de pollo distinta: muslo ≠ ala (1.320 g/ml incorrecto)
    "pollo muslos sin piel a la parrilla crudo",
    # -- Salsa de queso matcheó con ketchup por token "salsa"
    "salsa sabor a queso gustadina",
    "salsa sabor a queso nacho",
    # -- Arrope/mermelada matchearon con fruta fresca (error de subtipo)
    "arrope de mora grand mother",
    "mermelada de cereza sin azucar",
    "mermelada de uvilla sierra negra",
    "uvilla deshidratada promedio",
    "uvilla deshidratada incas treasure",
    # -- Pasta de espinaca matcheó con espinaca cocida por EN (1.113 incorrecto)
    "pasta fideo spaghetti de espinaca cocida",
    # -- Bebida en polvo ≠ jugo líquido (densidades incomparables)
    "bebida en polvo jugo de naranja naranjaya",
    # -- Fruta procesada cayó en subtipo fresco (densidad incorrecta)
    "guayaba en almibar pacha",
    "dulce de guayaba promedio",
    # -- Helado matcheó con crema de leche por tokens "leche" y "crema"
    "helado de crema leche con cholate los coqueiros",
}

# v3-FIX-5: Densidades verificadas en fuentes oficiales — se aplican directamente,
# saltando toda la cascada de matching e imputación.
# Clave: nombre limpiado (limpiar_texto); Valor: (densidad_g_ml, fuente_label)
# v3-FIX-5: Densidades verificadas en fuentes oficiales.
# Clave: nombre limpiado con limpiar_texto(); Valor: (densidad_g_ml, fuente_label)
# Estas entradas saltean TODA la cascada de matching e imputación.
DENSIDADES_VERIFICADAS: dict[str, tuple[float, str]] = {
    # Aguamiel de agave — fuente oficial
    "aguamiel de agave fresca": (
        1.0226,
        "Fuente oficial (1 ml = 1.0226 g)"
    ),
    # Azúcar morena — USDA FoodData Central SR Legacy FDC-ID:168833
    # Taza compactada (packed): 220g/240ml = 0.917 g/ml
    # Taza suelta (unpacked):   145g/240ml = 0.604 g/ml
    # Se usa 0.92 (compactada) como valor representativo para cocina:
    # en recetas ecuatorianas el azúcar morena se mide suelta pero compactada
    # al llenar la taza, lo que corresponde al modo "packed" del USDA.
    "azucar morena granulada": (
        0.92, "USDA FoodData Central SR Legacy FDC-ID:168833 — 1 taza compactada: 220g/240ml"),
    "azucar morena granulada san carlos": (
        0.92, "USDA FoodData Central SR Legacy FDC-ID:168833 — 1 taza compactada: 220g/240ml"),
    "azucar morena la troncal": (
        0.92, "USDA FoodData Central SR Legacy FDC-ID:168833 — 1 taza compactada: 220g/240ml"),
    "azucar morena supermaxi": (
        0.92, "USDA FoodData Central SR Legacy FDC-ID:168833 — 1 taza compactada: 220g/240ml"),
    "azucar morena sin sulfitar schullo": (
        0.92, "USDA FoodData Central SR Legacy FDC-ID:168833 — 1 taza compactada: 220g/240ml"),
    # Sal de mesa — USDA FoodData Central FDC-ID:2047
    # 1 taza=292g/240ml=1.217, 1 cucharadita=6g/5ml=1.200, 1 cucharada=18g/15ml=1.200
    # Promedio de 3 medidas estandar (excluida pizca por imprecision): 1.206 → redondeado 1.20
    "sal de mesa": (
        1.20, "USDA FoodData Central FDC-ID:2047 — promedio taza/cucharadita/cucharada: 1.20 g/ml"),
}

# v3-FIX-3
_SNACK_BEBIDA_KW  = frozenset(["bebida","limonada","suntea","clight","tang","alme","legz",
                                "sanna","naranjaya","horchata","refresco","jugo polvo","cafe"])
_SNACK_CHICHA_KW  = frozenset(["chicha"])
_SNACK_CHICHARRON = "chicharr"
_SNACK_SALSA_KW   = frozenset(["salsa","guacamole","aderezo"])


# ══════════════════════════════════════════════════════════════════════════════
# 2. FUNCIONES DE LIMPIEZA
# ══════════════════════════════════════════════════════════════════════════════

def limpiar_texto(texto) -> str:
    if not isinstance(texto, str) or not texto.strip():
        return ""
    t = unidecode(texto).lower().strip()
    t = re.sub(r"[^a-z0-9\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()

_STOP_MARCAS = re.compile(
    "|".join([
        r"supermaxi", r"kellogg?'?s?", r"quaker\b", r"nestle\b", r"maggi\b",
        r"nutella\b", r"real\b", r"schullo", r"mcdougal", r"valdez",
        r"la\s+vaquita", r"el\s+rodeo", r"san\s+carlos", r"la\s+troncal",
        r"gustadina", r"sumesa", r"supan", r"bimbo", r"inalecsa",
        r"royal\b", r"la\s+universal", r"confiteca", r"ferrero\b", r"arcor\b",
        r"sabor\s+a(\s+\w+){0,3}", r"con\s+sabor(\s+a)?",
        r"larga\s+vida(\s+uht)?", r"ultrapasteurizada", r"pasteurizada",
        r"deslactosada", r"sin\s+colorantes", r"sin\s+azucar",
        r"con\s+vitaminas?\s+[a-z0-9\s,y]+", r"con\s+minerales",
        r"endulzad[oa]\s+con\s+\w+", r"\boriginal\b", r"promedio",
    ]),
    flags=re.IGNORECASE | re.UNICODE,
)

def limpiar_marcas(texto_limpio: str) -> str:
    if not texto_limpio:
        return ""
    return re.sub(r"\s+", " ", _STOP_MARCAS.sub(" ", texto_limpio)).strip()

def parsear_volumen_ml(medida: str) -> float | None:
    if not isinstance(medida, str):
        return None
    m = medida.lower().strip()
    for nombre_vol, ml_unitario in VOLUMENES_ML.items():
        if nombre_vol in m:
            parte = m.split(nombre_vol)[0].strip()
            factor = next((v for k, v in FRACCIONES.items() if k in parte), None)
            if factor is None:
                n = re.search(r"(\d+)", parte)
                factor = float(n.group(1)) if n else 1.0
            return round(factor * ml_unitario, 4)
    return None


# ══════════════════════════════════════════════════════════════════════════════
# 3. FUNCIONES DE SUBTIPO (para análisis de sensibilidad e imputación fina)
# ══════════════════════════════════════════════════════════════════════════════

def subtipo_cereal(nombre: str) -> str:
    """5 grupos: plátanos > tubérculos (3 sub) > panes/preparados > granos/harinas
    v3-FIX-7: tubérculos subdivididos en crudos / cocidos / harinas y almidones
    """
    n = nombre.lower()
    if any(x in n for x in ["plátano","platano","guineo","maduro","verde","maqueno",
                              "patacon","chifle","tostón","toston","emborrajado"]):
        return "Cereales - plátanos"
    # ── panes/preparados ANTES de tubérculos para evitar falsos positivos ───
    if any(x in n for x in ["pan ","pan,","galleta","pasta","fideo","cereal desayuno",
                              "spaghetti","spaguetti","pizza","tamal","tortilla","humita",
                              "quimbolito","empanada","brazo gitano","chibil","cous",
                              "granola en barra","tapioca"]):
        return "Cereales - panes y preparados"
    # ── v3-FIX-7: subdivisión de tubérculos ─────────────────────────────────
    _KW_TUBERCULO = ["papa","camote","yuca","oca","melloco","olluco","mashua",
                     "achira","ñame","zanahoria blanca","yuquitas"]
    _KW_HARINA_TUB = ["harina de camote","harina de yuca","harina de flecha",
                      "almidón de yuca","almidón, de yuca","almidón de achira",
                      "pan de yuca","pan, de yuca"]
    if any(x in n for x in _KW_HARINA_TUB):
        return "Cereales - tubérculos harinas y almidones"
    if any(x in n for x in _KW_TUBERCULO):
        if any(x in n for x in ["cocid","hervid","escurrido","cooked","boiled"]):
            return "Cereales - tubérculos cocidos"
        return "Cereales - tubérculos crudos"
    return "Cereales - granos y harinas"

def subtipo_fruta(nombre: str) -> str:
    """5 grupos: deshidratadas > procesadas (3 sub) > frescas
    v3-FIX-7: procesadas subdivididas en jugos/zumos · pulpas · frutas en almíbar
    """
    n = nombre.lower()
    if any(x in n for x in ["deshidratad","seco deshid","pasa","ciruela sin semilla",
                              "mango deshidrat","piña deshidrat","pina deshidrat",
                              "arándano deshidrat","arandano deshidrat",
                              "fresas deshidrat","manzana deshidrat"]):
        return "Frutas - deshidratadas"
    # ── v3-FIX-7: subdivisión de frutas procesadas ──────────────────────────
    if any(x in n for x in ["zumo","jugo","pulpa líquida","pulpa liquida",
                              "nectar","néctar","limonada"]):
        return "Frutas - procesadas jugos y zumos"
    if any(x in n for x in ["almibar","almíbar","en lata","envasad","coctel",
                              "confitad","en almíbar","marrasquino"]):
        return "Frutas - procesadas en almíbar"
    if any(x in n for x in ["pulpa","congelad","pasta"]):
        return "Frutas - procesadas pulpas"
    # Si tiene otras señales de procesado (babaco, guanabana, tamarindo, etc.)
    if any(x in n for x in ["babaco","guanabana","guanábana","tamarindo","tomate de arbol",
                              "limón zumo","limon zumo"]):
        return "Frutas - procesadas pulpas"
    return "Frutas - frescas"

def subtipo_azucar(nombre: str) -> str:
    """6 grupos. Edulcorantes sin matcheados propios → hereda promedio del padre."""
    n = nombre.lower()
    if any(x in n for x in ["helado","nieve","frozen","ice cream"]):
        return "Azúcares - helados"
    if any(x in n for x in ["chocolate en polvo","cocoa","cacao en polvo"]):
        return "Azúcares - chocolates en polvo"
    if any(x in n for x in ["mermelada","jarabe","sirope","miel","arrope"]):
        return "Azúcares - mieles y mermeladas"
    if any(x in n for x in ["azúcar","azucar","panela","rapadura","penela"]):
        return "Azúcares - azúcares y panelas"
    if any(x in n for x in ["endulzante","edulzante","stevia","splenda",
                              "sucralosa","monk fruit","monkfruit"]):
        return "Azúcares - edulcorantes"
    return "Azúcares - confitería y otros"

def subtipo_lacteo(nombre: str) -> str:
    """7 grupos: polvo · quesos (3 sub) · yogures · cremas · fluidos
    v3-FIX-7: quesos subdivididos en frescos/ricotta · maduros · cremas/blandos
    Densidades observadas:
      frescos/ricotta: 1.85-2.00 g/ml  (queso fresco, ricotta, cottage)
      maduros/semiduros: 0.90-1.26 g/ml (parmesano, cheddar, gouda, mozzarella)
      cremas y blandos: ~1.00 g/ml      (queso crema, brie, camembert)
    """
    n = nombre.lower()
    if any(x in n for x in ["en polvo", "formula", "fórmula"]):
        return "Lácteos - polvo"
    # ── v3-FIX-7: subdivisión de quesos ─────────────────────────────────────
    _KW_QUESO = ["queso","ricotta","cottage","brie","camembert","gouda","cheddar",
                 "roquefort","manchego","parmesano","mozarella","mozzarella",
                 "cuajada","requesón","requesson"]
    if any(x in n for x in _KW_QUESO):
        # Frescos y húmedos — alta densidad por agua ligada a proteína
        if any(x in n for x in ["ricotta","cottage","fresco","cuajada","requesón",
                                  "requesson","tierno"]):
            return "Lácteos - quesos frescos y ricotta"
        # Cremas y blandos — densidad ~1.0 (alta proporción grasa/agua)
        if any(x in n for x in ["crema","brie","camembert","para untar","untar",
                                  "philadelphia","light"]):
            return "Lácteos - quesos crema y blandos"
        # Maduros y semiduros — densidad 0.9-1.3
        return "Lácteos - quesos maduros y semiduros"
    if any(x in n for x in ["yogurt","yogur","yougurt","kefir"]):
        return "Lácteos - yogures"
    if any(x in n for x in ["crema de leche","crema agria","crema, de leche","nata"]):
        return "Lácteos - cremas"
    return "Lácteos - fluidos"


# ══════════════════════════════════════════════════════════════════════════════
# 4. MATCH FUZZY + VETO SEMÁNTICO
# ══════════════════════════════════════════════════════════════════════════════

SCORE_EXACT = 200.0

def _estado_coccion(t: str) -> str:
    tokens = set(t.split())
    if tokens & _TOKENS_CRUDO:  return "crudo"
    if tokens & _TOKENS_COCIDO: return "cocido"
    return ""

def score_compuesto(q: str, c: str) -> float:
    return (0.50 * fuzz.token_set_ratio(q, c)
          + 0.30 * fuzz.partial_ratio(q, c)
          + 0.20 * fuzz.ratio(q, c))

def _veto_semantico(al_clean: str, cand_clean: str, score: float) -> bool:
    if score >= _VETO_SCORE_LIBRE:
        return True
    toks_al   = {t for t in al_clean.split()   if len(t) > 3 and t not in _VETO_STOPWORDS}
    toks_cand = {t for t in cand_clean.split() if len(t) > 3 and t not in _VETO_STOPWORDS}
    comunes   = toks_al & toks_cand
    primer_tok     = al_clean.split()[0] if al_clean.split() else ""
    primer_en_cand = primer_tok in cand_clean.split()[:5]
    if score >= 85:
        return len(comunes) >= 1 or primer_en_cand
    else:
        return len(comunes) >= 2 or (len(comunes) >= 1 and primer_en_cand)

def buscar_mejor_match(
    query_clean: str,
    catalogo_clean: list[str],
    catalogo_orig:  list[str],
    catalogo_dens:  list[float],
    score_minimo:   float,
    query_generico: str = "",
) -> tuple[str | None, float | None, float]:
    if not query_clean:
        return None, None, 0.0
    estado_q = _estado_coccion(query_clean)

    def _buscar(query: str) -> tuple[str | None, float | None, float, str]:
        mejor_nombre, mejor_dens, mejor_score, mejor_cand_c = None, None, 0.0, ""
        for cand_c, cand_o, cand_d in zip(catalogo_clean, catalogo_orig, catalogo_dens):
            if not cand_c or pd.isna(cand_d):
                continue
            if query == cand_c:
                return cand_o, float(cand_d), SCORE_EXACT, cand_c
            sc = score_compuesto(query, cand_c)
            if estado_q:
                estado_c = _estado_coccion(cand_c)
                if estado_c == estado_q:
                    sc = min(sc + 8.0, 100.0)
                elif estado_c and estado_c != estado_q:
                    sc = max(sc - 10.0, 0.0)
            if sc > mejor_score:
                mejor_score, mejor_nombre, mejor_dens, mejor_cand_c = sc, cand_o, float(cand_d), cand_c
        return mejor_nombre, mejor_dens, mejor_score, mejor_cand_c

    nombre, dens, sc, cand_c = _buscar(query_clean)
    if sc >= score_minimo and _veto_semantico(query_clean, cand_c, sc):
        return nombre, dens, sc
    if query_generico and query_generico != query_clean:
        nombre, dens, sc, cand_c = _buscar(query_generico)
        if sc >= score_minimo and _veto_semantico(query_clean, cand_c, sc):
            return nombre, dens, sc
    return None, None, 0.0


# ══════════════════════════════════════════════════════════════════════════════
# 5. CARGA DE DATOS
# ══════════════════════════════════════════════════════════════════════════════

print("=" * 68)
print("CARGANDO ARCHIVOS...")
print("=" * 68)

df_al = pd.read_csv(DATA_DIR / "alimentos.csv")
df_al["ac"]   = df_al["alimento"].apply(limpiar_texto)
df_al["acg"]  = df_al["ac"].apply(limpiar_marcas)
df_al["en_c"] = df_al["nombre_en_ingles"].apply(limpiar_texto)
df_al["en_g"] = df_al["en_c"].apply(limpiar_marcas)
df_al["categoria"]    = df_al["categoria"].fillna("").str.strip()
df_al["subcategoria"] = df_al["subcategoria"].fillna("").str.strip()
print(f"✅ alimentos.csv      → {len(df_al):>5} filas")

df_usfq = pd.read_csv(DATA_DIR / "bitacora_USFQ.csv")
df_usfq["nc"]  = df_usfq["nombre_es"].apply(limpiar_texto)
df_usfq["ec"]  = df_usfq["nombre_en"].apply(limpiar_texto)
df_usfq["densidad_g_ml"] = pd.to_numeric(df_usfq["densidad_g_ml"], errors="coerce")
df_usfq = df_usfq.drop_duplicates(subset="nc").reset_index(drop=True)
usfq_nc, usfq_es, usfq_dens = df_usfq["nc"].tolist(), df_usfq["nombre_es"].fillna("").tolist(), df_usfq["densidad_g_ml"].tolist()
usfq_ec, usfq_en           = df_usfq["ec"].fillna("").tolist(), df_usfq["nombre_en"].fillna("").tolist()
mapa_nc_a_subcat: dict[str, str] = dict(zip(df_usfq["nc"], df_usfq["subcategoria_es"].fillna("")))
print(f"✅ bitacora_USFQ.csv  → {len(df_usfq):>5} filas")

df_gaba = pd.read_csv(DATA_DIR / "bitacoraGABA.csv")
df_gaba["volumen_ml"]    = df_gaba["medida_comun"].apply(parsear_volumen_ml)
df_gaba["densidad_g_ml"] = df_gaba.apply(
    lambda r: round(r["peso_g"] / r["volumen_ml"], 4)
    if pd.notna(r["volumen_ml"]) and r["volumen_ml"] > 0 and pd.notna(r["peso_g"]) else None, axis=1)
df_gaba["nc"] = df_gaba["nombre"].apply(limpiar_texto)
df_gaba_dens  = df_gaba[df_gaba["densidad_g_ml"].notna()].copy().reset_index(drop=True)
gaba_nc, gaba_orig, gaba_dens = df_gaba_dens["nc"].tolist(), df_gaba_dens["nombre"].tolist(), df_gaba_dens["densidad_g_ml"].tolist()
print(f"✅ bitacoraGABA.csv   → {len(df_gaba):>5} filas | {len(df_gaba_dens)} con densidad calculable")

df_fao = pd.read_csv(DATA_DIR / "bitacora_FAO.csv")
df_fao["fc"]           = df_fao["food_name"].apply(limpiar_texto)
df_fao["density_g_ml"] = pd.to_numeric(df_fao["density_g_ml"], errors="coerce")
df_fao = df_fao.drop_duplicates(subset="fc").reset_index(drop=True)
fao_fc, fao_orig, fao_dens = df_fao["fc"].tolist(), df_fao["food_name"].tolist(), df_fao["density_g_ml"].tolist()
print(f"✅ bitacora_FAO.csv   → {len(df_fao):>5} filas")


# ══════════════════════════════════════════════════════════════════════════════
# 6. TABLA DE RESULTADOS
# ══════════════════════════════════════════════════════════════════════════════

tabla = df_al[["alimento","nombre_en_ingles","categoria","subcategoria","ac","acg","en_c","en_g"]].copy()
tabla["densidad_final_g_ml"] = pd.array([np.nan]*len(tabla), dtype="Float64")
tabla["nombre_homologado"]   = pd.array([None]*len(tabla),   dtype=object)
tabla["score_match"]         = pd.array([np.nan]*len(tabla), dtype="Float64")
tabla["fuente"]              = "Sin Match"
tabla["metodo"]              = "Sin Match"


# ══════════════════════════════════════════════════════════════════════════════
# 7. DENSIDADES VERIFICADAS (v3-FIX-5) — aplicar antes de cualquier matching
# ══════════════════════════════════════════════════════════════════════════════

n_verif = 0
for idx in tabla.index:
    clave = tabla.at[idx, "ac"]
    if clave in DENSIDADES_VERIFICADAS:
        dens_v, fuente_v = DENSIDADES_VERIFICADAS[clave]
        tabla.at[idx, "densidad_final_g_ml"] = dens_v
        tabla.at[idx, "nombre_homologado"]   = f"[Densidad verificada: {fuente_v}]"
        tabla.at[idx, "score_match"]         = float("nan")
        tabla.at[idx, "fuente"]              = "Verificado"
        tabla.at[idx, "metodo"]              = "Verificado"
        n_verif += 1

if n_verif:
    print(f"\n✅ Densidades verificadas aplicadas: {n_verif}")
    for k, (d, f) in DENSIDADES_VERIFICADAS.items():
        print(f"   · {k}: {d} g/ml  ({f})")

# ══════════════════════════════════════════════════════════════════════════════
# 8. NIVEL 1 — USFQ
# ══════════════════════════════════════════════════════════════════════════════

print("\n" + "=" * 68)
print("NIVEL 1 — USFQ")
print("=" * 68)

print("  [1a] Español...")
n1a, n_exc = 0, 0
for idx in tabla.index:
    if tabla.at[idx, "metodo"] == "Verificado": continue
    if tabla.at[idx, "ac"] in EXCEPCIONES_FORZADAS:
        n_exc += 1; continue
    nombre, dens, sc = buscar_mejor_match(
        tabla.at[idx,"ac"], usfq_nc, usfq_es, usfq_dens, SCORE_USFQ_ES, tabla.at[idx,"acg"])
    if nombre is not None:
        tabla.at[idx,"densidad_final_g_ml"]=dens; tabla.at[idx,"nombre_homologado"]=nombre
        tabla.at[idx,"score_match"]=sc; tabla.at[idx,"fuente"]="USFQ"; tabla.at[idx,"metodo"]="USFQ-ES"
        n1a += 1
print(f"       → {n1a} matches | {n_exc} forzados a imputación")

print(f"  [1b] Inglés (umbral={SCORE_USFQ_EN})...")
n1b = 0
for idx in tabla[tabla["metodo"]=="Sin Match"].index:
    if tabla.at[idx,"ac"] in EXCEPCIONES_FORZADAS: continue
    nombre, dens, sc = buscar_mejor_match(
        tabla.at[idx,"en_c"], usfq_ec, usfq_en, usfq_dens, SCORE_USFQ_EN, tabla.at[idx,"en_g"])
    if nombre is not None:
        tabla.at[idx,"densidad_final_g_ml"]=dens; tabla.at[idx,"nombre_homologado"]=nombre
        tabla.at[idx,"score_match"]=sc; tabla.at[idx,"fuente"]="USFQ"; tabla.at[idx,"metodo"]="USFQ-EN"
        n1b += 1
print(f"       → {n1b} matches")
print(f"  ✅ USFQ total: {n1a+n1b} | Pendientes: {(tabla['metodo']=='Sin Match').sum()}")


# ══════════════════════════════════════════════════════════════════════════════
# 8. NIVEL 2 — GABAS
# ══════════════════════════════════════════════════════════════════════════════

print("\n" + "=" * 68)
print("NIVEL 2 — GABAS (MSP Ecuador 2018)")
print("=" * 68)

n2 = 0
for idx in tabla[tabla["metodo"]=="Sin Match"].index:
    if tabla.at[idx,"ac"] in EXCEPCIONES_FORZADAS: continue
    nombre, dens, sc = buscar_mejor_match(
        tabla.at[idx,"ac"], gaba_nc, gaba_orig, gaba_dens, SCORE_GABAS, tabla.at[idx,"acg"])
    if nombre is not None:
        tabla.at[idx,"densidad_final_g_ml"]=dens; tabla.at[idx,"nombre_homologado"]=nombre
        tabla.at[idx,"score_match"]=sc; tabla.at[idx,"fuente"]="GABAS"; tabla.at[idx,"metodo"]="GABAS-ES"
        n2 += 1
print(f"  ✅ GABAS: {n2} matches | Pendientes: {(tabla['metodo']=='Sin Match').sum()}")


# ══════════════════════════════════════════════════════════════════════════════
# 9. NIVEL 3 — FAO
# ══════════════════════════════════════════════════════════════════════════════

print("\n" + "=" * 68)
print("NIVEL 3 — FAO")
print("=" * 68)

n3 = 0
for idx in tabla[tabla["metodo"]=="Sin Match"].index:
    if tabla.at[idx,"ac"] in EXCEPCIONES_FORZADAS: continue
    nombre, dens, sc = buscar_mejor_match(
        tabla.at[idx,"en_c"], fao_fc, fao_orig, fao_dens, SCORE_FAO, tabla.at[idx,"en_g"])
    if nombre is not None:
        tabla.at[idx,"densidad_final_g_ml"]=dens; tabla.at[idx,"nombre_homologado"]=nombre
        tabla.at[idx,"score_match"]=sc; tabla.at[idx,"fuente"]="FAO"; tabla.at[idx,"metodo"]="FAO-EN"
        n3 += 1
print(f"  ✅ FAO: {n3} matches | Pendientes: {(tabla['metodo']=='Sin Match').sum()}")


# ══════════════════════════════════════════════════════════════════════════════
# 10. NIVEL 4 — IMPUTACIÓN FINA
# ══════════════════════════════════════════════════════════════════════════════

print("\n" + "=" * 68)
print("NIVEL 4 — Imputación fina")
print("=" * 68)

# Construir categoria_analisis con subtipos
tabla["categoria_analisis"] = tabla["categoria"]
for cat, fn in [
    ("Lácteos",                        subtipo_lacteo),
    ("Cereales, tubérculos y plátanos", subtipo_cereal),
    ("Frutas",                         subtipo_fruta),
    ("Azúcares",                       subtipo_azucar),
]:
    mask = tabla["categoria"] == cat
    tabla.loc[mask, "categoria_analisis"] = tabla.loc[mask, "alimento"].apply(fn)

# Promedios sobre matcheados — por subcategoría USFQ y por categoria_analisis
matcheados_mask = tabla["metodo"] != "Sin Match"

subcat_usfq_col = tabla["nombre_homologado"].apply(
    lambda n: mapa_nc_a_subcat.get(limpiar_texto(n) if isinstance(n, str) else "", ""))
promedio_por_subcat = (
    tabla[matcheados_mask].assign(subcat_usfq=subcat_usfq_col[matcheados_mask])
    .groupby("subcat_usfq")["densidad_final_g_ml"].mean().to_dict()
)
promedio_por_cat_anal = (
    tabla[matcheados_mask]
    .groupby("categoria_analisis")["densidad_final_g_ml"].mean().to_dict()
)

print(f"\n  Promedios por subtipo (categoria_analisis):")
for cat_a, val in sorted(promedio_por_cat_anal.items()):
    n_g = (tabla[matcheados_mask]["categoria_analisis"] == cat_a).sum()
    print(f"    {cat_a:45s}: {float(val):.4f} g/ml  (n={n_g})")

print("\n  Aplicando imputación...")
n4 = 0
for idx in tabla[tabla["metodo"]=="Sin Match"].index:
    cat_csv  = tabla.at[idx, "categoria"]
    cat_anal = tabla.at[idx, "categoria_analisis"]
    subcats  = MAPEO_CAT_CSV_A_SUBCAT_USFQ.get(cat_csv, [])
    dens_imp, subcat_usada = None, ""

    # v3-FIX-3: Snacks — reclasificar subgrupos
    if cat_csv == "Snacks":
        nl = tabla.at[idx, "alimento"].lower()
        if _SNACK_CHICHARRON in nl:
            subcats = ["Carnes, pescados y huevos"]
        elif (any(kw in nl for kw in _SNACK_BEBIDA_KW) or
              (any(kw in nl for kw in _SNACK_CHICHA_KW) and _SNACK_CHICHARRON not in nl)):
            subcats = ["Bebidas no carbonatadas"]
        elif any(kw in nl for kw in _SNACK_SALSA_KW):
            subcats = ["Preparaciones"]

    # Prioridad 1: promedio del subtipo propio (categoria_analisis)
    if cat_anal in promedio_por_cat_anal and cat_anal != cat_csv:
        dens_imp     = float(promedio_por_cat_anal[cat_anal])
        subcat_usada = cat_anal
    else:
        # Prioridad 2: promedio por subcategoría USFQ
        for subcat in subcats:
            if subcat in promedio_por_subcat:
                dens_imp     = float(promedio_por_subcat[subcat])
                subcat_usada = subcat
                break

    # Fallback: promedio de toda la categoría CSV
    if dens_imp is None:
        fb = tabla[matcheados_mask & (tabla["categoria"]==cat_csv)]["densidad_final_g_ml"].mean()
        if not pd.isna(fb):
            dens_imp = float(fb); subcat_usada = f"[Promedio {cat_csv}]"

    if dens_imp is not None and not np.isnan(dens_imp):
        tabla.at[idx,"densidad_final_g_ml"] = dens_imp
        tabla.at[idx,"nombre_homologado"]   = f"[Promedio subcategoría: {subcat_usada}]"
        tabla.at[idx,"score_match"]         = np.nan
        tabla.at[idx,"fuente"]              = "Imputado"
        tabla.at[idx,"metodo"]              = f"Imputado-{subcat_usada}"
        n4 += 1

print(f"  ✅ Imputados: {n4} | Sin resolver: {(tabla['metodo']=='Sin Match').sum()}")


# ══════════════════════════════════════════════════════════════════════════════
# 11. LIMPIEZA Y RESUMEN
# ══════════════════════════════════════════════════════════════════════════════

tabla.drop(columns=["ac","acg","en_c","en_g"], inplace=True, errors="ignore")

n_antes = len(tabla)
tabla = tabla.drop_duplicates(subset="alimento").reset_index(drop=True)
if len(tabla) < n_antes:
    print(f"\n  ⚠️  {n_antes-len(tabla)} filas duplicadas eliminadas")

total     = len(tabla)
resueltos = (tabla["metodo"] != "Sin Match").sum()

print("\n" + "=" * 68)
print("RESUMEN FINAL")
print("=" * 68)
print(f"  Total           : {total}")
print(f"  Asignados       : {resueltos} ({100*resueltos/total:.1f}%)")
print(f"  Sin resolver    : {total-resueltos}")
print(f"  {'─'*40}")
print(f"  USFQ-ES  : {(tabla['metodo']=='USFQ-ES').sum():>4}")
print(f"  USFQ-EN  : {(tabla['metodo']=='USFQ-EN').sum():>4}")
print(f"  GABAS-ES : {(tabla['metodo']=='GABAS-ES').sum():>4}")
print(f"  FAO-EN   : {(tabla['metodo']=='FAO-EN').sum():>4}")
print(f"  Verificado: {tabla['fuente'].eq('Verificado').sum():>3}")
print(f"  Imputado : {tabla['fuente'].eq('Imputado').sum():>4}")
print()
print("  Calidad de scores:")
for met in ["USFQ-ES","USFQ-EN","GABAS-ES","FAO-EN"]:
    sub = tabla[tabla["metodo"]==met]["score_match"].dropna()
    if sub.empty: continue
    print(f"    {met:12s}: n={len(sub):>4} | media={sub.mean():5.1f} | "
          f"min={sub.min():5.1f} | score<80: {(sub<80).sum()} ({100*(sub<80).sum()/len(sub):.0f}%)")
print()
print("  Distribución por método:")
for met, cnt in tabla["metodo"].value_counts().items():
    pct = 100*cnt/total
    print(f"  {met:48s}: {cnt:>4} ({pct:4.1f}%) {'█'*int(pct/2)}")


# ══════════════════════════════════════════════════════════════════════════════
# 12. IC95 BOOTSTRAP + REPORTE DE SENSIBILIDAD
# ══════════════════════════════════════════════════════════════════════════════

print("\n" + "=" * 68)
print("CALCULANDO IC95 BOOTSTRAP (2 000 iteraciones)...")
print("=" * 68)

np.random.seed(42)
N_BOOT = 2000

mapa_ic:      dict[str, tuple[float, float]] = {}
mapa_mae:     dict[str, float]               = {}
mapa_n_match: dict[str, int]                 = {}

matcheados = tabla[tabla["fuente"] != "Imputado"]

for cat in tabla["categoria_analisis"].unique():
    vals = matcheados[matcheados["categoria_analisis"]==cat]["densidad_final_g_ml"].dropna().values
    mapa_n_match[cat] = len(vals)
    if len(vals) >= 2:
        medias_boot = [np.random.choice(vals, size=len(vals), replace=True).mean()
                       for _ in range(N_BOOT)]
        mapa_ic[cat] = (round(float(np.percentile(medias_boot, 2.5)), 4),
                        round(float(np.percentile(medias_boot, 97.5)), 4))
    if len(vals) >= 3:
        errs = [abs(np.delete(vals, i).mean() - vals[i]) for i in range(len(vals))]
        mapa_mae[cat] = round(float(np.mean(errs)), 4)

# Calcular media por categoria_analisis sobre matcheados (para el CSV principal)
mapa_media: dict[str, float] = {}
for cat in tabla["categoria_analisis"].unique():
    vals = matcheados[matcheados["categoria_analisis"]==cat]["densidad_final_g_ml"].dropna().values
    if len(vals) > 0:
        mapa_media[cat] = round(float(vals.mean()), 4)

# Añadir columnas al CSV principal
# Incluye media + IC95 juntos, tal como recomienda la literatura:
#   "Media densidad: X | IC95 Bootstrap: [low, high] | Nivel de riesgo: Y"
tabla["d_media_categoria"]     = tabla["categoria_analisis"].map(mapa_media)
tabla["ic95_bajo"]             = tabla["categoria_analisis"].map(lambda c: mapa_ic.get(c,(np.nan,np.nan))[0])
tabla["ic95_alto"]             = tabla["categoria_analisis"].map(lambda c: mapa_ic.get(c,(np.nan,np.nan))[1])
tabla["mae_loo"]               = tabla["categoria_analisis"].map(mapa_mae)
tabla["n_matcheados_categoria"]= tabla["categoria_analisis"].map(mapa_n_match)
# Advertencia para categorías con n < 5 (bootstrap potencialmente inestable)
tabla["advertencia_bootstrap"] = tabla["n_matcheados_categoria"].apply(
    lambda n: "bootstrap inestable (n<5)" if isinstance(n, (int,float)) and n < 5 else "")

cols_out = ["alimento","nombre_en_ingles","categoria","subcategoria",
            "nombre_homologado","densidad_final_g_ml","fuente","score_match","metodo",
            "categoria_analisis",
            "d_media_categoria","ic95_bajo","ic95_alto",
            "mae_loo","n_matcheados_categoria","advertencia_bootstrap"]
tabla[[c for c in cols_out if c in tabla.columns]].to_csv(
    DATA_DIR / "homologacion_densidades.csv", index=False, encoding="utf-8-sig")
print(f"  ✅ CSV principal → data/homologacion_densidades.csv")
print(f"     Nuevas columnas: d_media_categoria, advertencia_bootstrap")

# ── Reporte de sensibilidad ───────────────────────────────────────────────
filas_reporte = []
for cat in sorted(tabla["categoria_analisis"].unique()):
    grupo = tabla[tabla["categoria_analisis"]==cat]
    m_grp = grupo[grupo["fuente"]!="Imputado"]
    i_grp = grupo[grupo["fuente"]=="Imputado"]
    n_tot, n_m, n_i = len(grupo), len(m_grp), len(i_grp)
    d_vals = m_grp["densidad_final_g_ml"].dropna()
    d_med  = round(float(d_vals.mean()), 4) if len(d_vals)>0 else np.nan
    d_std  = round(float(d_vals.std()),  4) if len(d_vals)>1 else np.nan
    d_min  = round(float(d_vals.min()),  4) if len(d_vals)>0 else np.nan
    d_max  = round(float(d_vals.max()),  4) if len(d_vals)>0 else np.nan
    ic_l, ic_h = mapa_ic.get(cat,(np.nan,np.nan))
    ic_a   = round(ic_h-ic_l, 4) if not (np.isnan(ic_l) or np.isnan(ic_h)) else np.nan
    inc    = round(ic_a/d_med*100, 1) if (d_med and not np.isnan(ic_a)) else np.nan
    mae    = mapa_mae.get(cat, np.nan)
    if not np.isnan(mae) and not np.isnan(d_med) and d_med>0:
        d_b = max(d_med-mae, 0.01)
        err_vol = round(max(abs(d_med/d_b-1), abs(d_med/(d_med+mae)-1))*100, 1)
    else:
        err_vol = np.nan
    if np.isnan(inc):       riesgo = "Sin datos suficientes"
    elif inc > 35:          riesgo = "Alto"
    elif inc > 15:          riesgo = "Moderado"
    else:                   riesgo = "Bajo"
    # Advertencia si n < 5: bootstrap con tan pocas obs. puede ser inestable
    advertencia = "⚠ bootstrap inestable (n<5)" if n_m < 5 else ""
    filas_reporte.append({
        "categoria":cat, "n_total":n_tot, "n_matcheados":n_m, "n_imputados":n_i,
        "pct_imputados":round(n_i/n_tot*100,1),
        "d_media_matcheados":d_med,          # ← valor puntual (intuitivo para el jurado)
        "d_std_matcheados":d_std,
        "d_min_matcheados":d_min, "d_max_matcheados":d_max,
        "ic95_bajo":ic_l, "ic95_alto":ic_h,  # ← respaldo de confiabilidad (bootstrap)
        "ic95_ancho":ic_a,
        "incertidumbre_pct":inc, "mae_loo":mae,
        "err_vol_max_pct":err_vol,
        "nivel_riesgo":riesgo,               # ← Bajo / Moderado / Alto
        "advertencia":advertencia,           # ← vacío o "⚠ bootstrap inestable (n<5)"
    })

df_rep = pd.DataFrame(filas_reporte)
df_rep.to_csv(DATA_DIR / "reporte_sensibilidad_densidades.csv", index=False, encoding="utf-8-sig")
print(f"  ✅ Reporte sensibilidad → data/reporte_sensibilidad_densidades.csv")

# Formato recomendado por tutor: media puntual + IC95 + nivel de riesgo lado a lado
print()
print(f"  {'Categoría':<45} {'n_m':>4} {'Media':>7} {'IC95 Bootstrap':>18} {'incert':>7} {'Riesgo'}")
print(f"  {'─'*100}")
for _, r in df_rep.iterrows():
    media_str = f"{r['d_media_matcheados']:.4f}" if not (isinstance(r['d_media_matcheados'], float) and np.isnan(r['d_media_matcheados'])) else "  —   "
    ic_str    = f"[{r['ic95_bajo']:.3f}, {r['ic95_alto']:.3f}]" if not np.isnan(r["ic95_bajo"]) else "       —      "
    inc_str   = f"{r['incertidumbre_pct']:.1f}%" if not np.isnan(r['incertidumbre_pct']) else "  —  "
    icon      = {"Alto":"🔴","Moderado":"🟡","Bajo":"🟢"}.get(r["nivel_riesgo"],"—")
    adv       = " ⚠" if r.get("advertencia","") else ""
    print(f"  {r['categoria']:<45} {r['n_matcheados']:>4}  {media_str:>7} {ic_str:>18} {inc_str:>7}  {icon} {r['nivel_riesgo']}{adv}")

# Resumen de categorías con bootstrap inestable
inestables = df_rep[df_rep["n_matcheados"] < 5]
if len(inestables) > 0:
    print()
    print(f"  ⚠  Categorías con bootstrap potencialmente inestable (n < 5):")
    for _, r in inestables.iterrows():
        print(f"     · {r['categoria']:<42} n={r['n_matcheados']} — interpreta el IC95 con precaución")

print("\n" + "=" * 68)
print("✅ Archivos generados:")
print("   data/homologacion_densidades.csv  (+ d_media_categoria, advertencia_bootstrap)")
print("   data/reporte_sensibilidad_densidades.csv  (+ columna advertencia)")
print("=" * 68)