# =========================================================================
# 05_M1_pseudopanel_mensual.R
# Descripcion: Construye el pseudopanel mensual colapsado por cohorte
#   - Lee: 03_base_entrenamiento.parquet
#   - Nominales -> dummy k-1 (proporcion ponderada en cohorte x mes)
#   - Continuas, ordinales, binarias -> promedio ponderado (fexp)
#   - Excluye cod_provincia, cod_region, jefe_sexo (absorbidas por id_cohorte)
#   - Exporta: 05_pseudopanel_mensual.parquet
#               outputs/05_catalogo_variables_pseudopanel.csv
#               outputs/05_catalogo_dummies_nominales.csv
# =========================================================================

rm(list = ls())
gc()

library(tidyverse)
library(arrow)

source("03_modelo_cohortes_M1/R/vars_compuestas_m1.R")
source("03_modelo_cohortes_M1/R/f_expandir_nominales_m1.R")

RUTA_BASE <- "02_procesamiento/outputs/03_base_entrenamiento.parquet"
RUTA_OUT  <- "03_modelo_cohortes_M1/outputs/05_pseudopanel_mensual.parquet"
RUTA_CAT  <- "03_modelo_cohortes_M1/outputs/05_catalogo_variables_pseudopanel.csv"
RUTA_DUM  <- "03_modelo_cohortes_M1/outputs/05_catalogo_dummies_nominales.csv"

vars_endogenas <- c(
  "pobreza_linea", "pobreza_extrema",
  "ipm_pobre", "nbi_pobre", "nbi_pobre_2dim"
)

# =========================================================================
# CARGAR DATOS
# =========================================================================
cat("Leyendo base de entrenamiento...\n")
base <- read_parquet(RUTA_BASE) %>%
  filter(!is.na(id_cohorte)) %>%
  mutate(
    periodo = as.character(periodo),
    anio = as.numeric(substr(periodo, 1, 4)),
    mes  = as.numeric(substr(periodo, 5, 6)),
    t    = (anio - 2021) * 12 + mes
  )

cat("Total hogares:", nrow(base), "\n")
cat("Periodos unicos:", n_distinct(base$periodo), "\n")
cat("Cohortes unicas:", n_distinct(base$id_cohorte), "\n")

# =========================================================================
# EXPANDIR NOMINALES (k-1) A NIVEL HOGAR
# =========================================================================
cat("\nExpandiendo nominales a dummy k-1...\n")
exp <- expandir_nominales_k1(base, VARS_NOMINALES_M1)
base <- exp$data
dummy_cols <- exp$dummy_names
cat("Nominales expandidas:", length(VARS_NOMINALES_M1), "\n")
cat("Columnas dummy creadas:", length(dummy_cols), "\n")
write_csv(exp$catalogo_dummies, RUTA_DUM)

vars_promediar <- unique(c(
  VARS_COMPUESTAS_M1,
  dummy_cols,
  vars_endogenas,
  "ingpc"
))
vars_promediar <- intersect(vars_promediar, names(base))
cat("Variables a promediar (post-expansion):", length(vars_promediar), "\n")

# =========================================================================
# COLAPSAR POR COHORTE x PERIODO (MES)
# =========================================================================
cat("\nColapsando por cohorte x mes...\n")

pseudopanel <- base %>%
  select(id_hogar, id_cohorte, periodo, anio, mes, t, fexp, all_of(vars_promediar)) %>%
  group_by(id_cohorte, periodo, anio, mes, t) %>%
  summarise(
    n_hogares_muestra   = n(),
    n_hogares_poblacion = sum(fexp, na.rm = TRUE),
    across(all_of(vars_promediar),
           ~ weighted.mean(.x, w = fexp, na.rm = TRUE),
           .names = "{.col}"),
    .groups = "drop"
  )

cat("Pseudopanel final:", nrow(pseudopanel), "filas x", ncol(pseudopanel), "columnas\n")

# =========================================================================
# ALERTA: dummies con varianza cero (riesgo EDA / VIF)
# =========================================================================
if (length(dummy_cols) > 0) {
  var_dummy <- pseudopanel %>%
    select(all_of(dummy_cols)) %>%
    summarise(across(everything(), ~ var(.x, na.rm = TRUE))) %>%
    pivot_longer(everything(), names_to = "variable", values_to = "varianza") %>%
    filter(is.na(varianza) | varianza <= 0)

  cat("\nDummies con varianza cero en pseudopanel:", nrow(var_dummy), "\n")
  if (nrow(var_dummy) > 0) {
    cat("(El EDA las excluira; revisar 05_catalogo_dummies_nominales.csv)\n")
    print(head(var_dummy, 15), n = 15)
  }
}

# Catalogo breve de variables del pseudopanel
catalogo <- tibble(
  variable = vars_promediar,
  tipo = case_when(
    variable %in% dummy_cols ~ "dummy_nominal",
    variable %in% VARS_CONTINUAS_M1 ~ "continua",
    variable %in% VARS_BINARIAS_M1 ~ "binaria",
    variable %in% VARS_ORDINALES_M1 ~ "ordinal",
    variable %in% vars_endogenas ~ "endogena_pobreza",
    variable == "ingpc" ~ "target",
    TRUE ~ "otro"
  ),
  en_compuestas_m1 = variable %in% c(VARS_COMPUESTAS_M1, dummy_cols)
) %>%
  left_join(
    exp$catalogo_dummies %>%
      filter(!is.na(dummy_columna)) %>%
      transmute(variable = dummy_columna, variable_origen, categoria_dummy = categoria),
    by = "variable"
  )

write_csv(catalogo, RUTA_CAT)

write_parquet(pseudopanel, RUTA_OUT)
cat("\nListo! Exportado a:", RUTA_OUT, "\n")
cat("Catalogo:", RUTA_CAT, "\n")
cat("Dummies nominales:", RUTA_DUM, "\n")
cat("Nota: nominales -> dummy k-1 -> proporcion cohorte; ordinales -> indice agregado.\n")

source("03_modelo_cohortes_M1/R/f_catalogo_pseudopanel_m1.R")
generar_catalogo_pseudopanel(ruta_pp = RUTA_OUT)
