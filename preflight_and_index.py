#!/usr/bin/env python3
"""Pre-flight check and 100%-corpus deterministic scanner for NeapCairn.

Strictly READ-ONLY against the configured diary folder (set via the
NEAPCAIRN_DIARY_DIR environment variable, defaulting to ~/Documents/Diary).
Writes structured JSON packets and run metadata to this project folder's
data/ and logs/ directories.
"""

from __future__ import annotations

import json
import os
import re
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

DIARY_DIR = Path(os.environ.get("NEAPCAIRN_DIARY_DIR", "~/Documents/Diary")).expanduser()
PROJECT_DIR = Path(__file__).resolve().parent
DATA_DIR = PROJECT_DIR / "data"
LOGS_DIR = PROJECT_DIR / "logs"
STATE_PATH = PROJECT_DIR / "state.json"

ALLOWED_EXTENSIONS = {".md", ".markdown", ".txt", ".csv", ".yaml", ".yml"}
MAX_EXCERPT_CHARS = 1800
MAX_FULL_ENTRIES_IN_PACKET = 120

SECURITY_LEGAL_PATTERNS = re.compile(
    r"\b("
    r"subpoena|lawsuit|litigation|solicitor|barrister|lawyer|tribunal|court\s+order|"
    r"formal\s+notice|legal\s+notice|cease\s+and\s+desist|eviction|fine\s+notice|"
    r"copyright\s+infringement|trademark\s+dispute|unresolved\s+dispute|"
    r"data\s+breach|leaked\s+password|leaked\s+key|compromised\s+account|"
    r"unauthorized\s+access|unauthorised\s+access|phishing|scam|fraud|identity\s+theft|"
    r"credit\s+card\s+fraud|tax\s+audit|police\s+report|intervention\s+order|"
    r"imminent\s+deadline|overdue\s+notice|debt\s+collector|chargeback"
    r")\b",
    re.IGNORECASE,
)

HEALTH_SAFETY_PATTERNS = re.compile(
    r"\b("
    r"insomnia|slept\s+\d+\s*(?:h|hr|hrs|hours)|sleep\s+loss|sleep\s+deprived|"
    r"skipped\s+meal|fasting|binge|nausea|chest\s+pain|migraine|dizzy|dizziness|"
    r"exhausted|exhaustion|burnout|panic\s+attack|blood\s+pressure|heart\s+rate|"
    r"injury|fell\s+down|car\s+accident|near\s+miss|fire\s+hazard|electrical\s+hazard|"
    r"mold|mould|gas\s+leak|medication|dosage|hospital|emergency\s+room|gp\s+visit|"
    r"symptoms?|weight\s+loss|weight\s+gain"
    r")\b",
    re.IGNORECASE,
)

RELATIONSHIP_FRICTION_PATTERNS = re.compile(
    r"\b("
    r"missed\s+commitment|broke\s+promise|crossed\s+boundary|boundary\s+crossing|"
    r"borrowed\s+money|asked\s+for\s+money|financial\s+request|argument|conflict|"
    r"cancelled\s+last\s+minute|canceled\s+last\s+minute|ignored\s+message|hostile|"
    r"disrespect|let\s+down|unreliable|gaslight|manipulat|guilt\s+trip"
    r")\b",
    re.IGNORECASE,
)

LIFESPAN_DOMAIN_PATTERNS: dict[str, re.Pattern[str]] = {
    "mental_emotional_cognitive": re.compile(
        r"\b(anxious|anxiety|stressed|stress|overwhelmed|burnout|depressed|mood|focus|brain\s+fog|memory|rumination|calm|resilient|clarity)\b",
        re.IGNORECASE,
    ),
    "relationships_family_belonging": re.compile(
        r"\b(family|friend|partner|parent|mother|father|sibling|mentor|community|lonely|loneliness|isolated|supportive|grateful\s+for|caregiving)\b",
        re.IGNORECASE,
    ),
    "growth_learning_mastery": re.compile(
        r"\b(learned|learning|studied|course|book|skill|mastery|practice|habit|discipline|plateau|breakthrough|research)\b",
        re.IGNORECASE,
    ),
    "purpose_values_meaning": re.compile(
        r"\b(purpose|values|meaning|integrity|ethics|ethical|principles|calling|direction|philosophy|spiritual|fulfilling|aligned)\b",
        re.IGNORECASE,
    ),
    "creativity_play_rest_joy": re.compile(
        r"\b(hobby|creative|art|music|travel|holiday|vacation|play|fun|joy|laugh|rest|restorative|leisure|novelty|painting|writing)\b",
        re.IGNORECASE,
    ),
    "time_attention_digital_hygiene": re.compile(
        r"\b(screen\s+time|distracted|distraction|doomscroll|deep\s+work|calendar\s+overload|time\s+management|procrastinat|notifications|busywork)\b",
        re.IGNORECASE,
    ),
    "physical_environment_living_space": re.compile(
        r"\b(home|apartment|house|ergonomic|clutter|noise|air\s+quality|lighting|commute|neighborhood|neighbourhood|park|nature|outdoors|desk)\b",
        re.IGNORECASE,
    ),
    "community_reputation_civic": re.compile(
        r"\b(volunteer|volunteering|charity|donat|civic|reputation|public\s+trust|mentor|helping\s+others|contribution|community\s+event)\b",
        re.IGNORECASE,
    ),
    "transitions_aging_legacy": re.compile(
        r"\b(retire|retirement|estate|will|advance\s+directive|legacy|relocat|moving\s+house|career\s+pivot|milestone|aging|longevity|independence)\b",
        re.IGNORECASE,
    ),
}


