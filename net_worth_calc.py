#!/usr/bin/env python3
"""Deterministic net-worth calculator for NeapCairn.

Reads net_worth_ledger.csv (checking the project folder and optionally a
read-only copy in NEAPCAIRN_DIARY_DIR, choosing whichever has the newest mtime
and non-empty data). Computes exact week-over-week, fortnight-over-fortnight,
month-over-month, and peak-to-trough percentage changes with zero LLM math.
"""

from __future__ import annotations

import csv
import json
import os
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_DIR = Path(__file__).resolve().parent
DIARY_DIR_ENV = os.environ.get("NEAPCAIRN_DIARY_DIR", "").strip()
DIARY_DIR = Path(DIARY_DIR_ENV).expanduser() if DIARY_DIR_ENV else None
OUTPUT_PATH = PROJECT_DIR / "data" / "net_worth_summary.json"

HIGH_DRAWDOWN_THRESHOLD_PCT = 18.0
WATCH_DRAWDOWN_THRESHOLD_PCT = 10.0
STALE_DAYS_THRESHOLD = 21


def parse_date(raw: str) -> date | None:
    raw = (raw or "").strip()
    if not raw:
        return None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(raw, fmt).date()
        except ValueError:
            continue
    return None


def parse_float(raw: str) -> float | None:
    raw = (raw or "").strip().replace(",", "").replace("$", "")
    if not raw:
        return None
    try:
        return float(raw)
    except ValueError:
        return None


def choose_ledger_path() -> Path | None:
    candidates = [PROJECT_DIR / "net_worth_ledger.csv"]
    if DIARY_DIR is not None:
        candidates.append(DIARY_DIR / "net_worth_ledger.csv")
    existing = [p for p in candidates if p.is_file()]
    if not existing:
        return None
    scored: list[tuple[int, float, Path]] = []
    for p in existing:
        try:
            with p.open("r", encoding="utf-8-sig", newline="") as fh:
                rows = list(csv.DictReader(fh))
            has_rows = 1 if any(any((v or "").strip() for v in r.values()) for r in rows) else 0
            scored.append((has_rows, p.stat().st_mtime, p))
        except OSError:
            continue
    if not scored:
        return None
    scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
    return scored[0][2]


def find_prior_entry(entries: list[dict[str, Any]], target_days: int) -> dict[str, Any] | None:
    if len(entries) < 2:
        return None
    latest_dt = entries[-1]["date_obj"]
    best: dict[str, Any] | None = None
    best_diff = 10**9
    for item in entries[:-1]:
        age = (latest_dt - item["date_obj"]).days
        if age <= 0:
            continue
        diff = abs(age - target_days)
        if diff < best_diff:
            best_diff = diff
            best = item
    return best


def pct_change(old_val: float, new_val: float) -> float | None:
    if old_val == 0:
        return None
    return round(((new_val - old_val) / abs(old_val)) * 100.0, 2)


