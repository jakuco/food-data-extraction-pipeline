"""
extraer_recetas.py
------------------
Extrae recetas del Recetario de la Cocina Tradicional Ecuatoriana
y las exporta a un archivo JSON estructurado.

Características:
  - Ignora la tabla de NUTRIENTES/PORCENTAJES automáticamente.
  - Reconoce tablas de preparación (columna única con texto largo).
  - Soporta recetas distribuidas en varias páginas consecutivas.
  - Detecta y separa sugerencias/notas si existen.
  - Une palabras cortadas con guión al final de línea.

Uso:
    python extraer_recetas.py recetario.pdf --desde 49 --hasta 255 --output recetas_ml.json

Dependencias:
    pip install pdfplumber
"""

import json
import re
import argparse
from pathlib import Path
import pdfplumber

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------
NUTRIENTES_HEADERS   = {"nutrientes", "nutrient"}
INGREDIENTES_HEADERS = {"pesos", "ingredientes", "cantidad"}
SUGERENCIA_RE  = re.compile(r"^(sugerencia[s]?|nota[s]?|tip[s]?|consejo[s]?|variaci[oó]n[es]?)", re.IGNORECASE)
PREPARACION_RE = re.compile(r"PREPARACI[OÓ]N", re.IGNORECASE)
NUMERO_PAGINA_RE = re.compile(r"^\d{1,3}$")
CITA_RE = re.compile(r'^“|^"|«')  # cita entre comillas tipográficas o normales
PORCION_RE = re.compile(r'para\s+([\d]+(?:\s*[-–a/]\s*[\d]+)?)\s*porciones?', re.IGNORECASE)

# ---------------------------------------------------------------------------
# Detección de páginas de sección (portadas de capítulo)
# ---------------------------------------------------------------------------
def es_pagina_seccion(page) -> tuple:
    """
    Detecta si una página es una portada de sección (ej: "POSTRES, BEBIDAS Y
    DESABRIDOS"). Criterios:
      - Sin tablas de ingredientes ni de preparación
      - Primeras líneas en mayúsculas (nombre de sección)
      - Seguidas de una cita entre comillas

    Retorna (True, nombre_seccion) o (False, None).
    """
    tablas = page.extract_tables()
    # Una sección no tiene tablas con ingredientes o preparación
    if any(es_tabla_nutrientes(t) or es_tabla_ingredientes_raw(t) for t in tablas):
        return False, None

    texto = page.extract_text() or ""
    lineas = [l.strip() for l in texto.splitlines() if l.strip()]
    if len(lineas) < 2:
        return False, None

    # Acumular líneas en mayúsculas al inicio → nombre de sección
    partes_nombre = []
    for linea in lineas:
        if CITA_RE.match(linea) or (not linea == linea.upper() and partes_nombre):
            break
        if linea == linea.upper() and len(linea) > 3 and not NUMERO_PAGINA_RE.match(linea):
            partes_nombre.append(linea.title())

    if not partes_nombre:
        return False, None

    # Verificar que alguna línea siguiente sea una cita
    tiene_cita = any(CITA_RE.match(l) for l in lineas)
    if not tiene_cita:
        return False, None

    return True, " ".join(partes_nombre)


def es_tabla_ingredientes_raw(tabla):
    """Versión sin dependencia circular para usar dentro de es_pagina_seccion."""
    if not tabla or not tabla[0]:
        return False
    encabezados = {(c or "").strip().lower() for c in tabla[0] if c}
    if encabezados & INGREDIENTES_HEADERS:
        return True
    if len(tabla) > 1 and tabla[1]:
        encabezados2 = {(c or "").strip().lower() for c in tabla[1] if c}
        return bool(encabezados2 & INGREDIENTES_HEADERS)
    return False


