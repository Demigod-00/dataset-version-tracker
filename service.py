import asyncio
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from analyzer import analyze_bytes
from audit import AuditLog
from config import settings
from models import CompareResult, DatasetDetail, DatasetSummary, RestoreResponse, VersionSummary
from storage import StorageService
from utils import audit_action, sha256_bytes, slugify


class DatasetService:
    def __init__(self, storage: StorageService):
        self.storage = storage
        self.audit = AuditLog(storage.root)

    @audit_action("create_version")
    async def create_version(self, filename: str, data: bytes, dataset_id: str | None = None) -> VersionSummary:
        if not data:
            raise ValueError("Uploaded file is empty")
        if len(data) > settings.max_file_size_mb * 1024 * 1024:
            raise ValueError(f"File exceeds {settings.max_file_size_mb} MB limit")

        suffix = Path(filename).suffix.lower()
        if suffix not in settings.allowed_extensions:
            raise ValueError(f"Unsupported extension: {suffix}")

        analysis = await asyncio.to_thread(analyze_bytes, filename, data)
        digest = sha256_bytes(data)
        now = datetime.now(timezone.utc)

        if dataset_id is None:
            dataset_id = f"{slugify(Path(filename).stem)[:30]}-{uuid4().hex[:8]}"

        dataset = self.storage.index["datasets"].setdefault(
            dataset_id,
            {
                "dataset_id": dataset_id,
                "name": Path(filename).name,
                "current_version": 0,
                "versions": [],
                "created_at": now.isoformat(),
                "updated_at": now.isoformat(),
            },
        )

        version = len(dataset["versions"]) + 1
        path = await self.storage.save_version_file(dataset_id, version, Path(filename).name, data)

        record = {
            "dataset_id": dataset_id,
            "version": version,
            "filename": Path(filename).name,
            "path": str(path),
            "size_bytes": len(data),
            "sha256": digest,
            "rows": analysis.get("rows"),
            "columns": analysis.get("columns"),
            "column_names": analysis.get("column_names", []),
            "missing_values": analysis.get("missing_values", {}),
            "column_types": analysis.get("column_types", {}),
            "created_at": now.isoformat(),
        }
        dataset["versions"].append(record)
        dataset["current_version"] = version
        dataset["updated_at"] = now.isoformat()
        await self.storage.save_index()
        self.audit.record("version_created", dataset_id, {"version": version, "filename": Path(filename).name, "sha256": digest})
        return VersionSummary(**record)

    def list_datasets(self, search: str | None = None) -> list[DatasetSummary]:
        datasets = list(self.storage.index["datasets"].values())
        if search:
            needle = search.lower()
            datasets = [d for d in datasets if needle in d["name"].lower()]
        return [
            DatasetSummary(
                dataset_id=d["dataset_id"],
                name=d["name"],
                current_version=d["current_version"],
                versions=len(d["versions"]),
                file_type=Path(d["name"]).suffix.lower().lstrip("."),
                latest_size_bytes=d["versions"][-1]["size_bytes"],
                latest_hash=d["versions"][-1]["sha256"],
                created_at=d["created_at"],
                updated_at=d["updated_at"],
            )
            for d in datasets
        ]

    def get_dataset(self, dataset_id: str) -> DatasetDetail:
        dataset = self.storage.index["datasets"].get(dataset_id)
        if not dataset:
            raise KeyError("Dataset not found")
        versions = [VersionSummary(**v) for v in dataset["versions"]]
        latest = dataset["versions"][-1]
        return DatasetDetail(
            dataset_id=dataset["dataset_id"],
            name=dataset["name"],
            current_version=dataset["current_version"],
            versions=len(versions),
            file_type=Path(dataset["name"]).suffix.lower().lstrip("."),
            latest_size_bytes=latest["size_bytes"],
            latest_hash=latest["sha256"],
            created_at=dataset["created_at"],
            updated_at=dataset["updated_at"],
            versions_data=versions,
        )

    def compare(self, dataset_id: str, from_version: int, to_version: int) -> CompareResult:
        dataset = self.storage.index["datasets"].get(dataset_id)
        if not dataset:
            raise KeyError("Dataset not found")

        versions = {v["version"]: v for v in dataset["versions"]}
        if from_version not in versions or to_version not in versions:
            raise KeyError("Version not found")

        before, after = versions[from_version], versions[to_version]
        before_cols, after_cols = set(before["column_names"]), set(after["column_names"])

        changed = {}
        shared = before_cols & after_cols
        for col in shared:
            old = before.get("column_types", {}).get(col, "unknown")
            new = after.get("column_types", {}).get(col, "unknown")
            if old != new:
                changed[col] = {"before": old, "after": new}

        return CompareResult(
            dataset_id=dataset_id,
            from_version=from_version,
            to_version=to_version,
            rows_before=before.get("rows"),
            rows_after=after.get("rows"),
            row_delta=(
                after.get("rows") - before.get("rows")
                if before.get("rows") is not None and after.get("rows") is not None
                else None
            ),
            columns_added=sorted(after_cols - before_cols),
            columns_removed=sorted(before_cols - after_cols),
            columns_changed=changed,
            missing_values_before=before.get("missing_values", {}),
            missing_values_after=after.get("missing_values", {}),
        )

    async def restore(self, dataset_id: str, version: int) -> RestoreResponse:
        _, new_version = await self.storage.restore(dataset_id, version)
        self.audit.record("version_restored", dataset_id, {"restored_version": version, "new_version": new_version})
        return RestoreResponse(
            dataset_id=dataset_id,
            restored_version=version,
            new_version=new_version,
            message=f"Version {version} restored as new version {new_version}.",
        )
