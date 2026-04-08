import re
import json
import pandas as pd
import numpy as np
from pathlib import Path
from collections import defaultdict

# Rutas
RECETAS_PATH = Path(__file__).parent / "recetas_guia_homologadas.json"
ALIMENTOS_PATH = Path(__file__).parent / "../data/alimentos.csv"
CONVERSIONES_UNIDADES_PATH = Path(__file__).parent / "../data/alimentos_conversiones_unidades.csv"
DENSIDADES_PATH = Path(__file__).parent / "../data/homologacion_densidades.csv"
OUTPUT_PATH     = Path(__file__).parent / "macros_por_receta.json"
OUTPUT_CSV_PATH = Path(__file__).parent / "reporte_metricas.csv"



# Factor de retención de nutrientes por cocción (FAO/WHO rango 75-80%)
# Se aplica a energía, proteína, grasa y CHO — el sodio NO recibe factor
# (el sodio no se pierde por cocción y puede concentrarse)
FACTOR_COCCION = 0.80


# Las dobles medidas se leen directamente del campo "amounts" del JSON homologado.
# Si un ingrediente tiene amounts: [{amount:3, unit:taza}, {amount:1, unit:lb}]
# el pipeline usa la segunda medida como alternativa lb automáticamente.


# Alimentos vetados: sin fuente documentada en alimentos_conversiones_unidades.csv.
# Se construye dinámicamente en load_unit_conversions() leyendo la columna 'Fuente'.
ALIMENTOS_VETADOS_CSV: set[str] = set()

# Tabla de conversiones de unidades cargada desde CSV
UNIT_CONVERSIONS_CSV = {}  # {alimento_lower: {unidad_lower: gramos}}

# Tabla de densidades cargada desde CSV
DENSIDADES_CSV = {}  # {alimento_lower: densidad_g_ml}

# Unidades volumétricas que requieren densidad para convertir a gramos
VOLUMETRIC_UNITS = {
    'ml', 'cc', 'l', 'litro', 'litros',
    'taza', 'tazas',
    'cucharada', 'cucharadas', 'cda', 'cdas',
    'cucharadita', 'cucharaditas', 'cdta', 'cdtas',
    'vaso', 'vasos',
}

# Conversiones de unidades a gramos (aproximadas)
CONVERSIONS = {
    # Masa directa
    'g': 1, 'gr': 1, 'gramos': 1,
    'kg': 1000,
    'lb': 453.592, 'libra': 453.592, 'libras': 453.592,
    'oz': 28.35,   'onza': 28.35,   'onzas': 28.35,
    # Volumen (fallback sin densidad)
    'ml': 1, 'cc': 1,
    'litro': 1000, 'litros': 1000, 'l': 1000,
    'taza': 240, 'tazas': 240,
    'cucharada': 15, 'cucharadas': 15, 'cda': 15, 'cdas': 15,
    'cucharadita': 5, 'cucharaditas': 5, 'cdta': 5, 'cdtas': 5,
    'vaso': 250, 'vasos': 250,
    # Unidades contables genéricas
    'unidad': 100,
    'diente': 3,
    'ramita': 5,
    'rama': 10,
    'hoja': 1,
    'pizca': 0.5,
    'puñado': 20,
    'rodaja': 50,
    'trozo': 50,
    'filete': 150,
    'lata': 400,
    'sobre': 7,
    'porción': 100,
    'atado': 30,
    'manojo': 30,
    'cabeza': 100,
    'tajada': 80,
    'rebanada': 30,
    'barra': 200,
    'bloque': 250,
    # Tamaños relativos
    'mediano': 100, 'mediana': 100,
    'grande': 150,  'grandes': 150,
    'pequeño': 50,  'pequeña': 50,
}



def load_recipes():
    """Cargar recetas desde JSON"""
    with open(RECETAS_PATH, 'r', encoding='utf-8') as f:
        return json.load(f)

def load_alimentos():
    """Cargar alimentos desde CSV y crear diccionario"""
    df = pd.read_csv(ALIMENTOS_PATH, dtype={'alimento': str})
    alimentos_dict = {}
    for _, row in df.iterrows():
        food_name = row['alimento'].strip().lower()
        alimentos_dict[food_name] = row
    return alimentos_dict

