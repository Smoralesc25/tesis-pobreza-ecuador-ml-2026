# =========================================================================
# 11_M1_crear_lags.R
# Descripcion: Agrega lags temporales al pseudopanel para el modelo dinamico M1
#
#   Ecuacion objetivo (Deaton / Moffitt):
#     ln(ingpc)_c,t = a_c + rho * ln(ingpc)_c,t-1 + B * X_c,t + g * t + e_c,t
#
#   Inputs:
#     outputs/05_pseudopanel_mensual.parquet
#     modelamiento/M1/outputs/09_predictores_M1.csv
#
#   Outputs:
#     modelamiento/M1/outputs/11_pseudopanel_lags.parquet
#     modelamiento/M1/outputs/11_catalogo_lags.csv
#     modelamiento/M1/outputs/11_resumen_lags.txt
#
#   Lags generados:
#     - ln_ingpc_lag1 ... ln_ingpc_lag12  (persistencia del ingreso)
#     - {predictor}_lag1 para cada X elegida ( rezago corto de covariables )
#
# Ubicacion: 03_modelo_cohortes_M1/modelamiento/M1/
# Ejecutar desde la raiz del proyecto.
# =========================================================================

rm(list = ls())
gc()

library(tidyverse)
library(arrow)

# =========================================================================
# CONFIGURACION
# =========================================================================
RUTA_PP   <- "03_modelo_cohortes_M1/outputs/05_pseudopanel_mensual.parquet"
RUTA_PRED <- "03_modelo_cohortes_M1/modelamiento/M1/outputs/09_predictores_M1.csv"
RUTA_OUT  <- "03_modelo_cohortes_M1/modelamiento/M1/outputs/"

dir.create(RUTA_OUT, showWarnings = FALSE, recursive = TRUE)

METADATOS <- c(
  "id_cohorte", "periodo", "anio", "mes", "t",
  "n_hogares_muestra", "n_hogares_poblacion"
)

MAX_LAG_Y <- 12L   # rezagos de ln(ingpc)
MAX_LAG_X <- 1L    # rezago de predictores (contemporaneo X + lag1 opcional en script 12)
ANIO_TRAIN_MAX <- 2024L
ANIO_TEST <- 2025L

# =========================================================================
# CARGAR
# =========================================================================
cat("=== 11. Creacion de lags — M1 ===\n\n")

if (!file.exists(RUTA_PP)) {
  stop("Falta pseudopanel. Ejecute 05_M1_pseudopanel_mensual.R")
}
if (!file.exists(RUTA_PRED)) {
  stop("Falta lista de predictores. Ejecute analisis_eda/09_M1_seleccion_predictores.R")
}

pp <- read_parquet(RUTA_PP)
predictores <- read_csv(RUTA_PRED, show_col_types = FALSE)$variable

cat("Pseudopanel:", nrow(pp), "filas x", ncol(pp), "columnas\n")
cat("Predictores en CSV:", length(predictores), "\n")

# Validar predictores disponibles
faltantes <- setdiff(predictores, names(pp))
if (length(faltantes) > 0) {
  cat("\nAVISO: predictores no encontrados en pseudopanel (se omiten):\n")
  cat(" ", paste(faltantes, collapse = ", "), "\n")
  predictores <- intersect(predictores, names(pp))
}
if (length(predictores) == 0) stop("Ningun predictor valido en pseudopanel.")

cat("Predictores validos:", length(predictores), "\n")

if (!"ingpc" %in% names(pp)) stop("Falta columna ingpc en pseudopanel.")

# =========================================================================
# TRANSFORMACION Y LAGS (por cohorte, orden temporal t)
# =========================================================================
cat("\nGenerando lags por cohorte (t = mes continuo desde 2021)...\n")

pp <- pp %>%
  arrange(id_cohorte, t) %>%
  mutate(
    ln_ingpc = log(pmax(ingpc, 1e-6)),
    muestra  = case_when(
      anio <= ANIO_TRAIN_MAX ~ "train",
      anio == ANIO_TEST      ~ "test",
      TRUE                   ~ "otro"
    )
  ) %>%
  group_by(id_cohorte)

# Lags del ingreso (ln)
for (k in seq_len(MAX_LAG_Y)) {
  nombre_lag <- paste0("ln_ingpc_lag", k)
  pp[[nombre_lag]] <- dplyr::lag(pp$ln_ingpc, n = k)
}

