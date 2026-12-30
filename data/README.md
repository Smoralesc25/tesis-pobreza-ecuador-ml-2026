# Guía de datos oficiales (INEC y MDH)

Los microdatos originales y las bases procesadas en formato `.parquet` superan los límites de almacenamiento de GitHub (varios gigabytes en total, especialmente el CPV 2022 con más de 5.18 millones de hogares), por lo que están excluidos del control de versiones mediante `.gitignore`. Todos los insumos provienen de fuentes estadísticas públicas y oficiales del Ecuador.

---

## 1. Fuentes públicas oficiales

| Fuente | Periodo / cobertura | Portal oficial | Archivos clave |
|---|---|---|---|
| **ENEMDU anual** (Personas y Viviendas) | 2021, 2022, 2023, 2024 y 2025 | INEC — *Encuesta Nacional de Empleo, Desempleo y Subempleo* (`ecuadorencifras.gob.ec`) | `BDDenemdu_personas_202X_anual.sav` y `BDDenemdu_vivienda_202X_anual.sav` |
| **CPV 2022** (Población, Hogares y Viviendas) | 2022 (nacional, 5.19 M hogares) | INEC — *Censo de Población y Vivienda 2022* (`censoecuador.gob.ec`) | Bases SPSS por parroquia / archivo nacional de viviendas, hogares y personas |
| **Cartografía censal CPV 2022** | 53,466 sectores censales | INEC — *Geoportal / Sectores censales anonimizados 2022* | `sectores_anonimizados.gpkg` (capa `sectores_anonimizados_indicadores_censo_2022`) |
| **Transferencias no contributivas (BDH y JGL)** | 2023–2025 (mensual) | Portal de Datos Abiertos del Ecuador (`www.datosabiertos.gob.ec`, MIES/MDH) | Descargables automáticamente con `procesamiento/00_descargar_mdh_bonos.py` |

---

## 2. Estructura de carpetas esperada

```text
data/
├── raw/
│   ├── enemdu2021/ ... enemdu2025/         # Microdatos SPSS (.sav) de ENEMDU
│   ├── cpv2022/                            # Microdatos SPSS del CPV 2022
│   └── bonos/aggregados/
│       └── mdh_beneficiarios_mensual.csv   # Generado por procesamiento/00_descargar_mdh_bonos.py
├── external/
│   └── cartografia/sectores_censales/
│       └── sectores_anonimizados.gpkg      # Cartografía censal INEC CPV 2022
└── processed/
    ├── 01_enemdu_personas_2021_2025.parquet
    ├── 02_enemdu_viviendas_2021_2025.parquet
    ├── 03_base_entrenamiento.parquet       # Base armonizada ENEMDU (520,287 hogares)
    ├── 01_panel_hogar_enemdu.parquet       # Panel hogar listo para M2 (misma cobertura 2021-2025)
    ├── 04_base_cpv_hogar.parquet           # Base CPV 2022 homologada (5,188,827 hogares)
    ├── 11_pseudopanel_lags.parquet         # Pseudopanel de cohortes con rezagos para M1
    ├── 14_bonos_enemdu_hogar.parquet       # Transferencias BDH/JGL a nivel hogar ENEMDU
    ├── 09_predictores_M1.csv               # [Incluido en el repositorio]
    ├── 10_predictores_M2.csv               # [Incluido en el repositorio — 58 predictores]
    └── 12_predictores_ml.csv               # [Incluido en el repositorio — 40 predictores base M1]
```

---

## 3. Sobreescritura de rutas mediante variables de entorno

Si conserva los archivos pesados en un disco externo o carpeta local fuera del repositorio, no es necesario copiarlos dentro de `data/`. El módulo `src/tesis_pobreza/paths.py` lee automáticamente las siguientes variables de entorno opcionales:

- `TESIS_DATA_DIR`: reemplaza la carpeta raíz `data/`
- `TESIS_RAW_DIR`: reemplaza `data/raw/`
- `TESIS_PROCESSED_DIR`: reemplaza `data/processed/` (los archivos CSV de predictores hacen *fallback* automático a `data/processed/` del repositorio si no existen en la ruta externa)
- `TESIS_EXTERNAL_DIR`: reemplaza `data/external/`
- `TESIS_SECTOR_PARQUET`: ruta opcional a `pobreza_sector.parquet` para `scripts/12_diagnostico_oe1_y_sectores.py`

Ejemplo en Windows PowerShell:

```powershell
$env:TESIS_PROCESSED_DIR = "D:\mis_datos\processed"
python scripts/04_baseline_ols.py
```
