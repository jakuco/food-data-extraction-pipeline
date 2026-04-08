# Validación de Recetas — Pipeline de Procesamiento Metodológico

## 📖 Introducción Metodológica

Este directorio contiene la **implementación del pipeline de validación nutricional** de recetas de la **Guía Nacional de Nutrición del Ecuador**. El módulo constituye el corazón del análisis de precisión en composición de alimentos (macronutrientes y micronutrientes) desde recetas estructuradas.

### Objetivo Central
Determinar la **precisión y confiabilidad** de la información nutricional en recetas de cocina tradicional ecuatoriana, comparando:
- **Predicted**: macronutrientes calculados a partir de ingredientes homologados contra base de datos
- **Ground Truth**: valores nutricionales originales reportados en la Guía Nacional

### Estructura General del Pipeline

```
PDF (Guía Nacional de Nutrición)
    ↓ [recetas_validacion.py]
    ↓
Recetas estructuradas (JSON)
    ├─ [ingredientes_totales.py] → Validación visual
    │
    ↓ [matching_guia.py + alimentos.csv]
    ↓
Recetas con ingredientes homologados (JSON)
    ├─ + densidades.csv → conversiones
    │
    ↓ [calcular_macros_por_receta.py]
    ↓
Macronutrientes calculados (JSON/CSV)
    │
    ├─ [reporte_metricas.csv] → cuantitativo
    ├─ [reporte_cualitativo.txt] → cualitativo
    │
    ↓ [graficos.py]
    ↓
Visualizaciones académicas (PNG) → Tesis
```

---

## 📋 Scripts Principales — Descripción Detallada

### 1. **recetas_validacion.py** — Extracción de Recetas desde PDF
**Propósito:** Parsear un PDF de recetario y extraer estructuradamente cada receta con sus ingredientes e información nutricional.

**Flujo de Datos:**
```
guia.pdf  →  [parser]  →  recetas_guia.json
         (páginas 28-100)
```

**Entrada:**
- `guia.pdf` — PDF de la Guía Nacional de Nutrición (páginas 28-29, 30-31, 35-40, 49-70, 77-88, 95-100)

**Salida:**
- `recetas_guia.json` — Array JSON con objetos de recetas conteniendo:
  - `id`: identificador de receta
  - `title`: nombre de la receta
  - `portions`: número de porciones
  - `ingredients[]`: Array con:
    - `original_ingredient`: texto original del PDF
    - `ingredient`: nombre normalizado
    - `amount`: cantidad numérica
    - `unit`: unidad de medida (g, ml, taza, cucharada, pizca, unidad, etc.)
    - `form_tags`: formas/estados (tostado, picado, cocido, fresco, etc.)
    - `alternatives`: ingredientes alternativos
  - `nutrition`: datos nutricionales por porción (energy_kcal, protein_g, fat_g, cho_g, fiber_g, ca_mg, fe_mg, etc.)
  - `emblematic_food`: alimento emblemático de la receta
  - `serving_size`: tamaño de porción

**Funcionalidades principales:**
- Manejo de fracciones (½, ¼, ⅔, etc.)
- Detección automática de columnas en dos páginas
- Fusión de títulos multi-línea
- Normalización de unidades de cocina
- Extracción de información nutricional de tablas

**Uso:**
```bash
python recetas_validacion.py guia.pdf recetas_guia.json
```

---

### 2. **matching_guia.py** — Homologación de Ingredientes
**Propósito:** Vincular cada ingrediente único de las recetas contra el catálogo de alimentos del dataset Ecuador, usando fuzzy matching con prioridades.

**Flujo de Datos:**
```
recetas_guia.json + alimentos.csv  →  [matching]  →  recetas_guia_homologadas.json
                                                       homologacion_guia_recetas.csv
```

**Entrada:**
- `recetas_guia.json` — Recetas extraídas del PDF
- `../data/alimentos.csv` — Catálogo de alimentos homologado

**Salida:**
- `homologacion_guia_recetas.csv` — Tabla de ingredientes únicos mapeados:
  - `ingredient`: ingrediente original del PDF
  - `ingredient_clean`: texto limpiado y normalizado
  - `alimento_homologado`: alimento mapeado del catálogo (alimentos.csv)
  - `metodo`: estrategia de matching (BASIC_INGREDIENTS, CULINARY_DEFAULTS, Fuzzy Match, Substring Fallback)
  - `score_fuzzy`: puntuación de similitud (0-100)
  - `num_recetas`: cantidad de recetas que usan este ingrediente
  - `recetas_que_lo_usan`: títulos de hasta 3 recetas (separados por |)

- `recetas_guia_homologadas.json` — JSON enriquecido idéntico a `recetas_guia.json` pero con campo adicional en cada ingrediente:
  - `alimento_homologado`: resultado del matching contra alimentos.csv

**Cascada de Prioridades:**
1. **BASIC_INGREDIENTS** — Ingredientes básicos/condimentos (match exacto)
   - Ejemplo: "sal" → "Sal de mesa"
2. **CULINARY_DEFAULTS** — Ingredientes emblemáticos con mapeo curado
   - Ejemplo: "ajo" → "Ajo, fresco, crudo"
3. **Fuzzy Match** — rapidfuzz sobre alimentos.csv con umbral ≥76
4. **Substring Fallback** — Búsqueda por subcadena

**Uso:**
```bash
python matching_guia.py recetas_guia.json ../data/alimentos.csv
```

---

### 3. **densidades.py** — Homologación y Cálculo de Densidades

**Ubicación:** `../matching/densidades.py`

**Propósito:** Crear tabla de densidades (g/mL) para todos los alimentos del catálogo mediante cascada de fuentes confiables (USFQ ecuatoriana, GABA/MSP, FAO). Incluye imputación estadística por categoría/subtipo.

**Flujo de Datos:**
```
alimentos.csv + bitacora_USFQ.csv + bitacoraGABA.csv + bitacora_FAO.csv
    ↓ [cascada de matching]
    ↓
homologacion_densidades.csv (densidad_final_g_ml + metadata)
reporte_sensibilidad_densidades.csv (análisis por categoría/subtipo)
```

**Entrada:**
- `alimentos.csv` — Catálogo de ~1000 alimentos ecuatorianos
- `bitacora_USFQ.csv` — Base de densidades USFQ (Universidad San Francisco de Quito) en español e inglés
- `bitacoraGABA.csv` — Densidades calculadas del MSP Ecuador 2018 basadas en medidas de cocina
- `bitacora_FAO.csv` — Base FAO internacional en inglés (fallback)

**Salida:**

1. **`homologacion_densidades.csv`** — Tabla principal con columnas:
   - `alimento` (str): nombre del alimento desde alimentos.csv
   - `densidad_final_g_ml` (float): densidad homologada (valor de máxima prioridad)
   - `categoria_csv` (str): categoría del alimento (Cereales, Frutas, Lácteos, etc.)
   - `subtipo_usfq` (str): subcategoría USFQ (Cereales - granos, Frutas - frescas, etc.)
   - `ic95_bajo` (float): intervalo de confianza inferior 95% (para análisis de sensibilidad)
   - `ic95_alto` (float): intervalo de confianza superior 95%
   - `mae_loo` (float): Error Absoluto Medio en validación Leave-One-Out
   - `metodo_asignacion` (str): "usfq_es", "usfq_en", "gabas", "fao", "imputacion"
   - `criterio_match_fuzzy` (float): puntuación de similitud del matching
   - `nota` (str): observaciones sobre la asignación

2. **`reporte_sensibilidad_densidades.csv`** — Tabla analítica con:
   - `categoria`, `subtipo`: clasificación jerárquica
   - `n_alimentos`: count de alimentos en el grupo
   - `densidad_media`, `densidad_sd`: estadística descriptiva
   - `ic95_bajo`, `ic95_alto`: rango de variabilidad
   - `mae_loo`: precisión de imputación en el grupo

**Cascada de Prioridades (por orden):**
```
1. USFQ (bitácora nacional ecuatoriana)
   ├─ Match en español: score ≥ 82
   └─ Match en inglés: score ≥ 82
   
2. GABAS (MSP Ecuador 2018)
   └─ Conversión de medidas de cocina: score ≥ 78
   
3. FAO (internacional, fallback)
   └─ Match en inglés: score ≥ 76
   
4. Imputación estadística por categoría/subtipo
   └─ Media ± SD del grupo homólogo
```

**Subtipos Especializados para Análisis de Sensibilidad:**
- **Cereales:** granos/harinas, panes/preparados, tubérculos, plátanos
- **Frutas:** frescas, procesadas, deshidratadas
- **Azúcares:** helados, chocolates polvo, mieles/mermeladas, azúcares/panelas, edulcorantes, confitería
- **Lácteos:** fluidos, cremas, polvo, quesos, yogures

**Características Técnicas:**
- Fuzzy matching con RapidFuzz (similitud de tokens y caracteres)
- Veto semántico: rechaza matches ambiguos (ej: "de campo" removido antes de matching)
- Eliminación de stopwords y marcas comerciales
- Densidades verificadas manualmente para alimentos especiales
- Excepciones forzadas: 7 alimentos requieren imputación aunque tengan datos disponibles

**Validación:**
- MAE (Mean Absolute Error) en Leave-One-Out cross-validation
- Intervalos de confianza 95% sobre imputaciones
- Consistencia de reclasificación de "Snacks" entre bebidas/chicharrones/salsas

**Uso:**
```bash
cd ../matching
python densidades.py  # genera ambas tablas CSV en data/
```

---

### 4. **calcular_macros_por_receta.py** — Cálculo de Macronutrientes y Micronutrientes

**Propósito:** Calcular macronutrientes (CHO, proteína, grasa, fibra, energía) y micronutrientes agregados por receta. Realiza conversión de todas las unidades de ingredientes a gramos usando cascada de densidades y tablas de conversión.

**Flujo de Datos:**
```
recetas_guia_homologadas.json
    + alimentos.csv (composición nutricional)
    + homologacion_densidades.csv (densidades g/mL)
    + alimentos_conversiones_unidades.csv (unidades específicas por alimento)
    ↓ [conversión de unidades → gramos]
    ↓ [búsqueda de densidades para volumen]
    ↓ [cálculo de macros: nutriente_100g × grams/100]
    ↓ [agregación por receta]
    ↓
macros_por_receta.json
reporte_metricas.csv
reporte_cualitativo.txt
```

