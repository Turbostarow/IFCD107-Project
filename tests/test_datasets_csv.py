"""Pruebas unitarias y de contrato para importacion CSV y validacion de datos."""

from pathlib import Path
from uuid import UUID

from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import create_app
from app.models.domain import Dataset
from app.routes.datasets import get_db_session
from app.services.dataset_service import DatasetService


class InMemoryDatasetRepo:
    """Repositorio en memoria para verificar atomicidad sin BD externa en unit tests."""

    def __init__(self) -> None:
        self.items: list[Dataset] = []

    def create(self, dataset: Dataset) -> Dataset:
        self.items.append(dataset)
        return dataset

    def list_by_owner(self, owner_sub: str) -> list[Dataset]:
        return [d for d in self.items if d.owner_sub == owner_sub]

    def get_by_id_and_owner(self, dataset_id: UUID, owner_sub: str) -> Dataset | None:
        for d in self.items:
            if d.id == dataset_id and d.owner_sub == owner_sub:
                return d
        return None


def _make_valid_csv(rows: int = 25, sep: str = ",", dec: str = ".") -> bytes:
    lines = [sep.join(["property_id", "superficie_m2", "zona", "precio_eur"])]
    for i in range(1, rows + 1):
        sup = f"{60 + i}{dec}5"
        precio = f"{150000 + i * 1000}{dec}0"
        lines.append(sep.join([f"VIV-{i:03d}", sup, "centro", precio]))
    return "\n".join(lines).encode("utf-8")


def test_import_housing_2000_example_excludes_identifier_and_keeps_dictionary(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "storage_root", tmp_path)
    repo = InMemoryDatasetRepo()
    service = DatasetService(repository=repo)  # type: ignore[arg-type]

    csv_path = Path("data/examples/housing_2000.csv")
    dict_path = Path("data/examples/housing_dictionary.json")

    result = service.import_csv(
        raw_bytes=csv_path.read_bytes(),
        filename="../../housing_2000.csv",
        owner_sub="ana-sub-1",
        dataset_name="Viviendas 2000",
        target_column="precio_eur",
        dictionary_bytes=dict_path.read_bytes(),
    )

    assert result.dataset.row_count == 2000
    assert result.dataset.owner_sub == "ana-sub-1"
    assert result.dictionary_attached is True
    assert "property_id" in result.excluded_identifier_columns
    assert "property_id" not in result.feature_columns
    assert "precio_eur" not in result.feature_columns
    assert len(repo.items) == 1
    # El nombre con traversal nunca determina la ruta en disco
    saved_files = list((tmp_path / "datasets").glob("*.csv"))
    assert len(saved_files) == 1
    assert saved_files[0].name != "housing_2000.csv"


def test_preview_semicolon_and_comma_decimal() -> None:
    service = DatasetService()
    raw = _make_valid_csv(rows=5, sep=";", dec=",")
    preview = service.preview_csv(
        raw_bytes=raw,
        filename="europa.csv",
        separator=";",
        decimal=",",
        target_column="precio_eur",
    )
    assert preview.row_count_sampled == 5
    assert preview.column_count == 4
    assert "property_id" in preview.excluded_identifier_columns


def test_import_rejects_empty_invalid_encoding_duplicates_and_missing_target(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "storage_root", tmp_path)
    repo = InMemoryDatasetRepo()
    service = DatasetService(repository=repo)  # type: ignore[arg-type]

    # 1. Vacio
    try:
        service.import_csv(b"", "vacio.csv", "ana", "Vacio", "precio_eur")
        assert False, "Debio fallar por archivo vacio"
    except Exception as exc:
        assert "vacio" in str(exc).lower()

    # 2. Codificacion invalida
    try:
        service.import_csv(b"\xff\xfe\x00\x00", "bad.csv", "ana", "Bad", "precio_eur")
        assert False, "Debio fallar por codificacion"
    except Exception as exc:
        assert "utf-8" in str(exc).lower()

    # 3. Columnas duplicadas
    dup_csv = b"superficie_m2,superficie_m2,precio_eur\n" + b"80,80,200000\n" * 20
    try:
        service.import_csv(dup_csv, "dup.csv", "ana", "Dup", "precio_eur")
        assert False, "Debio fallar por columnas duplicadas"
    except Exception as exc:
        assert "duplicadas" in str(exc).lower()

    # 4. Objetivo ausente
    try:
        service.import_csv(_make_valid_csv(20), "ok.csv", "ana", "NoTarget", "inexistente")
        assert False, "Debio fallar por objetivo inexistente"
    except Exception as exc:
        assert "no existe" in str(exc).lower()

    # Ningun error dejo metadatos ni ficheros parciales
    assert len(repo.items) == 0
    assert not (tmp_path / "datasets").exists() or list((tmp_path / "datasets").glob("*")) == []


def test_import_rejects_oversized_file(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "storage_root", tmp_path)
    monkeypatch.setattr(get_settings(), "max_csv_bytes", 100)
    repo = InMemoryDatasetRepo()
    service = DatasetService(repository=repo)  # type: ignore[arg-type]

    try:
        service.import_csv(_make_valid_csv(25), "big.csv", "ana", "Big", "precio_eur")
        assert False, "Debio fallar por tamano excesivo"
    except Exception as exc:
        assert "limite maximo" in str(exc).lower()
    assert len(repo.items) == 0


def test_api_lector_forbidden_on_import() -> None:
    app = create_app()
    app.dependency_overrides[get_db_session] = lambda: None
    client = TestClient(app)

    response = client.post(
        "/api/datasets",
        headers={"X-Dev-User": "lector-1", "X-Dev-Roles": "lector"},
        data={"name": "Test", "target_column": "precio_eur"},
        files={"file": ("test.csv", _make_valid_csv(20), "text/csv")},
    )
    assert response.status_code == 403
