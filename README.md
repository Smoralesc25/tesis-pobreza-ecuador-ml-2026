# Predicción de la pobreza y evaluación de la incidencia de las transferencias no contributivas en Ecuador para 2026, mediante técnicas de aprendizaje automático

Repositorio oficial de replicación del Proyecto de Titulación previo a la obtención del título de **Magíster en Economía con mención en Inteligencia Artificial Aplicada** — **Universidad Estatal de Milagro (UNEMI)**, Facultad de Posgrados.

- **Autora:** Sandra Carolina Morales Cazar
- **Tutor:** MSc. Carlos Mario Lazo Vento, Ph.D.
- **Año:** 2026

---

## 1. Alcance y arquitectura metodológica

Este repositorio contiene el código fuente completo, las pruebas unitarias, las listas de predictores armonizados y las tablas/métricas verificadas para replicar los **tres componentes de modelación** del estudio y sus ejercicios de política pública:

1. **Modelo M1 — Pseudopanel dinámico de cohortes (ENEMDU 2021–2025):**
   - Construcción de cohortes sintéticas tipo Deaton (`quinquenio de nacimiento × sexo × provincia`), agregadas a frecuencia anual (`n = 798` celdas en prueba 2025) y ponderadas por `n_hogares_muestra`.
   - Entrenamiento sobre `ln(ingpc)` con validación temporal estricta (`train 2021–2023`, `validación 2024`, `prueba 2025`) y corrección de retransformación con el **factor de Duan (1983)** estimado fuera de muestra (validación 2024).
   - Proyección de pobreza monetaria a **2026** (`18.46 %` con línea extrapolada de `USD 94.08/mes pc`) y simulación contrafactual sin transferencias no contributivas **BDH + JGL** (`+3.30 pp` en 2025; `+3.23 pp` en 2026).

2. **Modelo M2 — Nivel hogar y mapeo censal (ENEMDU 2021–2025 → CPV 2022):**
   - Entrenamiento sobre `520,287` hogares armonizados (`train 2021–2024: n = 416,516`; `test 2025: n = 103,771`) con **58 predictores homologados** entre ENEMDU y el Censo de Población y Vivienda 2022, ponderado por factor de expansión (`fexp`).
   - Retransformación con factor de Duan y **recalibración de umbral fuera de muestra** (aprendida en validación 2024, sin fuga de 2025).
   - *Scoring* censal masivo sobre **`5,188,827` hogares (`16,884,398` personas)** en **`24` provincias, `221` cantones, `1,042` parroquias y `53,466` sectores censales** (`45,918` publicables con ≥ 50 hogares; tasa nacional ponderada por personas: `17.14 %`).

3. **Modelo lineal de referencia (MCO / OLS ponderado):**
   - Regresión lineal por mínimos cuadrados ordinarios ponderados con imputación por mediana ajustada exclusivamente en entrenamiento (`src/tesis_pobreza/models/baseline_ols.py` y `scripts/04_baseline_ols.py`).
   - Estimado bajo **exactamente las mismas particiones temporales, pesos, predictores, factor de Duan y recalibración** que Random Forest y XGBoost, permitiendo cuantificar con rigor la ganancia del aprendizaje automático no lineal.

---

## 2. Resultados principales verificados (prueba fuera de muestra 2025)

### M1 — Cohortes anuales (ENEMDU 2025, `n = 798`, ponderado por `n_hogares_muestra`)

| Modelo | Factor Duan | RMSE (log) | R² (log) | RMSE (USD) | R² (USD) | RMSE (USD, Duan) | MAE (USD, Duan) | R² (USD, Duan) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **OLS (referencia lineal)** | 1.0454 | 0.1665 | 0.7405 | 50.25 | 0.7692 | **49.48** | 34.07 | **0.7762** |
| **XGBoost (fijado M1)** | 1.0421 | 0.1668 | 0.7396 | 53.05 | 0.7428 | 50.37 | **32.64** | 0.7681 |
| **Random Forest** | 1.0486 | **0.1652** | **0.7447** | 58.14 | 0.6911 | 53.77 | 32.71 | 0.7357 |

