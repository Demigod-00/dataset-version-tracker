import asyncio
import time
from pathlib import Path

from fastapi import Depends, FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from config import settings
from dependencies import get_storage_root
from models import AuditEvent, CompareResult, DatasetDetail, DatasetSummary, HealthResponse, RestoreResponse, VersionSummary
from audit import AuditLog
from service import DatasetService
from storage import StorageService

BASE_DIR = Path(__file__).resolve().parent

app = FastAPI(
    title=settings.app_name,
    description="Track dataset versions, compare changes, and restore previous snapshots.",
    version=settings.app_version,
    openapi_url="/openapi.json",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.mount("/static", StaticFiles(directory=str(BASE_DIR)), name="static")


def get_storage_service(root: Path = Depends(get_storage_root)) -> StorageService:
    return StorageService(root)


def get_service(storage: StorageService = Depends(get_storage_service)) -> DatasetService:
    return DatasetService(storage)


def get_audit(storage: StorageService = Depends(get_storage_service)) -> AuditLog:
    return AuditLog(storage.root)


@app.middleware("http")
async def request_timer(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    response.headers["X-Process-Time"] = f"{time.perf_counter() - start:.6f}"
    return response


@app.get("/", include_in_schema=False)
async def dashboard():
    return FileResponse(BASE_DIR / "index.html")


@app.get("/health", response_model=HealthResponse)
async def health():
    return HealthResponse(status="healthy", app=settings.app_name, version=settings.app_version)


@app.post("/api/datasets", response_model=VersionSummary, status_code=201)
async def upload_dataset(
    file: UploadFile = File(...),
    dataset_id: str | None = Query(default=None),
    service: DatasetService = Depends(get_service),
):
    try:
        data = await file.read()
        result = await service.create_version(file.filename or "dataset", data, dataset_id)
        return result
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/datasets", response_model=list[DatasetSummary])
async def list_datasets(
    search: str | None = Query(default=None, max_length=100),
    service: DatasetService = Depends(get_service),
):
    return service.list_datasets(search)


@app.get("/api/datasets/{dataset_id}", response_model=DatasetDetail)
async def get_dataset(dataset_id: str, service: DatasetService = Depends(get_service)):
    try:
        return service.get_dataset(dataset_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc).strip("'")) from exc


@app.get("/api/datasets/{dataset_id}/compare", response_model=CompareResult)
async def compare_versions(
    dataset_id: str,
    from_version: int = Query(..., ge=1),
    to_version: int = Query(..., ge=1),
    service: DatasetService = Depends(get_service),
):
    try:
        return await asyncio.to_thread(service.compare, dataset_id, from_version, to_version)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc).strip("'")) from exc


@app.post("/api/datasets/{dataset_id}/restore/{version}", response_model=RestoreResponse)
async def restore_version(
    dataset_id: str,
    version: int,
    service: DatasetService = Depends(get_service),
):
    if version < 1:
        raise HTTPException(status_code=422, detail="Version must be positive")
    try:
        return await service.restore(dataset_id, version)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc).strip("'")) from exc


@app.get("/api/datasets/{dataset_id}/download/{version}")
async def download_version(
    dataset_id: str,
    version: int,
    storage: StorageService = Depends(get_storage_service),
):
    try:
        path = storage.get_version_path(dataset_id, version)
        return FileResponse(path=path, filename=Path(path).name)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc).strip("'")) from exc


@app.get("/api/audit", response_model=list[AuditEvent])
async def audit_events(
    dataset_id: str | None = Query(default=None),
    audit: AuditLog = Depends(get_audit),
):
    return audit.list_events(dataset_id)
