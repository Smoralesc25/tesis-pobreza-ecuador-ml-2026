"""
Construcción de la matriz de features M1 (cohortes).

Incluye predictoras contemporáneas, lags de ingreso, target encoding de cohorte.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from tesis_pobreza.models.config_m1 import COHORT, TARGET, TREND, USE_TREND, USE_X_LAGS, Y_LAGS


@dataclass
class FeatureConfig:
    use_y_lags: bool = True
    use_x_lags: bool = True
    use_trend: bool = True
    use_cohort_te: bool = True


@dataclass
class FeatureBuilderM1:
    predictors: list[str]
    config: FeatureConfig = field(default_factory=FeatureConfig)
    cohort_means: dict[str, float] = field(default_factory=dict)
    global_mean: float = 0.0
    y_lag_cols_: list[str] = field(default_factory=list)
    x_lag_cols_: list[str] = field(default_factory=list)
    feature_names_: list[str] = field(default_factory=list)

    def _resolve_lag_columns(self, df: pd.DataFrame) -> None:
        self.y_lag_cols_ = [c for c in Y_LAGS if c in df.columns] if self.config.use_y_lags else []
        if self.config.use_x_lags and USE_X_LAGS:
            self.x_lag_cols_ = [
                f"{p}_lag1" for p in self.predictors if f"{p}_lag1" in df.columns
            ]
        else:
            self.x_lag_cols_ = []

    def _build_feature_names(self) -> list[str]:
        cols = list(self.predictors)
        cols.extend(self.y_lag_cols_)
        cols.extend(self.x_lag_cols_)
        if self.config.use_trend and USE_TREND:
            cols.append(TREND)
        if self.config.use_cohort_te:
            cols.append("cohort_te")
        return cols

    def fit(self, train_df: pd.DataFrame) -> "FeatureBuilderM1":
        self._resolve_lag_columns(train_df)
        grp = train_df.groupby(COHORT)[TARGET].mean()
        self.cohort_means = grp.to_dict()
        self.global_mean = float(train_df[TARGET].mean())
        self.feature_names_ = self._build_feature_names()
        return self

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        out = pd.DataFrame(index=df.index)
        for col in self.predictors:
            out[col] = df[col]
        for col in self.y_lag_cols_:
            out[col] = df[col]
        for col in self.x_lag_cols_:
            out[col] = df[col]
        if self.config.use_trend and USE_TREND:
            out[TREND] = df[TREND]
        if self.config.use_cohort_te:
            out["cohort_te"] = (
                df[COHORT].astype(str).map(self.cohort_means).fillna(self.global_mean)
            )
        return out[self.feature_names_]

    def fit_transform(self, train_df: pd.DataFrame) -> pd.DataFrame:
        return self.fit(train_df).transform(train_df)
