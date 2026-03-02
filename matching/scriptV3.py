"""
Tabla de Homologación / Data Mapping de Alimentos
==================================================
Técnicas implementadas:
  1. Limpieza con Regex + eliminación de marcas comerciales
  2. Fuzzy Matching (scorer ponderado controlado)
  3. NLP: Lematización + Diccionario de Sinónimos
  4. Penalizaciones post-match (opuestos, palabras clave, animal equivocado)
  5. (v12) Pipeline paralelo en inglés para los SIN_MATCH en español

Uso:
  python homologacion_alimentos.py

Salida:
  homologacion_resultado_es.csv  — matching en español
  homologacion_resultado_en.csv  — matching en inglés (para los SIN_MATCH en español)

Requisitos:
  pip install pandas rapidfuzz unidecode

Changelog:
  v1  — token_set_ratio
  v2  — WRatio, sin/con fuera de stopwords, penalizaciones opuestos
  v3  — umbral 85→78, Preparaciones multi-categoría, sinónimos nuevos
  v4  — score mínimo por categoría, fallback cruzado con umbral alto
  v5  — scorer ponderado 40/30/30, SCORE_MINIMO 80→70, penalización -15%
  v6  — scorer 50/20/30, penalización 2 palabras clave, animal equivocado
  v6b — CSV ordenado por categoría → estado → score
  v7  — sinónimos Azúcares: chantilly, espumilla, gelatinas, chicle fresa,
         mermelada frutilla, crema avellanas. Par opuesto mermelada/jarabe.
  v8  — MARCAS comerciales eliminadas. SCORE_MINIMO 70→65.
  v9  — MAPEO actualizado con "Alimentos expresados en 100 ml". "te" fuera
         de STOPWORDS. Sinónimos: refresco, jugo coco.
  v10 — Sinónimos Bebidas: bebida te, agua aromatica→te. Par opuesto
         tomate árbol vs tomate riñón.
  v11 — Revertido batido→bebida y colada→bebida (falsos positivos).
  v14 — Fixes acumulados de revisión completa todas las categorías:
         ES: singular/plural carnes (molleja, ala, pata), fresco/fresca→"" en
         pescados, cobayo/carne→"" en cuy, sin piel/con piel→"" en frutas,
         trozos→"", mitades→mitados, grano seco/verde→"" en leguminosas,
         champinon→hongo, papanabo→papa nabo, repollo/cubos→"".
         EN: raw→crud en LEMAS (3 chars), its/their añadidos a STOPWORDS_EN.
         LEMAS: germinada/o añadidos, fresco/fresca movidos a SINONIMOS.
"""

import re
import pandas as pd
from rapidfuzz import fuzz
from unidecode import unidecode

# ─────────────────────────────────────────────────────────────────
# 0. CONFIGURACIÓN
# ─────────────────────────────────────────────────────────────────

ARCHIVO_A               = "alimentos.csv"
COLUMNA_A_NOMBRE_ES     = "alimento"
COLUMNA_A_NOMBRE_EN     = "nombre_en_ingles"
COLUMNA_A_CATEGORIA     = "categoria"

ARCHIVO_B               = "bitacora.csv"
COLUMNA_B_NOMBRE_ES     = "nombre_es"
COLUMNA_B_NOMBRE_EN     = "nombre_en"
COLUMNA_B_CATEGORIA     = "categoria"
COLUMNA_B_CODIGO        = "codigo"

ARCHIVO_SALIDA_ES = "homologacion_resultado_es.csv"
ARCHIVO_SALIDA_EN = "homologacion_resultado_en.csv"

# Umbrales
SCORE_MINIMO_CATEGORIA = 65
SCORE_MINIMO_CRUZADO   = 92
UMBRAL_ALTO  = 85
UMBRAL_MEDIO = 65

# Orden de categorías para el CSV de salida
ORDEN_CATEGORIAS = [
    "Azúcares",
    "Bebidas",
    "Cereales, tubérculos y plátanos",
    "Carnes, pescados y huevos",
    "Frutas",
    "Grasas",
    "Lácteos",
    "Leguminosas y semillas",
    "Preparaciones",
    "Vegetales",
]

