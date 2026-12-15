"""EDA y preparacion reproducible sin ajustar transformaciones sobre el test."""

from dataclasses import dataclass
from typing import Any

import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


@dataclass(frozen=True)
class PartitionContract:
    """Indices reproducibles para desarrollo y prueba final."""

    train_indices: list[int]
    test_indices: list[int]
    test_size: float
    random_state: int


def build_partition(frame: pd.DataFrame, test_size: float = 0.2, random_state: int = 42) -> PartitionContract:
    """Separa el test antes de ajustar cualquier transformacion."""
    train, test = train_test_split(frame.index, test_size=test_size, random_state=random_state)
    return PartitionContract(sorted(train.tolist()), sorted(test.tolist()), test_size, random_state)


def build_preprocessor(frame: pd.DataFrame, target_column: str, excluded: set[str] | None = None) -> Pipeline:
    """Construye un pipeline de imputacion, codificacion y escalado."""
    excluded = excluded or set()
    features = [c for c in frame.columns if c != target_column and c not in excluded]
    numeric = frame[features].select_dtypes(include="number").columns.tolist()
    categorical = [c for c in features if c not in numeric]
    numeric_pipe = Pipeline([("imputer", SimpleImputer(strategy="median")), ("scaler", StandardScaler())])
    categorical_pipe = Pipeline([("imputer", SimpleImputer(strategy="most_frequent")), ("encoder", OneHotEncoder(handle_unknown="ignore"))])
    transformer = ColumnTransformer([("numeric", numeric_pipe, numeric), ("categorical", categorical_pipe, categorical)], remainder="drop")
    return Pipeline([("preprocessor", transformer)])


def summarize_eda(frame: pd.DataFrame, target_column: str) -> dict[str, Any]:
    """Genera un resumen EDA sin modificar el dataframe."""
    return {
        "rows": int(len(frame)),
        "columns": int(len(frame.columns)),
        "missing_by_column": {str(k): int(v) for k, v in frame.isna().sum().items()},
        "dtypes": {str(k): str(v) for k, v in frame.dtypes.items()},
        "numeric_summary": frame.select_dtypes(include="number").describe().round(4).to_dict(),
        "target": target_column,
        "target_available": target_column in frame.columns,
    }


def analyze_csv(path: str, separator: str, decimal: str, target_column: str, excluded: set[str] | None = None) -> dict[str, Any]:
    """Lee un CSV validado y devuelve EDA y particion sin persistir transformaciones."""
    frame = pd.read_csv(path, sep=separator, decimal=decimal)
    partition = build_partition(frame)
    summary = summarize_eda(frame, target_column)
    summary["partition"] = {
        "train_count": len(partition.train_indices),
        "test_count": len(partition.test_indices),
        "test_size": partition.test_size,
        "random_state": partition.random_state,
        "train_indices_sample": partition.train_indices[:10],
        "test_indices_sample": partition.test_indices[:10],
    }
    summary["feature_columns"] = [c for c in frame.columns if c != target_column and c not in (excluded or set())]
    return summary