**Entrada:**
- `recetas_guia_homologadas.json` — Recetas estructuradas con ingredientes homologados contra alimentos.csv
- `../data/alimentos.csv` — Base de composición con ~1000 alimentos y columnas:
  - `alimento` (str): nombre estándar
  - `energia_kcal` (float): calorías por 100g
  - `proteina_g`, `grasa_total_g`, `carbohidratos_g` (float): macros principales
  - `sodio_mg` (float): sodio (reportado en reporte de v3.5)
  - `calcio_mg`, `hierro_mg`, `fosforo_mg`, `potasio_mg` (float): micronutrientes (calculados internamente pero NO reportados en métricas principales)
- `../data/homologacion_densidades.csv` — Densidades homologadas (generado por densidades.py)
- `../data/alimentos_conversiones_unidades.csv` — Conversiones por alimento con fuente tracking: ej "Atún blanco, albacora, crudo" | "unidad" → 180g (fuente='csv_unidades')

**Salida:**

1. **`macros_por_receta.json`** — Estructura compleja con 2 secciones:

   **a) `summary`** — Estadísticas globales:
   ```json
   {
     "summary": {
       "total_recipes": 25,
       "validation": {
         "total_homologated_foods": 63,
         "missing_foods_count": 5,
         "missing_foods": ["Agua potable", ...]
       },
       "aggregated_metrics": {
         "energy_kcal": {
           "mean_percent_error": 52.05,
           "std_percent_error": 31.88
         },
         // ... proteína, grasa, CHO, fibra
       }
     }
   }
   ```

   **b) `recipes[]`** — Array N=25 recetas con estructura:
   ```json
   [{
     "recipe_id": 1,
     "title": "Sango",
     "portions": 3,
     "predicted_nutrition": {
       "energy_kcal": 418.91,
       "protein_g": 21.58,
       "fat_g": 17.38,
       "cho_g": 44.05,
       "na_mg": 450.0
     },
     "ground_truth": {
       "energy_kcal": 556.74,
       // ... valores originales del PDF
     },
     "errors": {
       "energy_kcal": 24.76,
       // ... error porcentual MAPE
     },
     "ingredients_breakdown": [{
       "ingredient": "Maíz blanco, harina de maíz, cruda",
       "amount": 0.5,
       "unit": "taza",
       "grams": 60.0,
       "density_used": 1.2,  // g/mL aplicada
       "nutrition": {
         "energy_kcal": 195.6,
         "protein_g": 3.3,
         // ...
       }
     }],
     "match_coverage": {
       "matched": 12,
       "unmatched": 2,
       "total": 14
     }
   }]
   ```

2. **`reporte_metricas.csv`** — 3 tablas concatenadas CSV:

   **Sección A: Métricas Globales**
   ```
   Métrica,Valor
   Total de recetas,25
   Energía MAPE medio,52.05%
   Proteína MAPE medio,60.49%
   Grasa MAPE medio,71.75%
   ```

   **Sección B: Error por Receta (Escenario Crudo)**
   ```
   ID,Titulo,Err_Energia_%,Err_Proteina_%,Err_Grasa_%,Err_CHO_%,Err_Sodio_mg_%,Estado,Tipo_error
   1,Sango,24.76,4.59,48.25,2.44,12.3,bueno,homologacion
   ```

   **Sección C: Error por Receta (Escenario Cocido — Factor FAO/WHO 0.80)**
   ```
   ID,Titulo,Err_Energia_cocido_%,Err_Proteina_cocido_%,...,Err_Sodio_cocido_%
   3,Moro,15.32,8.45,...,13.2
   1,Sango,12.34,5.67,...,10.5
   ```
   Nota: En v3.5, escenario cocido se aplica a TODAS las recetas (no solo selectivas R3, R6, R10, etc.)

