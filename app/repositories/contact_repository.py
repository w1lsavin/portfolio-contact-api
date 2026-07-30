"""Persists contact submissions to a JSON file on disk.

A real production system would likely use a database here, but for this
project's scope a single append-only JSON file is simpler, dependency-free,
and easy to inspect during development.
"""

import json
import threading
from pathlib import Path
from typing import Any

from app.logger import get_logger

logger = get_logger(__name__)


class ContactRepository:
    """Reads and writes contact submissions to a JSON file."""

    def __init__(self, storage_path: Path) -> None:
        self._storage_path = storage_path
        self._lock = threading.Lock()
        self._storage_path.parent.mkdir(parents=True, exist_ok=True)
        if not self._storage_path.exists():
            self._write_all([])

    def save(self, record: dict[str, Any]) -> None:
        """Append a single contact record to the storage file."""
        with self._lock:
            records = self._read_all()
            records.append(record)
            self._write_all(records)
        logger.info("Contact submission %s persisted to %s", record.get("id"), self._storage_path.name)

    def _read_all(self) -> list[dict[str, Any]]:
        try:
            with self._storage_path.open("r", encoding="utf-8") as file:
                return json.load(file)
        except (FileNotFoundError, json.JSONDecodeError):
            return []

    def _write_all(self, records: list[dict[str, Any]]) -> None:
        with self._storage_path.open("w", encoding="utf-8") as file:
            json.dump(records, file, indent=2, default=str)
