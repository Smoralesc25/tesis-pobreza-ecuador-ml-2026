"""Matriz de features M2 (hogar): imputación por mediana de train."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd


@dataclass
class FeatureBuilderM2:
    predictors: list[str]
    medians_: dict[str, float] = field(default_factory=dict)
    feature_names_: list[str] = field(default_factory=list)

    def fit(self, train_df: pd.DataFrame) -> "FeatureBuilderM2":
        self.feature_names_ = list(self.predictors)
        for col in self.predictors:
            s = pd.to_numeric(train_df[col], errors="coerce").replace([np.inf, -np.inf], np.nan)
            self.medians_[col] = float(s.median()) if s.notna().any() else 0.0
        return self

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        out = pd.DataFrame(index=df.index)
        for col in self.predictors:
            s = pd.to_numeric(df[col], errors="coerce").replace([np.inf, -np.inf], np.nan)
            out[col] = s.fillna(self.medians_.get(col, 0.0))
        return out[self.feature_names_]

    def fit_transform(self, train_df: pd.DataFrame) -> pd.DataFrame:
        return self.fit(train_df).transform(train_df)