# ─────────────────────────────────────────────────────────────────
# 1. MAPEO DE CATEGORÍAS
# ─────────────────────────────────────────────────────────────────

MAPEO_CATEGORIAS = {
    "Cereales, tubérculos y plátanos" : "Cereales, tubérculos y plátanos",
    "Frutas"                          : "Frutas",
    "Vegetales"                       : "Vegetales",
    "Leguminosas"                     : "Leguminosas y semillas",
    "Carnes y embutidos"              : "Carnes, pescados y huevos",
    "Pescados y mariscos"             : "Carnes, pescados y huevos",
    "Lácteos"                         : "Lácteos",
    "Grasas y frutos secos"           : "Grasas",
    "Azúcares"                        : "Azúcares",
    "Snacks"                          : "Bebidas",
    "Alimentos expresados en 100 ml"  : "Bebidas",
}

MAPEO_MULTI = {
    "Bebidas": [
        "Snacks",
        "Alimentos expresados en 100 ml",
    ],
    "Preparaciones": [
        "Cereales, tubérculos y plátanos",
        "Carnes y embutidos",
        "Lácteos",
        "Leguminosas",
        "Vegetales",
        "Snacks",
        "Alimentos expresados en 100 ml",
    ],
}

# ─────────────────────────────────────────────────────────────────
# 2. MARCAS COMERCIALES
# ─────────────────────────────────────────────────────────────────

MARCAS = {
    "supermaxi", "snob", "gustadina", "inalecsa", "pradera",
    "schullo", "camari", "cusi", "iris", "incremar", "corfruit",
    "nestle", "nestlé", "kellogg", "bimbo", "royal", "nabisco",
    "quaker", "don vittorio", "mcdougal", "maggi",
    "toni", "miraflores", "holandesa", "delicia", "caserio",
    "parmalat", "lechera", "vaquita", "nido", "valdez",
    "troncal", "pinguino", "topsy", "coqueiros", "pingüino",
    "plumrose", "don diego", "agropesa",
    "girasol", "favorita",
    "ferrero", "nutella", "arcor", "bonanza", "trululu",
    "bubbaloo", "adams", "confiteca", "guandy", "angelitos",
    "suntea", "dulacs", "cachafaz", "alpina", "bianchi",
    "chocolisto", "milo", "universal", "la universal",
    "casero", "artesanal", "promedio",
}

# ─────────────────────────────────────────────────────────────────
# 3. SINÓNIMOS (español)
# ─────────────────────────────────────────────────────────────────

