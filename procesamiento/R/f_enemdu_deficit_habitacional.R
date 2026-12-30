library(dplyr)

f_enemdu_deficit_habitacional <- function(df) {
    df %>%
    mutate(
      across(c(vi03a, vi03b, vi04a, vi04b, vi05a, vi05b), as.numeric),
      
      # Materiales de la vivienda (1 = bueno, 2 = regular, 3 = deficiente)
      techo = case_when(
        is.na(vi03a) | is.na(vi03b) ~ NA_real_,
        (vi03a == 1 & vi03b %in% 1:2) | (vi03b == 1 & vi03a %in% 2:4) ~ 1,
        (vi03a == 1 & vi03b == 3) | (vi03b == 2 & vi03a %in% 2:4) ~ 2,
        (vi03b == 3 & vi03a %in% 2:4) | vi03a %in% 5:6 ~ 3,
        TRUE ~ 0
      ),
      pared = case_when(
        is.na(vi05a) | is.na(vi05b) ~ NA_real_,
        (vi05a == 1 & vi05b %in% 1:2) | (vi05a == 2 & vi05b == 1) ~ 1,
        (vi05a == 1 & vi05b == 3) | (vi05a == 2 & vi05b == 2) |
          (vi05a %in% 3:5 & vi05b %in% 1:2) ~ 2,
        (vi05b == 3 & vi05a %in% 2:5) | vi05a %in% 6:7 ~ 3,
        TRUE ~ 0
      ),
      piso = case_when(
        is.na(vi04a) | is.na(vi04b) ~ NA_real_,
        (vi04a <= 3 & vi04b %in% 1:2) | (vi04b == 1 & vi04a %in% 4:5) ~ 1,
        (vi04a <= 3 & vi04b == 3) | (vi04b == 2 & vi04a %in% 4:5) |
          (vi04a == 6 & vi04b == 1) ~ 2,
        (vi04b == 3 & vi04a %in% 4:6) | (vi04a == 6 & vi04b == 2) |
          vi04a %in% 7:8 ~ 3,
        TRUE ~ 0
      ),
      
            # Clasificación de déficit habitacional según matriz oficial INEC
      # Comisión Interinstitucional del Déficit Habitacional (2011)
      # A=1(aceptable), B=2(recuperable/cualitativo), C=3(irrecuperable/cuantitativo)
      # - Sin déficit: TODOS los componentes son A (1)
      # - Cualitativo: algún componente es B (2), ninguno es C (3)
      # - Cuantitativo: algún componente es C (3)
      def_hab = case_when(
        is.na(techo) | is.na(pared) | is.na(piso) ~ NA_real_,
        techo == 1 & pared == 1 & piso == 1 ~ 1,        # Sin déficit (todo A)
        techo == 3 | pared == 3 | piso == 3 ~ 3,        # Cuantitativo (algún C)
        TRUE ~ 2                                          # Cualitativo (algún B, ningún C)
      ),
      
      # Indicadores derivados
      deficit_total = case_when(
        is.na(def_hab) ~ NA_real_,
        def_hab %in% 2:3 ~ 1,
        TRUE ~ 0
      ),
      deficit_cualitativo = if_else(!is.na(def_hab) & def_hab == 2, 1, 0),
      deficit_cuantitativo = if_else(!is.na(def_hab) & def_hab == 3, 1, 0)
    ) %>%
    # Seleccionar solo id_hogar, periodo y las nuevas variables
    select(id_hogar, periodo, techo, pared, piso, def_hab, deficit_total, deficit_cualitativo, deficit_cuantitativo)
}