# Expansion k-1 de variables categoricas nominales (nivel hogar)
# Salida: dummies 0/1; en pseudopanel -> proporcion ponderada por cohorte x mes

#' @return list(data = df, catalogo_dummies = tibble, dummy_names = character)
expandir_nominales_k1 <- function(df, vars_nominales = VARS_NOMINALES_M1) {
  catalogo <- list()
  dummy_names <- character()

  for (v in vars_nominales) {
    if (!v %in% names(df)) {
      warning("Nominal no encontrada en base: ", v)
      next
    }

    x <- df[[v]]
    lev <- sort(unique(na.omit(x)))
    if (length(lev) < 2) {
      warning("Nominal con <2 niveles, se omite expansion: ", v)
      next
    }

    ref <- lev[1]
    catalogo[[length(catalogo) + 1]] <- tibble(
      variable_origen = v,
      categoria = ref,
      es_referencia_k1 = TRUE,
      dummy_columna = NA_character_
    )

    for (l in lev[-1]) {
      lvl <- gsub("\\.", "_", as.character(l))
      col <- paste0(v, "_", lvl)
      df[[col]] <- as.numeric(!is.na(x) & x == l)
      dummy_names <- c(dummy_names, col)
      catalogo[[length(catalogo) + 1]] <- tibble(
        variable_origen = v,
        categoria = l,
        es_referencia_k1 = FALSE,
        dummy_columna = col
      )
    }

    df[[v]] <- NULL
  }

  list(
    data = df,
    catalogo_dummies = bind_rows(catalogo),
    dummy_names = dummy_names
  )
}
