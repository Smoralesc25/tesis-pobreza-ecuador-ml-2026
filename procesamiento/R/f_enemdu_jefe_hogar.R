f_enemdu_jefe_hogar <- function(df) {
  
  # Funcion auxiliar: calculo de anos de escolaridad (armonizado)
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
    filter(p04 == 1) %>%
    mutate(
      across(c(p02, p03, p06, p10a, p10b, p15, p42, p61b1, empleo, condact), as.numeric),
      
      escolaridad = f_escolaridad(p10a, p10b),
      
      jefe_edad            = p03,
      jefe_sexo            = if_else(p02 == 1, 1, 0),
      jefe_etnia           = p15,
      jefe_escolaridad     = escolaridad,
      jefe_condact         = condact,
      jefe_experiencia_pot = pmax(0, jefe_edad - escolaridad - 6),

      # Estado civil del jefe (p06: 1=casado, 2=separado, 3=divorciado,
      # 4=viudo, 5=union libre, 6=soltero)
      jefe_estado_civil = p06,

      # Categoria ocupacional del jefe (recodificada segun mapa pobreza)
      # 1=empleado gobierno, 2=empleado privado, 3=patrono,
      # 4=cuenta propia, 5=jornalero, 6=trabajador hogar no remun,
      # 7=empleado domestico, 8=no ocupado
      jefe_categoria_ocup = case_when(
        empleo != 1 ~ 8,
        p42 == 1   ~ 1,   # empleado gobierno
        p42 %in% 2:3 ~ 2, # empleado privado
        p42 == 4   ~ 5,   # jornalero
        p42 == 5   ~ 3,   # patrono
        p42 == 6   ~ 4,   # cuenta propia
        p42 %in% 7:9 ~ 6, # trabajador hogar no remunerado
        p42 == 10  ~ 7,   # empleado domestico
        TRUE ~ 8
      )
    ) %>%
    select(id_hogar, periodo,
           jefe_edad, jefe_sexo, jefe_etnia, jefe_escolaridad,
           jefe_condact, jefe_experiencia_pot,
           jefe_estado_civil, jefe_categoria_ocup) %>%
    distinct()
}
