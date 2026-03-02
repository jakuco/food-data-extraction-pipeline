"""
matching_v6.py
==============================================================================
Homologación de Alimentos:

  TABLA 1 — Alimentos vs. Recetas
    · Fuzzy Match directo
    · Substring Fallback con priorización por campo "form"
    · Reporte de cobertura completa por receta (top 10)

  TABLA 2 — Alimentos vs. Densidades (árbol de 4 niveles)
    · Nivel 1: Fuzzy match directo (ES + EN + FAO)
    · Nivel 2: Fuzzy match sin marcas comerciales
    · Nivel 3: Imputación por promedio de subcategoría/categoría
    · Nivel 4: Regla dura física para bebidas/infusiones/jugos

Archivos requeridos: alimentos.csv · EcuadorianRecipes.json
                     bitacora.csv  · bitacora_FAO.csv
Salidas:             homologacion_alimentos_recetas.csv
                     homologacion_alimentos_densidades.csv
==============================================================================
"""

import re
import json
import numpy as np
import pandas as pd
from rapidfuzz import process, fuzz

# ══════════════════════════════════════════════════════════════════════════════
# 1. CONFIGURACIÓN GLOBAL
# ══════════════════════════════════════════════════════════════════════════════

SCORE_MIN_ES  = 80   # Fuzzy match en español (Tabla 1 y Tabla 2 Nivel 1)
SCORE_MIN_EN  = 75   # Fuzzy match en inglés / FAO
SCORE_MIN_GEN = 78   # Fuzzy match sin marcas (Nivel 2)
SCORER        = fuzz.token_sort_ratio   # tolera diferencias de orden de palabras

DENSIDAD_BEBIDA_DEFAULT = 1.0  # g/ml para regla física Nivel 4

# Palabras clave para Nivel 4 (se buscan en categoría y nombre del alimento)
PALABRAS_BEBIDA = [
    "bebida", "infusión", "infusion", "jugo", "néctar",
    "nectar", "té ", "te ", "agua", "gaseosa", "hidratante",
]

# Stop-words comerciales para Nivel 2 — patrones regex case-insensitive
STOP_WORDS_COMERCIALES: list[str] = [
    # Marcas ecuatorianas / regionales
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
    r"wá\b", r"liv\s+tea", r"inca\s+kola", r"hatsu\s+tea",
    r"forestea", r"eco\s+b", r"nicetea", r"tesalia\s+ice",
    r"citric\b", r"scorpii", r"bar\s+helper", r"britvic", r"clamato",
    r"welchito", r"herdez", r"aqua\s+live", r"gofit\b",
    r"tampico", r"pura\s+crema", r"vive\s+soy", r"coconut\b",
    r"oriental\b", r"nido\b", r"grand\s+mother",
    # Marcas internacionales
    r"kellogg?'?s?", r"quaker\b", r"maggi\b", r"nestl[eé]\b",
    r"nutella\b", r"ferrero\b", r"nabisco\b", r"doritos\b",
    r"maxipan\b", r"bianchi\b", r"chocolisto\b", r"milo\b",
    r"red\s+bull", r"v220\b", r"del\s+valle", r"welch'?s?\b",
    r"parmalat\b", r"arcor\b", r"cerelac\b", r"all.?bran\b",
    r"special\s+k\b", r"trix\b", r"nesquik\b", r"cheetos\b",
    r"k.?chitos\b", r"tostachos\b", r"dippas\b", r"gudiz\b",
    r"palomitas\b", r"sun\s+chips\b",
    # Descriptores de sabor/presentación que penalizan el match
    r"sabor\s+a(\s+\w+){0,3}",
    r"con\s+sabor(\s+a)?",
    r"sin\s+az[uú]car\s+adicionada",
    r"bajo\s+en\s+calor[ií]as",
    r"libre\s+de\s+calor[ií]as",
    r"sin\s+calor[ií]as",
    r"con\s+vitaminas?\s+[a-z0-9\s,y]+",
    r"con\s+minerales", r"con\s+probi[oó]ticos",
    r"larga\s+vida(\s+uht)?", r"ultrapasteurizada",
    r"pasteurizada", r"deslactosada", r"horneado",
    r"sin\s+colorantes", r"sin\s+az[uú]car",
    r"endulzad[oa]\s+con\s+\w+", r"no\s+contiene\s+colorantes",
    r"con\s+prebi[oó]ticos", r"con\s+electrolitos",
    r"baja\s+en\s+calor[ií]as", r"\boriginal\b", r"promedio",
]

