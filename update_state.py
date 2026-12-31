#!/usr/bin/env python3
"""Update state.json watermark after a successful NeapCairn fortnightly review run."""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent
STATE_PATH = PROJECT_DIR / "state.json"
PREFLIGHT_PATH = PROJECT_DIR / "data" / "preflight_and_corpus_summary.json"


def main() -> int:
    state = json.loads(STATE_PATH.read_text(encoding="utf-8")) if STATE_PATH.is_file() else {}
    preflight = json.loads(PREFLIGHT_PATH.read_text(encoding="utf-8")) if PREFLIGHT_PATH.is_file() else {}

    if preflight.get("preflight_ok"):
        state["last_completed_run_utc"] = preflight.get("run_timestamp_utc")
        state["last_run_local_timestamp"] = preflight.get("run_timestamp_local")
        state["last_run_timezone"] = preflight.get("timezone_iana")
        state["last_known_file_count"] = preflight.get("readable_text_files", 0)
        STATE_PATH.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
        print(f"Updated state.json watermark to {state['last_completed_run_utc']}")
        return 0

    print("Skipped state.json watermark update because preflight_ok was false.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