# ---------------------------------------------------------------------------
# Clasificadores de tabla
# ---------------------------------------------------------------------------
def es_tabla_nutrientes(tabla):
    """Tabla verde de NUTRIENTES/PORCENTAJES — se ignora completamente."""
    if not tabla or not tabla[0]:
        return False
    return (tabla[0][0] or "").strip().lower() in NUTRIENTES_HEADERS

def es_tabla_ingredientes(tabla):
    """
    Tabla con columnas PESOS/CANTIDAD / INGREDIENTES.
    Soporta dos formatos:
      - Formato estándar: fila 0 = encabezado (PESOS | INGREDIENTES)
      - Formato té/compacto: fila 0 = nombre fusionado, fila 1 = encabezado
        (Cantidad | Ingredientes)
    """
    if not tabla or not tabla[0]:
        return False
    # Formato estándar: encabezado en fila 0
    encabezados_f0 = {(c or "").strip().lower() for c in tabla[0] if c}
    if encabezados_f0 & INGREDIENTES_HEADERS:
        return True
    # Formato compacto: nombre en fila 0 (fusionada), encabezado en fila 1
    if len(tabla) > 1 and tabla[1]:
        encabezados_f1 = {(c or "").strip().lower() for c in tabla[1] if c}
        if encabezados_f1 & INGREDIENTES_HEADERS:
            return True
    return False

def es_tabla_preparacion(tabla):
    """
    Tabla de columna única que contiene el texto de preparación.
    Reconocible porque alguna celda contiene la palabra PREPARACIÓN
    o tiene texto largo de párrafo.
    """
    if not tabla:
        return False
    for fila in tabla:
        for celda in fila:
            texto = (celda or "").strip()
            if PREPARACION_RE.search(texto) and len(texto) > 50:
                return True
    return False

# ---------------------------------------------------------------------------
# Helpers de texto
# ---------------------------------------------------------------------------
def extraer_porciones(texto: str):
    """
    Busca "para N porciones" o "para N-M porciones" en el texto.
    En rangos (6-8, 6 a 8) devuelve el valor mínimo.
    Retorna un int o None si no se encuentra.
    """
    m = PORCION_RE.search(texto or "")
    if not m:
        return None
    nums = re.findall(r'\d+', m.group(1))
    return int(min(nums, key=int)) if nums else None


def unir_parrafos(lineas):
    """Une líneas en párrafos, pegando palabras cortadas con guión."""
    parrafos, buffer = [], ""
    for linea in lineas:
        if buffer.endswith("-"):
            buffer = buffer[:-1] + linea
        else:
            buffer = (buffer + " " + linea).strip() if buffer else linea
        if buffer.endswith((".", "!", "?")):
            parrafos.append(buffer)
            buffer = ""
    if buffer:
        parrafos.append(buffer)
    return [p for p in parrafos if p]

def limpiar_lineas(texto):
    resultado = []
    for linea in texto.splitlines():
        linea = linea.strip()
        if linea and not NUMERO_PAGINA_RE.match(linea):
            resultado.append(linea)
    return resultado

# ---------------------------------------------------------------------------
# Extracción de ingredientes
# ---------------------------------------------------------------------------
def extraer_ingredientes(tabla):
    ingredientes = []
    for fila in tabla:
        if len(fila) < 2:
            continue
        cantidad    = (fila[0] or "").strip()
        ingrediente = (fila[1] or "").strip()
        # Descartar filas completamente vacías
        if not ingrediente:
            continue
        # Descartar fila de encabezado (en cualquier posición de la tabla)
        if cantidad.lower() in INGREDIENTES_HEADERS or ingrediente.lower() in INGREDIENTES_HEADERS:
            continue
        # Descartar fila de nombre fusionado: celda 1 es None/vacía y celda 0
        # es el título de la receta en mayúsculas (ej: "TÉ DE MANZANILLA")
        if not ingrediente and cantidad == cantidad.upper() and len(cantidad) > 3:
            continue
        # Cantidad vacía → null (ingredientes sin peso / guarnición)
        ingredientes.append({
            "cantidad":    cantidad if cantidad else None,
            "ingrediente": ingrediente,
        })
    return ingredientes