# ══════════════════════════════════════════════════════════════════════════════
# 2. FUNCIONES DE LIMPIEZA Y MATCHING
# ══════════════════════════════════════════════════════════════════════════════

def limpiar_texto(texto) -> str:
    """
    Limpieza base para columnas de cruce:
      · Minúsculas + strip
      · Normalización de acentos españoles
      · Eliminación de caracteres no alfanuméricos (excepto espacios)
      · Colapso de espacios múltiples
    """
    if not isinstance(texto, str) or not texto.strip():
        return ""
    t = texto.lower().strip()
    for ac, rep in {"á":"a","é":"e","í":"i","ó":"o","ú":"u",
                    "ü":"u","ñ":"n","à":"a","è":"e","ì":"i",
                    "ò":"o","ù":"u"}.items():
        t = t.replace(ac, rep)
    t = re.sub(r"[^a-z0-9\s]", " ", t)
    t = re.sub(r"\s+",          " ", t).strip()
    return t


# Compilar stop-words una sola vez para eficiencia
_PATRON_MARCAS = re.compile(
    "|".join(f"(?:{p})" for p in STOP_WORDS_COMERCIALES),
    flags=re.IGNORECASE | re.UNICODE,
)

def limpiar_marcas(texto_limpio: str) -> str:
    """
    Elimina marcas comerciales y descriptores de sabor/presentación.
    Retorna el 'sustantivo base' del alimento.
    Ej: 'te negro sabor a limon fuze tea' → 'te negro'
    """
    if not texto_limpio:
        return ""
    resultado = _PATRON_MARCAS.sub(" ", texto_limpio)
    return re.sub(r"\s+", " ", resultado).strip()


def fuzzy_match_serie(serie_query: pd.Series,
                      lista_catalogo: list,
                      score_minimo: int,
                      scorer=SCORER) -> pd.DataFrame:
    """
    Aplica rapidfuzz.process.extractOne a cada elemento de `serie_query`
    contra `lista_catalogo`. Retorna DataFrame (mismo índice) con:
      texto_match  → mejor coincidencia (None si no supera umbral)
      score_match  → puntuación 0-100
      idx_catalogo → posición en lista_catalogo (None si sin match)
    """
    resultados = []
    for query in serie_query:
        if not query:
            resultados.append((None, 0.0, None))
            continue
        m = process.extractOne(query, lista_catalogo,
                               scorer=scorer, score_cutoff=score_minimo)
        resultados.append((m[0], float(m[1]), m[2]) if m else (None, 0.0, None))
    return pd.DataFrame(resultados,
                        columns=["texto_match", "score_match", "idx_catalogo"],
                        index=serie_query.index)


def aplicar_nivel_fuzzy(tabla, query_col, catalogo_limpio, catalogo_orig,
                        get_densidad, score_minimo, etiqueta_fuente,
                        metodo_label) -> int:
    """
    Ejecuta un nivel de fuzzy matching sobre filas con metodo_asignacion=='Sin Match'.
    Modifica `tabla` in-place. Retorna número de filas nuevas resueltas.
    """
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