SINONIMOS = {
    # Regionalismos generales
    "zumo"               : "jugo",
    "vaca"               : "res",
    "bovino"             : "res",
    "puerco"             : "cerdo",
    "chancho"            : "cerdo",
    "patata"             : "papa",
    "choclo"             : "maiz",
    "elote"              : "maiz",
    "maíz"               : "maiz",
    "maiz"               : "maiz",
    "guisante"           : "arveja",
    "chicharo"           : "arveja",
    "palta"              : "aguacate",
    "avocado"            : "aguacate",
    "fruta de la pasion" : "maracuya",
    "maracuyá"           : "maracuya",
    "frejol"             : "frijol",
    "fréjol"             : "frijol",
    "poroto"             : "frijol",
    "judia"              : "frijol",
    "judía"              : "frijol",
    "soja"               : "soya",
    "rapadura"           : "panela",
    "atún"               : "atun",
    "salmón"             : "salmon",
    "manjar"             : "dulce leche",
    "arequipe"           : "dulce leche",
    "chifle"             : "platano frit",
    "tostones"           : "platano frit",
    "pinol"              : "harina cebada",
    "machica"            : "harina cebada",
    "ñame"               : "name",
    "yam"                : "name",
    "ajonjoli"           : "sesamo",
    "ajonjolí"           : "sesamo",
    "lenguado"           : "lenguadopez",
    # v7: Azúcares
    "chantilly"          : "premezcla chantilly",
    "espumilla"          : "espumilla huevo",
    "crema avellanas"    : "crema avellanas cacao",
    "gelatina frambuesa" : "gelatina azucar",
    "gelatina fresa"     : "gelatina azucar",
    "chicle fresa"       : "chicle azucar",
    "mermelada frutilla" : "mermelada mora",
    # v9: Bebidas
    "refresco"           : "bebida sin gas",
    "jugo coco"          : "agua coco",
    # v10: Bebidas
    "bebida te"          : "te",
    "agua aromatica"     : "te",
    # v12: Cereales
    "mandioca"           : "",           # v13: eliminar
    "raiz"               : "",           # v13: eliminar
    "papa chola"         : "papa cascara",
    "patacon"            : "platano verde frit",
    "canguil"            : "maiz canguil",
    # v14: Carnes — singular/plural
    "mollejas"           : "molleja",
    "alas"               : "ala",
    "patas"              : "pata",
    "cobayo"             : "",           # eliminar — "Cuy, cobayo" → queda "cuy"
    "carne"              : "",           # eliminar en carnes — "Guinea pig, meat" → "guinea pig"
    # v14: Carnes — adjetivo "fresco/a" en pescados de A
    "fresco"             : "",
    "fresca"             : "",
    # v14: Frutas — descriptores de preparación que no aportan
    "sin piel"           : "",           # bigrama — eliminar
    "con piel"           : "",           # bigrama — eliminar
    "trozos"             : "",           # eliminar
    "mitades"            : "mitados",    # variante ortográfica
    # v14: Leguminosas — tokens extra en A que diluyen score
    "grano seco"         : "",           # bigrama — eliminar
    "grano verde"        : "",           # bigrama — eliminar
    # v14: Vegetales
    "champinon"          : "hongo",      # sinónimo champiñón→hongo
    "champinones"        : "hongo",
    "papanabo"           : "papa nabo",  # regionalismo → nombre en A
    "repollo"            : "",           # eliminar — "Col, repollo, blanco" → "col blanco"
    "cubos"              : "",           # eliminar — descriptor de preparación
}

# ─────────────────────────────────────────────────────────────────
# 4. LEMATIZACIÓN
# ─────────────────────────────────────────────────────────────────

LEMAS = {
    "fritas"       : "frit",
    "frito"        : "frit",
    "frita"        : "frit",
    "freid"        : "frit",
    "cocido"       : "cocin",
    "cocida"       : "cocin",
    "cocinado"     : "cocin",
    "hervido"      : "cocin",
    "hervida"      : "cocin",
    "crudo"        : "crud",
    "cruda"        : "crud",
    "deshidratado" : "sec",
    "deshidratada" : "sec",
    "seco"         : "sec",
    "seca"         : "sec",
    "enlatado"     : "enlat",
    "enlatada"     : "enlat",
    "tostado"      : "tost",
    "tostada"      : "tost",
    "molido"       : "mol",
    "molida"       : "mol",
    "entero"       : "enter",
    "entera"       : "enter",
    "natural"      : "natur",
    "asado"        : "asad",
    "asada"        : "asad",
    "ahumado"      : "ahum",
    "ahumada"      : "ahum",
    "plancha"      : "asad",
    # v14: lemas español adicionales
    "germinada"    : "germina",
    "germinado"    : "germina",
    "hongos"       : "hongo",
    # v12: lemas inglés
    "cooked"       : "cook",
    "uncooked"     : "uncook",
    "fried"        : "fry",
    "boiled"       : "boil",
    "roasted"      : "roast",
    "toasted"      : "toast",
    "dried"        : "dry",
    "canned"       : "can",
    "salted"       : "salt",
    "unsalted"     : "unsalt",
    "peeled"       : "peel",
    "unpeeled"     : "unpeel",
    "ground"       : "grind",
    "mashed"       : "mash",
    "smoked"       : "smok",
    "steamed"      : "steam",
    "baked"        : "bake",
    "frozen"       : "freez",
    # v14: lema raw en inglés (3 chars — caso especial)
    "raw"          : "crud",
}

# ─────────────────────────────────────────────────────────────────
# 5. STOPWORDS, PARES OPUESTOS y ANIMALES
# ─────────────────────────────────────────────────────────────────

