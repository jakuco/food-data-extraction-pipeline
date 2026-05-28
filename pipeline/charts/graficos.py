import json
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import seaborn as sns
import numpy as np
import os
from math import pi
from pathlib import Path
from collections import defaultdict, Counter

# ==========================================
# 1. CONFIGURACIÓN VISUAL ACADÉMICA
# ==========================================
sns.set_theme(style="whitegrid", palette="muted")
plt.rcParams['figure.figsize'] = (10, 6)
SCRIPT_DIR = Path(__file__).parent
PIPELINE_DIR = SCRIPT_DIR.parent
OUTPUT_FOLDER   = SCRIPT_DIR / 'graficos_recetas_salida'
FOLDER_CRUDO    = OUTPUT_FOLDER / 'crudo'
FOLDER_COCIDO   = OUTPUT_FOLDER / 'cocido'
FOLDER_COMP     = OUTPUT_FOLDER / 'comparacion'
FOLDER_DENS     = OUTPUT_FOLDER / 'densidades'

for folder in [FOLDER_CRUDO, FOLDER_COCIDO, FOLDER_COMP, FOLDER_DENS]:
    folder.mkdir(parents=True, exist_ok=True)

# ==========================================
# 2. CARGA DE DATOS DESDE JSON
# ==========================================
def cargar_datos_json():
    print("📂 Cargando datos desde macros_por_receta.json...")
    json_path = PIPELINE_DIR / 'validación' / 'macros_por_receta.json'
    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    recipes_all = data['recipes']

    # Excluir recetas que tengan al menos un ingrediente con fuente 'csv_unidades'
    # ya que esas conversiones no son rigurosas
    excluidas = [
        r for r in recipes_all
        if any(i['conversion_fuente'] == 'csv_unidades' for i in r['ingredients_breakdown'])
    ]
    recipes = [
        r for r in recipes_all
        if not any(i['conversion_fuente'] == 'csv_unidades' for i in r['ingredients_breakdown'])
    ]

    print(f"  ⚠️  Recetas excluidas por csv_unidades ({len(excluidas)}):")
    for r in excluidas:
        ings = [i['ingredient'] for i in r['ingredients_breakdown'] if i['conversion_fuente'] == 'csv_unidades']
        print(f"       ID {r['recipe_id']:2d} — {r['title']} → {', '.join(ings)}")
    print(f"  ✅  Recetas válidas para análisis: {len(recipes)}")

    rows_crudo = []
    rows_cocido = []

    for r in recipes:
        base = {
            'ID':       r['recipe_id'],
            'Titulo':   r['title'],
            'Porciones': r['portions'],
            'Ingredientes_matched': r['match_coverage']['matched'],
            'Ingredientes_total':   r['match_coverage']['total'],
        }

        # --- Escenario crudo ---
        err = r.get('errors', {})
        pred = r.get('predicted_nutrition', {})
        gt   = r.get('ground_truth', {})
        row_c = {**base,
            'Pred_Energia':  pred.get('energy_kcal'),
            'GT_Energia':    gt.get('energy_kcal'),
            'Err_Energia_%': err.get('energy_kcal'),
            'Pred_Proteina': pred.get('protein_g'),
            'GT_Proteina':   gt.get('protein_g'),
            'Err_Proteina_%':err.get('protein_g'),
            'Pred_Grasa':    pred.get('fat_g'),
            'GT_Grasa':      gt.get('fat_g'),
            'Err_Grasa_%':   err.get('fat_g'),
            'Pred_CHO':      pred.get('cho_g'),
            'GT_CHO':        gt.get('cho_g'),
            'Err_CHO_%':     err.get('cho_g'),
            'Pred_Sodio':    pred.get('na_mg'),
            'GT_Sodio':      gt.get('na_mg'),
            'Err_Sodio_%':   err.get('na_mg'),
        }
        rows_crudo.append(row_c)

        # --- Escenario cocido ---
        err_co = r.get('errors_cocido', {})
        pred_co = r.get('predicted_nutrition_cocido', {})
        if err_co:
            row_co = {**base,
                # Columnas con sufijo (compatibilidad con R5/R9)
                'Pred_Energia_cocido':   pred_co.get('energy_kcal'),
                'Err_Energia_cocido_%':  err_co.get('energy_kcal'),
                'Pred_Proteina_cocido':  pred_co.get('protein_g'),
                'Err_Proteina_cocido_%': err_co.get('protein_g'),
                'Pred_Grasa_cocido':     pred_co.get('fat_g'),
                'Err_Grasa_cocido_%':    err_co.get('fat_g'),
                'Pred_CHO_cocido':       pred_co.get('cho_g'),
                'Err_CHO_cocido_%':      err_co.get('cho_g'),
                'Pred_Sodio_cocido':     pred_co.get('na_mg'),
                'Err_Sodio_cocido_%':    err_co.get('na_mg'),
                'Mejora_energia_pp': (err.get('energy_kcal', 0) - err_co.get('energy_kcal', 0)),
                # Columnas sin sufijo (alias para reusar funciones de crudo)
                'Pred_Energia':  pred_co.get('energy_kcal'),
                'Err_Energia_%': err_co.get('energy_kcal'),
                'GT_Energia':    gt.get('energy_kcal'),
                'Pred_Proteina': pred_co.get('protein_g'),
                'Err_Proteina_%':err_co.get('protein_g'),
                'GT_Proteina':   gt.get('protein_g'),
                'Pred_Grasa':    pred_co.get('fat_g'),
                'Err_Grasa_%':   err_co.get('fat_g'),
                'GT_Grasa':      gt.get('fat_g'),
                'Pred_CHO':      pred_co.get('cho_g'),
                'Err_CHO_%':     err_co.get('cho_g'),
                'GT_CHO':        gt.get('cho_g'),
                'Pred_Sodio':    pred_co.get('na_mg'),
                'Err_Sodio_%':   err_co.get('na_mg'),
                'GT_Sodio':      gt.get('na_mg'),
            }
            rows_cocido.append(row_co)

    df_crudo  = pd.DataFrame(rows_crudo)
    df_cocido = pd.DataFrame(rows_cocido)

    # Cargar homologación (sigue siendo CSV porque tiene columna 'metodo')
    csv_path = PIPELINE_DIR / 'validación' / 'homologacion_guia_recetas.csv'
    df_match = pd.read_csv(csv_path)

    # Cargar sensibilidad (sigue siendo CSV)
    sens_path = PIPELINE_DIR / 'data' / 'reporte_sensibilidad_densidades.csv'
    df_sens = None
    if sens_path.exists():
        df_sens = pd.read_csv(sens_path)

    # Cargar baseline de densidades
    sens_bl_path  = PIPELINE_DIR / 'data' / 'reporte_sensibilidad_densidades_baseline.csv'
    match_bl_path = PIPELINE_DIR / 'data' / 'homologacion_densidades_baseline.csv'
    df_sens_bl  = pd.read_csv(sens_bl_path)  if sens_bl_path.exists()  else None
    df_match_bl = pd.read_csv(match_bl_path) if match_bl_path.exists() else None
    if df_sens_bl  is not None: print(f"  ✅ Sensibilidad baseline cargada ({len(df_sens_bl)} categorías)")
    if df_match_bl is not None: print(f"  ✅ Homologación baseline cargada ({len(df_match_bl)} ingredientes)")

    # Cargar medium de densidades
    sens_md_path  = PIPELINE_DIR / 'data' / 'reporte_sensibilidad_densidades_medium.csv'
    match_md_path = PIPELINE_DIR / 'data' / 'homologacion_densidades_medium.csv'
    df_sens_md  = pd.read_csv(sens_md_path)  if sens_md_path.exists()  else None
    df_match_md = pd.read_csv(match_md_path) if match_md_path.exists() else None
    if df_sens_md  is not None: print(f"  ✅ Sensibilidad medium cargada ({len(df_sens_md)} categorías)")
    if df_match_md is not None: print(f"  ✅ Homologación medium cargada ({len(df_match_md)} ingredientes)")

    print(f"  ✅ {len(df_crudo)} recetas cargadas (crudo)")
    print(f"  ✅ {len(df_cocido)} recetas cargadas (cocido)")
    return data, df_crudo, df_cocido, df_match, df_sens, df_sens_bl, df_match_bl, df_sens_md, df_match_md


# ==========================================
# 3. CLASIFICADOR MAPE
# ==========================================
COLS_ERROR_CRUDO = ['Err_Energia_%', 'Err_Proteina_%', 'Err_Grasa_%', 'Err_CHO_%', 'Err_Sodio_%']
NUTRIENTES_LABEL = ['Energía', 'Proteína', 'Grasa', 'Carbohidratos', 'Sodio']
COLORES_CAT = {
    'excelente':  '#2ecc71',
    'bueno':      '#3498db',
    'moderado':   '#f1c40f',
    'estructural':'#e74c3c'
}

def clasificar_estado(mape):
    if mape < 10:   return 'excelente'
    elif mape < 25: return 'bueno'
    elif mape < 50: return 'moderado'
    else:           return 'estructural'


# ==========================================
# 4. GRÁFICOS R1–R6 (originales, refactorizados al JSON)
# ==========================================

# ==========================================
# 4. GRÁFICOS COMBINADOS (crudo + cocido en una figura)
# ==========================================


def _preparar_df(df):
    """Calcula MAPE, Estado, MAE y RMSE por nutriente sobre cualquier df."""
    df = df.copy()
    COLS_MACRO = ['Err_Energia_%','Err_Proteina_%','Err_Grasa_%','Err_CHO_%']
    df['MAPE']   = df[COLS_MACRO].mean(axis=1)
    df['Estado'] = df['MAPE'].apply(clasificar_estado)
    for nombre, cp, cg in [
        ('Energía','Pred_Energia','GT_Energia'),
        ('Proteína','Pred_Proteina','GT_Proteina'),
        ('Grasa','Pred_Grasa','GT_Grasa'),
        ('Carbohidratos','Pred_CHO','GT_CHO'),
        ('Sodio','Pred_Sodio','GT_Sodio'),
    ]:
        df[f'MAE_{nombre}']  = (df[cp] - df[cg]).abs()
        df[f'RMSE_{nombre}'] = (df[cp] - df[cg]).pow(2).apply(np.sqrt)
    return df


UMBRALES_MAE = {
    'Energía':       {'excelente': 50,  'bueno': 120, 'moderado': 250},
    'Proteína':      {'excelente': 2,   'bueno': 6,   'moderado': 15},
    'Grasa':         {'excelente': 1.5, 'bueno': 4,   'moderado': 10},
    'Carbohidratos': {'excelente': 5,   'bueno': 15,  'moderado': 35},
}
UNIDADES = {'Energía':'kcal','Proteína':'g','Grasa':'g','Carbohidratos':'g','Sodio':'mg'}
CATS     = ['excelente','bueno','moderado','estructural']
NUTS4    = ['Energía','Proteína','Grasa','Carbohidratos']
NUTS5    = NUTS4 + ['Sodio']
COL_ERR  = {'Energía':'Err_Energia_%','Proteína':'Err_Proteina_%',
             'Grasa':'Err_Grasa_%','Carbohidratos':'Err_CHO_%','Sodio':'Err_Sodio_%'}

def _clas_mae(v, nom):
    u = UMBRALES_MAE[nom]
    if v < u['excelente']: return 'excelente'
    elif v < u['bueno']:   return 'bueno'
    elif v < u['moderado']:return 'moderado'
    else:                  return 'estructural'