def buscar_por_subcadena(ingredient_clean: str,
                         form_clean,
                         catalogo_df: pd.DataFrame) -> str | None:
    """
    Busca ingredient_clean como subcadena exacta (word boundary) en el catálogo,
    aplicando filtro anti-saborizantes y selección por nombre más corto.

    Pasos:
      1. Filtra candidatos donde ingredient_clean ⊆ alimento_clean  (word boundary)
      2. Filtro anti-saborizantes: excluye alimentos con "sabor a" o "relleno de"
         a menos que el propio ingrediente los mencione explícitamente.
         Ej: buscar "miel" no devuelve "cereal con miel sabor a canela".
      3. Si form_clean es un string válido, prioriza candidatos que contengan
         esa palabra (si el filtro vacía el resultado, usa todos los candidatos).
      4. Penalización por longitud: ordena candidatos de más corto a más largo
         y selecciona el primero. "Miel" gana sobre "Cereal con miel, Kellog's".
    """
    if not ingredient_clean:
        return None

    # ── Paso 1: candidatos por word boundary ──────────────────────────────
    patron = r"\b" + re.escape(ingredient_clean) + r"\b"
    mask   = catalogo_df["alimento_clean"].str.contains(patron, regex=True, na=False)
    candidatos = catalogo_df[mask].copy()

    if candidatos.empty:
        return None

    # ── Paso 2: filtro anti-saborizantes ──────────────────────────────────
    # Términos de composición que indican alimento compuesto/procesado
    TERMINOS_COMPUESTO = ["sabor a", "relleno de"]

    for termino in TERMINOS_COMPUESTO:
        termino_clean = limpiar_texto(termino)
        # Solo aplicar el filtro si el ingrediente buscado NO menciona el término
        # (ej: si busco "chocolate sabor a...", no filtro)
        if termino_clean not in ingredient_clean:
            sin_termino = candidatos[
                ~candidatos["alimento_clean"].str.contains(
                    re.escape(termino_clean), regex=True, na=False
                )
            ]
            # Aplicar solo si deja al menos un candidato
            if not sin_termino.empty:
                candidatos = sin_termino

    # ── Paso 3: priorización por form ─────────────────────────────────────
    # Blindar form_clean: solo usar si es string no vacío (descarta float NaN)
    form_valido = isinstance(form_clean, str) and form_clean.strip()
    if form_valido:
        con_form = candidatos[
            candidatos["alimento_clean"].str.contains(
                re.escape(form_clean.strip()), regex=True, na=False
            )
        ]
        # Si el filtro por form no vacía el resultado, aplicarlo
        if not con_form.empty:
            candidatos = con_form

    # ── Paso 4: seleccionar el nombre más corto (penalización por longitud) ─
    candidatos = candidatos.copy()
    candidatos["_len"] = candidatos["alimento_clean"].str.len()
    candidatos = candidatos.sort_values("_len")

    return candidatos.iloc[0]["alimento"]


# ══════════════════════════════════════════════════════════════════════════════
# 3. CARGA Y PREPARACIÓN DE DATOS
# ══════════════════════════════════════════════════════════════════════════════

print("=" * 68)
print("CARGANDO ARCHIVOS...")
print("=" * 68)

# ── alimentos.csv ──────────────────────────────────────────────────────────
df_alimentos = pd.read_csv("alimentos.csv")
df_alimentos["alimento_clean"]     = df_alimentos["alimento"].apply(limpiar_texto)
df_alimentos["nombre_en_clean"]    = df_alimentos["nombre_en_ingles"].apply(limpiar_texto)
df_alimentos["alimento_generico"]  = df_alimentos["alimento_clean"].apply(limpiar_marcas)
df_alimentos["nombre_en_generico"] = df_alimentos["nombre_en_clean"].apply(limpiar_marcas)
df_alimentos["categoria"]          = df_alimentos["categoria"].fillna("").str.strip()
df_alimentos["subcategoria"]       = df_alimentos["subcategoria"].fillna("").str.strip()
print(f"✅ alimentos.csv          → {len(df_alimentos):>5} filas")

# ── EcuadorianRecipes.json ─────────────────────────────────────────────────
with open("EcuadorianRecipes.json", "r", encoding="utf-8") as f:
    recetas_raw = json.load(f)

df_recetas = pd.json_normalize(
    recetas_raw,
    record_path=["ingredients"],
    meta=["id", "title", "category"],
    errors="ignore",
)
df_recetas["ingredient_clean"] = df_recetas["ingredient"].apply(limpiar_texto)
# Preservar campo "form" para el substring fallback
df_recetas["form_clean"] = df_recetas["form"].apply(
    lambda x: limpiar_texto(x) if pd.notna(x) else None
)

# Catálogo deduplicado de ingredientes únicos
ings_unicos = (df_recetas[["ingredient", "ingredient_clean"]]
               .drop_duplicates(subset="ingredient_clean")
               .reset_index(drop=True))
