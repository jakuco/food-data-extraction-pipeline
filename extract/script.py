import pdfquery

pdf = pdfquery.PDFQuery('tabla de composición de alimentos SAN FRANCISCO (1).pdf')

# Opción A: Cargar solo una página (ej. la página 1)
pdf.load(0) 

# Opción B: Cargar varias páginas específicas (ej. páginas 1, 3 y 5)
pdf.load(0, 2, 4)

# Opción C: Cargar un rango (ej. de la página 10 a la 15)
# Usamos *range() para desempacar los números
pdf.load(*range(9, 15)) 

# --- A partir de aquí, el resto es igual ---
pdf.tree.write('debug_paginas_seleccionadas.xml', pretty_print=True)
print("Se han cargado solo las páginas seleccionadas.")