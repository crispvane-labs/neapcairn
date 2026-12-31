# External Sources & Device Exports (Read-Only Drop Folder)

Drop any exported `.md`, `.txt`, `.json`, or `.csv` files here (for example: chat exports, wearable sleep summaries, screen-time summaries, or notes from other devices) so `ingest_external.py` includes them in your fortnightly review.

- All files in this folder (except this `README.md`) are ignored by `.gitignore`.
- The scripts read files here strictly **read-only** and never modify or delete them.
- For macOS Apple Messages (`~/Library/Messages/chat.db`), `ingest_external.py` queries in strict SQLite read-only mode when macOS Full Disk Access is granted, and skips cleanly otherwise.