def detect_local_timezone() -> tuple[str, str, ZoneInfo]:
    """Detect the host machine's live IANA timezone (adapts when travelling)."""
    tz_name = os.environ.get("TZ", "").strip()
    if not tz_name or tz_name == "Local":
        try:
            resolved = os.path.realpath("/etc/localtime")
            if "zoneinfo/" in resolved:
                tz_name = resolved.split("zoneinfo/", 1)[1]
        except OSError:
            tz_name = ""
    if not tz_name:
        tz_name = os.environ.get("NEAPCAIRN_FALLBACK_TZ", "UTC").strip() or "UTC"
    try:
        zi = ZoneInfo(tz_name)
    except Exception:
        tz_name = "UTC"
        zi = ZoneInfo("UTC")
    city = tz_name.split("/")[-1].replace("_", " ")
    return tz_name, city, zi


def load_state() -> dict[str, Any]:
    if not STATE_PATH.is_file():
        return {"dismissed_watch_items": [], "last_completed_run_utc": None}
    try:
        return json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {"dismissed_watch_items": [], "last_completed_run_utc": None}


def is_dismissed(text: str, dismissed_items: list[dict[str, Any]]) -> bool:
    lower = text.lower()
    for item in dismissed_items:
        pat = str(item.get("pattern", "")).strip().lower()
        if pat and pat in lower:
            return True
    return False