def load_unit_conversions():
    """Cargar tabla de conversiones de unidades desde CSV.

    Lee la columna 'Fuente': si está vacía → vetado (csv_unidades),
    si tiene valor → aceptado (conversion_gen).
    """
    global ALIMENTOS_VETADOS_CSV
    conversiones_dict = {}

    if not CONVERSIONES_UNIDADES_PATH.exists():
        print(f"⚠️  Tabla de conversiones no encontrada en {CONVERSIONES_UNIDADES_PATH}")
        return conversiones_dict

    try:
        # Leer todo como str primero para evitar problemas con celdas vacías
        df = pd.read_csv(
            CONVERSIONES_UNIDADES_PATH,
            dtype=str,
            keep_default_na=False
        )
        if 'Fuente' not in df.columns:
            df['Fuente'] = ''

        for _, row in df.iterrows():
            alimento_norm = row['alimento'].strip().lower()
            unidad_norm   = row['unidad'].strip().lower()
            fuente        = str(row['Fuente']).strip()

            try:
                gramos = float(row['gramos_por_unidad'])
            except (ValueError, KeyError):
                continue  # fila inválida, ignorar

            if alimento_norm not in conversiones_dict:
                conversiones_dict[alimento_norm] = {}
            conversiones_dict[alimento_norm][unidad_norm] = gramos

            if not fuente:
                ALIMENTOS_VETADOS_CSV.add(alimento_norm)

        total_entries = sum(len(u) for u in conversiones_dict.values())
        print(f"✅ Tabla de conversiones cargada: {len(conversiones_dict)} alimentos, {total_entries} combinaciones")
        print(f"   Vetados (sin fuente): {len(ALIMENTOS_VETADOS_CSV)}")
        return conversiones_dict
    except Exception as e:
        print(f"❌ Error al cargar tabla de conversiones: {str(e)}")
        return conversiones_dict

def load_densidades():
    """Cargar tabla de densidades desde CSV

    Retorna: {alimento_lower: densidad_g_ml}
    """
    densidades_dict = {}

    if not DENSIDADES_PATH.exists():
        print(f"⚠️  Tabla de densidades no encontrada en {DENSIDADES_PATH}")
        return densidades_dict

    try:
        df = pd.read_csv(DENSIDADES_PATH, dtype={'alimento': str, 'densidad_final_g_ml': float})
        for _, row in df.iterrows():
            alimento_norm = row['alimento'].strip().lower()
            densidad = float(row['densidad_final_g_ml'])
            densidades_dict[alimento_norm] = densidad

        print(f"✅ Tabla de densidades cargada: {len(densidades_dict)} alimentos")
        return densidades_dict
    except Exception as e:
        print(f"❌ Error al cargar tabla de densidades: {str(e)}")
        return densidades_dict


def find_exact_match(ingredient_name, alimentos_dict):
    """Buscar coincidencia exacta del ingrediente homologado en la base de datos"""
    if not ingredient_name:
        return None
    
    ingredient_lower = ingredient_name.lower().strip()
    
    # Búsqueda exacta (case-insensitive)
    if ingredient_lower in alimentos_dict:
        return ingredient_lower
    
    # Si no existe, retorna None (el ingrediente será ignorado)
    return None

def calcular_nutricion_lb(ingredient_raw, food_data):
    """Si el ingrediente tiene doble medida en el campo 'amounts' del JSON homologado
    (ej: [{amount:3, unit:taza}, {amount:1, unit:lb}]), calcula la nutrición usando
    la segunda medida como alternativa más precisa al peso del PDF.
    Retorna dict con nutrition_lb y metadatos, o None si no hay segunda medida.
    """
    amounts_list = ingredient_raw.get('amounts', [])
    # Solo aplica si hay al menos 2 medidas y la segunda tiene unidad distinta
    if len(amounts_list) < 2:
        return None

    primera = amounts_list[0]
    segunda = amounts_list[1]

    unit_alt = (segunda.get('unit') or '').lower().strip()
    amount_alt = segunda.get('amount', 0)

    if not amount_alt or not unit_alt:
        return None

    # Calcular gramos según la unidad de la segunda medida
    CONVERSIONS_ALT = {
        'lb': 453.592,
        'g': 1.0,
        'kg': 1000.0,
        'oz': 28.35,
    }
    if unit_alt not in CONVERSIONS_ALT:
        return None

    grams = amount_alt * CONVERSIONS_ALT[unit_alt]
    unit_primera = (primera.get('unit') or '').lower().strip()

    try:
        nutrition_lb = {
            'energy_kcal': (float(food_data['energia_kcal']) / 100 * grams) if pd.notna(food_data['energia_kcal']) else 0,
            'protein_g':   (float(food_data['proteina_g'])   / 100 * grams) if pd.notna(food_data['proteina_g'])   else 0,
            'fat_g':       (float(food_data['grasa_total_g']) / 100 * grams) if pd.notna(food_data['grasa_total_g']) else 0,
            'cho_g':       (float(food_data['carbohidratos_g']) / 100 * grams) if pd.notna(food_data['carbohidratos_g']) else 0,
            'na_mg':       (float(food_data['sodio_mg'])       / 100 * grams) if pd.notna(food_data['sodio_mg'])       else 0,
        }
        return {
            'amount_alt': amount_alt,
            'unit_alt': unit_alt,
            'grams_alt': round(grams, 2),
            'nota': f"{amount_alt} {unit_alt} según PDF ({primera.get('amount')} {unit_primera})",
            'nutrition_lb': {k: round(v, 2) for k, v in nutrition_lb.items()}
        }
    except (ValueError, TypeError):
        return None






