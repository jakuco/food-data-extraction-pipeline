"""
embeddings_test_csv.py  v1
==========================
Convierte los alimentos del CSV de composición nutricional en embeddings
usando Ollama local con el modelo bge-m3:567m.

Mide el tiempo total y por alimento, y guarda los resultados en un JSON.

Uso:
    pip install ollama pandas
    ollama pull bge-m3:567m          # si aún no lo tienes
    python embeddings_test_csv.py                                   # valores por defecto
    python embeddings_test_csv.py alimentos.csv                     # CSV custom
    python embeddings_test_csv.py alimentos.csv embeddings.json     # output custom
"""

import sys
import json
import time
import pandas as pd
import ollama


# ═══════════════════════════════════════════════════════════════════════════════
# CONFIGURACIÓN
# ═══════════════════════════════════════════════════════════════════════════════

INPUT_FILE  = sys.argv[1] if len(sys.argv) > 1 else "alimentos.csv"
OUTPUT_FILE = sys.argv[2] if len(sys.argv) > 2 else "embeddings_alimentos.json"
MODEL       = "bge-m3:567m"

# Columnas numéricas con su etiqueta legible para el texto
NUTRIENT_LABELS = {
    "energia_kcal"     : ("Energía",          "kcal"),
    "proteina_g"       : ("Proteína",          "g"),
    "grasa_total_g"    : ("Grasa total",       "g"),
    "carbohidratos_g"  : ("Carbohidratos",     "g"),
    "fibra_g"          : ("Fibra",             "g"),
    "ags_g"            : ("Ácidos grasos sat.", "g"),
    "agm_g"            : ("Ácidos grasos mono.", "g"),
    "agpi_g"           : ("Ácidos grasos poli.", "g"),
    "colesterol_mg"    : ("Colesterol",        "mg"),
    "calcio_mg"        : ("Calcio",            "mg"),
    "fosforo_mg"       : ("Fósforo",           "mg"),
    "hierro_mg"        : ("Hierro",            "mg"),
    "potasio_mg"       : ("Potasio",           "mg"),
    "sodio_mg"         : ("Sodio",             "mg"),
    "zinc_mg"          : ("Zinc",              "mg"),
    "vitamina_c_mg"    : ("Vitamina C",        "mg"),
    "vitamina_a_ug_ere": ("Vitamina A",        "µg ERE"),
    "folatos_ug"       : ("Folatos",           "µg"),
    "vitamina_b12_ug"  : ("Vitamina B12",      "µg"),
}


# ═══════════════════════════════════════════════════════════════════════════════
# CONSTRUCCIÓN DEL TEXTO A EMBEDER
# ═══════════════════════════════════════════════════════════════════════════════

def fmt(val) -> str | None:
    """Formatea un valor numérico; devuelve None si es NaN o vacío."""
    try:
        f = float(val)
        if pd.isna(f):
            return None
        # Sin decimales si es entero, con hasta 2 si no
        return str(int(f)) if f == int(f) else f"{f:.2f}".rstrip('0').rstrip('.')
    except (TypeError, ValueError):
        return None


def build_embedding_text(row: pd.Series) -> str:
    """
    Construye un texto representativo del alimento para generar el embedding.
    Combina identidad, clasificación y perfil nutricional completo.
    """
    parts = []

    # ── Identidad ──────────────────────────────────────────────────────────────
    nombre = str(row.get("alimento", "")).strip()
    if nombre:
        parts.append(f"Alimento: {nombre}")

    nombre_en = str(row.get("nombre_en_ingles", "")).strip()
    if nombre_en and nombre_en.lower() not in ("nan", ""):
        parts.append(f"Nombre en inglés: {nombre_en}")

    # ── Clasificación ──────────────────────────────────────────────────────────
    categoria = str(row.get("categoria", "")).strip()
    if categoria and categoria.lower() not in ("nan", ""):
        parts.append(f"Categoría: {categoria}")

    subcategoria = str(row.get("subcategoria", "")).strip()
    if subcategoria and subcategoria.lower() not in ("nan", ""):
        parts.append(f"Subcategoría: {subcategoria}")

    # ── Perfil nutricional por 100g ────────────────────────────────────────────
    nutrient_lines = []
    for col, (label, unit) in NUTRIENT_LABELS.items():
        v = fmt(row.get(col))
        if v is not None:
            nutrient_lines.append(f"{label}: {v} {unit}")

    if nutrient_lines:
        parts.append("Composición por 100g:\n  " + "\n  ".join(nutrient_lines))

    return "\n".join(parts)


# ═══════════════════════════════════════════════════════════════════════════════
# GENERACIÓN DE EMBEDDINGS
# ═══════════════════════════════════════════════════════════════════════════════

