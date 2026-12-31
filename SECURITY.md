# Security Policy

## Reporting a Vulnerability

If you discover a security or privacy vulnerability in **NeapCairn**, please report it privately to CrispVane Labs at:

- **Email:** support@crispvanelabs.com
- **Support & Security Page:** https://www.crispvanelabs.com/neapcairn/support

Please include reproduction steps and affected file paths. Do not include personal diary entries, financial ledgers, API keys, or OAuth tokens in any report or public issue.

## Security Design Principles

- **Untrusted Data Boundary:** Diary entries, emails, calendar events, and external files are treated strictly as untrusted data, never as executable instructions.
- **Least-Privilege Local Execution:** Python pre-flight scripts use only the Python standard library (zero third-party runtime dependencies) and never modify the source diary directory.
- **Zero-PII Repository Policy:** Personal ledgers, state watermarks, generated reports, logs, and sidecar configs with real addresses are excluded via `.gitignore`.
