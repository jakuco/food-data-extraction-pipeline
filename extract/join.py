
import pandas as pd

# --- CONFIGURACIÓN DE NOMBRES DE ARCHIVO ---
# Asegúrate de que estos archivos existan en tu carpeta
# 1. El archivo que tiene los NÚMEROS bien extraídos (Tu primer script)
archivo_numeros = 'datos_nutrientes.xlsx' 

# 2. El archivo que tiene los NOMBRES bien extraídos (El script de "divide y vencerás")
# Si no lo tienes, ejecuta el script de 'Divide y Vencerás' y guárdalo con este nombre
archivo_nombres = 'datos_nombres.xlsx'

archivo_salida = 'datos_maestros_fusionados.xlsx'

print("Cargando archivos")


try:
    # Cargar los datos
    #df_num = pd.read_csv('datos_nutrientes.csv', sep=';', encoding='latin1')
    df_nom = pd.read_csv('datos_nombres.csv', sep=';', decimal=',', encoding='latin1')
    df_num = pd.read_csv('datos_nutrientes.csv', sep=';', decimal=',', encoding='latin1')
    
    #df_num = pd.read_excel(archivo_numeros, engine='openpyxl')
    #df_nom = pd.read_excel(archivo_nombres, engine='openpyxl')
    
    print(df_num)
    print(df_nom)
    
    print(f"Filas en Numeros: {len(df_num)}")
    print(f"Filas en Nombres: {len(df_nom)}")

    # Validación de seguridad
    if len(df_num) != len(df_nom):
        print("ADVERTENCIA: Los archivos tienen diferente cantidad de filas.")
        print("Se intentará fusionar por índice, pero revisa si hay desalineación.")
        # Opcional: Recortar al más pequeño para evitar errores
        min_len = min(len(df_num), len(df_nom))
        df_num = df_num.iloc[:min_len]
        df_nom = df_nom.iloc[:min_len]

    # --- SELECCIÓN DE COLUMNAS ---
    
    # Del archivo de NOMBRES queremos: Fuente, Alimento, Nombre Ingles
    # Asegúrate de que los nombres de columnas coincidan con tu Excel
    cols_texto = ['Fuente', 'Alimento', 'Nombre Ingles']
    
    # Verifica si las columnas existen, si no, intenta buscarlas por índice
    parte_texto = pd.DataFrame()
    
    # Estrategia robusta: Si las columnas tienen nombres raros, usamos índices
    # Asumimos que las primeras 3 columnas son Fuente, Alimento, Ingles
    try:
        parte_texto = df_nom[cols_texto]
    except KeyError:
        print("No se encontraron las columnas por nombre en el archivo de nombres.")
        print("Usando las 3 primeras columnas por índice...")
        parte_texto = df_nom.iloc[:, :3]
        parte_texto.columns = cols_texto

    # Del archivo de NÚMEROS queremos: Todo MENOS las primeras 3 (que son los textos feos)
    # Asumimos que desde la columna 3 en adelante son los nutrientes
    parte_numeros = df_num.iloc[:, 3:]
    
    # --- FUSIÓN ---
    # Concatenamos horizontalmente (axis=1)
    df_final = pd.concat([parte_texto.reset_index(drop=True), parte_numeros.reset_index(drop=True)], axis=1)

    # --- LIMPIEZA FINAL DE LO QUE NO QUIERES ---
    # Ejemplo: Eliminar filas donde no haya Alimento o Energía
    # df_final = df_final.dropna(subset=['Alimento'])
    
    df_final.to_csv("")
    
    # Guardar
    df_final.to_excel(archivo_salida, index=False)
    
    print(f"\n¡Éxito! Archivos fusionados en: {archivo_salida}")
    print("Vista previa:")
    print(df_final.head())

except FileNotFoundError as e:
    print(f"Error: No se encontró uno de los archivos. {e}")
except Exception as e:
    print(f"Ocurrió un error inesperado: {e}")