STOPWORDS_ES = {
    "de","del","la","el","los","las","en","un","una",
    "para","por","y","o","al","a","e","u",
    "se","su","sus","le","les","lo",
}

STOPWORDS_EN = {
    "of","the","a","an","and","or","with","without",
    "in","on","at","to","for","by","from",
    "its",   # v14: eliminar — genera ruido en Frutas EN ("without its skin")
    "their", # v14: eliminar — idem
    "skin",  # v14: eliminar — "without its skin" → queda solo token vacío
}

PARES_OPUESTOS = [
    ("con sal",       "sin sal"),
    ("con azucar",    "sin azucar"),
    ("con piel",      "sin piel"),
    ("con cascara",   "sin cascara"),
    ("con grasa",     "sin grasa"),
    ("con hueso",     "sin hueso"),
    ("mermelada",     "jarabe"),
    ("tomate arbol",  "tomate rinon"),
    # v12: par opuesto trigo blanca vs integral
    ("trigo blanca",  "trigo integral"),
    # inglés
    ("with salt",     "without salt"),
    ("with sugar",    "without sugar"),
    ("with skin",     "without skin"),
    ("whole",         "peeled"),
    ("white",         "whole wheat"),
    ("white",         "integral"),
]

ANIMALES = {
    "pollo", "pavo", "pato", "res", "cerdo", "borrego",
    "conejo", "cuy", "salmon", "tilapia", "atun", "sardina",
    "camaron", "corvina", "lenguadopez", "langostino",
    # inglés
    "chicken", "turkey", "duck", "beef", "pork", "lamb",
    "rabbit", "shrimp", "tuna", "sardine", "salmon", "tilapia",
}

# ─────────────────────────────────────────────────────────────────
# PREPROCESAMIENTO ESPAÑOL
# ─────────────────────────────────────────────────────────────────

def limpiar_texto(texto: str, stopwords: set) -> str:
    texto = str(texto).lower()
    texto = unidecode(texto)
    texto = re.sub(r"[,\.;:\-\(\)\"\'/\\%]", " ", texto)
    texto = re.sub(r"\d+\s*(g|ml|kg|mg|l)\b", "", texto)
    texto = re.sub(r"\b\d+\b", "", texto)
    palabras = texto.split()
    palabras = [p for p in palabras
                if p not in stopwords and p not in MARCAS]
    return re.sub(r"\s{2,}", " ", " ".join(palabras)).strip()


def aplicar_sinonimos(texto: str) -> str:
    """Reemplaza sinónimos — bigramas primero, luego unigramas.
    Elimina tokens vacíos resultantes de sinónimos que mapean a ''.
    """
    palabras = texto.split()
    resultado = []
    i = 0
    while i < len(palabras):
        if i + 1 < len(palabras):
            bigrama = palabras[i] + " " + palabras[i + 1]
            if bigrama in SINONIMOS:
                reemplazo = SINONIMOS[bigrama]
                if reemplazo:          # ignorar si el sinónimo es ""
                    resultado.append(reemplazo)
                i += 2
                continue
        reemplazo = SINONIMOS.get(palabras[i], palabras[i])
        if reemplazo:                  # ignorar tokens eliminados (raiz→"")
            resultado.append(reemplazo)
        i += 1
    return " ".join(resultado)


def lematizar(texto: str) -> str:
    """Reduce prefijos morfológicos a raíz.
    No re-lematiza palabras que ya son raíces ni claves de LEMAS cortas.
    """
    raices = set(LEMAS.values())
    palabras = texto.split()
    resultado = []
    for p in palabras:
        if p in raices:                # ya es raíz, no tocar
            resultado.append(p)
            continue
        encontrado = False
        for variante, raiz_lem in LEMAS.items():
            # Solo aplicar si la variante tiene al menos 3 chars (evita colisiones con prefijos muy cortos)
            if p.startswith(variante) and len(variante) >= 3:
                resultado.append(raiz_lem)
                encontrado = True
                break
        if not encontrado:
            resultado.append(p)
    return " ".join(resultado)