def main() -> int:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    LOGS_DIR.mkdir(parents=True, exist_ok=True)

    tz_name, city, zi = detect_local_timezone()
    now_utc = datetime.now(timezone.utc)
    now_local = now_utc.astimezone(zi)
    state = load_state()
    dismissed_items = state.get("dismissed_watch_items", []) or []

    last_run_utc: datetime | None = None
    if state.get("last_completed_run_utc"):
        try:
            last_run_utc = datetime.fromisoformat(state["last_completed_run_utc"])
        except ValueError:
            last_run_utc = None

    cutoff_14d = now_utc - timedelta(days=14)
    cutoff_30d = now_utc - timedelta(days=30)
    incremental_cutoff = last_run_utc if last_run_utc else cutoff_14d

    preflight: dict[str, Any] = {
        "run_timestamp_local": now_local.isoformat(),
        "run_timestamp_utc": now_utc.isoformat(),
        "timezone_iana": tz_name,
        "city": city,
        "report_filename_slug": now_local.strftime("%Y-%m-%d_%H%M_") + city.replace(" ", "-"),
        "diary_dir": str(DIARY_DIR),
        "folder_mounted_and_readable": False,
        "preflight_ok": False,
        "preflight_error": None,
        "total_files_scanned": 0,
        "readable_text_files": 0,
        "new_or_modified_since_last_run": 0,
        "files_in_rolling_30d": 0,
        "zero_byte_or_placeholder_files": 0,
        "unreadable_files": 0,
        "newest_entry_date_local": None,
        "newest_entry_path": None,
        "days_since_newest_entry": None,
        "journaling_paused_warning": None,
        "category_counts_all_time": {},
        "category_counts_rolling_30d": {},
        "domain_hit_counts_all_time": {},
        "domain_hit_counts_rolling_30d": {},
        "security_legal_hits_all_time": 0,
        "security_legal_hits_rolling_30d": 0,
        "health_safety_hits_rolling_30d": 0,
        "relationship_friction_hits_rolling_30d": 0,
    }

    if not DIARY_DIR.exists() or not DIARY_DIR.is_dir():
        preflight["preflight_error"] = f"Diary folder is missing or unmounted: {DIARY_DIR}"
        (DATA_DIR / "preflight_and_corpus_summary.json").write_text(
            json.dumps(preflight, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps(preflight, indent=2))
        return 2

    try:
        next(os.scandir(DIARY_DIR), None)
        preflight["folder_mounted_and_readable"] = True
    except OSError as exc:
        preflight["preflight_error"] = f"Diary folder is not readable: {exc}"
        (DATA_DIR / "preflight_and_corpus_summary.json").write_text(
            json.dumps(preflight, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps(preflight, indent=2))
        return 2

    cat_all: Counter[str] = Counter()
    cat_30d: Counter[str] = Counter()
    dom_all: Counter[str] = Counter()
    dom_30d: Counter[str] = Counter()

    newest_mtime: float = 0.0
    newest_path: str | None = None

    recent_entries: list[dict[str, Any]] = []
    flagged_security_legal: list[dict[str, Any]] = []
    flagged_health_safety: list[dict[str, Any]] = []
    flagged_relationship: list[dict[str, Any]] = []
    placeholder_samples: list[str] = []
    unreadable_samples: list[str] = []

    for root, dirs, files in os.walk(DIARY_DIR):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        rel_root = os.path.relpath(root, DIARY_DIR)
        top_category = "Root" if rel_root == "." else rel_root.split(os.sep, 1)[0]

        for fname in files:
            if fname.startswith("."):
                continue
            fpath = Path(root) / fname
            if fpath.suffix.lower() not in ALLOWED_EXTENSIONS:
                continue

            preflight["total_files_scanned"] += 1
            try:
                st = fpath.stat()
            except OSError:
                preflight["unreadable_files"] += 1
                if len(unreadable_samples) < 20:
                    unreadable_samples.append(str(fpath.relative_to(DIARY_DIR)))
                continue

            if st.st_size == 0 or (getattr(st, "st_blocks", 1) == 0 and st.st_size > 0):
                preflight["zero_byte_or_placeholder_files"] += 1
                if len(placeholder_samples) < 20:
                    placeholder_samples.append(str(fpath.relative_to(DIARY_DIR)))
                continue

            mtime_utc = datetime.fromtimestamp(st.st_mtime, tz=timezone.utc)
            mtime_local = mtime_utc.astimezone(zi)
            if st.st_mtime > newest_mtime:
                newest_mtime = st.st_mtime
                newest_path = str(fpath.relative_to(DIARY_DIR))

            try:
                text = fpath.read_text(encoding="utf-8", errors="replace")
            except OSError:
                preflight["unreadable_files"] += 1
                if len(unreadable_samples) < 20:
                    unreadable_samples.append(str(fpath.relative_to(DIARY_DIR)))
                continue

            preflight["readable_text_files"] += 1
            cat_all[top_category] += 1

            is_in_30d = mtime_utc >= cutoff_30d
            is_new = mtime_utc >= incremental_cutoff
            if is_in_30d:
                preflight["files_in_rolling_30d"] += 1
                cat_30d[top_category] += 1
            if is_new:
                preflight["new_or_modified_since_last_run"] += 1

            matched_domains: list[str] = []
            for dname, pat in LIFESPAN_DOMAIN_PATTERNS.items():
                if pat.search(text):
                    dom_all[dname] += 1
                    matched_domains.append(dname)
                    if is_in_30d:
                        dom_30d[dname] += 1

            rel_path_str = str(fpath.relative_to(DIARY_DIR))
            sec_matches = SECURITY_LEGAL_PATTERNS.findall(text)
            if sec_matches:
                preflight["security_legal_hits_all_time"] += 1
                if is_in_30d:
                    preflight["security_legal_hits_rolling_30d"] += 1
                if (is_in_30d or is_new) and not is_dismissed(text, dismissed_items):
                    flagged_security_legal.append(
                        {
                            "rel_path": rel_path_str,
                            "category": top_category,
                            "mtime_local": mtime_local.strftime("%Y-%m-%d %H:%M"),
                            "triggers": sorted({m.lower() for m in sec_matches})[:8],
                            "excerpt": text[:MAX_EXCERPT_CHARS],
                        }
                    )

            if is_in_30d:
                hs_matches = HEALTH_SAFETY_PATTERNS.findall(text)
                if hs_matches:
                    preflight["health_safety_hits_rolling_30d"] += 1
                    if not is_dismissed(text, dismissed_items):
                        flagged_health_safety.append(
                            {
                                "rel_path": rel_path_str,
                                "category": top_category,
                                "mtime_local": mtime_local.strftime("%Y-%m-%d %H:%M"),
                                "triggers": sorted({m.lower() for m in hs_matches})[:8],
                                "excerpt": text[:MAX_EXCERPT_CHARS],
                            }
                        )

                rel_matches = RELATIONSHIP_FRICTION_PATTERNS.findall(text)
                if rel_matches:
                    preflight["relationship_friction_hits_rolling_30d"] += 1
                    if not is_dismissed(text, dismissed_items):
                        flagged_relationship.append(
                            {
                                "rel_path": rel_path_str,
                                "category": top_category,
                                "mtime_local": mtime_local.strftime("%Y-%m-%d %H:%M"),
                                "triggers": sorted({m.lower() for m in rel_matches})[:8],
                                "excerpt": text[:MAX_EXCERPT_CHARS],
                            }
                        )

                recent_entries.append(
                    {
                        "rel_path": rel_path_str,
                        "category": top_category,
                        "mtime_local": mtime_local.strftime("%Y-%m-%d %H:%M"),
                        "is_new_since_last_run": is_new,
                        "domains": matched_domains,
                        "excerpt": text[:MAX_EXCERPT_CHARS],
                    }
                )

    if newest_mtime > 0:
        newest_dt_local = datetime.fromtimestamp(newest_mtime, tz=zi)
        days_gap = (now_local.date() - newest_dt_local.date()).days
        preflight["newest_entry_date_local"] = newest_dt_local.isoformat()
        preflight["newest_entry_path"] = newest_path
        preflight["days_since_newest_entry"] = days_gap
        if days_gap >= 14:
            preflight["journaling_paused_warning"] = (
                f"Newest diary entry is {days_gap} days old ({newest_dt_local.date().isoformat()}); "
                "journaling or cloud sync may have paused."
            )

    preflight["category_counts_all_time"] = dict(cat_all.most_common())
    preflight["category_counts_rolling_30d"] = dict(cat_30d.most_common())
    preflight["domain_hit_counts_all_time"] = dict(dom_all.most_common())
    preflight["domain_hit_counts_rolling_30d"] = dict(dom_30d.most_common())
    preflight["placeholder_samples"] = placeholder_samples
    preflight["unreadable_samples"] = unreadable_samples
    preflight["preflight_ok"] = preflight["readable_text_files"] > 0

    recent_entries.sort(key=lambda x: x["mtime_local"], reverse=True)
    flagged_security_legal.sort(key=lambda x: x["mtime_local"], reverse=True)
    flagged_health_safety.sort(key=lambda x: x["mtime_local"], reverse=True)
    flagged_relationship.sort(key=lambda x: x["mtime_local"], reverse=True)

    review_packet = {
        "preflight": preflight,
        "dismissed_watch_items": dismissed_items,
        "flagged_security_legal_30d": flagged_security_legal[:50],
        "flagged_health_safety_30d": flagged_health_safety[:50],
        "flagged_relationship_friction_30d": flagged_relationship[:50],
        "recent_entries_30d_total": len(recent_entries),
        "recent_entries_30d_included": recent_entries[:MAX_FULL_ENTRIES_IN_PACKET],
    }

    (DATA_DIR / "preflight_and_corpus_summary.json").write_text(
        json.dumps(preflight, indent=2) + "\n", encoding="utf-8"
    )
    (DATA_DIR / "review_packet.json").write_text(
        json.dumps(review_packet, indent=2) + "\n", encoding="utf-8"
    )

    log_entry = {
        "run_timestamp_local": preflight["run_timestamp_local"],
        "timezone_iana": tz_name,
        "preflight_ok": preflight["preflight_ok"],
        "total_files_scanned": preflight["total_files_scanned"],
        "readable_text_files": preflight["readable_text_files"],
        "new_or_modified_since_last_run": preflight["new_or_modified_since_last_run"],
        "zero_byte_or_placeholder_files": preflight["zero_byte_or_placeholder_files"],
        "unreadable_files": preflight["unreadable_files"],
    }
    with (LOGS_DIR / "run_log.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(log_entry) + "\n")

    print(json.dumps(preflight, indent=2))
    return 0 if preflight["preflight_ok"] else 2


if __name__ == "__main__":
    sys.exit(main())