def convert_to_grams_con_fuente(amount, unit, ingredient_name=''):
    """Convierte cantidad a gramos y retorna (gramos, fuente_conversion).

    fuente_conversion puede ser:
      'csv_unidades'   — se usó alimentos_conversiones_unidades.csv (peso manual por unidad)
      'densidad'       — unidad volumétrica convertida con densidad del alimento
      'conversion_gen' — tabla CONVERSIONS genérica
      'default_gramos' — cantidad asumida directamente en gramos
    """
    unit_lower = unit.lower().strip() if unit else ''
    ingredient_lower = ingredient_name.lower().strip() if ingredient_name else ''

    if not unit_lower and ingredient_lower in UNIT_CONVERSIONS_CSV:
        unit_lower = 'unidad'

    if ingredient_lower in UNIT_CONVERSIONS_CSV:
        if unit_lower in UNIT_CONVERSIONS_CSV[ingredient_lower]:
            fuente = 'csv_unidades' if ingredient_lower in ALIMENTOS_VETADOS_CSV else 'conversion_gen'
            return amount * UNIT_CONVERSIONS_CSV[ingredient_lower][unit_lower], fuente

    if unit_lower in VOLUMETRIC_UNITS:
        unit_to_ml = {
            'ml': 1, 'cc': 1,
            'l': 1000, 'litro': 1000, 'litros': 1000,
            'taza': 240, 'tazas': 240,
            'cucharada': 15, 'cucharadas': 15, 'cda': 15, 'cdas': 15,
            'cucharadita': 5, 'cucharaditas': 5, 'cdta': 5, 'cdtas': 5,
            'vaso': 250, 'vasos': 250,
        }
        ml = amount * unit_to_ml.get(unit_lower, 1)
        densidad = DENSIDADES_CSV.get(ingredient_lower, 1.0)
        return ml * densidad, 'densidad'

    if unit_lower in CONVERSIONS:
        return amount * CONVERSIONS[unit_lower], 'conversion_gen'

    return amount, 'default_gramos'

