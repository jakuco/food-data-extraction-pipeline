import os
import json
import time
import re
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

# 1. Configuración de múltiples API Keys
API_KEYS = [
    os.getenv("GROQ_API_1"),
    os.getenv("GROQ_API_2")
    # Si tienes una tercera, añade: os.getenv("GROQ_API_3")
]
# Limpiamos la lista por si alguna variable está vacía en el .env
API_KEYS = [k for k in API_KEYS if k] 

MODELO = os.getenv("GROQ_MODEL")

from pathlib import Path

fuente = "recetario-cocina-tradicional-ecuatoriana"

# Mismos directorios que usa script_textual.py: lee los .txt extraídos
# desde work/<fuente>/ y escribe los grafos en work/<fuente>_grafos/.
WORK_DIR = Path(__file__).resolve().parents[2] / "work"
CARPETA_FUENTE = WORK_DIR / fuente
carpeta_salida_grafos = str(WORK_DIR / f"{fuente}_grafos")
archivo_progreso = str(WORK_DIR / f"{fuente}_progreso.json")

# 2. Funciones de progreso
def cargar_progreso():
    if os.path.exists(archivo_progreso):
        with open(archivo_progreso, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}

def guardar_progreso(progreso):
    with open(archivo_progreso, 'w', encoding='utf-8') as f:
        json.dump(progreso, f, ensure_ascii=False, indent=2)

# 3. El Prompt Maestro (Con tu nueva regla "has_optional_ingredient")
def generar_prompt(texto_receta):
    return f"""
Eres un experto en extracción de datos para Bases de Datos de Grafos.
Tu objetivo es leer la siguiente receta y extraer las relaciones en formato de "triples" (Origen, Relación, Destino, Propiedades).

Las reglas de extracción son:
1. Nodo Origen: El nombre de la receta (comida).
2. Relaciones a extraer:
   - "has_ingrediente": Conecta la comida con el nombre del ingrediente (solo si es obligatorio). En las propiedades debes incluir "cantidad" (solo números o decimales) y "unidad". Si no hay, pon null.
   - "has_optional_ingredient": Conecta la comida con el nombre del ingrediente ÚNICAMENTE si la receta indica explícitamente que es opcional (ej. "al gusto", "opcional", "si desea", "a elección"). Las propiedades deben ser "cantidad" y "unidad" igual que en los ingredientes normales.
   - "has_preparacion": Conecta la comida con el texto del paso a paso.
   - "has_sugerencia": Conecta la comida con cualquier nota, tip o sugerencia. Si no hay, no crees esta relación.

Devuelve ÚNICAMENTE un objeto JSON con la clave "relaciones" que contenga una lista de objetos. No añadas texto fuera del JSON.

Texto a procesar:
{texto_receta}
"""

# 4. Función principal Autónoma y con Rotación
def procesar_textos_a_grafos():
    if not os.path.exists(carpeta_salida_grafos):
        os.makedirs(carpeta_salida_grafos)

    progreso = cargar_progreso()
    archivos_txt = [f for f in os.listdir(CARPETA_FUENTE) if f.endswith('.txt')]

    # Inicializamos el cliente con la primera API Key
    indice_key_actual = 0
    client = Groq(api_key=API_KEYS[indice_key_actual])

    for archivo in archivos_txt:
        if archivo not in progreso:
            progreso[archivo] = []

        ruta_txt = os.path.join(str(CARPETA_FUENTE), archivo)
        ruta_json_salida = os.path.join(carpeta_salida_grafos, archivo.replace('.txt', '_grafo.json'))
        
        todas_las_relaciones = []
        if os.path.exists(ruta_json_salida):
            with open(ruta_json_salida, 'r', encoding='utf-8') as f:
                todas_las_relaciones = json.load(f)

        print(f"\n======================================")
        print(f"Procesando archivo: {archivo}")
        print(f"======================================")
        
        with open(ruta_txt, 'r', encoding='utf-8') as f:
            contenido_completo = f.read()

        paginas = contenido_completo.split("------")

        for i, pagina_texto in enumerate(paginas):
            if i in progreso[archivo]:
                continue

            texto_limpio = pagina_texto.strip()
            
            # Saltamos si está verdaderamente vacío
            if len(texto_limpio) < 50:
                progreso[archivo].append(i)
                guardar_progreso(progreso)
                continue 

            print(f"  -> Consultando página {i+1} de {len(paginas)}...")
            
            intentos_keys = 0 # Contador para saber cuántas keys hemos probado en esta página
            
            # --- BUCLE DE REINTENTO (RETRY LOOP) ---
            while True:
                try:
                    respuesta = client.chat.completions.create(
                        messages=[{"role": "user", "content": generar_prompt(texto_limpio)}],
                        model=MODELO,
                        temperature=0.1,
                        response_format={"type": "json_object"}
                    )

                    resultado_json = json.loads(respuesta.choices[0].message.content)
                    
                    if "relaciones" in resultado_json:
                        todas_las_relaciones.extend(resultado_json["relaciones"])

                    with open(ruta_json_salida, 'w', encoding='utf-8') as f_out:
                        json.dump(todas_las_relaciones, f_out, ensure_ascii=False, indent=2)

                    progreso[archivo].append(i)
                    guardar_progreso(progreso)
                    
                    time.sleep(1.5)
                    break # Éxito: Rompemos el bucle para pasar a la siguiente página

                except Exception as e:
                    error_msg = str(e)
                    
                    # Detectamos si es un error de límite (429)
                    if "429" in error_msg or "rate limit" in error_msg.lower():
                        
                        # Si todavía tenemos más keys por probar en este intento
                        if intentos_keys < len(API_KEYS) - 1:
                            intentos_keys += 1
                            indice_key_actual = (indice_key_actual + 1) % len(API_KEYS)
                            client = Groq(api_key=API_KEYS[indice_key_actual])
                            
                            print(f"\n      [🔄] Límite alcanzado. Cambiando a la API Key #{indice_key_actual + 1}...")
                            continue # Vuelve al inicio del 'while True' inmediatamente con la nueva key
                            
                        else:
                            # Ya probamos TODAS las keys y todas fallaron. Toca dormir.
                            match = re.search(r'try again in (?:(\d+)h)?(?:(\d+)m)?([\d.]+)s', error_msg)
                            espera_segundos = 600 
                            
                            if match:
                                horas = int(match.group(1)) if match.group(1) else 0
                                minutos = int(match.group(2)) if match.group(2) else 0
                                segundos = float(match.group(3)) if match.group(3) else 0
                                espera_segundos = (horas * 3600) + (minutos * 60) + segundos
                            
                            espera_segundos += 15 
                            
                            print(f"\n      [!] TODAS las API Keys alcanzaron su límite.")
                            print(f"      [Zzz] El script se pausará por {espera_segundos/60:.2f} minutos.")
                            print(f"      No cierres la consola, continuará automáticamente...")
                            
                            time.sleep(espera_segundos) 
                            
                            # Al despertar, reseteamos el contador de intentos para volver a probar las keys
                            intentos_keys = 0 
                            print(f"\n      [*] Despertando... Reintentando la página {i+1}...")
                        
                    else:
                        print(f"\n      [X] Error insalvable en la página {i+1}: {e}")
                        print("      Saltando a la siguiente página para no detener el proceso completo...")
                        break 

    print("\n¡FELICIDADES! Extracción 100% completada.")

if __name__ == "__main__":
    procesar_textos_a_grafos()