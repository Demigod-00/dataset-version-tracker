import asyncio
import json
from pathlib import Path
from typing import Any

from models import VersionSummary
from utils import read_json, write_json


class StorageService:
    def __init__(self, root: Path):
        self.root = root
        self.index_path = root / "index.json"
        self.index: dict[str, Any] = read_json(self.index_path, {"datasets": {}})

    async def save_index(self) -> None:
        await asyncio.to_thread(write_json, self.index_path, self.index)

    def dataset_dir(self, dataset_id: str) -> Path:
        path = self.root / "versions" / dataset_id
        path.mkdir(parents=True, exist_ok=True)
        return path

    async def save_version_file(self, dataset_id: str, version: int, filename: str, data: bytes) -> Path:
        path = self.dataset_dir(dataset_id) / f"v{version}_{filename}"
        await asyncio.to_thread(path.write_bytes, data)
        return path

    def get_version_path(self, dataset_id: str, version: int) -> Path:
        dataset = self.index["datasets"].get(dataset_id)
        if not dataset:
            raise KeyError("Dataset not found")
        version_data = next((v for v in dataset["versions"] if v["version"] == version), None)
        if not version_data:
            raise KeyError("Version not found")
        return Path(version_data["path"])

    async def restore(self, dataset_id: str, version: int) -> tuple[Path, int]:
        dataset = self.index["datasets"].get(dataset_id)
        if not dataset:
            raise KeyError("Dataset not found")
        version_data = next((v for v in dataset["versions"] if v["version"] == version), None)
        if not version_data:
            raise KeyError("Version not found")
        source = Path(version_data["path"])
        new_version = len(dataset["versions"]) + 1
        destination = await self.save_version_file(
            dataset_id, new_version, Path(version_data["filename"]).name, await asyncio.to_thread(source.read_bytes)
        )
        new_record = dict(version_data)
        new_record["version"] = new_version
        new_record["path"] = str(destination)
        dataset["versions"].append(new_record)
        dataset["current_version"] = new_version
        await self.save_index()
        return destination, new_version