> **Lectura metodológica:** Al promediar por cohorte anual, la dinámica agregada es cuasi-lineal y OLS alcanza un ajuste muy competitivo (`RMSE = USD 49.48`, `R² = 0.7762`), mientras XGBoost logra el menor `MAE` (`USD 32.64`), supera a Random Forest en escala real y se mantiene estable en validación *rolling-origin* (`2023–2025`).

### M2 — Hogares (ENEMDU 2025, `n = 103,771`, 58 predictores, ponderado por `fexp`)

| Modelo | Factor Duan | RMSE (log) | R² (log) | RMSE (USD) | R² (USD) | RMSE (USD, Duan) | MAE (USD, Duan) | R² (USD, Duan) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **OLS (referencia lineal)** | 1.2467 | 0.5760 | 0.5636 | 278.72 | 0.3735 | 272.25 | 120.51 | 0.4023 |
| **Random Forest** | 1.2112 | 0.5138 | 0.6527 | 259.25 | 0.4580 | 248.03 | 103.88 | 0.5039 |
| **XGBoost (fijado M2, 1,736 árboles)** | 1.1967 | **0.4908** | **0.6832** | **243.05** | **0.5236** | **235.39** | **102.62** | **0.5531** |

#### Clasificación de pobreza a nivel hogar (umbral recalibrado en validación 2024, test 2025)

| Modelo (smearing recalibrado) | Factor recalibración | Exactitud | Precisión | Sensibilidad (*Recall*) | F1-score | Tasa obs. | Tasa pred. |
|---|---:|---:|---:|---:|---:|---:|---:|
| **OLS (referencia lineal)** | 1.3268 | 0.842 | 0.526 | 0.591 | 0.557 | 16.84 % | 18.91 % |
| **XGBoost (fijado M2)** | 1.1981 | **0.873** | **0.610** | **0.687** | **0.646** | 16.84 % | 18.96 % |

> **Lectura metodológica:** A nivel microeconómico de hogar, XGBoost supera a la regresión lineal OLS en **+12.0 pp de R² log** (`0.6832` vs. `0.5636`), reduce el **RMSE en USD 36.85** (`235.39` vs. `272.25`) y mejora la focalización de hogares pobres en **+9.6 pp de sensibilidad** y **+8.9 pp de F1-score**, confirmando el valor de las interacciones no lineales para la desagregación censal.

### Proyección 2026, transferencias no contributivas (BDH + JGL) y mapa CPV 2022

- **Diagnóstico OE1 (ENEMDU 2021–2025, `520,287` hogares):** pobreza monetaria `23.01 % (2021) → 16.84 % (2025)`; ingreso per cápita medio `USD 249.26 → 289.22`; mediana `USD 153.33 → 194.00`; NBI `58.62 % → 56.38 %`; formalidad laboral `29.70 % → 28.65 %`.
- **Proyección 2026 (M1 XGBoost):** `18.46 %` (línea proyectada `USD 94.08/mes pc`, `+1.62 pp` frente a `16.84 %` observado en 2025).
- **Incidencia contrafactual sin BDH + JGL:** la pobreza subiría a `20.15 %` en 2025 (`+3.30 pp`) y a `21.69 %` en 2026 (`+3.23 pp`); la brecha FGT1 aumentaría de `5.10 %` a `7.35 %` (2025) y de `5.84 %` a `8.20 %` (2026).
- **Mapa territorial CPV 2022 (M2 XGBoost):** `53,466` sectores censales (`45,918` publicables con ≥ 50 hogares, mediana `14.13 %`, P25 `7.17 %`, P75 `23.60 %`, `924` sectores con pobreza ≥ 50 %).

---

## 3. Estructura del repositorio