# ---------------------------------------------------------------------------
# Extracción de preparación desde tabla de columna única
# ---------------------------------------------------------------------------
def extraer_preparacion_de_tabla(tabla):
    """Extrae y limpia el texto de preparación de una tabla de columna única."""
    lineas = []
    for fila in tabla:
        for celda in fila:
            if not celda:
                continue
            for sub in celda.splitlines():
                sub = sub.strip()
                if sub and not NUMERO_PAGINA_RE.match(sub):
                    lineas.append(sub)
    return lineas

# ---------------------------------------------------------------------------
# Tablas compactas (tés y recetas con nombre en fila fusionada)
# ---------------------------------------------------------------------------
def es_tabla_compacta(tabla):
    """
    Tabla donde fila 0 = nombre fusionado, fila 1 = encabezado Cantidad/Ingredientes.
    Usada en tés y recetas similares donde nombre e ingredientes van en la misma tabla.
    """
    if not tabla or len(tabla) < 2:
        return False
    fila0 = tabla[0]
    fila1 = tabla[1]
    tiene_nombre_fusionado = (
        bool((fila0[0] or "").strip())
        and (len(fila0) < 2 or fila0[1] is None or (fila0[1] or "").strip() == "")
        and len((fila0[0] or "").strip()) > 3
    )
    if not tiene_nombre_fusionado:
        return False
    encabezados_f1 = {(c or "").strip().lower() for c in fila1 if c}
    return bool(encabezados_f1 & INGREDIENTES_HEADERS)


def extraer_receta_compacta(tabla, texto_pagina, idx_tabla, todas_tablas):
    """
    Extrae una receta de una tabla compacta (tés):
      - fila 0: nombre de la receta (fusionada)
      - fila 1: encabezado Cantidad/Ingredientes
      - filas 2+: ingredientes
    La preparación está en el texto libre de la página, después de
    los ingredientes y antes de la siguiente receta.
    """
    nombre = (tabla[0][0] or "").strip().title()
    ingredientes = extraer_ingredientes(tabla)

    lineas_prep = []
    ultimo_ing = ingredientes[-1]["ingrediente"] if ingredientes else None

    if ultimo_ing and texto_pagina:
        # Buscar desde la posición donde aparece el NOMBRE de esta receta,
        # para evitar que find() retorne la primera ocurrencia de un ingrediente
        # común ("Azúcar", "Agua") que pertenezca a otra receta anterior.
        nombre_raw = (tabla[0][0] or "").strip()
        inicio_busqueda = texto_pagina.find(nombre_raw)
        if inicio_busqueda == -1:
            inicio_busqueda = 0
        texto_desde_receta = texto_pagina[inicio_busqueda:]

        idx = texto_desde_receta.find(ultimo_ing)
        if idx != -1:
            resto = texto_desde_receta[idx + len(ultimo_ing):]
            # Nombre de la siguiente receta para saber dónde parar
            nombre_siguiente = None
            if idx_tabla + 1 < len(todas_tablas):
                sig = todas_tablas[idx_tabla + 1]
                if sig and sig[0] and sig[0][0]:
                    nombre_siguiente = (sig[0][0] or "").strip()

            for linea in limpiar_lineas(resto):
                if nombre_siguiente and linea.strip() == nombre_siguiente:
                    break
                # Parar si encontramos otro nombre de receta en mayúsculas
                if (linea.upper() == linea and len(linea) > 4
                        and not NUMERO_PAGINA_RE.match(linea)
                        and linea.lower() not in INGREDIENTES_HEADERS):
                    break
                lineas_prep.append(linea)

    # Quitar prefijo "Procedimiento:" si existe
    if lineas_prep and lineas_prep[0].lower().startswith("procedimiento:"):
        lineas_prep[0] = lineas_prep[0][len("procedimiento:"):].strip()
        if not lineas_prep[0]:
            lineas_prep.pop(0)

    return {
        "receta": {
            "nombre":       nombre,
            "porciones":    None,   # formato compacto no incluye porciones
            "ingredientes": ingredientes,
            "preparacion":  unir_parrafos(lineas_prep),
            "sugerencias":  None,
        }
    }


