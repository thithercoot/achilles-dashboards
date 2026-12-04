# achilles-dashboards
Static dashboards for Achilles (QQQ-signal NQ/MNQ paper-trading bot). Paper trading only.
- `public/` is the Render static-site publish directory.
- `src/build_dashboard.py` regenerates `public/2026-12-04.html` from the session JSON (kept on the box at /workspace/achilles/) plus MNQZ6 5m bars.
