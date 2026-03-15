# densidades.py — Asignación de Densidades a Alimentos

**Versión:** v3  
**Propósito:** Asignar densidades (g/mL) a todos los alimentos del catálogo utilizando una cascada de 4 niveles de homologación contra bitácoras de referencia (USFQ, GABAS, FAO).

---

## 📊 Flujo General de Datos

```
┌──────────────────────────────────────────────────────────────────┐
│  ENTRADA: Alimentos a los que asignar densidades                 │
├──────────────────────────────────────────────────────────────────┤
│  • alimentos.csv (en datos/)                                     │
│  • Bitácoras de referencia:                                      │
│    - bitacora_USFQ.csv (bitácora nacional ecuatoriana)           │
│    - bitacoraGABA.csv (MSP Ecuador 2018, convierte kg a gramos)  │
│    - bitacora_FAO.csv (referencia internacional)                 │
└────────────────────┬─────────────────────────────────────────────┘
                     │
        ┌────────────┼────────────┐
        │            │            │
        ↓            ↓            ↓
    NIVEL 1      NIVEL 2      NIVEL 3
    (USFQ)       (GABAS)      (FAO)
        │            │            │
        └────────────┼────────────┘
                     │
                     ↓
            ┌────────────────────┐
            │   NIVEL 4:         │
            │   IMPUTACIÓN FINA  │
            │   (promedios por   │
            │    subcategoría)   │
            └────────────┬───────┘
                         │
                         ↓
        ┌────────────────────────────────┐
        │  SALIDA: Densidades Asignadas  │
        ├────────────────────────────────┤
        │ • homologacion_densidades.csv  │
        │ • reporte_sensibilidad.csv     │
        └────────────────────────────────┘
```

---

## 🎯 Cascada de 4 Niveles

### **NIVEL 1 — USFQ (Bitácora Nacional Ecuatoriana)**

**Fuente:** `bitacora_USFQ.csv`  
**Prioridad:** Máxima (referencias nacionales)  
**Métodos de Match:**

1. **Match Español (USFQ-ES)** — umbral: 78
   - Limpia texto: minúsculas, tildes, especificadores de marcas
   - Línea fuzzy exacto sobre catálogo limpio
   - Ejemplo: "harina de maíz cruda" ↔ "Harina de maíz, cruda"

2. **Match Inglés (USFQ-EN)** — umbral: 82
   - Si no hay match en español, busca en nombre_en (inglés)
   - Ejemplo: "corn flour, raw" ↔ "Corn flour, raw"

**Tratamiento especial:**
- **EXCEPCIONES_FORZADAS:** 7 alimentos que aparecen en USFQ pero se fuerzan a imputación:
  ```
  "harina de amaranto camari"
  "harina de arveja seca"
  "semillas de sambo enteras camari"
  "semillas de ajonjoli enteras secas"
  "mantequilla de mani con sal"
  "huevo de codorniz entero fresco crudo"
  "huevo de gallina entero crudo"
  ```

---

### **NIVEL 2 — GABAS (MSP Ecuador 2018)**

**Fuente:** `bitacoraGABA.csv`  
**Propósito:** Alimentos que USFQ no cubre, pero que tienen medidas de cocina estándar.  
**Prioridad:** Solo si no hay match en NIVEL 1

**Proceso:**
1. Parsea volumen de medida (taza=240mL, cucharada=15mL, vaso=250mL, etc.)
2. Calcula densidad: `densidad_g_ml = peso_g / volumen_ml`
3. Fuzzy match con umbral 78

**Ejemplo:**
```
Nombre: "Arroz blanco, cocido"
Medida: "1 taza"
Peso: 155 g
Volumen: 240 mL
→ Densidad = 155 / 240 = 0.646 g/mL
```

---

### **NIVEL 3 — FAO (Referencia Internacional)**

**Fuente:** `bitacora_FAO.csv`  
**Propósito:** Cobertura global para alimentos no encontrados en Ecuador.  
**Prioridad:** Solo si Niveles 1 y 2 fracasan

**Características:**
- Match en inglés con umbral 76
- Útil para alimentos internacionales (ingredientes importados, etc.)

---

### **NIVEL 4 — Imputación Fina (Por Subcategoría)**

**Propósito:** Asignar densidades a alimentos sin match usando promedios estadísticos.  
**Prioridad:** Último recurso

**Estrategia:** 
Calcula el promedio de densidades **dentro de cada subcategoría USFQ + subtipo**, luego asigna ese promedio a alimentos sin match.