# Lags de predictores
if (MAX_LAG_X >= 1) {
  for (var in predictores) {
    for (k in seq_len(MAX_LAG_X)) {
      nombre_lag <- paste0(var, "_lag", k)
      pp[[nombre_lag]] <- dplyr::lag(pp[[var]], n = k)
    }
  }
}

pp <- pp %>% ungroup()

# =========================================================================
# RESUMEN Y FILAS UTILIZABLES
# =========================================================================
n_antes <- nrow(pp)

# Minimo requerido para modelo dinamico de primer orden: lag1 de ingreso
pp_modelo <- pp %>% filter(!is.na(ln_ingpc_lag1))

cat("\nFilas totales:", n_antes, "\n")
cat("Filas con ln_ingpc_lag1 (utilizables M1):", nrow(pp_modelo), "\n")
cat("Filas perdidas por lag:", n_antes - nrow(pp_modelo), "\n")

resumen_muestra <- pp_modelo %>%
  count(muestra, name = "n_filas")

cat("\nPor muestra (con lag1):\n")
print(resumen_muestra, n = Inf)

resumen_cohortes <- pp_modelo %>%
  summarise(
    n_cohortes   = n_distinct(id_cohorte),
    n_periodos   = n_distinct(periodo),
    anio_min     = min(anio),
    anio_max     = max(anio),
    .groups = "drop"
  )

# Catalogo de columnas del dataset con lags
cols_lag_y <- paste0("ln_ingpc_lag", seq_len(MAX_LAG_Y))
cols_lag_x <- as.vector(t(outer(predictores, seq_len(MAX_LAG_X),
                              function(v, k) paste0(v, "_lag", k))))

catalogo_lags <- bind_rows(
  tibble(
    variable = c("ingpc", "ln_ingpc", cols_lag_y),
    tipo = c(
      "target_nivel", "target_log",
      rep("lag_ingpc", length(cols_lag_y))
    ),
    rol_modelo = c("y_nivel", "y_log", rep("y_lag", length(cols_lag_y)))
  ),
  tibble(
    variable = predictores,
    tipo = "predictor_nivel",
    rol_modelo = "x_contemporaneo"
  ),
  tibble(
    variable = cols_lag_x,
    tipo = "predictor_lag",
    rol_modelo = "x_lag"
  ),
  tibble(
    variable = METADATOS,
    tipo = "metadato",
    rol_modelo = "id_tiempo_peso"
  ),
  tibble(
    variable = "muestra",
    tipo = "metadato",
    rol_modelo = "train_test"
  )
)

# =========================================================================
# EXPORTAR
# =========================================================================
write_parquet(pp, paste0(RUTA_OUT, "11_pseudopanel_lags.parquet"))
write_csv(catalogo_lags, paste0(RUTA_OUT, "11_catalogo_lags.csv"))

texto_resumen <- c(
  "================================================================================",
  "RESUMEN LAGS M1 — script 11",
  paste("Fecha:", Sys.time()),
  "================================================================================",
  "",
  paste("Input pseudopanel:", RUTA_PP),
  paste("Predictores (script 09):", length(predictores)),
  paste("MAX_LAG_Y (ln ingpc):", MAX_LAG_Y),
  paste("MAX_LAG_X (predictores):", MAX_LAG_X),
  "",
  paste("Filas totales:", n_antes),
  paste("Filas con ln_ingpc_lag1:", nrow(pp_modelo)),
  paste("Cohortes:", resumen_cohortes$n_cohortes),
  paste("Periodos:", resumen_cohortes$n_periodos),
  paste("Anios:", resumen_cohortes$anio_min, "-", resumen_cohortes$anio_max),
  "",
  "MUESTRA (train 2021-2024 / test 2025):",
  paste(capture.output(print(resumen_muestra)), collapse = "\n"),
  "",
  "COLUMNAS CLAVE PARA SCRIPT 12:",
  "  y:  ln_ingpc",
  "  y_lag: ln_ingpc_lag1",
  "  x:  columnas en 09_predictores_M1.csv",
  "  ef: id_cohorte",
  "  t:  tendencia temporal",
  "  peso sugerido: n_hogares_muestra",
  "",
  "Output: modelamiento/M1/outputs/11_pseudopanel_lags.parquet",
  "================================================================================"
)

writeLines(texto_resumen, paste0(RUTA_OUT, "11_resumen_lags.txt"))
cat(paste(texto_resumen, collapse = "\n"), "\n")
