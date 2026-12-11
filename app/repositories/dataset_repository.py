"""Repositorio PostgreSQL para datasets con aislamiento por propietario."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.domain import Dataset


class DatasetRepository:
    """Acceso a metadatos de datasets en PostgreSQL."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, dataset: Dataset) -> Dataset:
        """Persiste un nuevo dataset y confirma la transaccion."""
        self._session.add(dataset)
        self._session.commit()
        self._session.refresh(dataset)
        return dataset

    def list_by_owner(self, owner_sub: str) -> list[Dataset]:
        """Lista los datasets pertenecientes al propietario autenticado."""
        stmt = (
            select(Dataset)
            .where(Dataset.owner_sub == owner_sub)
            .order_by(Dataset.created_at.desc())
        )
        return list(self._session.scalars(stmt).all())

    def get_by_id_and_owner(self, dataset_id: UUID, owner_sub: str) -> Dataset | None:
        """Obtiene un dataset solo si pertenece al propietario indicado."""
        stmt = select(Dataset).where(
            Dataset.id == dataset_id,
            Dataset.owner_sub == owner_sub,
        )
        return self._session.scalar(stmt)
