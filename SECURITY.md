# Security Policy

## Supported versions
Security fixes are developed against the latest commit on `main`. Use the latest merged release/commit when reporting a vulnerability.

## Reporting a vulnerability
Do not publish exploitable vulnerabilities in public issues or pull requests. Use GitHub's **Report a vulnerability** feature in the repository Security tab (private vulnerability reporting) when available. If unavailable, contact the repository maintainer privately through GitHub.

Include affected commit/version/dependency and deployment mode, impact and attack prerequisites, minimal reproduction steps that do not expose student data, redacted logs, and any workaround. The maintainer should acknowledge and triage reports within five business days where practicable. Do not assume a report is fixed until a release or commit is identified.

## Security response process
1. Reproduce and assess exploitability, affected routes, and data exposure.
2. Classify severity and determine whether local-only deployments, hosted-provider mode, or both are affected.
3. Mitigate immediately when practical (disable a route, pin/replace a dependency, or publish configuration guidance).
4. Prepare a focused fix and regression test; do not commit sensitive reproducer files.
5. Publish a security advisory when appropriate, credit the reporter only with permission, and identify affected/fixed versions.
6. Review dependency exceptions and remove them when a fixed release is available.

## Operational guidance
- Keep provider credentials only in an untracked local `.env`; rotate any credential that may have been exposed.
- Never commit real student work, FERPA-protected education records, private source images, tokens, or model credentials.
- Default `PRIVACY_MODE=local_only`; do not enable hosted-provider mode for protected student records.
- Treat uploads, OCR text, model responses, SVG markup, project archives, and provider responses as untrusted input.
- Keep NiceGUI bound to loopback unless authentication, TLS, and network access controls are deliberately configured.
- Project ZIP integrity hashes do not provide encryption, access control, or confidentiality.
- Inspect generated SVG before opening it in desktop applications; structural validation is not a complete sanitizer.
- Review full dependency diffs and security scan results before merging dependency updates.
- Run the release checklist in [Security and dependency governance](docs/security-governance.md) before publishing.

## Automated controls
CI checks Python dependencies with `pip-audit`; the security workflow checks dependency changes, scans Git history for secrets, and runs CodeQL for Python and JavaScript/TypeScript. These tools reduce risk but do not prove the application is secure. Temporary vulnerability exceptions are recorded in `security/vulnerability_exceptions.json`, scoped to exact package versions, and expire unless re-reviewed.
