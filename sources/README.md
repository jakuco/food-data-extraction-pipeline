# sources/ — fuentes de datos

Esta carpeta recibe los **documentos de origen** del pipeline. No se versiona en
el repositorio: son publicaciones de terceros (tablas de composición, guías
nacionales, recetarios) que no podemos redistribuir.

## Cómo montarlo

1. Descarga el bundle `tesis-food-data-sources-v1.0.zip`.
2. Descomprímelo **dentro de esta carpeta**:

```bash
unzip tesis-food-data-sources-v1.0.zip -d sources/
```

3. Comprueba que todo está en su sitio:

```bash
bash scripts/check_sources.sh
```

Los ficheros que se descomprimen son exactamente los que espera el pipeline,
con estos nombres:

```
sources/
├── 01-alimentos/
│   └── tabla-composicion-alimentos-usfq.pdf
├── 02-densidades/
│   ├── densidades-usfq-bitacora.pdf
│   ├── densidades-fao-infoods.pdf
│   └── densidades-gaba-ecuador.pdf
├── 03-guias/
│   ├── guia-nutricional-msp-2018.pdf
│   └── guia-nutricional-msp-2018-recetas.pdf
├── 04-recetas/
│   └── catalogo-recetas-ecuatorianas.xlsx
└── 05-cookbooks/
    ├── recetario-cocina-tradicional-ecuatoriana.pdf
    ├── cocina-celebraciones.pdf
    ├── libro-familias-origenes-iii.pdf
    ├── manual-practico-cocinas-induccion.pdf
    ├── recetas-quinua-hoy.pdf
    ├── cocina-manabi-milenaria.pdf
    └── alimentacion-saludable-ninos-6-36-meses.pdf
```

## Qué es cada fuente

| Archivo | Qué es | Institution | Obligatorio |
|---|---|---|---|
| `tabla-composicion-alimentos-usfq.pdf` | Tabla de Composición Nutricional (1002 alimentos) | Universidad San Francisco de Quito (USFQ) | **Sí** |
| `densidades-fao-infoods.pdf` | Base de densidades de alimentos | FAO / INFOODS | **Sí** |
| `catalogo-recetas-ecuatorianas.xlsx` | Catálogo de 427 recetas ecuatorianas | Compilación propia | **Sí** |
| `densidades-usfq-bitacora.pdf` | Bitácora de densidades (medidas caseras → gramos) | USFQ | No |
| `densidades-gaba-ecuador.pdf` | Tabla de densidades de alimentos | GABA Ecuador 2018 | No |
| `guia-nutricional-msp-2018.pdf` | Guía Nacional de Nutrición (100 págs.) | Ministerio de Salud Pública del Ecuador | No |
| `guia-nutricional-msp-2018-recetas.pdf` | Subconjunto de la guía con las recetas (50 págs.) | Ministerio de Salud Pública del Ecuador | No |
| `05-cookbooks/*.pdf` | Recetarios y guías de cocina | Varios | No |

Las fuentes **obligatorias** son las mínimas para que el pipeline extraiga la
tabla de alimentos, las densidades FAO y el catálogo de recetas. Las
**opcionales** amplían la cobertura: sin ellas el pipeline funciona, pero con
menos fuentes de densidad y sin la validación de recetas contra la guía del MSP.

## Referencias bibliográficas

- Tabla de composición nutricional. *Revista Bitácora Académica* 11 (2021).
  M. E. Herrera Fontana, J. Chisaguano, L. Jumbo, M. Castro, D. Anchundia.
- Ministerio de Salud Pública del Ecuador y FAO (2018). *Documento técnico de
  las Guías Alimentarias Basadas en Alimentos del Ecuador*.
- FAO / INFOODS. *Food composition databases and density tables*.
- Recetarios: cooking books consulted for the recipe catalogue.

Los detalles completos de procedencia están en [`docs/SOURCES.md`](../docs/SOURCES.md).

## Verificación de integridad

MD5 de cada fichero del bundle:

| Archivo | MD5 |
|---|---|
| `01-alimentos/tabla-composicion-alimentos-usfq.pdf` | `15eb20fa017d436bbf935d44b1d20c84` |
| `02-densidades/densidades-fao-infoods.pdf` | `c42e03dcb8c8c02e6e64b3bc094fce15` |
| `02-densidades/densidades-gaba-ecuador.pdf` | `94591c1696e8c8aa7c02365d6ed6593b` |
| `02-densidades/densidades-usfq-bitacora.pdf` | `9a5f4e14b58d4a20026ab650ebb9fcfe` |
| `03-guias/guia-nutricional-msp-2018.pdf` | `d83c7bec0d2af2894a369b099af8417b` |
| `03-guias/guia-nutricional-msp-2018-recetas.pdf` | `9cb22b220818a1da2aed7da949d7322d` |
| `04-recetas/catalogo-recetas-ecuatorianas.xlsx` | `6fdb8290feea600460938e46a72d3212` |
| `05-cookbooks/alimentacion-saludable-ninos-6-36-meses.pdf` | `9b192b7f6fbf994f1213def81b3beb16` |
| `05-cookbooks/cocina-celebraciones.pdf` | `47cab97770b31ad38fc2ec4e36cf05bb` |
| `05-cookbooks/cocina-manabi-milenaria.pdf` | `e0810db6c45b0d9deccd34555b481a6c` |
| `05-cookbooks/libro-familias-origenes-iii.pdf` | `1b4e89eabcf242de2e027f38d2602d51` |
| `05-cookbooks/manual-practico-cocinas-induccion.pdf` | `ec260781dd158e190333df29481ed7ba` |
| `05-cookbooks/recetario-cocina-tradicional-ecuatoriana.pdf` | `ea0e1834657ca2fed28d31a7b9c69716` |
| `05-cookbooks/recetas-quinua-hoy.pdf` | `e62b1b8135607b9a90d006949cb413ad` |

Comprobar con:

```bash
cd sources && find . -type f -exec md5sum {} \; | sort -k2
```

## Licencia

Las fuentes son obras de terceros y **conservan sus licencias originales**. Este
repositorio se distribuye bajo licencia MIT, pero esa licencia **solo cubre el
código**: no cubre los documentos de `sources/`. Consulta `docs/SOURCES.md` para
las referencias y condiciones de uso de cada una.
