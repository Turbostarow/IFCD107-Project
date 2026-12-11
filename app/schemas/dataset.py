"""Contratos Pydantic para vista previa e importacion de datasets CSV."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ColumnSchema(BaseModel):
    """Descripcion de una columna detectada en el CSV."""

    name: str
    inferred_type: str
    missing_count: int
    role: str


class DatasetPreviewResponse(BaseModel):
    """Respuesta de vista previa sin persistir el archivo."""

    filename_sanitized: str
    separator: str
    decimal: str
    row_count_sampled: int
    column_count: int
    columns: list[ColumnSchema]
    feature_columns: list[str]
    excluded_identifier_columns: list[str]
    preview_rows: list[dict[str, Any]]
    warnings: list[str] = Field(default_factory=list)


class DatasetReadResponse(BaseModel):
    """Contrato de consulta de un dataset registrado (sin rutas internas)."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    owner_sub: str
    name: str
    original_filename: str
    sha256: str
    target_column: str
    row_count: int
    column_count: int
    status: str
    schema_json: dict[str, Any] | None = None
    created_at: datetime
    updated_at: datetime


class DatasetImportResponse(BaseModel):
    """Respuesta tras importar y registrar un dataset de forma atomica."""

    dataset: DatasetReadResponse
    feature_columns: list[str]
    excluded_identifier_columns: list[str]
    missing_counts: dict[str, int]
    dictionary_attached: bool