```text
├── README.md                              # Guía general de replicación y resultados verificados
├── LICENSE                                # Licencia MIT
├── requirements.txt                       # Dependencias de Python
├── .gitignore                             # Excluye microdatos pesados INEC/MDH y modelos serializados
├── data/
│   ├── README.md                          # Instrucciones para descargar bases oficiales INEC y MDH
│   ├── raw/                               # (Vacía en Git) microdatos originales ENEMDU, CPV, MDH
│   └── processed/                         # CSV ligeros de predictores M1/M2 (parquets excluidos de Git)
├── procesamiento/
│   ├── README.md                          # Orden exacto del pipeline de armonización en R y Python
│   ├── 00_descargar_mdh_bonos.py          # Descarga y agregación de bonos MDH (datosabiertos.gob.ec)
│   ├── 01_unificar_personas.R ... 13_M1_extraer_bonos.R
│   └── R/                                 # Funciones modulares de indicadores (ASB, NBI, IPM, vivienda, cohortes)
├── src/tesis_pobreza/
│   ├── paths.py                           # Rutas portables con sobreescritura por variables de entorno
│   ├── data/                              # Carga de paneles, catálogo de variables y bonos ENEMDU
│   ├── features/                          # Agregación anual, FeatureBuilderM1/M2, extrapolación 2026
│   ├── models/
│   │   ├── config_m1.py / config_m2.py    # Hiperparámetros y configuración oficial fijada
│   │   ├── train_m1.py                    # Entrenamiento M1 (RF y XGBoost)
│   │   ├── train_m2.py                    # Entrenamiento M2 (RF y XGBoost + recalibración de umbral)
│   │   ├── baseline_ols.py                # Modelo lineal de referencia (MCO / OLS ponderado M1 y M2)
│   │   ├── robustness_m1.py / tune_m1.py  # Rolling-origin y ajuste de hiperparámetros
│   │   ├── projection_m1.py               # Proyección 2026
│   │   └── bonos_scenario.py              # Contrafactual de transferencias no contributivas
│   ├── geo/                               # Scoring CPV 2022 y generación de geometrías territoriales
│   └── utils/                             # Métricas ponderadas, factor de Duan, pobreza y clasificación
├── scripts/
│   ├── 02_train_m1.py                     # Entrena M1 (RF + XGBoost)
│   ├── 03_train_m2.py                     # Entrena M2 (RF + XGBoost)
│   ├── 04_baseline_ols.py                 # Estima modelo lineal OLS en M1 y M2 + Excel comparativo
│   ├── 05_resumen_modelos.py              # Genera reports/RESUMEN_MODELOS.md y resumen_modelos.xlsx
│   ├── 06_robustez_m1.py                  # Validación rolling-origin y celdas de cohortes
│   ├── 07_tune_m1.py                      # Tuning M1 en validación 2024
│   ├── 08_figuras_tesis.py                # Figuras de evaluación M1/M2
│   ├── 09_proyeccion_2026.py              # Proyección de pobreza 2026
│   ├── 10_sensibilidad_bonos.py           # Análisis contrafactual BDH + JGL
│   ├── 11_figuras_politica.py             # Figuras de política pública
│   ├── 12_diagnostico_oe1_y_sectores.py   # Diagnóstico anual OE1 (2021-2025) y resumen OE6 CPV 2022
│   ├── 17_mapa_pobreza.py                 # Scoring CPV 2022 y capas provinciales/cantonales/sectoriales
│   ├── 20_figuras_mapa_v2.py              # Mapas coropléticos nacionales
│   └── 21_mapa_provincial_v2.py           # Mapas detallados por provincia
├── tests/                                 # Pruebas unitarias automatizadas (pytest)
├── artifacts/
│   ├── metrics/                           # JSON y Excel de métricas (M1, M2 y OLS)
│   └── policy/                            # Resultados verificados de proyección, bonos y mapa CPV 2022
└── reports/
    ├── RESUMEN_MODELOS.md                 # Reporte consolidado generado automáticamente
    └── tables/                            # Tablas Excel listas para auditoría del tribunal
```

---

## 4. Requisitos e instalación

### Entorno de referencia empleado en la tesis
- **Hardware:** Dell Inspiron 5570, procesador Intel Core i7-8550U (1.80 GHz, 4 núcleos / 8 hilos), 16 GB de RAM, Windows 10 (64 bits).
- **Software:** Python `3.12.10` (`pandas`, `numpy`, `pyarrow`, `scikit-learn`, `xgboost`, `matplotlib`, `geopandas`, `openpyxl`, `pytest`) y R `4.5.x` (`tidyverse`, `haven`, `arrow`, `data.table`) para el procesamiento inicial desde microdatos SPSS.

### Instalación de dependencias Python

```bash
python -m venv .venv
# En Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# En Linux / macOS:
# source .venv/bin/activate

pip install -r requirements.txt
```

### Verificación inmediata sin microdatos (pruebas unitarias)