**Subtipos Detectados (24 categorías/subtipos en ejecución real):**

| Categoría Base | Subtipos Aplicados | Promedios Observados |
|-----------|----------|------------|
| **Cereales** | granos y harinas · panes y preparados · tubérculos · plátanos | 0.766, 0.406, 0.629, 0.908 g/mL |
| **Frutas** | frescas · procesadas · deshidratadas | 0.668, 0.855, 1.059 g/mL |
| **Azúcares** | azúcares y panelas · chocolates en polvo · confitería · helados · mieles y mermeladas · edulcorantes | 1.088, 0.474, 0.789, 0.579, 1.078, — |
| **Lácteos** | fluidos · cremas · polvo · quesos · yogures | 1.019, 0.995, 0.487, 1.472, 1.064 g/mL |
| **Otras Categorías** | Carnes y embutidos, Vegetales, Leguminosas, Grasas, Pescados, Snacks, Alimentos en 100 ml | 0.943, 0.694, 0.897, 0.810, 0.926, 0.615, 0.994 g/mL |

**Ejemplo de imputación real:**
- Alimento: "Harina de cebada"
- Detectado como: Categoría "Cereales", Subtipo "granos y harinas"
- Promedio de alimentos matcheados (USFQ/GABAS/FAO) en ese subtipo: **0.7664 g/mL**
- Resultado: Se asigna 0.7664 g/mL como densidad (flagged como "Imputado-Cereales - granos y harinas")
- IC95: [0.706, 0.825] (15.5% incertidumbre)

---

## 🔧 Configuración de Thresholds

```python
SCORE_USFQ_ES = 78    # Fuzzy match español
SCORE_USFQ_EN = 82    # Fuzzy match inglés (más estricto)
SCORE_GABAS   = 78    # Medidas de cocina  
SCORE_FAO     = 76    # Internacional (más flexible)
```

### Conversión de Volúmenes (GABAS)
```python
VOLUMENES_ML = {
    "vaso de 7 onzas": 207.0,
    "taza"           : 240.0,
    "cucharada"      : 15.0,
    "cucharadita"    : 5.0,
}
```

---

## � Resultados Observados en Ejecución

**Distribución de Matches por Nivel:**
- **NIVEL 1 (USFQ):** 335 alimentos (292 ES + 43 EN)
- **NIVEL 2 (GABAS):** 95 alimentos
- **NIVEL 3 (FAO):** 82 alimentos  
- **NIVEL 4 (Imputación):** 490 alimentos
  - Distribuidos en 24 subcategorías/subtipos
  - Mayor imputación en: Snacks (79.2%), Bebidas (80%), Pescados (63.6%), Cereales tubérculos (41.7%)
  - Menor imputación en: Chocolates (0%), Helados (0%), Cremas (0%)

**Calidad de Scores (Fuzzy Matching):**
- USFQ-ES (n=290): media=93.9%, min=78.1%
- USFQ-EN (n=43): media=91.7%, min=82.1%
- GABAS-ES (n=95): media=99.7%, min=78.6%
- FAO-EN (n=82): media=89.4%, min=76.1%

**Niveles de Riesgo (por incertidumbre IC95):**
- 🟢 Bajo (<20% incertidumbre): Grasas, Carnes, Pescados, Vegetales, Lácteos fluidos, Helados
- 🟡 Moderado (20-35%): Cereales granos/harinas, panes, Frutas, Leguminosas, Lácteos quesos
- 🔴 Alto (>35%): Snacks (56.2%), Frutas deshidratadas (39.8%), Azúcares varios (30-62%)
- — Sin datos: Azúcares edulcorantes, Lácteos yogures (<2 alimentos matcheados)

---

## �📋 Funciones Principales

### **Limpieza de Textos**
- `limpiar_texto()` — Minúsculas, sin acentos, espacios normalizados
- `limpiar_marcas()` — Elimina nombres de marcas, especificadores de tipo (original, light, etc.)

### **Subtipificación**
- `subtipo_cereal(nombre)` — Clasifica: grano/harina, pan, tubérculo, plátano
- `subtipo_fruta(nombre)` — Clasifica: fresca, procesada, deshidratada
- `subtipo_azucar(nombre)` — Clasifica: helado, chocolate en polvo, miel, panela, edulcorante, confitería
- `subtipo_lacteo(nombre)` — Clasifica: fluido, crema, polvo, queso, yogur