def calculate_recipe_nutrition(recipe, alimentos_dict):
    """Calcular nutrición de una receta basada en ingredientes homologados"""
    nutrition = {
        'energy_kcal': 0,
        'protein_g': 0,
        'fat_g': 0,
        'cho_g': 0,
        'na_mg': 0,
        'ca_mg': 0,
        'fe_mg': 0,
        'p_mg': 0,
        'k_mg': 0,
    }
    
    matched_ingredients = []
    unmatched_ingredients = []
    
    if 'ingredients' not in recipe or not recipe['ingredients']:
        return nutrition, matched_ingredients, unmatched_ingredients
    
    for ingredient in recipe['ingredients']:
        # Usar SOLO el campo alimento_homologado
        ingredient_name = ingredient.get('alimento_homologado', '')
        
        # Si no hay homologación, ignorar el ingrediente
        if not ingredient_name or not ingredient_name.strip():
            continue
        
        amount = ingredient.get('amount', 0)
        unit = ingredient.get('unit', None)  # None si no existe, para que convert_to_grams_con_fuente() pueda inferir

        # Si el ingrediente tiene doble medida (campo "amounts"), usar la primera
        # Ej: "• 3 tazas de mellocos (1lb)" → amounts: [{amount:3, unit:taza}, {amount:1, unit:lb}]
        # Se usa la primera (volumétrica/principal) para el cálculo
        if not amount and not unit:
            amounts_list = ingredient.get('amounts', [])
            if amounts_list:
                amount = amounts_list[0].get('amount', 0)
                unit   = amounts_list[0].get('unit', None)

        # Si no hay cantidad, determinar la causa y saltar
        if not amount:
            form        = ingredient.get('form', '')
            original    = ingredient.get('original_ingredient', '')
            # Detectar si es un ingrediente sin cantidad explícita en el PDF
            # (solo nombre, sin número) — tratar como "al gusto" implícito
            solo_nombre = not re.search(r'\d', original)
            if 'al gusto' in form or solo_nombre:
                # Cantidad indefinida por diseño, ignorar silenciosamente
                pass
            else:
                # amount=0 inesperado con cantidad numérica en original: registrar para auditoría
                unmatched_ingredients.append({
                    'ingredient': ingredient_name,
                    'reason': 'amount=0 o ausente — revisar parser',
                    'original': original,
                })
            continue
        
        # Normalizar nombre para búsqueda
        ingredient_lower = ingredient_name.lower().strip()
        
        # Buscar coincidencia exacta en la base de datos
        food_key = find_exact_match(ingredient_name, alimentos_dict)
        
        if food_key:
            food_data = alimentos_dict[food_key]
            grams, conversion_fuente = convert_to_grams_con_fuente(amount, unit, ingredient_name)

            
            try:
                # Calcular valores por gramo y multiplicar por cantidad
                # Los valores del CSV están por 100g
                ingredient_nutrition = {
                    'energy_kcal': (float(food_data['energia_kcal']) / 100 * grams) if pd.notna(food_data['energia_kcal']) else 0,
                    'protein_g': (float(food_data['proteina_g']) / 100 * grams) if pd.notna(food_data['proteina_g']) else 0,
                    'fat_g': (float(food_data['grasa_total_g']) / 100 * grams) if pd.notna(food_data['grasa_total_g']) else 0,
                    'cho_g': (float(food_data['carbohidratos_g']) / 100 * grams) if pd.notna(food_data['carbohidratos_g']) else 0,
                    'na_mg':   (float(food_data['sodio_mg']) / 100 * grams) if pd.notna(food_data['sodio_mg']) else 0,
                    'ca_mg': (float(food_data['calcio_mg']) / 100 * grams) if pd.notna(food_data['calcio_mg']) else 0,
                    'fe_mg': (float(food_data['hierro_mg']) / 100 * grams) if pd.notna(food_data['hierro_mg']) else 0,
                    'na_mg': (float(food_data['sodio_mg']) / 100 * grams) if pd.notna(food_data['sodio_mg']) else 0,
                    'p_mg': (float(food_data['fosforo_mg']) / 100 * grams) if pd.notna(food_data['fosforo_mg']) else 0,
                    'k_mg': (float(food_data['potasio_mg']) / 100 * grams) if pd.notna(food_data['potasio_mg']) else 0,
                }
                
                # Agregar a los totales
                for nutrient in nutrition:
                    nutrition[nutrient] += ingredient_nutrition[nutrient]
                
                # Para mostrar: si unit es None pero el ingrediente está en la tabla de conversiones, mostrar "unidad"
                display_unit = unit if unit else ('unidad' if ingredient_lower in UNIT_CONVERSIONS_CSV else 'g')

                # Calcular alternativa lb si el ingrediente tiene doble medida en campo amounts
                alt_lb = None
                if food_data is not None:
                    alt_lb = calcular_nutricion_lb(ingredient, food_data)

                ing_entry = {
                    'ingredient': ingredient_name,
                    'amount': amount,
                    'unit': display_unit,
                    'grams': round(grams, 2),
                    'density_used': round(DENSIDADES_CSV.get(ingredient_lower, 1.0), 4) if (unit or '').lower().strip() in VOLUMETRIC_UNITS else None,
                    'conversion_fuente': conversion_fuente,
                    'nutrition_crudo': {k: round(ingredient_nutrition[k], 2) for k in ['energy_kcal', 'protein_g', 'fat_g', 'cho_g', 'na_mg']}
                }
                if alt_lb:
                    ing_entry['alternativa_lb'] = alt_lb

                matched_ingredients.append(ing_entry)
            except (ValueError, TypeError) as e:
                # Si hay error en datos, simplemente ignorar el ingrediente
                pass
        # Si no hay coincidencia exacta, simplemente ignora el ingrediente (no lo agrega a unmatched)
    
    return nutrition, matched_ingredients, unmatched_ingredients

