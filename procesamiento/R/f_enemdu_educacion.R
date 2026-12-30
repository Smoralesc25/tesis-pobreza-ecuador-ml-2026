# Indicadores educativos del hogar
# Alfabetismo, nivel de instruccion y tasa de ninis

library(dplyr)

f_enemdu_educacion <- function(df) {
  
  df %>%
    mutate(
      across(c(p03, p10a, p21, empleo), as.numeric),
      
      # ---- Alfabetismo ----
      # Proxy: persona con al menos educacion basica (p10a >= 4)
      alfabetizado = if_else(p10a >= 4 & p03 >= 15, 1, 0, missing = 0),
      
      # ---- Nivel de instruccion categorizado ----
      # 1 = Bajo (Ninguno, Alfabetizacion, Preescolar, Basica)
      # 2 = Medio (Media, Bachillerato)
      # 3 = Alto (Superior, Postgrado)
      niv_inst_num = case_when(
        p10a <= 4 ~ 1,
        p10a %in% 5:6 ~ 2,
        p10a >= 7 ~ 3,
        TRUE ~ NA_real_
      ),
      
      # ---- Ninis (15-24 que no estudian ni trabajan) ----
      # Proxy: no empleado y sin educacion superior activa
      es_nini = if_else(
        p03 >= 15 & p03 <= 24 & empleo != 1 & p10a <= 4,
        1, 0,
        missing = 0
      )
    ) %>%
    group_by(id_hogar, periodo) %>%
    summarise(
      # Tasa de alfabetismo entre adultos (15+)
      hogar_tasa_alfabetismo = mean(alfabetizado, na.rm = TRUE),
      
      # Nivel de instruccion predominante (moda) como numerico
      # Si empate, toma el mayor (max)
      hogar_nivel_predominante = as.numeric(
        names(which.max(table(niv_inst_num)))
      ),
      
      # Tasa de ninis entre jovenes 15-24 del hogar
      hogar_tasa_ninis = sum(es_nini, na.rm = TRUE) /
        max(1, sum(p03 >= 15 & p03 <= 24, na.rm = TRUE)),
      
      .groups = "drop"
    ) %>%
    # Limpiar valores problematicos
    mutate(
      across(where(is.numeric), ~if_else(is.nan(.x) | is.infinite(.x), 0, .x)),
      hogar_nivel_predominante = if_else(is.na(hogar_nivel_predominante), 1, hogar_nivel_predominante)
    )
}