# ─────────────────────────────────────────────────────────────
# FUNCIÓN ÚNICA: genera R2–R12 para UN solo DataFrame
# Carpeta y sufijo de título se pasan como parámetros
# ─────────────────────────────────────────────────────────────
def generar_r2_r12(df, carpeta, escenario, data, recipes_validas):
    """
    df        : DataFrame ya preparado con _preparar_df()
    carpeta   : Path donde guardar los archivos
    escenario : string para títulos ('Crudo', 'Cocido (FAO)')
    """
    n = len(df)

    def _barh_simple(ax, col_estado, cats, n):
        conteo = df[col_estado].value_counts().reindex(cats).fillna(0).astype(int)
        conteo = conteo.sort_values(ascending=True)
        conteo.plot(kind='barh', color=[COLORES_CAT[c] for c in conteo.index],
                    edgecolor='black', ax=ax)
        ax.set_xlim(0, n + 4)
        ax.set_xlabel('N° recetas', fontsize=9)
        for i, v in enumerate(conteo):
            ax.text(v + 0.2, i, f'{v} ({v/n*100:.0f}%)', va='center', fontsize=9, fontweight='bold')

    def _barh_mae_rmse(ax, col_mae, nombre, cats, n, metrica):
        estado = df[col_mae].apply(lambda v: _clas_mae(v, nombre))
        conteo = estado.value_counts().reindex(cats).fillna(0).astype(int)
        conteo = conteo.sort_values(ascending=True)
        conteo.plot(kind='barh', color=[COLORES_CAT[c] for c in conteo.index],
                    edgecolor='black', ax=ax)
        ax.set_xlim(0, n + 4)
        ax.set_xlabel('N° recetas', fontsize=9)
        for i, v in enumerate(conteo):
            ax.text(v + 0.2, i, f'{v} ({v/n*100:.0f}%)', va='center', fontsize=9, fontweight='bold')
        u = UMBRALES_MAE[nombre]; un = UNIDADES[nombre]
        txt = (f"Umbrales {metrica} ({un}):\n• Excelente: <{u['excelente']}\n"
               f"• Bueno: {u['excelente']}–{u['bueno']}\n"
               f"• Moderado: {u['bueno']}–{u['moderado']}\n• Estructural: ≥{u['moderado']}")
        ax.text(0.97, 0.05, txt, transform=ax.transAxes, fontsize=7,
                va='bottom', ha='right', bbox=dict(boxstyle='round', facecolor='white', alpha=0.85))

    umbrales_mape = ("Umbrales MAPE:\n• Excelente: <10%\n• Bueno: 10–24.9%\n"
                     "• Moderado: 25–49.9%\n• Estructural: ≥50%")

    # ------ R2a: MAPE por nutriente (1×4) ------
    fig, axes = plt.subplots(1, 4, figsize=(20, 6))
    for col, nombre in enumerate(NUTS4):
        estado = df[COL_ERR[nombre]].apply(clasificar_estado)
        conteo = estado.value_counts().reindex(CATS).fillna(0).astype(int)
        conteo = conteo.sort_values(ascending=True)
        conteo.plot(kind='barh', color=[COLORES_CAT[c] for c in conteo.index],
                    edgecolor='black', ax=axes[col])
        axes[col].set_title(nombre, fontsize=11, fontweight='bold')
        axes[col].set_xlabel('N° recetas', fontsize=9)
        axes[col].set_xlim(0, n + 4)
        for i, v in enumerate(conteo):
            axes[col].text(v + 0.2, i, f'{v} ({v/n*100:.0f}%)', va='center', fontsize=8, fontweight='bold')
        if col == 0:
            axes[col].text(0.97, 0.05, umbrales_mape, transform=axes[col].transAxes,
                           fontsize=7, va='bottom', ha='right',
                           bbox=dict(boxstyle='round', facecolor='white', alpha=0.85))
    fig.suptitle(f'R2a: Confiabilidad por Nutriente — MAPE ({escenario}, n={n})',
                 fontsize=13, fontweight='bold')
    plt.tight_layout()
    plt.savefig(carpeta / 'R2a_mape_por_nutriente_crudo_cocido.png', bbox_inches='tight')
    plt.close()

    # ------ R2b: MAPE global (1 gráfico) ------
    fig, ax = plt.subplots(figsize=(9, 5))
    _barh_simple(ax, 'Estado', CATS, n)
    ax.text(0.97, 0.05, umbrales_mape, transform=ax.transAxes, fontsize=9,
            va='bottom', ha='right', bbox=dict(boxstyle='round', facecolor='white', alpha=0.9))
    ax.set_title(f'R2b: Confiabilidad Global — MAPE ({escenario}, n={n})', fontsize=13, fontweight='bold')
    plt.tight_layout()
    plt.savefig(carpeta / 'R2b_mape_global_crudo_cocido.png', bbox_inches='tight')
    plt.close()

    # ------ R3a: MAE por nutriente (1×4) ------
    for nombre in NUTS4:
        df[f'MAE_{nombre}_norm'] = df[f'MAE_{nombre}'] / UMBRALES_MAE[nombre]['moderado']
    df['MAE_global_norm'] = df[[f'MAE_{n}_norm' for n in NUTS4]].mean(axis=1)
    df['Estado_MAE'] = df['MAE_global_norm'].apply(clasificar_estado)

    fig, axes = plt.subplots(1, 4, figsize=(20, 6))
    for col, nombre in enumerate(NUTS4):
        _barh_mae_rmse(axes[col], f'MAE_{nombre}', nombre, CATS, n, 'MAE')
        axes[col].set_title(nombre, fontsize=11, fontweight='bold')
    fig.suptitle(f'R3a: Confiabilidad por Nutriente — MAE ({escenario}, n={n})',
                 fontsize=13, fontweight='bold')
    plt.tight_layout()
    plt.savefig(carpeta / 'R3a_mae_por_nutriente_crudo_cocido.png', bbox_inches='tight')
    plt.close()

    # ------ R3b: MAE global (1 gráfico) ------
    fig, ax = plt.subplots(figsize=(9, 5))
    _barh_simple(ax, 'Estado_MAE', CATS, n)
    ax.set_title(f'R3b: Confiabilidad Global — MAE normalizado ({escenario}, n={n})',
                 fontsize=13, fontweight='bold')
    plt.tight_layout()
    plt.savefig(carpeta / 'R3b_mae_global_crudo_cocido.png', bbox_inches='tight')
    plt.close()

    # ------ R4a: RMSE por nutriente (1×4) ------
    for nombre in NUTS4:
        df[f'RMSE_{nombre}_norm'] = df[f'RMSE_{nombre}'] / UMBRALES_MAE[nombre]['moderado']
    df['RMSE_global_norm'] = df[[f'RMSE_{n}_norm' for n in NUTS4]].mean(axis=1)
    df['Estado_RMSE'] = df['RMSE_global_norm'].apply(clasificar_estado)

    fig, axes = plt.subplots(1, 4, figsize=(20, 6))
    for col, nombre in enumerate(NUTS4):
        _barh_mae_rmse(axes[col], f'RMSE_{nombre}', nombre, CATS, n, 'RMSE')
        axes[col].set_title(nombre, fontsize=11, fontweight='bold')
    fig.suptitle(f'R4a: Confiabilidad por Nutriente — RMSE ({escenario}, n={n})',
                 fontsize=13, fontweight='bold')
    plt.tight_layout()
    plt.savefig(carpeta / 'R4a_rmse_por_nutriente_crudo_cocido.png', bbox_inches='tight')
    plt.close()

    # ------ R4b: RMSE global (1 gráfico) ------
    fig, ax = plt.subplots(figsize=(9, 5))
    _barh_simple(ax, 'Estado_RMSE', CATS, n)
    ax.set_title(f'R4b: Confiabilidad Global — RMSE normalizado ({escenario}, n={n})',
                 fontsize=13, fontweight='bold')
    plt.tight_layout()
    plt.savefig(carpeta / 'R4b_rmse_global_crudo_cocido.png', bbox_inches='tight')
    plt.close()

    # ------ R3_MAPE/MAE/RMSE: Error medio por nutriente (barras) ------
    COLS_ERR5 = ['Err_Energia_%','Err_Proteina_%','Err_Grasa_%','Err_CHO_%','Err_Sodio_%']
    for metrica, color, unid_label in [
        ('MAPE', '#e67e22', '%'),
        ('MAE',  '#2980b9', 'unidades'),
        ('RMSE', '#8e44ad', 'unidades'),
    ]:
        if metrica == 'MAPE':
            vals = df[COLS_ERR5].mean().values
        else:
            vals = [df[f'{metrica}_{n}'].mean() for n in NUTS5]
        fig, ax = plt.subplots(figsize=(12, 6))
        bars = ax.barh(NUTS5, vals, color=color, edgecolor='black', alpha=0.85)
        ax.set_xlabel(f'{metrica} ({unid_label})', fontsize=12)
        ax.set_title(f'R3_{metrica}: Error Medio por Nutriente — {escenario}', fontsize=14)
        xmax = max(vals)
        for bar, v, nom in zip(bars, vals, NUTS5):
            unidad = UNIDADES.get(nom, '')
            label = f'{v:.1f}%' if metrica == 'MAPE' else f'{v:.2f} {unidad}'
            ax.text(v + xmax * 0.01, bar.get_y() + bar.get_height()/2,
                    label, va='center', fontsize=9, fontweight='bold')
        plt.tight_layout()
        plt.savefig(carpeta / f'R3_{metrica}_crudo_cocido.png', bbox_inches='tight')
        plt.close()

    # ------ R4_MAPE/MAE/RMSE: Heatmaps top 15 ------
    COLS_MACRO = ['Err_Energia_%','Err_Proteina_%','Err_Grasa_%','Err_CHO_%']
    for metrica, cmap, label in [
        ('MAPE',  'Reds',    '%'),
        ('MAE',   'Blues',   'unidades'),
        ('RMSE',  'Purples', 'unidades'),
    ]:
        if metrica == 'MAPE':
            df['_score'] = df[COLS_MACRO].mean(axis=1)
            cols_h = ['Err_Energia_%','Err_Proteina_%','Err_Grasa_%','Err_CHO_%','Err_Sodio_%']
        else:
            cols_h = [f'{metrica}_{n}' for n in NUTS5]
            df['_score'] = df[[f'{metrica}_{n}' for n in NUTS4]].mean(axis=1)
        top = df.sort_values('_score', ascending=False).head(15)
        df_h = top.set_index('Titulo')[cols_h]
        df_h.columns = NUTS5
        vmax = 150 if metrica == 'MAPE' else None
        plt.figure(figsize=(14, 9))
        sns.heatmap(df_h, annot=True, cmap=cmap, fmt='.1f', vmin=0, vmax=vmax,
                    cbar_kws={'label': f'{metrica} ({label})'}, linewidths=0.5)
        plt.title(f'R4_{metrica}: Heatmap Top 15 recetas — {escenario}', fontsize=14)
        plt.xlabel('Nutriente', fontsize=12); plt.ylabel('')
        plt.tight_layout()
        plt.savefig(carpeta / f'R4_{metrica}_heatmap_crudo_cocido.png', bbox_inches='tight')
        plt.close()

    # ------ R7: Barras Predicción vs GT Energía ------
    titulos = df['Titulo'].str[:22]
    x = np.arange(len(df)); w = 0.35
    fig, ax = plt.subplots(figsize=(16, 7))
    ax.bar(x - w/2, df['Pred_Energia'], w, label='Predicción', color='#3498db', alpha=0.85, edgecolor='black', linewidth=0.5)
    ax.bar(x + w/2, df['GT_Energia'],   w, label='Ground Truth', color='#e74c3c', alpha=0.85, edgecolor='black', linewidth=0.5)
    ax.set_xticks(x); ax.set_xticklabels(titulos, rotation=45, ha='right', fontsize=8)
    ax.set_ylabel('Energía (kcal)', fontsize=12)
    ax.set_title(f'R7: Predicción vs Ground Truth — Energía ({escenario})', fontsize=14)
    ax.legend(fontsize=11)
    plt.tight_layout()
    plt.savefig(carpeta / 'R7_pred_vs_gt_energia_crudo_cocido.png', bbox_inches='tight')
    plt.close()

    # ------ R8: Scatter Predicción vs GT (4 nutrientes) ------
    nutrientes_sc = [
        ('Energía (kcal)', 'Pred_Energia',  'GT_Energia'),
        ('Proteína (g)',   'Pred_Proteina', 'GT_Proteina'),
        ('Grasa (g)',      'Pred_Grasa',    'GT_Grasa'),
        ('CHO (g)',        'Pred_CHO',      'GT_CHO'),
    ]
    fig, axes = plt.subplots(1, 4, figsize=(22, 6))
    for ax, (label, cp, cg) in zip(axes, nutrientes_sc):
        ax.scatter(df[cg], df[cp], color='#3498db', edgecolors='black', s=70, alpha=0.8)
        lim = max(df[[cg, cp]].max()) * 1.05
        ax.plot([0, lim], [0, lim], 'r--', linewidth=1.5, label='Perfecta')
        for _, row in df.iterrows():
            ax.annotate(str(int(row['ID'])), (row[cg], row[cp]),
                        fontsize=6, alpha=0.7, xytext=(3, 3), textcoords='offset points')
        ax.set_xlabel(f'GT — {label}', fontsize=9)
        ax.set_ylabel(f'Pred — {label}', fontsize=9)
        ax.set_title(label, fontsize=10, fontweight='bold')
        ax.set_xlim(0, lim); ax.set_ylim(0, lim)
        ax.legend(fontsize=8)
    fig.suptitle(f'R8: Predicción vs Ground Truth por Nutriente ({escenario})',
                 fontsize=14, fontweight='bold')
    plt.tight_layout()
    plt.savefig(carpeta / 'R8_scatter_crudo_cocido.png', bbox_inches='tight')
    plt.close()

    # ------ R10: Top ingredientes (solo crudo — mismo para los 3) ------
    ing_kcal = defaultdict(float); ing_rec = defaultdict(set)
    for r in recipes_validas:
        for ing in r['ingredients_breakdown']:
            ing_kcal[ing['ingredient']] += ing['nutrition_crudo'].get('energy_kcal', 0)
            ing_rec[ing['ingredient']].add(r['recipe_id'])
    df_ing = pd.DataFrame([{'Ingrediente': k, 'Aporte_kcal': v, 'N_recetas': len(ing_rec[k])}
                            for k, v in ing_kcal.items()]).sort_values('Aporte_kcal', ascending=False).head(15)
    fig, ax = plt.subplots(figsize=(12, 7))
    bars = ax.barh(df_ing['Ingrediente'].str[:40][::-1], df_ing['Aporte_kcal'][::-1],
                   color='#8e44ad', edgecolor='black', alpha=0.85)
    for bar, n_r in zip(bars, df_ing['N_recetas'][::-1]):
        ax.text(bar.get_width() + 20, bar.get_y() + bar.get_height()/2,
                f'{n_r} receta{"s" if n_r > 1 else ""}', va='center', fontsize=9, color='#555')
    ax.set_xlabel('Aporte calórico acumulado (kcal)', fontsize=12)
    ax.set_title(f'R10: Top 15 ingredientes por aporte calórico ({escenario})', fontsize=13)
    plt.tight_layout()
    plt.savefig(carpeta / 'R10_top_ingredientes_energia.png', bbox_inches='tight')
    plt.close()

    # ------ R11: Boxplot por fuente de conversión ------
    pred_key = 'predicted_nutrition' if escenario == 'Crudo' else 'predicted_nutrition_cocido'
    err_key  = 'errors'              if escenario == 'Crudo' else 'errors_cocido'
    etiq_fuente = {'densidad': 'Densidad', 'conversion_gen': 'Conv. genérica', 'default_gramos': 'Default'}
    fuentes_ord = list(etiq_fuente.keys())
    colores_box = ['#3498db', '#2ecc71', '#9b59b6']

    fig, axes = plt.subplots(1, 3, figsize=(15, 6))
    for ax, (metrica, ylabel) in zip(axes, [('MAPE','%'), ('MAE','kcal'), ('RMSE','kcal')]):
        fuente_vals = defaultdict(list)
        for r in recipes_validas:
            pred = r.get(pred_key, {}).get('energy_kcal')
            gt   = r['ground_truth'].get('energy_kcal')
            if pred is None or gt is None: continue
            err_pct = r.get(err_key, {}).get('energy_kcal', 0)
            err = err_pct if metrica == 'MAPE' else (abs(pred - gt) if metrica == 'MAE' else np.sqrt((pred - gt)**2))
            for fuente in set(i['conversion_fuente'] for i in r['ingredients_breakdown']):
                if fuente in etiq_fuente: fuente_vals[fuente].append(err)
        datos  = [fuente_vals[f] for f in fuentes_ord if fuente_vals[f]]
        labels = [etiq_fuente[f] for f in fuentes_ord if fuente_vals[f]]
        bp = ax.boxplot(datos, patch_artist=True, medianprops=dict(color='black', linewidth=2))
        for patch, color in zip(bp['boxes'], colores_box):
            patch.set_facecolor(color); patch.set_alpha(0.75)
        ax.set_xticklabels(labels, fontsize=9)
        ax.set_ylabel(f'{metrica} Energía ({ylabel})', fontsize=10)
        ax.set_title(f'{metrica}', fontsize=11, fontweight='bold')
        for i, d in enumerate(datos):
            ax.text(i + 1, ax.get_ylim()[1] * 0.97, f'n={len(d)}', ha='center', fontsize=8)
    fig.suptitle(f'R11: Error de Energía por Fuente de Conversión ({escenario})', fontsize=13, fontweight='bold')
    plt.tight_layout()
    plt.savefig(carpeta / 'R11_fuente_conversion_crudo_cocido.png', bbox_inches='tight')
    plt.close()

    # ------ R12: Cobertura de matcheo (igual para los 3) ------
    df_cov = pd.DataFrame([{
        'Titulo': r['title'][:30],
        'Matcheados': r['match_coverage']['matched'],
        'Sin match':  r['match_coverage']['total'] - r['match_coverage']['matched'],
    } for r in recipes_validas]).sort_values('Matcheados', ascending=True)
    fig, ax = plt.subplots(figsize=(10, 10))
    y = np.arange(len(df_cov))
    ax.barh(y, df_cov['Matcheados'], color='#2ecc71', edgecolor='black', label='Matcheados')
    ax.barh(y, df_cov['Sin match'], left=df_cov['Matcheados'], color='#e74c3c', edgecolor='black', label='Sin match')
    ax.set_yticks(y); ax.set_yticklabels(df_cov['Titulo'], fontsize=9)
    ax.set_xlabel('N° ingredientes', fontsize=12)
    ax.set_title(f'R12: Cobertura de Matcheo por Receta ({escenario})', fontsize=14)
    ax.legend(fontsize=10)
    for i, (m, s) in enumerate(zip(df_cov['Matcheados'], df_cov['Sin match'])):
        t = m + s; pct = m / t * 100 if t > 0 else 0
        ax.text(t + 0.1, i, f'{pct:.0f}%', va='center', fontsize=9, fontweight='bold')
    plt.tight_layout()
    plt.savefig(carpeta / 'R12_cobertura_matcheo.png', bbox_inches='tight')
    plt.close()

    print(f"  ✅ R2–R12 generados en {carpeta.name}/")
    return df


