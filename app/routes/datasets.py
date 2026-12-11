"""Endpoints HTTP para vista previa, importacion y consulta de datasets CSV."""

from collections.abc import Generator
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.core.auth import CurrentUser, get_current_user, require_analista
from app.core.database import get_session_factory
from app.repositories.dataset_repository import DatasetRepository
from app.schemas.dataset import (
    DatasetImportResponse,
    DatasetPreviewResponse,
    DatasetReadResponse,
)
from app.services.dataset_service import DatasetService, DatasetValidationError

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
