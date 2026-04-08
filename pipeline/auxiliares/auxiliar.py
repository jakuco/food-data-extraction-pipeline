from pathlib import Path
import pandas as pd
# Rutas resueltas a partir de la ubicación de este fichero, para que el
# script funcione sin depender del directorio de trabajo actual.
DATA_DIR = Path(__file__).resolve().parents[2] / "data"

print("\n** Categorías de alimentos")

print("Categorias e subcategorias de alimentos:")
df = pd.read_csv(DATA_DIR / "alimentos.csv")
print(df[["categoria", "subcategoria"]].drop_duplicates().sort_values("categoria").to_string())

print("\n**Categorías de las bitácoras nutrimentales de Nutricion")


print("\nCategorías de la bitacora de USFQ") 
df = pd.read_csv(DATA_DIR / "bitacora_USFQ.csv")
print(df[["categoria", "subcategoria_es", "subcategoria_en", "subsubcategoria_es", "subsubcategoria_en"]].drop_duplicates().sort_values("categoria").to_string())

print("\nCategorías de la bitacora de GABA") 
df = pd.read_csv(DATA_DIR / "bitacoraGABA.csv")
print(df[["categoria", "subcategoria"]].drop_duplicates().sort_values("categoria").to_string())

print("\nCategorías de tabla intermedia(homologacion_densidades.csv)") 
df = pd.read_csv(DATA_DIR / "homologacion_densidades.csv")
print(df[["categoria", "subcategoria","categoria_analisis"]].drop_duplicates().sort_values("categoria").to_string())

