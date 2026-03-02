import json
import pandas as pd
from rapidfuzz import process, fuzz

with open("bitacora_densidades.json") as f:
    densidades_raw = json.load(f)

alimentos_df = pd.read_excel("alimentos.xlsx")
alimentos_df.columns = alimentos_df.columns.str.strip()
alimentos_df["nombre_lower"] = alimentos_df["Alimento"].str.lower().str.strip()

# --- Densidades estándar para alimentos frescos ---
# Fuente: valores de referencia nutricional estándar
DENSIDADES_ESTANDAR = {
    "salmón": 1.05, "trucha": 1.05, "tilapia": 1.05, "corvina": 1.05,
    "atún": 1.05, "sardina": 1.05, "camarón": 1.03, "langostino": 1.03,
    "cangrejo": 1.03, "pulpo": 1.05, "calamar": 1.05, "bagre": 1.05,
    "dorado": 1.05, "jurel": 1.05, "mero": 1.05, "pargo": 1.05,
    "róbalo": 1.05, "toyo": 1.05, "sierra": 1.05, "lenguado": 1.05,
    "picudo": 1.05, "bonito": 1.05, "banderon": 1.05, "bacalao": 1.05,
    "pescado": 1.05, "caballa": 1.05, "almejas": 1.05, "ostiones": 1.05,
    "mariscos": 1.05,
    "pechuga": 1.04, "pollo": 1.04, "pavo": 1.04, "pato": 1.04,
    "codorniz": 1.04,
    "res": 1.06, "cerdo": 1.06, "borrego": 1.06, "cordero": 1.06,
    "carnero": 1.06, "ternera": 1.06, "venado": 1.06, "llama": 1.06,
    "cuy": 1.06, "conejo": 1.06, "liebre": 1.06, "carne": 1.06,
    "hígado": 1.05, "riñón": 1.05, "corazón": 1.05, "molleja": 1.05,
    "chorizo": 1.00, "salchicha": 1.00, "salami": 1.00,
    "longaniza": 1.00, "mortadela": 1.00, "jamón": 1.00,
    "pepperoni": 1.00, "chicharrón": 0.70, "tocino": 0.90,
    "chontacuro": 1.05,
    "huevo": 1.03, "clara": 1.03, "yema": 1.02, "espumilla": 0.30,
    "yogurt": 1.05, "yogur": 1.05, "queso": 1.10,
    "crema de leche": 1.00, "crema agria": 1.00,
    "leche": 1.03, "mantequilla": 0.91, "margarina": 0.91,
    "manteca": 0.88,
    "aceite": 0.92, "mayonesa": 0.91, "achiote": 0.92,
    "harina de camote": 0.55, "harina de plátano": 0.56,
    "harina de cebada": 0.38, "harina de centeno": 0.44,
    "harina de maíz": 0.48, "harina de trigo": 0.59,
    "harina de avena": 0.45, "harina de garbanzo": 0.70,
    "harina de haba": 0.60, "harina de arveja": 0.60,
    "harina de soya": 0.50, "harina de yuca": 0.64,
    "harina de quinua": 0.60, "almidón": 0.64, "maicena": 0.65,
    "harina": 0.60,
    "arroz": 0.85, "avena": 0.43, "quinua": 0.86, "amaranto": 0.86,
    "cebada": 0.68, "centeno": 0.68, "trigo": 0.80, "maíz": 0.72,
    "mote": 0.80, "morocho": 0.80, "canguil": 0.10, "granola": 0.45,
    "fréjol": 0.80, "lenteja": 0.85, "garbanzo": 0.80,
    "chocho": 0.74, "soya": 0.84, "arveja": 0.70, "haba": 0.85,
    "zanahoria": 0.64, "cebollín": 0.51, "cebolla": 0.51,
    "tomate de árbol": 0.77, "tomate": 0.67, "papa": 0.77,
    "yuca": 0.88, "camote": 0.76, "lechuga": 0.19, "espinaca": 0.24,
    "brócoli": 0.37, "pepino": 0.49, "pimiento": 0.51, "ají": 0.51,
    "ajo": 0.64, "apio": 0.35, "remolacha": 0.84, "zapallo": 0.60,
    "zucchini": 0.50, "berenjena": 0.40, "col": 0.37, "repollo": 0.37,
    "coliflor": 0.37, "acelga": 0.22, "berro": 0.26, "rúcula": 0.20,
    "perejil": 0.20, "cilantro": 0.20, "culantro": 0.20,
    "albahaca": 0.20, "orégano": 0.20, "paico": 0.20, "nabo": 0.70,
    "vainita": 0.60, "choclo": 0.69, "melloco": 0.89, "mashua": 0.90,
    "oca": 0.90, "jícama": 0.75, "palmito": 0.94, "sambo": 0.60,
    "achogcha": 0.60, "champiñón": 0.50, "hongos": 0.50,
    "espárrago": 0.35, "alcachofa": 0.48, "alfalfa": 0.20,
    "brotes": 0.56, "aguacate": 0.53,
    "plátano": 0.83, "banano": 0.83, "guineo": 0.83,
    "manzana": 0.56, "naranja": 0.56, "mandarina": 0.56,
    "toronja": 0.56, "limón": 0.56, "lima": 0.56, "piña": 0.54,
    "mango": 0.60, "uva": 0.63, "fresa": 0.56, "frutilla": 0.56,
    "mora": 0.56, "mortiño": 0.56, "arándano": 0.56, "cereza": 0.88,
    "ciruela": 0.80, "durazno": 0.80, "melocotón": 0.80, "pera": 0.61,
    "melón": 0.54, "sandía": 0.60, "papaya": 0.59, "guayaba": 0.63,
    "guanábana": 0.87, "naranjilla": 0.76, "taxo": 0.80,
    "maracuyá": 0.80, "pitahaya": 0.80, "uvilla": 0.56,
    "arazá": 0.90, "babaco": 0.75, "borojó": 1.19,
    "carambola": 0.60, "chirimoya": 0.87, "chonta": 0.90,
    "capulí": 0.80, "kiwi": 0.76, "mamey": 0.90, "membrillo": 0.80,
    "níspero": 0.80, "tamarindo": 1.07, "zapote": 0.90,
    "fruta": 0.65, "coco": 0.95,
    "pasas": 1.29, "deshidratad": 1.20, "ciruela pasa": 1.25,
    "azúcar": 0.85, "panela": 0.82, "miel": 1.40,
    "stevia": 0.60, "sucralosa": 0.60,
    "edulzante": 0.60, "endulzante": 0.60,
    "café": 0.99, "té": 1.00, "chicha": 1.02, "colada": 1.02,
    "agua": 1.00, "jugo": 1.04,
    "chía": 0.66, "linaza": 0.85, "girasol": 0.77,
    "ajonjolí": 0.55, "sésamo": 0.55, "semilla": 0.70,
    "almendra": 1.27, "nuez": 0.65, "maní": 0.55,
    "pistacho": 0.59, "macadamia": 0.67, "castaña": 0.80,
    "avellana": 0.61,
    "crema de avellana": 1.19, "crema de almendra": 1.00,
    "nutella": 1.19, "chocolate": 1.07, "cacao": 0.59,
}

