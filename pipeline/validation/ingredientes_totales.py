import json

def obtener_ingredientes_unicos(ruta_archivo):
    """
    Lee un archivo JSON de recetas y extrae los ingredientes únicos 
    junto con sus formas originales.
    """
    try:
        with open(ruta_archivo, 'r', encoding='utf-8') as archivo:
            recetas = json.load(archivo)
            
        # Usamos un diccionario donde la clave es el ingrediente base
        # y el valor es un 'set' (conjunto) con las descripciones originales
        ingredientes_mapa = {}
        
        for receta in recetas:
            if 'ingredients' in receta:
                for item in receta['ingredients']:
                    if 'ingredient' in item:
                        # Normalizamos el nombre del ingrediente
                        nombre_ingrediente = item['ingredient'].strip().lower()
                        
                        # Extraemos el ingrediente original (usamos .get por si acaso no existe el campo)
                        ingrediente_original = item.get('original_ingredient', '').strip()
                        
                        # Si el ingrediente base no está en el diccionario, lo creamos
                        if nombre_ingrediente not in ingredientes_mapa:
                            ingredientes_mapa[nombre_ingrediente] = set()
                            
                        # Añadimos la descripción original al conjunto
                        if ingrediente_original:
                            ingredientes_mapa[nombre_ingrediente].add(ingrediente_original)
                        
        # Devolvemos una lista de tuplas (ingrediente, originales) ordenada alfabéticamente
        return sorted(ingredientes_mapa.items())
        
    except FileNotFoundError:
        return "Error: No se encontró el archivo en la ruta especificada."
    except json.JSONDecodeError:
        return "Error: El archivo no tiene un formato JSON válido."
    except Exception as e:
        return f"Ocurrió un error inesperado: {e}"

# --- Uso del script ---

ruta_del_json = 'recetas_guia.json' # Asegúrate de que apunte a tu archivo
lista_ingredientes = obtener_ingredientes_unicos(ruta_del_json)

if isinstance(lista_ingredientes, list):
    print(f"Se encontraron un total de {len(lista_ingredientes)} ingredientes base:\n")
    print("-" * 80)
    
    # Desempaquetamos la tupla en el bucle
    for ingrediente, originales in lista_ingredientes[:15]:
        # Convertimos el set de originales en un texto separado por comas
        texto_originales = ", ".join(originales) if originales else "Sin descripción original"
        
        # Mostramos el ingrediente base y sus versiones originales al lado
        print(f"• {ingrediente:<20} -> {texto_originales}")
        #print(f"• {ingrediente:<20}")

        
    print("-" * 80)
    print("Total de ingredientes únicos:", len(lista_ingredientes))
    print("Total de ingredientes en bruto:", sum(len(originales) for _, originales in lista_ingredientes))
else:
    print(lista_ingredientes)