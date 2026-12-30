# Pipeline de procesamiento y armonización (R y Python)

Esta carpeta contiene los scripts originales de limpieza, construcción de indicadores homologados (ASB, déficit habitacional, NBI, IPM, mercado laboral, educación, composición del hogar y transferencias no contributivas) y armado del pseudopanel dinámico de cohortes.

---

## 1. Requisitos de software

- **R (>= 4.3 / probado en 4.5.x):** `tidyverse`, `haven`, `arrow`, `data.table`
- **Python (>= 3.10 / probado en 3.12.10):** `pandas`, `numpy`, `pyarrow`, `pyreadstat`, `requests`

> **Nota sobre rutas relativas en los scripts R:** Los scripts `01`–`13` se conservan exactamente como fueron ejecutados en la arquitectura original del proyecto (`01_datos/`, `02_procesamiento/outputs/` y `03_modelo_cohortes_M1/outputs/`). Para ejecutarlos desde cero en una máquina nueva, ajuste las constantes `RUTA_*` al inicio de cada script o cree enlaces simbólicos hacia `data/raw/` y `data/processed/`. Una vez generados los `.parquet`, colóquelos en `data/processed/` (o apunte `TESIS_PROCESSED_DIR`) y toda la fase de modelación en Python (`scripts/`) operará de forma completamente portable.

---

## 2. Secuencia de ejecución

| Paso | Script | Lenguaje | Descripción y salida principal |
|---:|---|---|---|
| 0 | `00_descargar_mdh_bonos.py` | Python | Consulta la API CKAN de `datosabiertos.gob.ec` y agrega conteos mensuales de beneficiarios BDH/JGL (`mdh_beneficiarios_mensual.csv`). |
| 1 | `01_unificar_personas.R` | R | Lee y limpia microdatos anuales de personas ENEMDU 2021–2025 (`01_enemdu_personas_2021_2025.parquet`). |
| 2 | `02_unificar_viviendas.R` | R | Unifica viviendas ENEMDU 2021–2025 (`02_enemdu_viviendas_2021_2025.parquet`). |
| 3 | `03_generar_base_entrenamiento.R` | R | Integra todas las funciones en `R/f_enemdu_*.R` (ASB, déficit, NBI, IPM, jefe de hogar, cohortes, madre soltera) y exporta `03_base_entrenamiento.parquet` (`520,287` hogares). |
| 4 | `04_catalogo_base_entrenamiento.R` | R | Genera catálogo de control de calidad y metadatos de la base armonizada. |
| 5 | `05_generar_base_cpv.py` (o `.R`) | Python / R | Procesa y homologa el CPV 2022 parroquia por parroquia con las mismas definiciones de indicadores (`04_base_cpv_hogar.parquet`, `5,188,827` hogares). |
| 6 | `06_M1_pseudopanel_mensual.R` | R | Expande variables nominales (`k-1`) y colapsa por `id_cohorte × periodo` ponderando por `fexp` (`05_pseudopanel_mensual.parquet`). |
| 7–11 | `07_M1_eda_correlacion.R` … `11_M1_seleccion_compuestas.R` | R | Diagnóstico de correlación, PCA, VIF y selección parsimoniosa de predictores (`09_predictores_M1.csv`, `10_predictores_M2.csv`). |
| 12 | `12_M1_crear_lags.R` | R | Calcula rezagos temporales del ingreso (`ln_ingpc_lag1`…`lag12`) y covariables (`11_pseudopanel_lags.parquet`). |
| 13 | `13_M1_extraer_bonos.R` | R | Extrae montos de BDH y JGL (`p75`–`p78`) a nivel hogar ENEMDU (`14_bonos_enemdu_hogar.parquet`). |

---

## 3. Funciones auxiliares (`procesamiento/R/`)

Contiene la implementación modular de cada indicador socioeconómico utilizado tanto en ENEMDU como en la homologación del CPV 2022 (`f_enemdu_asb.R`, `f_enemdu_deficit_habitacional.R`, `f_enemdu_educacion.R`, `f_enemdu_laboral.R`, `f_enemdu_nbi.R`, `f_enemdu_ipm.R`, `f_enemdu_cohortes.R`, `f_enemdu_bonos_nc.R`, `f_cpv_harmonizar.R`, entre otras).
