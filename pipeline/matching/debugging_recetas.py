"""
debug_recetas.py
==============================================================================
Genera un archivo JSON de auditoría con la estructura completa de cada receta:
  · Todos los campos de la receta (id, title, category, description, etc.)
  · Por cada ingrediente: todos sus campos del JSON original
  · Campo "alimento_homologado": nombre del alimento del catálogo o null

Archivo de entrada: data/EcuadorianRecipes_homologado.json (ya homologado)
Archivo de salida: data/debug_recetas_con_ingredientes.json

El script agrega estadísticas de cobertura por receta.
==============================================================================
"""

from pathlib import Path
import json
# Rutas resueltas a partir de la ubicación de este fichero, para que el
# script funcione sin depender del directorio de trabajo actual.
DATA_DIR = Path(__file__).resolve().parents[2] / "data"

# ══════════════════════════════════════════════════════════════════════════════
# 1. CARGAR DATOS HOMOLOGADOS
# ══════════════════════════════════════════════════════════════════════════════

# Recetas YA homologadas (con alimento_homologado poblado)
with open(DATA_DIR / "EcuadorianRecipes_homologado.json", "r", encoding="utf-8") as f:
    recetas_homologadas = list(json.load(f))

print(f"✅ Recetas homologadas cargadas: {len(recetas_homologadas)}")

# ══════════════════════════════════════════════════════════════════════════════
# 2. AGREGAR ESTADÍSTICAS DE COBERTURA
# ══════════════════════════════════════════════════════════════════════════════

recetas_debug = []
stats_con_match    = 0
stats_sin_match    = 0
stats_total_ings   = 0

for receta in recetas_homologadas:
    # Procesar cada ingrediente para contar cobertura
    ingredientes = receta.get("ingredients", [])
    
    for ing in ingredientes:
        stats_total_ings += 1
        if ing.get("alimento_homologado"):
            stats_con_match += 1
        else:
            stats_sin_match += 1

    # Métricas de cobertura por receta
    total_ings    = len(ingredientes)
    ings_resueltos = sum(1 for i in ingredientes if i.get("alimento_homologado"))
    
    receta["_debug_cobertura"] = {
        "total_ingredientes"      : total_ings,
        "ingredientes_homologados": ings_resueltos,
        "ingredientes_sin_match"  : total_ings - ings_resueltos,
        "pct_cobertura"           : round(ings_resueltos / total_ings * 100, 1) if total_ings else 0.0,
    }

    recetas_debug.append(receta)

# ══════════════════════════════════════════════════════════════════════════════
# 4. EXPORTAR
# ══════════════════════════════════════════════════════════════════════════════

ruta_salida = DATA_DIR / "debug_recetas_con_ingredientes.json"

with open(ruta_salida, "w", encoding="utf-8") as f:
    json.dump(recetas_debug, f, indent=4, ensure_ascii=False)

# ══════════════════════════════════════════════════════════════════════════════
# 5. RESUMEN EN CONSOLA
# ══════════════════════════════════════════════════════════════════════════════

pct_global = round(stats_con_match / stats_total_ings * 100, 1) if stats_total_ings else 0

# Top 10 recetas con mayor cobertura
recetas_ordenadas = sorted(
    recetas_debug,
    key=lambda r: r["_debug_cobertura"]["pct_cobertura"],
    reverse=True,
)

print(f"\n{'='*65}")
print(f"DEBUG — Recetas con ingredientes homologados")
print(f"{'='*65}")
print(f"  Recetas procesadas          : {len(recetas_debug)}")
print(f"  Total ingredientes          : {stats_total_ings}")
print(f"  Con alimento homologado     : {stats_con_match} ({pct_global}%)")
print(f"  Sin match                   : {stats_sin_match}")
print(f"\n  Top 10 recetas por cobertura de ingredientes:")
print(f"  {'─'*61}")
print(f"  {'id':>4}  {'%cob':>6}  {'match':>5}/{'>tot':>4}  título")
print(f"  {'─'*61}")
for r in recetas_ordenadas[:10]:
    cob = r["_debug_cobertura"]
    print(f"  {r['id']:>4}  {cob['pct_cobertura']:>5.1f}%"
          f"  {cob['ingredientes_homologados']:>5}/{cob['total_ingredientes']:<4}"
          f"  {r['title']}")
print(f"  {'─'*61}")
print(f"\n✅ Exportado → {ruta_salida}")
print(f"{'='*65}")