### **Matching Fuzzy**
- `score_compuesto(q, c)` — Combina fuzzy string match con análisis de estado de cocción
- `_veto_semantico(al_clean, cand_clean, score)` — Previene falsos positivos eliminando stopwords sin significado
- `buscar_mejor_match()` — Busca el mejor candidato sobre un catálogo

---

## 📊 Tablas de Entrada

### **alimentos.csv** (1002 filas)
```
alimento | nombre_en_ingles | categoria | subcategoria | ...
```
Catálogo principal de alimentos a los que se asignará densidad.

### **bitacora_USFQ.csv** (716 filas)
```
nombre_es | nombre_en | densidad_g_ml | subcategoria_es | ...
```
Bitácora ecuatoriana con densidades ya medidas. Principal fuente de referencias nacionales.

### **bitacoraGABA.csv** (257 filas, 120 con densidad calculable)
```
nombre | medida_comun | peso_g | ...
→ Calcula: densidad = peso_g / volumen_ml
```
MSP Ecuador 2018. Se usan solo 120 registros que tienen volumen y peso válidos para calcular densidad.

### **bitacora_FAO.csv** (624 filas)
```
food_name | density_g_ml | ...
```
Base de datos internacional (FAO) como referencia global.

---

## 📈 Tablas de Salida

### **1. homologacion_densidades.csv**
Una fila por alimento con:

| Columna | Tipo | Descripción |
|---------|------|-------------|
| `alimento` | string | Nombre del alimento |
| `nombre_en_ingles` | string | Nombre en inglés |
| `categoria` | string | Categoría principal |
| `subcategoria` | string | Subcategoría |
| `categoria_analisis` | string | Categoría con subtipos (para análisis sensibilidad) |
| `densidad_final_g_ml` | float | **Densidad asignada** |
| `nombre_homologado` | string | Nombre del alimento referencia que matcheó |
| `score_match` | float | Score de similitud fuzzy (0-100) |
| `fuente` | string | "USFQ", "GABAS", "FAO", "Imputado", "Sin Match" |
| `metodo` | string | "USFQ-ES", "USFQ-EN", "GABAS-ES", "FAO-EN", "Imputado", "Sin Match" |
| `ic95_bajo` | float | **Intervalo de confianza 95% (inferior)** |
| `ic95_alto` | float | **Intervalo de confianza 95% (superior)** |
| `mae_loo` | float | Error absoluto medio (Leave-One-Out) |
| `n_matcheados_categoria` | int | Cantidad de alimentos matcheados en la categoría |

**Estadísticas de cobertura:**
```
Total           : 1000
Asignados       : 1000 (100.0%)
Sin resolver    : 0

  USFQ-ES  :  290
  USFQ-EN  :   43
  GABAS-ES :   95
  FAO-EN   :   82
  Imputado :  490
```

### **2. reporte_sensibilidad_densidades.csv**
Tabla agregada por categoría/subtipo con estadísticas:

| Columna | Tipo | Descripción |
|---------|------|-------------|
| `categoria` | string | Categoría con subtipos (ej: "Cereales - granos y harinas") |
| `n_total` | int | Total de alimentos en la categoría |
| `n_matcheados` | int | Cantidad que tiene match (USFQ, GABAS, FAO) |
| `n_imputados` | int | Cantidad a las que se imputó densidad |
| `pct_imputados` | float | Porcentaje de alimentos imputados (%) |
| `d_media_matcheados` | float | **Promedio de densidades matcheadas** |
| `d_std_matcheados` | float | Desviación estándar (solo matcheados) |
| `d_min_matcheados` | float | Mínimo observado (solo matcheados) |
| `d_max_matcheados` | float | Máximo observado (solo matcheados) |
| `ic95_bajo` | float | **IC 95% inferior** (bootstrap 2000 iteraciones) |
| `ic95_alto` | float | **IC 95% superior** |
| `ic95_ancho` | float | Ancho del intervalo (ic95_alto - ic95_bajo) |
| `incertidumbre_pct` | float | **Incertidumbre relativa** (% del promedio) |
| `mae_loo` | float | Error absoluto medio (Leave-One-Out cross-validation) |
| `err_vol_max_pct` | float | Error máximo de volumen (%) derivado del MAE |
| `nivel_riesgo` | string | Clasificación: "Bajo" (<15%), "Moderado" (15-35%), "Alto" (>35%) |