cat_ing_limpio = ings_unicos["ingredient_clean"].tolist()
cat_ing_orig   = ings_unicos["ingredient"].tolist()
mapa_ing       = dict(zip(cat_ing_limpio, cat_ing_orig))
print(f"✅ EcuadorianRecipes.json → {len(df_recetas):>5} filas | "
      f"{len(ings_unicos)} ingredientes únicos")

# ── bitacora.csv ───────────────────────────────────────────────────────────
df_bitacora = pd.read_csv("bitacora.csv")
df_bitacora["nombre_es_clean"] = df_bitacora["nombre_es"].apply(limpiar_texto)
df_bitacora["nombre_en_clean"] = df_bitacora["nombre_en"].apply(limpiar_texto)
df_bitacora["densidad_g_ml"]   = pd.to_numeric(df_bitacora["densidad_g_ml"], errors="coerce")
df_bitacora = df_bitacora.drop_duplicates(subset="nombre_es_clean").reset_index(drop=True)

cat_bit_es_lim  = df_bitacora["nombre_es_clean"].tolist()
cat_bit_es_orig = df_bitacora["nombre_es"].fillna("").tolist()
cat_bit_en_lim  = df_bitacora["nombre_en_clean"].fillna("").tolist()
cat_bit_en_orig = df_bitacora["nombre_en"].fillna("").tolist()
print(f"✅ bitacora.csv           → {len(df_bitacora):>5} filas")

# ── bitacora_FAO.csv ───────────────────────────────────────────────────────
df_fao = pd.read_csv("bitacora_FAO.csv")
df_fao["food_name_clean"] = df_fao["food_name"].apply(limpiar_texto)
df_fao["density_g_ml"]    = pd.to_numeric(df_fao["density_g_ml"], errors="coerce")
df_fao = df_fao.drop_duplicates(subset="food_name_clean").reset_index(drop=True)

cat_fao_lim  = df_fao["food_name_clean"].tolist()
cat_fao_orig = df_fao["food_name"].tolist()
print(f"✅ bitacora_FAO.csv       → {len(df_fao):>5} filas")


# ══════════════════════════════════════════════════════════════════════════════
# 4. TABLA 1 — ALIMENTOS vs. RECETAS
#    Paso A: Fuzzy Match directo
#    Paso B: Substring Fallback para ingredientes sin match
#    Paso C: Reporte de cobertura completa por receta
# ══════════════════════════════════════════════════════════════════════════════

print("\n" + "=" * 68)
print("TABLA 1 — Alimentos vs. Recetas")
print("=" * 68)

# ── Paso A: Fuzzy Match directo ────────────────────────────────────────────
print("  [A] Fuzzy matching alimentos → ingredientes de recetas...")
matches_recetas = fuzzy_match_serie(
    df_alimentos["alimento_clean"], cat_ing_limpio, SCORE_MIN_ES
)

tabla1 = df_alimentos[["alimento", "nombre_en_ingles", "alimento_clean"]].copy()
tabla1["ingredient_match"] = matches_recetas["texto_match"].map(
    lambda x: mapa_ing.get(x) if x else None
)
tabla1["score_receta"]   = matches_recetas["score_match"].replace(0.0, np.nan)
tabla1["en_recetas"]     = tabla1["ingredient_match"].notna()
tabla1["metodo_t1"]      = tabla1["en_recetas"].map(
    {True: "Fuzzy Match", False: "Sin Match"}
)

n_fuzzy = int(tabla1["en_recetas"].sum())
print(f"       → {n_fuzzy} matches ({100*n_fuzzy/len(tabla1):.1f}%)")

# ── Metadata de recetas (hasta 3 títulos por ingrediente) ─────────────────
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
    lambda x: mapa_meta[x]["num_recetas"]         if x in mapa_meta else np.nan
)
tabla1["recetas_que_lo_usan"] = tabla1["ingredient_match"].map(
    lambda x: mapa_meta[x]["recetas_que_lo_usan"] if x in mapa_meta else None
)

