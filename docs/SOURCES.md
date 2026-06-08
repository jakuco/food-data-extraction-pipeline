# Data sources and provenance

Every file the pipeline consumes is a third-party publication. This document
records what each one is, where it comes from and how it is used. **None of
these documents is redistributed by this repository**; the user places them in
`sources/` following the layout described in
[`sources/README.md`](../sources/README.md).

## 1. Food composition table (USFQ)

| | |
|---|---|
| File | `sources/01-alimentos/tabla-composicion-alimentos-usfq.pdf` |
| Content | 1002 foods with 23 nutritional fields (energy, protein, fat, carbohydrates, fibre, fatty acids, cholesterol, minerals, vitamins) |
| Used for | Building the `Food` nodes and their `HAS_NUTRIENT` relationships in the knowledge graph |
| Extracted to | `data/alimentos.csv` |
| Mandatory | Yes |

**Reference.** Herrera Fontana, M. E., Chisaguano, J., Jumbo, L., Castro, M. y
Anchundia, D. (2021). «Tabla de composición química de los alimentos del
Ecuador». *Revista Bitácora Académica*, 11.

Two foods are added manually by the extraction script
(`pipeline/alimentos/script.py`) because they do not come from the PDF:

| Food | Source | Reason |
|---|---|---|
| Aguamiel, de agave, fresca | Manual entry | Not present in the table |
| Sal de mesa | Manual entry | Not present in the table; sodium value taken from the table's own reference (38 700 mg / 100 g) |

> Note: the salt entry was originally written with a sodium value of `40`,
> which was a transcription slip (the figure refers to the ~40 % sodium
> content of NaCl, not to milligrams). The script now carries `38 700`, which
> is the value used throughout the thesis.

## 2. Density tables

Densities convert volumetric measures ("2/3 cup") into grams. The pipeline
applies a cascade: the first source that contains the food wins.

| Priority | Source | File | Content |
|---|---|---|---|
| 1 | USFQ bitácora | `sources/02-densidades/densidades-usfq-bitacora.pdf` | Ecuadorian foods with household measures |
| 2 | GABAS Ecuador 2018 | `sources/02-densidades/densidades-gaba-ecuador.pdf` | Density per food, per category and subcategory |
| 3 | FAO / INFOODS | `sources/02-densidades/densidades-fao-infoods.pdf` | International reference densities |
| 4 | Imputation | — | Bootstrap imputation by nutritional subcategory (2000 iterations, fixed seed) |

**Reference.** Ministerio de Salud Pública del Ecuador y FAO (2018). *Documento
técnico de las Guías Alimentarias Basadas en Alimentos del Ecuador*. Quito.

## 3. Nutritional guide (MSP)

| | |
|---|---|
| File | `sources/03-guias/guia-nutricional-msp-2018.pdf` (100 pp.) and `guia-nutricional-msp-2018-recetas.pdf` (50 pp.) |
| Content | The official national nutritional guide; the second file is the subset containing the 25 reference recipes |
| Used for | Extracting reference recipes and validating the nutritional calculation against published values (MAPE) |
| Extracted to | `data/recetas_guia.json` → `data/recetas_guia_homologadas.json` |
| Mandatory | No (validation stage only) |

**Reference.** Ministerio de Salud Pública del Ecuador (2018). *Guía Nacional de
Nutrición*. MSP, Quito.

## 4. Recipe catalogue

| | |
|---|---|
| File | `sources/04-recetas/catalogo-recetas-ecuatorianas.xlsx` |
| Content | 427 Ecuadorian recipes with ingredients, quantities and preparation steps |
| Used for | Homologation of recipe ingredients against the food composition table |
| Extracted to | `data/EcuadorianRecipes.json` → `data/EcuadorianRecipes_homologado.json` |
| Mandatory | Yes |

Compiled from several cookbooks (see section 5) and from the MSP guide.

## 5. Cookbooks

| File | Used for |
|---|---|
| `recetario-cocina-tradicional-ecuatoriana.pdf` | Traditional Ecuadorian recipes; text extraction and semantic structuring of ingredients |
| `cocina-celebraciones.pdf` | Celebration recipes (large file, ~76 MB) |
| `libro-familias-origenes-iii.pdf` | Recipes by family and origin |
| `manual-practico-cocinas-induccion.pdf` | Induction cooking recipes (OCR based) |
| `recetas-quinua-hoy.pdf` | Quinoa recipes |
| `cocina-manabi-milenaria.pdf` | Manabi regional cuisine |
| `alimentacion-saludable-ninos-6-36-meses.pdf` | Nutrition for children 6–36 months |

These are published works. The repository only contains the extraction scripts
(`pipeline/cookbooks/`); the documents themselves are placed by the user in
`sources/05-cookbooks/`.

The semantic extraction stage (`pipeline/cookbooks/script_semántico.py`) calls
the Groq API, so it needs an API key. The tabular extraction and the
homologation stages do not.

## 6. Recipes discovered on the web

`web-scraping/script.py` discovers recipe links published by the American
Diabetes Association and Diabetes Food Hub. It only collects URLs; it does not
download or parse recipes. The output is in `web-scraping/enlaces_completos.txt`.

## Attribution summary

| Source | Type | License / terms |
|---|---|---|
| USFQ food composition table | Academic journal article | Cite Herrera et al. (2021) |
| GABAS Ecuador 2018 | Government publication | Cite MSP and FAO (2018) |
| FAO / INFOODS density DB | International reference data | Cite FAO |
| MSP nutritional guide | Government publication | Cite MSP (2018) |
| Cookbooks | Published works | Obtain and cite individually |
| Diabetes Food Hub links | Public web pages | American Diabetes Association |