# ---------------------------------------------------------------------------
# Procesamiento multi-página de una receta
# ---------------------------------------------------------------------------
def procesar_paginas_receta(paginas):
    nombre = None
    ingredientes = []
    preparacion_lineas = []
    sugerencias_lineas = []
    en_sugerencias = False
    porciones = None

    for page in paginas:
        tablas = page.extract_tables()
        texto_completo = page.extract_text() or ""

        # Buscar porciones en el texto plano de la página
        if porciones is None:
            porciones = extraer_porciones(texto_completo)

        for tabla in tablas:
            # --- Ignorar tabla de nutrientes ---
            if es_tabla_nutrientes(tabla):
                continue

            # --- Tabla de ingredientes ---
            elif es_tabla_ingredientes(tabla):
                ingredientes = extraer_ingredientes(tabla)
                # Nombre: acumular líneas en mayúsculas consecutivas antes de
                # "INGREDIENTES". Si la línea siguiente al nombre está entre
                # parentesis se añade como subtítulo (ej: "JUGO DE LIMON (Limonada)")
                partes_nombre = []
                for linea in limpiar_lineas(page.extract_text() or ""):
                    if linea.upper() in ("INGREDIENTES", "CANTIDAD", "PESOS", "PREPARACIÓN", "PREPARACION"):
                        break
                    if (linea.upper() == linea
                            and linea.lower() not in INGREDIENTES_HEADERS
                            and not NUMERO_PAGINA_RE.match(linea)
                            and len(linea) > 2):
                        partes_nombre.append(linea.title())
                    elif partes_nombre and re.match(r"^\(.*\)$", linea.strip()):
                        # Subtítulo entre paréntesis inmediatamente después del nombre
                        partes_nombre.append(linea.strip())
                        break
                    elif partes_nombre:
                        break
                if partes_nombre:
                    nombre = " ".join(partes_nombre)

                # Preparación que viene DESPUÉS de la tabla de ingredientes.
                # Construimos un set con TODOS los textos de ingredientes para
                # filtrarlos del texto plano (incluye filas sin cantidad como
                # "Cebolla paiteña en pluma" o "Tomate en rodajas").
                textos_ing = set()
                for ing in ingredientes:
                    textos_ing.add(ing["ingrediente"].lower())
                    if ing["cantidad"]:
                        textos_ing.add(ing["cantidad"].lower())

                # El corte se hace tras el ÚLTIMO ingrediente en el texto plano
                texto = page.extract_text() or ""
                ultimo_ing = ingredientes[-1]["ingrediente"] if ingredientes else None
                if ultimo_ing:
                    idx = texto.find(ultimo_ing)
                    if idx != -1:
                        resto = texto[idx + len(ultimo_ing):]
                        for linea in limpiar_lineas(resto):
                            # Saltar líneas que son ingredientes sin cantidad
                            if linea.lower() in textos_ing:
                                continue
                            # Saltar líneas que combinan varios ingredientes sin cantidad
                            partes = [p.strip() for p in re.split(r"\s{2,}", linea) if p.strip()]
                            if partes and all(p.lower() in textos_ing for p in partes):
                                continue
                            if SUGERENCIA_RE.match(linea):
                                en_sugerencias = True
                            if en_sugerencias:
                                sugerencias_lineas.append(linea)
                            else:
                                preparacion_lineas.append(linea)

            # --- Tabla de preparación (columna única con párrafos) ---
            elif es_tabla_preparacion(tabla):
                # Porciones también pueden estar en la celda de preparación
                if porciones is None:
                    for fila in tabla:
                        for celda in fila:
                            p = extraer_porciones(celda or "")
                            if p is not None:
                                porciones = p
                                break
                for linea in extraer_preparacion_de_tabla(tabla):
                    if SUGERENCIA_RE.match(linea):
                        en_sugerencias = True
                    if en_sugerencias:
                        sugerencias_lineas.append(linea)
                    else:
                        preparacion_lineas.append(linea)

    # Limpiar encabezado "PREPARACIÓN (para N porciones)" que a veces cae
    # en preparacion_lineas como primera línea cuando viene del texto plano
    if preparacion_lineas and PREPARACION_RE.match(preparacion_lineas[0]):
        linea0 = preparacion_lineas[0]
        sin_enc = re.sub(r"PREPARACI[OÓ]N\s*(\(para[^)]*\))?\s*", "", linea0, flags=re.IGNORECASE).strip()
        if sin_enc:
            preparacion_lineas[0] = sin_enc
        else:
            preparacion_lineas.pop(0)

    return {
        "receta": {
            "nombre":       nombre or "Sin nombre",
            "porciones":    porciones,
            "ingredientes": ingredientes,
            "preparacion":  unir_parrafos(preparacion_lineas),
            "sugerencias":  unir_parrafos(sugerencias_lineas) if sugerencias_lineas else None,
        }
    }

