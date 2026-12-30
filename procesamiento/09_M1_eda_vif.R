# =========================================================================
# 08_M1_eda_vif.R
# VIF para detectar multicolinealidad entre predictores (sobre ln(ingpc))
#   - Input:  05_pseudopanel_mensual.parquet, 06_top_correlaciones.csv
#   - Output: 08_vif_resultados.csv
#   - Deduplica top candidatas usando 06_pares_colineales.csv (|r| > 0.85)
# =========================================================================

rm(list = ls())
gc()

library(tidyverse)
library(arrow)
library(car)

RUTA_PP <- "03_modelo_cohortes_M1/outputs/05_pseudopanel_mensual.parquet"
RUTA_EDA <- "03_modelo_cohortes_M1/analisis_eda/"

dir.create(RUTA_EDA, showWarnings = FALSE, recursive = TRUE)

pp <- read_parquet(RUTA_PP)

metadatos <- c("id_cohorte", "periodo", "anio", "mes", "t",
               "n_hogares_muestra", "n_hogares_poblacion")
predictores <- setdiff(names(pp), c(metadatos, "ingpc"))

cat("Predictores:", length(predictores), "\n")
cat("Filas pseudopanel:", nrow(pp), "\n")

pp <- pp %>% mutate(ln_ingpc = log(pmax(ingpc, 1e-6)))

set.seed(123)
pp_sample <- pp %>% slice_sample(prop = 0.2)

vars_ok <- pp_sample %>%
  select(all_of(predictores)) %>%
  summarise(across(everything(), ~ var(.x, na.rm = TRUE))) %>%
  pivot_longer(everything(), names_to = "v", values_to = "var") %>%
  filter(var > 0) %>%
  pull(v)

cor_file <- paste0(RUTA_EDA, "06_top_correlaciones.csv")
pares_file <- paste0(RUTA_EDA, "06_pares_colineales.csv")

cors <- read_csv(cor_file, show_col_types = FALSE)
ranked <- cors %>%
  filter(variable %in% vars_ok) %>%
  arrange(desc(abs(cor_ln_ingpc)))

# Greedy dedup usando pares colineales
top_vars <- character()
if (file.exists(pares_file)) {
  pares <- read_csv(pares_file, show_col_types = FALSE)
  for (v in ranked$variable) {
    if (length(top_vars) >= 30) break
    conflict <- any(
      vapply(top_vars, function(s) {
        p <- pares %>% filter(
          (var1 == v & var2 == s) | (var1 == s & var2 == v)
        )
        nrow(p) > 0 && any(abs(p$correlacion) >= 0.85)
      }, logical(1))
    )
    if (!conflict) top_vars <- c(top_vars, v)
  }
  cat("Top deduplicado (pares colineales):", length(top_vars), "variables\n")
} else {
  top_vars <- ranked %>% slice_head(n = 30) %>% pull(variable)
  cat("Top 30 sin deduplicar (falta 06_pares_colineales.csv)\n")
}

if (length(top_vars) < 5) {
  top_vars <- ranked %>% slice_head(n = min(30, n())) %>% pull(variable)
}

formula <- as.formula(paste("ln_ingpc ~", paste(top_vars, collapse = " + ")))
modelo <- tryCatch(lm(formula, data = pp_sample), error = function(e) NULL)

if (is.null(modelo)) {
  for (n in c(20, 15, 10, 5)) {
    vars_test <- top_vars[seq_len(min(n, length(top_vars)))]
    m <- tryCatch(lm(as.formula(paste("ln_ingpc ~", paste(vars_test, collapse = " + "))),
                       data = pp_sample), error = function(e) NULL)
    if (!is.null(m)) { modelo <- m; top_vars <- vars_test; break }
  }
}

if (!is.null(modelo)) {
  coef_ok <- !is.na(coef(modelo))
  vars_estimadas <- setdiff(names(coef(modelo)[coef_ok]), "(Intercept)")
  cat("Variables estimadas:", length(vars_estimadas), "\n")

  if (length(vars_estimadas) > 1) {
    modelo2 <- lm(as.formula(paste("ln_ingpc ~", paste(vars_estimadas, collapse = " + "))),
                  data = pp_sample)
    vif_result <- car::vif(modelo2)

    vif_df <- data.frame(variable = names(vif_result), VIF = vif_result) %>%
      arrange(desc(VIF)) %>%
      mutate(alerta = ifelse(VIF > 10, "ALTO", ifelse(VIF > 5, "MODERADO", "BAJO")))

    write_csv(vif_df, paste0(RUTA_EDA, "08_vif_resultados.csv"))

    cat("\nVIF (top 20):\n")
    print(head(vif_df, 20), row.names = FALSE)

    vif_alto <- vif_df %>% filter(VIF > 10)
    cat("\nVariables con VIF > 10:", nrow(vif_alto), "\n")
    if (nrow(vif_alto) > 0) print(vif_alto, row.names = FALSE)
  }
} else {
  cat("No se pudo estimar VIF. Revise 06_pares_colineales.csv\n")
}

cat("\nExportado a:", RUTA_EDA, "08_vif_resultados.csv\n")
