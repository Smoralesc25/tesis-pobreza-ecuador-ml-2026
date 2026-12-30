# Variables originales seleccionadas de vivienda
# Complemento a las variables derivadas (ASB, deficit habitacional)

library(dplyr)

f_enemdu_vivienda_original <- function(df) {
  
  df %>%
    mutate(
      across(c(area, prov, vi01, vi02, vi06, vi07, vi07b, vi14, vi101, vi102, vi11,
               vi03b, vi04b, vi05b), as.numeric),
      
      cod_provincia    = substr(as.character(id_vivienda), 1, 2),

      # Region reconstruida desde provincia en lugar de rgnl (que tiene 80% NAs en el parquet)
      # Sierra: 01-07, 11, 17-18; Costa: 08-10, 12-13, 23-24; Amazonia: 14-16, 19, 21-22; Galapagos: 20
      cod_region = case_when(
        cod_provincia %in% c("01","02","03","04","05","06","07","11","17","18") ~ 1,
        cod_provincia %in% c("08","09","10","12","13","23","24") ~ 2,
        cod_provincia %in% c("14","15","16","19","21","22") ~ 3,
        cod_provincia == "20" ~ 4,
        TRUE ~ NA_real_
      ),
      
      area_urbano      = if_else(area == 1, 1, 0),

      tipo_via         = vi01,
      tipo_vivienda    = vi02,
      num_cuartos      = vi06,
      num_dormitorios  = vi07,
      cocina_exclusiva = if_else(vi07b == 1, 1, 0),
      tenencia_vivienda = case_when(
        vi14 %in% 1:2 ~ 4,      # Propia (con o sin deuda)
        vi14 == 3     ~ 2,      # Arrendada
        vi14 == 4     ~ 1,      # Cedida
        vi14 >= 5     ~ vi14,   # Otros
        TRUE ~ vi14
      ),
      
      procedencia_agua = case_when(
        vi101 == 1 ~ 2,         # Red publica dentro
        vi101 == 2 ~ 1,         # Red publica fuera
        TRUE ~ 0
      ),
      
      servicio_higienico = vi11,

      # Estado de materiales (1=bueno, 2=regular, 3=malo)
      estado_techo  = vi03b,
      estado_piso   = vi04b,
      estado_pared  = vi05b
    ) %>%
    select(id_hogar, periodo,
           cod_provincia, cod_region, area_urbano,
           tipo_via, tipo_vivienda,
           num_cuartos, num_dormitorios, cocina_exclusiva,
           tenencia_vivienda, procedencia_agua, servicio_higienico,
           estado_techo, estado_piso, estado_pared)
}

