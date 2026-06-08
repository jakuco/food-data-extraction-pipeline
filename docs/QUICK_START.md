# Quick Start

Guía rápida para ejecutar el pipeline de extracción y homologación.

**Tiempo total:** ~10 minutos con las fuentes presentes (todas las etapas
automatizadas).

---

## Ejecución rápida

```bash
# 1. Sitúate en la raíz del repositorio
cd food-data-extraction-pipeline

# 2. Activa el entorno virtual
source .venv/bin/activate

# 3. Coloca las fuentes (ver sources/README.md)
unzip tesis-food-data-sources-v1.0.zip -d sources/

# 4. Comprueba que están todas
bash scripts/check_sources.sh

# 5. Ejecuta el pipeline completo
python pipeline/main.py
```

---

## Etapas por separado

```bash
# PASO 1 · Extraer la tabla de composición de alimentos
python pipeline/alimentos/script.py \
    sources/01-alimentos/tabla-composicion-alimentos-usfq.pdf \
    --output data/alimentos.csv

# PASO 2 · Extraer densidades (USFQ → GABAS → FAO)
python pipeline/bitacoras/USFQ/script.py \
    sources/02-densidades/densidades-usfq-bitacora.pdf \
    --output data/bitacora_USFQ.csv

python pipeline/bitacoras/GABA/script.py \
    --pdf sources/02-densidades/densidades-gaba-ecuador.pdf \
    --csv data/bitacoraGABA.csv

python pipeline/bitacoras/FAO/script.py \
    sources/02-densidades/densidades-fao-infoods.pdf \
    data/bitacora_FAO.csv

# PASO 3 · Extraer el catálogo de recetas
python matching_recetas/parcer_final.py \
    sources/04-recetas/catalogo-recetas-ecuatorianas.xlsx \
    data/EcuadorianRecipes.json

# PASO 4 · Homologar ingredientes contra la tabla de alimentos
python pipeline/matching/matching_completo.py

# PASO 5 · Calcular macronutrientes por receta
python pipeline/validation/calcular_macros_por_receta.py
```

---

## Opciones del orquestador

```bash
python pipeline/main.py                  # pipeline completo
python pipeline/main.py --dry-run        # simula y lista lo que falta
python pipeline/main.py --skip-extraction # solo homologación
python pipeline/main.py --skip-matching   # solo extracción
```

---

## Errores frecuentes

| Síntoma | Causa | Solución |
|---|---|---|
| `No encontrado: PDF: Alimentos` | Faltan las fuentes | Descomprime el bundle en `sources/` |
| `FileNotFoundError: data/alimentos.csv` | La extracción no se ejecutó o falló | Revisa el log de la fase de extracción |
| `ModuleNotFoundError: pdfplumber` | Dependencias sin instalar | `pip install -r requirements.txt` |
| `HTTP 403 error code: 1010` al llamar a Groq | El User-Agent de Python está bloqueado por el WAF | Usa un User-Agent tipo `curl` (ver `scripts/test_api_keys.py`) |
| `model_not_found` | El modelo por defecto fue retirado por el proveedor | Indica un modelo vigente en `GROQ_MODEL` |

---

## Salidas esperadas

| Fichero | Contenido |
|---|---|
| `data/alimentos.csv` | 1004 alimentos con 23 nutrientes |
| `data/bitacora_FAO.csv` · `bitacora_USFQ.csv` · `bitacoraGABA.csv` | Densidades por alimento |
| `data/EcuadorianRecipes.json` | 427 recetas con ingredientes y cantidades |
| `data/EcuadorianRecipes_homologado.json` | Recetas con `alimento_homologado` resuelto |
| `data/homologacion_alimentos_recetas.csv` | Ingrediente → alimento, con método y confianza |
| `data/homologacion_alimentos_densidades.csv` | Receta → densidades homogenizadas |
| `data/macros_por_receta.json` | Macronutrientes calculados por receta |
| `data/reporte_metricas.csv` | MAPE / MAE / RMSE de la validación |
