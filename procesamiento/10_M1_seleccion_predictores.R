# =========================================================================
# 09_M1_seleccion_predictores.R
# Integra EDA (06-08) y define predictoras finales M1 (pool completo)
# Ubicacion: 03_modelo_cohortes_M1/analisis_eda/
# =========================================================================

rm(list = ls())
gc()

library(tidyverse)
library(arrow)

tryCatch({ library(car); tiene_car <- TRUE }, error = function(e) { tiene_car <- FALSE })

source("03_modelo_cohortes_M1/R/f_seleccion_predictores_m1.R")

RUTA_PP   <- "03_modelo_cohortes_M1/outputs/05_pseudopanel_mensual.parquet"
RUTA_EDA  <- "03_modelo_cohortes_M1/analisis_eda/"
RUTA_MOD  <- "03_modelo_cohortes_M1/modelamiento/M1/outputs/"

dir.create(RUTA_MOD, showWarnings = FALSE, recursive = TRUE)

for (f in c("06_top_correlaciones.csv", "06_pares_colineales.csv", "07_pca_cargas.csv")) {
  if (!file.exists(paste0(RUTA_EDA, f))) stop("Falta ", f, ". Ejecute scripts 06-08.")
}

pp <- read_parquet(RUTA_PP)
cor_target <- read_csv(paste0(RUTA_EDA, "06_top_correlaciones.csv"), show_col_types = FALSE)
pca_cargas <- read_csv(paste0(RUTA_EDA, "07_pca_cargas.csv"), show_col_types = FALSE) %>%
  mutate(peso_pca = pmax(abs(PC1), abs(PC2), na.rm = TRUE))

cat("=== 09. Seleccion predictores M1 (pool completo) ===\n\n")

res <- seleccionar_predictores_m1(
  pp = pp,
  cor_target = cor_target,
  pca_cargas = pca_cargas,
  tiene_car = tiene_car,
  etiqueta = "M1"
)

write_csv(res$detalle, paste0(RUTA_EDA, "09_seleccion_detalle.csv"))
write_csv(res$predictores_final, paste0(RUTA_MOD, "09_predictores_M1.csv"))

resumen <- c(
  "================================================================================",
  "RESUMEN SELECCION PREDICTORES M1 — script 09 (pool completo)",
  paste("Fecha:", Sys.time()),
  "================================================================================",
  "",
  paste("Pool de candidatas:", res$n_pool),
  paste("Elegidas:", res$n_elegidas),
  paste("Excluidas:", sum(res$detalle$estado == "EXCLUIDA")),
  "",
  "Nominales expandidas a dummy k-1 (proporcion cohorte); ordinales/binarias/continuas: promedio ponderado.",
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
  "Lista para modelamiento: modelamiento/M1/outputs/09_predictores_M1.csv",
  "Comparacion con script 10: 10_resumen_seleccion.txt",
  "================================================================================"
)

writeLines(resumen, paste0(RUTA_EDA, "09_resumen_seleccion.txt"))
cat(paste(resumen, collapse = "\n"), "\n")
