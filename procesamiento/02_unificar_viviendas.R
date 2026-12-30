rm(list = ls())

library(tidyverse)
library(haven)
library(arrow)

# 1. Definir rutas (ya las tienes)
dir_bases <- c(
  "01_datos/enemdu2021/BDDenemdu_vivienda_2021_anual.sav",
  "01_datos/enemdu2022/BDDenemdu_vivienda_2022_anual.sav",
  "01_datos/enemdu2023/BDDenemdu_vivienda_2023_anual.sav",
  "01_datos/enemdu2024/BDDenemdu_vivienda_2024_anual.sav",
  "01_datos/enemdu2025/BDDenemdu_vivienda_2025_anual.sav"
)

# 2. Función de lectura y limpieza profunda
source("02_procesamiento/R/f_leer_y_limpiar.R")

# 3. Procesamiento y unión
# map_df aplica la función y hace el bind_rows automáticamente
bd_final <- dir_bases %>% 
  map_df(f_leer_y_limpiar)

# 4. Exportar a Parquet
write_parquet(bd_final, "02_procesamiento/outputs/02_enemdu_viviendas_2021_2025.parquet")

message("¡Proceso terminado! Archivo exportado exitosamente.")
