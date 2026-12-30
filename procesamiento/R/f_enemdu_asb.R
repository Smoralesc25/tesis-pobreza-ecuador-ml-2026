# Acceso a servicios basicos

library(dplyr)

f_enemdu_asb <- function(df){
  
  indicador <- df %>%
    mutate(
      across(c(vi12, vi08, vi13, vi09, vi10, vi10a, area), as.numeric),
      
      # ---- Condiciones basicas (sin agua) ----
      # Electricidad de empresa electrica
      elec = vi12 == 1,
      # Cocina con gas o electricidad
      cocina = vi08 %in% c(1, 3),
      # Recoleccion municipal de basura
      basura = vi13 == 2,
      # Saneamiento adecuado segun area
      saneamiento = (area == 1 & vi09 == 1) | (area == 2 & vi09 %in% c(1, 2)),
      
      # ---- Condicion de agua (basada en vi10 y vi10a) ----
      agua_adecuada = case_when(
        area == 1 ~ (vi10 == 1 & vi10a %in% c(1, 2)),
        area == 2 ~ (vi10 %in% c(1, 2, 3) & vi10a %in% c(1, 2)),
        TRUE ~ FALSE
      ),
      
      # ---- Conteo de servicios ----
      n_servicios = as.numeric(elec) + as.numeric(cocina) + as.numeric(basura) + as.numeric(saneamiento) + as.numeric(agua_adecuada)
    ) %>% distinct(id_hogar, periodo, elec, cocina, basura, saneamiento, agua_adecuada, n_servicios)

  return(indicador)
}