def deduplicar(texto: str) -> str:
    """Elimina tokens consecutivos duplicados (p.ej. 'yuca yuca' → 'yuca')."""
    palabras = texto.split()
    resultado = []
    for p in palabras:
        if not resultado or p != resultado[-1]:
            resultado.append(p)
    return " ".join(resultado)


def preprocesar_es(texto: str) -> str:
    t = limpiar_texto(texto, STOPWORDS_ES)
    t = aplicar_sinonimos(t)
    t = lematizar(t)
    t = deduplicar(t)
    return t


def preprocesar_en(texto: str) -> str:
    """Pipeline simplificado para inglés: limpieza + lematización."""
    t = limpiar_texto(texto, STOPWORDS_EN)
    t = lematizar(t)
    t = deduplicar(t)
    return t

# ─────────────────────────────────────────────────────────────────
# SCORER Y TÉCNICA
# ─────────────────────────────────────────────────────────────────

def score_controlado(proc_a: str, proc_b: str) -> float:
    r  = fuzz.ratio(proc_a, proc_b)
    pr = fuzz.partial_ratio(proc_a, proc_b)
    ts = fuzz.token_sort_ratio(proc_a, proc_b)
    return 0.50 * r + 0.20 * pr + 0.30 * ts


def nombre_tecnica(proc_a: str, proc_b: str) -> str:
    r  = fuzz.ratio(proc_a, proc_b)
    pr = fuzz.partial_ratio(proc_a, proc_b)
    ts = fuzz.token_sort_ratio(proc_a, proc_b)
    mejor = max(r, pr, ts)
    if mejor == ts:
        return "token_sort+NLP"
    elif mejor == pr:
        return "partial_ratio+NLP"
    return "ratio+NLP"

# ─────────────────────────────────────────────────────────────────
# PENALIZACIONES
# ─────────────────────────────────────────────────────────────────

def penalizar_opuestos(proc_b: str, proc_a: str, score: float) -> float:
    for t1, t2 in PARES_OPUESTOS:
        if (t1 in proc_b and t2 in proc_a) or (t2 in proc_b and t1 in proc_a):
            return score * 0.5
    return score


def penalizar_palabras_clave(proc_b: str, proc_a: str, score: float) -> float:
    palabras_b = proc_b.split()
    if not palabras_b:
        return score
    if palabras_b[0] not in proc_a:
        return score * 0.70
    if len(palabras_b) >= 2 and palabras_b[1] not in proc_a:
        score = score * 0.85
    return score


def penalizar_animal_equivocado(proc_b: str, proc_a: str, score: float) -> float:
    animales_b = {a for a in ANIMALES if a in proc_b}
    animales_a = {a for a in ANIMALES if a in proc_a}
    if animales_b and animales_a and animales_b != animales_a:
        return score * 0.60
    return score


def clasificar(score: float) -> str:
    if score >= UMBRAL_ALTO:
        return "ALTA"
    elif score >= UMBRAL_MEDIO:
        return "REVISAR"
    else:
        return "SIN_MATCH"

# ─────────────────────────────────────────────────────────────────
# BÚSQUEDA
# ─────────────────────────────────────────────────────────────────

def buscar_mejor(proc_b: str, proc_list: list, score_minimo: float):
    mejor_score = -1
    mejor_idx   = -1
    for i, proc_a in enumerate(proc_list):
        s = score_controlado(proc_a, proc_b)
        if s > mejor_score:
            mejor_score = s
            mejor_idx   = i
    if mejor_score >= score_minimo:
        return mejor_score, mejor_idx
    return None, None

# ─────────────────────────────────────────────────────────────────
# PIPELINE GENÉRICO (español e inglés comparten la misma lógica)
# ─────────────────────────────────────────────────────────────────