def calculate_errors(predicted, actual):
    """Calcular error porcentual: |(Vpredicted - Vactual) / Vactual| * 100"""
    if actual != 0:
        percent_error = abs(predicted - actual) / actual * 100
    else:
        percent_error = 0
    
    return percent_error

def print_recipe_breakdown(recipe_result):
    """Imprime el desglose detallado de una receta"""
    print(f"\n{'='*80}")
    print(f"RECETA: {recipe_result['title']}")
    print(f"{'='*80}")
    
    # Desglose de ingredientes
    print(f"\n{'INGREDIENTES Y SUS VALORES NUTRICIONALES':-^80}")
    print(f"{'Ingrediente':<40} {'Cantidad':<15} {'Kcal':<10}")
    print(f"{'-'*80}")
    
    for ing in recipe_result['ingredients_breakdown']:
        ing_name = ing['ingredient'][:35] + "..." if len(ing['ingredient']) > 35 else ing['ingredient']
        qty_str = f"{ing['amount']} {ing['unit']} ({ing['grams']}g)"
        print(f"{ing_name:<40} {qty_str:<15} {ing['nutrition_crudo']['energy_kcal']:<10.2f}")
    
    # Totales y ground truth
    print(f"\n{'COMPARACIÓN DE NUTRIENTES':-^80}")
    macros = ['energy_kcal', 'protein_g', 'fat_g', 'cho_g', 'na_mg']
    macro_names = {
        'energy_kcal': 'Calorías (kcal)',
        'protein_g': 'Proteína (g)',
        'fat_g': 'Grasas (g)',
        'cho_g': 'Carbohidratos (g)',
        'na_mg': 'Sodio (mg)'
    }
    
    print(f"{'Nutriente':<25} {'Calculado':<15} {'Ground Truth':<15} {'Error %':<10}")
    print(f"{'-'*80}")
    
    for macro in macros:
        pred = recipe_result['predicted_nutrition'].get(macro, 0)
        actual = recipe_result['ground_truth'].get(macro, 0)
        error = recipe_result['errors'][macro]
        print(f"{macro_names[macro]:<25} {pred:<15.2f} {actual:<15.2f} {error:<10.1f}%")

def validate_homologated_foods(recipes, alimentos_dict):
    """Validar que todos los alimentos homologados existan en la base de datos"""
    homologated_foods = {}  # {nombre_original: (existe, encontrado_en_csv)}
    
    for recipe in recipes:
        if 'ingredients' not in recipe:
            continue
        for ingredient in recipe['ingredients']:
            homologated = ingredient.get('alimento_homologado', '')
            if homologated and homologated not in homologated_foods:
                homologated_lower = homologated.lower().strip()
                # Verificar que existe en alimentos.csv
                exists_in_csv = homologated_lower in alimentos_dict
                homologated_foods[homologated] = exists_in_csv
    
    missing_foods = {food: exists for food, exists in homologated_foods.items() if not exists}
    
    return homologated_foods, missing_foods