def buscar_densidad_estandar(nombre_alimento):
    nombre = nombre_alimento.lower()
    claves_ordenadas = sorted(
        DENSIDADES_ESTANDAR.keys(),
        key=len,
        reverse=True
    )
    for clave in claves_ordenadas:
        if clave in nombre:
            return DENSIDADES_ESTANDAR[clave], clave
    return None, None

# --- Categorías de la bitácora que corresponden a procesados ---
CATEGORIAS_BITACORA = {
    "cereal", "galleta", "pan", "pasta", "harina", "tortilla",
    "chocolate", "caramelo", "miel", "mermelada", "helado",
    "bebida", "jugo", "té", "gaseosa", "agua", "malta",
    "embutido", "chorizo", "salchicha", "jamón", "mortadela",
    "enlatado", "atún", "sardina", "conserva",
    "aceite", "margarina", "mantequilla", "mayonesa",
    "leche", "queso", "yogurt", "crema",
    "snack", "bocadito", "chifle", "papa frita",
    "salsa", "condimento", "achiote",
    "suplemento", "cerelac", "nido",
}

def es_producto_procesado(nombre_alimento):
    """Detecta si el alimento probablemente tiene match en la bitácora."""
    nombre = nombre_alimento.lower()
    return any(clave in nombre for clave in CATEGORIAS_BITACORA)

