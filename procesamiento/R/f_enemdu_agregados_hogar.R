f_enemdu_agregados_hogar <- function(df) {
  
  # Funcion auxiliar: anos de escolaridad (armonizado)
  f_escolaridad <- function(p10a, p10b) {
    case_when(
      p10a == 1 ~ 0,
      p10a == 2 & p10b == 0 ~ 0,
      p10a == 2 & (p10b >= 1 & p10b <= 9) ~ p10b + 1,
      p10a == 3 ~ 1,
      p10a == 4 ~ 1 + p10b,
      p10a == 5 ~ p10b,
      p10a == 6 ~ 7 + p10b,
      p10a == 7 ~ 10 + p10b,
      p10a %in% c(8, 9) ~ 13 + p10b,
      p10a == 10 ~ 18 + p10b,
      TRUE ~ 0
    )
  }
  
  df %>%
    mutate(
      across(c(p03, p10a, p10b, p36, p42, p61b1, empleo), as.numeric),
      
      escolaridad     = f_escolaridad(p10a, p10b),
      es_profesional  = if_else(p10a >= 8, 1, 0),
      es_edad_trabajar = if_else(p03 >= 15 & p03 <= 64, 1, 0)
    ) %>%
    group_by(id_hogar, periodo) %>%
    summarise(
      # Composicion del hogar
      hogar_num_miembros        = n(),
      hogar_num_infantes        = sum(p03 < 5, na.rm = TRUE),
      hogar_num_ninos           = sum(p03 >= 5 & p03 < 12, na.rm = TRUE),      # Var23
      hogar_num_adolescentes    = sum(p03 >= 12 & p03 < 19, na.rm = TRUE),     # Var24
      hogar_num_adultos_mayores = sum(p03 > 64, na.rm = TRUE),
      tasa_dependencia_ratio    = sum(p03 < 15 | p03 > 64, na.rm = TRUE) / n(),
      
      # Educacion y capital humano
      hogar_escolaridad_prom    = mean(escolaridad, na.rm = TRUE),
      hogar_max_escolaridad     = max(escolaridad, na.rm = TRUE),
      hogar_tiene_profesional   = max(es_profesional, na.rm = TRUE),
      
      # Mercado laboral
      hogar_total_ocupados      = sum(empleo == 1, na.rm = TRUE),
      prop_miembros_ocupados    = sum(empleo == 1, na.rm = TRUE) / n(),
      hogar_diversidad_laboral  = n_distinct(p42[empleo == 1], na.rm = TRUE),
      
      # Escolaridad promedio de los ocupados (Var54)
      hogar_escolaridad_prom_ocupados = mean(escolaridad[empleo == 1], na.rm = TRUE),

      # Seguridad social (proxy de formalidad)
      hogar_num_con_seguridad   = sum(p61b1 %in% 1:4, na.rm = TRUE),
      prop_formalidad_hogar     = if_else(
        sum(empleo == 1, na.rm = TRUE) > 0,
        sum(p61b1 %in% 1:4 & empleo == 1, na.rm = TRUE) / sum(empleo == 1, na.rm = TRUE),
        0
      ),
      
      # Condicion de actividad desagregada (p36)
      hogar_num_rentistas       = sum(p36 == 1, na.rm = TRUE),       # Var49
      hogar_num_jubilados       = sum(p36 == 2, na.rm = TRUE),       # Var50
      hogar_num_estudiantes     = sum(p36 == 3, na.rm = TRUE),       # Var51
      hogar_num_amas_casa       = sum(p36 == 4, na.rm = TRUE),       # Var52
      hogar_num_discapacidad    = sum(p36 == 5, na.rm = TRUE),       # Var53
      hogar_num_otra_actividad  = sum(p36 == 6, na.rm = TRUE),
      
      .groups = "drop"
    ) %>%
    # Limpiar valores problematicos por divisiones entre 0
    mutate(across(where(is.numeric), ~if_else(is.nan(.x) | is.infinite(.x), 0, .x)))
}

