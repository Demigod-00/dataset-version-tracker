import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

class AuditLog:
    def __init__(self, root: Path):
        self.path = root / "audit.jsonl"
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def record(self, action: str, dataset_id: str | None = None, details: dict[str, Any] | None = None):
        event = {"timestamp": datetime.now(timezone.utc).isoformat(), "action": action, "dataset_id": dataset_id, "details": details or {}}
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(event, default=str) + "\n")

    def list_events(self, dataset_id: str | None = None):
        if not self.path.exists():
            return []
        events = []
        with self.path.open("r", encoding="utf-8") as handle:
            for line in handle:
                if line.strip():
                    event = json.loads(line)
                    if dataset_id is None or event.get("dataset_id") == dataset_id:
                        events.append(event)
        return list(reversed(events))