def buscar_en_bitacora(nombre_alimento, umbral_alto=82, umbral_bajo=62):
    nombres_bitacora = [item["nombre_es"].lower() for item in densidades_raw]
    resultado = process.extractOne(
        nombre_alimento.lower(),
        nombres_bitacora,
        scorer=fuzz.token_sort_ratio
    )
    if not resultado:
        return None, 0, "SIN_MATCH"
    
    score = resultado[1]
    idx = resultado[2]
    item_match = densidades_raw[idx]
    
    if score >= umbral_alto:
        estado = "CONFIRMADO"
    elif score >= umbral_bajo:
        estado = "REVISAR"
    else:
        estado = "SIN_MATCH"
    
    return item_match, score, estado

def validar_match(nombre_alimento, nombre_bitacora, score):
    """
    Aprueba automáticamente matches semánticamente coherentes.
    Rechaza matches donde las palabras clave no tienen relación.
    """
    nombre = nombre_alimento.lower()
    match = nombre_bitacora.lower()

    # palabras clave que deben aparecer en ambos lados
    pares_coherentes = [
        ("cereal", "cereal"), ("galleta", "galleta"), ("pan", "pan"),
        ("pasta", "pasta"), ("arroz", "arroz"), ("avena", "avena"),
        ("chocolate", "chocolate"), ("granola", "granola"),
        ("queso", "queso"), ("yogurt", "yogurt"), ("leche", "leche"),
        ("atún", "atún"), ("sardina", "sardina"), ("salchicha", "salchicha"),
        ("jamón", "jamón"), ("chorizo", "chorizo"), ("aceite", "aceite"),
        ("mantequilla", "mantequilla"), ("margarina", "margarina"),
        ("miel", "miel"), ("mermelada", "mermelada"),
        ("bebida", "bebida"), ("jugo", "jugo"), ("té", "té"),
        ("harina", "harina"), ("quinua", "quinua"),
        ("fréjol", "fréjol"), ("lenteja", "lenteja"),
        ("pollo", "pollo"), ("cerdo", "cerdo"), ("res", "res"),
        ("kellogg", "kellogg"), ("nestlé", "nestlé"),
        ("quaker", "quaker"), ("supermaxi", "supermaxi"),
    ]

    # si comparten palabra clave → aprobar
    for clave_a, clave_b in pares_coherentes:
        if clave_a in nombre and clave_b in match:
            return "CONFIRMADO"

    # si score es alto → aprobar con cautela
    if score >= 75:
        return "CONFIRMADO"

    # caso contrario → mantener como REVISAR manual
    return "REVISAR_MANUAL"

# --- Ejecutar match con estrategia combinada ---
resultados = []

