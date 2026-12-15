import pandas as pd

from app.services.model_service import train_regressor
from app.services.preprocessing_service import build_partition


def _frame() -> pd.DataFrame:
    return pd.DataFrame({
        "surface": [10, 20, 30, 40, 50, 60, 70, 80, 90, 100],
        "zone": ["norte", "sur"] * 5,
        "target": [20, 40, 60, 80, 100, 120, 140, 160, 180, 200],
    })


def test_dummy_and_linear_models_return_metrics() -> None:
    frame = _frame()
    partition = build_partition(frame, test_size=0.3)
    _, dummy = train_regressor(frame, "target", "dummy", partition.train_indices, partition.test_indices)
    _, linear = train_regressor(frame, "target", "linear", partition.train_indices, partition.test_indices)
    assert dummy.estimator_key == "dummy"
    assert set(dummy.metrics) == {"mae", "rmse", "r2"}
    assert linear.metrics["rmse"] <= dummy.metrics["rmse"]


def test_unknown_model_is_rejected() -> None:
    frame = _frame()
    partition = build_partition(frame)
    try:
        train_regressor(frame, "target", "unknown", partition.train_indices, partition.test_indices)
    except ValueError as exc:
        assert "no permitido" in str(exc)
    else:
        raise AssertionError("Se esperaba rechazar el modelo desconocido")
