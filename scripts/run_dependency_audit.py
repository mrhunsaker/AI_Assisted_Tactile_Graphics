#!/usr/bin/env python3
"""Run pip-audit with package/version-scoped, expiring vulnerability exceptions."""
from __future__ import annotations
import json
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POLICY = ROOT / "security" / "vulnerability_exceptions.json"

def norm(name: str) -> str:
    return name.lower().replace("_", "-").replace(".", "-")

def main() -> int:
    try:
        policy = json.loads(POLICY.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"Cannot load vulnerability exception policy: {exc}", file=sys.stderr)
        return 2
    today = date.today()
    exceptions = {}
    for item in policy.get("exceptions", []):
        try:
            package, advisory = norm(item["package"]), item["advisory"]
            reviewed, expires = date.fromisoformat(item["reviewed_on"]), date.fromisoformat(item["expires_on"])
            if not item["owner"] or not item["reason"].strip() or not item["mitigation"].strip():
                raise ValueError("owner, reason, and mitigation are required")
            if reviewed > today or expires <= today or expires <= reviewed:
                raise ValueError("exception is expired or has invalid review dates")
            key = (package, advisory)
            if key in exceptions:
                raise ValueError("duplicate package/advisory exception")
            exceptions[key] = item
        except (KeyError, TypeError, ValueError) as exc:
            print(f"Invalid exception {item!r}: {exc}", file=sys.stderr)
            return 2

    result = subprocess.run([sys.executable, "-m", "pip_audit", "--skip-editable", "--format", "json"], capture_output=True, text=True, check=False)
    try:
        report = json.loads(result.stdout)
    except json.JSONDecodeError:
        print(result.stderr or result.stdout or "pip-audit returned no JSON.", file=sys.stderr)
        return result.returncode or 2

    accepted, unexpected, findings = set(), [], 0
    for dependency in report.get("dependencies", []):
        package, version = norm(dependency.get("name", "")), str(dependency.get("version", ""))
        for vuln in dependency.get("vulns", []):
            findings += 1
            advisory = str(vuln.get("id", ""))
            item = exceptions.get((package, advisory))
            if item and version == str(item["affected_version"]):
                accepted.add((package, advisory))
                print(f"EXCEPTED {package}=={version} {advisory}; expires {item['expires_on']}")
            else:
                unexpected.append(f"{package}=={version}: {advisory}")
    stale = set(exceptions) - accepted
    for item in unexpected:
        print(f"UNAPPROVED VULNERABILITY: {item}", file=sys.stderr)
    for package, advisory in sorted(stale):
        print(f"STALE EXCEPTION: {package} / {advisory}; remove it.", file=sys.stderr)
    if unexpected or stale:
        return 1
    if result.returncode not in (0, 1):
        print(result.stderr, file=sys.stderr)
        return result.returncode
    print(f"Dependency audit complete: {findings} findings; {len(accepted)} exact exceptions.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
