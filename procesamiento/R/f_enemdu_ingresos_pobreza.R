# Ingresos y pobreza del hogar
# Extrae ingreso per capita, linea de pobreza y clasificaciones
# desde el parquet de personas (variables repetidas por miembro)

library(dplyr)

f_enemdu_ingresos_pobreza <- function(df) {
  
  df %>%
    mutate(across(c(ingpc, pobreza, epobreza), as.numeric)) %>%
    group_by(id_hogar, periodo) %>%
    summarise(
      ingpc            = first(na.omit(ingpc)),
      pobreza_linea    = first(na.omit(pobreza)),
      pobreza_extrema  = first(na.omit(epobreza)),
      .groups = "drop"
    ) %>%
    # Reemplazar NAs (hogares sin informacion de ingresos)
    mutate(
      ingpc           = if_else(is.na(ingpc), 0, ingpc),
      pobreza_linea   = if_else(is.na(pobreza_linea), 0, pobreza_linea),
      pobreza_extrema = if_else(is.na(pobreza_extrema), 0, pobreza_extrema)
    )
}
