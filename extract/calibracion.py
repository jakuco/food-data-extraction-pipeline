import pdfplumber
"""Este código tiene en fin de calibrar el tamaño de las columnas que se necesitan para obtener datos de las columnas"""
# Ruta de tu archivo
archivo_pdf = 'TABLA DE COMPOSICIÓN DE ALIMENTOS U CUENCA (1)'

# ESTA ES LA PARTE IMPORTANTE:
# Define aquí las coordenadas X donde crees que deben ir las divisiones.
# He puesto valores estimados basándome en tu imagen anterior. 
# Tienes que ajustarlos probando.
salto = 27.5
lineas_verticales = [
    50,  # Inicio columna Fuente/ID
    68,  # Inicio columna Alimento
    167, # Inicio columna Nombre Inglés
    262, # Inicio Energía
    262 + salto, # Inicio Proteína
    262 + salto*2, # Inicio Carbohidratos
    262 + salto*3, # Inicio Grasa Total
    262 + salto*4, # Inicio Fibra
    262 + salto*5, # Inicio AGS
    262 + salto*6, # Inicio AGM
    262 + salto*7, # Inicio AGM
    262 + salto*8, # Inicio AGM
    262 + salto*9, # Inicio AGM
    262 + salto*10, # Inicio AGM
    262 + salto*11, # Inicio AGM
    262 + salto*12, # Inicio AGM
    262 + salto*13, # Inicio AGM
    262 + salto*14, # Inicio AGM
    262 + salto*15, # Inicio AGM
    262 + salto*16, # Inicio AGM
    262 + salto*17, # Inicio AGM
    262 + salto*18, # Inicio AGM
    262 + salto*19, # Inicio AGM
    
    # ... Sigue agregando números para separar el resto de columnas a la derecha
]

with pdfplumber.open(archivo_pdf) as pdf:
    # Usamos la página 11 como ejemplo (o la que tenga la tabla clara)
    pagina = pdf.pages[18] 
    
    
    # --- TUS DIMENSIONES A PROBAR ---
    ancho = pagina.width
    alto = pagina.height
    
    # Tu configuración de recorte:
    # (Izquierda, Arriba, Derecha, Abajo)
    caja_recorte = (0, 120, ancho, alto - 60)
    
    # Crear una imagen de la página para visualizar
    im = pagina.to_image()
    
    # Dibujar las líneas verticales que definimos arriba
    im.draw_vlines(lineas_verticales, stroke="red", stroke_width=2)
    
    # Dibujamos un rectángulo rojo indicando el área que se MANTENDRÁ
    im.draw_rect(caja_recorte, stroke="blue", stroke_width=3, fill=None)
    
    # Guardar la imagen para que la revises
    im.save("calibracion_columnas.png")
    print("Imagen 'calibracion_columnas.png' generada. Revisa si las líneas rojas separan bien los datos.")