"""Thread-safe append-only JSONL interaction logger (D5) for SlackBot.

Never logs tokens, secrets, passwords, or full evidence text.
Any I/O error is swallowed silently so logging can never break a Slack reply.
"""
from __future__ import annotations

import hashlib
import json
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_LOG_PATH = ROOT / "logs" / "interaction_d5.jsonl"
CACHE_SIGNAL_PATH = ROOT / "data" / "cache_invalidation.json"
MAX_LOG_BYTES = 5 * 1024 * 1024
_WRITE_LOCK = threading.Lock()


def _read_kb_version() -> Any:
    try:
        if CACHE_SIGNAL_PATH.exists():
            return int(json.loads(CACHE_SIGNAL_PATH.read_text(encoding="utf-8")).get("kb_version", 0))
    except Exception:
        return None
    return None


def _hash_event_id(raw_event_id: str) -> str:
    return hashlib.sha256(str(raw_event_id or "").encode("utf-8")).hexdigest()[:16]


def log_interaction(
    *,
    event_id: str = "",
    route: str = "standard",
    question: str = "",
    evidence_ids: Optional[list[str]] = None,
    abstained: bool = False,
    status: str = "ok",
    timings_ms: Optional[dict[str, float]] = None,
    total_ms: float = 0.0,
    kb_version: Any = None,
    log_path: Optional[Path] = None,
) -> bool:
    """Append one compact UTF-8 JSONL entry safely across threads. Returns True on write success."""
    target = Path(log_path) if log_path is not None else DEFAULT_LOG_PATH
    safe_route = route if route in ("fastpath", "pair_check", "standard", "internal_policy") else "standard"
    safe_status = status if status in ("ok", "abstain", "error") else "ok"
    record = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "event_id_hash": _hash_event_id(event_id),
        "route": safe_route,
        "question": str(question or "")[:500],
        "evidence_ids": [str(x) for x in (evidence_ids or [])],
        "abstained": bool(abstained),
        "status": safe_status,
        "timings_ms": {k: round(float(v), 1) for k, v in (timings_ms or {}).items()},
        "total_ms": round(float(total_ms), 1),
        "kb_version": kb_version if kb_version is not None else _read_kb_version(),
    }
    line = json.dumps(record, ensure_ascii=False) + "\n"
    try:
        with _WRITE_LOCK:
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists() and target.stat().st_size >= MAX_LOG_BYTES:
                backup = target.with_suffix(target.suffix + ".1")
                if backup.exists():
                    backup.unlink()
                target.replace(backup)
            with target.open("a", encoding="utf-8") as f:
                f.write(line)
        return True
    except Exception:
        return False
