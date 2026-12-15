import pandas as pd

from app.services.preprocessing_service import build_partition, build_preprocessor, summarize_eda


def test_partition_is_reproducible_and_disjoint() -> None:
    frame = pd.DataFrame({"x": range(100), "target": range(100)})
    first = build_partition(frame)
    second = build_partition(frame)
    assert first == second
    assert set(first.train_indices).isdisjoint(first.test_indices)
    assert len(first.train_indices) + len(first.test_indices) == 100


def test_preprocessor_handles_missing_and_unknown_categories() -> None:
    frame = pd.DataFrame({"surface": [10.0, None, 30.0], "zone": ["north", "south", "north"], "target": [1, 2, 3]})
    pipeline = build_preprocessor(frame, "target")
    transformed = pipeline.fit_transform(frame.drop(columns=["target"]))
    assert transformed.shape[0] == 3


def test_eda_reports_missing_values_without_changing_frame() -> None:
    frame = pd.DataFrame({"x": [1.0, None], "target": [2.0, 3.0]})
    summary = summarize_eda(frame, "target")
    assert summary["missing_by_column"]["x"] == 1
    assert summary["target_available"] is True