def ejecutar_pipeline(df_b_rows, df_a, col_a_nombre, col_b_nombre,
                      preprocesar_fn, cat_b_to_a, idioma="es"):
    """
    Corre el pipeline de matching para un idioma dado.
    Retorna lista de dicts con resultados.
    """
    # Pre-procesar dataset A
    proc_col = f"_proc_{idioma}"
    df_a = df_a.copy()
    df_a[proc_col] = df_a[col_a_nombre].apply(
        lambda x: preprocesar_fn(str(x)) if pd.notna(x) else ""
    )

    resultados = []
    for _, row_b in df_b_rows.iterrows():
        nombre_b  = str(row_b[col_b_nombre]) if pd.notna(row_b.get(col_b_nombre, "")) else ""
        cat_b     = str(row_b["categoria"])
        codigo_b  = row_b.get("codigo", "")
        proc_b    = preprocesar_fn(nombre_b)

        cats_a_permitidas = cat_b_to_a.get(cat_b, [])

        nombre_a_match = "—"
        cat_a_match    = "—"
        tecnica        = "—"
        score_val      = 0.0
        match_cruzado  = False

        # Paso 1: dentro de categoría mapeada
        if cats_a_permitidas:
            cands = df_a[df_a[COLUMNA_A_CATEGORIA].isin(cats_a_permitidas)]
            if not cands.empty:
                proc_list = cands[proc_col].tolist()
                orig_list = cands[col_a_nombre].tolist()
                cats_list = cands[COLUMNA_A_CATEGORIA].tolist()
                score_raw, idx = buscar_mejor(proc_b, proc_list, SCORE_MINIMO_CATEGORIA)
                if score_raw is not None:
                    nombre_a_match = orig_list[idx]
                    cat_a_match    = cats_list[idx]
                    tecnica        = nombre_tecnica(proc_list[idx], proc_b)
                    score_val      = score_raw

        # Paso 2: fallback cruzado
        if nombre_a_match == "—":
            otros = df_a[~df_a[COLUMNA_A_CATEGORIA].isin(cats_a_permitidas)] \
                    if cats_a_permitidas else df_a
            if not otros.empty:
                proc_list = otros[proc_col].tolist()
                orig_list = otros[col_a_nombre].tolist()
                cats_list = otros[COLUMNA_A_CATEGORIA].tolist()
                score_raw, idx = buscar_mejor(proc_b, proc_list, SCORE_MINIMO_CRUZADO)
                if score_raw is not None:
                    nombre_a_match = orig_list[idx]
                    cat_a_match    = cats_list[idx]
                    tecnica        = nombre_tecnica(proc_list[idx], proc_b)
                    score_val      = score_raw
                    match_cruzado  = True

        # Paso 3: penalizaciones
        if nombre_a_match != "—":
            proc_a_final = preprocesar_fn(nombre_a_match)
            score_val = penalizar_opuestos(proc_b, proc_a_final, score_val)
            score_val = penalizar_palabras_clave(proc_b, proc_a_final, score_val)
            score_val = penalizar_animal_equivocado(proc_b, proc_a_final, score_val)
            if match_cruzado:
                score_val = score_val * 0.90
            score_val = round(score_val, 1)

        estado = clasificar(score_val)

        resultados.append({
            "codigo_B"         : codigo_b,
            "nombre_B"         : nombre_b,
            f"nombre_B_proc"   : proc_b,
            "categoria_B"      : cat_b,
            "nombre_A_match"   : nombre_a_match,
            "categoria_A"      : cat_a_match,
            "score_pct"        : score_val,
            "tecnica"          : tecnica,
            "match_cruzado"    : "si" if match_cruzado else "no",
            "estado"           : estado,
            "match_manual"     : "",
            "notas"            : "",
        })

    return resultados


def ordenar_y_guardar(resultados, archivo_salida):
    df_out = pd.DataFrame(resultados)
    ORDEN_ESTADO = {"ALTA": 0, "REVISAR": 1, "SIN_MATCH": 2}
    df_out["_orden_cat"] = df_out["categoria_B"].apply(
        lambda c: ORDEN_CATEGORIAS.index(c) if c in ORDEN_CATEGORIAS else 99
    )
    df_out["_orden_estado"] = df_out["estado"].map(ORDEN_ESTADO).fillna(9)
    df_out = df_out.sort_values(
        ["_orden_cat", "_orden_estado", "score_pct"],
        ascending=[True, True, False]
    ).drop(columns=["_orden_cat", "_orden_estado"])
    df_out.to_csv(archivo_salida, index=False, encoding="utf-8-sig")
    return df_out