# ─────────────────────────────────────────────────────────────
# GRÁFICOS EXCLUSIVOS DE COMPARACIÓN (R5, R6, R9)
# ─────────────────────────────────────────────────────────────
def generar_r5_r6_r9(df_crudo, df_cocido, carpeta):
    print("📊 Generando R5, R6, R9 (comparación)...")

    # ------ R5: FAO MAPE/MAE/RMSE (3 subplots) ------
    metricas_fao = [
        ('Energía','Pred_Energia','GT_Energia','Pred_Energia_cocido','Err_Energia_%','Err_Energia_cocido_%','kcal'),
        ('Proteína','Pred_Proteina','GT_Proteina','Pred_Proteina_cocido','Err_Proteina_%','Err_Proteina_cocido_%','g'),
        ('Grasa','Pred_Grasa','GT_Grasa','Pred_Grasa_cocido','Err_Grasa_%','Err_Grasa_cocido_%','g'),
        ('Carbohidratos','Pred_CHO','GT_CHO','Pred_CHO_cocido','Err_CHO_%','Err_CHO_cocido_%','g'),
        ('Sodio','Pred_Sodio','GT_Sodio','Pred_Sodio_cocido','Err_Sodio_%','Err_Sodio_cocido_%','mg'),
    ]
    ids_co   = df_cocido['ID'].tolist()
    crudo_s  = df_crudo[df_crudo['ID'].isin(ids_co)].copy()
    cocido_s = df_cocido.copy()
    nombres_fao = [r[0] for r in metricas_fao]

    _col_e   = {r[0]: r[4] for r in metricas_fao}
    _col_eco = {r[0]: r[5] for r in metricas_fao}
    errs_mape_c  = [crudo_s[_col_e[r[0]]].mean()   for r in metricas_fao]
    errs_mape_co = [cocido_s[_col_eco[r[0]]].mean() for r in metricas_fao]
    errs_mae_c   = [(crudo_s[r[1]]  - crudo_s[r[2]]).abs().mean()  for r in metricas_fao]
    errs_mae_co  = [(cocido_s[r[3]] - cocido_s[r[2]]).abs().mean() for r in metricas_fao]
    errs_rmse_c  = [np.sqrt(((crudo_s[r[1]]  - crudo_s[r[2]])**2).mean())  for r in metricas_fao]
    errs_rmse_co = [np.sqrt(((cocido_s[r[3]] - cocido_s[r[2]])**2).mean()) for r in metricas_fao]

    fig, axes = plt.subplots(1, 3, figsize=(20, 6))
    for ax, (titulo, vals_c, vals_co, ylabel) in zip(axes, [
        ('MAPE (%)',        errs_mape_c,  errs_mape_co,  'MAPE %'),
        ('MAE (unidades)',  errs_mae_c,   errs_mae_co,   'MAE'),
        ('RMSE (unidades)', errs_rmse_c,  errs_rmse_co,  'RMSE'),
    ]):
        x = np.arange(len(nombres_fao)); w = 0.35
        b1 = ax.bar(x - w/2, vals_c,  w, label='Crudo',        color='#e74c3c')
        b2 = ax.bar(x + w/2, vals_co, w, label='Cocido (FAO)', color='#2ecc71')
        ax.set_xticks(x); ax.set_xticklabels(nombres_fao, fontsize=9, rotation=15, ha='right')
        ax.set_ylabel(ylabel, fontsize=11); ax.set_title(titulo, fontsize=12, fontweight='bold')
        ax.legend(fontsize=9)
        for bar in list(b1) + list(b2):
            h = bar.get_height()
            ax.annotate(f'{h:.1f}', xy=(bar.get_x() + bar.get_width()/2, h),
                        xytext=(0, 3), textcoords='offset points', ha='center', va='bottom', fontsize=8)
    fig.suptitle('R5: Reducción del Error con Factores FAO — MAPE / MAE / RMSE', fontsize=14, fontweight='bold')
    plt.tight_layout()
    plt.savefig(carpeta / 'R5_fao_mape_mae_rmse.png', bbox_inches='tight')
    plt.close()

    # ------ R6: Radar GT / Crudo / Cocido ------
    receta_c  = df_crudo[df_crudo['ID'] == 24]
    receta_co = df_cocido[df_cocido['ID'] == 24]
    if not receta_c.empty and not receta_co.empty:
        receta_c = receta_c.iloc[0]; receta_co = receta_co.iloc[0]
        categorias = ['Energía','Proteína','Grasa','Carbohidratos','Sodio']
        N = len(categorias)
        gt_vals  = [receta_c['GT_Energia'],receta_c['GT_Proteina'],receta_c['GT_Grasa'],receta_c['GT_CHO'],receta_c['GT_Sodio']]
        pred_c   = [receta_c['Pred_Energia'],receta_c['Pred_Proteina'],receta_c['Pred_Grasa'],receta_c['Pred_CHO'],receta_c['Pred_Sodio']]
        pred_co  = [receta_co['Pred_Energia'],receta_co['Pred_Proteina'],receta_co['Pred_Grasa'],receta_co['Pred_CHO'],receta_co['Pred_Sodio']]
        max_vals = [max(g, c, co) for g, c, co in zip(gt_vals, pred_c, pred_co)]
        norm = lambda v: [x/m if m > 0 else 0 for x, m in zip(v, max_vals)]
        gt_n = norm(gt_vals); pc_n = norm(pred_c); pco_n = norm(pred_co)
        angles = [i / float(N) * 2 * pi for i in range(N)]
        for lst in [gt_n, pc_n, pco_n]: lst.append(lst[0])
        angles.append(angles[0])
        fig, ax = plt.subplots(figsize=(8, 8), subplot_kw=dict(polar=True))
        plt.xticks(angles[:-1], categorias, size=11)
        ax.plot(angles, gt_n,  linewidth=2, linestyle='solid',  label='Ground Truth',      color='#2980b9')
        ax.fill(angles, gt_n,  '#2980b9', alpha=0.1)
        ax.plot(angles, pc_n,  linewidth=2, linestyle='dashed', label='Pred. Crudo',       color='#e74c3c')
        ax.fill(angles, pc_n,  '#e74c3c', alpha=0.1)
        ax.plot(angles, pco_n, linewidth=2, linestyle='dotted', label='Pred. Cocido (FAO)',color='#2ecc71')
        ax.fill(angles, pco_n, '#2ecc71', alpha=0.1)
        plt.title(f"R6: Perfil Nutricional\nReceta: {receta_c['Titulo']}", size=14, y=1.1)
        plt.legend(loc='upper right', bbox_to_anchor=(1.35, 1.1))
        plt.tight_layout()
        plt.savefig(carpeta / 'R6_radar_crudo_cocido.png', bbox_inches='tight')
        plt.close()

    # ------ R9: Lollipop impacto FAO (3 subplots) ------
    registros = []
    for _, row_co in df_cocido.iterrows():
        row_c = df_crudo[df_crudo['ID'] == row_co['ID']]
        if row_c.empty: continue
        row_c = row_c.iloc[0]
        gt = row_c['GT_Energia']
        registros.append({
            'Titulo':     row_c['Titulo'],
            'delta_mape': row_c['Err_Energia_%']               - row_co['Err_Energia_cocido_%'],
            'delta_mae':  abs(row_c['Pred_Energia'] - gt)      - abs(row_co['Pred_Energia_cocido'] - gt),
            'delta_rmse': np.sqrt((row_c['Pred_Energia']-gt)**2) - np.sqrt((row_co['Pred_Energia_cocido']-gt)**2),
        })
    df_lol = pd.DataFrame(registros)
    fig, axes = plt.subplots(1, 3, figsize=(20, 9))
    for ax, col, xlabel in zip(axes,
        ['delta_mape', 'delta_mae', 'delta_rmse'],
        ['Δ MAPE (pp)', 'Δ MAE (kcal)', 'Δ RMSE (kcal)']
    ):
        df_sorted = df_lol.sort_values(col, ascending=True)
        colores = ['#2ecc71' if v >= 0 else '#e74c3c' for v in df_sorted[col]]
        y = np.arange(len(df_sorted))
        ax.hlines(y, 0, df_sorted[col], colors=colores, linewidth=2)
        ax.scatter(df_sorted[col], y, color=colores, s=70, zorder=5)
        ax.axvline(0, color='black', linewidth=1.2, linestyle='--')
        ax.set_yticks(y); ax.set_yticklabels(df_sorted['Titulo'].str[:30], fontsize=8)
        ax.set_xlabel(xlabel, fontsize=10)
        ax.set_title(xlabel, fontsize=12, fontweight='bold')
    verde = mpatches.Patch(color='#2ecc71', label='Mejora con FAO')
    rojo  = mpatches.Patch(color='#e74c3c', label='Empeora con FAO')
    fig.legend(handles=[verde, rojo], fontsize=10, loc='lower center', ncol=2)
    fig.suptitle('R9: Impacto del Factor FAO por Receta — MAPE / MAE / RMSE', fontsize=14, fontweight='bold')
    plt.tight_layout(rect=[0, 0.04, 1, 1])
    plt.savefig(carpeta / 'R9_impacto_fao_mape_mae_rmse.png', bbox_inches='tight')
    plt.close()

    print(f"  ✅ R5, R6, R9 generados en {carpeta.name}/")


# ─────────────────────────────────────────────────────────────
# PUNTO DE ENTRADA PRINCIPAL
# ─────────────────────────────────────────────────────────────
def generar_graficos_combinados(data, df_crudo, df_cocido, df_match):
    print("📊 Generando gráficos R2–R12...")

    recipes_validas = [
        r for r in data['recipes']
        if not any(i['conversion_fuente'] == 'csv_unidades' for i in r['ingredients_breakdown'])
    ]

    # Preparar los tres DataFrames
    df_c  = _preparar_df(df_crudo)
    df_co = _preparar_df(df_cocido)

    # DataFrame combinado para comparación: usar df_crudo como base
    # (los gráficos comparativos se generan con barh_agrupada internamente)
    df_comp_c  = _preparar_df(df_crudo)
    df_comp_co = _preparar_df(df_cocido)

    # 1. Crudo
    generar_r2_r12(df_c,  FOLDER_CRUDO,   'Crudo',        data, recipes_validas)

    # 2. Cocido
    generar_r2_r12(df_co, FOLDER_COCIDO,  'Cocido (FAO)', data, recipes_validas)

    # 3. Comparación: R2–R12 con barras dobles crudo+cocido
    generar_r2_r12_comparacion(df_comp_c, df_comp_co, FOLDER_COMP, data, recipes_validas)

    # 4. R5, R6, R9 exclusivos de comparación
    generar_r5_r6_r9(df_c, df_co, FOLDER_COMP)

    # R1 matcheo en densidades
    plt.figure(figsize=(8, 8))
    counts_metodos = df_match['metodo'].value_counts()
    plt.pie(counts_metodos, labels=counts_metodos.index, autopct='%1.1f%%',
            colors=sns.color_palette("pastel"), startangle=140)
    plt.title('R1: Distribución de Métodos de Homologación de Ingredientes', fontsize=14)
    plt.savefig(FOLDER_DENS / 'R1_cascada_matcheo.png', bbox_inches='tight')
    plt.close()

    return df_co


