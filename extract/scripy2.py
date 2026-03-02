import pdfplumber
import pandas as pd
import numpy as np
import re

archivo_pdf = 'tabla de composición de alimentos SAN FRANCISCO (1).pdf'
archivo_salida = 'datos_finales_simple.xlsx'

# --- TU CONFIGURACIÓN DE LÍNEAS (La que te funcionó) ---
salto = 27.5
inicio_nutrientes = 262

# Ajusté ligeramente la primera línea a 40 para intentar atrapar mejor la Fuente
# Si sigue fallando, la lógica de abajo lo arreglará
lineas_verticales = [40, 68, 160, 262] 
for i in range(23): 
    lineas_verticales.append(inicio_nutrientes + (salto * i))

nombres_columnas = [
    "Fuente", "Alimento", "Nombre Ingles", 
    "Energia", "Proteina", "Grasa", "Carbohidratos", "Fibra", 
    "AGS", "AGM", "AGP", "Colesterol", 
    "Calcio", "Fosforo", "Potasio", "Hierro", "Sodio", "Zinc",
    "Vitamina C", "Vitamina A", "Folatos", "Vitamina B12"
]

data_rows = []

print(f"Procesando {archivo_pdf}...")

with pdfplumber.open(archivo_pdf) as pdf:
    
    config_tabla = {
        "vertical_strategy": "explicit",
        "explicit_vertical_lines": lineas_verticales,
        "horizontal_strategy": "text", 
        "intersection_y_tolerance": 12,
    }
    
    for i, pagina in enumerate(pdf.pages):
        
        # Tu filtro de páginas
        if i >= 10 and i < 69 and i not in [19, 25, 30, 33, 39, 42, 46, 50, 55, 61]:
            print(f"Procesando página {i+1}...")
            
            # Recorte (Crop)
            caja_recorte = (0, 70, pagina.width, pagina.height - 60)
            pagina_recortada = pagina.within_bbox(caja_recorte)
            
            # Extraer tabla DIRECTAMENTE (Tu método confiable)
            tabla = pagina_recortada.extract_table(config_tabla)
            
            if tabla:
                for fila in tabla:
                    # Limpieza básica inicial
                    fila_limpia = [str(c).replace('\n', ' ').strip() if c else "" for c in fila]
                    
                    # Filtros de basura
                    if len(fila_limpia) < 4: continue
                    val_energia = fila_limpia[3] # Columna energía
                    if not val_energia or "Energia" in val_energia or "Kcal" in val_energia:
                        continue
                    
                    data_rows.append(fila_limpia)

# --- FASE DE ARREGLO (AQUÍ ESTÁ LA MAGIA) ---
if data_rows:
    df = pd.DataFrame(data_rows)
    
    # Ajustar columnas
    if df.shape[1] > len(nombres_columnas):
        df = df.iloc[:, :len(nombres_columnas)]
    while df.shape[1] < len(nombres_columnas):
        df[df.shape[1]] = ""
    
    df.columns = nombres_columnas
    
    # --- LÓGICA DE CORRECCIÓN DE NOMBRES ---
    def corregir_fila(row):
        fuente = row['Fuente']
        alimento = row['Alimento']
        
        # 1. Limpieza agresiva de espacios (quita dobles espacios)
        alimento = re.sub(r'\s+', ' ', alimento).strip()
        fuente = re.sub(r'\s+', ' ', fuente).strip()
        
        # 2. Si Fuente está vacía, buscar si se pegó al Alimento
        if not fuente and alimento:
            # Regex: Si empieza con número (ej: "2 Arroz")
            match = re.match(r"^(\d+)\s+(.*)", alimento)
            if match:
                return match.group(1), match.group(2) # Nueva Fuente, Nuevo Alimento
            elif alimento.isdigit():
                return alimento, "" # Era solo un número
        
        # 3. Quitar duplicados visuales tipo "Arroz Arroz"
        # (Esto pasa mucho con extract_table en celdas multilínea)
        words = alimento.split()
        mitad = len(words) // 2
        if mitad > 0 and words[:mitad] == words[mitad:]:
            alimento = " ".join(words[:mitad])
            
        return fuente, alimento

    # Aplicamos la corrección a las dos columnas problemáticas
    df[['Fuente', 'Alimento']] = df.apply(lambda x: pd.Series(corregir_fila(x)), axis=1)
    
    # Limpieza final de la columna Inglés también
    df['Nombre Ingles'] = df['Nombre Ingles'].apply(lambda x: re.sub(r'\s+', ' ', str(x)).strip())

    df.to_excel(archivo_salida, index=False)
    print(f"¡Éxito! Archivo guardado: {archivo_salida}")
    print(df[['Fuente', 'Alimento', 'Energia']].head())
else:
    print("No se encontraron datos.")