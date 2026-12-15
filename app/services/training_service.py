"""Creacion y ejecucion de trabajos de entrenamiento RQ."""

from uuid import UUID, uuid4
import hashlib
import joblib
import pandas as pd
from redis import Redis
from rq import Queue
from sqlalchemy.orm import Session
from app.core.config import get_settings
from app.models.domain import Dataset, Experiment, RegisteredModel, utc_now
from app.repositories.dataset_repository import DatasetRepository
from app.repositories.experiment_repository import ExperimentRepository
from app.services.model_service import train_regressor
from app.services.preprocessing_service import build_partition


def enqueue_training(session: Session, dataset_id: UUID, owner_sub: str, estimator_key: str) -> Experiment:
    dataset = DatasetRepository(session).get_by_id_and_owner(dataset_id, owner_sub)
    if dataset is None:
        raise ValueError("Dataset no encontrado")
    experiment = Experiment(id=uuid4(), dataset_id=dataset.id, owner_sub=owner_sub, estimator_key=estimator_key, status="queued", created_at=utc_now(), updated_at=utc_now())
    ExperimentRepository(session).create(experiment)
    job = Queue(get_settings().rq_queue_name, connection=Redis.from_url(get_settings().redis_url)).enqueue(run_training, experiment.id, job_timeout=get_settings().rq_job_timeout_seconds)
    experiment.job_id = job.id
    session.commit()
    return experiment


def run_training(experiment_id: UUID) -> dict:
    """Ejecuta un experimento en el worker y actualiza su estado."""
    settings = get_settings()
    from app.core.database import get_session_factory
    session = get_session_factory()()
    try:
        experiment = session.get(Experiment, experiment_id)
        if experiment is None:
            raise ValueError("Experimento no encontrado")
        experiment.status = "running"
        session.commit()
        dataset = session.get(Dataset, experiment.dataset_id)
        schema = dataset.schema_json or {}
        frame = pd.read_csv(settings.storage_root / dataset.storage_key, sep=schema.get("separator", ","), decimal=schema.get("decimal", "."))
        partition = build_partition(frame)
        pipeline, result = train_regressor(frame, dataset.target_column, experiment.estimator_key, partition.train_indices, partition.test_indices, set(schema.get("excluded_identifier_columns", [])))
        model_id = uuid4()
        models_dir = (settings.storage_root / "models").resolve(); models_dir.mkdir(parents=True, exist_ok=True)
        artifact = models_dir / f"{model_id.hex}.joblib"
        joblib.dump(pipeline, artifact)
        digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
        session.add(RegisteredModel(id=model_id, experiment_id=experiment.id, owner_sub=experiment.owner_sub, name=f"{experiment.estimator_key}-{dataset.name}", version="1.0.0", artifact_key=f"models/{model_id.hex}.joblib", manifest_sha256=digest, is_published=False, status="active", created_at=utc_now(), updated_at=utc_now()))
        experiment.metrics_json = result.metrics
        experiment.status = "completed"
        session.commit()
        return result.metrics
    except Exception as exc:
        if "experiment" in locals() and experiment is not None:
            experiment.status = "failed"
            experiment.error_message = str(exc)[:500]
            session.commit()
        raise
    finally:
        session.close()