for _, alimento in alimentos_df.iterrows():
    nombre = alimento["Alimento"]
    
    if es_producto_procesado(nombre):
        # Buscar en bitácora
        item_match, score, estado = buscar_en_bitacora(nombre)
        
        if estado != "SIN_MATCH" and item_match:
            resultados.append({
                "estado":          estado,
                "fuente_densidad": "BITACORA",
                "id_alimento":     alimento["id"],
                "nombre_alimento": nombre,
                "codigo_bitacora": item_match["codigo"],
                "nombre_bitacora": item_match["nombre_es"],
                "score":           round(score, 1),
                "densidad_g_ml":   item_match["densidad_g_ml"],
            })
            continue
    
    # Buscar densidad estándar
    densidad_std, clave_match = buscar_densidad_estandar(nombre)
    if densidad_std:
        resultados.append({
            "estado":          "ESTANDAR",
            "fuente_densidad": f"ESTANDAR:{clave_match}",
            "id_alimento":     alimento["id"],
            "nombre_alimento": nombre,
            "codigo_bitacora": "",
            "nombre_bitacora": f"Densidad estándar ({clave_match})",
            "score":           100.0,
            "densidad_g_ml":   densidad_std,
        })
        continue
    
    # Sin match en ninguna fuente
    # Intentar igual en bitácora con umbral bajo
    item_match, score, estado = buscar_en_bitacora(nombre, umbral_alto=82, umbral_bajo=60)
    if estado != "SIN_MATCH" and item_match:
        resultados.append({
            "estado":          "REVISAR",
            "fuente_densidad": "BITACORA",
            "id_alimento":     alimento["id"],
            "nombre_alimento": nombre,
            "codigo_bitacora": item_match["codigo"],
            "nombre_bitacora": item_match["nombre_es"],
            "score":           round(score, 1),
            "densidad_g_ml":   item_match["densidad_g_ml"],
        })
    else:
        resultados.append({
            "estado":          "SIN_MATCH",
            "fuente_densidad": "NINGUNA",
            "id_alimento":     alimento["id"],
            "nombre_alimento": nombre,
            "codigo_bitacora": "",
            "nombre_bitacora": "",
            "score":           round(score, 1),
            "densidad_g_ml":   "",
        })

# --- Guardar archivos ---
df_resultado = pd.DataFrame(resultados)
df_resultado.to_csv("match_completo.csv", index=False, encoding="utf-8-sig")

df_resultado[df_resultado["estado"] == "CONFIRMADO"].to_csv(
    "match_confirmados.csv", index=False, encoding="utf-8-sig")

df_resultado[df_resultado["estado"] == "REVISAR"].to_csv(
    "match_a_revisar.csv", index=False, encoding="utf-8-sig")

df_resultado[df_resultado["estado"] == "ESTANDAR"].to_csv(
    "match_estandar.csv", index=False, encoding="utf-8-sig")

df_resultado[df_resultado["estado"] == "SIN_MATCH"].to_csv(
    "match_sin_match.csv", index=False, encoding="utf-8-sig")

# --- Resumen ---
total = len(df_resultado)
for estado in ["CONFIRMADO", "ESTANDAR", "REVISAR", "SIN_MATCH"]:
    n = (df_resultado["estado"] == estado).sum()
    print(f"{estado:12}: {n:4} ({round(n/total*100,1)}%)")


df_revisar = df_resultado[df_resultado["estado"] == "REVISAR"].copy()
df_revisar["estado_validado"] = df_revisar.apply(
    lambda r: validar_match(
        r["nombre_alimento"],
        r["nombre_bitacora"],
        r["score"]
    ), axis=1
)

# separar aprobados automáticamente de los que necesitan revisión manual
df_auto_ok = df_revisar[df_revisar["estado_validado"] == "CONFIRMADO"]
df_manual  = df_revisar[df_revisar["estado_validado"] == "REVISAR_MANUAL"]

df_auto_ok.to_csv("match_revisar_aprobados.csv", index=False, encoding="utf-8-sig")
df_manual.to_csv("match_revisar_manual.csv",    index=False, encoding="utf-8-sig")

print(f"\nDe los 208 REVISAR:")
print(f"  Aprobados automáticamente: {len(df_auto_ok)}")
print(f"  Requieren revisión manual: {len(df_manual)}")


print(f"\nTotal: {total}")
print("\nArchivos: match_completo.csv | match_confirmados.csv | "
      "match_a_revisar.csv | match_estandar.csv | match_sin_match.csv")