def generate_embedding(text: str) -> tuple[list[float], float]:
    """Llama a Ollama y devuelve (embedding, tiempo_en_segundos)."""
    t0 = time.perf_counter()
    response = ollama.embed(model=MODEL, input=text)
    elapsed = time.perf_counter() - t0
    return response.embeddings[0], elapsed


# ═══════════════════════════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════════════════════════

print(f"📂 Leyendo CSV: {INPUT_FILE}")
df = pd.read_csv(INPUT_FILE)
print(f"   {len(df)} alimentos encontrados")
print(f"   Columnas: {list(df.columns)}")
print(f"🤖 Modelo: {MODEL}")
print(f"{'─' * 65}")

results     = []
times       = []
total_chars = 0
total_start = time.perf_counter()

for i, (_, row) in enumerate(df.iterrows(), start=1):
    nombre = str(row.get("alimento", f"Alimento {i}")).strip()
    text   = build_embedding_text(row)
    chars  = len(text)
    total_chars += chars

    print(f"  [{i:04d}/{len(df):04d}] {nombre[:45]:<45} {chars:>5} chars  ", end="", flush=True)

    try:
        embedding, elapsed = generate_embedding(text)
        times.append(elapsed)
        print(f"⏱  {elapsed:.3f}s  dims={len(embedding)}")

        results.append({
            "id"             : i,
            "categoria"      : str(row.get("categoria", "")).strip(),
            "subcategoria"   : str(row.get("subcategoria", "")).strip() or None,
            "alimento"       : nombre,
            "nombre_en"      : str(row.get("nombre_en_ingles", "")).strip() or None,
            "embedding_text" : text,
            "embedding"      : embedding,
            "dims"           : len(embedding),
            "time_s"         : round(elapsed, 4),
        })

    except Exception as e:
        print(f"❌ ERROR: {e}")
        results.append({
            "id"      : i,
            "alimento": nombre,
            "error"   : str(e),
        })

total_elapsed = time.perf_counter() - total_start

# ── Estadísticas ───────────────────────────────────────────────────────────────
ok     = [r for r in results if "embedding" in r]
failed = [r for r in results if "error" in r]

avg_time = sum(times) / len(times) if times else 0
min_time = min(times) if times else 0
max_time = max(times) if times else 0
avg_chars = total_chars // len(df) if len(df) else 0

# Estadísticas por categoría
cat_stats = {}
for r in ok:
    cat = r.get("categoria", "Sin categoría")
    cat_stats.setdefault(cat, {"count": 0, "time_s": 0.0})
    cat_stats[cat]["count"]  += 1
    cat_stats[cat]["time_s"] += r["time_s"]

print(f"\n{'─' * 65}")
print(f"✅  {len(ok)} embeddings generados  |  ❌ {len(failed)} errores")
print(f"\n⏱  Tiempo total    : {total_elapsed:.2f}s")
print(f"⏱  Promedio/alimento: {avg_time:.3f}s")
print(f"⏱  Mínimo          : {min_time:.3f}s")
print(f"⏱  Máximo          : {max_time:.3f}s")
if ok:
    print(f"📐 Dimensiones     : {ok[0]['dims']}")
print(f"📝 Chars promedio  : {avg_chars}")

if cat_stats:
    print(f"\n📊 Por categoría:")
    for cat, s in sorted(cat_stats.items(), key=lambda x: -x[1]["count"]):
        print(f"   {cat[:50]:<50}  {s['count']:>4} alimentos  {s['time_s']:.2f}s")

print(f"{'─' * 65}")

# ── Guardar resultados ─────────────────────────────────────────────────────────
# Limpiar None de subcategoría y nombre_en antes de serializar
for r in results:
    if r.get("subcategoria") is None:
        r.pop("subcategoria", None)
    if r.get("nombre_en") is None:
        r.pop("nombre_en", None)

summary = {
    "model"          : MODEL,
    "source_file"    : INPUT_FILE,
    "total_alimentos": len(df),
    "successful"     : len(ok),
    "failed"         : len(failed),
    "total_time_s"   : round(total_elapsed, 4),
    "avg_time_s"     : round(avg_time, 4),
    "min_time_s"     : round(min_time, 4),
    "max_time_s"     : round(max_time, 4),
    "embedding_dims" : ok[0]["dims"] if ok else None,
    "avg_chars"      : avg_chars,
    "by_category"    : {
        cat: {"count": s["count"], "total_time_s": round(s["time_s"], 4)}
        for cat, s in cat_stats.items()
    },
    "results"        : results,
}

with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
    json.dump(summary, f, ensure_ascii=False, indent=2)

print(f"💾 Guardado → {OUTPUT_FILE}")