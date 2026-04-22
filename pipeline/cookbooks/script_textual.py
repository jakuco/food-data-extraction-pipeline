import pdfplumber
import os
from pathlib import Path

# 1. Definición de la estructura de datos
# El PDF se espera en sources/05-cookbooks/ dentro de este repositorio.
fuente = "recetario-cocina-tradicional-ecuatoriana"
SOURCES_DIR = Path(__file__).resolve().parents[2] / "sources"
archivo_pdf = str(SOURCES_DIR / "05-cookbooks" / f"{fuente}.pdf")

# Carpeta de trabajo: aquí se guardan los .txt extraídos, que son la
# entrada de script_semántico.py.
WORK_DIR = Path(__file__).resolve().parents[2] / "work"
CARPETA_FUENTE = WORK_DIR / fuente

paginas_recetas = [
    {"sopa": "51 - 103 impares"},
    {"plato principal": "107 - 143 impares"},
    {"ensalada": "147 - 159 impares"},
    {"aderezo": "160 - 162 todos"},
    {"acompañamiento": "167 - 193 impares"},
    {"postre, bebidas y desabridos": "197 - 233 impares"},
    {"matambre o cucayos": "237 - 243 impares"},
    {"bebidas y tizanas": "246 - 252 todos"},
    {"tizanas": "253 - 255 todos"}
]

# 2. Función para interpretar las reglas de páginas (CORREGIDA)
def obtener_numeros_paginas(regla):
    partes = regla.split()
    inicio = int(partes[0])
    fin = int(partes[2])
    condicion = partes[3].lower() # "impares", "pares" o "todos"
    
    paginas = []
    for p in range(inicio, fin + 1):
        if condicion == "impares" and p % 2 != 0:
            paginas.append(p)
        elif condicion == "pares" and p % 2 == 0:
            paginas.append(p)
        elif condicion == "todos":
            paginas.append(p)
            
    return paginas

# 3. Proceso de Extracción por Categorías
def extraer_texto_pdf():
    # Crear la carpeta principal con el nombre de la fuente si no existe
    CARPETA_FUENTE.mkdir(parents=True, exist_ok=True)
    print(f"Carpeta de trabajo: {CARPETA_FUENTE}")
        
    try:
        # Abrimos el PDF una sola vez para procesar todo
        with pdfplumber.open(archivo_pdf) as pdf:
            
            # Iteramos sobre cada elemento (diccionario) en tu lista
            for item in paginas_recetas:
                # Obtenemos la categoría y la regla del diccionario
                categoria = list(item.keys())[0]
                regla = list(item.values())[0]
                
                # Formateamos el nombre del archivo (ej: "plato_principal.txt")
                nombre_archivo = categoria.replace(", ", "_").replace(" y ", "_").replace(" ", "_") + ".txt"
                ruta_archivo = os.path.join(fuente, nombre_archivo)
                
                print(f"Extrayendo y guardando: {categoria.upper()} -> {ruta_archivo}")
                
                # Abrimos/creamos el archivo .txt para esta categoría específica
                with open(ruta_archivo, 'w', encoding='utf-8') as txt_file:
                    
                    # 1. Nombre de la fuente al inicio
                    txt_file.write(f"Fuente: {fuente}\n")
                    
                    # 2. Separador de categoría (======)
                    txt_file.write(f"======\n")
                    txt_file.write(f"CATEGORÍA: {categoria.upper()}\n")
                    txt_file.write(f"======\n\n")
                    
                    paginas_objetivo = obtener_numeros_paginas(regla)
                    
                    # Iteramos sobre las páginas calculadas
                    for num_pagina in paginas_objetivo:
                        indice_pdf = num_pagina - 1  # Ajuste porque pdfplumber cuenta desde 0
                        
                        # Indicamos el número de página
                        txt_file.write(f"Página: {num_pagina}\n")
                        
                        try:
                            pagina = pdf.pages[indice_pdf]
                            texto = pagina.extract_text()
                            
                            if texto:
                                txt_file.write(texto + "\n")
                            else:
                                txt_file.write("[Página sin texto detectable o es una imagen]\n")
                                
                        except IndexError:
                            txt_file.write(f"[Error: La página {num_pagina} no existe en este PDF]\n")
                            
                        # 3. Separador de página (------)
                        txt_file.write("------\n")
                        
    except FileNotFoundError:
        print(f"\n¡Error! No se encontró el archivo '{archivo_pdf}'.")
        print("Asegúrate de que el PDF esté en la misma carpeta donde estás ejecutando este script.")
        return
        
    print(f"\n¡Listo! Revisa la carpeta '{fuente}'. Ahí tienes todos tus .txt separados y limpios.")

# Ejecutar el código
if __name__ == "__main__":
    extraer_texto_pdf()