# ---------------------------------------------------------------------------
# Agrupación de páginas por receta
# ---------------------------------------------------------------------------
def agrupar_paginas_por_receta(pdf, pagina_inicio=1, pagina_fin=None):
    """
    Agrupa páginas consecutivas que pertenecen a la misma receta.
    Rastrea la sección activa (portadas de capítulo) para etiquetar cada receta.

    pagina_inicio / pagina_fin: rango de páginas del PDF a procesar (1-indexed).

    Tipos de grupo:
      - list de pages  → receta estándar (multi-página)
      - dict tipo=compacta → página con múltiples recetas compactas
    Cada grupo lleva {"seccion": nombre_seccion} para etiquetar las recetas.
    """
    grupos, buffer = [], []
    seccion_actual = None

    total = len(pdf.pages)
    fin = min(pagina_fin or total, total)
    paginas = pdf.pages[pagina_inicio - 1 : fin]

    for page in paginas:
        # Detectar portada de sección antes de cualquier otra cosa
        es_sec, nombre_sec = es_pagina_seccion(page)
        if es_sec:
            if buffer:
                grupos.append(buffer)
                buffer = []
            seccion_actual = nombre_sec
            print(f"    [sección detectada] → {seccion_actual}")
            continue  # La portada no genera receta

        tablas = page.extract_tables()
        tiene_compactas    = any(es_tabla_compacta(t) for t in tablas)
        tiene_ingredientes = any(es_tabla_ingredientes(t) and not es_tabla_compacta(t) for t in tablas)
        tiene_nutrientes   = any(es_tabla_nutrientes(t) for t in tablas)
        tiene_preparacion  = any(es_tabla_preparacion(t) for t in tablas)

        if tiene_compactas:
            if buffer:
                grupos.append(buffer)
                buffer = []
            grupos.append({"tipo": "compacta", "page": page, "seccion": seccion_actual})
        elif tiene_ingredientes:
            buffer.append(page)
            grupos.append({"paginas": buffer, "seccion": seccion_actual})
            buffer = []
        elif tiene_preparacion or tiene_nutrientes:
            if buffer:
                grupos.append({"paginas": buffer, "seccion": seccion_actual})
            buffer = [page]
        else:
            if buffer:
                grupos.append({"paginas": buffer, "seccion": seccion_actual})
                buffer = []
    if buffer:
        grupos.append({"paginas": buffer, "seccion": seccion_actual})
    return grupos