# ─────────────────────────────────────────────────────────────
# COMPARACIÓN: barras dobles por categoría (crudo vs cocido)
# ─────────────────────────────────────────────────────────────
def generar_r2_r12_comparacion(df_c, df_co, carpeta, data, recipes_validas):
    """Genera R2–R12 mostrando crudo y cocido juntos en cada gráfico."""
    n = len(df_c)

    def _barh_agrupada(ax, col_err, nombre, df_cru, df_coc, cats, n, metrica='MAPE'):
        def get_conteo(df):
            if col_err in ('Estado','Estado_MAE','Estado_RMSE'):
                estado = df[col_err]
            elif metrica == 'MAPE':
                estado = df[col_err].apply(clasificar_estado)
            else:
                estado = df[f'{metrica}_{nombre}'].apply(lambda v: _clas_mae(v, nombre))
            return estado.value_counts().reindex(cats).fillna(0).astype(int)

        conteo_c  = get_conteo(df_cru).reindex(['estructural','moderado','bueno','excelente'])
        conteo_co = get_conteo(df_coc).reindex(['estructural','moderado','bueno','excelente'])
        y_c  = np.array([7, 5, 3, 1], dtype=float)
        y_co = np.array([6, 4, 2, 0], dtype=float)
        altura = 0.7
        for y, conteo, alpha in [(y_c, conteo_c, 1.0), (y_co, conteo_co, 0.55)]:
            colores = [COLORES_CAT[c] for c in conteo.index]
            bars = ax.barh(y, conteo.values, altura, color=colores, edgecolor='black', linewidth=0.8, alpha=alpha)
            for bar, v in zip(bars, conteo.values):
                if v > 0:
                    ax.text(v + 0.15, bar.get_y() + bar.get_height()/2,
                            f'{v} ({v/n*100:.0f}%)', va='center', fontsize=8, fontweight='bold')
        y_mid = (y_c + y_co) / 2
        ax.set_yticks(y_mid)
        ax.set_yticklabels(['estructural','moderado','bueno','excelente'], fontsize=9)
        ax.set_xlim(0, n + 5)
        ax.set_xlabel('N° recetas', fontsize=9)
        patch_c  = mpatches.Patch(facecolor='#888', edgecolor='black', alpha=1.0,  label='Crudo')
        patch_co = mpatches.Patch(facecolor='#888', edgecolor='black', alpha=0.55, label='Cocido (FAO)')
        ax.legend(handles=[patch_c, patch_co], fontsize=7, loc='lower right')

    umbrales_mape = ("Umbrales MAPE:\n• Excelente: <10%\n• Bueno: 10–24.9%\n"
                     "• Moderado: 25–49.9%\n• Estructural: ≥50%")

    # R2a
    fig, axes = plt.subplots(1, 4, figsize=(20, 6))
    for col, nombre in enumerate(NUTS4):
        _barh_agrupada(axes[col], COL_ERR[nombre], nombre, df_c, df_co, CATS, n, 'MAPE')
        axes[col].set_title(nombre, fontsize=11, fontweight='bold')
        if col == 0:
            axes[col].text(0.97, 0.05, umbrales_mape, transform=axes[col].transAxes,
                           fontsize=7, va='bottom', ha='right',
                           bbox=dict(boxstyle='round', facecolor='white', alpha=0.85))
    fig.suptitle(f'R2a: Confiabilidad por Nutriente — MAPE (Crudo vs Cocido, n={n})',
                 fontsize=13, fontweight='bold')
    plt.tight_layout()
    plt.savefig(carpeta / 'R2a_mape_por_nutriente_crudo_cocido.png', bbox_inches='tight')
    plt.close()

    # R2b
    fig, ax = plt.subplots(figsize=(9, 5))
    _barh_agrupada(ax, 'Estado', 'Global', df_c, df_co, CATS, n, 'MAPE')
    ax.text(0.97, 0.05, umbrales_mape, transform=ax.transAxes, fontsize=9,
            va='bottom', ha='right', bbox=dict(boxstyle='round', facecolor='white', alpha=0.9))
    ax.set_title(f'R2b: Confiabilidad Global — MAPE (Crudo vs Cocido, n={n})', fontsize=13, fontweight='bold')
    plt.tight_layout()
    plt.savefig(carpeta / 'R2b_mape_global_crudo_cocido.png', bbox_inches='tight')
    plt.close()

    # R3a
    for df in [df_c, df_co]:
        for nombre in NUTS4:
            df[f'MAE_{nombre}_norm'] = df[f'MAE_{nombre}'] / UMBRALES_MAE[nombre]['moderado']
        df['MAE_global_norm'] = df[[f'MAE_{nn}_norm' for nn in NUTS4]].mean(axis=1)
        df['Estado_MAE'] = df['MAE_global_norm'].apply(clasificar_estado)

    fig, axes = plt.subplots(1, 4, figsize=(20, 6))
    for col, nombre in enumerate(NUTS4):
        _barh_agrupada(axes[col], COL_ERR[nombre], nombre, df_c, df_co, CATS, n, 'MAE')
        axes[col].set_title(nombre, fontsize=11, fontweight='bold')
    fig.suptitle(f'R3a: Confiabilidad por Nutriente — MAE (Crudo vs Cocido, n={n})',
                 fontsize=13, fontweight='bold')
    plt.tight_layout()
    plt.savefig(carpeta / 'R3a_mae_por_nutriente_crudo_cocido.png', bbox_inches='tight')
    plt.close()

    # R3b
    fig, ax = plt.subplots(figsize=(9, 5))
    _barh_agrupada(ax, 'Estado_MAE', 'Global', df_c, df_co, CATS, n, 'MAE')
    ax.set_title(f'R3b: Confiabilidad Global — MAE (Crudo vs Cocido, n={n})', fontsize=13, fontweight='bold')
    plt.tight_layout()
    plt.savefig(carpeta / 'R3b_mae_global_crudo_cocido.png', bbox_inches='tight')
    plt.close()

    # R4a
    for df in [df_c, df_co]:
        for nombre in NUTS4:
            df[f'RMSE_{nombre}_norm'] = df[f'RMSE_{nombre}'] / UMBRALES_MAE[nombre]['moderado']
        df['RMSE_global_norm'] = df[[f'RMSE_{nn}_norm' for nn in NUTS4]].mean(axis=1)
        df['Estado_RMSE'] = df['RMSE_global_norm'].apply(clasificar_estado)

    fig, axes = plt.subplots(1, 4, figsize=(20, 6))
    for col, nombre in enumerate(NUTS4):
        _barh_agrupada(axes[col], COL_ERR[nombre], nombre, df_c, df_co, CATS, n, 'RMSE')
        axes[col].set_title(nombre, fontsize=11, fontweight='bold')
    fig.suptitle(f'R4a: Confiabilidad por Nutriente — RMSE (Crudo vs Cocido, n={n})',
                 fontsize=13, fontweight='bold')
    plt.tight_layout()
    plt.savefig(carpeta / 'R4a_rmse_por_nutriente_crudo_cocido.png', bbox_inches='tight')
    plt.close()

    # R4b
    fig, ax = plt.subplots(figsize=(9, 5))
    _barh_agrupada(ax, 'Estado_RMSE', 'Global', df_c, df_co, CATS, n, 'RMSE')
    ax.set_title(f'R4b: Confiabilidad Global — RMSE (Crudo vs Cocido, n={n})', fontsize=13, fontweight='bold')
    plt.tight_layout()
    plt.savefig(carpeta / 'R4b_rmse_global_crudo_cocido.png', bbox_inches='tight')
    plt.close()

    # R3_MAPE/MAE/RMSE barras agrupadas
    COLS_ERR5 = ['Err_Energia_%','Err_Proteina_%','Err_Grasa_%','Err_CHO_%','Err_Sodio_%']
    for metrica, color_c, color_co, unid_label in [
        ('MAPE','#e67e22','#f39c12','%'),
        ('MAE', '#2980b9','#5dade2','unidades'),
        ('RMSE','#8e44ad','#a569bd','unidades'),
    ]:
        vals_c  = df_c[COLS_ERR5].mean().values  if metrica=='MAPE' else [df_c[f'{metrica}_{nn}'].mean()  for nn in NUTS5]
        vals_co = df_co[COLS_ERR5].mean().values if metrica=='MAPE' else [df_co[f'{metrica}_{nn}'].mean() for nn in NUTS5]
        x = np.arange(len(NUTS5)); w = 0.35
        fig, ax = plt.subplots(figsize=(13, 6))
        b1 = ax.barh(x - w/2, vals_c,  w, label='Crudo',        color=color_c,  edgecolor='black')
        b2 = ax.barh(x + w/2, vals_co, w, label='Cocido (FAO)', color=color_co, edgecolor='black')
        ax.set_yticks(x); ax.set_yticklabels(NUTS5, fontsize=11)
        ax.set_xlabel(f'{metrica} ({unid_label})', fontsize=12)
        ax.set_title(f'R3_{metrica}: Error Medio por Nutriente — Crudo vs Cocido', fontsize=14)
        ax.legend(fontsize=10)
        xmax = max(max(vals_c), max(vals_co))
        for bar, v in zip(list(b1)+list(b2), list(vals_c)+list(vals_co)):
            fmt = f'{v:.1f}%' if metrica=='MAPE' else f'{v:.2f}'
            ax.text(v + xmax*0.01, bar.get_y()+bar.get_height()/2,
                    fmt, va='center', fontsize=9, fontweight='bold')
        plt.tight_layout()
        plt.savefig(carpeta / f'R3_{metrica}_crudo_cocido.png', bbox_inches='tight')
        plt.close()

    # R4_MAPE/MAE/RMSE heatmaps dobles
    COLS_MACRO = ['Err_Energia_%','Err_Proteina_%','Err_Grasa_%','Err_CHO_%']
    for metrica, cmap_c, cmap_co, label in [
        ('MAPE','Reds',   'YlOrRd','%'),
        ('MAE', 'Blues',  'PuBu',  'unidades'),
        ('RMSE','Purples','BuPu',  'unidades'),
    ]:
        cols_h = (['Err_Energia_%','Err_Proteina_%','Err_Grasa_%','Err_CHO_%','Err_Sodio_%']
                  if metrica=='MAPE' else [f'{metrica}_{nn}' for nn in NUTS5])
        score_cols = COLS_MACRO if metrica=='MAPE' else [f'{metrica}_{nn}' for nn in NUTS4]
        top_c  = df_c.copy();  top_c['_sc']  = top_c[score_cols].mean(axis=1)
        top_co = df_co.copy(); top_co['_sc'] = top_co[score_cols].mean(axis=1)
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(22, 9))
        for ax, df_top, titulo, cmap in [(ax1,top_c,'Crudo',cmap_c),(ax2,top_co,'Cocido (FAO)',cmap_co)]:
            df_h = df_top.sort_values('_sc',ascending=False).head(15).set_index('Titulo')[cols_h]
            df_h.columns = NUTS5
            sns.heatmap(df_h, annot=True, cmap=cmap, fmt='.1f',
                        vmin=0, vmax=(150 if metrica=='MAPE' else None),
                        cbar_kws={'label': f'{metrica} ({label})'}, linewidths=0.5, ax=ax)
            ax.set_title(f'Top 15 — {titulo}', fontsize=12, fontweight='bold')
            ax.set_xlabel('Nutriente', fontsize=11); ax.set_ylabel('')
        fig.suptitle(f'R4_{metrica}: Heatmap de Error — Crudo vs Cocido', fontsize=14, fontweight='bold')
        plt.tight_layout()
        plt.savefig(carpeta / f'R4_{metrica}_heatmap_crudo_cocido.png', bbox_inches='tight')
        plt.close()

    # R7 comparación (2 subplots apilados)
    titulos = df_c['Titulo'].str[:22]
    x = np.arange(len(df_c)); w = 0.25
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(16, 12), sharex=True)
    for ax, df, color, titulo in [
        (ax1, df_c,  '#3498db', 'Crudo'),
        (ax2, df_co, '#27ae60', 'Cocido (FAO)'),
    ]:
        ax.bar(x-w/2, df['Pred_Energia'], w, label='Predicción',   color=color,    alpha=0.85, edgecolor='black', linewidth=0.5)
        ax.bar(x+w/2, df['GT_Energia'],   w, label='Ground Truth', color='#e74c3c', alpha=0.85, edgecolor='black', linewidth=0.5)
        ax.set_ylabel('Energía (kcal)', fontsize=11)
        ax.set_title(titulo, fontsize=12, fontweight='bold')
        ax.legend(fontsize=10)
    ax2.set_xticks(x); ax2.set_xticklabels(titulos, rotation=45, ha='right', fontsize=8)
    fig.suptitle('R7: Predicción vs Ground Truth — Energía (Crudo vs Cocido)', fontsize=14, fontweight='bold')
    plt.tight_layout()
    plt.savefig(carpeta / 'R7_pred_vs_gt_energia_crudo_cocido.png', bbox_inches='tight')
    plt.close()

    # R8 comparación (2×4)
    nutrientes_sc = [
        ('Energía (kcal)','Pred_Energia','GT_Energia'),
        ('Proteína (g)',  'Pred_Proteina','GT_Proteina'),
        ('Grasa (g)',     'Pred_Grasa',  'GT_Grasa'),
        ('CHO (g)',       'Pred_CHO',    'GT_CHO'),
    ]
    fig, axes = plt.subplots(2, 4, figsize=(22, 11))
    for col, (label, cp, cg) in enumerate(nutrientes_sc):
        for row, (df, color, esc) in enumerate([(df_c,'#3498db','Crudo'),(df_co,'#27ae60','Cocido (FAO)')]):
            ax = axes[row, col]
            ax.scatter(df[cg], df[cp], color=color, edgecolors='black', s=60, alpha=0.8)
            lim = max(df[[cg, cp]].max()) * 1.05
            ax.plot([0,lim],[0,lim],'r--',linewidth=1.2,label='Perfecta')
            for _, row_r in df.iterrows():
                ax.annotate(str(int(row_r['ID'])), (row_r[cg], row_r[cp]),
                            fontsize=6, alpha=0.7, xytext=(3,3), textcoords='offset points')
            ax.set_xlabel(f'GT — {label}', fontsize=9)
            ax.set_ylabel(f'Pred — {label}', fontsize=9)
            ax.set_title(f'{label} — {esc}', fontsize=10, fontweight='bold')
            ax.set_xlim(0,lim); ax.set_ylim(0,lim); ax.legend(fontsize=8)
    fig.suptitle('R8: Predicción vs GT por Nutriente — Crudo vs Cocido', fontsize=14, fontweight='bold', y=1.01)
    plt.tight_layout()
    plt.savefig(carpeta / 'R8_scatter_crudo_cocido.png', bbox_inches='tight')
    plt.close()

    # R10 y R12 (iguales en comparación — no dependen del escenario)
    ing_kcal = defaultdict(float); ing_rec = defaultdict(set)
    for r in recipes_validas:
        for ing in r['ingredients_breakdown']:
            ing_kcal[ing['ingredient']] += ing['nutrition_crudo'].get('energy_kcal', 0)
            ing_rec[ing['ingredient']].add(r['recipe_id'])
    df_ing = pd.DataFrame([{'Ingrediente':k,'Aporte_kcal':v,'N_recetas':len(ing_rec[k])}
                            for k,v in ing_kcal.items()]).sort_values('Aporte_kcal',ascending=False).head(15)
    fig, ax = plt.subplots(figsize=(12, 7))
    bars = ax.barh(df_ing['Ingrediente'].str[:40][::-1], df_ing['Aporte_kcal'][::-1],
                   color='#8e44ad', edgecolor='black', alpha=0.85)
    for bar, n_r in zip(bars, df_ing['N_recetas'][::-1]):
        ax.text(bar.get_width()+20, bar.get_y()+bar.get_height()/2,
                f'{n_r} receta{"s" if n_r>1 else ""}', va='center', fontsize=9, color='#555')
    ax.set_xlabel('Aporte calórico acumulado (kcal)', fontsize=12)
    ax.set_title('R10: Top 15 ingredientes por aporte calórico', fontsize=13)
    plt.tight_layout()
    plt.savefig(carpeta / 'R10_top_ingredientes_energia.png', bbox_inches='tight')
    plt.close()

    # R11 comparación (2×3)
    etiq_fuente = {'densidad':'Densidad','conversion_gen':'Conv. genérica','default_gramos':'Default'}
    fuentes_ord = list(etiq_fuente.keys())
    colores_box = ['#3498db','#2ecc71','#9b59b6']
    fig, axes = plt.subplots(2, 3, figsize=(18, 11))
    for row, (esc, pred_key, err_key) in enumerate([
        ('Crudo',        'predicted_nutrition',        'errors'),
        ('Cocido (FAO)', 'predicted_nutrition_cocido', 'errors_cocido'),
    ]):
        for col, (metrica, ylabel) in enumerate([('MAPE','%'),('MAE','kcal'),('RMSE','kcal')]):
            ax = axes[row, col]
            fuente_vals = defaultdict(list)
            for r in recipes_validas:
                pred = r.get(pred_key,{}).get('energy_kcal')
                gt   = r['ground_truth'].get('energy_kcal')
                if pred is None or gt is None: continue
                err_pct = r.get(err_key,{}).get('energy_kcal', 0)
                err = err_pct if metrica=='MAPE' else (abs(pred-gt) if metrica=='MAE' else np.sqrt((pred-gt)**2))
                for fuente in set(i['conversion_fuente'] for i in r['ingredients_breakdown']):
                    if fuente in etiq_fuente: fuente_vals[fuente].append(err)
            datos  = [fuente_vals[f] for f in fuentes_ord if fuente_vals[f]]
            labels = [etiq_fuente[f] for f in fuentes_ord if fuente_vals[f]]
            bp = ax.boxplot(datos, patch_artist=True, medianprops=dict(color='black', linewidth=2))
            for patch, color in zip(bp['boxes'], colores_box): patch.set_facecolor(color); patch.set_alpha(0.75)
            ax.set_xticklabels(labels, fontsize=9)
            ax.set_ylabel(f'{metrica} Energía ({ylabel})', fontsize=10)
            ax.set_title(f'{metrica} — {esc}', fontsize=11, fontweight='bold')
            for i, d in enumerate(datos):
                ax.text(i+1, ax.get_ylim()[1]*0.97, f'n={len(d)}', ha='center', fontsize=8)
    fig.suptitle('R11: Error de Energía por Fuente de Conversión — Crudo vs Cocido', fontsize=14, fontweight='bold')
    plt.tight_layout()
    plt.savefig(carpeta / 'R11_fuente_conversion_crudo_cocido.png', bbox_inches='tight')
    plt.close()

    # R12
    df_cov = pd.DataFrame([{
        'Titulo': r['title'][:30],
        'Matcheados': r['match_coverage']['matched'],
        'Sin match':  r['match_coverage']['total'] - r['match_coverage']['matched'],
    } for r in recipes_validas]).sort_values('Matcheados', ascending=True)
    fig, ax = plt.subplots(figsize=(10, 10))
    y = np.arange(len(df_cov))
    ax.barh(y, df_cov['Matcheados'], color='#2ecc71', edgecolor='black', label='Matcheados')
    ax.barh(y, df_cov['Sin match'], left=df_cov['Matcheados'], color='#e74c3c', edgecolor='black', label='Sin match')
    ax.set_yticks(y); ax.set_yticklabels(df_cov['Titulo'], fontsize=9)
    ax.set_xlabel('N° ingredientes', fontsize=12)
    ax.set_title('R12: Cobertura de Matcheo por Receta', fontsize=14)
    ax.legend(fontsize=10)
    for i, (m, s) in enumerate(zip(df_cov['Matcheados'], df_cov['Sin match'])):
        t = m+s; pct = m/t*100 if t>0 else 0
        ax.text(t+0.1, i, f'{pct:.0f}%', va='center', fontsize=9, fontweight='bold')
    plt.tight_layout()
    plt.savefig(carpeta / 'R12_cobertura_matcheo.png', bbox_inches='tight')
    plt.close()

    print(f"  ✅ R2–R12 comparación generados en {carpeta.name}/")

