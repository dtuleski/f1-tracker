"""App configuration: where data lives and which address to use."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class AppConfig:
    data_dir: Path
    host: str = "127.0.0.1"  # this MacBook only (NFR-S1)
    first_port: int = 8000
    last_port: int = 8010

    @property
    def results_dir(self) -> Path:
        return self.data_dir / "results"

    @property
    def sessions_dir(self) -> Path:
        return self.data_dir / "sessions"


def default_config() -> AppConfig:
    """Data in ``<project>/data`` unless F1_TRACKER_DATA points elsewhere."""
    data_dir = Path(os.environ.get("F1_TRACKER_DATA", PROJECT_ROOT / "data"))
    return AppConfig(data_dir=data_dir)
