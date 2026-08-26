from datetime import datetime
from pydantic import BaseModel, Field


class DatasetSummary(BaseModel):
    dataset_id: str
    name: str
    current_version: int
    versions: int
    file_type: str
    latest_size_bytes: int
    latest_hash: str
    created_at: datetime
    updated_at: datetime


class VersionSummary(BaseModel):
    dataset_id: str | None = None
    version: int
    filename: str
    size_bytes: int
    sha256: str
    rows: int | None = None
    columns: int | None = None
    column_names: list[str] = Field(default_factory=list)
    created_at: datetime


class DatasetDetail(DatasetSummary):
    versions_data: list[VersionSummary] = Field(default_factory=list)


class CompareResult(BaseModel):
    dataset_id: str
    from_version: int
    to_version: int
    rows_before: int | None
    rows_after: int | None
    row_delta: int | None
    columns_added: list[str]
    columns_removed: list[str]
    columns_changed: dict[str, dict[str, str]]
    missing_values_before: dict[str, int]
    missing_values_after: dict[str, int]


class RestoreResponse(BaseModel):
    dataset_id: str
    restored_version: int
    new_version: int
    message: str


class HealthResponse(BaseModel):
    status: str
    app: str
    version: str


class AuditEvent(BaseModel):
    timestamp: datetime
    action: str
    dataset_id: str | None = None
    details: dict = Field(default_factory=dict)
