#!/usr/bin/env python3
"""
════════════════════════════════════════════════════════════════════════════════
PIPELINE PRINCIPAL - Extracción y Homologación de Datos Alimentarios
════════════════════════════════════════════════════════════════════════════════

Flujo de trabajo:
  1. EXTRACCIÓN: Alimentos → Bitácoras (USFQ, FAO) → Recetas
  2. ALMACENAMIENTO: Resultados en ./data/
  3. MATCHING: Homologación con match_completo.csv

Uso:
    python main.py                    # Pipeline completo
    python main.py --skip-extraction  # Solo matching
    python main.py --skip-matching    # Solo extracción
    python main.py --dry-run          # Simular ejecución
    python main.py --help             # Ayuda

════════════════════════════════════════════════════════════════════════════════
"""

import sys
import os
import argparse
import subprocess
from pathlib import Path
from datetime import datetime


# ═══════════════════════════════════════════════════════════════════════════════
# CONFIGURACIÓN DE RUTAS
# ═══════════════════════════════════════════════════════════════════════════════

PIPELINE_DIR = Path(__file__).parent          # ./pipeline
REPO_DIR = PIPELINE_DIR.parent                # raíz del repositorio
DATA_DIR = REPO_DIR / "data"
MATCHING_DIR = PIPELINE_DIR / "matching"
SOURCES_DIR = REPO_DIR / "sources"            # fuentes que descarga el usuario

# ── Fuentes de entrada (las coloca el usuario en sources/) ──────────
PDF_ALIMENTOS = SOURCES_DIR / "01-alimentos" / "tabla-composicion-alimentos-usfq.pdf"
PDF_DENSIDADES_FAO = SOURCES_DIR / "02-densidades" / "densidades-fao-infoods.pdf"
PDF_DENSIDADES_USFQ = SOURCES_DIR / "02-densidades" / "densidades-usfq-bitacora.pdf"
PDF_DENSIDADES_GABA = SOURCES_DIR / "02-densidades" / "densidades-gaba-ecuador.pdf"
PDF_GUIA_MSP = SOURCES_DIR / "03-guias" / "guia-nutricional-msp-2018.pdf"
XLSX_RECETAS = SOURCES_DIR / "04-recetas" / "catalogo-recetas-ecuatorianas.xlsx"

# ── Scripts de extracción ──────────────────────────────────────────
SCRIPT_ALIMENTOS = PIPELINE_DIR / "alimentos" / "script.py"
SCRIPT_BITACORA_FAO = PIPELINE_DIR / "bitacoras" / "FAO" / "script.py"
SCRIPT_BITACORA_USFQ = PIPELINE_DIR / "bitacoras" / "USFQ" / "script.py"
SCRIPT_BITACORA_GABA = PIPELINE_DIR / "bitacoras" / "GABA" / "script.py"
SCRIPT_RECETAS = PIPELINE_DIR / "matching_recetas" / "parcer_final.py" \
    if (PIPELINE_DIR / "matching_recetas" / "parcer_final.py").exists() \
    else REPO_DIR / "matching_recetas" / "parcer_final.py"
SCRIPT_MATCHING = PIPELINE_DIR / "matching" / "matching_completo.py"
SCRIPT_DEBUG_RECETAS = PIPELINE_DIR / "matching" / "debugging_recetas.py"
SCRIPT_VALIDACION = PIPELINE_DIR / "validation" / "recetas_validacion.py"
SCRIPT_CALCULAR_MACROS = PIPELINE_DIR / "validation" / "calcular_macros_por_receta.py"

# Archivos de salida en data/
CSV_ALIMENTOS = DATA_DIR / "alimentos.csv"
CSV_DENSIDADES_FAO = DATA_DIR / "bitacora_FAO.csv"
CSV_DENSIDADES_USFQ = DATA_DIR / "bitacora_USFQ.csv"
JSON_RECETAS = DATA_DIR / "EcuadorianRecipes.json"