# ─────────────────────────────────────────────────────────────────
# RESUMEN POR CATEGORÍA
# ─────────────────────────────────────────────────────────────────

def imprimir_resumen(df_out, idioma_label):
    total  = len(df_out)
    n_alta = (df_out["estado"] == "ALTA").sum()
    n_rev  = (df_out["estado"] == "REVISAR").sum()
    n_sin  = (df_out["estado"] == "SIN_MATCH").sum()
    n_cruz = (df_out["match_cruzado"] == "si").sum()

    print(f"\n{'─'*62}")
    print(f"  [{idioma_label}] Total alimentos en B :  {total}")
    print(f"  [{idioma_label}] Coincidencia ALTA    :  {n_alta:>4}  ({n_alta/total*100:.1f}%)  >= {UMBRAL_ALTO}%")
    print(f"  [{idioma_label}] REVISAR manualmente  :  {n_rev:>4}  ({n_rev/total*100:.1f}%)  {UMBRAL_MEDIO}–{UMBRAL_ALTO-1}%")
    print(f"  [{idioma_label}] SIN MATCH            :  {n_sin:>4}  ({n_sin/total*100:.1f}%)  < {UMBRAL_MEDIO}%")
    print(f"  [{idioma_label}] Matches cruzados     :  {n_cruz:>4}")
    print(f"{'─'*62}")

    print(f"\n  {'Categoría':<38} {'ALTA':>5} {'REV':>5} {'SIN':>5} {'Total':>6}")
    print("  " + "─" * 58)
    todas_cats = ORDEN_CATEGORIAS + [
        c for c in df_out["categoria_B"].unique()
        if c not in ORDEN_CATEGORIAS
    ]
    for cat in todas_cats:
        sub = df_out[df_out["categoria_B"] == cat]
        if sub.empty:
            continue
        na = (sub["estado"] == "ALTA").sum()
        nr = (sub["estado"] == "REVISAR").sum()
        ns = (sub["estado"] == "SIN_MATCH").sum()
        print(f"  {cat:<38} {na:>5} {nr:>5} {ns:>5} {len(sub):>6}")
    print("  " + "─" * 58)

# ─────────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────────