def main() -> int:
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    today = date.today()
    ledger_path = choose_ledger_path()

    summary: dict[str, Any] = {
        "computed_at_utc": datetime.now(timezone.utc).isoformat(),
        "ledger_path": str(ledger_path) if ledger_path else None,
        "status": "unconfigured",
        "alert_tier": "Low (Watch)",
        "alert_reasons": [],
        "row_count": 0,
        "currency": None,
        "latest_date": None,
        "latest_net_worth": None,
        "latest_assets": None,
        "latest_liabilities": None,
        "peak_date": None,
        "peak_net_worth": None,
        "peak_to_trough_drawdown_pct": None,
        "week_over_week_pct": None,
        "fortnight_over_fortnight_pct": None,
        "month_over_month_pct": None,
        "days_since_latest_entry": None,
        "stale_accounts_count": 0,
        "stale_warning": None,
        "parse_warnings": [],
    }

    if ledger_path is None:
        summary["status"] = "missing_ledger"
        summary["alert_reasons"].append(
            "No net_worth_ledger.csv found. Copy net_worth_ledger.example.csv to net_worth_ledger.csv to enable deterministic net-worth tracking."
        )
        OUTPUT_PATH.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(summary, indent=2))
        return 0

    entries: list[dict[str, Any]] = []
    try:
        with ledger_path.open("r", encoding="utf-8-sig", newline="") as fh:
            reader = csv.DictReader(fh)
            for idx, row in enumerate(reader, start=2):
                if not any((v or "").strip() for v in row.values()):
                    continue
                d = parse_date(row.get("date", ""))
                assets = parse_float(row.get("total_assets", ""))
                liabilities = parse_float(row.get("total_liabilities", ""))
                if d is None or assets is None or liabilities is None:
                    summary["parse_warnings"].append(f"Row {idx}: invalid date/assets/liabilities; skipped.")
                    continue
                acct_updated = parse_date(row.get("account_last_updated", "")) or d
                entries.append(
                    {
                        "date_obj": d,
                        "date": d.isoformat(),
                        "total_assets": round(assets, 2),
                        "total_liabilities": round(liabilities, 2),
                        "net_worth": round(assets - liabilities, 2),
                        "currency": (row.get("currency") or "USD").strip() or "USD",
                        "notes": (row.get("notes") or "").strip(),
                        "account_last_updated": acct_updated,
                    }
                )
    except OSError as exc:
        summary["status"] = "read_error"
        summary["alert_tier"] = "High (Review)"
        summary["alert_reasons"].append(f"Could not read ledger: {exc}")
        OUTPUT_PATH.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(summary, indent=2))
        return 1

    if not entries:
        summary["status"] = "empty_ledger"
        summary["alert_reasons"].append(
            "net_worth_ledger.csv has headers only (0 data rows). Add entries to track >18% net-worth drawdowns."
        )
        OUTPUT_PATH.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(summary, indent=2))
        return 0

    entries.sort(key=lambda x: x["date_obj"])
    latest = entries[-1]
    peak = max(entries, key=lambda x: x["net_worth"])

    days_since_latest = (today - latest["date_obj"]).days
    stale_acct_days = (today - latest["account_last_updated"]).days
    is_stale = days_since_latest > STALE_DAYS_THRESHOLD or stale_acct_days > STALE_DAYS_THRESHOLD

    drawdown_pct: float | None = None
    if peak["net_worth"] > 0:
        drawdown_pct = round(((peak["net_worth"] - latest["net_worth"]) / peak["net_worth"]) * 100.0, 2)
    elif peak["net_worth"] != 0:
        drawdown_pct = round(((peak["net_worth"] - latest["net_worth"]) / abs(peak["net_worth"])) * 100.0, 2)

    wow_entry = find_prior_entry(entries, 7)
    fof_entry = find_prior_entry(entries, 14)
    mom_entry = find_prior_entry(entries, 30)

    summary.update(
        {
            "status": "stale" if is_stale else "ok",
            "row_count": len(entries),
            "currency": latest["currency"],
            "latest_date": latest["date"],
            "latest_net_worth": latest["net_worth"],
            "latest_assets": latest["total_assets"],
            "latest_liabilities": latest["total_liabilities"],
            "peak_date": peak["date"],
            "peak_net_worth": peak["net_worth"],
            "peak_to_trough_drawdown_pct": drawdown_pct,
            "week_over_week_pct": pct_change(wow_entry["net_worth"], latest["net_worth"]) if wow_entry else None,
            "fortnight_over_fortnight_pct": pct_change(fof_entry["net_worth"], latest["net_worth"]) if fof_entry else None,
            "month_over_month_pct": pct_change(mom_entry["net_worth"], latest["net_worth"]) if mom_entry else None,
            "days_since_latest_entry": days_since_latest,
            "days_since_account_update": stale_acct_days,
        }
    )

    alert_tier = "OK"
    if drawdown_pct is not None and drawdown_pct > HIGH_DRAWDOWN_THRESHOLD_PCT:
        alert_tier = "High (Review)"
        summary["alert_reasons"].append(
            f"Verified peak-to-trough net-worth drawdown of {drawdown_pct}% exceeds 18% threshold "
            f"(peak {peak['net_worth']} {latest['currency']} on {peak['date']} -> {latest['net_worth']} {latest['currency']} on {latest['date']})."
        )
    elif drawdown_pct is not None and drawdown_pct > WATCH_DRAWDOWN_THRESHOLD_PCT:
        alert_tier = "Low (Watch)"
        summary["alert_reasons"].append(
            f"Verified peak-to-trough net-worth drawdown of {drawdown_pct}% exceeds 10% watch threshold (below 18% high-alert threshold)."
        )

    if is_stale:
        summary["stale_warning"] = (
            f"stale: latest ledger entry is {days_since_latest} days old "
            f"(account_last_updated: {stale_acct_days} days old; threshold >{STALE_DAYS_THRESHOLD} days)."
        )
        summary["alert_reasons"].append(summary["stale_warning"])
        if alert_tier == "OK":
            alert_tier = "Low (Watch)"

    summary["alert_tier"] = alert_tier
    OUTPUT_PATH.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