def process_recipes():
    """Procesar todas las recetas y calcular macros"""
    global UNIT_CONVERSIONS_CSV, DENSIDADES_CSV, ALIMENTOS_VETADOS_CSV

    print("Cargando datos...")
    recipes = load_recipes()
    alimentos_dict = load_alimentos()
    UNIT_CONVERSIONS_CSV = load_unit_conversions()
    DENSIDADES_CSV = load_densidades()
    
    print(f"Recetas cargadas: {len(recipes)}")
    print(f"Alimentos en base de datos: {len(alimentos_dict)}")
    
    # Validar alimentos homologados
    print("\nValidando alimentos homologados...")
    homologated_foods, missing_foods = validate_homologated_foods(recipes, alimentos_dict)
    print(f"Total de alimentos homologados únicos: {len(homologated_foods)}")
    
    if missing_foods:
        print(f"\n⚠️  ERROR DE VALIDACIÓN: {len(missing_foods)} alimentos homologados NO encontrados en alimentos.csv:")
        for food in sorted(missing_foods.keys()):
            print(f"   ❌ {food}")
        print("\n⚠️  Estos alimentos serán IGNORADOS en el cálculo de macros.")
    else:
        print("✅ Todos los alimentos homologados existen en alimentos.csv")
    
    print()
    
    results = []
    all_errors = defaultdict(list)
    
    print("\nProcesando recetas...")
    for recipe in recipes:
        if 'title' not in recipe:
            continue
        
        # Calcular nutrición
        predicted_nutrition, matched, unmatched = calculate_recipe_nutrition(recipe, alimentos_dict)
        
        # Obtener número de porciones
        portions = recipe.get('portions', 1)
        if not portions or portions <= 0:
            portions = 1
        
        # Dividir nutrición predicha por porciones
        predicted_nutrition_per_portion = {
            k: v / portions for k, v in predicted_nutrition.items()
        }
        
        # Obtener valores ground truth
        ground_truth = recipe.get('nutrition', {})
        
        # Calcular errores
        errors = {}
        macros = ['energy_kcal', 'protein_g', 'fat_g', 'cho_g', 'na_mg']
        
        for macro in macros:
            predicted = predicted_nutrition_per_portion.get(macro, 0)
            actual = float(ground_truth.get(macro, 0)) if ground_truth.get(macro) else 0
            
            percent_error = calculate_errors(predicted, actual)
            errors[macro] = percent_error
            
            all_errors[macro].append(percent_error)
        
        # Escenario cocido: aplicar factor FACTOR_COCCION = 0.80 a TODOS los ingredientes
        # Factor FAO/WHO estándar (80% retención, 20% pérdida promedio)
        # Se aplica uniformemente a TODAS las recetas para consistencia metodológica
        # El escenario crudo (predicted_nutrition) permanece como métrica base
        # El sodio (na_mg) no recibe factor — FAO/WHO: sodio no se pierde por calor
        predicted_cocido = {
            k: (v * FACTOR_COCCION if k != 'na_mg' else v)
            for k, v in predicted_nutrition.items()
        }
        predicted_cocido_per_portion = {k: round(predicted_cocido.get(k, 0) / portions, 2) for k in macros}
        has_cocido_alt = True  # siempre se calcula para todas las recetas

        # Calcular predicted_nutrition alternativa usando peso en libras donde aplique
        predicted_lb = dict(predicted_nutrition)
        has_lb_alt = False
        for ing_entry in matched:
            if 'alternativa_lb' in ing_entry:
                has_lb_alt = True
                alt = ing_entry['alternativa_lb']
                # Restar contribución taza y sumar contribución lb
                for macro in macros:
                    taza_val = ing_entry['nutrition_crudo'].get(macro, 0)
                    lb_val   = alt['nutrition_lb'].get(macro, 0)
                    predicted_lb[macro] = predicted_lb.get(macro, 0) - taza_val + lb_val

        predicted_lb_per_portion = {k: round(predicted_lb.get(k, 0) / portions, 2) for k in macros}

        # Calcular errores del escenario cocido
        errors_cocido = None
        if has_cocido_alt:
            errors_cocido = {}
            for macro in macros:
                predicted_c = predicted_cocido_per_portion.get(macro, 0)
                actual = float(ground_truth.get(macro, 0)) if ground_truth.get(macro) else 0
                errors_cocido[macro] = round(calculate_errors(predicted_c, actual), 2)

        # Calcular errores del escenario lb
        errors_lb = None
        if has_lb_alt:
            errors_lb = {}
            for macro in macros:
                predicted_l = predicted_lb_per_portion.get(macro, 0)
                actual = float(ground_truth.get(macro, 0)) if ground_truth.get(macro) else 0
                errors_lb[macro] = round(calculate_errors(predicted_l, actual), 2)

        recipe_result = {
            'recipe_id': recipe.get('id'),
            'title': recipe.get('title'),
            'portions': portions,
            'predicted_nutrition': {k: round(predicted_nutrition_per_portion[k], 2) for k in macros if k in predicted_nutrition_per_portion},
            'predicted_nutrition_cocido': predicted_cocido_per_portion if has_cocido_alt else None,
            'predicted_nutrition_lb': predicted_lb_per_portion if has_lb_alt else None,
            'ground_truth': {k: round(float(v), 2) if v else 0 for k, v in ground_truth.items() if k in macros},
            'errors': errors,
            'errors_cocido': errors_cocido,
            'errors_lb': errors_lb,
            'ingredients_breakdown': matched,
            'unmatched_ingredients': unmatched,
            'match_coverage': {
                'matched': len(matched),
                'unmatched': len(unmatched),
                'total': len(matched) + len(unmatched)
            }
        }
        
        results.append(recipe_result)
    
    # Calcular métricas agregadas
    aggregated_metrics = {}
    for macro, errors_list in all_errors.items():
        if errors_list:
            aggregated_metrics[macro] = {
                'mean_percent_error': round(np.mean(errors_list), 2),
                'std_percent_error': round(np.std(errors_list), 2),
                'min_percent_error': round(np.min(errors_list), 2),
                'max_percent_error': round(np.max(errors_list), 2)
            }
    
    output = {
        'summary': {
            'total_recipes': len(results),
            'validation': {
                'total_homologated_foods': len(homologated_foods),
                'missing_foods_count': len(missing_foods),
                'missing_foods': sorted(list(missing_foods.keys())) if missing_foods else []
            },
            'aggregated_metrics': aggregated_metrics
        },
        'recipes': results
    }
    
    # Guardar resultados
    with open(OUTPUT_PATH, 'w', encoding='utf-8') as f:
        json.dump(output, f, indent=2, ensure_ascii=False)
    
    print(f"\nResultados guardados en: {OUTPUT_PATH}")

    # Generar reportes CSV y TXT
    generar_reporte_csv(results, aggregated_metrics, OUTPUT_CSV_PATH)
    
    # Resumen de cobertura de matching por receta
    print("\n" + "="*80)
    print("RESUMEN DE COBERTURA DE MATCHING")
    print("="*80)
    total_matched = sum(r['match_coverage']['matched'] for r in results)
    total_ingredients = sum(r['match_coverage']['total'] for r in results)
    coverage_pct = (total_matched / total_ingredients * 100) if total_ingredients > 0 else 0
    
    print(f"Total ingredientes procesados: {total_ingredients}")
    print(f"Total ingredientes matched: {total_matched}")
    print(f"Total ingredientes ignorados (sin homologación en CSV): {total_ingredients - total_matched}")
    print(f"Cobertura de matching: {coverage_pct:.1f}%")
    
    # Imprimir resumen detallado de primeras 3 recetas
    print("\n" + "="*80)
    print("DESGLOSE DETALLADO DE RECETAS (Primeras 3)")
    print("="*80)
    for recipe in results[:3]:
        print_recipe_breakdown(recipe)
    
    # Imprimir resumen de métricas de error
    print("\n" + "="*80)
    print("RESUMEN DE ERROR PORCENTUAL POR MACRONUTRIENTE")
    print("="*80)
    print(f"{'Macronutriente':<20} {'Media (%)':<15} {'Desv Est':<15} {'Min (%)':<15} {'Max (%)':<15}")
    print(f"{'-'*80}")
    for macro, metrics in aggregated_metrics.items():
        macro_name = {'energy_kcal': 'Calorías', 'protein_g': 'Proteína', 'fat_g': 'Grasas', 'cho_g': 'Carbohidratos', 'na_mg': 'Sodio'}.get(macro, macro)
        print(f"{macro_name:<20} {metrics['mean_percent_error']:<15.2f} {metrics['std_percent_error']:<15.2f} {metrics['min_percent_error']:<15.2f} {metrics['max_percent_error']:<15.2f}")
    
    print("\n" + "="*80)
    print(f"Recetas procesadas: {len(results)}")
    print("="*80)
    
    return output




