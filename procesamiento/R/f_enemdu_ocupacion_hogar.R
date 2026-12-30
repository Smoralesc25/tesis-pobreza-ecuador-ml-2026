# Desagregacion de ocupados por tipo de ocupacion
# Variables Var42-Var48 del script mapa de pobreza

library(dplyr)

f_enemdu_ocupacion_hogar <- function(df) {
  
  df %>%
    mutate(
      across(c(empleo, p42), as.numeric),
      
      # Clasificar cada ocupado segun p42
      es_empleado_gobierno = if_else(empleo == 1 & p42 == 1, 1, 0),
      es_empleado_privado  = if_else(empleo == 1 & p42 %in% 2:3, 1, 0),
      es_jornalero         = if_else(empleo == 1 & p42 == 4, 1, 0),
      es_patrono           = if_else(empleo == 1 & p42 == 5, 1, 0),
      es_cuenta_propia     = if_else(empleo == 1 & p42 == 6, 1, 0),
      es_trab_hogar_no_rem = if_else(empleo == 1 & p42 %in% 7:9, 1, 0),
      es_empleado_domestico = if_else(empleo == 1 & p42 == 10, 1, 0)
    ) %>%
    group_by(id_hogar, periodo) %>%
    summarise(
      hogar_ocup_gobierno     = sum(es_empleado_gobierno, na.rm = TRUE),   # Var42
      hogar_ocup_privado      = sum(es_empleado_privado, na.rm = TRUE),    # Var43
      hogar_ocup_jornalero    = sum(es_jornalero, na.rm = TRUE),           # Var44
      hogar_ocup_patrono      = sum(es_patrono, na.rm = TRUE),             # Var45
      hogar_ocup_cuenta_propia = sum(es_cuenta_propia, na.rm = TRUE),      # Var46
      hogar_ocup_hogar_no_rem = sum(es_trab_hogar_no_rem, na.rm = TRUE),   # Var47
      hogar_ocup_domestico    = sum(es_empleado_domestico, na.rm = TRUE),  # Var48
      .groups = "drop"
    )
}
