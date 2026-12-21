from app.config import Settings


def test_default_port_is_nonstandard_7572(monkeypatch):
    monkeypatch.delenv("PORT", raising=False)
    # Settings defaults are evaluated at class definition/import time; this
    # asserts the configured project default rather than a process override.
    assert Settings.__dataclass_fields__["port"].default == 7572


def test_port_override_is_preserved(monkeypatch):
    monkeypatch.setenv("PORT", "8765")
    # Explicit process environment configuration continues to take precedence
    # when the settings module is loaded in a fresh interpreter.
    import subprocess
    import sys

    result = subprocess.run(
        [sys.executable, "-c", "from app.config import Settings; print(Settings().port)"],
        check=True, capture_output=True, text=True, env=__import__("os").environ.copy(),
    )
    assert result.stdout.strip() == "8765"