# ==========================================
# 6. GRÁFICOS DE SENSIBILIDAD R13–R15 (sin cambios)
# ==========================================

# ==========================================
# 7. GRÁFICOS BASELINE DE DENSIDADES
# ==========================================
def generar_graficos_sensibilidad_baseline(df_sens_bl, df_match_bl):
    if df_sens_bl is None:
        print("⚠️  Sin datos baseline. Saltando gráficos baseline.")
        return
    print("📈 Generando gráficos baseline de densidades...")

    FOLDER_BL = FOLDER_DENS / 'baseline'
    FOLDER_BL.mkdir(parents=True, exist_ok=True)

    df_plot = df_sens_bl[df_sens_bl['nivel_riesgo'] != 'Sin datos suficientes'].copy()
    df_plot = df_plot.sort_values('incertidumbre_pct', ascending=True)
    colores_riesgo = {'Bajo': '#2ecc71', 'Moderado': '#f1c40f', 'Alto': '#e74c3c'}

    # R1 baseline: homologacion
    if df_match_bl is not None:
        plt.figure(figsize=(8, 8))
        counts = df_match_bl['metodo'].value_counts()
        plt.pie(counts, labels=counts.index, autopct='%1.1f%%',
                colors=sns.color_palette("pastel"), startangle=140)
        plt.title('R1 Baseline: Distribución de Métodos de Homologación\n(Densidades Baseline)', fontsize=14)
        plt.savefig(FOLDER_BL / 'R1_cascada_matcheo.png', bbox_inches='tight')
        plt.close()

    # R13 baseline
    plt.figure(figsize=(12, 8))
    bar_colors = [colores_riesgo[r] for r in df_plot['nivel_riesgo']]
    plt.barh(df_plot['categoria'], df_plot['incertidumbre_pct'], color=bar_colors, edgecolor='black')
    plt.xlabel('Incertidumbre en densidad (%)', fontsize=12)
    plt.title('R13 Baseline: Incertidumbre por categoría\n(Densidades Baseline)', fontsize=14)
    for i, val in enumerate(df_plot['incertidumbre_pct']):
        plt.text(val + 1, i, f'{val:.1f}%', va='center', fontsize=9)
    from matplotlib.patches import Patch as _Patch
    plt.legend(handles=[
        _Patch(facecolor=colores_riesgo['Bajo'],     label='Riesgo Bajo'),
        _Patch(facecolor=colores_riesgo['Moderado'], label='Riesgo Moderado'),
        _Patch(facecolor=colores_riesgo['Alto'],     label='Riesgo Alto'),
    ], loc='lower right')
    plt.tight_layout()
    plt.savefig(FOLDER_BL / 'R13_incertidumbre_densidad_por_categoria.png', bbox_inches='tight')
    plt.close()

    # R14 baseline
    plt.figure(figsize=(10, 6))
    df_scatter = df_plot.dropna(subset=['incertidumbre_pct', 'err_vol_max_pct'])
    for riesgo in df_scatter['nivel_riesgo'].unique():
        subset = df_scatter[df_scatter['nivel_riesgo'] == riesgo]
        plt.scatter(subset['incertidumbre_pct'], subset['err_vol_max_pct'],
                    s=100, alpha=0.7, label=riesgo,
                    color=colores_riesgo[riesgo], edgecolors='black')
    for _, row in df_scatter.iterrows():
        plt.annotate(row['categoria'], (row['incertidumbre_pct'], row['err_vol_max_pct']),
                     textcoords="offset points", xytext=(5, 0), ha='left', fontsize=8, alpha=0.8)
    plt.xlabel('Incertidumbre en densidad (%)')
    plt.ylabel('Error volumétrico máximo estimado (%)')
    plt.title('R14 Baseline: Incertidumbre vs Error Volumétrico\n(Densidades Baseline)')
    plt.grid(True, linestyle='--', alpha=0.3)
    plt.legend()
    plt.tight_layout()
    plt.savefig(FOLDER_BL / 'R14_incertidumbre_vs_error.png', bbox_inches='tight')
    plt.close()

    # R15 baseline
    plt.figure(figsize=(6, 6))
    orden = ['Bajo', 'Moderado', 'Alto']
    conteo_riesgo = df_plot['nivel_riesgo'].value_counts().reindex(orden).fillna(0).astype(int)
    colores_pie = [colores_riesgo[n] for n in conteo_riesgo.index]
    plt.pie(conteo_riesgo, labels=conteo_riesgo.index, autopct='%1.1f%%',
            colors=colores_pie, startangle=90, wedgeprops={'edgecolor': 'white'})
    plt.title(f'R15 Baseline: Nivel de riesgo por categoría\n(n={len(df_plot)} categorías)')
    plt.tight_layout()
    plt.savefig(FOLDER_BL / 'R15_distribucion_riesgo.png', bbox_inches='tight')
    plt.close()

    print(f"  ✅ Gráficos baseline generados en densidades/baseline/")


def generar_graficos_sensibilidad_medium(df_sens_md, df_match_md):
    if df_sens_md is None:
        print("⚠️  Sin datos medium. Saltando gráficos medium.")
        return
    print("📈 Generando gráficos medium de densidades...")

    FOLDER_MD = FOLDER_DENS / 'medium'
    FOLDER_MD.mkdir(parents=True, exist_ok=True)

    df_plot = df_sens_md[df_sens_md['nivel_riesgo'] != 'Sin datos suficientes'].copy()
    df_plot = df_plot.sort_values('incertidumbre_pct', ascending=True)
    colores_riesgo = {'Bajo': '#2ecc71', 'Moderado': '#f1c40f', 'Alto': '#e74c3c'}

    # R1 medium
    if df_match_md is not None:
        plt.figure(figsize=(8, 8))
        counts = df_match_md['metodo'].value_counts()
        plt.pie(counts, labels=counts.index, autopct='%1.1f%%',
                colors=sns.color_palette("pastel"), startangle=140)
        plt.title('R1 Medium: Distribución de Métodos de Homologación\n(Densidades Medium)', fontsize=14)
        plt.savefig(FOLDER_MD / 'R1_cascada_matcheo.png', bbox_inches='tight')
        plt.close()

    # R13 medium
    plt.figure(figsize=(12, 8))
    bar_colors = [colores_riesgo[r] for r in df_plot['nivel_riesgo']]
    plt.barh(df_plot['categoria'], df_plot['incertidumbre_pct'], color=bar_colors, edgecolor='black')
    plt.xlabel('Incertidumbre en densidad (%)', fontsize=12)
    plt.title('R13 Medium: Incertidumbre por categoría\n(Densidades Medium)', fontsize=14)
    for i, val in enumerate(df_plot['incertidumbre_pct']):
        plt.text(val + 1, i, f'{val:.1f}%', va='center', fontsize=9)
    from matplotlib.patches import Patch as _Patch
    plt.legend(handles=[
        _Patch(facecolor=colores_riesgo['Bajo'],     label='Riesgo Bajo'),
        _Patch(facecolor=colores_riesgo['Moderado'], label='Riesgo Moderado'),
        _Patch(facecolor=colores_riesgo['Alto'],     label='Riesgo Alto'),
    ], loc='lower right')
    plt.tight_layout()
    plt.savefig(FOLDER_MD / 'R13_incertidumbre_densidad_por_categoria.png', bbox_inches='tight')
    plt.close()

    # R14 medium
    plt.figure(figsize=(10, 6))
    df_scatter = df_plot.dropna(subset=['incertidumbre_pct', 'err_vol_max_pct'])
    for riesgo in df_scatter['nivel_riesgo'].unique():
        subset = df_scatter[df_scatter['nivel_riesgo'] == riesgo]
        plt.scatter(subset['incertidumbre_pct'], subset['err_vol_max_pct'],
                    s=100, alpha=0.7, label=riesgo,
                    color=colores_riesgo[riesgo], edgecolors='black')
    for _, row in df_scatter.iterrows():
        plt.annotate(row['categoria'], (row['incertidumbre_pct'], row['err_vol_max_pct']),
                     textcoords="offset points", xytext=(5, 0), ha='left', fontsize=8, alpha=0.8)
    plt.xlabel('Incertidumbre en densidad (%)')
    plt.ylabel('Error volumétrico máximo estimado (%)')
    plt.title('R14 Medium: Incertidumbre vs Error Volumétrico\n(Densidades Medium)')
    plt.grid(True, linestyle='--', alpha=0.3)
    plt.legend()
    plt.tight_layout()
    plt.savefig(FOLDER_MD / 'R14_incertidumbre_vs_error.png', bbox_inches='tight')
    plt.close()

    # R15 medium
    plt.figure(figsize=(6, 6))
    orden = ['Bajo', 'Moderado', 'Alto']
    conteo_riesgo = df_plot['nivel_riesgo'].value_counts().reindex(orden).fillna(0).astype(int)
    colores_pie = [colores_riesgo[n] for n in conteo_riesgo.index]
    plt.pie(conteo_riesgo, labels=conteo_riesgo.index, autopct='%1.1f%%',
            colors=colores_pie, startangle=90, wedgeprops={'edgecolor': 'white'})
    plt.title(f'R15 Medium: Nivel de riesgo por categoría\n(n={len(df_plot)} categorías)')
    plt.tight_layout()
    plt.savefig(FOLDER_MD / 'R15_distribucion_riesgo.png', bbox_inches='tight')
    plt.close()

    print(f"  ✅ Gráficos medium generados en densidades/medium/")

def generar_graficos_sensibilidad(df_sens):
    if df_sens is None:
        print("⚠️  Sin datos de sensibilidad. Saltando R13–R15.")
        return
    print("📈 Generando gráficos de sensibilidad R13–R15...")

    df_plot = df_sens[df_sens['nivel_riesgo'] != 'Sin datos suficientes'].copy()
    df_plot = df_plot.sort_values('incertidumbre_pct', ascending=True)

    colores_riesgo = {'Bajo': '#2ecc71', 'Moderado': '#f1c40f', 'Alto': '#e74c3c'}

    # R13
    plt.figure(figsize=(12, 8))
    bar_colors = [colores_riesgo[r] for r in df_plot['nivel_riesgo']]
    plt.barh(df_plot['categoria'], df_plot['incertidumbre_pct'], color=bar_colors, edgecolor='black')
    plt.xlabel('Incertidumbre en densidad (%)', fontsize=12)
    plt.title('R13: Incertidumbre estimada en la densidad por categoría de alimento\n(ancho del IC95 / media)', fontsize=14)
    for i, (val, _) in enumerate(zip(df_plot['incertidumbre_pct'], df_plot['categoria'])):
        plt.text(val + 1, i, f'{val:.1f}%', va='center', fontsize=9)
    from matplotlib.patches import Patch
    legend_elements = [Patch(facecolor=colores_riesgo['Bajo'],     label='Riesgo Bajo'),
                       Patch(facecolor=colores_riesgo['Moderado'], label='Riesgo Moderado'),
                       Patch(facecolor=colores_riesgo['Alto'],     label='Riesgo Alto')]
    plt.legend(handles=legend_elements, loc='lower right')
    plt.tight_layout()
    plt.savefig(FOLDER_DENS / 'R13_incertidumbre_densidad_por_categoria.png')
    plt.close()

    # R14
    plt.figure(figsize=(10, 6))
    df_scatter = df_plot.dropna(subset=['incertidumbre_pct', 'err_vol_max_pct'])
    for riesgo in df_scatter['nivel_riesgo'].unique():
        subset = df_scatter[df_scatter['nivel_riesgo'] == riesgo]
        plt.scatter(subset['incertidumbre_pct'], subset['err_vol_max_pct'],
                    s=100, alpha=0.7, label=riesgo,
                    color=colores_riesgo[riesgo], edgecolors='black')
    for _, row in df_scatter.iterrows():
        plt.annotate(row['categoria'], (row['incertidumbre_pct'], row['err_vol_max_pct']),
                     textcoords="offset points", xytext=(5, 0), ha='left', fontsize=8, alpha=0.8)
    plt.xlabel('Incertidumbre en densidad (%)')
    plt.ylabel('Error volumétrico máximo estimado (%)')
    plt.title('R14: Relación entre incertidumbre de densidad y error volumétrico potencial')
    plt.grid(True, linestyle='--', alpha=0.3)
    plt.legend()
    plt.tight_layout()
    plt.savefig(FOLDER_DENS / 'R14_incertidumbre_vs_error.png')
    plt.close()

    # R15
    plt.figure(figsize=(6, 6))
    orden = ['Bajo', 'Moderado', 'Alto']
    conteo_riesgo = df_plot['nivel_riesgo'].value_counts().reindex(orden).fillna(0).astype(int)
    colores_pie = [colores_riesgo[n] for n in conteo_riesgo.index]
    plt.pie(conteo_riesgo, labels=conteo_riesgo.index, autopct='%1.1f%%',
            colors=colores_pie, startangle=90, wedgeprops={'edgecolor': 'white'})
    plt.title(f'R15: Nivel de riesgo por categoría (n={len(df_plot)} categorías)')
    plt.tight_layout()
    plt.savefig(FOLDER_DENS / 'R15_distribucion_riesgo.png')
    plt.close()

    print("  ✅ R13–R15 generados.")


