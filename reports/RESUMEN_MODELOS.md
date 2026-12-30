# Resumen de modelos — M1 (cohortes) y M2 (hogares)

**Actualizado:** 2026-12-29 20:57

Ambos modelos se entrenan **siempre sobre el logaritmo del ingreso per cápita**
(`ln_ingpc`), para controlar la asimetría de la distribución del ingreso, y se
evalúan fuera de muestra en el año **2025** (validación temporal, nunca
aleatoria). Las métricas se reportan en **tres escalas**:

- **log**: sobre `ln(ingpc)` — la escala en la que se entrena el modelo.
- **usd**: sobre el ingreso real en **USD/mes per cápita**, con la
  retransformación ingenua `exp(pred)`.
- **usd_smearing**: igual que "usd" pero corrigiendo el sesgo de
  retransformación con el **factor de Duan (1983)**, estimado con residuos de
  validación 2024 (por Jensen, `exp(pred_log)` subestima la media del ingreso).

Factores de Duan — M1: XGBoost = 1.0421, Random Forest = 1.0486. M2: Random Forest = 1.2112, XGBoost = 1.1967.

Todas las métricas son ponderadas (M1: `n_hogares_muestra`; M2: `fexp`).

---

## Ficha comparativa

| | M1 — Cohortes | M2 — Hogares |
|---|---|---|
| Unidad de análisis | cohorte × año (pseudopanel Deaton) | hogar |
| Datos | ENEMDU 2021-2025 agregada a cohortes | ENEMDU 2021-2025 → scoring CPV 2022 |
| Target | ln(ingpc) promedio de cohorte | ln(ingpc) del hogar |
| Ponderación | n_hogares_muestra | fexp |
| Splits | train 2021-23 · val 2024 · test 2025 | train 2021-24 (n=416,516) · test 2025 (n=103,771) |
| Nº predictoras | 40 | 58 |
| Algoritmos comparados | Random Forest, XGBoost | Random Forest, XGBoost |
| **Modelo elegido** | **XGBoost** | **XGBoost** |
| Criterio de selección | menor RMSE en test sobre ingreso real (USD/mes pc, retransformación con factor de Duan) | menor RMSE en test sobre ingreso real (USD/mes pc, retransformación con factor de Duan) |

---

## M1 — Métricas en test 2025

| modelo | rmse_log | mae_log | r2_log | rmse_usd | mae_usd | r2_usd | rmse_usd_smearing | mae_usd_smearing | r2_usd_smearing | n_test |
|---|---|---|---|---|---|---|---|---|---|---|
| XGBoost | 0.1668 | 0.1212 | 0.7396 | 53.0513 | 35.0010 | 0.7428 | 50.3750 | 32.6443 | 0.7681 | 798 |
| Random Forest | 0.1652 | 0.1189 | 0.7447 | 58.1375 | 35.5851 | 0.6911 | 53.7690 | 32.7139 | 0.7357 | 798 |

## M2 — Métricas en test 2025

| modelo | rmse_log | mae_log | r2_log | rmse_usd | mae_usd | r2_usd | rmse_usd_smearing | mae_usd_smearing | r2_usd_smearing | n_test |
|---|---|---|---|---|---|---|---|---|---|---|
| XGBoost | 0.4908 | 0.3560 | 0.6832 | 243.0517 | 98.0503 | 0.5236 | 235.3923 | 102.6246 | 0.5531 | 103771 |
| Random Forest | 0.5138 | 0.3727 | 0.6527 | 259.2475 | 102.9180 | 0.4580 | 248.0302 | 103.8801 | 0.5039 | 103771 |

## M2 — Pobreza en test 2025 (modelo fijado: XGBoost)

| retransformacion | linea_pobreza_usd_mes_pc | tasa_pobreza_observada | tasa_pobreza_predicha | brecha_pp |
|---|---|---|---|---|
| naive | 91.6667 | 0.1685 | 0.1888 | 2.0296 |
| smearing | 91.6667 | 0.1685 | 0.1196 | -4.8919 |

