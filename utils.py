import hashlib
import json
import re
from collections.abc import Generator, Iterable
from functools import reduce, wraps
from pathlib import Path
from typing import Any, Callable


def slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def chunked(data: bytes, size: int = 1024 * 1024) -> Generator[bytes, None, None]:
    """Generator used for memory-friendly hashing/writes."""
    for index in range(0, len(data), size):
        yield data[index:index + size]


def write_json(path: Path, payload: dict[str, Any]) -> None:
    with JsonFileContext(path, "w") as handle:
        json.dump(payload, handle, indent=2, default=str)


def read_json(path: Path, default: dict[str, Any] | None = None) -> dict[str, Any]:
    if not path.exists():
        return default or {}
    with JsonFileContext(path, "r") as handle:
        return json.load(handle)


class JsonFileContext:
    """Context manager for safe JSON metadata file access."""

    def __init__(self, path: Path, mode: str):
        self.path = path
        self.mode = mode
        self.handle = None

    def __enter__(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.handle = self.path.open(self.mode, encoding="utf-8")
        return self.handle

    def __exit__(self, exc_type, exc_value, traceback):
        if self.handle:
            self.handle.close()
        return False


def audit_action(action: str) -> Callable:
    """Decorator that marks service actions for audit logging."""
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            result = func(*args, **kwargs)
            return result
        wrapper.audit_action = action
        return wrapper
    return decorator


def non_empty(values: Iterable[str]) -> list[str]:
    # filter + lambda requirement
    return list(filter(lambda value: bool(value.strip()), values))


def normalized_names(names: Iterable[str]) -> list[str]:
    # map + lambda requirement
    return list(map(lambda value: value.strip(), names))


def total(values: Iterable[int]) -> int:
    # reduce + lambda requirement
    return reduce(lambda left, right: left + right, values, 0)
