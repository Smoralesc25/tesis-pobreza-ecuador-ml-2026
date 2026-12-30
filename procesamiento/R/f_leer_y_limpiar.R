library(tidyverse)
library(haven)
library(arrow)

f_leer_y_limpiar <- function(ruta) {
  message(paste("Leyendo:", ruta))
  
  # 1. Extraemos el año de la ruta (p.ej. "2021")
  anio_v <- str_extract(ruta, "\\d{4}")
  
  df <- read_sav(ruta) %>%
    rename_all(tolower) %>% 
    zap_labels() %>% 
    zap_formats() %>% 
    zap_widths() %>%
    # Convertir TODO a character para garantizar bind_rows entre años
    mutate(across(everything(), as.character))
  
  # 2. Construcción del periodo
  df <- df %>%
    mutate(
      mes = str_pad(mes, width = 2, side = "left", pad = "0"),
      periodo = paste0(anio_v, mes),
      ciudad = str_pad(ciudad, width = 6, side = "left", pad = "0"),
      anio_base = anio_v
    )

  return(df)
}