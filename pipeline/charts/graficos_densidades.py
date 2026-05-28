import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import os

# Configuración estética para tesis
sns.set_theme(style="whitegrid", palette="muted")
plt.rcParams['figure.figsize'] = (12, 7)
plt.rcParams['font.size'] = 10

def generar_evidencias_densidades():
    # Definir rutas a la carpeta data
    path_sens = os.path.join('data', 'reporte_sensibilidad_densidades.csv')
    path_homol = os.path.join('data', 'homologacion_densidades.csv')

    # 1. Cargar los datos
    try:
        df_sens = pd.read_csv(path_sens)
        df_homol = pd.read_csv(path_homol)
        print("✅ Datos cargados desde la carpeta /data.")
    except FileNotFoundError as e:
        print(f"❌ Error: No se encontraron los archivos en la ruta especificada. {e}")
        return

    # --- GRÁFICO 1: ORIGEN DE LAS DENSIDADES ---
    plt.figure(figsize=(10, 6))
    orden_metodos = ['USFQ-ES', 'USFQ-EN', 'GABAS-ES', 'FAO-EN', 'Imputado']
    metodos_presentes = [m for m in orden_metodos if m in df_homol['metodo'].unique()]
    
    counts = df_homol['metodo'].value_counts()
    plt.pie([counts.get(m, 0) for m in metodos_presentes], 
            labels=metodos_presentes, 
            autopct='%1.1f%%', 
            startangle=140, 
            colors=sns.color_palette("viridis", len(metodos_presentes)),
            explode=[0.05]*len(metodos_presentes))
    plt.title('Evidencia 1: Procedencia de Datos de Densidad (Efecto Cascada)', fontsize=14, pad=20)
    plt.savefig('densidad_1_procedencia.png', bbox_inches='tight')

    # --- GRÁFICO 2: INCERTIDUMBRE VS COBERTURA (MATRIZ DE RIESGO) ---
    plt.figure(figsize=(12, 8))
    
    # CORRECCIÓN AQUÍ: Se añade el color para 'Sin datos suficientes'
    paleta_riesgo = {
        'Bajo': 'green', 
        'Moderado': 'orange', 
        'Alto': 'red', 
        'Sin datos suficientes': 'gray'  # <--- Esta es la clave faltante
    }

    bubble = sns.scatterplot(data=df_sens, x='n_matcheados', y='incertidumbre_pct', 
                            size='n_total', hue='nivel_riesgo', 
                            sizes=(100, 1500), alpha=0.6, 
                            palette=paleta_riesgo)
    
    # Anotaciones inteligentes (solo si hay datos para evitar errores)
    for i in range(df_sens.shape[0]):
        if df_sens.incertidumbre_pct[i] > 30 or df_sens.n_matcheados[i] > 30:
            plt.text(df_sens.n_matcheados[i]+0.5, df_sens.incertidumbre_pct[i], 
                     df_sens.categoria[i], fontsize=9, alpha=0.8)

    plt.axhline(15, ls='--', color='gray', alpha=0.5, label='Límite Riesgo Bajo')
    plt.axhline(35, ls='--', color='red', alpha=0.5, label='Límite Riesgo Alto')
    plt.title('Evidencia 2: Análisis de Incertidumbre Relativa por Subcategoría', fontsize=14)
    plt.xlabel('Número de Alimentos con Medición Real (n_matcheados)')
    plt.ylabel('Incertidumbre del Promedio (%)')
    plt.legend(title='Nivel de Riesgo', bbox_to_anchor=(1.05, 1), loc='upper left')
    plt.savefig('densidad_2_riesgo_incertidumbre.png', bbox_inches='tight')

    # --- GRÁFICO 3: DISPERSIÓN DE DENSIDADES ---
    plt.figure(figsize=(12, 10))
    top_cats = df_homol['categoria_analisis'].value_counts().nlargest(10).index
    df_filtered = df_homol[df_homol['categoria_analisis'].isin(top_cats)]
    
    sns.boxplot(data=df_filtered, y='categoria_analisis', x='densidad_final_g_ml', palette='Set3')
    plt.title('Evidencia 3: Variabilidad de la Densidad por Grupo de Alimentos', fontsize=14)
    plt.xlabel('Densidad (g/mL)')
    plt.ylabel('Categoría de Análisis')
    plt.savefig('densidad_3_dispersion_grupos.png', bbox_inches='tight')

    print("🚀 ¡Gráficos de densidades generados con éxito!")

if __name__ == "__main__":
    generar_evidencias_densidades()