# ==========================================
# 7. GRÁFICOS MAE y RMSE de R3, R4, R5, R9, R11
# ==========================================

def _sep(lineas, titulo=''):
    lineas.append('')
    lineas.append('=' * 65)
    if titulo:
        lineas.append(f'  {titulo}')
        lineas.append('=' * 65)

def _sub(lineas, titulo):
    lineas.append('')
    lineas.append(f'--- {titulo} ---')

def _guardar(lineas, path):
    lineas.append('')
    lineas.append('=' * 65)
    lineas.append('  Fin del archivo.')
    lineas.append('=' * 65)
    with open(path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lineas))
    print(f"  ✅ Exportado → {path}")


# ==========================================
# TXT 1: ERRORES CRUDOS
# ==========================================
def exportar_errores_crudo(df_crudo, df_match, data):
    df_crudo  = _preparar_df(df_crudo)
    recipes_validas = [
        r for r in data['recipes']
        if not any(i['conversion_fuente'] == 'csv_unidades' for i in r['ingredients_breakdown'])
    ]
    n = len(df_crudo)
    L = []

    _sep(L, 'ERRORES CRUDOS — ANÁLISIS NUTRICIONAL DE RECETAS')
    L.append(f'  Recetas analizadas (excluidas csv_unidades): {n}')
    L.append(f'  Recetas excluidas por csv_unidades: {len(data["recipes"]) - n}')

    # R1: Matcheo
    _sep(L, 'R1: DISTRIBUCIÓN DE MÉTODOS DE HOMOLOGACIÓN')
    counts = df_match['metodo'].value_counts()
    for metodo, cnt in counts.items():
        L.append(f'  {metodo:<20s}: {cnt:3d}  ({cnt/len(df_match)*100:.1f}%)')
    L.append(f'  TOTAL ingredientes: {len(df_match)}')

    # R2a/R2b: MAPE crudo
    cats = ['excelente', 'bueno', 'moderado', 'estructural']
    _sep(L, 'R2a/R2b: CONFIABILIDAD POR MAPE (crudo)')
    nutrientes_cols = [
        ('Energía','Err_Energia_%'), ('Proteína','Err_Proteina_%'),
        ('Grasa','Err_Grasa_%'),     ('Carbohidratos','Err_CHO_%'),
    ]
    for nombre, col in nutrientes_cols:
        _sub(L, nombre)
        estado = df_crudo[col].apply(clasificar_estado)
        conteo = estado.value_counts().reindex(cats).fillna(0).astype(int)
        for cat in cats:
            v = conteo[cat]
            L.append(f'    {cat:<12s}: {v:2d}  ({v/n*100:.0f}%)')
    _sub(L, 'Global (promedio 4 macros)')
    for cat in cats:
        v = df_crudo['Estado'].value_counts().reindex(cats).fillna(0).astype(int)[cat]
        L.append(f'    {cat:<12s}: {v:2d}  ({v/n*100:.0f}%)')

    # R3a/R3b: MAE crudo
    UMBRALES_MAE = {
        'Energía':       {'excelente': 50,  'bueno': 120, 'moderado': 250},
        'Proteína':      {'excelente': 2,   'bueno': 6,   'moderado': 15},
        'Grasa':         {'excelente': 1.5, 'bueno': 4,   'moderado': 10},
        'Carbohidratos': {'excelente': 5,   'bueno': 15,  'moderado': 35},
    }
    def clas_mae(v, nom):
        u = UMBRALES_MAE[nom]
        if v < u['excelente']: return 'excelente'
        elif v < u['bueno']:   return 'bueno'
        elif v < u['moderado']:return 'moderado'
        else:                  return 'estructural'

    nutrientes_abs = [
        ('Energía','Pred_Energia','GT_Energia','kcal'),
        ('Proteína','Pred_Proteina','GT_Proteina','g'),
        ('Grasa','Pred_Grasa','GT_Grasa','g'),
        ('Carbohidratos','Pred_CHO','GT_CHO','g'),
    ]
    _sep(L, 'R3a/R3b: CONFIABILIDAD POR MAE (crudo)')
    for nombre, cp, cg, unidad in nutrientes_abs:
        _sub(L, f'{nombre} ({unidad})')
        mae_s = (df_crudo[cp] - df_crudo[cg]).abs()
        L.append(f'    MAE medio  : {mae_s.mean():.2f} {unidad}')
        L.append(f'    MAE mediana: {mae_s.median():.2f} {unidad}')
        L.append(f'    MAE max    : {mae_s.max():.2f} {unidad}')
        conteo = mae_s.apply(lambda v: clas_mae(v, nombre)).value_counts().reindex(cats).fillna(0).astype(int)
        for cat in cats:
            v = conteo[cat]
            L.append(f'    {cat:<12s}: {v:2d}  ({v/n*100:.0f}%)')

    # R4a/R4b: RMSE crudo
    _sep(L, 'R4a/R4b: CONFIABILIDAD POR RMSE (crudo)')
    for nombre, cp, cg, unidad in nutrientes_abs:
        _sub(L, f'{nombre} ({unidad})')
        rmse_s = (df_crudo[cp] - df_crudo[cg]).pow(2).apply(np.sqrt)
        L.append(f'    RMSE medio  : {rmse_s.mean():.2f} {unidad}')
        L.append(f'    RMSE mediana: {rmse_s.median():.2f} {unidad}')
        L.append(f'    RMSE max    : {rmse_s.max():.2f} {unidad}')
        conteo = rmse_s.apply(lambda v: clas_mae(v, nombre)).value_counts().reindex(cats).fillna(0).astype(int)
        for cat in cats:
            v = conteo[cat]
            L.append(f'    {cat:<12s}: {v:2d}  ({v/n*100:.0f}%)')

    # R3: Error medio por nutriente
    _sep(L, 'R3: ERROR MEDIO POR NUTRIENTE (crudo)')
    L.append(f'  {"Nutriente":<15} {"MAPE%":>8} {"std":>7} {"min":>7} {"max":>7} {"MAE":>10} {"RMSE":>10}')
    L.append('  ' + '-' * 70)
    for nombre, cp, cg, unidad in [
        ('Energía','Pred_Energia','GT_Energia','kcal'),
        ('Proteína','Pred_Proteina','GT_Proteina','g'),
        ('Grasa','Pred_Grasa','GT_Grasa','g'),
        ('CHO','Pred_CHO','GT_CHO','g'),
        ('Sodio','Pred_Sodio','GT_Sodio','mg'),
    ]:
        col_mape = {'Energía':'Err_Energia_%','Proteína':'Err_Proteina_%',
                    'Grasa':'Err_Grasa_%','CHO':'Err_CHO_%','Sodio':'Err_Sodio_%'}[nombre]
        mape = df_crudo[col_mape].mean()
        std  = df_crudo[col_mape].std()
        mn   = df_crudo[col_mape].min()
        mx   = df_crudo[col_mape].max()
        mae  = (df_crudo[cp] - df_crudo[cg]).abs().mean()
        rmse = np.sqrt(((df_crudo[cp] - df_crudo[cg])**2).mean())
        L.append(f'  {nombre:<15} {mape:>7.1f}% {std:>7.1f} {mn:>7.1f} {mx:>7.1f} {mae:>8.2f}{unidad} {rmse:>8.2f}{unidad}')

    # R4: Top recetas por error
    _sep(L, 'R4: TOP RECETAS POR ERROR (crudo)')
    df_crudo['MAPE_global'] = df_crudo[['Err_Energia_%','Err_Proteina_%','Err_Grasa_%','Err_CHO_%']].mean(axis=1)
    df_crudo['MAE_E']  = (df_crudo['Pred_Energia'] - df_crudo['GT_Energia']).abs()
    df_crudo['RMSE_E'] = (df_crudo['Pred_Energia'] - df_crudo['GT_Energia']).pow(2).apply(np.sqrt)
    L.append(f'  {"ID":<4} {"Receta":<38} {"MAPE%":>7} {"MAE_E(kcal)":>12} {"RMSE_E(kcal)":>13}')
    L.append('  ' + '-' * 80)
    for _, row in df_crudo.sort_values('MAPE_global', ascending=False).iterrows():
        L.append(f'  {int(row["ID"]):<4} {row["Titulo"][:37]:<38} {row["MAPE_global"]:>6.1f}% {row["MAE_E"]:>11.1f} {row["RMSE_E"]:>12.1f}')

    # R10: Top ingredientes
    _sep(L, 'R10: TOP 15 INGREDIENTES POR APORTE CALÓRICO ACUMULADO')
    ing_kcal = defaultdict(float); ing_rec = defaultdict(set)
    for r in recipes_validas:
        for ing in r['ingredients_breakdown']:
            ing_kcal[ing['ingredient']] += ing['nutrition_crudo'].get('energy_kcal', 0)
            ing_rec[ing['ingredient']].add(r['recipe_id'])
    for i, (ing, kcal) in enumerate(sorted(ing_kcal.items(), key=lambda x: x[1], reverse=True)[:15], 1):
        L.append(f'  {i:>2}. {ing[:45]:<45} {kcal:>8.1f} kcal  ({len(ing_rec[ing])} recetas)')

    # R11: Fuente de conversión (crudo)
    _sep(L, 'R11: ERROR POR FUENTE DE CONVERSIÓN — Energía (crudo)')
    etiq = {'densidad':'Densidad','conversion_gen':'Conv. genérica','default_gramos':'Default gramos'}
    L.append(f'  {"Fuente":<22} {"n":>3}  {"MAPE%":>7}  {"MAE(kcal)":>10}  {"RMSE(kcal)":>11}')
    L.append('  ' + '-' * 60)
    for fuente, label in etiq.items():
        vals_mape, vals_mae, vals_rmse = [], [], []
        for r in recipes_validas:
            fuentes = set(i['conversion_fuente'] for i in r['ingredients_breakdown'])
            if fuente not in fuentes: continue
            pred = r['predicted_nutrition'].get('energy_kcal')
            gt   = r['ground_truth'].get('energy_kcal')
            if pred is None or gt is None: continue
            vals_mape.append(r['errors'].get('energy_kcal', 0))
            vals_mae.append(abs(pred - gt))
            vals_rmse.append(np.sqrt((pred - gt)**2))
        if vals_mape:
            L.append(f'  {label:<22} {len(vals_mape):>3}  {np.mean(vals_mape):>6.1f}%  {np.mean(vals_mae):>10.1f}  {np.mean(vals_rmse):>11.1f}')

    # R12: Cobertura de matcheo
    _sep(L, 'R12: COBERTURA DE MATCHEO POR RECETA')
    L.append(f'  {"Receta":<40} {"Matched":>8} {"Total":>6} {"Cobertura":>10}')
    L.append('  ' + '-' * 68)
    for r in sorted(recipes_validas, key=lambda x: x['match_coverage']['matched']/max(x['match_coverage']['total'],1)):
        mc = r['match_coverage']
        pct = mc['matched']/mc['total']*100 if mc['total'] > 0 else 0
        L.append(f'  {r["title"][:39]:<40} {mc["matched"]:>8} {mc["total"]:>6} {pct:>9.0f}%')

    # R7/R8: Predicción vs GT por receta (crudo)
    _sep(L, 'R7/R8: PREDICCIÓN VS GROUND TRUTH POR RECETA (crudo)')
    cols_pred = [('Energía','Pred_Energia','GT_Energia','kcal'),
                 ('Proteína','Pred_Proteina','GT_Proteina','g'),
                 ('Grasa','Pred_Grasa','GT_Grasa','g'),
                 ('CHO','Pred_CHO','GT_CHO','g')]
    for nombre, cp, cg, unidad in cols_pred:
        _sub(L, f'{nombre} — MAE medio: {(df_crudo[cp]-df_crudo[cg]).abs().mean():.2f} {unidad}  |  RMSE: {np.sqrt(((df_crudo[cp]-df_crudo[cg])**2).mean()):.2f} {unidad}')
        L.append(f'    {"ID":<4} {"Receta":<38} {"Pred":>8} {"GT":>8} {"MAE":>8} {"RMSE":>8}')
        L.append('    ' + '-' * 72)
        for _, row in df_crudo.iterrows():
            mae_  = abs(row[cp] - row[cg])
            rmse_ = np.sqrt((row[cp] - row[cg])**2)
            L.append(f'    {int(row["ID"]):<4} {row["Titulo"][:37]:<38} {row[cp]:>8.1f} {row[cg]:>8.1f} {mae_:>8.2f} {rmse_:>8.2f}')

    _guardar(L, FOLDER_CRUDO / 'errores_crudo.txt')


