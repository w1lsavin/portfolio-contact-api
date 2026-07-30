"""Tracks simple in-memory counters and persists them to a JSON file."""

import json
import threading
from pathlib import Path

from app.logger import get_logger
from app.schemas.common import MetricsResponse

logger = get_logger(__name__)

COUNTER_KEYS = (
    "total_requests",
    "successful_requests",
    "validation_errors",
    "ai_calls",
    "ai_failures",
)


class MetricsService:
    """Thread-safe counters for basic API usage statistics."""

    def __init__(self, storage_path: Path) -> None:
        self._storage_path = storage_path
        self._lock = threading.Lock()
        self._counters = self._load()

    def increment(self, key: str) -> None:
        if key not in COUNTER_KEYS:
            raise ValueError(f"Unknown metric key: {key}")
        with self._lock:
            self._counters[key] += 1
            self._save()

    def snapshot(self) -> MetricsResponse:
        with self._lock:
            return MetricsResponse(**self._counters)

    def _load(self) -> dict[str, int]:
        try:
            with self._storage_path.open("r", encoding="utf-8") as file:
                data = json.load(file)
                return {key: int(data.get(key, 0)) for key in COUNTER_KEYS}
        except (FileNotFoundError, json.JSONDecodeError):
            return {key: 0 for key in COUNTER_KEYS}

    def _save(self) -> None:
        self._storage_path.parent.mkdir(parents=True, exist_ok=True)
        with self._storage_path.open("w", encoding="utf-8") as file:
            json.dump(self._counters, file, indent=2)