# ── Paso B: Substring Fallback ─────────────────────────────────────────────
print("  [B] Substring Fallback para ingredientes sin match...")

# Catálogo liviano para búsqueda por subcadena
df_alimentos_sub = df_alimentos[["alimento", "alimento_clean"]].copy()

# Ingredientes únicos del JSON que NO tuvieron match fuzzy
# Se usa left join con indicator para identificarlos eficientemente
ings_matcheados = pd.DataFrame({
    "ingredient_clean": [
        limpiar_texto(v) for v in tabla1.loc[tabla1["en_recetas"], "ingredient_match"].dropna()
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

print(f"       → {len(ings_sin_match)} ingredientes únicos sin match fuzzy")

# Construir mapa: ingredient_clean → nombre original de alimento matcheado
# Se ejecuta una sola vez sobre los únicos, no sobre todo df_recetas
mapa_substring: dict[str, str] = {}

for _, row in ings_sin_match.iterrows():
    resultado = buscar_por_subcadena(
        row["ingredient_clean"],
        row["form_clean"],
        df_alimentos_sub,
    )
    if resultado:
        mapa_substring[row["ingredient_clean"]] = resultado

print(f"       → {len(mapa_substring)} nuevos matches por subcadena encontrados")

# Actualizar tabla1: asignar matches de subcadena a los alimentos correspondientes
# Invertimos la lógica: para cada alimento sin match, ¿algún ingrediente del
# mapa apunta a ese alimento?
mapa_inv_substring: dict[str, str] = {
    alimento_orig: ing_clean
    for ing_clean, alimento_orig in mapa_substring.items()
}

sin_match_mask = ~tabla1["en_recetas"]
for idx in tabla1[sin_match_mask].index:
    alimento_val = tabla1.at[idx, "alimento"]
    if alimento_val in mapa_inv_substring:
        ing_clean_key = mapa_inv_substring[alimento_val]
        # Recuperar nombre original del ingrediente
        fila_ing = ings_sin_match[ings_sin_match["ingredient_clean"] == ing_clean_key]
        if not fila_ing.empty:
            ing_orig = fila_ing.iloc[0]["ingredient"]
            tabla1.at[idx, "ingredient_match"]   = ing_orig
            tabla1.at[idx, "score_receta"]        = np.nan   # sin score fuzzy
            tabla1.at[idx, "en_recetas"]          = True
            tabla1.at[idx, "metodo_t1"]           = "Substring Fallback"
            # Enriquecer metadata si existe
            if ing_orig in mapa_meta:
                tabla1.at[idx, "num_recetas"]         = mapa_meta[ing_orig]["num_recetas"]
                tabla1.at[idx, "recetas_que_lo_usan"] = mapa_meta[ing_orig]["recetas_que_lo_usan"]

# Resumen Tabla 1
n_substring  = int((tabla1["metodo_t1"] == "Substring Fallback").sum())
n_total_t1   = int(tabla1["en_recetas"].sum())
n_sin_match  = int((~tabla1["en_recetas"]).sum())

# Limpiar columna de trabajo y ordenar columnas finales
tabla1.drop(columns=["alimento_clean"], inplace=True)
cols_t1 = ["alimento", "nombre_en_ingles", "ingredient_match",
           "score_receta", "en_recetas", "metodo_t1",
           "num_recetas", "recetas_que_lo_usan"]
tabla1  = tabla1[[c for c in cols_t1 if c in tabla1.columns]]

print(f"  ✅ Tabla 1 lista | Total matches: {n_total_t1} / {len(tabla1)} "
      f"({100*n_total_t1/len(tabla1):.1f}%)")
print(f"       Fuzzy Match:        {n_fuzzy}")
print(f"       Substring Fallback: {n_substring}")
print(f"       Sin Match:          {n_sin_match}")

# ── Paso C: Reporte de cobertura completa por receta ──────────────────────
print("\n" + "=" * 68)
print("REPORTE — Cobertura de Ingredientes por Receta")
print("=" * 68)

# Total de ingredientes únicos requeridos por cada receta
total_por_receta = (
    df_recetas
    .groupby(["id", "title"])
    .agg(total_ingredientes=("ingredient", "nunique"))
    .reset_index()
    .rename(columns={"id": "id_receta", "title": "titulo_receta"})
)

# Determinar qué ingredientes hicieron match (fuzzy o substring)
alimentos_con_match = set(
    tabla1.loc[tabla1["en_recetas"], "ingredient_match"]
    .dropna()
    .str.lower()
    .str.strip()
)

df_recetas["hizo_match"] = (
    df_recetas["ingredient"]
    .str.lower()
    .str.strip()
    .isin(alimentos_con_match)
)

matcheados_por_receta = (
    df_recetas[df_recetas["hizo_match"]]
    .groupby(["id", "title"])
    .agg(ingredientes_matcheados=("ingredient", "nunique"))
    .reset_index()
    .rename(columns={"id": "id_receta", "title": "titulo_receta"})
)

# Cruzar métricas y calcular cobertura
cobertura_recetas = pd.merge(
    total_por_receta,
    matcheados_por_receta,
    on=["id_receta", "titulo_receta"],
    how="left",
)
cobertura_recetas["ingredientes_matcheados"] = (
    cobertura_recetas["ingredientes_matcheados"].fillna(0).astype(int)
)
cobertura_recetas["pct_cobertura"] = (
    cobertura_recetas["ingredientes_matcheados"]
    / cobertura_recetas["total_ingredientes"] * 100
).round(1)

# Recetas con 100% de cobertura
recetas_completas = (
    cobertura_recetas[
        cobertura_recetas["ingredientes_matcheados"]
        == cobertura_recetas["total_ingredientes"]
    ]
    .sort_values("total_ingredientes", ascending=False)
    .reset_index(drop=True)
)

total_recetas_evaluadas = len(total_por_receta)
total_recetas_completas = len(recetas_completas)

print(f"  Total de recetas evaluadas       : {total_recetas_evaluadas}")
print(f"  Recetas con 100%% de ingredientes : {total_recetas_completas} "
      f"({100*total_recetas_completas/total_recetas_evaluadas:.1f}%)")
print(f"\n  Top 10 recetas con cobertura completa "
      f"(ordenadas por nº de ingredientes desc.):")
print("  " + "─" * 60)

pd.set_option("display.max_colwidth", 45)
pd.set_option("display.width", 200)
top10 = recetas_completas[["id_receta", "titulo_receta", "total_ingredientes"]].head(10)
print(top10.to_string(index=False))
print("=" * 68)

# ── Exportar debug JSON de Tabla 1 ────────────────────────────────────────
tabla1.to_json(
    "data/debug_tabla1_matches.json",
    orient="records",
    indent=4,
    force_ascii=False,   # preserva caracteres UTF-8 (tildes, ñ, etc.)
)
print("\n  📋 Debug exportado → debug_tabla1_matches.json")


# ══════════════════════════════════════════════════════════════════════════════
# 5. TABLA 2 — ALIMENTOS vs. DENSIDADES (Árbol de 4 niveles)
# ══════════════════════════════════════════════════════════════════════════════

print("\n" + "=" * 68)
print("TABLA 2 — Alimentos vs. Densidades  [Árbol de 4 niveles]")
print("=" * 68)

# Inicializar con dtype Float64 nullable para evitar LossySetitemError
tabla2 = df_alimentos[[
    "alimento", "nombre_en_ingles", "categoria", "subcategoria",
    "alimento_clean", "nombre_en_clean", "alimento_generico", "nombre_en_generico"
]].copy()

tabla2["densidad_final_g_ml"] = pd.array([np.nan] * len(tabla2), dtype="Float64")
tabla2["nombre_homologado"]   = pd.array([None]   * len(tabla2), dtype=object)
tabla2["score_match"]         = pd.array([np.nan] * len(tabla2), dtype="Float64")
tabla2["fuente_catalogo"]     = "—"
tabla2["metodo_asignacion"]   = "Sin Match"

# ── Nivel 1: Match Directo ─────────────────────────────────────────────────
print("\n  ┌─ NIVEL 1: Match Directo (Fuzzy nombre completo) ───────────────")

n1a = aplicar_nivel_fuzzy(
    tabla2, "alimento_clean", cat_bit_es_lim, cat_bit_es_orig,
    lambda i: df_bitacora.loc[i, "densidad_g_ml"],
    SCORE_MIN_ES, "Nacional-ES", "Nivel 1: Match Directo (Nacional-ES)",
)
print(f"  │  [1a] Nacional-ES  → {n1a:>4} matches")

n1b = aplicar_nivel_fuzzy(
    tabla2, "nombre_en_clean", cat_bit_en_lim, cat_bit_en_orig,
    lambda i: df_bitacora.loc[i, "densidad_g_ml"],
    SCORE_MIN_EN, "Nacional-EN", "Nivel 1: Match Directo (Nacional-EN)",
)
print(f"  │  [1b] Nacional-EN  → {n1b:>4} matches")

n1c = aplicar_nivel_fuzzy(
    tabla2, "nombre_en_clean", cat_fao_lim, cat_fao_orig,
    lambda i: df_fao.loc[i, "density_g_ml"],
    SCORE_MIN_EN, "FAO-EN", "Nivel 1: Match Directo (FAO-EN)",
)
print(f"  │  [1c] FAO-EN       → {n1c:>4} matches")
pendientes_n1 = (tabla2["metodo_asignacion"] == "Sin Match").sum()
print(f"  └─ Subtotal          → {n1a+n1b+n1c:>4} | Pendientes: {pendientes_n1}")

# ── Nivel 2: Match sin Marcas ──────────────────────────────────────────────
print("\n  ┌─ NIVEL 2: Match Genérico (Fuzzy sin marcas/sabores) ───────────")

n2a = aplicar_nivel_fuzzy(
    tabla2, "alimento_generico", cat_bit_es_lim, cat_bit_es_orig,
    lambda i: df_bitacora.loc[i, "densidad_g_ml"],
    SCORE_MIN_GEN, "Nacional-ES", "Nivel 2: Match sin Marcas (Nacional-ES)",
)
print(f"  │  [2a] Nacional-ES  → {n2a:>4} matches")

n2b = aplicar_nivel_fuzzy(
    tabla2, "nombre_en_generico", cat_bit_en_lim, cat_bit_en_orig,
    lambda i: df_bitacora.loc[i, "densidad_g_ml"],
    SCORE_MIN_GEN, "Nacional-EN", "Nivel 2: Match sin Marcas (Nacional-EN)",
)
print(f"  │  [2b] Nacional-EN  → {n2b:>4} matches")

n2c = aplicar_nivel_fuzzy(
    tabla2, "nombre_en_generico", cat_fao_lim, cat_fao_orig,
    lambda i: df_fao.loc[i, "density_g_ml"],
    SCORE_MIN_GEN, "FAO-EN", "Nivel 2: Match sin Marcas (FAO-EN)",
)
print(f"  │  [2c] FAO-EN       → {n2c:>4} matches")
pendientes_n2 = (tabla2["metodo_asignacion"] == "Sin Match").sum()
print(f"  └─ Subtotal          → {n2a+n2b+n2c:>4} | Pendientes: {pendientes_n2}")

# ── Nivel 3: Imputación por Promedio de Subcategoría/Categoría ────────────
print("\n  ┌─ NIVEL 3: Imputación por Promedio Subcategoría/Categoría ──────")

resueltos = tabla2["metodo_asignacion"] != "Sin Match"

promedio_subcat = (
    tabla2[resueltos & (tabla2["subcategoria"] != "")]
    .groupby(["categoria", "subcategoria"])["densidad_final_g_ml"]
    .mean()
)
promedio_cat = (
    tabla2[resueltos]
    .groupby("categoria")["densidad_final_g_ml"]
    .mean()
)

mask_n3 = tabla2["metodo_asignacion"] == "Sin Match"
n3 = 0

for idx in tabla2[mask_n3].index:
    cat    = tabla2.at[idx, "categoria"]
    subcat = tabla2.at[idx, "subcategoria"]
    dens   = np.nan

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

pendientes_n3 = (tabla2["metodo_asignacion"] == "Sin Match").sum()
print(f"  │  Imputados         → {n3:>4}")
print(f"  └─ Subtotal          → {n3:>4} | Pendientes: {pendientes_n3}")

# ── Nivel 4: Regla Dura Física (Bebidas) ──────────────────────────────────
print("\n  ┌─ NIVEL 4: Regla Dura — Bebidas / Infusiones / Jugos ───────────")

patron_bebida = re.compile(
    "|".join(re.escape(p) for p in PALABRAS_BEBIDA),
    flags=re.IGNORECASE,
)
mask_n4 = tabla2["metodo_asignacion"] == "Sin Match"
n4 = 0

for idx in tabla2[mask_n4].index:
    cat      = tabla2.at[idx, "categoria"]
    alimento = tabla2.at[idx, "alimento"]
    if ("100 ml" in cat.lower()
            or patron_bebida.search(cat)
            or patron_bebida.search(alimento)):
        tabla2.at[idx, "densidad_final_g_ml"] = DENSIDAD_BEBIDA_DEFAULT
        tabla2.at[idx, "nombre_homologado"]   = "[Regla bebida: 1.0 g/ml]"
        tabla2.at[idx, "score_match"]         = np.nan
        tabla2.at[idx, "fuente_catalogo"]     = "Regla Física"
        tabla2.at[idx, "metodo_asignacion"]   = "Nivel 4: Regla Bebida"
        n4 += 1

pendientes_n4 = (tabla2["metodo_asignacion"] == "Sin Match").sum()
print(f"  │  Aplicados         → {n4:>4}")
print(f"  └─ Subtotal          → {n4:>4} | Sin resolver: {pendientes_n4}")

# Limpiar columnas de trabajo y ordenar salida
tabla2.drop(columns=["alimento_clean", "nombre_en_clean",
                     "alimento_generico", "nombre_en_generico"],
            inplace=True)
cols_t2 = ["alimento", "nombre_en_ingles", "categoria", "subcategoria",
           "nombre_homologado", "densidad_final_g_ml",
           "fuente_catalogo", "score_match", "metodo_asignacion"]
tabla2 = tabla2[[c for c in cols_t2 if c in tabla2.columns]]

total_resueltos = (tabla2["metodo_asignacion"] != "Sin Match").sum()
print(f"\n  {'─'*52}")
print(f"  RESUMEN TABLA 2")
print(f"  {'─'*52}")
print(tabla2["metodo_asignacion"].value_counts().to_string())
print(f"  {'─'*52}")
print(f"  Cobertura total: {total_resueltos} / {len(tabla2)} "
      f"({100*total_resueltos/len(tabla2):.1f}%)")


# ══════════════════════════════════════════════════════════════════════════════
# 6. VISTA PREVIA EN CONSOLA
# ══════════════════════════════════════════════════════════════════════════════

pd.set_option("display.max_colwidth", 40)
pd.set_option("display.width", 220)

print("\n" + "=" * 68)
print("TABLA 1 — Primeros 8 matches (fuzzy + substring):")
print("=" * 68)
print(tabla1[tabla1["en_recetas"]].head(8).to_string(index=False))

print("\n" + "=" * 68)
print("TABLA 2 — 3 ejemplos por cada método de asignación:")
print("=" * 68)
preview_cols = ["alimento", "densidad_final_g_ml",
                "fuente_catalogo", "score_match", "metodo_asignacion"]
for metodo in tabla2["metodo_asignacion"].unique():
    subset = tabla2[tabla2["metodo_asignacion"] == metodo][preview_cols].head(3)
    print(f"\n  [{metodo}]")
    print(subset.to_string(index=False))


# ══════════════════════════════════════════════════════════════════════════════
# 7. EXPORTAR
# ══════════════════════════════════════════════════════════════════════════════

tabla1.to_csv("data/homologacion_alimentos_recetas.csv",    index=False, encoding="utf-8-sig")
tabla2.to_csv("data/homologacion_alimentos_densidades.csv", index=False, encoding="utf-8-sig")

print("\n" + "=" * 68)
print("✅ Archivos exportados:")
print("   → homologacion_alimentos_recetas.csv")
print("   → homologacion_alimentos_densidades.csv")
print("   → debug_tabla1_matches.json")
print("=" * 68)