# ==========================================
# TXT 2: ERRORES COMPARACIÓN (crudo vs cocido)
# ==========================================
def exportar_errores_comparacion(df_crudo, df_cocido, data):
    df_crudo  = _preparar_df(df_crudo)
    df_cocido = _preparar_df(df_cocido)
    recipes_validas = [
        r for r in data['recipes']
        if not any(i['conversion_fuente'] == 'csv_unidades' for i in r['ingredients_breakdown'])
    ]
    n = len(df_crudo)
    L = []

    _sep(L, 'COMPARACIÓN CRUDO vs COCIDO (Factor FAO)')
    L.append(f'  Recetas comparadas: {n}')

    # R5: FAO — tabla resumen por nutriente
    _sep(L, 'R5: REDUCCIÓN DEL ERROR CON FACTOR FAO — por nutriente')
    metricas_fao = [
        ('Energía','Pred_Energia','GT_Energia','Pred_Energia_cocido','Err_Energia_%','Err_Energia_cocido_%','kcal'),
        ('Proteína','Pred_Proteina','GT_Proteina','Pred_Proteina_cocido','Err_Proteina_%','Err_Proteina_cocido_%','g'),
        ('Grasa','Pred_Grasa','GT_Grasa','Pred_Grasa_cocido','Err_Grasa_%','Err_Grasa_cocido_%','g'),
        ('CHO','Pred_CHO','GT_CHO','Pred_CHO_cocido','Err_CHO_%','Err_CHO_cocido_%','g'),
        ('Sodio','Pred_Sodio','GT_Sodio','Pred_Sodio_cocido','Err_Sodio_%','Err_Sodio_cocido_%','mg'),
    ]
    ids_co   = df_cocido['ID'].tolist()
    crudo_s  = df_crudo[df_crudo['ID'].isin(ids_co)].copy()
    cocido_s = df_cocido.copy()

    L.append(f'  {"Nutriente":<14} {"MAPE crudo":>11} {"MAPE cocido":>12} {"Δ MAPE":>8} {"MAE crudo":>10} {"MAE cocido":>11} {"Δ MAE":>8} {"RMSE crudo":>11} {"RMSE cocido":>12} {"Δ RMSE":>8}')
    L.append('  ' + '-' * 112)
    for nombre, cp, cg, cpc, ce, ceco, unidad in metricas_fao:
        mape_c  = crudo_s[ce].mean()
        mape_co = cocido_s[ceco].mean() if ceco in cocido_s.columns else np.nan
        mae_c   = (crudo_s[cp]  - crudo_s[cg]).abs().mean()
        mae_co  = (cocido_s[cpc] - cocido_s[cg]).abs().mean()
        rmse_c  = np.sqrt(((crudo_s[cp]  - crudo_s[cg])**2).mean())
        rmse_co = np.sqrt(((cocido_s[cpc] - cocido_s[cg])**2).mean())
        d_mape = mape_c - mape_co; d_mae = mae_c - mae_co; d_rmse = rmse_c - rmse_co
        s = lambda v: ('+' if v>=0 else '') + f'{v:.1f}'
        L.append(f'  {nombre:<14} {mape_c:>10.1f}% {mape_co:>11.1f}% {s(d_mape):>8}pp {mae_c:>8.2f}{unidad} {mae_co:>9.2f}{unidad} {s(d_mae):>8} {rmse_c:>9.2f}{unidad} {rmse_co:>10.2f}{unidad} {s(d_rmse):>8}')

    # R9: Impacto FAO por receta
    _sep(L, 'R9: IMPACTO DEL FACTOR FAO POR RECETA (Energía)')
    L.append(f'  {"ID":<4} {"Receta":<38} {"MAPE crudo":>11} {"MAPE cocido":>12} {"Δ MAPE":>8} {"Δ MAE(kcal)":>12} {"Δ RMSE(kcal)":>13} {"Mejora?":>8}')
    L.append('  ' + '-' * 115)
    for _, row_co in df_cocido.sort_values('Mejora_energia_pp', ascending=False).iterrows():
        row_c = df_crudo[df_crudo['ID'] == row_co['ID']]
        if row_c.empty: continue
        row_c = row_c.iloc[0]
        gt = row_c['GT_Energia']
        d_mape = row_c['Err_Energia_%'] - row_co['Err_Energia_cocido_%']
        d_mae  = abs(row_c['Pred_Energia'] - gt) - abs(row_co['Pred_Energia_cocido'] - gt)
        d_rmse = np.sqrt((row_c['Pred_Energia']-gt)**2) - np.sqrt((row_co['Pred_Energia_cocido']-gt)**2)
        mejora = '✓' if d_mape >= 0 else '✗'
        s = lambda v: ('+' if v>=0 else '') + f'{v:.1f}'
        L.append(f'  {int(row_c["ID"]):<4} {row_c["Titulo"][:37]:<38} {row_c["Err_Energia_%"]:>10.1f}% {row_co["Err_Energia_cocido_%"]:>11.1f}% {s(d_mape):>8}pp {s(d_mae):>12} {s(d_rmse):>13} {mejora:>8}')

    # R2a/R2b: MAPE clasificación por nutriente crudo vs cocido
    _sep(L, 'R2a/R2b: CLASIFICACIÓN MAPE — CRUDO vs COCIDO')
    cats = ['excelente','bueno','moderado','estructural']
    col_map_c  = {'Energía':'Err_Energia_%','Proteína':'Err_Proteina_%','Grasa':'Err_Grasa_%','Carbohidratos':'Err_CHO_%'}
    col_map_co = {'Energía':'Err_Energia_cocido_%','Proteína':'Err_Proteina_cocido_%','Grasa':'Err_Grasa_cocido_%','Carbohidratos':'Err_CHO_cocido_%'}
    for nombre in ['Energía','Proteína','Grasa','Carbohidratos']:
        _sub(L, nombre)
        L.append(f'    {"Categoría":<14} {"Crudo":>8} {"Cocido":>8} {"Δ":>6}')
        L.append('    ' + '-' * 40)
        cnt_c  = df_crudo[col_map_c[nombre]].apply(clasificar_estado).value_counts().reindex(cats).fillna(0).astype(int)
        cnt_co = df_cocido[col_map_co[nombre]].apply(clasificar_estado).value_counts().reindex(cats).fillna(0).astype(int)
        for cat in cats:
            vc = cnt_c[cat]; vco = cnt_co[cat]
            L.append(f'    {cat:<14} {vc:>5} ({vc/n*100:.0f}%) {vco:>5} ({vco/n*100:.0f}%)  {vco-vc:>+4}')

    # R7/R8 cocido: Predicción vs GT por receta
    _sep(L, 'R7/R8: PREDICCIÓN vs GROUND TRUTH POR RECETA (cocido)')
    cols_pred = [('Energía','Pred_Energia','GT_Energia','kcal'),
                 ('Proteína','Pred_Proteina','GT_Proteina','g'),
                 ('Grasa','Pred_Grasa','GT_Grasa','g'),
                 ('CHO','Pred_CHO','GT_CHO','g')]
    for nombre, cp, cg, unidad in cols_pred:
        _sub(L, f'{nombre} — MAE medio: {(df_cocido[cp]-df_cocido[cg]).abs().mean():.2f} {unidad}  |  RMSE: {np.sqrt(((df_cocido[cp]-df_cocido[cg])**2).mean()):.2f} {unidad}')
        L.append(f'    {"ID":<4} {"Receta":<38} {"Pred cocido":>11} {"GT":>8} {"MAE":>8} {"RMSE":>8}')
        L.append('    ' + '-' * 80)
        for _, row in df_cocido.iterrows():
            mae_  = abs(row[cp] - row[cg])
            rmse_ = np.sqrt((row[cp] - row[cg])**2)
            L.append(f'    {int(row["ID"]):<4} {row["Titulo"][:37]:<38} {row[cp]:>11.1f} {row[cg]:>8.1f} {mae_:>8.2f} {rmse_:>8.2f}')

    # R11 cocido: Fuente de conversión
    _sep(L, 'R11: ERROR POR FUENTE DE CONVERSIÓN — Energía (cocido)')
    etiq = {'densidad':'Densidad','conversion_gen':'Conv. genérica','default_gramos':'Default gramos'}
    L.append(f'  {"Fuente":<22} {"n":>3}  {"MAPE%":>7}  {"MAE(kcal)":>10}  {"RMSE(kcal)":>11}')
    L.append('  ' + '-' * 60)
    for fuente, label in etiq.items():
        vals_mape, vals_mae, vals_rmse = [], [], []
        for r in recipes_validas:
            fuentes = set(i['conversion_fuente'] for i in r['ingredients_breakdown'])
            if fuente not in fuentes: continue
            pred_co = r.get('predicted_nutrition_cocido', {}).get('energy_kcal')
            gt      = r['ground_truth'].get('energy_kcal')
            err_co  = r.get('errors_cocido', {}).get('energy_kcal')
            if pred_co is None or gt is None: continue
            vals_mape.append(err_co or 0)
            vals_mae.append(abs(pred_co - gt))
            vals_rmse.append(np.sqrt((pred_co - gt)**2))
        if vals_mape:
            L.append(f'  {label:<22} {len(vals_mape):>3}  {np.mean(vals_mape):>6.1f}%  {np.mean(vals_mae):>10.1f}  {np.mean(vals_rmse):>11.1f}')

    _guardar(L, FOLDER_COMP / 'errores_comparacion.txt')


# ==========================================
# TXT 3: DENSIDADES
# ==========================================
def exportar_densidades(df_sens, df_sens_bl=None, df_match_bl=None, df_sens_md=None, df_match_md=None):
    if df_sens is None:
        print("  ⚠️  Sin datos de sensibilidad. Saltando densidades.txt.")
        return
    L = []
    _sep(L, 'ANÁLISIS DE SENSIBILIDAD DE DENSIDADES VOLUMÉTRICAS')
    L.append(f'  Total categorías analizadas: {len(df_sens)}')
    sin_datos = df_sens[df_sens['nivel_riesgo'] == 'Sin datos suficientes']
    L.append(f'  Sin datos suficientes: {len(sin_datos)} categorías')

    # Resumen por nivel de riesgo
    _sep(L, 'DISTRIBUCIÓN DE NIVEL DE RIESGO')
    df_plot = df_sens[df_sens['nivel_riesgo'] != 'Sin datos suficientes'].copy()
    conteo_riesgo = df_plot['nivel_riesgo'].value_counts().reindex(['Bajo','Moderado','Alto']).fillna(0).astype(int)
    for nivel, cnt in conteo_riesgo.items():
        pct = cnt / len(df_plot) * 100
        L.append(f'  {nivel:<12}: {cnt:2d} categorías ({pct:.0f}%)')

    # Detalle por nivel
    for nivel in ['Alto', 'Moderado', 'Bajo']:
        _sep(L, f'RIESGO {nivel.upper()}')
        subset = df_plot[df_plot['nivel_riesgo'] == nivel].sort_values('incertidumbre_pct', ascending=False)
        L.append(f'  {"Categoría":<45} {"Incertidumbre%":>15} {"Err Vol Max%":>13} {"N Matcheos":>11}')
        L.append('  ' + '-' * 88)
        for _, row in subset.iterrows():
            err_vol = row.get('err_vol_max_pct', 'N/A')
            n_match = row.get('n_matcheos', 'N/A')
            err_str = f'{err_vol:.1f}' if isinstance(err_vol, float) else str(err_vol)
            n_str   = f'{n_match}' if n_match != 'N/A' else 'N/A'
            L.append(f'  {row["categoria"]:<45} {row["incertidumbre_pct"]:>14.1f}% {err_str:>13} {n_str:>11}')

    # Categorías sin datos suficientes
    if len(sin_datos) > 0:
        _sep(L, 'SIN DATOS SUFICIENTES')
        for _, row in sin_datos.iterrows():
            L.append(f'  • {row["categoria"]}')

    # Estadísticas globales
    _sep(L, 'ESTADÍSTICAS GLOBALES DE INCERTIDUMBRE')
    L.append(f'  Incertidumbre media  : {df_plot["incertidumbre_pct"].mean():.2f}%')
    L.append(f'  Incertidumbre mediana: {df_plot["incertidumbre_pct"].median():.2f}%')
    L.append(f'  Incertidumbre máx    : {df_plot["incertidumbre_pct"].max():.2f}%  ({df_plot.loc[df_plot["incertidumbre_pct"].idxmax(), "categoria"]})')
    L.append(f'  Incertidumbre mín    : {df_plot["incertidumbre_pct"].min():.2f}%  ({df_plot.loc[df_plot["incertidumbre_pct"].idxmin(), "categoria"]})')
    if 'err_vol_max_pct' in df_plot.columns:
        df_ev = df_plot.dropna(subset=['err_vol_max_pct'])
        if len(df_ev) > 0:
            L.append(f'  Error vol. max medio : {df_ev["err_vol_max_pct"].mean():.2f}%')
            L.append(f'  Error vol. max máx   : {df_ev["err_vol_max_pct"].max():.2f}%  ({df_ev.loc[df_ev["err_vol_max_pct"].idxmax(), "categoria"]})')

    # ---- Sección comparativa con baseline ----
    if df_sens_bl is not None:
        _sep(L, 'COMPARACIÓN CON BASELINE DE DENSIDADES')
        df_bl_plot = df_sens_bl[df_sens_bl['nivel_riesgo'] != 'Sin datos suficientes'].copy()

        L.append(f'  {"Métrica":<35} {"Actual":>10} {"Baseline":>10} {"Δ":>8}')
        L.append('  ' + '-' * 67)

        for nivel in ['Bajo', 'Moderado', 'Alto']:
            n_act = (df_plot['nivel_riesgo'] == nivel).sum()
            n_bl  = (df_bl_plot['nivel_riesgo'] == nivel).sum()
            L.append(f'  Categorías Riesgo {nivel:<16} {n_act:>10} {n_bl:>10} {n_act-n_bl:>+8}')

        L.append('')
        inc_act = df_plot['incertidumbre_pct'].mean()
        inc_bl  = df_bl_plot['incertidumbre_pct'].mean()
        L.append(f'  {"Incertidumbre media (%)":<35} {inc_act:>9.2f}% {inc_bl:>9.2f}% {inc_act-inc_bl:>+7.2f}pp')

        if 'err_vol_max_pct' in df_plot.columns and 'err_vol_max_pct' in df_bl_plot.columns:
            ev_act = df_plot['err_vol_max_pct'].dropna().mean()
            ev_bl  = df_bl_plot['err_vol_max_pct'].dropna().mean()
            L.append(f'  {"Error vol. max medio (%)":<35} {ev_act:>9.2f}% {ev_bl:>9.2f}% {ev_act-ev_bl:>+7.2f}pp')

        _sub(L, 'Categorías que cambiaron de nivel de riesgo')
        comunes = set(df_plot['categoria']) & set(df_bl_plot['categoria'])
        cambios = [(cat,
                    df_plot[df_plot['categoria']==cat]['nivel_riesgo'].values[0],
                    df_bl_plot[df_bl_plot['categoria']==cat]['nivel_riesgo'].values[0])
                   for cat in comunes
                   if df_plot[df_plot['categoria']==cat]['nivel_riesgo'].values[0] !=
                      df_bl_plot[df_bl_plot['categoria']==cat]['nivel_riesgo'].values[0]]
        if cambios:
            for cat, nivel_act, nivel_bl in cambios:
                L.append(f'    {cat:<45} Actual: {nivel_act}  Baseline: {nivel_bl}')
        else:
            L.append('    Ninguna categoría cambió de nivel de riesgo.')

        if df_match_bl is not None:
            _sub(L, 'Homologación baseline')
            counts_bl = df_match_bl['metodo'].value_counts()
            for metodo, cnt in counts_bl.items():
                L.append(f'    {metodo:<20s}: {cnt:3d}  ({cnt/len(df_match_bl)*100:.1f}%)')
            L.append(f'    TOTAL ingredientes baseline: {len(df_match_bl)}')

    # ---- Sección medium ----
    if df_sens_md is not None:
        _sep(L, 'COMPARACIÓN CON MEDIUM DE DENSIDADES')
        df_md_plot = df_sens_md[df_sens_md['nivel_riesgo'] != 'Sin datos suficientes'].copy()

        L.append(f'  {"Métrica":<35} {"Actual":>10} {"Medium":>10} {"Δ":>8}')
        L.append('  ' + '-' * 67)

        for nivel in ['Bajo', 'Moderado', 'Alto']:
            n_act = (df_plot['nivel_riesgo'] == nivel).sum()
            n_md  = (df_md_plot['nivel_riesgo'] == nivel).sum()
            L.append(f'  Categorías Riesgo {nivel:<16} {n_act:>10} {n_md:>10} {n_act-n_md:>+8}')

        L.append('')
        inc_act = df_plot['incertidumbre_pct'].mean()
        inc_md  = df_md_plot['incertidumbre_pct'].mean()
        L.append(f'  {"Incertidumbre media (%)":<35} {inc_act:>9.2f}% {inc_md:>9.2f}% {inc_act-inc_md:>+7.2f}pp')

        if 'err_vol_max_pct' in df_plot.columns and 'err_vol_max_pct' in df_md_plot.columns:
            ev_act = df_plot['err_vol_max_pct'].dropna().mean()
            ev_md  = df_md_plot['err_vol_max_pct'].dropna().mean()
            L.append(f'  {"Error vol. max medio (%)":<35} {ev_act:>9.2f}% {ev_md:>9.2f}% {ev_act-ev_md:>+7.2f}pp')

        _sub(L, 'Categorías que cambiaron de nivel de riesgo (vs Medium)')
        comunes = set(df_plot['categoria']) & set(df_md_plot['categoria'])
        cambios = [(cat,
                    df_plot[df_plot['categoria']==cat]['nivel_riesgo'].values[0],
                    df_md_plot[df_md_plot['categoria']==cat]['nivel_riesgo'].values[0])
                   for cat in comunes
                   if df_plot[df_plot['categoria']==cat]['nivel_riesgo'].values[0] !=
                      df_md_plot[df_md_plot['categoria']==cat]['nivel_riesgo'].values[0]]
        if cambios:
            for cat, nivel_act, nivel_md in cambios:
                L.append(f'    {cat:<45} Actual: {nivel_act}  Medium: {nivel_md}')
        else:
            L.append('    Ninguna categoría cambió de nivel de riesgo.')

        if df_match_md is not None:
            _sub(L, 'Homologación medium')
            counts_md = df_match_md['metodo'].value_counts()
            for metodo, cnt in counts_md.items():
                L.append(f'    {metodo:<20s}: {cnt:3d}  ({cnt/len(df_match_md)*100:.1f}%)')
            L.append(f'    TOTAL ingredientes medium: {len(df_match_md)}')

    _guardar(L, FOLDER_DENS / 'densidades.txt')



