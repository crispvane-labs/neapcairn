#!/usr/bin/env python3
"""Optional read-only external-sources & macOS Apple Messages ingestion hook for NeapCairn.

1. Reads any user-dropped .md/.txt/.json/.csv exports in external_sources/
   (e.g., WhatsApp/Signal exports, device health/screen-time exports).
2. Optionally queries ~/Library/Messages/chat.db in strict SQLite read-only mode
   (?mode=ro&immutable=1) for rolling 30-day message volume & excerpts if macOS
   Full Disk Access is available; gracefully skips without error otherwise.
"""

from __future__ import annotations

import json
import os
import sqlite3
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

PROJECT_DIR = Path(__file__).resolve().parent
EXTERNAL_DIR = PROJECT_DIR / "external_sources"
OUTPUT_PATH = PROJECT_DIR / "data" / "external_sources_summary.json"
MESSAGES_DB = Path.home() / "Library" / "Messages" / "chat.db"

APPLE_EPOCH = datetime(2001, 1, 1, tzinfo=timezone.utc)
ALLOWED_EXT = {".md", ".txt", ".json", ".csv"}
MAX_EXCERPT = 1500


def read_dropped_exports() -> list[dict[str, Any]]:
    EXTERNAL_DIR.mkdir(parents=True, exist_ok=True)
    items: list[dict[str, Any]] = []
    for fpath in sorted(EXTERNAL_DIR.rglob("*")):
        if not fpath.is_file():
            continue
        if fpath.name.startswith(".") or fpath.name == "README.md":
            continue
        if fpath.suffix.lower() not in ALLOWED_EXT:
            continue
        try:
            st = fpath.stat()
            if st.st_size == 0:
                continue
            text = fpath.read_text(encoding="utf-8", errors="replace")
            items.append(
                {
                    "rel_path": str(fpath.relative_to(EXTERNAL_DIR)),
                    "mtime_utc": datetime.fromtimestamp(st.st_mtime, tz=timezone.utc).isoformat(),
                    "size_bytes": st.st_size,
                    "excerpt": text[:MAX_EXCERPT],
                }
            )
        except OSError:
            continue
    return items[:40]


def read_apple_messages_readonly(days: int = 30) -> dict[str, Any]:
    result: dict[str, Any] = {
        "status": "not_checked",
        "window_days": days,
        "total_messages_in_window": 0,
        "top_handles": {},
        "sample_recent_messages": [],
    }
    if not MESSAGES_DB.exists():
        result["status"] = "skipped_db_not_found"
        return result

    if not os.access(MESSAGES_DB, os.R_OK):
        result["status"] = "skipped_no_full_disk_access"
        return result

    cutoff_dt = datetime.now(timezone.utc) - timedelta(days=days)
    cutoff_ns = int((cutoff_dt - APPLE_EPOCH).total_seconds() * 1_000_000_000)

    uri = f"file:{MESSAGES_DB}?mode=ro&immutable=1"
    try:
        conn = sqlite3.connect(uri, uri=True, timeout=3.0)
        cur = conn.cursor()
        cur.execute(
            """
            SELECT m.date, m.is_from_me, COALESCE(h.id, 'unknown') AS handle_id, m.text
            FROM message m
            LEFT JOIN handle h ON m.handle_id = h.ROWID
            WHERE m.date >= ? AND m.text IS NOT NULL AND LENGTH(TRIM(m.text)) > 0
            ORDER BY m.date DESC
            LIMIT 250
            """,
            (cutoff_ns,),
        )
        rows = cur.fetchall()
        conn.close()
    except (sqlite3.Error, OSError) as exc:
        result["status"] = f"skipped_unreadable: {type(exc).__name__}"
        return result

    handle_counts: Counter[str] = Counter()
    samples: list[dict[str, Any]] = []
    for raw_date, is_from_me, handle_id, text in rows:
        handle_counts[handle_id] += 1
        if len(samples) < 40:
            try:
                ts = APPLE_EPOCH + timedelta(seconds=(raw_date / 1_000_000_000))
                ts_iso = ts.isoformat()
            except Exception:
                ts_iso = None
            samples.append(
                {
                    "timestamp_utc": ts_iso,
                    "direction": "outgoing" if is_from_me else "incoming",
                    "handle": handle_id,
                    "text": str(text)[:400],
                }
            )

    result["status"] = "ok"
    result["total_messages_in_window"] = len(rows)
    result["top_handles"] = dict(handle_counts.most_common(15))
    result["sample_recent_messages"] = samples
    return result


def main() -> int:
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    summary = {
        "computed_at_utc": datetime.now(timezone.utc).isoformat(),
        "external_dir": str(EXTERNAL_DIR),
        "dropped_exports_count": 0,
        "dropped_exports": [],
        "apple_messages": read_apple_messages_readonly(30),
    }
    exports = read_dropped_exports()
    summary["dropped_exports_count"] = len(exports)
    summary["dropped_exports"] = exports

    OUTPUT_PATH.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