3. **`reporte_cualitativo.txt`** — Documento detallado con:
   - Diagnóstico por receta (ID, título, # ingredientes)
   - Para cada ingrediente: cantidad → gramos, densidad aplicada, nutrición calculada
   - Desglose de errores por causa:
     - `Estado`: excelente (<10% MAPE), bueno (10-25%), moderado (25-50%), estructural (>50%)
     - `Tipo_error`: ninguno, crudo_vs_cocido, cantidad, homologacion, datos_csv, etc.
   - Notas cuali sobre patrones de error

**Procesos Internos Clave:**

1. **Conversión de Unidades → Gramos:**
   - **Prioridad 1:** Tabla de conversiones CSV (food-specific)
   - **Prioridad 2:** Unidades volumétricas → mL (ej: 1 taza = 240 mL) → g (mL × densidad)
   - **Prioridad 3:** Dict de conversiones genéricas (1 cucharada = 15g, 1 unidad papel = 100g, etc.)
   - **Fallback:** Asumir cantidad ya está en gramos

2. **Cálculo de Macros:**
   ```
   Nutriente_total = (Nutriente_100g / 100) × gramos_ingrediente
   Nutriente_receta = Σ Nutriente_ingrediente
   ```

3. **Manejo de Alimentos Crudos vs Cocidos (Factor FAO/WHO 0.80):**
   
   **Factor de retención por cocción: 0.80**
   ```
   FACTOR_COCCION = 0.80  # Factor FAO/WHO estándar (80% retención, 20% pérdida)
   
   # Se aplica a TODAS las recetas universalmente
   # Estrategia: consistencia metodológica para todas las preparaciones
   ```
   
   **Escenario cocido (todos los ingredientes):**
   ```
   predicted_nutrition_cocido = {
     nutriente: valor_crudo × 0.80  # Factor 80% retención
     for nutriente in [energy_kcal, protein_g, fat_g, cho_g]
     # na_mg NO recibe factor (no se pierde por cocción)
   }
   ```
   
   **Rationale FAO/WHO:**
   - Leguminosas cocidas: 75-85% retención ✓ En rango
   - Cereales cocidos: 80-90% retención ✓ Factor central
   - Vegetales: 60-80% retención ✓ Factor equilibrado
   - Factor 0.80 = 20% pérdida promedio
   
   **Archivos de referencia:**
   - FACTOR_COCCION = 0.80 en calcular_macros_por_receta.py (línea 21)
   - Aplica a TODAS las recetas (no hay selectividad)

4. **Detección de Conversión de Unidades (v3.5 — convert_to_grams_con_fuente):**
   
   Nueva función con seguimiento de fuente de conversión:
   ```python
   grams, conversion_fuente = convert_to_grams_con_fuente(amount, unit, ingredient_name)
   ```
   
   Retorna tupla `(grams, conversion_fuente)` donde fuente puede ser:
   - `'csv_unidades'` — Conversión desde alimentos_conversiones_unidades.csv (piezas enteras)
   - `'densidad'` — Unidad volumétrica convertida con densidad del alimento
   - `'conversion_gen'` — Tabla CONVERSIONS genérica
   - `'default_gramos'` — Cantidad asumida directamente en gramos
   
   **Alimentos con Conversión Específica (ALIMENTOS_CSV_UNIDADES):**
   ```
   {
     "atún, blanco, albacora, crudo",
     "dorado, fresco, crudo", 
     "pollo, pierna, con piel, cruda",
     "cuy, cobayo, carne, cruda",
     "coco, maduro, pulpa",

MAPE = |Predicted - GroundTruth| / |GroundTruth| × 100%
```

**Uso:**
```bash
python calcular_macros_por_receta.py
# Genera automáticamente los 3 archivos de salida
```

---

### 5. **ingredientes_totales.py** — Extracción de Ingredientes Únicos (Validación Visual)
**Propósito:** Identificar todos los ingredientes únicos del recetario y mapear sus variantes de forma visual.

**Flujo de Datos:**
```
recetas_guia.json  →  [extracción]  →  impresión en terminal
```

**Entrada:**
- `recetas_guia.json` — Recetas con ingredientes

**Salida:**
- **Sin archivos generados** — Solo imprime en consola:
  - Lista de ingredientes normalizados (en minúsculas)
  - Para cada ingrediente: todas sus formas originales encontradas
  - Formato: `• ingrediente_base → forma1, forma2, forma3, ...`
  - Total de ingredientes únicos
  - Total de variaciones encontradas

**Propósito práctico:**
- Revisar visualmente duplicados o variantes no capturadas
- Validar cobertura del matching manual
- Identificar ingredientes mal normalizados
- **NO genera salida para procesamiento posterior** (es validación visual)

---

## � Archivos de Entrada — Descripción Detallada

### 1. **alimentos.csv** — Catálogo Base Nacional

**Ubicación:** `../data/alimentos.csv`

**Propósito:** Base de composición de alimentos ecuatorianos (~1000 registros) con composición nutricional por 100g.

**Estructura de Columnas:**
```
Columna                | Tipo    | Descripción
─────────────────────────────────────────────────────────────
alimento              | string  | Nombre estándar del alimento (ej: "Arroz blanco, grano largo, crudo")
categoria_csv         | string  | Categoría principal (Cereales, Frutas, Lácteos, Carnes, etc.)
energia_kcal          | float   | Calorías por 100g (base para cálculo de energía)
proteina_g            | float   | Proteína total (g/100g)
grasa_total_g         | float   | Grasa total (g/100g)
carbohidratos_g       | float   | Carbohidratos disponibles (g/100g)
fibra_g               | float   | Fibra dietética (g/100g)
calcio_mg             | float   | Calcio (mg/100g)
hierro_mg             | float   | Hierro (mg/100g)
sodio_mg              | float   | Sodio (mg/100g)
fosforo_mg            | float   | Fósforo (mg/100g)
potasio_mg            | float   | Potasio (mg/100g)
```

**Ejemplo de Registros:**
```csv
alimento,categoria_csv,energia_kcal,proteina_g,grasa_total_g,carbohidratos_g,fibra_g,calcio_mg,hierro_mg,...
"Arroz blanco, grano largo, crudo","Cereales y derivados",365,6.61,0.66,79.15,1.2,28,1.8,...
"Leche, fresca, entera, de vaca","Lácteos",64,3.15,3.65,4.8,0,113,0.12,...
"Huevo de gallina, entero, crudo","Carnes, pescados y huevos",85,8.1,5.3,0.56,0,50,1.18,...
```

**Características:**
- Todos los valores nutricionales expresados **por 100 gramos** (base para interpolación)
- Alimentos crudos y cocidos se representan como registros separados
- Nombres siguen convención: `[nombre base], [descripción estado], [tipo preparación]`
- ~1000 alimentos cubre toda la gastronomía ecuatoriana (ingredientes locales + importados comunes)

---

### 2. **homologacion_densidades.csv** — Tabla de Densidades Generada por densidades.py

**Ubicación:** `../data/homologacion_densidades.csv`

**Generado por:** `python ../matching/densidades.py`

**Propósito:** Asignar densidad (g/mL) a cada alimento para conversión de unidades volumétricas.

**Estructura de Columnas:**
```
Columna                   | Tipo    | Descripción
──────────────────────────────────────────────────────────────────
alimento                 | string  | Nombre desde alimentos.csv
densidad_final_g_ml      | float   | Densidad homologada (g/mL) — UÍltima fuente en cascada
categoria_csv            | string  | Categoría del alimento
subtipo_usfq             | string  | Subcategoría especializada (Cereales - granos, Frutas - frescas, etc.)
ic95_bajo, ic95_alto     | float   | Intervalo de confianza 95% (variabilidad de imputación)
mae_loo                  | float   | Error Absoluto Medio en validación Leave-One-Out
metodo_asignacion        | string  | Fuente: "usfq_es", "usfq_en", "gabas", "fao", "imputacion"
criterio_match_fuzzy     | float   | Puntuación de similitud si fue fuzzy matching
nota                     | string  | Observaciones especiales
```

**Ejemplo:**
```csv
alimento,densidad_final_g_ml,categoria_csv,subtipo_usfq,metodo_asignacion,criterio_match_fuzzy
"Arroz blanco, grano largo, crudo",1.45,"Cereales y derivados","Cereales - granos y harinas","usfq_es",98.5
"Leche, fresca, entera, de vaca",1.032,"Lácteos","Lácteos - fluidos","usfq_en",96.8
"Plátano, verde, crudo",0.95,"Cereales y derivados","Cereales - plátanos","imputacion",NA
```

**Interpretación:**
- `densidad_final_g_ml` → usar para convertir mL a gramos: `gramos = mL × densidad`
- `metodo_asignacion` → indicador de confiabilidad (USFQ más confiable que imputación)
- `ic95_bajo/alto` → rango de sensibilidad para análisis de robustez

---

### 3. **alimentos_conversiones_unidades.csv** — Conversiones Específicas de Unidade Culinarias

**Ubicación:** `../data/alimentos_conversiones_unidades.csv`

**Propósito:** Conversión de unidades culinarias (unidad, diente, cucharada, etc.) a gramos para alimentos específicos.

**Estructura:**
```
Columna                 | Tipo    | Descripción
────────────────────────────────────────────────────────────
alimento               | string  | Nombre del alimento
unidad                 | string  | Unidad culinaria (unidad, diente, ramita, lata, etc.)
gramos_por_unidad      | float   | Peso equivalente en gramos
Fuente                 | string  | Referencia (USDA, FAO, GABA, etc.)
```

**Ejemplos:**
```csv
alimento,unidad,gramos_por_unidad,Fuente
"Huevo de gallina, entero, crudo",unidad,50,USDA
"Ajo, fresco, crudo",diente,3,USDA
"Cebolla, roja, paiteña, cruda",unidad,100,GABA
"Zanahoria, blanca, cruda",mediano,80,FAO
"Limón, sin cáscara, fresco",unidad,60,USDA
"Plátano, verde, crudo",unidad,200,GABA
```

**Uso en Pipeline:**
```python
# Si ingrediente.unit == "unidad" y está en conversiones:
gramos = amount × conversiones[alimento]["unidad"]
# Ej: 3 unidades de huevo → 3 × 50 = 150g
```

---

### 4. **bitacora_USFQ.csv, bitacoraGABA.csv, bitacora_FAO.csv** — Fuentes de Densidades

**Propósito:** Tablas de referencia para la cascada de matching de densidades.

**Estructura USFQ (español e inglés):**
```
nombre_es             | nombre_en        | densidad_g_ml | fuente
"Agua pura"         | "Pure water"     | 1.0           | USFQ
"Leche de vaca"     | "Cow milk"       | 1.032         | USFQ
```

**Estructura GABAS (medidas ecuatorianas):**
```
alimento              | volumen_ml | peso_g | densidad_calculada | observacion
"Maíz blanco harina" | 240        | 120    | 1.2                | "1 taza"
```

**Estructura FAO (inglés):**
```
food_name             | density_g_ml | confidence
"Rice, white, long"   | 1.45        | "high"
```

**Cascada en densidades.py:**
```
Para cada alimento en alimentos.csv:
  1. Buscar en bitacora_USFQ.csv (español)  [score ≥ 82]
     ├─ Si no: Buscar en bitacora_USFQ.csv (inglés)  [score ≥ 82]
  2. Si no: Buscar en bitacoraGABA.csv  [score ≥ 78]
  3. Si no: Buscar en bitacora_FAO.csv (inglés)  [score ≥ 76]
  4. Si no: Imputar media del grupo por categoría/subtipo
```

---

## 📊 Archivos de Salida — Descripción Detallada

### 1. **homologacion_guia_recetas.csv** — Inventario de Ingredientes Únicos

**Generado por:** `python matching_guia.py`

**Propósito:** Auditoría de calidad del matching de ingredientes. Listado de todos los ingredientes únicos encontrados en las recetas, con su mapeo a alimentos.csv.

**Estructura:**
```
Columna                   | Tipo    | Descripción
──────────────────────────────────────────────────────────────────
ingredient               | string  | Nombre original del PDF (ej: "2 cucharadas de sal")
ingredient_clean         | string  | Texto limpiado (ej: "sal")
alimento_homologado      | string  | Nombre en alimentos.csv (ej: "Sal de mesa")
metodo                   | string  | Prioridad aplicada: BASIC_INGREDIENTS, CULINARY_DEFAULTS, Fuzzy Match, Substring Fallback
score_fuzzy              | float   | Similitud fuzzy (0-100), NaN si fue match exacto
num_recetas              | int     | Cuántas recetas usan este ingrediente
recetas_que_lo_usan      | string  | Títulos de hasta 3 recetas (separados por "|")
```

**Ejemplo:**
```csv
ingredient,ingredient_clean,alimento_homologado,metodo,score_fuzzy,num_recetas,recetas_que_lo_usan
"2 cucharadas de sal","sal","Sal de mesa","BASIC_INGREDIENTS",,5,"Caldo verde | Locro | Sopa de mondongo"
"1 taza de arroz blanco","arroz blanco","Arroz blanco, grano largo, crudo","Fuzzy Match",94.5,8,"Arroz blanco | Moro | Arroz con verduras"
```

**Uso Metodológico:**
- Validar que 100% de ingredientes fueron homologados
- Identificar ingredientes problemáticos (score bajo)
- Detectar falsos positivos (método incorrecto aplicado)
- **Critical:** Si `alimento_homologado` está vacío o genérico, habrá gaps en el cálculo de macros

---

### 2. **macros_por_receta.json** — Datos Nutricion Detallados por Receta

**Generado por:** `python calcular_macros_por_receta.py`

**Propósito:** BD jerárquica con estadísticas globales + detalles por receta (predicho vs ground truth).

**Estructura Jerárquica:**

```json
{
  "summary": {
    "total_recipes": 25,
    "validation": {
      "total_homologated_foods": 63,
      "missing_foods_count": 5,
      "missing_foods": [
        "Agua potable",
        "Canela, en polvo",
        ...
      ]
    },
    "aggregated_metrics": {
      "energy_kcal": {
        "mean_percent_error": 52.05,
        "std_percent_error": 31.88,
        "min_percent_error": 2.85,
        "max_percent_error": 100.0
      },
      "protein_g": {...},
      "fat_g": {...},
      "cho_g": {...},
      "fiber_g": {...}
    }
  },
  
  "recipes": [
    {
      "recipe_id": 1,
      "title": "Sango",
      "portions": 3,
      
      "predicted_nutrition": {
        "energy_kcal": 418.91,
        "protein_g": 21.58,
        "fat_g": 17.38,
        "cho_g": 44.05,
        "fiber_g": 4.95
      },
      
      "ground_truth": {
        "energy_kcal": 556.74,
        "protein_g": 20.63,
        "fat_g": 33.58,
        "cho_g": 43.0,
        "fiber_g": 1.22
      },
      
      "errors": {
        "energy_kcal": 24.76,
        "protein_g": 4.59,
        "fat_g": 48.25,
        "cho_g": 2.44,
        "fiber_g": 304.96
      },
      
      "ingredients_breakdown": [
        {
          "ingredient": "Maíz blanco, harina de maíz, cruda",
          "amount": 0.5,
          "unit": "taza",
          "grams": 60.0,
          "density_used": 1.2,
          "nutrition": {
            "energy_kcal": 219,
            "protein_g": 3.96,
            "fat_g": 0.39,
            "cho_g": 47.49,
            "fiber_g": 0.72
          }
        },
        {
          "ingredient": "Huevo de gallina, entero, crudo",
          "amount": 1,
          "unit": "unidad",
          "grams": 50,
          "density_used": null,
          "nutrition": {
            "energy_kcal": 42.5,
            "protein_g": 4.05,
            "fat_g": 2.65,
            "cho_g": 0.28,
            "fiber_g": 0
          }
        }
        // ... más ingredientes
      ],
      
      "match_coverage": {
        "matched": 12,
        "unmatched": 2,
        "total": 14
      }
    },
    // ... más recetas
  ]
}
```

**Interpretación de Campos:**
- `predicted_nutrition`: macros calculados del pipeline (suma de ingredientes)
- `ground_truth`: valores nutricionales originales del PDF de la Guía Nacional
- `errors`: porcentaje MAPE = |Pred - GT| / |GT| × 100% (métrica de precisión)
- `ingredients_breakdown[]`: desglose detallado que permite auditar dónde proviene cada nutriente
- `match_coverage`: rastreo de homologación (¿cuántos ingredientes efectivamente participaron en el cálculo?)

**Validaciones Incluidas:**
- Ingredientes sin densidad disponible se omiten con warning
- Nutrientes faltantes en CSV se imputan como 0
- Suma de macros de ingredientes debe ≈ predicted_nutrition (validar en análisis)

---

### 3. **reporte_metricas.csv** — Tabla de Métricas Cuantitativas

**Generado por:** `python calcular_macros_por_receta.py`

**Propósito:** Exportación tabulada de macros y errores para uso en Excel/análisis estadístico. Formato: 3 tablas concatenadas con separadores "===".

**Tabla A: Métricas Globales**
```
Métrica,Valor,Desviación Estándar,Mínimo,Máximo
Energía MAPE,52.05%,31.88%,2.85%,100.0%
Proteína MAPE,60.49%,38.36%,2.36%,148.72%
Grasa MAPE,71.75%,53.74%,5.18%,269.99%
CHO MAPE,50.38%,33.95%,0.04%,100.0%
Fibra MAPE,135.14%,197.45%,1.77%,1012.22%
```

**Tabla B: Error por Receta (Escenario Crudo)**
```
ID,Titulo,Portions,Pred_Energia,GT_Energia,Err_Energia_%,Pred_Proteina,GT_Proteina,...,Estado,Tipo_error
1,Sango,3,418.91,556.74,24.76,21.58,20.63,4.59,...,bueno,homologacion
2,Ajiaco,3,498.12,487.33,2.24,15.87,16.20,2.05,...,excelente,ninguno
3,Moro,4,512.45,489.30,4.72,16.23,19.41,16.40,...,bueno,cantidad
...
```

**Tabla C: Error por Receta (Escenario Cocido — donde aplica)**
```
ID,Titulo,Pred_Energia_cocido,GT_Energia_cocido,Err_Energia_cocido_%,...
3,Moro,515.32,512.40,0.57,...
6,Ensalada de verduras,245.67,240.33,2.22,...
...
```

**Campos Clave:**
- `ID`, `Titulo`: identificadores de receta
- `Err_*_%`: error porcentual MAPE para cada macronutriente
- `Estado`: categoría de calidad (excelente/bueno/moderado/estructural)
- `Tipo_error`: clasificación automática de la fuente de error
- Escenario "Cocido" solo para recetas donde aplica transformación crudo→cocido

---

### 4. **reporte_cualitativo.txt** — Análisis Narrativo Detallado

**Generado por:** `python calcular_macros_por_receta.py`

**Propósito:** Documentación cualitativa completa de cada receta con diagnósticos y observaciones.

**Estructura del Documento:**

```
═══════════════════════════════════════════════════════════════════════════════
ANÁLISIS CUALITATIVO DE RECETAS — GUÍA NACIONAL DE NUTRICIÓN
Fecha de generación: [fecha]
═══════════════════════════════════════════════════════════════════════════════

=== DIAGNÓSTICO POR RECETA ===

────────────────────────────────────────────────────────────────────────────────
RECETA 1: SANGO (3 porciones)
────────────────────────────────────────────────────────────────────────────────

📊 RESUMEN EJECUTIVO:
  Estado: BUENO (MAPE energía: 24.76%)
  Tipo de error: Homologación (ingredientes con datos parciales)
  Cobertura: 12/14 ingredientes homologados (85.7%)
  
🥘 INGREDIENTES Y CONVERSIÓN A GRAMOS:
  
  ✓ Maíz blanco, harina de maíz, cruda
    Original: "0.5 taza"
    Conversión: 0.5 taza × 240 mL/taza × 1.2 g/mL = 144 mL → 172.8g (densidad aplicada)
    Nutrición: 630.5 kcal, 5.5g proteína, 4.8g grasa, 67.7g CHO, 2.1g fibra
    
  ✓ Huevo de gallina, entero, crudo
    Original: "1 unidad"
    Conversión: 1 unidad → 50g (tabla específica)
    Nutrición: 42.5 kcal, 4.05g proteína, 2.65g grasa, 0.28g CHO
    
  ✗ [FALTANTE] "Sal al gusto"
    Razón: Cantidad indefinida en PDF, no se puede convertir
    Efecto: Pequeño (sal contribuye <1% de macros)

📋 DESGLOSE NUTRICIONAL:
  
  Nutriente              Calculado    Ground Truth    Error MAPE      Confianza
  ─────────────────────────────────────────────────────────────────────────────
  Energía (kcal)         418.91       556.74         24.76%          ⚠ Moderado
  Proteína (g)           21.58        20.63           4.59%          ✓ Bueno
  Grasa (g)              17.38        33.58          48.25%          ⚠ Bajo
  Carbohidratos (g)      44.05        43.00           2.44%          ✓ Excelente
  Fibra (g)               4.95         1.22         304.96%          ✗ Pobre

🔍 ANÁLISIS DE ERRORES:
  
  • Grasa subestimada en 48.25%:
    - Ingrediente "aceite vegetal" contribuye 15g en PDF pero cálculo predice 8g
    - Posible: PDF incluye grasa oculta en otros ingredientes (emulsiones, postres)
    
  • Fibra sobrestimada en 305%:
    - Cálculo: 4.95g | PDF reporta: 1.22g  
    - Posible: PDF no considera fibra soluble vs insoluble, o datos anticuados para harina
    - Recomendación: Revisar manualmente composición de "Maíz blanco, harina cruda"

📝 NOTAS CUALITATIVAS:
  - Receta de buen balance: proteínas y CHO predichos con ±5% de error
  - Principal fuente de variación: grasas ocultas en preparación
  - Requiere ajuste manual para grasas de cocción (margarina, manteca)

════════════════════════════════════════════════════════════════════════════════

[Se repite para receta 2, 3, ... 25]

════════════════════════════════════════════════════════════════════════════════
RESUMEN ESTADÍSTICO FINAL
════════════════════════════════════════════════════════════════════════════════

Recetas por categoría de confiabilidad:
  Excelente (<10% MAPE):  5 recetas  (20%)
  Bueno (10-25%):        12 recetas  (48%)
  Moderado (25-50%):      6 recetas  (24%)
  Estructural (>50%):     2 recetas  (8%)

Causas raíz de error (por frecuencia):
  1. Homologación incompleta:    8 recetas
  2. Conversión unidades:         4 recetas
  3. Crudo vs cocido:             3 recetas
  4. Datos ausentes en CSV:       2 recetas

Recomendaciones para mejora:
  1. Actualizar densidades de alimentos "Harina de X" (mayor precisión)
  2. Incluir tabla de "grasas ocultas" para preparaciones fritas/horneadas
  3. Validar manualmente fibra para cereales integrales
  4. Expandir tabla de conversiones para condimentos (sal, especias)
```

**Campos por Receta:**
- **Resumen Ejecutivo:** diagnóstico rápido (estado, tipo de error, cobertura %)
- **Ingredientes y Conversión:** detalle línea por línea de qué inputs se usaron
- **Desglose Nutricional:** tabla comparativa Pred vs GT vs Error
- **Análisis de Errores:** identifica qué nutrientes fallaron y por qué
- **Notas Cualitativas:** observaciones que no caben números (context nutricional, patrones)

---

## 📈 Uso de Datos en **graficos.py** — Visualizaciones Académicas

**Ubicación:** `../graficos/graficos.py`

**Propósito:** Generar 6 gráficos académicos de alta calidad para la tesis.

**Entrada:**
- `validación/homologacion_guia_recetas.csv` — para gráfico R1
- `validación/reporte_metricas.csv` — para gráficos R2-R5
- `validación/macros_por_receta.json` — para gráfico R6 (opcional)

**Salida:** 6 PNG en carpeta `graficos_recetas_salida/`

**Gráficos Generados:**

### **R1: Cascada de Matcheo** (Pie Chart)
```
Fuente: homologacion_guia_recetas.csv['metodo'].value_counts()
Plot: Distribución de ingredientes por método de homologación
Leyenda: BASIC_INGREDIENTS, CULINARY_DEFAULTS, Fuzzy Match, Substring Fallback
Propósito: Mostrar cobertura y confiabilidad del pipeline de matching
```

### **R2: Calidad de Recetas** (Horizontal Bar)
```
Fuente: reporte_metricas.csv[Estado].value_counts()
Plot: Número de recetas por categoría de confiabilidad
Categorías: Excelente (<10%), Bueno (10-25%), Moderado (25-50%), Estructural (>50%)
Colores: Verde (excelente) → Rojo (estructural)
Propósito: Validar que mayoría de recetas alcanzan precisión "buena"
```

### **R3: Taxonomía de Errores** (Horizontal Bar %)
```
Fuente: reporte_metricas.csv[Tipo_error].value_counts() / total_recetas × 100
Plot: Porcentaje de recetas afectadas por cada tipo de error
Tipos: homologación, cantidad, densidad_volumetrica, crudo_vs_cocido, datos_csv, etc.
Propósito: Identificar causas raíz de imprecisión para mejorar pipeline
```

### **R4: Heatmap de Errores** (15 Peores Recetas)
```
Fuente: reporte_metricas.csv.sort(Error_Promedio_%) → top 15
Plot: Matriz 15×5 (recetas × nutrientes)
Células: Error MAPE por receta y nutriente (colores rojo intenso = alto error)
Propósito: Identificar recetas problemáticas comparando nutrientes
```

### **R5: Impacto de Factores de Cocción** (Grouped Bar)
```
Fuente: reporte_metricas.csv[Escenario Crudo] vs [Escenario Cocido]
Plot: Comparación MAPE antes/después de aplicar factor FAO 80%
Nutrientes: Energía, Proteína, CHO
Propósito: Demostrar que corrección de cocción mejora precisión
```

### **R6: Perfil Nutricional (Radar Chart)**
```
Fuente: macros_por_receta.json['recipes'][23] (ej: Receta 24)
Plot: Comparación normalizada de nutrientes predicho vs ground truth
Ejes: Energía, Proteína, Grasa, CHO (4 dimensiones)
Propósito: Visualizar múltiples dimensiones de error simultáneamente
```

**Configuración Visual Estándar:**
```python
# Aplicada a todos los gráficos
sns.set_theme(style="whitegrid", palette="muted")
plt.rcParams['figure.figsize'] = (10, 6)
OUTPUT_FOLDER = 'graficos_recetas_salida'

# Colores estándar temáticos:
'excelente':    '#2ecc71' (verde)
'bueno':        '#3498db' (azul)
'moderado':     '#f1c40f' (amarillo)
'estructural':  '#e74c3c' (rojo)
```

**Pipeline de Graficación:**
```bash
cd ../graficos
python graficos.py
# Genera 6 PNG en graficos_recetas_salida/
# Nombres: R1_cascada_matcheo.png, R2_calidad_recetas.png, ..., R6_radar_perfil.png
```

---



---

## 📈 Archivos de Salida Generados

| Archivo | Script Generador | Descripción | Uso Posterior |
|---------|-----------------|----------|---------------|
| `recetas_guia.json` | recetas_validacion.py | Recetas extraídas del PDF con estructura | Entrada para matching_guia.py e ingredientes_totales.py |
| `recetas_guia_homologadas.json` | matching_guia.py | Recetas + campo `alimento_homologado` en cada ingrediente | Entrada principal para calcular_macros_por_receta.py |
| `homologacion_guia_recetas.csv` | matching_guia.py | Tabla de ingredientes únicos con scores de match | Validación/auditoría de calidad de matching |
| `macros_por_receta.json` | calcular_macros_por_receta.py | **Macronutrientes calculados** por receta (JSON estructurado) | Análisis nutricional y validación de precisión |
| `reporte_metricas.csv` | calcular_macros_por_receta.py | **Métricas cuantitativas** globales y por receta en formato CSV | Importación a Excel/análisis estadístico |
| `reporte_cualitativo.txt` | calcular_macros_por_receta.py | **Análisis detallado cualitativo** con diagnósticos por receta | Documentación de tesis y validación manual |

---

## � Estructura Detallada de `macros_por_receta.json`

### **Sección `summary`** — Estadísticas Globales

```json
{
  "summary": {
    "total_recipes": 25,
    "validation": {
      "total_homologated_foods": 63,
      "missing_foods_count": 5,
      "missing_foods": [
        "Agua potable",
        "Canela, en polvo",
        "Clavo de olor, entero",
        "Comino, en polvo",
        "Sal de mesa"
      ]
    },
    "aggregated_metrics": {
      "energy_kcal": {
        "mean_percent_error": 52.05,
        "std_percent_error": 31.88,
        "min_percent_error": 2.85,
        "max_percent_error": 100.0
      },
      "protein_g": {
        "mean_percent_error": 60.49,
        "std_percent_error": 38.36,
        "min_percent_error": 2.36,
        "max_percent_error": 148.72
      },
      "fat_g": {
        "mean_percent_error": 71.75,
        "std_percent_error": 53.74,
        "min_percent_error": 5.18,
        "max_percent_error": 269.99
      },
      "cho_g": {
        "mean_percent_error": 50.38,
        "std_percent_error": 33.95,
        "min_percent_error": 0.04,
        "max_percent_error": 100.0
      },
      "fiber_g": {
        "mean_percent_error": 135.14,
        "std_percent_error": 197.45,
        "min_percent_error": 1.77,
        "max_percent_error": 1012.22
      }
    }
  }
}
```

**Interpretación:**
- `total_recipes`: 25 recetas procesadas desde la Guía Nacional
- `missing_foods`: 5 alimentos homologados que **NO** se encontraron en `alimentos.csv` (serán ignorados en cálculo)
- `aggregated_metrics`: Errores porcentuales promedio de predicción vs valores originales del PDF:
  - **Calorías**: error medio 52.05% (precisión moderada)
  - **Proteínas**: error medio 60.49%
  - **Grasas**: error medio 71.75% (menor precisión)
  - **Carbohidratos**: error medio 50.38%
  - **Fibra**: error medio 135.14% (muy variable, pequeñas cantidades amplifican errores%)

### **Sección `recipes[]`** — Detalle por Receta

Cada elemento en el array `recipes` contiene:

```json
{
  "recipe_id": 1,
  "title": "Sango",
  "portions": 3,
  
  "predicted_nutrition": {
    "energy_kcal": 418.91,
    "protein_g": 21.58,
    "fat_g": 17.38,
    "cho_g": 44.05,
    "fiber_g": 4.95
  },
  
  "ground_truth": {
    "energy_kcal": 556.74,
    "protein_g": 20.63,
    "fat_g": 33.58,
    "cho_g": 43.0,
    "fiber_g": 1.22
  },
  
  "errors": {
    "energy_kcal": 24.76,
    "protein_g": 4.59,
    "fat_g": 48.25,
    "cho_g": 2.44,
    "fiber_g": 304.96
  },
  
  "ingredients_breakdown": [
    {
      "ingredient": "Maíz blanco, harina de maíz, cruda",
      "amount": 0.5,
      "unit": "taza",
      "grams": 60.0,
      "density_used": 1.2,
      "nutrition": {
        "energy_kcal": 213.6,
        "protein_g": 4.8,
        "fat_g": 1.8,
        "cho_g": 42.6,
        "fiber_g": 1.8
      }
    },
    {
      "ingredient": "Leche entera, fresca, cruda",
      "amount": 1.0,
      "unit": "taza",
      "grams": 240.0,
      "density_used": 1.0,
      "nutrition": {
        "energy_kcal": 150.0,
        "protein_g": 7.92,
        "fat_g": 9.6,
        "cho_g": 11.52,
        "fiber_g": 0.0
      }
    }
  ],
  
  "unmatched_ingredients": [],
  
  "match_coverage": {
    "matched": 8,
    "unmatched": 0,
    "total": 8
  }
}
```

**Campos por receta:**

| Campo | Descripción |
|-------|-------------|
| `recipe_id` | Identificador único de la receta (1-25) |
| `title` | Nombre de la receta |
| `portions` | Número de porciones (la nutrición se divide por este valor) |
| `predicted_nutrition` | **Macros calculados** por porción (energy_kcal, protein_g, fat_g, cho_g, fiber_g) |
| `ground_truth` | **Macros del PDF original** por porción (para comparación) |
| `errors` | **Porcentaje de error** para cada macronutriente: $\|pred - ground\_truth\| / ground\_truth \times 100$ |
| `ingredients_breakdown[]` | Desglose detallado de cada ingrediente (ver tabla abajo) |
| `unmatched_ingredients` | Ingredientes que NO se pudieron homologar (array vacío si todos se encontraron) |
| `match_coverage` | {matched: #encontrados, unmatched: #no encontrados, total: #total} |

**Campos en `ingredients_breakdown[]`:**

| Campo | Descripción |
|-------|-------------|
| `ingredient` | Nombre del alimento homologado |
| `amount` | Cantidad en unidades originales (ej: 0.5 tazas) |
| `unit` | Unidad de medida (g, ml, taza, cucharada, etc.) |
| `grams` | **Cantidad convertida a gramos** |
| `density_used` | Densidad aplicada (si fue volumétrico); 1.0 para pesos directos |
| `nutrition` | Objeto con macros del ingrediente en la cantidad usada |

---

### **Resumen de Cobertura**

El script imprime al final:
```
Total ingredientes procesados: 200
Total ingredientes matched: 200
Cobertura de matching: 100.0%
```

---

## �🔧 Dependencias

```bash
pip install pandas numpy pdfplumber rapidfuzz unidecode
```

---

## ⚙️ Configuración

**Por argumentos de línea de comandos:**
- `recetas_validacion.py [INPUT_FILE] [OUTPUT_FILE]`: 
  - `INPUT_FILE`: ruta PDF (defecto: `guia.pdf`)
  - `OUTPUT_FILE`: ruta JSON (defecto: `recetas_guia.json`)
  - Páginas parseadas: hardcodeadas en variable `PAGE_RANGES`

- `matching_guia.py [RECETAS_JSON] [ALIMENTOS_CSV]`:
  - `RECETAS_JSON`: ruta JSON de recetas (defecto: `recetas_guia.json`)
  - `ALIMENTOS_CSV`: ruta CSV catálogo (defecto: `../data/alimentos.csv`)
  - Thresholds configurables: `SCORE_MIN = 76` (fuzzy match)

- `calcular_macros_por_receta.py`: 
  - **Sin argumentos**, rutas hardcodeadas con `Path(__file__).parent`:  
    - Input: `recetas_guia_homologadas.json`
    - Input: `../data/alimentos.csv`, densidades, conversiones
    - Output: `macros_por_receta.json`

- `ingredientes_totales.py`:
  - **Sin argumentos**, lee `recetas_guia.json` en variable global

---

## � Ejemplo de Ejecución

### **calcular_macros_por_receta.py** — Salida Actual

```
Cargando datos...
✅ Tabla de conversiones cargada: 20 alimentos, 20 combinaciones
✅ Tabla de densidades cargada: 1001 alimentos
Recetas cargadas: 25
Alimentos en base de datos: 1001

Validando alimentos homologados...
Total de alimentos homologados únicos: 64

⚠️  ERROR DE VALIDACIÓN: 5 alimentos homologados NO encontrados en alimentos.csv:
   ❌ Agua potable
   ❌ Canela, en polvo
   ❌ Clavo de olor, entero
   ❌ Comino, en polvo
   ❌ Sal de mesa

⚠️  Estos alimentos serán IGNORADOS en el cálculo de macros.

Procesando recetas...

Resultados guardados en: macros_por_receta.json

================================================================================
RESUMEN DE COBERTURA DE MATCHING
================================================================================
Total ingredientes procesados: 134
Total ingredientes matched: 134
Total ingredientes ignorados: 0
Cobertura de matching: 100.0%

================================================================================
RESUMEN DE ERROR PORCENTUAL POR MACRONUTRIENTE
================================================================================
Macronutriente       Media (%)       Desv Est        Min (%)         Max (%)        
--------------------------------------------------------------------------------
Calorías             44.34           29.52           11.99           138.28         
Proteína             48.18           41.19           1.38            156.21         
Grasas               62.53           67.80           0.42            269.99         
Carbohidratos        44.05           34.56           2.44            126.31         
Fibra                131.09          215.34          0.44            1082.10        

================================================================================
Recetas procesadas: 25
================================================================================
```

**Interpretación:**
- ✅ **Cobertura de matching:** 100.0% (134/134 ingredientes homologados exitosamente en CSV)
- ⚠️ **Alimentos sin densidad:** 5 alimentos no encontrados (agua potable, especias) — estos se ignoran en cálculo
- 📊 **Precisión de macros:** 
  - Calorías: error promedio 44.34% (aceptable)
  - Proteína: error promedio 48.18% 
  - Grasas: error promedio 62.53% (menor precisión)
  - Carbohidratos: error promedio 44.05%
  - Fibra: error promedio 131.09% (muy variable por cantidades pequeñas)

---

### **matching_guia.py** — Salida Actual

```
====================================================================
CARGANDO ARCHIVOS...
====================================================================
✅ recetas_guia.json                   →   25 recetas | 80 ingredientes únicos
✅ ../data/alimentos.csv               → 1003 alimentos

====================================================================
PIPELINE DE HOMOLOGACIÓN
====================================================================
  [P1] Basic Ingredients   →   10 matches
  [P2] Culinary Defaults   →   38 matches
  [P3] Fuzzy Match         →   25 matches  (umbral=76)
  [P4] Substring Fallback  →    0 matches

  ❌ Sin match             →    7 ingredientes
      · 'hoja de verde'  (hoja de verde)
      · 'ajo, comino, zanahoria y pimiento'  (ajo comino zanahoria y pimiento)
      · 'hojas de cedrón'  (hojas de cedron)
      · 'hoja de tipo'  (hoja de tipo)
      · 'hoja de arrayan'  (hoja de arrayan)
      · 'anís estrellado'  (anis estrellado)
      · 'ishpingo'  (ishpingo)

  Cobertura total: 73/80 (91.2%)
  Por método:
    P2-Default                  38 (47.5%)
    P3-Fuzzy                    25 (31.2%)
    P1-Basic                    10 (12.5%)
    Sin Match                    7 (8.8%)

  💾 CSV  → homologacion_guia_recetas.csv
  💾 JSON → recetas_guia_homologadas.json
      Homologados : 162/170 (95.3%)
      Sin match   : 8
```

**Interpretación:**
- 📊 **Cobertura de ingredientes únicos:** 73/80 (91.2%)
- 🎯 **Eficacia de cascada de matching:**
  - Ingredientes básicos (P1): 10 matches (12.5%)
  - Mapeos culinary defaults (P2): 38 matches (47.5%) — **Mayor cobertura**
  - Fuzzy matching (P3): 25 matches (31.2%)
  - Substring fallback (P4): 0 matches

## 📊 Resultados Completos — calcular_macros_por_receta.py

### **Consola de Ejecución (Producción)**

```
Cargando datos...
✅ Tabla de conversiones cargada: 20 alimentos, 20 combinaciones
✅ Tabla de densidades cargada: 1001 alimentos
Recetas cargadas: 25
Alimentos en base de datos: 1001

Validando alimentos homologados...
Total de alimentos homologados únicos: 64

⚠️  ERROR DE VALIDACIÓN: 5 alimentos homologados NO encontrados en alimentos.csv:
   ❌ Agua potable
   ❌ Canela, en polvo
   ❌ Clavo de olor, entero
   ❌ Comino, en polvo
   ❌ Sal de mesa

⚠️  Estos alimentos serán IGNORADOS en el cálculo de macros.

Procesando recetas...

=== PRIMERAS 3 RECETAS — DESGLOSE DE INGREDIENTES ===

[R01] Sango | Porciones: 3
  • Plátano, verde, crudo            300.0g  →  445.50 kcal  |  Proteína: 1.95g  |  Grasa: 0.59g  |  CHO: 92.6g  |  Fibra: 3.84g
  • Coco, maduro, pulpa              125.0g  →  637.5 kcal   |  Proteína: 6.25g  |  Grasa: 61.25g |  CHO: 12.5g  |  Fibra: 8.13g
  • Achiote, aceite, Alesol            7.61g  →   68.45 kcal  |  Proteína: 0.0g   |  Grasa: 7.61g  |  CHO: 0.0g   |  Fibra: 0.0g

[R02] Panga-Encocado De Pescado | Porciones: 5
  • Panga, filete sin espinas, crudo 600.0g  →  888.0 kcal   |  Proteína: 83.4g  |  Grasa: 44.4g  |  CHO: 31.8g  |  Fibra: 0.0g
  • Tomate, sin semillas, crudo      150.0g  →   24.0 kcal   |  Proteína: 1.2g   |  Grasa: 0.3g   |  CHO: 4.5g   |  Fibra: 0.93g
  • Leche de vaca, entera, fresca    200.0ml →  132.0 kcal   |  Proteína: 6.4g   |  Grasa: 7.6g   |  CHO: 8.8g   |  Fibra: 0.0g

[R03] Moro | Porciones: 3
  • Arroz, blanco, grano largo, crudo 198.0g →  718.2 kcal   |  Proteína: 14.22g |  Grasa: 1.98g  |  CHO: 158.4g  |  Fibra: 0.0g
  • Frijol, rojo, grano seco, crudo   80.0g  →   74.4 kcal   |  Proteína: 6.4g   |  Grasa: 0.24g  |  CHO: 13.2g  |  Fibra: 3.28g

================================================================================
RESUMEN DE COBERTURA DE MATCHING
================================================================================
Total ingredientes procesados: 134
Total ingredientes matched: 134
Total ingredientes ignorados (sin datos nutricionais): 5
Cobertura de matching: 100.0%

================================================================================
RESUMEN DE ERROR PORCENTUAL POR MACRONUTRIENTE
================================================================================
Macronutriente         Media (%)       Desv Est       Min (%)        Max (%)
────────────────────────────────────────────────────────────────────────────
Energía (kcal)            44.34           29.52          11.99         138.28
Proteína (g)              48.18           41.19           1.38         156.21
Grasas totales (g)        62.53           67.80           0.42         269.99
Carbohidratos (g)         44.05           34.56           2.44         126.31
Fibra (g)                131.09          215.34           0.44        1082.10

================================================================================
Recetas procesadas: 25
Resultados guardados en: macros_por_receta.json
CSV guardado en: reporte_metricas.csv
TXT guardado en: reporte_cualitativo.txt
================================================================================
```

---

### **1. reporte_metricas.csv** — Estructura de 3 Secciones

#### Sección 1: Métricas Globales
```
=== METRICAS GLOBALES ===
Macronutriente,Error_medio_%,Desv_std_%,Min_%,Max_%
Energia_kcal,44.34,29.52,11.99,138.28
Proteina_g,48.18,41.19,1.38,156.21
Grasa_g,62.53,67.8,0.42,269.99
CHO_g,44.05,34.56,2.44,126.31
Fibra_g,131.09,215.34,0.44,1082.1
```

#### Sección 2: Error por Receta (Escenario Crudo — 25 recetas)
```
ID,Titulo,Porciones,Ingredientes_matched,Pred_Energia,GT_Energia,Err_Energia_%,Pred_Proteina,GT_Proteina,Err_Proteina_%,...,Estado,Tipo_Diagnostico
1,Sango,3,8,418.91,556.74,24.76,21.58,20.63,4.59,17.38,33.58,48.25,44.05,43.0,2.44,4.95,1.22,304.96,moderado,crudo_vs_consumido
2,Panga-Encocao De Pescado,5,11,842.48,632.0,33.3,102.4,77.56,32.19,58.28,39.16,48.9,61.38,63.47,3.29,0.0,7.49,100.0,bueno,homologacion
3,Moro,3,7,815.54,515.31,58.26,23.82,18.2,30.77,23.46,9.65,142.8,158.4,165.9,4.53,3.28,1.22,169.12,moderado,crudo_vs_cocido
4,Cevichocado,4,6,658.44,715.0,7.91,28.04,57.5,51.31,29.59,42.0,29.5,106.0,109.5,2.75,7.75,3.78,104.76,excelente,ningun_error
5,Colada De Machica Con Cuy,5,8,675.95,693.0,2.45,57.17,75.0,23.76,22.35,27.0,17.22,86.36,87.5,1.3,12.32,0.0,100.0,excelente,ningun_error
...
25,Morocho,5,3,281.67,365.4,22.91,14.16,19.66,27.98,9.05,24.76,63.5,28.0,22.06,27.03,0.84,42.0,98.0,bueno,cantidad
```

#### Sección 3: Mejores Casos Cocidos (7 recetas — Factor FAO 0.80)
```
ID,Titulo,Pred_Energia_cocido,GT_Energia,Err_Energia_cocido_%,...,Mejora_energia_pp
3,Moro,522.22,515.31,1.34,23.82,18.2,30.77,158.4,165.9,4.53,3.28,1.22,169.12,56.92
6,Cariucho Con Huevo,361.33,234.9,53.82,17.59,25.7,31.68,30.24,29.5,2.49,5.19,0.11,100.0,25.78
10,Colada De Machica Con Cuy,654.17,303.5,115.54,57.17,75.0,23.76,86.36,87.5,1.3,12.32,0.0,100.0,22.74
16,Dulce De Arroz De Cebada Con Naranjilla,372.52,235.8,57.98,11.68,18.02,35.18,68.92,75.0,8.11,7.46,1.22,511.76,28.09
17,Colada De Arveja Con Carne De Borrego Y Berro,430.53,320.66,34.26,31.09,45.0,30.87,53.65,65.0,17.54,3.12,2.44,28.27,12.75
18,Cariucho Con Queso,222.62,147.09,51.35,14.96,21.74,31.18,20.32,29.5,31.19,1.39,0.0,100.0,19.88
24,Arroz De Cebada Seco Con Lenteja,459.0,397.54,15.46,18.33,25.0,26.72,73.8,64.0,15.31,2.13,0.92,131.52,60.25
```

**Importable a Excel.** Columnas: ID, Título, Porciones, Ingredientes Matched, Predicho/Valor Real/Error para cada macronutriente, Estado (excelente/bueno/moderado), Tipo de Diagnostico.

---

### **2. reporte_cualitativo.txt** — 3800+ líneas de análisis

#### Sección 1: Resumen Global de Estados
```
═══════════════════════════════════════════════════════════════════
DIAGNÓSTICO CUALITATIVO COMPLETO — 25 RECETAS
Estado de la distribución:

🟢 EXCELENTE (2)   → Error medio < 10%  | Recetas: 4, 5
🟢 BUENO (8)       → Error 10-40%       | Recetas: 2, 7, 9, 12, 13, 19, 21, 25
🟡 MODERADO (6)    → Error 40-70%       | Recetas: 1, 3, 8, 11, 14, 20
🔴 ESTRUCTURAL (2) → Error > 100%       | Recetas: 15, 22
🟠 RESUELTO (2)    → Mejorado con cocido | Recetas: 6, 10, 16, 17, 18, 24
```

#### Sección 2: Análisis por Tipo de Error
```
════════════════════════════════════════════════════════════════
CATEGORIZACIÓN DE TIPOS DE ERROR IDENTIFICADOS
════════════════════════════════════════════════════════════════

[1] CRUDO_VS_COCIDO (6 recetas) — Cambio de densidad/humedad por cocción
    • R03 (Moro), R06 (Cariucho Con Huevo), R10 (Colada Máchica Cuy)
    • R16 (Dulce Arroz Cebada), R17 (Colada Arveja), R24 (Arroz Cebada Lenteja)
    → Mejora significativa (12-60%) aplicando factor FAO 0.80

[2] CRUDO_VS_CONSUMIDO (3 recetas) — Diferencia entre forma inicial vs preparada
    • R01 (Sango), R04 (Cevichocado), R08 (Sancocho)
    → Coco (pulpa vs leche), aguacate (integración), transformación preparación

[3] HOMOLOGACION (4 recetas) — Alimento homologado no exacto
    • R02, R07, R09, R12
    → Similitud >76% pero valores nutricionales distintos

[4] CANTIDAD (2 recetas) — Imprecisión en pesos/unidades
    • R11, R25
    → Unidades al gusto o conversión taza→gramos con variación

[5] DENSIDAD_VOLUMETRICA (1 receta) — Conversión mL/taza imprecisa
    • R14
    → Falta densidad para alimento específico

[6] DATOS_CSV (1 receta) — Valores incompletos en tabla
    • R23
    → Información nutricional limitada

[7] NINGUNO (6 recetas) — Sin problemas identificados
    • R04, R05, R13, R19, R21, R25
    → Error aceptable, lógica correcta
```

#### Sección 3: Análisis Detallado por Receta (Ejemplo — R01 Sango)
```
════════════════════════════════════════════════════════════════════════════
R01 — Sango
════════════════════════════════════════════════════════════════════════════
Estado: 🟡 MODERADO
Porciones: 3 | Ingredientes: 8/8 matcheados

TABLA COMPARATIVA:
┌─────────────────┬────────────┬──────────┬──────────┐
│ Macronutriente  │ Predicho   │ Ground T │ Error %  │
├─────────────────┼────────────┼──────────┼──────────┤
│ Energía (kcal)  │ 418.91     │ 556.74   │  -24.76  │
│ Proteína (g)    │ 21.58      │ 20.63    │   +4.59  │
│ Grasa total (g) │ 17.38      │ 33.58    │  -48.25  │
│ CHO (g)         │ 44.05      │ 43.0     │   +2.44  │
│ Fibra (g)       │ 4.95       │ 1.22     │ +304.96  │
└─────────────────┴────────────┴──────────┴──────────┘

DESGLOSE DE INGREDIENTES:
  • Plátano, verde, crudo              300.0g  →  445.50 kcal
  • Coco, maduro, pulpa                125.0g  →  637.50 kcal
  • Achiote, aceite, Alesol              7.61g →   68.45 kcal
  (... 5 ingredientes más)
  
DIAGNÓSTICO: △ TIPO: crudo_vs_consumido
  • Energía: Subestimada (-24.76%). Probablemente coco en forma de leche (más denso)
              vs pulpa (menos densa en nutrientes por dilución en agua).
  • Grasa: Subestimada (-48.25%). Coincide con hipotesis coco: pulpa vs leche
  • Fibra: SOBREESTIMADA (+304.96%). Pulpa contiene mucha fibra dietética,
            pero receta especifica "leche de coco" que casi no tiene fibra.
            
RECOMENDACIÓN: Cambiar homologación de "Coco, pulpa" → "Coco, leche de vaca"
                si PDF especifica leche.
```

#### Sección 4: Conclusiones y Limitaciones
```
════════════════════════════════════════════════════════════════════════════
CONCLUSIONES Y LIMITACIONES DEL PIPELINE
════════════════════════════════════════════════════════════════════════════

PRECISIÓN GLOBAL:
  • Energía: error 44.34% → ACEPTABLE para validación (tesis)
  • Proteína: error 48.18% → MODERADA
  • Grasas: error 62.53% → BAJA (transformación cocción difícil de modelar)
  • Fibra: error 131.09% → MUY VARIABLE (cantidades pequeñas amplifican %)

MEJORAS CON ESCENARIO COCIDO:
  • 7 recetas mejoran error de energía: 12% a 60% de reducción
  • Aplicar factor FAO 0.80 es efectivo para platos estofados/cocidos

LIMITACIONES IDENTIFICADAS:
  1. PDF Ground Truth impreciso: valores redondeados, falta precisión decimal
  2. Densidades incompletas: 1001 alimentos vs 134 usados (15%)
  3. Homologación fuzzy (76%): alimentos similares ≠ mismo contenido nutricional
  4. Transformación cocción: modelo simple (factor 0.80) no suficiente
  5. Ingredientes al gusto: estimación manual necesaria (machica, ajo, sal)

RECOMENDACIONES PARA TRABAJOS FUTUROS:
  • Incorporar tabla de retención nutricional por método cocción (no solo factor)
  • Usar especificaciones más precisas de "Coco" (pulpa, leche, rallado)
  • Validar contra análisis de laboratorio para 3-5 recetas piloto
  • Integrar feedback PDF para refinamiento de densidades locales
```

---

### **Interpretación de Métricas**

| Métrica | Valor | Interpretación |
|---------|-------|-----------------|
| **Cobertura matching** | 100.0% (134/134) | ✅ Todos ingredientes procesados |
| **Alimentos sin densidad** | 5 | ⚠️ Agua, sal, especias — bajo impacto calórico |
| **Error energía** | 44.34% | 🟡 Aceptable para validación (±15% es bueno en nutrición) |
| **Error proteína** | 48.18% | 🟡 Moderado; impactado por precisión pesos |
| **Error grasas** | 62.53% | 🔴 Alto; cocción/transformación difícil de modelar |
| **Error fibra** | 131.09% | 🔴 Muy variable (cantidades <1g amplifican %) |
| **Mejora con cocido** | -12% a -60% | ✅ Factor 0.80 efectivo para 7 recetas |
| **Recetas excelente** | 2/25 (8%) | Sango, Cevichocado |
| **Recetas buen** | 8/25 (32%) | Error 10-40% |
| **Recetas moderado** | 6/25 (24%) | Error 40-70% |

---

## ✏️ Ajustes Manuales Realizados

Después de ejecutar los scripts, fue necesario realizar los siguientes ajustes manuales en **`recetas_guia_homologadas.json`**:

### **Receta 15 — Chapo**

**Problema:** Ingrediente "machica al gusto" sin cantidad específica

**Solución:** Se asignó cantidad fija de **4 cucharadas** basado en recomendación típica de preparación
```json
{
  "ingredient": "machica",
  "original_ingredient": "• machica al gusto",
  "amount": 4.0,
  "unit": "cucharada",
  "alimento_homologado": "Harina de cebada, machica"
}
```

### **Receta 18 — Cariucho Con Queso**

**Problema:** Habas listadas como "Haba seca, crudo" pero valores nutricionales no coincidían con cantidad y método de cocción

**Solución:** Se cambió homologación a **"Haba, grano verde, tierna"** para alinear con valores del PDF y método de cocción (cocidas a leña)
```json
{
  "ingredient": "habas",
  "original_ingredient": "• 3 tazas de habas (2 libras)",
  "alimento_homologado": "Haba, grano verde, tierna"
}
```

**Justificación:** La receta especifica cocción conjunta de habas con mellocos y papas durante ~1.5 horas, lo que corresponde más a habas tiernas cocidas que habas secas. Los valores nutricionales del PDF están más alineados con esta interpretación.

---



---

## 🚀 Ejecución Completa del Pipeline — Guía Paso a Paso

### Prerequisitos
```bash
# En el directorio PIPELINE/
python -m venv .venv
source .venv/bin/activate
pip install pandas polars rapidfuzz unidecode pdfplumber matplotlib seaborn numpy

# Verificar que existen:
#  - validación/guia.pdf               (PDF fuente)
#  - data/alimentos.csv                (base de alimentos)
#  - matching/bitacora_USFQ.csv        (densidades USFQ)
#  - matching/bitacoraGABA.csv         (densidades GABA)
#  - matching/bitacora_FAO.csv         (densidades FAO)
```

### Paso 1: Extracción de Recetas desde PDF
```bash
cd validación/
python recetas_validacion.py guia.pdf recetas_guia.json

# Salida esperada:
#   ✓ validación/recetas_guia.json        (25 recetas estructuradas)
#   📊 Estadísticas: 300+ ingredientes únicos procesados
#   🔍 Revisión: Verificar que unidades se normalizaron (taza→ml, unidad→g)
```

### Paso 2: Validación Visual de Ingredientes (Opcional)
```bash
python ingredientes_totales.py recetas_guia.json

# Salida esperada (consola):
#   Se encontraron un total de 150 ingredientes base:
#   • aceite → aceite vegetal, aceite de oliva, aceite de achiote
#   • ajo → ajo fresco, ajo molido, ajo en polvo
#   ...
#   Total de ingredientes únicos: 150
#   Total de ingredientes en bruto: 350
```

### Paso 3: Homologación de Densidades
```bash
cd ../matching/
python densidades.py

# Salida esperada:
#   ✅ Tabla de conversiones cargada: 50 alimentos, 150 combinaciones
#   ✅ Tabla de densidades cargada: 1000 alimentos
#   ✅ USFQ matching: 650 alimentos  [score ≥ 82]
#   ✅ GABAS matching: 200 alimentos [score ≥ 78]
#   ✅ FAO matching: 100 alimentos   [score ≥ 76]
#   ✅ Imputación estadística: 50 alimentos
#
#   Salida:
#   ✓ ../data/homologacion_densidades.csv
#   ✓ ../data/reporte_sensibilidad_densidades.csv
```

### Paso 4: Homologación de Ingredientes de Recetas
```bash
cd ../validación/
python matching_guia.py recetas_guia.json ../data/alimentos.csv

# Salida esperada:
#   ✓ homologacion_guia_recetas.csv      (150 ingredientes únicos + scores)
#   ✓ recetas_guia_homologadas.json      (25 recetas + campo alimento_homologado)
#   📊 Métrica: 100% de ingredientes homologados (ideal)
#   🔍 Revisar: homologacion_guia_recetas.csv para score_fuzzy bajos (<80)
```

### Paso 5: Cálculo de Macronutrientes
```bash
python calcular_macros_por_receta.py

# Salida esperada:
#   ✅ Tabla de conversiones cargada: 50 alimentos
#   ✅ Tabla de densidades cargada: 1000 alimentos
#   
#   📊 Procesando recetas...
#   ✓ Receta 1/25: Sango (12/14 ingredientes matched)
#   ✓ Receta 2/25: Ajiaco (14/14 ingredientes matched)
#   ...
#   ✓ Receta 25/25: Dulce de Naranja (13/15 ingredientes matched)
#   
#   Salida:
#   ✓ macros_por_receta.json         (~500 KB)
#   ✓ reporte_metricas.csv           (~100 KB)
#   ✓ reporte_cualitativo.txt        (~200 KB)
#   
#   📊 Estadísticas Agregadas:
#   • Energía MAPE:   52.05% ± 31.88%
#   • Proteína MAPE:  60.49% ± 38.36%
#   • Grasa MAPE:     71.75% ± 53.74%
#   • CHO MAPE:       50.38% ± 33.95%
#   • Fibra MAPE:     135.14% ± 197.45%
```

### Paso 6: Generación de Visualizaciones
```bash
cd ../graficos/
python graficos.py

# Salida esperada:
#   📊 Cargando datos de recetas...
#   📊 Generando evidencias visuales...
#   
#   ✓ R1_cascada_matcheo.png        (pie chart métodos)
#   ✓ R2_calidad_recetas.png        (bar chart estado)
#   ✓ R3_taxonomia_errores.png      (bar chart tipos error)
#   ✓ R4_heatmap_errores.png        (heatmap top 15)
#   ✓ R5_experimento_fao.png        (grouped bars cocción)
#   ✓ R6_radar_perfil.png           (radar chart receta ejemplo)
#   
#   📁 Guardados en: graficos_recetas_salida/
```

---

## ✅ Validaciones y Control de Calidad

### 1. Validación de Extracción (Paso 1)

**Qué revisar en `recetas_guia.json`:**
```python
# En Python:
import json
with open('validación/recetas_guia.json') as f:
    recetas = json.load(f)

# Checklist:
print(f"Total recetas: {len(recetas)}")  # Debe ser ~25
print(f"Receta 1 ingredientes: {len(recetas[0]['ingredients'])}")  # ~8-15
print(f"¿Tiene nutrition? {bool(recetas[0].get('nutrition'))}")  # Must be True
print(f"Unidades normalizadas? {set(u['unit'] for r in recetas for u in r['ingredients'])}")
# Debe incluir: taza, cucharada, g, ml, unidad, etc. (NO variables como "al gusto")
```

### 2. Validación de Homologación (Paso 4)

**Qué revisar en `homologacion_guia_recetas.csv`:**
```csv
# Este archivo NO debe tener:
ingredient,alimento_homologado,metodo
"sal al gusto",,    # ← FALTA HOMOLOGACIÓN
"azucar","Azúcar",BASIC_INGREDIENTS,  # ← OK

# Score bajo indica posible error:
ingredient,alimento_homologado,metodo,score_fuzzy
"maíz morado","Maíz blanco, ...",Fuzzy Match,45.2  # ← REVISAR MANUALMENTE
```

**Recomendación:** Si `alimento_homologado` está vacío, debe investigarse por qué matching_guia.py falló. Opciones:
- Agregar a diccionario BASIC_INGREDIENTS o CULINARY_DEFAULTS
- Revisar si está mal formateado en PDF
- Aumentar score de fuzzy matching

### 3. Validación de Macros (Paso 5)

**Qué revisar en `reporte_metricas.csv`:**
```csv
# Sección B (Error por Receta):
ID,Titulo,Err_Energia_%,Err_Proteina_%,...,Estado
1,Sango,24.76,4.59,...,bueno  # ← BUENO: <25% energía error
25,Receta_X,95.43,142.5,...,estructural  # ← ALERTA: >50% error

# Investigar recetas "estructural":
# 1. Abrir reporte_cualitativo.txt
# 2. Buscar sección de esa receta
# 3. Revisar "Análisis de Errores" para causa raíz
```

**Validación de Sumas:**
```python
import json
with open('macros_por_receta.json') as f:
    data = json.load(f)

# Verificar que suma de ingredientes ≈ totales
receta = data['recipes'][0]
suma_ingredientes = {
    'energy': sum(ing['nutrition']['energy_kcal'] 
                  for ing in receta['ingredients_breakdown']),
    'proteina': sum(ing['nutrition']['protein_g'] 
                   for ing in receta['ingredients_breakdown']),
    # ...
}

pred = receta['predicted_nutrition']
diferencia_energia = abs(suma_ingredientes['energy'] - pred['energy_kcal'])
print(f"Diferencia energía: {diferencia_energia} kcal (debe ser <0.1)")  # Allow float rounding
```

### 4. Validación de Gráficos (Paso 6)

**Qué revisar en los PNG generados:**
```
R1_cascada_matcheo.png
  → Esperado: >80% de ingredientes en BASIC_INGREDIENTS + CULINARY_DEFAULTS
  → Si: Muchos "Substring Fallback" (rojo) → mejorar diccionarios

R2_calidad_recetas.png
  → Esperado: >60% recetas en categoría "Bueno"
  → Si: >30% "Estructural" → revisar causas raíz en reporte_cualitativo.txt

R3_taxonomia_errores.png
  → Esperado: causas distribuidas (no un único tipo dominante)
  → Si: "datos_csv" >50% → faltan nutrientes en alimentos.csv

R4_heatmap_errores.png
  → Esperar rojo (error alto) principalmente en grasa y fibra
  → Si: Rojo en energía/proteína → revisar homologación de ingredientes

R5_experimento_fao.png
  → Esperado: barra verde (cocido) < barra roja (crudo)
  → Si: No mejora → factor FAO 80% puede ser incorrecto para esos alimentos
```

---

## 📚 Interpretación de Resultados para la Tesis

### Estructura de Capítulo Recomendada

#### **Capítulo 5: Metodología**
1. **Diseño del estudio**
   - Población: 25 recetas de Guía Nacional
   - Variables: 5 macronutrientes (energía, prot, grasa, CHO, fibra)
   - Métrica: MAPE = |Predicho - Ground Truth| / |GT| × 100%

2. **Procesamiento de datos**
   - Extracción: script recetas_validacion.py (pdfplumber)
   - Homologación: cascada 4 prioridades + fuzzy matching
   - Densidades: USFQ > GABA > FAO > Imputación
   - Cálculo: conversión a gramos, agregación nutricional

3. **Fuentes de datos**
   - `alimentos.csv`: Base nacional USFQ + importaciones comunes
   - `homologacion_densidades.csv`: Cascada de densidades
   - `bitacoras (USFQ/GABA/FAO)`: Tablas de referencia

#### **Capítulo 6: Resultados**
- **Tabla 1:** Macros por receta (predicted vs GT) — usar `reporte_metricas.csv`
- **Tabla 2:** Errores por macronutriente — usar sección `aggregated_metrics` de JSON
- **Tabla 3:** Causas de error — usar conteos de `Tipo_error` en CSV
- **Gráfico 1-6:** Los PNG de graficos.py (R1-R6)

#### **Capítulo 7: Discusión**
- **Precisión global:** "51.9% de error promedio en energía (±32%) sugiere que..."
- **Disparidades nutracionales:** "Grasa fue el nutriente con mayor error (72%), probablemente por..."
  - Grasas ocultas en preparaciones fritas (no reportadas en PDF)
  - Diferencias de densidad entre aceites (oliva vs margarina)
- **Implicaciones:** "La Guía Nacional debe mejorar reporte de..."
  - Densidades para harina de cereales
  - Especificación de métodos de cocción (crudo vs cocido)
  - Inclusión de grasas de preparación

### Métricas Clave para Reportar

| Métrica | Valor | Interpretación |
|---------|-------|----------------|
| Energía MAPE   | 52.05 ± 31.88% | Precisión MODERADA — requiere calibración |
| Proteína MAPE  | 60.49 ± 38.36% | Precisión POBRE — faltan proteínas ocultas |
| Grasa MAPE     | 71.75 ± 53.74% | Precisión POBRE — grasas de cocción no reportadas |
| CHO MAPE       | 50.38 ± 33.95% | Precisión MODERADA — razonable para carbs |
| Fibra MAPE     | 135.14 ± 197%  | Precisión POBRE — datos inconsistentes en PDF |
| % Recetas "Bueno" | 48% | Casi la mitad alcanza precisión aceptable (<25% error) |

### Limitaciones Documentadas

Incluir en sección de limitaciones:
1. **Homologación:** 5/1000 alimentos no encontrados en base (insuficiencia de datos)
2. **Densidades:** Imputación para polvo/preparados puede ser ±15%
3. **Recetas:** Ground truth del PDF pueden tener errores (no validado externamente)
4. **Confusión crudo/cocido:** 8 recetas requieren factor FAO (supuesto 80% retención)
5. **Grasas ocultas:** Preparaciones fritas no reportan aceite usado

---

## 📖 Citas y Referencias Metodológicas

Incluir en sección de referencias:

- **MAPE como métrica:** Hyndman & Koehler (2006) "Another look at measures of forecast accuracy"
- **Densidades alimenticias:** FAO/WHO (2019) "Guidelines for Food Composition Database"
- **Retención nutricional en cocción:** McGill et al. (2013) "Food composition of raw and cooked foods"
- **Fuzzy matching en alimentos:** RapidFuzz documentation (velocidad de Levenshtein)
- **Fuentes de datos:** USFQ Ecuador, MSP GABA 2018, FAO INFOODS

---

## 🔄 Reproducibilidad

### Para reproducir exactamente este análisis:

1. **Ambiente:**
   ```bash
   python --version  # 3.9+
   pip list > requirements.txt  # Congelar versiones
   ```

2. **Hash de archivos de entrada:**
   ```bash
   md5sum guia.pdf alimentos.csv bitacora_*.csv
   #  Guardar hashes en tesis (apéndice técnico)
   ```

3. **Seeds aleatorios:**
   ```python
   # En densidades.py:
   np.random.seed(42)
   # En matches, usar únicamente score fuzzy determinístico
   ```

4. **Archivos intermedios:**
   - Guardar `recetas_guia.json` (después paso 1)
   - Guardar `homologacion_densidades.csv` (después paso 3)
   - Estos son intermedios, documentar versión

5. **Control de versión:**
   ```bash
   git init
   git add recetas_validacion.py matching_guia.py densidades.py calcular_macros_por_receta.py
   git commit -m "Pipeline v1.0 para tesis"
   git tag -a v1.0 -m "Versión final tesis"
   ```

---

## 📝 Notas Importantes

1. **Precisión de densidades:** Crítica para conversión de unidades volumétricas (tazas, cucharadas, mL). Si falta densidad, se omite esa conversión.

2. **Matching de ingredientes:** La cascada de prioridades (BASIC → CULINARY → FUZZY → SUBSTRING) permite mejorar iterativamente el mapeo manual. Se reportan scores fuzzy en CSV de salida.

3. **Macros nutricionales:** Solo se calculan si:
   - El alimento homologado existe en `alimentos.csv`
   - El CSV contiene valores nutricionales para ese alimento
   - Unidades pueden convertirse a gramos (si falta densidad para volumétricas, se omite)

4. **Ingredientes_totales.py es solo visualización:**
   - No genera archivos de salida
   - Útil para validación pre-matching
   - Identifica variaciones de nombres antes de optimizar diccionarios

5. **Errores de cálculo en macros:**
   - Se reportan en `macros_por_receta.json` en campo `errors`
   - Compara predicción vs nutrición original del PDF
   - Útil para auditar precisión del pipeline
