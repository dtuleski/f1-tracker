"""Results files (component C7, BR-120, BR-121).

One JSON file per finished session in ``data/results/``. File names are made
by the app from the session start time and type, never from user input
(NFR-S3).
"""

from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path

from .models import SessionResult
from .serialization import result_from_dict, result_to_dict


class ResultsStore:
    def __init__(self, directory: Path) -> None:
        self.directory = Path(directory)

    def _file_name(self, result: SessionResult) -> str:
        try:
            stamp = datetime.fromisoformat(result.started_at).strftime("%Y-%m-%d_%H-%M-%S")
        except ValueError:
            stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        return f"{stamp}_{result.session_type.value}"

    def save(self, result: SessionResult) -> Path:
        """Write the result and return its path. Never overwrites an existing file."""
        self.directory.mkdir(parents=True, exist_ok=True)
        base = self._file_name(result)
        path = self.directory / f"{base}.json"
        n = 2
        while path.exists():
            path = self.directory / f"{base}_{n}.json"
            n += 1
        tmp = path.with_suffix(".json.tmp")
        with tmp.open("w", encoding="utf-8") as f:
            json.dump(result_to_dict(result), f, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
        return path

    def load(self, path: Path) -> SessionResult:
        with Path(path).open("r", encoding="utf-8") as f:
            return result_from_dict(json.load(f))

    def list_results(self) -> list[Path]:
        """Saved result files, newest first."""
        if not self.directory.exists():
            return []
        return sorted(self.directory.glob("*.json"), reverse=True)
