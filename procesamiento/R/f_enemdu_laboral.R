# Indicadores laborales del hogar
# Desempleo, informalidad y subocupacion a nivel de hogar

library(dplyr)

f_enemdu_laboral <- function(df) {
  
  df %>%
    mutate(
      across(c(condact, p45, p47a, p61b1, p03, p42, empleo), as.numeric),
      
      # Poblacion Economicamente Activa (PEA)
      pea = if_else(condact %in% 1:3, 1, 0),
      
      # Desempleado: condact 2 (cesante) o 3 (busca por primera vez)
      desocupado = if_else(condact %in% 2:3, 1, 0),
      
      # Informalidad METODO INEC (proxy tradicional: sin seguridad social)
      # Mantenemos para consistencia interna del panel ENEMDU
      informal_inec = if_else(condact == 1 & p61b1 == 5, 1, 0),
      
      # Informalidad METODO OIT (criterio ampliado)
      # Incluye: sin seguridad social + cuenta propia + trabajo hogar no remun + empleo domestico
      # Define al empleo informal según resolución OIT (CIET 17 y 19)
      informal_oit = if_else(
        condact == 1 & (
          p61b1 == 5 |                                                    # sin seguridad social
          p42 %in% c(6, 7, 8, 9, 10)                                       # cuenta propia, hogar no remun, domestico
        ), 1, 0
      ),
      
      # Subocupado: trabaja < 40h y desea trabajar mas horas
      subocupado = if_else(
        condact == 1 & p45 < 40 & p47a == 1,
        1, 0,
        missing = 0
      )
    ) %>%
    group_by(id_hogar, periodo) %>%
    summarise(
      # Tasa de desempleo en el hogar (desocupados / PEA)
      hogar_tasa_desempleo = if_else(
        sum(pea, na.rm = TRUE) > 0,
        sum(desocupado, na.rm = TRUE) / sum(pea, na.rm = TRUE),
        0
      ),
      
      # Tasa de informalidad INEC (proxy tradicional seguridad social)
      hogar_tasa_informalidad = if_else(
        sum(condact == 1, na.rm = TRUE) > 0,
        sum(informal_inec, na.rm = TRUE) / sum(condact == 1, na.rm = TRUE),
        0
      ),
      
      # Tasa de informalidad OIT (criterio ampliado internacional)
      hogar_tasa_informalidad_oit = if_else(
        sum(condact == 1, na.rm = TRUE) > 0,
        sum(informal_oit, na.rm = TRUE) / sum(condact == 1, na.rm = TRUE),
        0
      ),
      
      # Tasa de subocupacion entre ocupados
      hogar_tasa_subocupacion = if_else(
        sum(condact == 1, na.rm = TRUE) > 0,
        sum(subocupado, na.rm = TRUE) / sum(condact == 1, na.rm = TRUE),
        0
      ),
      
      .groups = "drop"
    ) %>%
    # Limpiar valores problematicos
    mutate(across(where(is.numeric), ~if_else(is.nan(.x) | is.infinite(.x), 0, .x)))
}
