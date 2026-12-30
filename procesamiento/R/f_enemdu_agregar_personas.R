# FUSION OPTIMIZADA: Agregacion completa de personas a nivel hogar
# Reemplaza 5 funciones independientes por UNA SOLA PASADA:
#   - f_enemdu_agregados_hogar.R
#   - f_enemdu_ingresos_pobreza.R
#   - f_enemdu_educacion.R
#   - f_enemdu_laboral.R
#   - f_enemdu_ocupacion_hogar.R
#
# Estrategia: un solo group_by + summarise en lugar de 5
# Reduccion de 5 pasadas completas sobre el df a solo 1

library(dplyr)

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

f_enemdu_agregar_personas <- function(df) {
  
  df %>%
    mutate(
      across(c(p03, p10a, p10b, p21, p36, p42, p45, p47a, p61b1, 
               condact, empleo, ingpc, pobreza, epobreza), as.numeric),
      
      # --- Variables derivadas (una vez, usadas en el summarise) ---
      
      escolaridad          = f_escolaridad(p10a, p10b),
      es_profesional       = if_else(p10a >= 8, 1, 0),
      alfabetizado         = if_else(p10a >= 4 & p03 >= 15, 1, 0, missing = 0),
      
      # Nivel instruccion categorizado (1=bajo, 2=medio, 3=alto)
      niv_inst_num = case_when(
        p10a <= 4 ~ 1,
        p10a %in% 5:6 ~ 2,
        p10a >= 7 ~ 3,
        TRUE ~ NA_real_
      ),
      
      # Nini (15-24, no estudia ni trabaja)
      es_nini = if_else(
        p03 >= 15 & p03 <= 24 & empleo != 1 & p10a <= 4, 1, 0, missing = 0
      ),
      
      # PEA
      pea = if_else(condact %in% 1:3, 1, 0),
      
      # Desempleado
      desocupado = if_else(condact %in% 2:3, 1, 0),
      
      # Subocupado
      subocupado = if_else(condact == 1 & p45 < 40 & p47a == 1, 1, 0, missing = 0),
      
      # Informalidad INEC (tradicional)
      informal_inec = if_else(condact == 1 & p61b1 == 5, 1, 0),
      
      # Informalidad OIT (ampliada)
      informal_oit = if_else(
        condact == 1 & (p61b1 == 5 | p42 %in% c(6, 7, 8, 9, 10)), 1, 0
      ),
      
      # Tipo de ocupacion (para desagregacion)
      es_empleado_gobierno  = if_else(empleo == 1 & p42 == 1, 1, 0),
      es_empleado_privado   = if_else(empleo == 1 & p42 %in% 2:3, 1, 0),
      es_jornalero          = if_else(empleo == 1 & p42 == 4, 1, 0),
      es_patrono            = if_else(empleo == 1 & p42 == 5, 1, 0),
      es_cuenta_propia      = if_else(empleo == 1 & p42 == 6, 1, 0),
      es_trab_hogar_no_rem  = if_else(empleo == 1 & p42 %in% 7:9, 1, 0),
      es_empleado_domestico = if_else(empleo == 1 & p42 == 10, 1, 0)
      
    ) %>%
    group_by(id_hogar, periodo) %>%
    summarise(
      
      # ================================
      # BLOQUE: AGREGADOS DEL HOGAR
      # ================================
      hogar_num_miembros        = n(),
      hogar_num_infantes        = sum(p03 < 5, na.rm = TRUE),
      hogar_num_ninos           = sum(p03 >= 5 & p03 < 12, na.rm = TRUE),
      hogar_num_adolescentes    = sum(p03 >= 12 & p03 < 19, na.rm = TRUE),
      hogar_num_adultos_mayores = sum(p03 > 64, na.rm = TRUE),
      tasa_dependencia_ratio    = sum(p03 < 15 | p03 > 64, na.rm = TRUE) / n(),
      
      hogar_escolaridad_prom          = mean(escolaridad, na.rm = TRUE),
      hogar_escolaridad_prom_ocupados = mean(escolaridad[empleo == 1], na.rm = TRUE),
      hogar_max_escolaridad           = max(escolaridad, na.rm = TRUE),
      hogar_tiene_profesional         = max(es_profesional, na.rm = TRUE),
      
      hogar_total_ocupados      = sum(empleo == 1, na.rm = TRUE),
      prop_miembros_ocupados    = sum(empleo == 1, na.rm = TRUE) / n(),
      hogar_diversidad_laboral  = n_distinct(p42[empleo == 1], na.rm = TRUE),
      
      hogar_num_con_seguridad   = sum(p61b1 %in% 1:4, na.rm = TRUE),
      prop_formalidad_hogar     = if_else(
        sum(empleo == 1, na.rm = TRUE) > 0,
        sum(p61b1 %in% 1:4 & empleo == 1, na.rm = TRUE) / sum(empleo == 1, na.rm = TRUE),
        0
      ),
      
      # Condicion de actividad (p36)
      hogar_num_rentistas       = sum(p36 == 1, na.rm = TRUE),
      hogar_num_jubilados       = sum(p36 == 2, na.rm = TRUE),
      hogar_num_estudiantes     = sum(p36 == 3, na.rm = TRUE),
      hogar_num_amas_casa       = sum(p36 == 4, na.rm = TRUE),
      hogar_num_discapacidad    = sum(p36 == 5, na.rm = TRUE),
      hogar_num_otra_actividad  = sum(p36 == 6, na.rm = TRUE),
      
      # ================================
      # BLOQUE: INGRESOS Y POBREZA
      # ================================
      ingpc            = first(na.omit(ingpc)),
      fexp             = first(na.omit(fexp)),
      pobreza_linea    = first(na.omit(pobreza)),
      pobreza_extrema  = first(na.omit(epobreza)),
      
      # ================================
      # BLOQUE: EDUCACION
      # ================================
      hogar_tasa_alfabetismo    = mean(alfabetizado, na.rm = TRUE),
      hogar_nivel_predominante  = as.numeric(
        names(which.max(table(niv_inst_num)))
      ),
      hogar_tasa_ninis = sum(es_nini, na.rm = TRUE) /
        max(1, sum(p03 >= 15 & p03 <= 24, na.rm = TRUE)),
      
      # ================================
      # BLOQUE: LABORAL
      # ================================
      hogar_tasa_desempleo = if_else(
        sum(pea, na.rm = TRUE) > 0,
        sum(desocupado, na.rm = TRUE) / sum(pea, na.rm = TRUE),
        0
      ),
      hogar_tasa_informalidad = if_else(
        sum(condact == 1, na.rm = TRUE) > 0,
        sum(informal_inec, na.rm = TRUE) / sum(condact == 1, na.rm = TRUE),
        0
      ),
      hogar_tasa_informalidad_oit = if_else(
        sum(condact == 1, na.rm = TRUE) > 0,
        sum(informal_oit, na.rm = TRUE) / sum(condact == 1, na.rm = TRUE),
        0
      ),
      hogar_tasa_subocupacion = if_else(
        sum(condact == 1, na.rm = TRUE) > 0,
        sum(subocupado, na.rm = TRUE) / sum(condact == 1, na.rm = TRUE),
        0
      ),
      
      # ================================
      # BLOQUE: OCUPACION POR TIPO
      # ================================
      hogar_ocup_gobierno      = sum(es_empleado_gobierno, na.rm = TRUE),
      hogar_ocup_privado       = sum(es_empleado_privado, na.rm = TRUE),
      hogar_ocup_jornalero     = sum(es_jornalero, na.rm = TRUE),
      hogar_ocup_patrono       = sum(es_patrono, na.rm = TRUE),
      hogar_ocup_cuenta_propia = sum(es_cuenta_propia, na.rm = TRUE),
      hogar_ocup_hogar_no_rem  = sum(es_trab_hogar_no_rem, na.rm = TRUE),
      hogar_ocup_domestico     = sum(es_empleado_domestico, na.rm = TRUE),
      
      .groups = "drop"
    ) %>%
    # Limpiar valores problematicos
    mutate(across(where(is.numeric), ~if_else(is.nan(.x) | is.infinite(.x), 0, .x))) %>%
    mutate(
      periodo = as.character(periodo),
      id_hogar = as.character(id_hogar),
      ingpc           = if_else(is.na(ingpc), 0, ingpc),
      pobreza_linea   = if_else(is.na(pobreza_linea), 0, pobreza_linea),
      pobreza_extrema = if_else(is.na(pobreza_extrema), 0, pobreza_extrema),
      hogar_nivel_predominante = if_else(is.na(hogar_nivel_predominante), 1, hogar_nivel_predominante)
    )
}
