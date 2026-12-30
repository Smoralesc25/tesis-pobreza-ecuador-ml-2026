# =========================================================================
# 06_M1_eda_correlacion.R
# Descripcion: Correlacion de predictores con ln(ingpc) (target del M1)
#   - Input:  03_modelo_cohortes_M1/outputs/05_pseudopanel_mensual.parquet
#   - Output: 03_modelo_cohortes_M1/analisis_eda/
#              06_top_correlaciones.csv
#              06_pares_colineales.csv
# =========================================================================

rm(list = ls())
gc()

library(tidyverse)
library(arrow)

# Config
RUTA_PP <- "03_modelo_cohortes_M1/outputs/05_pseudopanel_mensual.parquet"
RUTA_OUT <- "03_modelo_cohortes_M1/analisis_eda/"

dir.create(RUTA_OUT, showWarnings = FALSE, recursive = TRUE)

# Cargar
cat("Cargando pseudopanel...\n")
pp <- read_parquet(RUTA_PP)

metadatos <- c("id_cohorte", "periodo", "anio", "mes", "t",
               "n_hogares_muestra", "n_hogares_poblacion")
target <- "ingpc"
predictores <- setdiff(names(pp), c(metadatos, target))
cat("Predictores:", length(predictores), "\n")
cat("Filas pseudopanel:", nrow(pp), "\n")

pp <- pp %>% mutate(ln_ingpc = log(pmax(.data[[target]], 1e-6)))

# === 1. Correlacion con target (logaritmo natural del ingreso) ===
cat("\nCalculando correlacion con ln(ingpc)...\n")
cor_target <- cor(pp %>% select(all_of(c(predictores, "ln_ingpc"))),
                  use = "pairwise.complete.obs")
cor_target <- cor_target["ln_ingpc", predictores] %>%
  as.data.frame() %>%
  rownames_to_column("variable") %>%
  rename(cor_ln_ingpc = 2) %>%
  arrange(desc(abs(cor_ln_ingpc))) %>%
  mutate(signo = ifelse(cor_ln_ingpc > 0, "positiva", "negativa"))

# Exportar
write_csv(cor_target, paste0(RUTA_OUT, "06_top_correlaciones.csv"))

cat("Top 20:\n")
print(head(cor_target, 20), row.names = FALSE)

# === 2. Pares colineales (> 0.8) ===
cat("\nBuscando pares con correlacion > 0.8...\n")
cor_matrix <- cor(pp %>% select(all_of(predictores)), use = "pairwise.complete.obs")
cor_alta <- which(abs(cor_matrix) > 0.8 & upper.tri(cor_matrix), arr.ind = TRUE)

if (nrow(cor_alta) > 0) {
  pares <- data.frame(
    var1 = rownames(cor_matrix)[cor_alta[, 1]],
    var2 = colnames(cor_matrix)[cor_alta[, 2]],
    correlacion = cor_matrix[cor_alta]
  ) %>%
    arrange(desc(abs(correlacion)))
  
  write_csv(pares, paste0(RUTA_OUT, "06_pares_colineales.csv"))
  cat("Pares encontrados:", nrow(pares), "\n")
  print(head(pares, 10), row.names = FALSE)
} else {
  cat("Ningun par con correlacion > 0.8\n")
}

cat("\nExportado a:", RUTA_OUT, "\n")
