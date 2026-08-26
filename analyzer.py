import csv
import io
import json
from pathlib import Path
from typing import Any

from utils import normalized_names, non_empty, total


def analyze_bytes(filename: str, data: bytes) -> dict[str, Any]:
    suffix = Path(filename).suffix.lower()

    if suffix == ".csv":
        return analyze_csv(data)
    if suffix == ".json":
        return analyze_json(data)
    if suffix == ".txt":
        return analyze_text(data)

    raise ValueError("Unsupported file type")


def analyze_csv(data: bytes) -> dict[str, Any]:
    text = data.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))
    columns = normalized_names(reader.fieldnames or [])
    rows = list(reader)

    missing = {
        column: total(1 for row in rows if not str(row.get(column, "") or "").strip())
        for column in columns
    }

    types = {}
    for column in columns:
        values = non_empty(str(row.get(column, "")) for row in rows)
        if values and all(v.replace(".", "", 1).isdigit() for v in values):
            types[column] = "number"
        else:
            types[column] = "string"

    return {
        "rows": len(rows),
        "columns": len(columns),
        "column_names": columns,
        "missing_values": missing,
        "column_types": types,
    }


def analyze_json(data: bytes) -> dict[str, Any]:
    payload = json.loads(data.decode("utf-8"))
    if isinstance(payload, list):
        rows = payload
    elif isinstance(payload, dict):
        rows = payload.get("data", [payload])
    else:
        raise ValueError("JSON must contain an object or array")

    if not rows:
        return {"rows": 0, "columns": 0, "column_names": [], "missing_values": {}, "column_types": {}}

    if not all(isinstance(row, dict) for row in rows):
        raise ValueError("JSON array must contain objects")

    columns = sorted({key for row in rows for key in row.keys()})
    missing = {
        column: total(1 for row in rows if row.get(column) in (None, ""))
        for column in columns
    }
    types = {}
    for column in columns:
        values = [row.get(column) for row in rows if row.get(column) is not None]
        types[column] = type(values[0]).__name__ if values else "unknown"

    return {
        "rows": len(rows),
        "columns": len(columns),
        "column_names": columns,
        "missing_values": missing,
        "column_types": types,
    }


def analyze_text(data: bytes) -> dict[str, Any]:
    lines = data.decode("utf-8-sig").splitlines()
    return {
        "rows": len(lines),
        "columns": 1 if lines else 0,
        "column_names": ["line"],
        "missing_values": {"line": sum(1 for line in lines if not line.strip())},
        "column_types": {"line": "string"},
    }