**Ejemplo:**
```
categoria,n_total,n_matcheados,n_imputados,pct_imputados,d_media_matcheados,d_std_matcheados,ic95_bajo,ic95_alto,ic95_ancho,incertidumbre_pct,mae_loo,nivel_riesgo
Cereales - granos y harinas,58,44,14,24.1,0.7664,0.0825,0.706,0.825,0.119,15.5,0.0458,Moderado
Cereales - panes y preparados,85,55,30,35.3,0.4064,0.0721,0.357,0.459,0.102,25.1,0.0395,Moderado
Frutas - frescas,62,27,35,56.5,0.6678,0.0512,0.584,0.765,0.181,27.1,0.0368,Moderado
Lácteos - fluidos,13,3,10,76.9,1.0193,0.0126,1.000,1.030,0.030,2.9,0.0089,Bajo
```

---

## 🔍 Veto Semántico Inteligente

**Problema:** Falsos positivos por palabras comunes.  
**Solución:** Si dos alimentos tienen score alto (>90) pero solo difieren en stopwords, se rechaza el match.

**Stopwords excluidos:**
```
"de", "del", "con", "sin", "crudo", "cocido", "fresco", "pelado", 
"molido", "asado", "natural", "polvo", "sal", "grasa", ...
```

**Ejemplo:**
- Query: "Harina de maíz" (limpio: "harina maiz")
- Candidato: "Harina de maíz, cruda" (limpio: "harina maiz cruda")
- Score: 98 (muy alto)
- ¿Se aceptan diferencia solo en stopwords? → No, se busca otro match es mejor

---

## 📊 Bootstrap para Intervalos de Confianza (IC95)

**Proceso:**
1. Para cada categoría_analisis, recolecta densidades de alimentos matcheados
2. Remuestreo bootstrap: 2000 iteraciones
3. En cada iteración: calcula media de muestra replicada
4. IC95: percentiles 2.5 y 97.5 de la distribución bootstrap

**Interpretación:**
- `ic95_bajo` = 0.59 g/mL
- `ic95_alto` = 0.66 g/mL
- Con 95% de confianza, la densidad media de harinas está entre 0.59-0.66 g/mL

---

## 🎨 Casos Especiales

### Snacks — Subdivisión Forzada (v3-FIX-3)
La categoría "Snacks" es muy heterogénea. Se reclasifica según:

```python
_SNACK_BEBIDA_KW  = ["bebida","limonada","suntea","jugo polvo"]  → "Alimentos_bebidas"
_SNACK_CHICHARRON = "chicharr"                                    → "Snacks_frituras"
_SNACK_SALSA_KW   = ["salsa","guacamole","aderezo"]              → "Snacks_salsas"
```

---

## 📈 Historial de Mejoras

| Versión | Fix | Cambio |
|---------|-----|--------|
| v1 | - | Primera versión |
| v2 | FIX-1 | SCORE_USFQ_EN: 73→82 |
| v2 | FIX-2 | Veto semántico inteligente |
| v2 | FIX-3 | Eliminación de duplicados |
| v3 | FIX-1 | EXCEPCIONES_FORZADAS: 7 alimentos |
| v3 | FIX-2 | SCORE_FAO: 73→76 |
| v3 | FIX-3 | Reclasificación Snacks |
| v3 | FIX-4 | Subtipos para imputación fina |

---

## 🚀 Ejecución

```bash
# Desde el directorio PIPELINE/
cd PIPELINE/
python matching/densidades.py

# Los archivos de salida se guardan en:
# - data/homologacion_densidades.csv
# - data/reporte_sensibilidad_densidades.csv
```

**Requisitos previos:**
- Python 3.8+
- `pandas`, `numpy`, `rapidfuzz`, `unidecode`

---

## ⚠️ Limitaciones y Notas

1. **Densidades variables:** Algunos alimentos varían según estado (crudo vs cocido). El match intenta capturarlo, pero la imputación usa promedios.

2. **La precisión es crítica:** Una mala densidad afecta directamente conversiones de volumen a peso (ejemplo: tazas → gramos).

3. **Bootstrap 2000:** Es configurab pero consume RAM. Para datasets muy grandes, reducir a 1000.

4. **Sin especificación en match:** Si el alimento existe en múltiples formas (ej: "arroz blanco" vs "arroz blanco, cocido"), el fuzzy puede mapear a la forma menos apropiada. Mejora futura: incluir estado de cocción explícito en el veto semántico.

---

## 📞 Contacto / Mejoras Futuras

- [ ] Implementar búsqueda con **state-aware fuzzy** (cocción explícita)
- [ ] Integrar densidades medidas en laboratorio (USFQ/GABA propias)
- [ ] GUI interactiva para revisar matches dudosos
- [ ] Cross-validation vs densidades literarias (referencia externa)
