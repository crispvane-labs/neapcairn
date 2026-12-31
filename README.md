# NeapCairn — Fortnightly Private Lifespan Audit Alerts

**NeapCairn** is a local-first, zero-PII deterministic pre-flight and longitudinal AI audit pipeline published by **CrispVane Labs**. It scans 100% of a strictly read-only Markdown diary corpus on a fortnightly schedule (1st and 15th at 5:00 PM machine local time, adapting automatically to travel timezone changes), computes deterministic net-worth drawdowns in Python without LLM arithmetic, cross-checks optional read-only email, calendar, and device exports across all core and 9 additional human lifespan domains, saves a date/timestamped/city-timezone local Markdown report, and dispatches a **zero-leak** alert email containing only timestamp, timezone, severity badge, and local report path.

- **Website & Documentation:** https://www.crispvanelabs.com/neapcairn
- **Privacy Policy:** https://www.crispvanelabs.com/neapcairn/privacy
- **Terms of Service:** https://www.crispvanelabs.com/neapcairn/terms
- **Support & Security:** https://www.crispvanelabs.com/neapcairn/support (`support@crispvanelabs.com`)

---

## Key Capabilities

1. **100% Corpus Pre-Flight & Hydration Check (`preflight_and_index.py`):**
   - Strictly **read-only** against `NEAPCAIRN_DIARY_DIR`.
   - Detects unmounted cloud folders, zero-byte/APFS dataless placeholder files, unreadable files, and journaling gaps (`>=14` days).
   - Dynamically reads `/etc/localtime` on every run so report filenames, cities, and timestamps adapt automatically when travelling across timezones.
2. **Deterministic Financial Math (`net_worth_calc.py`):**
   - Separates financial arithmetic completely from LLM reasoning.
   - Reads `net_worth_ledger.csv` and computes exact Week-over-Week, Fortnight-over-Fortnight, Month-over-Month, and Peak-to-Trough drawdowns (`Low (Watch)` at `>10%` drawdown or `>21` days stale; `High (Review)` at `>18%` drawdown).
3. **Evidence-Grounded Relationship & Lifespan Coverage:**
   - Forbids character labels ("bad" / "toxic") and tracks observable friction only when cited in `>=3` distinct dated entries within a rolling 30-day window, with counter-evidence and alternative explanations.
   - Covers core domains (**Work & Life**, **Financials**, **Relationships**, **Health, Safety & Routine**, **Security & Legal**) plus **9 additional human lifespan domains** (Mental/Cognitive Wellbeing, Family & Social Belonging, Personal Growth & Mastery, Purpose & Values, Creativity/Play/Rest/Joy, Time & Digital Hygiene, Physical Environment, Community & Civic Contribution, and Life-Stage Transitions & Legacy).
4. **Optional External Sources & Apple Messages Hook (`ingest_external.py`):**
   - Reads user-dropped `.md`/`.txt`/`.json`/`.csv` exports in `external_sources/` strictly read-only.
   - Optionally queries `~/Library/Messages/chat.db` on macOS in strict SQLite read-only mode (`?mode=ro&immutable=1`) when Full Disk Access is granted, skipping cleanly otherwise.
5. **Zero-Leak Notification Design & Monthly False-Positive Pruning (`update_state.py`, `state.json`):**
   - Email alerts never contain diary text, names, financial amounts, or health/legal details.
   - Supports a 2-minute monthly `dismissed_watch_items` list in `state.json` to suppress resolved or false-positive items.

---

## Quick Start

```bash
# 1. Clone the repository
git clone https://github.com/crispvane-labs/neapcairn.git
cd neapcairn

# 2. Create your local private ledger and state files (gitignored)
cp net_worth_ledger.example.csv net_worth_ledger.csv
cp state.example.json state.json

# 3. Point to your read-only Markdown diary folder and run pre-flight scripts
export NEAPCAIRN_DIARY_DIR="/path/to/your/Markdown/diary"
python3 preflight_and_index.py
python3 net_worth_calc.py
python3 ingest_external.py
```

For scheduled Antigravity automation, copy `automation/sidecar.example.json` to your local sidecar config directory, replace the `<YOUR_...>` placeholders, and enable it in the Automations dashboard.

---

## License & Brand Notice

Source code is licensed under the **MIT License** (see [LICENSE](LICENSE)). **NeapCairn** and **CrispVane Labs** are proprietary brand identifiers of CrispVane Labs. NeapCairn is an independent project and is not affiliated with, sponsored by, or endorsed by Apple Inc., Google LLC, or any third-party platform.
