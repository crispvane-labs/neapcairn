# NeapCairn Privacy Policy

- **Effective Date:** 31 December 2026
- **Publisher:** CrispVane Labs
- **Contact:** support@crispvanelabs.com
- **Canonical URL:** https://www.crispvanelabs.com/neapcairn/privacy

## 1. Local-First & Zero-Telemetry Execution

NeapCairn runs locally on your own machine using standard Python 3 libraries. CrispVane Labs does not operate servers for NeapCairn and collects zero analytics, zero telemetry, zero crash reports, and zero personal data.

## 2. Read-Only Data Boundaries & Zero-Leak Alerts

- Your configured diary directory (`NEAPCAIRN_DIARY_DIR`) and optional external exports (`external_sources/`) are opened strictly **read-only**.
- Optional macOS Apple Messages inspection opens `~/Library/Messages/chat.db` in strict SQLite read-only mode (`?mode=ro&immutable=1`) only if you grant macOS Full Disk Access; otherwise it skips cleanly.
- Detailed Markdown audit reports remain strictly on your local filesystem (`reports/`). Optional alert emails are designed to transmit only timestamp, timezone, severity badge, and local report folder path—never diary excerpts, names, financial numbers, or health/legal details.
- Private files (`net_worth_ledger.csv`, `state.json`, `automation/sidecar.json`, `data/*.json`, `logs/*.jsonl`, and generated `reports/*.md`) are excluded by `.gitignore`.

## 3. Compliance

NeapCairn is designed to align with the Australian Privacy Act 1988 (including Australian Privacy Principles), GDPR, UK GDPR, and CCPA/CPRA. For privacy questions, contact support@crispvanelabs.com.