def generar_reporte_csv(results, aggregated_metrics, output_path):
    """Genera CSV con métricas cuantitativas por receta y resumen global.

    Sección 1 — Métricas globales (media, std, min, max por macronutriente).
    Sección 2 — Error por receta, escenario crudo (métrica oficial).
    Sección 3 — Error por receta, escenario cocido (análisis complementario,
                solo recetas donde aplica factor de retención o valores CSV).
    """
    import csv

    macros = ['energy_kcal', 'protein_g', 'fat_g', 'cho_g', 'na_mg']
    macro_names = {
        'energy_kcal': 'Energia_kcal',
        'protein_g':   'Proteina_g',
        'fat_g':       'Grasa_g',
        'cho_g':       'CHO_g',
        'na_mg':       'Sodio_mg',
    }

    with open(output_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)

        # ── Sección 1: Métricas globales ──────────────────────────────────────
        writer.writerow(['=== METRICAS GLOBALES (escenario crudo) ==='])
        writer.writerow(['Macronutriente', 'Error_medio_%', 'Desv_std_%', 'Min_%', 'Max_%'])
        for macro in macros:
            m = aggregated_metrics.get(macro, {})
            writer.writerow([
                macro_names[macro],
                round(m.get('mean_percent_error', 0), 2),
                round(m.get('std_percent_error', 0), 2),
                round(m.get('min_percent_error', 0), 2),
                round(m.get('max_percent_error', 0), 2),
            ])

        writer.writerow([])

        # ── Sección 2: Por receta — escenario crudo (métrica oficial) ─────────
        writer.writerow(['=== ERROR POR RECETA (escenario crudo — metrica oficial) ==='])
        writer.writerow([
            'ID', 'Titulo', 'Porciones', 'Ingredientes_matched',
            'Pred_Energia', 'GT_Energia', 'Err_Energia_%',
            'Pred_Proteina', 'GT_Proteina', 'Err_Proteina_%',
            'Pred_Grasa', 'GT_Grasa', 'Err_Grasa_%',
            'Pred_CHO', 'GT_CHO', 'Err_CHO_%',
            'Pred_Fibra', 'GT_Fibra', 'Err_Fibra_%',
            'Tiene_escenario_cocido',
        ])
        for r in results:
            pred = r.get('predicted_nutrition', {})
            gt   = r.get('ground_truth', {})
            err  = r.get('errors', {})
            tiene_cocido = 'SI' if r.get('predicted_nutrition_cocido') else 'NO'
            writer.writerow([
                r.get('recipe_id'),
                r.get('title', ''),
                r.get('portions', ''),
                r.get('match_coverage', {}).get('matched', ''),
                round(pred.get('energy_kcal', 0), 2),
                round(gt.get('energy_kcal', 0), 2),
                round(err.get('energy_kcal', 0), 2),
                round(pred.get('protein_g', 0), 2),
                round(gt.get('protein_g', 0), 2),
                round(err.get('protein_g', 0), 2),
                round(pred.get('fat_g', 0), 2),
                round(gt.get('fat_g', 0), 2),
                round(err.get('fat_g', 0), 2),
                round(pred.get('cho_g', 0), 2),
                round(gt.get('cho_g', 0), 2),
                round(err.get('cho_g', 0), 2),
                round(pred.get('na_mg', 0), 2),
                round(gt.get('na_mg', 0), 2),
                round(err.get('na_mg', 0), 2),
                tiene_cocido,
            ])

        writer.writerow([])

        # ── Sección 3: Por receta — escenario cocido (análisis complementario) 
        writer.writerow(['=== ERROR POR RECETA (escenario cocido — analisis complementario) ==='])
        writer.writerow([
            'ID', 'Titulo',
            'Pred_Energia_cocido', 'GT_Energia', 'Err_Energia_cocido_%',
            'Pred_Proteina_cocido', 'GT_Proteina', 'Err_Proteina_cocido_%',
            'Pred_Grasa_cocido', 'GT_Grasa', 'Err_Grasa_cocido_%',
            'Pred_CHO_cocido', 'GT_CHO', 'Err_CHO_cocido_%',
            'Pred_Fibra_cocido', 'GT_Fibra', 'Err_Fibra_cocido_%',
            'Mejora_energia_pp',
        ])
        for r in results:
            if not r.get('predicted_nutrition_cocido'):
                continue
            pred_c = r.get('predicted_nutrition_cocido', {})
            gt     = r.get('ground_truth', {})
            err_c  = r.get('errors_cocido', {})
            err_b  = r.get('errors', {})
            mejora = round(err_b.get('energy_kcal', 0) - err_c.get('energy_kcal', 0), 2)
            writer.writerow([
                r.get('recipe_id'),
                r.get('title', ''),
                round(pred_c.get('energy_kcal', 0), 2),
                round(gt.get('energy_kcal', 0), 2),
                round(err_c.get('energy_kcal', 0), 2),
                round(pred_c.get('protein_g', 0), 2),
                round(gt.get('protein_g', 0), 2),
                round(err_c.get('protein_g', 0), 2),
                round(pred_c.get('fat_g', 0), 2),
                round(gt.get('fat_g', 0), 2),
                round(err_c.get('fat_g', 0), 2),
                round(pred_c.get('cho_g', 0), 2),
                round(gt.get('cho_g', 0), 2),
                round(err_c.get('cho_g', 0), 2),
                round(pred_c.get('na_mg', 0), 2),
                round(gt.get('na_mg', 0), 2),
                round(err_c.get('na_mg', 0), 2),
                mejora,
            ])

    print(f"CSV guardado en: {output_path}")


if __name__ == "__main__":
    process_recipes()