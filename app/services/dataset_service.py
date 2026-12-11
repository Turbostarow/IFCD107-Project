"""Servicio de validacion sintactica/semantica e importacion atomica de CSV."""

import csv
import hashlib
import io
import json
import logging
from pathlib import Path
from typing import Any
from uuid import uuid4

from app.core.config import get_settings
from app.models.domain import Dataset, utc_now
from app.repositories.dataset_repository import DatasetRepository
from app.schemas.dataset import (
    ColumnSchema,
    DatasetImportResponse,
    DatasetPreviewResponse,
    DatasetReadResponse,
)

logger = logging.getLogger(__name__)

ALLOWED_SEPARATORS = {",", ";", "\t", "|"}
ALLOWED_DECIMALS = {".", ","}
DEFAULT_IDENTIFIER_NAMES = {"id", "property_id", "uuid", "id_vivienda"}
POSITIVE_DOMAIN_COLUMNS = {"superficie_m2", "superficie"}


class DatasetValidationError(ValueError):
    """Error controlado y comprensible de validacion de CSV."""

    def __init__(self, message: str, status_code: int = 422) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class DatasetService:
    """Valida, previsualiza e importa datasets CSV sin exponer rutas internas."""

    def __init__(self, repository: DatasetRepository | None = None) -> None:
        self._repository = repository
        self._settings = get_settings()

    @staticmethod
    def sanitize_filename(raw_filename: str | None) -> str:
        """Extrae solo el nombre base seguro para mostrarlo, nunca para rutas."""
        if not raw_filename:
            return "dataset.csv"
        name = Path(raw_filename.replace("\\", "/")).name.strip()
        return name or "dataset.csv"

    @staticmethod
    def _parse_float(raw: str, decimal: str) -> float:
        text = raw.strip()
        if decimal == ",":
            text = text.replace(",", ".")
        return float(text)

    def _validate_delimiters(self, separator: str, decimal: str) -> None:
        if separator not in ALLOWED_SEPARATORS:
            raise DatasetValidationError(
                "Separador no permitido. Usa ',', ';', tabulador o '|'."
            )
        if decimal not in ALLOWED_DECIMALS:
            raise DatasetValidationError("Separador decimal no permitido. Usa '.' o ','.")
        if separator == decimal:
            raise DatasetValidationError(
                "El separador de columnas y el decimal no pueden ser iguales."
            )

    def _decode_and_parse(
        self,
        raw_bytes: bytes,
        separator: str,
        decimal: str,
        min_rows: int = 1,
    ) -> tuple[list[str], list[dict[str, str]]]:
        if not raw_bytes:
            raise DatasetValidationError("El archivo CSV esta vacio.")
        if len(raw_bytes) > self._settings.max_csv_bytes:
            raise DatasetValidationError(
                f"El archivo supera el limite maximo de {self._settings.max_csv_bytes} bytes.",
                status_code=413,
            )

        try:
            text = raw_bytes.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise DatasetValidationError(
                "Codificacion invalida: el archivo debe estar en UTF-8 valido."
            ) from exc

        reader = csv.reader(io.StringIO(text), delimiter=separator)
        try:
            headers = next(reader)
        except StopIteration as exc:
            raise DatasetValidationError("El archivo CSV no contiene encabezados.") from exc

        headers = [h.strip() for h in headers]
        if not headers or any(h == "" for h in headers):
            raise DatasetValidationError("Todos los encabezados de columna deben tener nombre.")
        if len(set(headers)) != len(headers):
            raise DatasetValidationError("Existen columnas duplicadas en el encabezado.")
        if len(headers) < 2:
            raise DatasetValidationError("El CSV debe tener al menos 2 columnas (1 predictor y 1 objetivo).")
        if len(headers) > self._settings.max_csv_cols:
            raise DatasetValidationError(
                f"El numero de columnas ({len(headers)}) supera el limite de {self._settings.max_csv_cols}."
            )

        rows: list[dict[str, str]] = []
        for row_idx, values in enumerate(reader, start=2):
            if len(values) != len(headers):
                raise DatasetValidationError(
                    f"Fila {row_idx}: se esperaban {len(headers)} columnas y se recibieron {len(values)}."
                )
            rows.append(dict(zip(headers, values)))
            if len(rows) > self._settings.max_csv_rows:
                raise DatasetValidationError(
                    f"El numero de filas supera el limite de {self._settings.max_csv_rows}."
                )

        if len(rows) < min_rows:
            raise DatasetValidationError(
                f"El CSV debe contener al menos {min_rows} filas de datos."
            )

        return headers, rows

    def _infer_columns_and_validate_semantics(
        self,
        headers: list[str],
        rows: list[dict[str, str]],
        target_column: str | None,
        decimal: str,
        identifier_columns: set[str],
    ) -> tuple[list[ColumnSchema], list[str], list[str], dict[str, int]]:
        if target_column is not None and target_column not in headers:
            raise DatasetValidationError(
                f"La columna objetivo '{target_column}' no existe en el CSV."
            )

        columns_schema: list[ColumnSchema] = []
        feature_columns: list[str] = []
        excluded_identifiers: list[str] = []
        missing_counts: dict[str, int] = {}

        for col in headers:
            non_empty = [r[col].strip() for r in rows if r[col].strip() != ""]
            missing = len(rows) - len(non_empty)
            missing_counts[col] = missing

            if not non_empty:
                inferred_type = "empty"
            else:
                is_numeric = True
                for row_num, r in enumerate(rows, start=2):
                    val = r[col].strip()
                    if val == "":
                        continue
                    try:
                        num = self._parse_float(val, decimal)
                    except ValueError:
                        is_numeric = False
                        break
                    if col in POSITIVE_DOMAIN_COLUMNS and num <= 0:
                        raise DatasetValidationError(
                            f"Regla de dominio incumplida en columna '{col}', fila {row_num}: debe ser positiva."
                        )
                inferred_type = "numeric" if is_numeric else "categorical"

            if col == target_column:
                if missing > 0 or inferred_type != "numeric":
                    raise DatasetValidationError(
                        f"La columna objetivo '{col}' debe ser numerica y no contener valores ausentes."
                    )
                role = "target"
            elif col in identifier_columns:
                role = "identifier"
                excluded_identifiers.append(col)
            else:
                role = "feature"
                feature_columns.append(col)

            columns_schema.append(
                ColumnSchema(
                    name=col,
                    inferred_type=inferred_type,
                    missing_count=missing,
                    role=role,
                )
            )

        return columns_schema, feature_columns, excluded_identifiers, missing_counts

    def preview_csv(
        self,
        raw_bytes: bytes,
        filename: str | None,
        separator: str = ",",
        decimal: str = ".",
        target_column: str | None = None,
        preview_limit: int = 5,
    ) -> DatasetPreviewResponse:
        """Valida estructura y devuelve una vista previa limitada sin guardar en disco."""
        self._validate_delimiters(separator, decimal)
        headers, rows = self._decode_and_parse(raw_bytes, separator, decimal, min_rows=1)
        columns_schema, features, excluded_ids, _ = self._infer_columns_and_validate_semantics(
            headers=headers,
            rows=rows,
            target_column=target_column,
            decimal=decimal,
            identifier_columns=DEFAULT_IDENTIFIER_NAMES,
        )
        return DatasetPreviewResponse(
            filename_sanitized=self.sanitize_filename(filename),
            separator=separator,
            decimal=decimal,
            row_count_sampled=min(len(rows), preview_limit),
            column_count=len(headers),
            columns=columns_schema,
            feature_columns=features,
            excluded_identifier_columns=excluded_ids,
            preview_rows=rows[:preview_limit],
        )

    def import_csv(
        self,
        raw_bytes: bytes,
        filename: str | None,
        owner_sub: str,
        dataset_name: str,
        target_column: str,
        separator: str = ",",
        decimal: str = ".",
        dictionary_bytes: bytes | None = None,
    ) -> DatasetImportResponse:
        """Valida todo el CSV de forma atomica, guarda en ruta UUID y registra en PostgreSQL."""
        if self._repository is None:
            raise RuntimeError("DatasetRepository requerido para importar.")

        self._validate_delimiters(separator, decimal)
        headers, rows = self._decode_and_parse(raw_bytes, separator, decimal, min_rows=20)

        dictionary_data: dict[str, Any] | None = None
        identifier_cols = set(DEFAULT_IDENTIFIER_NAMES)
        if dictionary_bytes is not None:
            try:
                dictionary_data = json.loads(dictionary_bytes.decode("utf-8"))
                for id_col in dictionary_data.get("identifier_columns", []):
                    identifier_cols.add(str(id_col))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise DatasetValidationError("El diccionario adjunto no es un JSON UTF-8 valido.") from exc

        columns_schema, features, excluded_ids, missing_counts = (
            self._infer_columns_and_validate_semantics(
                headers=headers,
                rows=rows,
                target_column=target_column,
                decimal=decimal,
                identifier_columns=identifier_cols,
            )
        )

        storage_root = self._settings.storage_root.resolve()
        datasets_dir = (storage_root / "datasets").resolve()
        if not datasets_dir.is_relative_to(storage_root):
            raise DatasetValidationError("Ruta de almacenamiento invalida.", status_code=500)
        datasets_dir.mkdir(parents=True, exist_ok=True)

        dataset_uuid = uuid4()
        storage_key = f"datasets/{dataset_uuid.hex}.csv"
        target_path = (storage_root / storage_key).resolve()
        if not target_path.is_relative_to(datasets_dir):
            raise DatasetValidationError("Ruta interna fuera del directorio permitido.", status_code=500)

        sha256_hex = hashlib.sha256(raw_bytes).hexdigest()
        safe_name = self.sanitize_filename(filename)

        # Escritura atomica y limpieza si falla la base de datos
        now = utc_now()
        target_path.write_bytes(raw_bytes)
        try:
            record = Dataset(
                id=dataset_uuid,
                owner_sub=owner_sub,
                name=dataset_name.strip() or safe_name,
                original_filename=safe_name,
                storage_key=storage_key,
                sha256=sha256_hex,
                target_column=target_column,
                row_count=len(rows),
                column_count=len(headers),
                status="validated",
                created_at=now,
                updated_at=now,
                schema_json={
                    "separator": separator,
                    "decimal": decimal,
                    "columns": [c.model_dump() for c in columns_schema],
                    "feature_columns": features,
                    "excluded_identifier_columns": excluded_ids,
                    "dictionary": dictionary_data,
                },
            )
            saved = self._repository.create(record)
        except Exception:
            if target_path.exists():
                target_path.unlink()
            raise

        logger.info("Dataset %s importado (%d filas, %d columnas)", saved.id, saved.row_count, saved.column_count)

        return DatasetImportResponse(
            dataset=DatasetReadResponse.model_validate(saved),
            feature_columns=features,
            excluded_identifier_columns=excluded_ids,
            missing_counts=missing_counts,
            dictionary_attached=dictionary_data is not None,
        )
