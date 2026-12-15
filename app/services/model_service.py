"""Entrenamiento reproducible de modelos de referencia y lineales."""

from dataclasses import dataclass
from typing import Any

import pandas as pd
from sklearn.dummy import DummyRegressor
from sklearn.linear_model import ElasticNet, Lasso, LinearRegression, Ridge
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.neighbors import KNeighborsRegressor
from sklearn.svm import SVR
from sklearn.neural_network import MLPRegressor
from sklearn.tree import DecisionTreeRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline

from app.services.preprocessing_service import build_preprocessor


ESTIMATORS = {
    "dummy": DummyRegressor(strategy="mean"),
    "linear": LinearRegression(),
    "ridge": Ridge(alpha=1.0),
    "lasso": Lasso(alpha=0.1, max_iter=10000),
    "elastic_net": ElasticNet(alpha=0.1, l1_ratio=0.5, max_iter=10000),
    "decision_tree": DecisionTreeRegressor(random_state=42),
    "random_forest": RandomForestRegressor(n_estimators=50, random_state=42, n_jobs=1),
    "gradient_boosting": GradientBoostingRegressor(random_state=42, n_estimators=50),
    "knn": KNeighborsRegressor(n_neighbors=5),
    "svr": SVR(),
    "mlp": MLPRegressor(hidden_layer_sizes=(32,), max_iter=500, random_state=42),
}


@dataclass(frozen=True)
class TrainingResult:
    """Resultado serializable de un entrenamiento."""

    estimator_key: str
    metrics: dict[str, float]
    train_rows: int
    test_rows: int


def train_regressor(
    frame: pd.DataFrame,
    target_column: str,
    estimator_key: str,
    train_indices: list[int],
    test_indices: list[int],
    excluded: set[str] | None = None,
) -> tuple[Pipeline, TrainingResult]:
    """Ajusta un modelo solo con train y evalua una vez sobre test."""
    if estimator_key not in ESTIMATORS:
        raise ValueError(f"Modelo no permitido: {estimator_key}")
    x = frame.drop(columns=[target_column])
    y = frame[target_column]
    x_train, x_test = x.loc[train_indices], x.loc[test_indices]
    y_train, y_test = y.loc[train_indices], y.loc[test_indices]
    pipeline = Pipeline([
        ("preprocessor", build_preprocessor(frame, target_column, excluded).named_steps["preprocessor"]),
        ("estimator", ESTIMATORS[estimator_key]),
    ])
    pipeline.fit(x_train, y_train)
    predictions = pipeline.predict(x_test)
    metrics = {
        "mae": float(mean_absolute_error(y_test, predictions)),
        "rmse": float(mean_squared_error(y_test, predictions) ** 0.5),
        "r2": float(r2_score(y_test, predictions)),
    }
    return pipeline, TrainingResult(estimator_key, metrics, len(train_indices), len(test_indices))


def compare_models(frame: pd.DataFrame, target_column: str, train_indices: list[int], test_indices: list[int], excluded: set[str] | None = None) -> list[TrainingResult]:
    """Entrena todos los estimadores permitidos y ordena por RMSE."""
    results = [train_regressor(frame, target_column, key, train_indices, test_indices, excluded)[1] for key in ESTIMATORS]
    return sorted(results, key=lambda result: result.metrics["rmse"])
