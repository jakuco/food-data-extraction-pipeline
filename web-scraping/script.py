import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse

def mapear_y_guardar_enlaces(url_base, archivo_salida="enlaces_completos.txt", limite_pantalla=5):
    print(f"Explorando: {url_base}...\n")
    
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
    }
    
    try:
        respuesta = requests.get(url_base, headers=headers)
        respuesta.raise_for_status()
    except requests.exceptions.RequestException as e:
        print(f"Error al acceder a la página: {e}")
        return

    soup = BeautifulSoup(respuesta.text, 'html.parser')
    enlaces = soup.find_all('a', href=True)
    
    # Categorías
    recursos_pdf = set()
    enlaces_recetas = set()
    otros_enlaces_internos = set()
    
    dominio_base = urlparse(url_base).netloc

    # Clasificación de enlaces
    for enlace in enlaces:
        href = enlace['href']
        url_completa = urljoin(url_base, href)
        
        if not url_completa.startswith('http'):
            continue
            
        if url_completa.lower().endswith('.pdf'):
            recursos_pdf.add(url_completa)
        elif 'recipe' in url_completa.lower() or 'receta' in url_completa.lower() or 'diabetesfoodhub' in url_completa.lower():
            enlaces_recetas.add(url_completa)
        elif dominio_base in url_completa:
            otros_enlaces_internos.add(url_completa)

    # ==========================================
    # 1. MOSTRAR EN PANTALLA (RESUMEN LIMITADO)
    # ==========================================
    print("RESUMEN EN PANTALLA (Mostrando primeros resultados):")
    
    print("├── 📄 ARCHIVOS PDF ENCONTRADOS")
    if recursos_pdf:
        # Usamos slicing [:limite_pantalla] para mostrar solo los primeros
        for pdf in list(recursos_pdf)[:limite_pantalla]:
            print(f"│   ├── {pdf}")
        if len(recursos_pdf) > limite_pantalla:
            print(f"│   └── ... y {len(recursos_pdf) - limite_pantalla} más.")
    else:
        print("│   └── Ninguno.")
        
    print("│")
    print("├── 🥗 ENLACES A RECETAS O FOOD HUB")
    if enlaces_recetas:
        for receta in list(enlaces_recetas)[:limite_pantalla]:
            print(f"│   ├── {receta}")
        if len(enlaces_recetas) > limite_pantalla:
            print(f"│   └── ... y {len(enlaces_recetas) - limite_pantalla} más.")
    else:
        print("│   └── Ninguno.")
        
    print("│")
    print(f"└── 🔗 OTROS ENLACES INTERNOS ({len(otros_enlaces_internos)} encontrados)")
    for link in list(otros_enlaces_internos)[:limite_pantalla]:
         print(f"    ├── {link}")
    if len(otros_enlaces_internos) > limite_pantalla:
         print(f"    └── ... y {len(otros_enlaces_internos) - limite_pantalla} más.")
         
    # ==========================================
    # 2. GUARDAR EN ARCHIVO TXT (TODO EL CONTENIDO)
    # ==========================================
    try:
        # Usamos encoding 'utf-8' para no tener problemas con tildes o caracteres especiales
        with open(archivo_salida, "w", encoding="utf-8") as archivo:
            archivo.write(f"REPORTE DE ENLACES EXTRAÍDOS\n")
            archivo.write(f"URL Base: {url_base}\n")
            archivo.write("=" * 60 + "\n\n")
            
            archivo.write(f"--- ARCHIVOS PDF ENCONTRADOS ({len(recursos_pdf)}) ---\n")
            for pdf in recursos_pdf:
                archivo.write(f"{pdf}\n")
            archivo.write("\n")
            
            archivo.write(f"--- ENLACES A RECETAS O FOOD HUB ({len(enlaces_recetas)}) ---\n")
            for receta in enlaces_recetas:
                archivo.write(f"{receta}\n")
            archivo.write("\n")
            
            archivo.write(f"--- OTROS ENLACES INTERNOS ({len(otros_enlaces_internos)}) ---\n")
            for link in otros_enlaces_internos:
                archivo.write(f"{link}\n")
                
        print(f"\n✅ ¡Éxito! Todos los enlaces se han guardado completos en el archivo: '{archivo_salida}'")
        
    except IOError as e:
        print(f"\n❌ Error al intentar guardar el archivo de texto: {e}")

# Ejecutar el script
if __name__ == "__main__":
    url_principal = "https://diabetes.org/es/alimentos-nutricion/alimentacion-para-controlar-la-diabetes"
    
    # Aquí puedes cambiar limite_pantalla=5 al número que prefieras (ej. 10)
    # El archivo TXT siempre guardará todo sin importar este límite.
    mapear_y_guardar_enlaces(url_principal, archivo_salida="enlaces_completos.txt", limite_pantalla=5)