Las pruebas unitarias verifican la agregación de cohortes, métricas ponderadas, factor de Duan, calibración de líneas de pobreza, modelo lineal OLS e integridad del paquete sin requerir las bases pesadas de INEC:

```bash
pytest -v
```

---

## 5. Orden de ejecución para replicación completa

### Paso A. Obtención y procesamiento de microdatos oficiales
1. Descargue las bases públicas de **INEC** (ENEMDU anuales 2021–2025, CPV 2022 y cartografía censal) y **MDH/MIES** siguiendo [data/README.md](data/README.md).
2. Ejecute el pipeline de armonización descrito en [procesamiento/README.md](procesamiento/README.md) para producir los archivos `.parquet` en `data/processed/`.
   - *Opcional:* si ya almacena los archivos procesados en otra carpeta local, puede apuntar directamente a ella sin duplicar gigabytes definiendo la variable de entorno `TESIS_PROCESSED_DIR` (y opcionalmente `TESIS_RAW_DIR`, `TESIS_EXTERNAL_DIR` o `TESIS_SECTOR_PARQUET`).

### Paso B. Modelación, línea base lineal (OLS) y políticas públicas

```bash
# 1. Entrenamiento M1 (cohortes: Random Forest y XGBoost)
python scripts/02_train_m1.py

# 2. Entrenamiento M2 (hogares ENEMDU, 58 predictores: Random Forest y XGBoost)
python scripts/03_train_m2.py

# 3. Modelo lineal de referencia (MCO / OLS ponderado en M1 y M2)
python scripts/04_baseline_ols.py

# 4. Reporte consolidado de modelos y pruebas de robustez temporal
python scripts/05_resumen_modelos.py
python scripts/06_robustez_m1.py
python scripts/07_tune_m1.py

# 5. Proyección de pobreza 2026 y simulación contrafactual de bonos (BDH + JGL)
python scripts/09_proyeccion_2026.py
python scripts/10_sensibilidad_bonos.py

# 6. Scoring territorial CPV 2022 (5.19 millones de hogares, 53,466 sectores)
python scripts/17_mapa_pobreza.py --skip-tiles

# 7. Tablas de diagnóstico anual OE1 (2021-2025) y distribución sectorial OE6
python scripts/12_diagnostico_oe1_y_sectores.py

# 8. Figuras y mapas de publicación
python scripts/08_figuras_tesis.py
python scripts/11_figuras_politica.py
python scripts/20_figuras_mapa_v2.py
```

---

## 6. Archivos listos para auditoría inmediata (sin descargar microdatos)

Para facilitar la revisión del tribunal evaluador sin necesidad de descargar varios gigabytes de encuestas censales, el repositorio incluye directamente las salidas livianas verificadas:

- `artifacts/metrics/m1_resumen.json` y `artifacts/metrics/m1_comparacion_modelos.xlsx`
- `artifacts/metrics/m2_resumen.json` y `artifacts/metrics/m2_comparacion_modelos.xlsx`
- `artifacts/metrics/baseline_ols_resumen.json` y `reports/tables/comparacion_ols_vs_ml.xlsx`
- `artifacts/policy/m1_proyeccion_2026/resumen_proyeccion.json` y `reports/tables/m1_proyeccion_2026.xlsx`
- `artifacts/policy/m1_sensibilidad_bonos/resumen_sensibilidad.json` y `reports/tables/m1_sensibilidad_bonos.xlsx`
- `artifacts/policy/m2_mapa_pobreza/resumen_nacional.json` y CSV por provincia (`24`), cantón (`221`) y parroquia (`1,042`)
- `reports/tables/diagnostico_oe1_2021_2025.xlsx` y `reports/tables/resumen_sectores_cpv2022.xlsx`
- `reports/tables/m1_robustez.xlsx`, `reports/tables/m1_tuning.xlsx` y `reports/tables/diccionario_indicadores_m1_m2.xlsx`

---

## 7. Citación sugerida

> Morales Cazar, S. C. (2026). *Predicción de la pobreza y evaluación de la incidencia de las transferencias no contributivas en Ecuador para 2026, mediante técnicas de aprendizaje automático* [Proyecto de Titulación de Maestría, Universidad Estatal de Milagro (UNEMI)]. Tutor: C. M. Lazo Vento.