# ---------------------------------------------------------------------------
# Procesamiento del PDF completo
# ---------------------------------------------------------------------------
def procesar_pdf(ruta_pdf, pagina_inicio=1, pagina_fin=None):
    ruta = Path(ruta_pdf)
    if not ruta.exists():
        raise FileNotFoundError(f"No se encontró el archivo: {ruta_pdf}")

    recetas = []
    with pdfplumber.open(ruta) as pdf:
        total = len(pdf.pages)
        fin = min(pagina_fin or total, total)
        print(f"PDF cargado: {ruta.name} | Procesando páginas {pagina_inicio}–{fin} de {total}")
        grupos = agrupar_paginas_por_receta(pdf, pagina_inicio, pagina_fin)
        print(f"Grupos detectados: {len(grupos)}")
        for i, grupo in enumerate(grupos, 1):
            seccion = grupo.get("seccion") if isinstance(grupo, dict) else None

            # Grupo compacto: una página con múltiples recetas en tablas
            if isinstance(grupo, dict) and grupo.get("tipo") == "compacta":
                page = grupo["page"]
                tablas = page.extract_tables()
                texto_pagina = page.extract_text() or ""
                compactas = [(j, t) for j, t in enumerate(tablas) if es_tabla_compacta(t)]
                for j, tabla in compactas:
                    receta = extraer_receta_compacta(tabla, texto_pagina, j, tablas)
                    receta["receta"]["seccion"] = seccion
                    print(f"  Grupo {i} (compacta): {receta['receta']['nombre']}  [{seccion}]")
                    recetas.append(receta)
            else:
                paginas = grupo.get("paginas", grupo) if isinstance(grupo, dict) else grupo
                receta = procesar_paginas_receta(paginas)
                receta["receta"]["seccion"] = seccion
                print(f"  Grupo {i} ({len(paginas)} pág.): {receta['receta']['nombre']}  [{seccion}]")
                recetas.append(receta)
    return recetas

def asignar_porciones_faltantes(recetas: list) -> list:
    """
    Para recetas sin porciones (None), asigna el valor MÍNIMO de porciones
    encontrado en otras recetas de la misma sección.
    Si la sección completa no tiene ninguna porción, deja None.
    """
    from collections import defaultdict

    # 1. Calcular el mínimo de porciones por sección (solo valores conocidos)
    minimos = defaultdict(list)
    for item in recetas:
        rec = item["receta"]
        sec = rec.get("seccion") or "__sin_seccion__"
        if rec.get("porciones") is not None:
            minimos[sec].append(rec["porciones"])

    min_por_seccion = {sec: min(vals) for sec, vals in minimos.items() if vals}

    # 2. Asignar el mínimo a las recetas que no tienen porciones
    for item in recetas:
        rec = item["receta"]
        if rec.get("porciones") is None:
            sec = rec.get("seccion") or "__sin_seccion__"
            if sec in min_por_seccion:
                rec["porciones"] = min_por_seccion[sec]

    return recetas


def main():
    parser = argparse.ArgumentParser(description="Extrae recetas de un PDF del recetario ecuatoriano.")
    parser.add_argument("pdf",                     help="Ruta al archivo PDF")
    parser.add_argument("--output",  "-o", default="recetas.json",
                        help="JSON de salida (por defecto: recetas.json)")
    parser.add_argument("--desde",   "-d", type=int, default=1,
                        help="Página de inicio (1-indexed, por defecto: 1)")
    parser.add_argument("--hasta",   "-u", type=int, default=None,
                        help="Página de fin incluida (por defecto: última)")
    args = parser.parse_args()

    recetas = procesar_pdf(args.pdf, pagina_inicio=args.desde, pagina_fin=args.hasta)
    recetas = asignar_porciones_faltantes(recetas)
    salida = Path(args.output)
    with open(salida, "w", encoding="utf-8") as f:
        json.dump(recetas, f, ensure_ascii=False, indent=2)
    print(f"\nListo. {len(recetas)} receta(s) exportadas a: {salida}")

if __name__ == "__main__":
    main()