# 📋 Explicación: Generación de `match_completo.csv`

## Visión General

El script **`scriptV2.py`** realiza un proceso de **homologación automática de alimentos** con sus **densidades nutricionales**. Su objetivo es:

1. Tomar una lista de alimentos de un archivo Excel
2. Intentar encontrar la densidad (g/ml) de cada alimento usando múltiples estrategias
3. Guardar los resultados en varios archivos CSV clasificados por confiabilidad

---

## 🔄 Flujo del Proceso

```
┌─────────────────────────────────────────────────────────────────┐
│ 1. CARGAR DATOS                                                 │
│    • alimentos.xlsx → Lista de alimentos                        │
│    • bitacora_densidades.json → Densidades de referencia        │
│    • DENSIDADES_ESTANDAR (dict) → Densidades teóricas estándar  │
└─────────────────────────────────────┬───────────────────────────┘
                                      ↓
┌─────────────────────────────────────────────────────────────────┐
│ 2. PARA CADA ALIMENTO:                                          │
│                                                                 │
│   ¿Es producto procesado?                                       │
│   (contiene palabras clave: cereal, pan, galleta, etc.)        │
│                                                                 │
│   ✓ SÍ → Buscar en BITÁCORA usando fuzzy matching              │
│         • Si score ≥ 82% → CONFIRMADO                          │
│         • Si 62% ≤ score < 82% → REVISAR                       │
│         • Si score < 62% → continuar                           │
│                                                                 │
│   ✗ NO (o sin match en bitácora) →                             │
│      Buscar en DENSIDADES_ESTANDAR                             │
│      • Si encuentra → ESTANDAR (score = 100%)                  │
│      • Si no encuentra → SIN_MATCH                             │
│                                                                 │
│   Ultimátum: Último intento fuzzy con umbral bajo (60%)        │
│   • Si encuentra → REVISAR                                     │
│   • Si no encuentra → SIN_MATCH                                │
└─────────────────────────────────────┬───────────────────────────┘
                                      ↓
┌─────────────────────────────────────────────────────────────────┐
│ 3. GUARDAR RESULTADO EN CSV                                     │
│    Columnas: estado | fuente_densidad | id_alimento |          │
│             nombre_alimento | codigo_bitacora |                │
│             nombre_bitacora | score | densidad_g_ml            │
│                                                                 │
│    Estados posibles: CONFIRMADO, ESTANDAR, REVISAR, SIN_MATCH  │
└─────────────────────────────────────────────────────────────────┘
```

---

## 📚 Datos de Entrada

### 1. **alimentos.xlsx**
- Contiene lista de alimentos a homologar
- Columnas: `id`, `Alimento`, etc.

### 2. **bitacora_densidades.json**
```json
[
  {
    "codigo": "C001",
    "nombre_es": "Arroz blanco",
    "densidad_g_ml": 0.85,
    ...
  },
  ...
]
```
- Base de datos de referencia con densidades de alimentos conocidos

### 3. **DENSIDADES_ESTANDAR (diccionario interno)**
Contiene ~380 valores de densidad para alimentos frescos y procesados:
```python
{
    "arroz": 0.85,
    "yogurt": 1.05,
    "aguacate": 0.53,
    ...
}
```

---

## 🎯 Estados de Resultado

Para cada alimento se asigna un **estado** que refleja la confiabilidad del match:

### **CONFIRMADO** (Confianza muy alta ✅)
- Score ≥ 82% en comparación fuzzy con bitácora
- El nombre del alimento coincide significativamente con la bitácora
- **Ejemplo:** "Cereal Amaranto Nutrial" → "Cereal Amaranto natural" (score: 67.6%)
- **Acción:** ✓ Usar automáticamente

### **ESTANDAR** (Confianza alta ✅)
- Match encontrado en el diccionario estándar de densidades
- Score = 100% (precisión total)
- Basado en valores académicos/de referencia
- **Ejemplo:** "Arroz blanco" → densidad estándar = 0.85 g/ml
- **Acción:** ✓ Usar automáticamente

### **REVISAR** (Confianza media ⚠️)
- Score entre 62% y 82% en la bitácora
- El match es parcial pero podría ser válido
- **Ejemplo:** "Pan blanco" vs "Pan integral" (score: 73.2%)
- **Acción:** ⚠️ Revisar manualmente antes de usar

### **SIN_MATCH** (Sin coincidencia ❌)
- No se encontró match ni en bitácora ni en estándar
- Score < 60% o no hay información disponible
- **Ejemplo:** "Pizza horneada" (alimento muy específico)
- **Acción:** ❌ Requiere búsqueda manual o imputación

---

## 🔍 Algoritmo de Búsqueda

### **Estrategia 1: Detección de Productos Procesados**
```python
def es_producto_procesado(nombre):
    palabras_clave = {"cereal", "galleta", "pan", "pasta", ...}
    return any(palabra in nombre.lower() for palabra in palabras_clave)
```
- Si es procesado → prioriza búsqueda en BITÁCORA
- Si es fresco → intenta DENSIDADES_ESTANDAR primero