# ==========================================
# TXT COCIDO
# ==========================================
def exportar_errores_cocido(df_cocido, data):
    df_cocido = _preparar_df(df_cocido)
    recipes_validas = [
        r for r in data['recipes']
        if not any(i['conversion_fuente'] == 'csv_unidades' for i in r['ingredients_breakdown'])
    ]
    n = len(df_cocido)
    L = []

    _sep(L, 'ERRORES COCIDO (Factor FAO) — ANÁLISIS NUTRICIONAL')
    L.append(f'  Recetas analizadas: {n}')

    cats = ['excelente', 'bueno', 'moderado', 'estructural']
    UMBRALES_MAE = {
        'Energía':       {'excelente': 50,  'bueno': 120, 'moderado': 250},
        'Proteína':      {'excelente': 2,   'bueno': 6,   'moderado': 15},
        'Grasa':         {'excelente': 1.5, 'bueno': 4,   'moderado': 10},
        'Carbohidratos': {'excelente': 5,   'bueno': 15,  'moderado': 35},
    }
    def clas_mae(v, nom):
        u = UMBRALES_MAE[nom]
        if v < u['excelente']: return 'excelente'
        elif v < u['bueno']:   return 'bueno'
        elif v < u['moderado']:return 'moderado'
        else:                  return 'estructural'

    nutrientes_cols = [
        ('Energía','Err_Energia_%'), ('Proteína','Err_Proteina_%'),
        ('Grasa','Err_Grasa_%'),     ('Carbohidratos','Err_CHO_%'),
    ]
    nutrientes_abs = [
        ('Energía','Pred_Energia','GT_Energia','kcal'),
        ('Proteína','Pred_Proteina','GT_Proteina','g'),
        ('Grasa','Pred_Grasa','GT_Grasa','g'),
        ('Carbohidratos','Pred_CHO','GT_CHO','g'),
    ]

    # R2a/R2b: MAPE cocido
    _sep(L, 'R2a/R2b: CONFIABILIDAD POR MAPE (cocido)')
    for nombre, col in nutrientes_cols:
        _sub(L, nombre)
        estado = df_cocido[col].apply(clasificar_estado)
        conteo = estado.value_counts().reindex(cats).fillna(0).astype(int)
        for cat in cats:
            v = conteo[cat]
            L.append(f'    {cat:<12s}: {v:2d}  ({v/n*100:.0f}%)')
    _sub(L, 'Global (promedio 4 macros)')
    for cat in cats:
        v = df_cocido['Estado'].value_counts().reindex(cats).fillna(0).astype(int)[cat]
        L.append(f'    {cat:<12s}: {v:2d}  ({v/n*100:.0f}%)')

    # R3a/R3b: MAE cocido
    _sep(L, 'R3a/R3b: CONFIABILIDAD POR MAE (cocido)')
    for nombre, cp, cg, unidad in nutrientes_abs:
        _sub(L, f'{nombre} ({unidad})')
        mae_s = (df_cocido[cp] - df_cocido[cg]).abs()
        L.append(f'    MAE medio  : {mae_s.mean():.2f} {unidad}')
        L.append(f'    MAE mediana: {mae_s.median():.2f} {unidad}')
        L.append(f'    MAE max    : {mae_s.max():.2f} {unidad}')
        conteo = mae_s.apply(lambda v: clas_mae(v, nombre)).value_counts().reindex(cats).fillna(0).astype(int)
        for cat in cats:
            v = conteo[cat]
            L.append(f'    {cat:<12s}: {v:2d}  ({v/n*100:.0f}%)')

    # R4a/R4b: RMSE cocido
    _sep(L, 'R4a/R4b: CONFIABILIDAD POR RMSE (cocido)')
    for nombre, cp, cg, unidad in nutrientes_abs:
        _sub(L, f'{nombre} ({unidad})')
        rmse_s = (df_cocido[cp] - df_cocido[cg]).pow(2).apply(np.sqrt)
        L.append(f'    RMSE medio  : {rmse_s.mean():.2f} {unidad}')
        L.append(f'    RMSE mediana: {rmse_s.median():.2f} {unidad}')
        L.append(f'    RMSE max    : {rmse_s.max():.2f} {unidad}')
        conteo = rmse_s.apply(lambda v: clas_mae(v, nombre)).value_counts().reindex(cats).fillna(0).astype(int)
        for cat in cats:
            v = conteo[cat]
            L.append(f'    {cat:<12s}: {v:2d}  ({v/n*100:.0f}%)')

    # R3: Error medio por nutriente (cocido)
    _sep(L, 'R3: ERROR MEDIO POR NUTRIENTE (cocido)')
    L.append(f'  {"Nutriente":<15} {"MAPE%":>8} {"std":>7} {"min":>7} {"max":>7} {"MAE":>10} {"RMSE":>10}')
    L.append('  ' + '-' * 70)
    for nombre, cp, cg, unidad in [
        ('Energía','Pred_Energia','GT_Energia','kcal'),
        ('Proteína','Pred_Proteina','GT_Proteina','g'),
        ('Grasa','Pred_Grasa','GT_Grasa','g'),
        ('CHO','Pred_CHO','GT_CHO','g'),
        ('Sodio','Pred_Sodio','GT_Sodio','mg'),
    ]:
        col_mape = {'Energía':'Err_Energia_%','Proteína':'Err_Proteina_%',
                    'Grasa':'Err_Grasa_%','CHO':'Err_CHO_%','Sodio':'Err_Sodio_%'}[nombre]
        mape = df_cocido[col_mape].mean()
        std  = df_cocido[col_mape].std()
        mn   = df_cocido[col_mape].min()
        mx   = df_cocido[col_mape].max()
        mae  = (df_cocido[cp] - df_cocido[cg]).abs().mean()
        rmse = np.sqrt(((df_cocido[cp] - df_cocido[cg])**2).mean())
        L.append(f'  {nombre:<15} {mape:>7.1f}% {std:>7.1f} {mn:>7.1f} {mx:>7.1f} {mae:>8.2f}{unidad} {rmse:>8.2f}{unidad}')

    # R4: Top recetas por error (cocido)
    _sep(L, 'R4: TOP RECETAS POR ERROR (cocido)')
    df_cocido['MAPE_global'] = df_cocido[['Err_Energia_%','Err_Proteina_%','Err_Grasa_%','Err_CHO_%']].mean(axis=1)
    df_cocido['MAE_E']  = (df_cocido['Pred_Energia'] - df_cocido['GT_Energia']).abs()
    df_cocido['RMSE_E'] = (df_cocido['Pred_Energia'] - df_cocido['GT_Energia']).pow(2).apply(np.sqrt)
    L.append(f'  {"ID":<4} {"Receta":<38} {"MAPE%":>7} {"MAE_E(kcal)":>12} {"RMSE_E(kcal)":>13}')
    L.append('  ' + '-' * 80)
    for _, row in df_cocido.sort_values('MAPE_global', ascending=False).iterrows():
        L.append(f'  {int(row["ID"]):<4} {row["Titulo"][:37]:<38} {row["MAPE_global"]:>6.1f}% {row["MAE_E"]:>11.1f} {row["RMSE_E"]:>12.1f}')

    # R7/R8: Predicción vs GT (cocido)
    _sep(L, 'R7/R8: PREDICCIÓN VS GROUND TRUTH POR RECETA (cocido)')
    cols_pred = [('Energía','Pred_Energia','GT_Energia','kcal'),
                 ('Proteína','Pred_Proteina','GT_Proteina','g'),
                 ('Grasa','Pred_Grasa','GT_Grasa','g'),
                 ('CHO','Pred_CHO','GT_CHO','g')]
    for nombre, cp, cg, unidad in cols_pred:
        _sub(L, f'{nombre} — MAE: {(df_cocido[cp]-df_cocido[cg]).abs().mean():.2f} {unidad}  RMSE: {np.sqrt(((df_cocido[cp]-df_cocido[cg])**2).mean()):.2f} {unidad}')
        L.append(f'    {"ID":<4} {"Receta":<38} {"Pred cocido":>11} {"GT":>8} {"MAE":>8} {"RMSE":>8}')
        L.append('    ' + '-' * 80)
        for _, row in df_cocido.iterrows():
            mae_  = abs(row[cp] - row[cg])
            rmse_ = np.sqrt((row[cp] - row[cg])**2)
            L.append(f'    {int(row["ID"]):<4} {row["Titulo"][:37]:<38} {row[cp]:>11.1f} {row[cg]:>8.1f} {mae_:>8.2f} {rmse_:>8.2f}')

    # R11: Fuente de conversión (cocido)
    _sep(L, 'R11: ERROR POR FUENTE DE CONVERSIÓN — Energía (cocido)')
    etiq = {'densidad':'Densidad','conversion_gen':'Conv. genérica','default_gramos':'Default gramos'}
    L.append(f'  {"Fuente":<22} {"n":>3}  {"MAPE%":>7}  {"MAE(kcal)":>10}  {"RMSE(kcal)":>11}')
    L.append('  ' + '-' * 60)
    for fuente, label in etiq.items():
        vals_mape, vals_mae, vals_rmse = [], [], []
        for r in recipes_validas:
            fuentes = set(i['conversion_fuente'] for i in r['ingredients_breakdown'])
            if fuente not in fuentes: continue
            pred_co = r.get('predicted_nutrition_cocido', {}).get('energy_kcal')
            gt      = r['ground_truth'].get('energy_kcal')
            err_co  = r.get('errors_cocido', {}).get('energy_kcal', 0)
            if pred_co is None or gt is None: continue
            vals_mape.append(err_co)
            vals_mae.append(abs(pred_co - gt))
            vals_rmse.append(np.sqrt((pred_co - gt)**2))
        if vals_mape:
            L.append(f'  {label:<22} {len(vals_mape):>3}  {np.mean(vals_mape):>6.1f}%  {np.mean(vals_mae):>10.1f}  {np.mean(vals_rmse):>11.1f}')

    _guardar(L, FOLDER_COCIDO / 'errores_cocido.txt')


def exportar_resumen_txt(df_crudo, df_cocido, df_match, df_sens, data):
    print("📝 Exportando resultados a 3 archivos TXT...")
    exportar_errores_crudo(df_crudo, df_match, data)
    exportar_errores_comparacion(df_crudo, df_cocido, data)
    exportar_densidades(df_sens, df_sens_bl, df_match_bl, df_sens_md, df_match_md)
    print("  ✅ 3 archivos TXT generados.")


# ==========================================
# 9. GRÁFICOS ESCENARIO COCIDO
#    Replica R2a/b, R3a/b, R4a/b, R3, R3_MAE, R3_RMSE,
#    R4, R4_MAE, R4_RMSE, R7, R8, R11, R11_MAE, R11_RMSE
#    usando df_cocido (con alias sin sufijo) como si fuera df_crudo
# ==========================================
# variable global
data_global = None

# ==========================================
# 10. MAIN
# ==========================================
if __name__ == "__main__":
    data_global, df_crudo, df_cocido, df_match, df_sens, df_sens_bl, df_match_bl, df_sens_md, df_match_md = cargar_datos_json()

    df_cocido_enriquecido = generar_graficos_combinados(data_global, df_crudo, df_cocido, df_match)
    generar_graficos_sensibilidad(df_sens)
    generar_graficos_sensibilidad_baseline(df_sens_bl, df_match_bl)
    generar_graficos_sensibilidad_medium(df_sens_md, df_match_md)
    exportar_resumen_txt(df_crudo, df_cocido_enriquecido, df_match, df_sens, data_global)
    exportar_errores_cocido(df_cocido_enriquecido, data_global)

    total_graficos = sum(len(list(f.glob('*.png'))) for f in [FOLDER_CRUDO, FOLDER_COMP, FOLDER_DENS])
    n_c   = len(list(FOLDER_CRUDO.glob('*.png')))
    n_coc = len(list(FOLDER_COCIDO.glob('*.png')))
    n_co  = len(list(FOLDER_COMP.glob('*.png')))
    n_d   = len(list(FOLDER_DENS.glob('*.png')))
    print(f'\n✅ ¡Proceso completado! {total_graficos} gráficos en 4 carpetas:')
    print(f'   📁 crudo/       → {n_c}   gráficos + errores_crudo.txt')
    print(f'   📁 cocido/      → {n_coc}  gráficos + errores_cocido.txt')
    print(f'   📁 comparacion/ → {n_co}  gráficos + errores_comparacion.txt')
    print(f'   📁 densidades/  → {n_d}   gráficos + densidades.txt')