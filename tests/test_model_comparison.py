import pandas as pd

from app.services.model_service import compare_models
from app.services.preprocessing_service import build_partition


def test_all_eleven_regressors_are_comparable() -> None:
    frame = pd.DataFrame({"surface": list(range(10, 110, 10)), "target": list(range(20, 220, 20))})
    partition = build_partition(frame, test_size=0.3)
    results = compare_models(frame, "target", partition.train_indices, partition.test_indices)
    assert len(results) == 11
    assert results[0].metrics["rmse"] <= results[-1].metrics["rmse"]