def main():
    print("=" * 62)
    print("  TABLA DE HOMOLOGACIÓN DE ALIMENTOS  v14")
    print("  Matching en ESPAÑOL + INGLÉS")
    print("=" * 62)

    print("\n[1/5] Cargando datasets...")
    try:
        df_a = pd.read_csv(ARCHIVO_A)
        df_b = pd.read_csv(ARCHIVO_B)
    except FileNotFoundError as e:
        print(f"\n  ERROR: {e}")
        return

    print(f"  Dataset A (nutricional): {len(df_a)} registros")
    print(f"  Dataset B (bitácora):    {len(df_b)} registros")

    # Índice cat_B → [cat_A1, cat_A2, ...]
    cat_b_to_a: dict = {}
    for cat_a, cat_b in MAPEO_CATEGORIAS.items():
        cat_b_to_a.setdefault(cat_b, []).append(cat_a)
    for cat_b, cats_a in MAPEO_MULTI.items():
        cat_b_to_a[cat_b] = cats_a

    # ── PIPELINE ESPAÑOL ──────────────────────────────────────────
    print("\n[2/5] Ejecutando matching en ESPAÑOL...")
    res_es = ejecutar_pipeline(
        df_b, df_a,
        col_a_nombre=COLUMNA_A_NOMBRE_ES,
        col_b_nombre=COLUMNA_B_NOMBRE_ES,
        preprocesar_fn=preprocesar_es,
        cat_b_to_a=cat_b_to_a,
        idioma="es",
    )

    print("[3/5] Guardando resultados en español...")
    df_es = ordenar_y_guardar(res_es, ARCHIVO_SALIDA_ES)

    # ── PIPELINE INGLÉS ───────────────────────────────────────────
    print("\n[4/5] Ejecutando matching en INGLÉS...")

    # Verificar que existan columnas en inglés
    tiene_en_a = COLUMNA_A_NOMBRE_EN in df_a.columns
    tiene_en_b = COLUMNA_B_NOMBRE_EN in df_b.columns

    if not tiene_en_a or not tiene_en_b:
        print("  ADVERTENCIA: no se encontraron columnas en inglés.")
        if not tiene_en_a:
            print(f"    Falta columna '{COLUMNA_A_NOMBRE_EN}' en {ARCHIVO_A}")
        if not tiene_en_b:
            print(f"    Falta columna '{COLUMNA_B_NOMBRE_EN}' en {ARCHIVO_B}")
        print("  Se omite el pipeline en inglés.")
        df_en = pd.DataFrame()
    else:
        res_en = ejecutar_pipeline(
            df_b, df_a,
            col_a_nombre=COLUMNA_A_NOMBRE_EN,
            col_b_nombre=COLUMNA_B_NOMBRE_EN,
            preprocesar_fn=preprocesar_en,
            cat_b_to_a=cat_b_to_a,
            idioma="en",
        )
        print("[5/5] Guardando resultados en inglés...")
        df_en = ordenar_y_guardar(res_en, ARCHIVO_SALIDA_EN)

    # ── CONSOLA: RESUMEN ESPAÑOL ──────────────────────────────────
    print("\n" + "=" * 62)
    print("  RESULTADOS — ESPAÑOL")
    print("=" * 62)
    imprimir_resumen(df_es, "ES")

    # ── CONSOLA: RESUMEN INGLÉS ───────────────────────────────────
    if not df_en.empty:
        print("\n" + "=" * 62)
        print("  RESULTADOS — INGLÉS")
        print("=" * 62)
        imprimir_resumen(df_en, "EN")

        # ── COMPARATIVA ───────────────────────────────────────────
        print("\n" + "=" * 62)
        print("  COMPARATIVA  ES vs EN")
        print("=" * 62)

        sin_es = set(
            df_es[df_es["estado"] == "SIN_MATCH"]["codigo_B"].tolist()
        )
        alta_en = set(
            df_en[df_en["estado"] == "ALTA"]["codigo_B"].tolist()
        )
        rev_en = set(
            df_en[df_en["estado"] == "REVISAR"]["codigo_B"].tolist()
        )

        recuperados_alta = sin_es & alta_en
        recuperados_rev  = sin_es & rev_en

        print(f"\n  SIN_MATCH en ES que EN recupera como ALTA   : {len(recuperados_alta)}")
        print(f"  SIN_MATCH en ES que EN recupera como REVISAR: {len(recuperados_rev)}")
        print(f"  Total recuperados por inglés                 : {len(recuperados_alta | recuperados_rev)}")

        if recuperados_alta:
            print("\n  Top recuperados como ALTA en inglés:")
            sub = df_en[df_en["codigo_B"].isin(recuperados_alta)].sort_values(
                "score_pct", ascending=False
            ).head(15)
            for _, r in sub.iterrows():
                print(f"    {r['codigo_B']:<10} {r['nombre_B'][:35]:<35} → {r['nombre_A_match'][:35]:<35} [{r['score_pct']}%]")

    # ── PARÁMETROS ────────────────────────────────────────────────
    print(f"""
  Archivos guardados:
    {ARCHIVO_SALIDA_ES}
    {ARCHIVO_SALIDA_EN if not df_en.empty else "(inglés omitido)"}

  Parámetros activos:
    SCORE_MINIMO_CATEGORIA = {SCORE_MINIMO_CATEGORIA}%
    SCORE_MINIMO_CRUZADO   = {SCORE_MINIMO_CRUZADO}%
    UMBRAL_ALTO            = {UMBRAL_ALTO}%
    UMBRAL_MEDIO           = {UMBRAL_MEDIO}%
    Marcas eliminadas      = {len(MARCAS)} tokens

  Penalizaciones:
    Pares opuestos              → ×0.50
    1ª palabra clave ausente    → ×0.70
    2ª palabra clave ausente    → ×0.85
    Animal distinto             → ×0.60
    Match fuera de categoría    → ×0.90

  Versión: v14
    """)


if __name__ == "__main__":
    main()