La línea de pobreza está calibrada para reproducir la tasa observada de la
ENEMDU en test (clasificación `ingpc < línea`, ponderada con `fexp`). Se
reportan dos retransformaciones: `naive` (exp de la predicción) y `smearing`
(exp × factor de Duan). Duan corrige la *media* del ingreso, pero como la
predicción comprime la distribución (regresión a la media), elevar todos los
ingresos tiende a subestimar la tasa de pobreza; por eso conviene reportar
ambas y discutirlo en la tesis.

### Clasificación de pobreza a nivel hogar (ponderada por fexp)

| retransformacion | accuracy | precision | recall | f1 | tasa_obs | tasa_pred |
|---|---|---|---|---|---|---|
| naive | 0.8732 | 0.6102 | 0.6842 | 0.6451 | 0.1684 | 0.1888 |
| smearing | 0.8786 | 0.6965 | 0.4947 | 0.5785 | 0.1684 | 0.1196 |
| smearing_recalibrado | 0.8732 | 0.6097 | 0.6866 | 0.6459 | 0.1684 | 0.1896 |

La tasa agregada puede coincidir aunque se clasifiquen mal hogares
individuales; precisión y recall miden la calidad de la focalización.

---

## M1 — Robustez del pseudopanel

### Validación rolling-origin (entrenar hasta T-1, predecir T)

| anio_test | modelo | anios_train | n_train | n_test | rmse_log | r2_log | rmse_usd | r2_usd |
|---|---|---|---|---|---|---|---|---|
| 2023 | random_forest | 2022-2022 | 793 | 785 | 0.1546 | 0.8060 | 60.9092 | 0.6800 |
| 2024 | random_forest | 2022-2023 | 1578 | 801 | 0.1512 | 0.8104 | 52.6904 | 0.7551 |
| 2024 | xgboost | 2022-2023 | 1578 | 801 | 0.1701 | 0.7601 | 54.1058 | 0.7418 |
| 2025 | random_forest | 2022-2024 | 2379 | 798 | 0.1570 | 0.7694 | 54.5276 | 0.7282 |
| 2025 | xgboost | 2022-2024 | 2379 | 798 | 0.1668 | 0.7396 | 53.0513 | 0.7428 |

Si el desempeño es estable en varios años de test, el resultado no depende de
un solo corte temporal — evidencia de que el pseudopanel ENEMDU generaliza.

### Diagnóstico de celdas cohorte × año

| anio | n_celdas | hogares_mediana | hogares_p25 | hogares_p75 | hogares_min | pct_celdas_30_o_mas |
|---|---|---|---|---|---|---|
| 2021 | 808 | 61.0 | 24 | 146.2 | 1 | 71.5 |
| 2022 | 811 | 65.0 | 26 | 145.5 | 1 | 71.8 |
| 2023 | 800 | 66.0 | 27 | 147.0 | 1 | 73.4 |
| 2024 | 808 | 67.5 | 27 | 150.2 | 1 | 72.8 |
| 2025 | 806 | 66.5 | 28 | 144.8 | 1 | 73.7 |

La agregación anual controla el error de muestreo de las medias de cohorte
(Deaton 1985): la gran mayoría de celdas supera los 30 hogares.

---

## Archivos generados

| Archivo | Contenido | Formato |
|---|---|---|
| `reports/tables/resumen_modelos.xlsx` | Este resumen en tablas | xlsx (pequeño) |
| `artifacts/metrics/m1_comparacion_modelos.xlsx` | M1 por split (fit/val/full/test) | xlsx |
| `artifacts/metrics/m2_comparacion_modelos.xlsx` | M2 comparación en test | xlsx |
| `artifacts/models/m1/<modelo>/predicciones_test.xlsx` | Predicciones M1 (~800 filas) | xlsx |
| `artifacts/models/m2/predicciones_test.parquet` | Predicciones M2 (~100 mil filas) | parquet (grande) |
| `reports/tables/m1_robustez.xlsx` | Rolling-origin + diagnóstico de celdas | xlsx |
| `reports/tables/m1_tuning.xlsx` | Búsqueda de hiperparámetros (val 2024) | xlsx |