### **Estrategia 2: Fuzzy Matching**
Usa `rapidfuzz` con `token_sort_ratio`:
- Tolerante a diferencias de orden de palabras
- Ignora puntuación y espacios extras
- **Ejemplo:** "Queso fresco" ≠ "Fresco queso" → pero fuzzy lo detecta

```python
score = fuzz.token_sort_ratio("Cereal Amaranto Nutrial", 
                              "Cereal Amaranto natural")
# score ≈ 67.6%
```

### **Estrategia 3: Búsqueda de Keywords**
```python
def buscar_densidad_estandar(nombre):
    for keyword in sorted(DENSIDADES_ESTANDAR.keys(), 
                         key=len, reverse=True):
        if keyword in nombre.lower():
            return DENSIDADES_ESTANDAR[keyword], keyword
```
- Busca la coincidencia más larga primero
- Evita matches falsos: "arroz" antes de "ar"
- **Ejemplo:** "Arroz blanco" → encuentra "arroz" → densidad 0.85

---

## 📊 Archivos Generados

El script genera **5 archivos CSV** clasificados por estado:

| Archivo | Contenido | Uso |
|---------|----------|-----|
| **match_completo.csv** | Todos los alimentos con sus resultados | Vista 360° del proceso |
| **match_confirmados.csv** | Solo alimentos CONFIRMADOS (S. ✅) | Listos para usar |
| **match_estandar.csv** | Solo alimentos ESTANDAR (✅) | Referencias académicas |
| **match_a_revisar.csv** | Estado REVISAR (⚠️) | Requieren validación |
| **match_sin_match.csv** | Estado SIN_MATCH (❌) | Necesitan búsqueda manual |

### Archivos Adicionales en Versión Avanzada:
- `match_revisar_aprobados.csv` - REVISAR que pasaron validación automática
- `match_revisar_manual.csv` - REVISAR que necesitan validación humana

---

## 📈 Resumen de Columnas en `match_completo.csv`

```
estado              → CONFIRMADO | ESTANDAR | REVISAR | SIN_MATCH
fuente_densidad     → BITACORA | ESTANDAR:{keyword} | NINGUNA
id_alimento         → ID único del alimento
nombre_alimento     → Nombre del alimento de entrada
codigo_bitacora     → Código en la base de datos (ej: C023)
nombre_bitacora     → Nombre del match en la bitácora
score               → Porcentaje de similitud (0-100%)
densidad_g_ml       → Densidad encontrada (g/ml)
```

**Ejemplo de fila:**
```
REVISAR,BITACORA,19,"Brazo gitano, relleno de dulce, promedio"
F182,"Pepino de dulce, con piel",61.5,0.97
```

---

## ⚙️ Parámetros Configurables

En el código puedes ajustar:

```python
# Umbrales de similitud (fuzzy score)
umbral_alto = 82    # Score mínimo para CONFIRMADO
umbral_bajo = 62    # Score mínimo para REVISAR

# Función de similitud
scorer = fuzz.token_sort_ratio  # Tolera orden de palabras

# Densidad por defecto para bebidas
DENSIDAD_BEBIDA_DEFAULT = 1.0  # g/ml
```

---

## 💡 Lógica de Priorización

```
┌─ ¿Es procesado? ─┐
│                  │
│ SÍ               │ NO
▼                  ▼
BITÁCORA        ESTÁNDAR
score ≥ 82%     (si existe)
│                │       │
✓ CONFIRMADO    ✓ ESTANDAR
│                │       
├─ 62%~82%       └─ No existe
│ REVISAR        │
│                └─ Try BITÁCORA bajo (60%)
├─ < 60%         │
│                ├─ SÍ: REVISAR
└─ SIN_MATCH     └─ NO: SIN_MATCH
```

---

## 🚀 Modo de Ejecución

```bash
cd /ruta/a/matching/
python scriptV2.py
```

**Output en consola:**
```
CONFIRMADO   :  XX (X.X%)
ESTANDAR     : XXX (XX.X%)
REVISAR      : XXX (XX.X%)
SIN_MATCH    :  XX (X.X%)

De los 208 REVISAR:
  Aprobados automáticamente: XX
  Requieren revisión manual: XX

Total: XXX
```

---

## 📌 Casos de Uso

### ✅ Cuando usar cada estado:

1. **CONFIRMADO** → Usar en análisis nutricionales
2. **ESTANDAR** → Usar como referencia académica
3. **REVISAR** → Investigar manualmente, contexto-dependiente
4. **SIN_MATCH** → Buscar en literatura, usar imputación estadística

### ⚠️ Limitaciones:

- Depende de la calidad de la bitácora
- No maneja casos muy específicos (ej: "Pizza artesanal ecuatoriana")
- Fuzzy matching puede dar falsos positivos con nombres vagos
- Densidades estándar asumen condiciones promedio

---

## 🔗 Relación con Resto del Pipeline

```
match_completo.csv
        │
        ├─→ Tabla de Alimentos (para recetas)
        │
        ├─→ Tabla de Densidades (para cálculos nutricionales)
        │
        └─→ Validación de Ingredientes
```

Este archivo es **crucial** para:
- Estandarizar nombres de alimentos en recetas
- Convertir volúmenes a pesos usando densidades
- Calcular macronutrientes y calorías por porción

