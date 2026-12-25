"""Re-index job queue worker (re-chunk + re-embed) with explicit state transitions."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Optional

JOBS_PATH = Path(__file__).resolve().parents[2] / "data" / "admin_reindex_jobs.json"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load_jobs(path: Path) -> dict[str, dict[str, Any]]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_jobs(path: Path, jobs: dict[str, dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(jobs, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def default_chunk_fn(text: str, max_chars: int = 800) -> list[str]:
    clean = (text or "").strip()
    if not clean:
        return []
    return [clean[i : i + max_chars] for i in range(0, len(clean), max_chars)]


def enqueue_reindex_job(doc_id: str, path: Optional[Path] = None) -> dict[str, Any]:
    jp = path or JOBS_PATH
    jobs = _load_jobs(jp)
    job = {
        "doc_id": str(doc_id),
        "status": "queued",
        "chunks": 0,
        "error": None,
        "updated_at": _now_iso(),
    }
    jobs[str(doc_id)] = job
    _save_jobs(jp, jobs)
    return job


def process_reindex_job(
    doc_id: str,
    content: str,
    *,
    chunk_fn: Callable[[str], list[str]] = default_chunk_fn,
    embed_fn: Optional[Callable[[list[str]], list[list[float]]]] = None,
    path: Optional[Path] = None,
) -> dict[str, Any]:
    """Process one document re-index job: queued -> processing -> completed | failed."""
    jp = path or JOBS_PATH
    jobs = _load_jobs(jp)
    key = str(doc_id)
    jobs[key] = {"doc_id": key, "status": "processing", "chunks": 0, "error": None, "updated_at": _now_iso()}
    _save_jobs(jp, jobs)
    try:
        chunks = chunk_fn(content)
        if embed_fn is not None and chunks:
            _ = embed_fn(chunks)
        jobs[key] = {
            "doc_id": key,
            "status": "completed",
            "chunks": len(chunks),
            "error": None,
            "updated_at": _now_iso(),
        }
    except Exception as exc:
        jobs[key] = {
            "doc_id": key,
            "status": "failed",
            "chunks": 0,
            "error": str(exc),
            "updated_at": _now_iso(),
        }
    _save_jobs(jp, jobs)
    return jobs[key]


def get_reindex_job(doc_id: str, path: Optional[Path] = None) -> Optional[dict[str, Any]]:
    return _load_jobs(path or JOBS_PATH).get(str(doc_id))
