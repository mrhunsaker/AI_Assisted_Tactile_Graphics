Security Policy

## Reporting
Do not publish exploitable vulnerabilities in public issues. Use GitHub's Report a vulnerability feature in the repository Security tab when available. Include impact, affected version, reproduction steps, and mitigation.

## Operational guidance
- Store provider credentials only in local `.env`; never commit secrets.
- Treat uploads and model-generated SVG as untrusted input.
- Hosted providers receive uploaded source images; review provider retention and privacy terms.
- Do not expose NiceGUI to untrusted networks without authentication and TLS.
- Inspect SVG before opening it in desktop applications; SVG can contain active content.