# Archivos finales de matching
CSV_HOMOLOG_RECETAS = DATA_DIR / "homologacion_alimentos_recetas.csv"
CSV_HOMOLOG_DENSIDADES = DATA_DIR / "homologacion_alimentos_densidades.csv"
JSON_DEBUG_RECETAS = DATA_DIR / "debug_recetas_con_ingredientes.json"

# Colores para salida
class Color:
    RESET = "\033[0m"
    BOLD = "\033[1m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    RED = "\033[91m"
    BLUE = "\033[94m"


# ═══════════════════════════════════════════════════════════════════════════════
# FUNCIONES AUXILIARES
# ═══════════════════════════════════════════════════════════════════════════════

def log_info(msg):
    """Mensaje informativo."""
    print(f"{Color.BLUE}ℹ {msg}{Color.RESET}")

def log_success(msg):
    """Mensaje de éxito."""
    print(f"{Color.GREEN}✓ {msg}{Color.RESET}")

def log_warning(msg):
    """Mensaje de advertencia."""
    print(f"{Color.YELLOW}⚠ {msg}{Color.RESET}")

def log_error(msg):
    """Mensaje de error."""
    print(f"{Color.RED}✗ {msg}{Color.RESET}")

def section(title):
    """Encabezado de sección."""
    print(f"\n{Color.BOLD}{Color.BLUE}▶ {title}{Color.RESET}")

def check_file(path, name):
    """Verifica si un archivo existe."""
    if path.exists():
        log_success(f"Encontrado: {name}")
        return True
    log_error(f"No encontrado: {name} → {path}")
    return False

def run_cmd(cmd, description, dry_run=False, cwd=None):
    """Ejecuta un comando."""
    if dry_run:
        log_warning(f"[DRY-RUN] {description}")
        return True
    
    try:
        log_info(f"Ejecutando: {description}...")
        result = subprocess.run(
            cmd,
            cwd=cwd or PIPELINE_DIR,
            capture_output=False,
            text=True,
            timeout=300
        )
        if result.returncode == 0:
            log_success(f"✓ {description}")
            return True
        log_error(f"Error en {description}")
        return False
    except Exception as e:
        log_error(f"Excepción: {e}")
        return False


# ═══════════════════════════════════════════════════════════════════════════════
# FASE 1: VALIDACIÓN
# ═══════════════════════════════════════════════════════════════════════════════

def validate():
    """Valida que existan los archivos requeridos."""
    section("VALIDACIÓN DE ARCHIVOS")
    
    all_ok = True
    all_ok &= check_file(SCRIPT_ALIMENTOS, "Script: Alimentos")
    all_ok &= check_file(SCRIPT_BITACORA_FAO, "Script: FAO")
    all_ok &= check_file(SCRIPT_RECETAS, "Script: Recetas")
    all_ok &= check_file(PDF_ALIMENTOS, "PDF: Alimentos")
    all_ok &= check_file(PDF_DENSIDADES_FAO, "PDF: Densidades FAO")
    all_ok &= check_file(XLSX_RECETAS, "XLSX: Recetas")

    # Opcionales: sin ellos el pipeline sigue, con menos cobertura.
    usfq_ok = check_file(SCRIPT_BITACORA_USFQ, "Script: USFQ [opcional]")
    check_file(PDF_DENSIDADES_USFQ, "PDF: USFQ [opcional]")
    check_file(PDF_DENSIDADES_GABA, "PDF: GABAS [opcional]")
    check_file(PDF_GUIA_MSP, "PDF: Guía MSP [opcional]")

    if not all_ok:
        log_error("Faltan archivos requeridos")
        log_info(f"Las fuentes van en: {SOURCES_DIR}")
        return False, False

    DATA_DIR.mkdir(exist_ok=True, parents=True)
    log_success(f"Directorio {DATA_DIR.name} listo")

    return True, usfq_ok


# ═══════════════════════════════════════════════════════════════════════════════
# FASE 2: EXTRACCIÓN
# ═══════════════════════════════════════════════════════════════════════════════

def extract_alimentos(dry_run=False):
    """Extrae alimentos."""
    section("EXTRACCIÓN: Alimentos")
    cmd = [sys.executable, str(SCRIPT_ALIMENTOS), str(PDF_ALIMENTOS), 
           "--output", str(CSV_ALIMENTOS)]
    return run_cmd(cmd, "Alimentos", dry_run=dry_run, cwd=PIPELINE_DIR)

def extract_fao(dry_run=False):
    """Extrae densidades FAO."""
    section("EXTRACCIÓN: Densidades FAO")
    cmd = [sys.executable, str(SCRIPT_BITACORA_FAO), 
           str(PDF_DENSIDADES_FAO), str(CSV_DENSIDADES_FAO)]
    return run_cmd(cmd, "FAO", dry_run=dry_run, cwd=PIPELINE_DIR)

def extract_usfq(dry_run=False):
    """Extrae densidades USFQ."""
    section("EXTRACCIÓN: Densidades USFQ [opcional]")

    if not check_file(PDF_DENSIDADES_USFQ, "PDF: USFQ"):
        log_warning("Sin bitácora USFQ → se usan solo FAO y GABAS")
        return True

    cmd = [sys.executable, str(SCRIPT_BITACORA_USFQ),
           str(PDF_DENSIDADES_USFQ), "--output", str(CSV_DENSIDADES_USFQ)]
    return run_cmd(cmd, "USFQ", dry_run=dry_run, cwd=PIPELINE_DIR)

def extract_recetas(dry_run=False):
    """Extrae recetas."""
    section("EXTRACCIÓN: Recetas")
    cmd = [sys.executable, str(SCRIPT_RECETAS),
           str(XLSX_RECETAS), str(JSON_RECETAS)]
    return run_cmd(cmd, "Recetas", dry_run=dry_run, cwd=PIPELINE_DIR)


def extract_gaba(dry_run=False):
    """Extrae densidades de la tabla GABAS [opcional]."""
    section("EXTRACCIÓN: Densidades GABAS [opcional]")

    if not check_file(SCRIPT_BITACORA_GABA, "Script: GABAS"):
        return True
    if not check_file(PDF_DENSIDADES_GABA, "PDF: GABAS"):
        log_warning("Sin tabla GABAS → se usan solo USFQ y FAO")
        return True

    csv_salida = DATA_DIR / "bitacoraGABA.csv"
    cmd = [sys.executable, str(SCRIPT_BITACORA_GABA),
           "--pdf", str(PDF_DENSIDADES_GABA), "--csv", str(csv_salida)]
    return run_cmd(cmd, "GABAS", dry_run=dry_run, cwd=PIPELINE_DIR)


def extract_validacion(dry_run=False):
    """Extrae las recetas de la Guía Nacional de Nutrición del MSP [opcional]."""
    section("EXTRACCIÓN: Recetas de la Guía MSP [opcional]")

    if not check_file(SCRIPT_VALIDACION, "Script: Validación MSP"):
        return True
    if not check_file(PDF_GUIA_MSP, "PDF: Guía MSP"):
        log_warning("Sin Guía MSP → no se validan las recetas contra la guía")
        return True

    json_salida = DATA_DIR / "recetas_guia.json"
    cmd = [sys.executable, str(SCRIPT_VALIDACION),
           str(PDF_GUIA_MSP), str(json_salida)]
    return run_cmd(cmd, "Validación MSP", dry_run=dry_run, cwd=PIPELINE_DIR)


# ═══════════════════════════════════════════════════════════════════════════════
# FASE 3: MATCHING
# ═══════════════════════════════════════════════════════════════════════════════

def run_matching(dry_run=False):
    """Ejecuta matching/homologación."""
    section("MATCHING: Homologación de datos")
    
    if not SCRIPT_MATCHING.exists():
        log_warning("Script de matching no existe")
        return True
    
    if not (CSV_ALIMENTOS.exists() and CSV_DENSIDADES_FAO.exists() and JSON_RECETAS.exists()):
        log_error("Faltan archivos de entrada para matching")
        return False
    
    cmd = [sys.executable, str(SCRIPT_MATCHING)]
    return run_cmd(cmd, "Matching", dry_run=dry_run, cwd=PIPELINE_DIR)

def debug_recetas(dry_run=False):
    """Genera debug JSON con recetas y ingredientes homologados."""
    section("DEBUG: Auditoría de recetas homologadas")
    
    if not SCRIPT_DEBUG_RECETAS.exists():
        log_warning("Script de debug_recetas no existe")
        return True
    
    if not (CSV_HOMOLOG_RECETAS.exists() and JSON_RECETAS.exists()):
        log_error("Faltan archivos para debug_recetas")
        return False
    
    cmd = [sys.executable, str(SCRIPT_DEBUG_RECETAS)]
    return run_cmd(cmd, "Debug recetas", dry_run=dry_run, cwd=PIPELINE_DIR)


# ═══════════════════════════════════════════════════════════════════════════════
# RESUMEN
# ═══════════════════════════════════════════════════════════════════════════════

def summary():
    """Imprime resumen de archivos generados."""
    section("RESUMEN DE ARCHIVOS")
    
    files = [
        (CSV_ALIMENTOS, "Alimentos"),
        (CSV_DENSIDADES_FAO, "Densidades FAO"),
        (CSV_DENSIDADES_USFQ, "Densidades USFQ"),
        (JSON_RECETAS, "Recetas"),
        (CSV_HOMOLOG_RECETAS, "Homologación Recetas"),
        (CSV_HOMOLOG_DENSIDADES, "Homologación Densidades"),
        (JSON_DEBUG_RECETAS, "Debug: Auditoria de recetas [opcional]"),
    ]
    
    for filepath, name in files:
        if filepath.exists():
            log_success(f"{name}: {filepath.name}")
        else:
            log_warning(f"{name}: No generado")


# ═══════════════════════════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════════════════════════

def main():
    """Punto de entrada principal."""
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--skip-extraction", action="store_true",
                        help="Omite extracción")
    parser.add_argument("--skip-matching", action="store_true",
                        help="Omite matching")
    parser.add_argument("--dry-run", action="store_true",
                        help="Simula sin ejecutar")
    
    args = parser.parse_args()
    
    print(f"\n{Color.BOLD}{Color.BLUE}")
    print("═" * 80)
    print("  PIPELINE: Extracción y Homologación")
    print(f"  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("═" * 80)
    print(f"{Color.RESET}\n")
    
    # Validar
    ok, usfq_ok = validate()
    if not ok:
        sys.exit(1)
    
    try:
        # Extracción
        if not args.skip_extraction:
            if not extract_alimentos(args.dry_run):
                return False
            if not extract_fao(args.dry_run):
                return False
            if usfq_ok and not extract_usfq(args.dry_run):
                log_warning("USFQ falló, continuando...")
            if not extract_gaba(args.dry_run):
                log_warning("GABAS falló, continuando...")
            if not extract_recetas(args.dry_run):
                return False
            if not extract_validacion(args.dry_run):
                log_warning("Validación MSP falló, continuando...")
        
        # Matching
        if not args.skip_matching:
            if not run_matching(args.dry_run):
                log_warning("Matching falló")
            else:
                # Debug de recetas (solo si matching fue exitoso)
                debug_recetas(args.dry_run)
        
        # Resumen
        summary()
        
        print(f"\n{Color.BOLD}{Color.GREEN}✓ PIPELINE COMPLETADO{Color.RESET}\n")
        return True
    
    except KeyboardInterrupt:
        print(f"\n{Color.YELLOW}⚠ Interrumpido{Color.RESET}\n")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
