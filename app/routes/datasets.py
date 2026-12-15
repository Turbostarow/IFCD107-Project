"""Endpoints HTTP para vista previa, importacion y consulta de datasets CSV."""

from collections.abc import Generator
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.core.auth import CurrentUser, get_current_user, require_analista
from app.core.database import get_session_factory
from app.core.config import get_settings
from app.repositories.dataset_repository import DatasetRepository
from app.schemas.dataset import (
    DatasetImportResponse,
    DatasetPreviewResponse,
    DatasetReadResponse,
)
from app.services.dataset_service import DatasetService, DatasetValidationError
from app.services.preprocessing_service import analyze_csv, build_partition
from app.services.model_service import compare_models
from app.repositories.experiment_repository import ExperimentRepository
from app.services.training_service import enqueue_training
import pandas as pd
import joblib
from app.repositories.model_repository import ModelRepository

router = APIRouter(prefix="/api/datasets", tags=["datasets"])


def get_db_session() -> Generator[Session, None, None]:
    """Proporciona una sesion SQLAlchemy por peticion."""
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()


@router.post("/preview", response_model=DatasetPreviewResponse)
async def preview_dataset(
    file: UploadFile = File(...),
    separator: str = Form(default=","),
    decimal: str = Form(default="."),
    target_column: str | None = Form(default=None),
    _: CurrentUser = Depends(require_analista),
) -> DatasetPreviewResponse:
    """Valida estructura y devuelve vista previa limitada sin persistir."""
    raw_bytes = await file.read()
    service = DatasetService()
    try:
        return service.preview_csv(
            raw_bytes=raw_bytes,
            filename=file.filename,
            separator=separator,
            decimal=decimal,
            target_column=target_column,
        )
    except DatasetValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.post("", response_model=DatasetImportResponse, status_code=status.HTTP_201_CREATED)
async def import_dataset(
    file: UploadFile = File(...),
    name: str = Form(default=""),
    target_column: str = Form(...),
    separator: str = Form(default=","),
    decimal: str = Form(default="."),
    dictionary: UploadFile | None = File(default=None),
    user: CurrentUser = Depends(require_analista),
    session: Session = Depends(get_db_session),
) -> DatasetImportResponse:
    """Importa un CSV completo de forma atomica con propietario autenticado."""
    raw_bytes = await file.read()
    dict_bytes = await dictionary.read() if dictionary is not None else None

    service = DatasetService(repository=DatasetRepository(session))
    try:
        return service.import_csv(
            raw_bytes=raw_bytes,
            filename=file.filename,
            owner_sub=user.sub,
            dataset_name=name,
            target_column=target_column,
            separator=separator,
            decimal=decimal,
            dictionary_bytes=dict_bytes,
        )
    except DatasetValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.get("", response_model=list[DatasetReadResponse])
def list_datasets(
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> list[DatasetReadResponse]:
    """Lista los datasets pertenecientes al usuario autenticado."""
    repo = DatasetRepository(session)
    return [DatasetReadResponse.model_validate(d) for d in repo.list_by_owner(user.sub)]


@router.get("/{dataset_id}", response_model=DatasetReadResponse)
def get_dataset(
    dataset_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> DatasetReadResponse:
    """Consulta un dataset solo si pertenece al usuario autenticado."""
    repo = DatasetRepository(session)
    dataset = repo.get_by_id_and_owner(dataset_id, user.sub)
    if dataset is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dataset no encontrado.",
        )
    return DatasetReadResponse.model_validate(dataset)


@router.get("/{dataset_id}/eda")
def dataset_eda(
    dataset_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> dict:
    """Devuelve EDA y contrato de particion solo para el propietario."""
    repo = DatasetRepository(session)
    dataset = repo.get_by_id_and_owner(dataset_id, user.sub)
    if dataset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset no encontrado.")
    schema = dataset.schema_json or {}
    storage_path = (get_settings().storage_root / dataset.storage_key).resolve()
    storage_root = get_settings().storage_root.resolve()
    if not storage_path.is_relative_to(storage_root) or not storage_path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Artefacto no disponible.")
    return analyze_csv(
        str(storage_path),
        schema.get("separator", ","),
        schema.get("decimal", "."),
        dataset.target_column,
        set(schema.get("excluded_identifier_columns", [])),
    )


@router.post("/{dataset_id}/compare")
def compare_dataset_models(
    dataset_id: UUID,
    user: CurrentUser = Depends(require_analista),
    session: Session = Depends(get_db_session),
) -> dict:
    """Compara los 11 regresores sobre el dataset del usuario autenticado."""
    repo = DatasetRepository(session)
    dataset = repo.get_by_id_and_owner(dataset_id, user.sub)
    if dataset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset no encontrado.")
    schema = dataset.schema_json or {}
    storage_root = get_settings().storage_root.resolve()
    storage_path = (storage_root / dataset.storage_key).resolve()
    if not storage_path.is_relative_to(storage_root) or not storage_path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Artefacto no disponible.")
    frame = pd.read_csv(storage_path, sep=schema.get("separator", ","), decimal=schema.get("decimal", "."))
    partition = build_partition(frame)
    results = compare_models(
        frame,
        dataset.target_column,
        partition.train_indices,
        partition.test_indices,
        set(schema.get("excluded_identifier_columns", [])),
    )
    return {
        "dataset_id": str(dataset.id),
        "target_column": dataset.target_column,
        "selection_metric": "rmse",
        "results": [
            {"estimator_key": item.estimator_key, "metrics": item.metrics, "train_rows": item.train_rows, "test_rows": item.test_rows}
            for item in results
        ],
    }


@router.post("/{dataset_id}/experiments", status_code=status.HTTP_202_ACCEPTED)
def create_experiment(
    dataset_id: UUID,
    estimator_key: str = Form(...),
    user: CurrentUser = Depends(require_analista),
    session: Session = Depends(get_db_session),
) -> dict:
    """Encola un entrenamiento y devuelve su identificador."""
    try:
        experiment = enqueue_training(session, dataset_id, user.sub, estimator_key)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return {"experiment_id": str(experiment.id), "job_id": experiment.job_id, "status": experiment.status}


@router.get("/experiments/{experiment_id}")
def get_experiment(
    experiment_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> dict:
    """Consulta estado y metricas de un experimento propio."""
    experiment = ExperimentRepository(session).get_by_id_and_owner(experiment_id, user.sub)
    if experiment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Experimento no encontrado.")
    return {"experiment_id": str(experiment.id), "job_id": experiment.job_id, "status": experiment.status, "metrics": experiment.metrics_json, "error": experiment.error_message}


@router.post("/models/{model_id}/predict")
def predict(model_id: UUID, features: dict, user: CurrentUser = Depends(get_current_user), session: Session = Depends(get_db_session)) -> dict:
    """Realiza una prediccion individual con un modelo propio registrado."""
    model = ModelRepository(session).get_by_id_and_owner(model_id, user.sub)
    if model is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Modelo no encontrado.")
    root = get_settings().storage_root.resolve(); path = (root / model.artifact_key).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Artefacto no disponible.")
    prediction = joblib.load(path).predict(pd.DataFrame([features]))[0]
    return {"model_id": str(model.id), "prediction": float(prediction), "unit": "EUR"}
