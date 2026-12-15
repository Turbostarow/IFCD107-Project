"""Persistencia de modelos registrados por propietario."""
from uuid import UUID
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.models.domain import RegisteredModel

class ModelRepository:
    def __init__(self, session: Session) -> None:
        self._session = session
    def create(self, model: RegisteredModel) -> RegisteredModel:
        self._session.add(model); self._session.commit(); self._session.refresh(model); return model
    def get_by_id_and_owner(self, model_id: UUID, owner_sub: str) -> RegisteredModel | None:
        return self._session.scalar(select(RegisteredModel).where(RegisteredModel.id == model_id, RegisteredModel.owner_sub == owner_sub))
