"""Persistencia de experimentos con aislamiento por propietario."""

from uuid import UUID
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.models.domain import Experiment


class ExperimentRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, experiment: Experiment) -> Experiment:
        self._session.add(experiment)
        self._session.commit()
        self._session.refresh(experiment)
        return experiment

    def get_by_id_and_owner(self, experiment_id: UUID, owner_sub: str) -> Experiment | None:
        return self._session.scalar(select(Experiment).where(Experiment.id == experiment_id, Experiment.owner_sub == owner_sub))
