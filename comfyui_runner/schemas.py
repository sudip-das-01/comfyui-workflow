from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class JobStatus:
    job_id: str
    status: str
    created_at: str = field(default_factory=now_iso)
    started_at: str | None = None
    finished_at: str | None = None
    error: str | None = None
    outputs: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "job_id": self.job_id,
            "status": self.status,
            "created_at": self.created_at,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "error": self.error,
            "outputs": self.outputs,
            "metadata": self.metadata,
        }


@dataclass(frozen=True)
class JobPaths:
    """Layout under ``jobs/<job_id>/``.

    ``workflow/`` holds CLI inputs (original basenames), extracted ``models/``, patched JSON, and row logs.
    """

    root: Path
    input_dir: Path
    output_dir: Path
    workflow_dir: Path
    meta_file: Path
    workflow_uploaded: Path
    zip_uploaded: Path
    patched_workflow: Path
