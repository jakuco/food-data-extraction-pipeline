from pathlib import Path
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import io
# Rutas resueltas a partir de la ubicación de este fichero, para que el
# script funcione sin depender del directorio de trabajo actual.
DATA_DIR = Path(__file__).resolve().parents[2] / "data"

# Configuración de estilo
sns.set_theme(style="whitegrid")
plt.rcParams['figure.figsize'] = (10, 6)

def generar_graficos():
    # --- 1. CARGA DE DATOS CON PREPROCESAMIENTO ---
    
    # Homologación de Ingredientes (Recetas)
    df_match_ing = pd.read_csv('validación/homologacion_guia_recetas.csv')
    
    # Sensibilidad de Densidades
    df_sens = pd.read_csv(DATA_DIR / "reporte_sensibilidad_densidades.csv")
    
    # Métricas de Recetas (Manejo de secciones en el archivo)
    # Leemos solo la parte de "METRICAS GLOBALES"
    with open('validación/reporte_metricas.csv', 'r') as f:
        content = f.read()
    
    # Extraer sección Globales
    globales_str = content.split('=== METRICAS GLOBALES (escenario crudo) ===')[1].split('=== ERROR POR RECETA')[0].strip()
    df_met_global = pd.read_csv(io.StringIO(globales_str))
    
    # Extraer sección Error por Receta (Escenario Crudo)
    recetas_str = content.split('=== ERROR POR RECETA (escenario crudo — metrica oficial) ===')[1].split('=== ERROR POR RECETA (escenario cocido')[0].strip()
    df_recetas = pd.read_csv(io.StringIO(recetas_str))

    print("✅ Archivos cargados y procesados exitosamente.")

    # --- GRÁFICO 1: Procedencia de los Datos (Cascada) ---
    plt.figure()
    metodo_counts = df_match_ing['metodo'].value_counts()
    metodo_counts.plot(kind='pie', autopct='%1.1f%%', colors=sns.color_palette('pastel'))
    plt.title('Distribución de Métodos de Homologación (Ingredientes)')
    plt.ylabel('')
    plt.savefig('evidencia_1_cascada_metodos.png')
    
    # --- GRÁFICO 2: Incertidumbre vs Riesgo (Densidades) ---
    plt.figure()
    scatter = sns.scatterplot(data=df_sens, x='n_matcheados', y='incertidumbre_pct', 
                               size='n_total', hue='nivel_riesgo', sizes=(100, 1000), alpha=0.7)
    plt.title('Análisis de Incertidumbre y Riesgo por Categoría de Alimento')
    plt.xlabel('Número de Alimentos con Datos Reales (Matches)')
    plt.ylabel('Incertidumbre Relativa (%)')
    plt.legend(bbox_to_anchor=(1.05, 1), loc='upper left')
    plt.tight_layout()
    plt.savefig('evidencia_2_riesgo_incertidumbre.png')

    # --- GRÁFICO 3: Error Medio por Macronutriente ---
    plt.figure()
    # Limpiar nombres para el gráfico
    df_met_global['Macronutriente'] = df_met_global['Macronutriente'].str.replace('_', ' ')
    sns.barplot(data=df_met_global, x='Macronutriente', y='Error_medio_%', palette='viridis')
    plt.axhline(40, ls='--', color='red', label='Umbral de Referencia')
    plt.title('Error Porcentual Medio de Predicción Nutricional')
    plt.ylabel('Error Medio (%)')
    plt.savefig('evidencia_3_precision_macros.png')

    # --- GRÁFICO 4: Calidad de Recetas y Tipos de Error ---
    fig, ax = plt.subplots(1, 2, figsize=(16, 6))
    
    # Subgráfico A: Ingredientes Matcheados
    df_recetas['Ingredientes_matched'].value_counts().head(10).plot(kind='barh', ax=ax[0], color='skyblue')
    ax[0].set_title('Cantidad de Ingredientes Matcheados por Receta')
    ax[0].set_xlabel('Número de Recetas')
    
    # Subgráfico B: Errores de Energía (categorizado por rango)
    df_recetas['Err_Energia_%'] = pd.to_numeric(df_recetas['Err_Energia_%'], errors='coerce')
    energia_bins = pd.cut(df_recetas['Err_Energia_%'], bins=[0, 20, 40, 60, 100, 500], 
                          labels=['0-20%', '20-40%', '40-60%', '60-100%', '>100%'])
    energia_bins.value_counts().sort_index().plot(kind='bar', ax=ax[1], color='salmon')
    ax[1].set_title('Distribución de Errores Energéticos (Escenario Crudo)')
    ax[1].set_ylabel('Número de Recetas')
    ax[1].set_xlabel('Rango de Error (%)')
    
    plt.tight_layout()
    plt.savefig('evidencia_4_analisis_errores.png')

    print("🚀 ¡Gráficos generados! Revisa los archivos .png en tu carpeta.")

if __name__ == "__main__":
    generar_graficos()