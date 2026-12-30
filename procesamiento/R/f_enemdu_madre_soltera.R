# Indicador de hogares con jefa mujer sin conyuge y con hijos
# (madre soltera / jefatura femenina sin pareja)
#
# Clasifica un hogar como "madre soltera" si:
#   1. El jefe del hogar (p04 == 1) es mujer (p02 == 2)
#   2. NO existe un conyuge/pareja en el hogar (nadie con p04 == 2)
#   3. SI existe al menos un hijo (p04 %in% 3:4)
#
# Adicionalmente cuenta el total de hijos e hijastros en el hogar

library(dplyr)

f_enemdu_madre_soltera <- function(df_personas) {
  
  df_personas %>%
    mutate(
      p04 = as.numeric(p04),
      p02 = as.numeric(p02)
    ) %>%
    group_by(id_hogar, periodo) %>%
    summarise(
      jefe_mujer          = any(p04 == 1 & p02 == 2, na.rm = TRUE),
      tiene_conyugue      = any(p04 == 2, na.rm = TRUE),
      tiene_hijos         = any(p04 %in% 3:4, na.rm = TRUE),
      total_hijos_hogar   = sum(p04 %in% 3:4, na.rm = TRUE),
      .groups = "drop"
    ) %>%
    mutate(
      madre_soltera       = if_else(jefe_mujer & !tiene_conyugue & tiene_hijos, 1L, 0L),
      madre_soltera_hijos = if_else(madre_soltera == 1, total_hijos_hogar, 0L)
    ) %>%
    select(id_hogar, periodo, madre_soltera, madre_soltera_hijos, total_hijos_hogar)
}
