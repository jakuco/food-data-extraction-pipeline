"""
embeddings_test.py  v1
======================
Convierte las recetas del JSON generado por pdf_parser.py en embeddings
usando Ollama local con el modelo bge-m3:567m.

Mide el tiempo total y por receta, y guarda los resultados en un JSON.

Uso:
    pip install ollama
    ollama pull bge-m3:567m          # si aún no lo tienes
    python embeddings_test.py                                  # valores por defecto
    python embeddings_test.py recetas.json                     # JSON custom
    python embeddings_test.py recetas.json embeddings.json     # output custom
"""

import sys
import json
import time
import ollama


# ═══════════════════════════════════════════════════════════════════════════════
# CONFIGURACIÓN
# ═══════════════════════════════════════════════════════════════════════════════

INPUT_FILE   = sys.argv[1] if len(sys.argv) > 1 else "recetas_guia.json"
OUTPUT_FILE  = sys.argv[2] if len(sys.argv) > 2 else "embeddings_recetas.json"
MODEL        = "bge-m3:567m"


# ═══════════════════════════════════════════════════════════════════════════════
# CONSTRUCCIÓN DEL TEXTO A EMBEDER
# ═══════════════════════════════════════════════════════════════════════════════

def build_embedding_text(recipe: dict) -> str:
    """
    Construye un texto representativo de la receta para generar el embedding.
    Incluye los campos más semánticamente ricos.
    """
    parts = []

    if recipe.get("title"):
        parts.append(f"Receta: {recipe['title']}")

    if recipe.get("emblematic_food"):
        parts.append(f"Alimento emblemático: {recipe['emblematic_food']}")

    if recipe.get("cooking_method"):
        parts.append(f"Método de cocción: {recipe['cooking_method']}")

    if recipe.get("portions"):
        parts.append(f"Porciones: {recipe['portions']}")

    if recipe.get("preparation_time"):
        parts.append(f"Tiempo de preparación: {recipe['preparation_time']}")

    if recipe.get("serving_size"):
        parts.append(f"Tamaño de porción: {recipe['serving_size']}")

    # Ingredientes como lista de texto
    ings = recipe.get("ingredients", [])
    if ings:
        ing_texts = []
        for ing in ings:
            original = ing.get("original_ingredient", ing.get("ingredient", ""))
            ing_texts.append(original)
        parts.append("Ingredientes: " + ", ".join(ing_texts))

    if recipe.get("preparation"):
        parts.append(f"Preparación: {recipe['preparation']}")

    if recipe.get("recommended_for"):
        parts.append(f"Recomendado para: {recipe['recommended_for']}")

    if recipe.get("contraindications"):
        parts.append(f"Contraindicaciones: {recipe['contraindications']}")

    if recipe.get("nutritional_comment"):
        parts.append(f"Comentario nutricional: {recipe['nutritional_comment']}")

    if recipe.get("health_benefit"):
        parts.append(f"Beneficio para la salud: {recipe['health_benefit']}")

    # Datos nutricionales como texto
    nutr = recipe.get("nutrition")
    if nutr:
        nutr_text = (
            f"Nutrición por porción: "
            f"{nutr.get('energy_kcal', '?')} kcal, "
            f"carbohidratos {nutr.get('cho_g', '?')}g, "
            f"proteína {nutr.get('protein_g', '?')}g, "
            f"grasa {nutr.get('fat_g', '?')}g, "
            f"fibra {nutr.get('fiber_g', '?')}g"
        )
        parts.append(nutr_text)

    return "\n".join(parts)


# ═══════════════════════════════════════════════════════════════════════════════
# GENERACIÓN DE EMBEDDINGS
# ═══════════════════════════════════════════════════════════════════════════════

def generate_embedding(text: str) -> tuple[list[float], float]:
    """Llama a Ollama y devuelve (embedding, tiempo_en_segundos)."""
    t0 = time.perf_counter()
    response = ollama.embed(model=MODEL, input=text)
    elapsed = time.perf_counter() - t0
    # ollama.embed devuelve un objeto con .embeddings (lista de listas)
    embedding = response.embeddings[0]
    return embedding, elapsed


# ═══════════════════════════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════════════════════════

print(f"📂 Leyendo recetas: {INPUT_FILE}")
with open(INPUT_FILE, "r", encoding="utf-8") as f:
    recipes = json.load(f)

print(f"   {len(recipes)} recetas encontradas")
print(f"🤖 Modelo: {MODEL}")
print(f"{'─' * 60}")

results        = []
times          = []
total_chars    = 0
total_start    = time.perf_counter()

for i, recipe in enumerate(recipes, start=1):
    title = recipe.get("title", f"Receta {i}")
    text  = build_embedding_text(recipe)
    chars = len(text)
    total_chars += chars

    print(f"  [{i:02d}/{len(recipes):02d}] {title[:45]:<45} {chars:>5} chars  ", end="", flush=True)

    try:
        embedding, elapsed = generate_embedding(text)
        times.append(elapsed)

        print(f"⏱  {elapsed:.3f}s  dims={len(embedding)}")

        results.append({
            "id"           : recipe.get("id", i),
            "title"        : title,
            "embedding_text": text,
            "embedding"    : embedding,
            "dims"         : len(embedding),
            "time_s"       : round(elapsed, 4),
        })

    except Exception as e:
        print(f"❌ ERROR: {e}")
        results.append({
            "id"    : recipe.get("id", i),
            "title" : title,
            "error" : str(e),
        })

total_elapsed = time.perf_counter() - total_start

# ── Estadísticas ───────────────────────────────────────────────────────────────
ok       = [r for r in results if "embedding" in r]
failed   = [r for r in results if "error" in r]
avg_time = sum(times) / len(times) if times else 0
min_time = min(times) if times else 0
max_time = max(times) if times else 0

print(f"\n{'─' * 60}")
print(f"✅  {len(ok)} embeddings generados  |  ❌ {len(failed)} errores")
print(f"⏱  Tiempo total   : {total_elapsed:.2f}s")
print(f"⏱  Promedio/receta: {avg_time:.3f}s")
print(f"⏱  Mínimo         : {min_time:.3f}s")
print(f"⏱  Máximo         : {max_time:.3f}s")
if ok:
    print(f"📐 Dimensiones     : {ok[0]['dims']}")
print(f"📝 Chars promedio  : {total_chars // len(recipes) if recipes else 0}")
print(f"{'─' * 60}")

# ── Guardar resultados ─────────────────────────────────────────────────────────
summary = {
    "model"          : MODEL,
    "total_recipes"  : len(recipes),
    "successful"     : len(ok),
    "failed"         : len(failed),
    "total_time_s"   : round(total_elapsed, 4),
    "avg_time_s"     : round(avg_time, 4),
    "min_time_s"     : round(min_time, 4),
    "max_time_s"     : round(max_time, 4),
    "embedding_dims" : ok[0]["dims"] if ok else None,
    "results"        : results,
}

with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
    json.dump(summary, f, ensure_ascii=False, indent=2)

print(f"💾 Guardado → {OUTPUT_FILE}")