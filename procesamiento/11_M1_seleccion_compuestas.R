# =========================================================================
# 10_M1_seleccion_compuestas.R
# Seleccion solo con variables compuestas/originales (modulos R/)
# Analisis de robustez vs script 09
# Ubicacion: 03_modelo_cohortes_M1/analisis_eda/
# =========================================================================

rm(list = ls())
gc()

library(tidyverse)
library(arrow)

tryCatch({ library(car); tiene_car <- TRUE }, error = function(e) { tiene_car <- FALSE })

source("03_modelo_cohortes_M1/R/vars_compuestas_m1.R")
source("03_modelo_cohortes_M1/R/f_seleccion_predictores_m1.R")

RUTA_PP  <- "03_modelo_cohortes_M1/outputs/05_pseudopanel_mensual.parquet"
RUTA_EDA <- "03_modelo_cohortes_M1/analisis_eda/"
RUTA_MOD <- "03_modelo_cohortes_M1/modelamiento/M1/outputs/"

dir.create(RUTA_MOD, showWarnings = FALSE, recursive = TRUE)

for (f in c("06_top_correlaciones.csv", "07_pca_cargas.csv")) {
  if (!file.exists(paste0(RUTA_EDA, f))) stop("Falta ", f, ". Ejecute scripts 06-09.")
}

pp <- read_parquet(RUTA_PP)
cor_target <- read_csv(paste0(RUTA_EDA, "06_top_correlaciones.csv"), show_col_types = FALSE)
pca_cargas <- read_csv(paste0(RUTA_EDA, "07_pca_cargas.csv"), show_col_types = FALSE) %>%
  mutate(peso_pca = pmax(abs(PC1), abs(PC2), na.rm = TRUE))

cat("=== 10. Seleccion predictores M1 (solo compuestas R/) ===\n\n")

res <- seleccionar_predictores_m1(
  pp = pp,
  cor_target = cor_target,
  pca_cargas = pca_cargas,
  candidatos = VARS_COMPUESTAS_M1,
  tiene_car = tiene_car,
  etiqueta = "M1-compuestas"
)

write_csv(res$detalle, paste0(RUTA_EDA, "10_seleccion_detalle.csv"))
write_csv(res$predictores_final, paste0(RUTA_MOD, "10_predictores_M1_compuestas.csv"))

set_09 <- character(0)
if (file.exists(paste0(RUTA_MOD, "09_predictores_M1.csv"))) {
  set_09 <- read_csv(paste0(RUTA_MOD, "09_predictores_M1.csv"), show_col_types = FALSE)$variable
}
set_10 <- res$predictores_final$variable

comparacion <- tibble(
  variable = union(set_09, set_10),
  en_09  = variable %in% set_09,
  en_10  = variable %in% set_10
)
write_csv(comparacion, paste0(RUTA_EDA, "10_comparacion_09_vs_10.csv"))

resumen <- c(
  "================================================================================",
  "RESUMEN SELECCION COMPUESTAS — script 10",
  paste("Fecha:", Sys.time()),
  "================================================================================",
  "",
  paste("Pool compuestas (modulos R/):", length(VARS_COMPUESTAS_M1)),
  paste("Disponibles en pseudopanel:", res$n_pool),
  paste("Elegidas:", res$n_elegidas),
  "Target EDA: ln(ingpc) = log(ingpc), alineado con el modelo M1.",
  "",
  "PREDICTORES ELEGIDOS:",
  if (res$n_elegidas > 0) {
    paste0("  ", seq_len(res$n_elegidas), ". ", res$predictores_final$variable,
           "  |r|=", round(res$predictores_final$abs_cor, 3))
  } else {
    "  (ninguna)"
  },
  "",
  "COMPARACION CON SCRIPT 09:",
  paste("  Solo en 09:", paste(setdiff(set_09, set_10), collapse = ", ")),
  paste("  Solo en 10:", paste(setdiff(set_10, set_09), collapse = ", ")),
  paste("  En ambos:", length(intersect(set_09, set_10)), "variables"),
  "",
  "Uso: 09 = modelo principal; 10 = sensibilidad en script 12 (modelamiento).",
  "================================================================================"
)

writeLines(resumen, paste0(RUTA_EDA, "10_resumen_seleccion.txt"))
cat(paste(resumen, collapse = "\n"), "\n")
