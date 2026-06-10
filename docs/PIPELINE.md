# The data pipeline

How a published PDF becomes a row in the knowledge graph.

This document describes the stages, the decisions taken at each one and the
metrics that measure whether the result is usable. It complements
[`EXPLICACION_match_completo.md`](EXPLICACION_match_completo.md) (the matching
algorithm in detail) and [`DENSIDADES_README.md`](DENSIDADES_README.md) (the
density cascade).

---

## Stage 0 · Source selection

The sources were chosen by two criteria: local relevance and verifiability.

| Criterion | Consequence |
|---|---|
| Proximity to the Ecuadorian context | The USFQ table (1002 foods) is used instead of USDA, because the nutritional values of the same food differ by cultivar, soil and climate |
| Traceability of every value | Each food carries a `fuente` identifier that maps to a bibliographic entry in `data/fuentes.csv`, so any value can be traced to a citable source |

That traceability is what makes the confidence score of the upstream project
possible: the upstream knowledge graph assigns each source a confidence score
computed with the Analytic Hierarchy Process, and this pipeline is what makes
those scores traceable in the first place.

## Stage 1 · Extraction

`pipeline/alimentos/script.py` reads the composition table PDF with
`pdfplumber`, using explicit vertical rules to locate the 23 nutrient columns.

Two extraction paths were needed because the PDF is not regular:

- **Names** (`Fuente`, `Alimento`, `Nombre Inglés`) come from a text-based pass.
- **Nutrient values** come from a table pass using the vertical rules.

The two passes are joined by row count with a validation check
(`extract/join.py`), so a silent misalignment is caught rather than producing
wrong numbers.

**Result:** `data/alimentos.csv`, 1004 foods × 23 nutrient fields.

Two foods are added manually because they are not in the table: *aguamiel de
agave fresca* and *sal de mesa*.

## Stage 2 · Recipe catalogue

`matching_recetas/parcer_final.py` reads the recipe catalogue XLSX and emits
`data/EcuadorianRecipes.json`: 427 recipes, each with a list of ingredients
carrying the original text, the normalised name, the amount and the unit.

Normalising the ingredient name is the hard part: "2 cucharaditas de achiote"
has to become "achiote" with an amount of 2 and a unit of "cucharadita",
otherwise it will never match a food in the composition table.

## Stage 3 · Ingredient homologation

Four strategies in cascade. Full details in
[`EXPLICACION_match_completo.md`](EXPLICACION_match_completo.md).

| Priority | Strategy | When it applies |
|---|---|---|
| 1 | Basic ingredients | The normalised name exists in the composition table |
| 2 | Culinary defaults | A product with no nutritional value (mantequilla de hello →Butter) is replaced by its generic equivalent |
| 3 | Fuzzy match | RapidFuzz similarity above the threshold (62 %) |
| 4 | Standard density | The food has no density of its own, so a standard one is used |

Each result carries the strategy that produced it and a confidence level:

| Level | Condition |
|---|---|
| `CONFIRMADO` | Similarity ≥ 82 % |
| `ESTÁNDAR` | Exact standard substitution (100 %) |
| `REVISAR` | Similarity between 62 % and 82 % |
| `SIN_MATCH` | Similarity below 62 % |

**Outputs:** `data/homologacion_alimentos_recetas.csv` (one row per unique
ingredient, with the recipes that use it) and
`data/homologacion_alimentos_densidades.csv` (recipe → density).

### What the unmatched ingredients mean

The unmatched share is the main quality limitation of the catalogue, and it is
reported as such rather than hidden. The thesis quantifies it as 751 ingredient
mentions without a homologated food (18 % of the total), across 17 categories
of error — among them ingredients that only exist as commercial brands
(coco → Nestlé, tocino → Yupi) and ingredients whose cooked state was matched
against their raw counterpart.

The upstream project does not treat this as noise: those gaps are exactly what
the confidence score and the deterministic filters exist to handle.

## Stage 4 · Volumetric conversion

Recipes are written in household measures. To compute nutrition per portion,
each ingredient needs a weight.

The cascade is USFQ bitácora → GABAS 2018 → FAO/INFOODS → bootstrap
imputation by subcategory. The last step uses 2000 resamples with a fixed seed,
so the result is deterministic.

A sensitivity analysis across three density versions (12, 26 and 32
categories) showed the final MAPE moves by less than 2 percentage points
between them, and the leave-one-out MAE for volumetric densities improves from
0.2089 to 0.1286 g/ml (−38 %) with the granular version. The full analysis is
in [`DENSIDADES_README.md`](DENSIDADES_README.md).

## Stage 5 · Nutrient calculation

With ingredients homolgated and quantities in grams, the macronutrients per
recipe follow directly from the composition table:

```
kcal   = Σ (gramos_i × energia_kcal_i / 100)
proteína_g = Σ (gramos_i × proteina_g_i / 100)
```

**Output:** `data/macros_por_receta.json`.

## Stage 6 · Validation

The 25 recipes of the MSP guide carry published values, which makes it possible
to measure the precision of the calculation rather than assume it.

Metrics: MAPE (mean absolute percentage error), MAE and RMSE, computed for the
raw scenario and for the cooked scenario (retention factor 0.80).

| Nutrient | MAPE raw | MAPE cooked | Δ MAPE | MAE raw | MAE cooked | RMSE raw | RMSE cooked |
|---|---:|---:|---:|---:|---:|---:|---:|
| Energy (kcal) | 71.1 % | **49.4 %** | +21.7 pp | 176.28 | 127.46 | 230.79 | 169.20 |
| Protein (g) | 83.5 % | **62.2 %** | +21.3 pp | 9.03 | 7.07 | 13.38 | 10.67 |
| Fat (g) | 74.2 % | **56.1 %** | +18.1 pp | 3.66 | 2.88 | 4.88 | 3.90 |
| Carbohydrates (g) | 82.7 % | **60.8 %** | +21.9 pp | 27.71 | 20.06 | 36.70 | 26.16 |
| Sodium (mg) | 225.3 % | 225.2 % | +0.0 pp | 310.13 | 310.13 | 527.04 | 527.04 |

### Why the error is structural

Every value in the composition table refers to the **raw** food, while the MSP
recipes are **cooked**. That systematic mismatch, not the matching algorithm,
is what dominates the error. The cooking retention factor recovers ~21 pp on
the macronutrients.

Sodium does not receive the factor, by design: cooking neither removes nor
adds sodium. The Δ of exactly 0.0 pp is therefore a correctness check on the
implementation, not a coincidence.

![Validación nutricional](../graficos/g6_mape_crudo_cocido.png)

### Known limitations, stated openly

- The **sodium MAPE (225 %)** is the worst figure in the pipeline. It comes
  from the same raw/cooked mismatch plus the difficulty of standardising
  quantities of discretionary ingredients (salt is listed in most recipes
  without a measurable amount).
- Four of the 25 reference recipes are **excluded** from the aggregate because
  their quantities are not standardisable (whole fish, free-range chicken).
- The validation measures the **precision of the nutritional calculation**,
  not clinical validity of a recommendation.

---

## Running a single stage

Every stage is a standalone script. See
[`QUICK_START.md`](QUICK_START.md) for the exact commands.
