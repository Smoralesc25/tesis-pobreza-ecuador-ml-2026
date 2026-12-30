# =========================================================================
# 07_M1_eda_pca.R
# Descripcion: PCA para reduccion de dimensiones
#   - Input:  03_modelo_cohortes_M1/outputs/05_pseudopanel_mensual.parquet
#   - Output: 03_modelo_cohortes_M1/analisis_eda/
#              07_varianza_explicada.csv
#              07_pca_cargas.csv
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
predictores <- setdiff(names(pp), c(metadatos, "ingpc"))

# Limpiar NAs en nombres
predictores <- predictores[!is.na(predictores)]
cat("Predictores:", length(predictores), "\n")

# === PCA ===
cat("\nPreparando datos para PCA...\n")

# 1. Filtrar variables con varianza positiva (sin NAs en nombres)
vars_ok <- predictores[sapply(pp %>% select(all_of(predictores)), 
                              function(x) var(x, na.rm = TRUE) > 0)]
vars_ok <- vars_ok[!is.na(vars_ok)]
cat("Variables con varianza > 0:", length(vars_ok), "\n")

# 2. Seleccionar solo esas variables y eliminar filas con NA
pp_pca <- pp %>% select(all_of(vars_ok))

# Verificar NAs
nas_por_col <- colSums(is.na(pp_pca))
if (any(nas_por_col > 0)) {
  cat("Variables con NAs:\n")
  print(nas_por_col[nas_por_col > 0])
  # Eliminar filas con NA
  pp_pca <- na.omit(pp_pca)
}
cat("Filas completas (sin NA):", nrow(pp_pca), "\n")

# 3. Si es muy grande, tomar muestra
if (nrow(pp_pca) > 10000) {
  set.seed(123)
  pp_pca <- pp_pca[sample(nrow(pp_pca), 10000), ]
  cat("Usando muestra de 10,000 filas\n")
}

# 4. Estandarizar
pp_pca <- scale(pp_pca)
cat("Datos estandarizados\n")

# 5. PCA
pca <- prcomp(pp_pca, center = FALSE, scale. = FALSE)
cat("PCA completado\n")

# 6. Varianza explicada
var_exp <- summary(pca)$importance[2, ]
cum_var <- cumsum(var_exp)

var_df <- data.frame(
  componente = 1:length(var_exp),
  var_explicada = var_exp,
  var_acumulada = cum_var
)

write_csv(var_df, paste0(RUTA_OUT, "07_varianza_explicada.csv"))

cat("\nVarianza explicada:\n")
for (pc in c(1, 2, 3, 5, 10, 20, 50)) {
  if (pc <= length(var_exp)) {
    cat("  PC", pc, ": ", round(var_exp[pc] * 100, 1), "%", 
        " (acum: ", round(cum_var[pc] * 100, 1), "%)\n", sep = "")
  }
}

n_80 <- which(cum_var >= 0.8)[1]
n_90 <- which(cum_var >= 0.9)[1]
cat("\nComponentes necesarios:\n")
cat("  80% varianza:", n_80, "\n")
cat("  90% varianza:", n_90, "\n")

# 7. Cargas factoriales (top en PC1 y PC2)
cargas <- as.data.frame(pca$rotation[, 1:2]) %>%
  rownames_to_column("variable") %>%
  rename(PC1 = 2, PC2 = 3) %>%
  mutate(
    peso_PC1 = abs(PC1),
    peso_PC2 = abs(PC2)
  )

write_csv(cargas, paste0(RUTA_OUT, "07_pca_cargas.csv"))

cat("\nTop 10 variables en PC1 (las que mas pesan en la primera componente):\n")
top_pc1 <- cargas %>% arrange(desc(peso_PC1)) %>% slice_head(n = 10)
print(top_pc1[, c("variable", "PC1")], row.names = FALSE)

cat("\nTop 10 variables en PC2:\n")
top_pc2 <- cargas %>% arrange(desc(peso_PC2)) %>% slice_head(n = 10)
print(top_pc2[, c("variable", "PC2")], row.names = FALSE)

cat("\nExportado a:", RUTA_OUT, "\n")
