# Security and dependency governance

## Current controls
- Python dependencies are resolved from `uv.lock`; CI uses `uv sync --locked`.
- Node dependencies are resolved from `package-lock.json`; CI uses `npm ci`.
- Dependabot proposes weekly updates for Python, npm, and GitHub Actions.
- CI audits installed Python dependencies with `pip-audit`.
- A dedicated workflow checks dependency changes, scans Git history for secrets, and runs CodeQL for Python and JavaScript/TypeScript.
- Workflow permissions are least-privilege by default; only CodeQL receives `security-events: write`.
- Local-only LLM routing is the default. See [privacy.md](privacy.md).

## Vulnerability exception policy
Never use a repository-wide advisory ignore list. Exceptions must be recorded in `security/vulnerability_exceptions.json` and match the normalized package name, exact advisory identifier, exact installed version, named owner, review date, expiry date, reason, and concrete mitigation.

The audit script fails on expired, malformed, duplicate, broadened, or stale exceptions. A stale exception means the exact package/advisory/version finding is no longer present and should be removed. Exceptions are temporary risk acceptance, not a statement that a vulnerable dependency is harmless. Re-review at least every 30 days and whenever the lockfile changes.

Initial exceptions cover Pillow 13.0.0 / CVE-2026-137940 and orjson 3.13.0 / PYSEC-2026-4403 through PYSEC-2026-4406. Advisory sources report no upstream fixed versions at the review date. The Pillow issue requires the ImageMath integer divide/modulo path; this application does not use ImageMath. orjson is transitive and is not directly imported by this application. These observations reduce exposure but do not eliminate dependency risk.

## Local commands
```bash
uv run --with pip-audit python scripts/run_dependency_audit.py
npm audit --omit=dev
```
For a full development dependency report, run `npm audit` and review all severities. Do not apply forceful upgrades automatically; assess compatibility and update the lockfile in a dedicated PR.

## Pull request and release checklist
- [ ] Review Python and Node lockfile changes; confirm installs remain locked.
- [ ] Resolve all unapproved critical/high dependency findings.
- [ ] Confirm every remaining exception is exact-version scoped, owned, unexpired, and justified.
- [ ] Review Dependabot and GitHub Actions changes, permissions, and third-party action provenance.
- [ ] Confirm secret scanning and CodeQL have no new actionable findings.
- [ ] Verify no student records, source images, credentials, tokens, or private test data were committed.
- [ ] Confirm `PRIVACY_MODE=local_only` and loopback-only Ollama enforcement remain intact.
- [ ] Run Python tests, Ruff, Node tests, accessibility checks, and strict documentation builds.
- [ ] Review SVG, upload, archive, and provider boundaries for regressions.
- [ ] Document known limitations; do not describe automated scans as proof of security or FERPA compliance.

## GitHub repository settings
Repository administrators should enable private vulnerability reporting, Dependabot security updates, secret scanning and push protection (where available), and require pull requests with passing CI/security checks before merging to `main`. Configure a ruleset requiring the `CI` and `Security analysis` workflows. These administrative settings cannot be enforced by a source-code commit and must be verified in repository settings.

## Scope and limitations
CodeQL, pip-audit, npm audit, dependency review, and secret scanning are detection controls. They can miss vulnerabilities and require human triage. They do not replace threat modeling, code review, deployment hardening, privacy review, or tactile/functional validation.
