# Lee microdatos CPV desde 01_datos/cpv/ o 01_datos/cpv2022/
# Retorna lista(hogar, persona, vivienda) o NULL si faltan archivos.

f_cpv_leer_bases <- function(ruta_dir = NULL) {
  candidatos <- c(
    ruta_dir,
    "01_datos/cpv2022/2.3 BDD_CPV_2022_MANLOC_SPSS",
    "01_datos/cpv2022",
    "01_datos/cpv"
  )
  candidatos <- unique(na.omit(candidatos))

  ruta_ok <- NULL
  for (d in candidatos) {
    if (!is.null(d) && dir.exists(d)) {
      ruta_ok <- d
      break
    }
  }
  if (is.null(ruta_ok)) {
    message("No se encontro carpeta CPV en: ", paste(candidatos, collapse = ", "))
    return(NULL)
  }

  buscar <- function(patrones) {
    all_files <- list.files(ruta_ok, recursive = TRUE, full.names = TRUE, ignore.case = TRUE)
    for (p in patrones) {
      hits <- grep(p, all_files, value = TRUE, ignore.case = TRUE)
      if (length(hits) > 0) return(hits[1])
    }
    NULL
  }

  f_hogar <- buscar(c("hogar.*manloc.*\\.sav$", "hogar.*2022.*\\.(rds|sav|dta|parquet)$", "CPV.*Hogar"))
  f_pers  <- buscar(c("poblacion.*manloc.*\\.sav$", "persona.*2022.*\\.(rds|sav|dta|parquet)$", "CPV.*Poblacion", "CPV.*Persona"))
  f_viv   <- buscar(c("vivienda.*manloc.*\\.sav$", "vivienda.*2022.*\\.(rds|sav|dta|parquet)$", "CPV.*Vivienda"))

  if (is.null(f_hogar) || is.null(f_pers) || is.null(f_viv)) {
    message("Faltan archivos CPV en ", ruta_ok, ". Encontrado:")
    message("  hogar: ", f_hogar %||% "NO")
    message("  persona: ", f_pers %||% "NO")
    message("  vivienda: ", f_viv %||% "NO")
    return(NULL)
  }

  leer <- function(path) {
    ext <- tolower(tools::file_ext(path))
    switch(
      ext,
      rds = readRDS(path),
      sav = { if (!requireNamespace("haven", quietly = TRUE)) stop("Instale haven"); haven::read_sav(path) },
      dta = { if (!requireNamespace("haven", quietly = TRUE)) stop("Instale haven"); haven::read_dta(path) },
      parquet = arrow::read_parquet(path),
      stop("Formato no soportado: ", path)
    )
  }

  cat("Leyendo CPV desde:", ruta_ok, "\n")
  cat("  hogar:   ", f_hogar, "\n")
  cat("  persona: ", f_pers, "\n")
  cat("  vivienda:", f_viv, "\n")

  list(
    hogar = tibble::as_tibble(leer(f_hogar)),
    persona = tibble::as_tibble(leer(f_pers)),
    vivienda = tibble::as_tibble(leer(f_viv)),
    rutas = c(hogar = f_hogar, persona = f_pers, vivienda = f_viv),
    ruta_dir = ruta_ok
  )
}

`%||%` <- function(x, y) if (is.null(x)) y else x
