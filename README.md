# Food Data Extraction and Homologation Pipeline

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.12-blue.svg)](requirements.txt)

Extraction, homologation and validation of nutritional data from published
Ecuadorian sources: food composition tables, density tables, the national
nutritional guide and recipe books.

This repository is the **data layer** of a larger research project. Its output
feeds a knowledge-graph based nutritional recommender
([`nutrition-graphrag-milp-system`](https://github.com/jakuco/nutrition-graphrag-milp-system)),
where every recommended plan can be traced back to the source document and the
confidence score assigned to it.

> **Part of the thesis** — "Sistema de recomendación nutricional personalizado
> basado en grafos de conocimiento y técnicas de Graph-RAG para decisiones
> alimentarias seguras y contextualizadas", Universidad de Cuenca, 2026.
> Published as: Buelvas, J., Abril-Ulloa, V. y Espinoza-Mejía, M. *GraphRAG–MILP
> Architecture for Personalized and Traceable Nutritional Recommendation*.
> Springer CCIS (ICAT 2026).

---

## The problem

Recommending a diet plan programmatically needs two things that do not exist
ready-made for Ecuador:

1. **A nutritional database in grams.** Published tables give values per 100 g,
   but recipes are written in household measures ("2/3 cup", "1 lata").
2. **A way to know how much to trust each value.** A density from a local
   ethnobotanical study is more reliable for a local potato than a generic
   USDA entry.

This pipeline builds both from published sources.

## Pipeline

```
sources/                          published documents (placed by the user)
   │
   ├─ 01-alimentos/   ──────────►  pdfplumber  ──►  data/alimentos.csv
   │                                  23 nutrient columns, 1002 foods
   │
   ├─ 02-densidades/  ──────────►  pdfplumber  ──►  data/bitacora_{USFQ,FAO,GABA}.csv
   │                                  USFQ → GABAS → FAO → imputation
   │
   ├─ 03-guias/       ──────────►  pdfplumber  ──►  data/recetas_guia.json
   │                                  25 reference recipes with published values
   │
   └─ 04-recetas/     ──────────►  pandas      ──►  data/EcuadorianRecipes.json
                                      427 recipes with ingredients and quantities
                                              │
                                              ▼
                            RapidFuzz matching (4 strategies)
                                              │
                                              ▼
                    data/homologacion_alimentos_recetas.csv      ingredient → food
                    data/homologacion_alimentos_densidades.csv   recipe → densities
                    data/EcuadorianRecipes_homologado.json        enriched recipes
                                              │
                                              ▼
                       nutrient calculation + validation vs MSP values
                                              │
                                              ▼
                            data/macros_por_receta.json  ·  data/reporte_metricas.csv
```

### Ingredient matching

Four strategies, applied in order, each producing a different confidence level.
The full description is in [`docs/EXPLICACION_match_completo.md`](docs/EXPLICACION_match_completo.md).

| Strategy | Result | Example |
|---|---|---|
| Basic ingredients | Exact match in the composition table | `arroz` → *Arroz, blanco, crudo* |
| Culinary defaults | Substitution for products with no nutritional value | `mantequilla` → *Mantequilla, sin sal* |
| Fuzzy (RapidFuzz) | Similarity above threshold | `chancho` → *Cerdo, chuleta, cocida* |
| Standard density | Match by density when the food has none | measured volume → grams |

Matches are graded `CONFIRMADO` (≥ 82 %), `ESTÁNDAR` (100 %), `REVISAR`
(62–82 %) and `SIN_MATCH` (< 62 %).

### Density cascade

Volumetric measures are converted to grams with the first source that covers
the food: USFQ bitácora → GABAS 2018 → FAO/INFOODS → bootstrap imputation by
subcategory (2000 iterations, fixed seed). Changing the density source moves
the final MAPE by less than 2 percentage points, so density is not the
dominant error source.

### Nutritional validation

The 25 reference recipes of the MSP guide carry published values, which allows
measuring the pipeline's precision. Metrics are MAPE, MAE and RMSE, computed
for the raw scenario and for the cooked scenario (uniform retention factor
0.80, following FAO/WHO).

| Nutrient | MAPE raw | MAPE cooked | Δ MAPE | MAE raw | MAE cooked | RMSE raw | RMSE cooked |
|---|---:|---:|---:|---:|---:|---:|---:|
| Energy (kcal) | 71.1 % | **49.4 %** | +21.7 pp | 176.28 | 127.46 | 230.79 | 169.20 |
| Protein (g) | 83.5 % | **62.2 %** | +21.3 pp | 9.03 | 7.07 | 13.38 | 10.67 |
| Fat (g) | 74.2 % | **56.1 %** | +18.1 pp | 3.66 | 2.88 | 4.88 | 3.90 |
| Carbohydrates (g) | 82.7 % | **60.8 %** | +21.9 pp | 27.71 | 20.06 | 36.70 | 26.16 |
| Sodium (mg) | 225.3 % | 225.2 % | +0.0 pp | 310.13 | 310.13 | 527.04 | 527.04 |

![Validación nutricional](graficos/g6_mape_cruco_cocido.png)

The error is **structural, not algorithmic**: every value in the USFQ table is
expressed for the raw food, while the MSP recipes are cooked. The cooking
retention factor recovers ~21 pp of MAPE on the macronutrients. Sodium is
unaffected by design, since cooking neither removes nor adds it — which the
Δ of exactly 0.0 pp confirms.

![Homologación](graficos/g8_homologia.png)

---

## Quick start

```bash
git clone https://github.com/jakuco/food-data-extraction-pipeline.git
cd food-data-extraction-pipeline

python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Place the source documents (see sources/README.md)
unzip tesis-food-data-sources-v1.0.zip -d sources/

# Check what is present
bash scripts/check_sources.sh

# Run the pipeline
python pipeline/main.py
```

Useful flags:

```bash
python pipeline/main.py --dry-run           # simulate, list what is missing
python pipeline/main.py --skip-extraction   # only run the matching stage
python pipeline/main.py --skip-matching     # only run the extraction stage
```

The tabular stages need **no API key**. Only the semantic extraction of
cookbooks (`pipeline/cookbooks/`) calls the Groq API; copy `.env.example` to
`.env` and add your key if you need that stage.

## Repository layout

| Path | Contents |
|---|---|
| `extract/` | Table extraction scripts (`pdfplumber`) and the join of name/nutrient columns |
| `matching/` | Ingredient → food matching (RapidFuzz) |
| `matching_recetas/` | Recipe catalogue parsing (XLSX → JSON) |
| `pipeline/` | Orchestrator, density bitácoras, validation, charts, semantic cookbook extraction |
| `web-scraping/` | Recipe link discovery on public sites |
| `data/` | Pipeline output (CSV/JSON), versioned as the reference result |
| `graficos/` | Validation and evaluation charts |
| `docs/` | Detailed documentation of each stage |
| `sources/` | Where the user places the published documents |

## Documentation

| Document | Contents |
|---|---|
| [`docs/EXPLICACION_match_completo.md`](docs/EXPLICACION_match_completo.md) | Full description of the matching algorithm, thresholds and result states |
| [`docs/DENSIDADES_README.md`](docs/DENSIDADES_README.md) | Density cascade, imputation and sensitivity analysis |
| [`docs/VALIDACION_README.md`](docs/VALIDACION_README.md) | Nutritional validation method and metrics |
| [`docs/SOURCES.md`](docs/SOURCES.md) | Provenance and references for every source document |
| [`sources/README.md`](sources/README.md) | Layout of `sources/`, checksums and bibliography |

## Reproducibility note

`data/` holds the output of the current scripts. Running the pipeline on the
same sources reproduces `alimentos.csv`, `bitacora_FAO.csv`, `bitacora_USFQ.csv`
and `homologacion_alimentos_densidades.csv` byte for byte.

The recipe catalogue was re-extracted after the thesis runs, so
`homologacion_alimentos_recetas.csv` contains 827 unique ingredients instead of
801: the parser now keeps slightly more ingredient variants ("Sal y comino"
instead of "Sal comino"). Consequently the unmatched share rises from 503 to
523 unique ingredients. The thesis figures on catalogue quality refer to the
earlier extraction.

## License

MIT — for the **code only**. The published documents in `sources/` belong to
third parties and keep their own terms; see [`docs/SOURCES.md`](docs/SOURCES.md).

## Citation

See [`CITATION.cff`](CITATION.cff).
