"""Console entry point for the tactile diagram generator."""
from __future__ import annotations

import importlib
import importlib.util
import pkgutil


def main() -> None:
    """Start NiceGUI, bridging vbuild's removed Python 3.14 API use."""
    # NiceGUI imports vbuild, which still calls pkgutil.find_loader to detect
    # optional lesscpy. Python 3.14 removed find_loader; find_spec supplies the
    # truth-value behavior needed by that dependency.
    if not hasattr(pkgutil, "find_loader"):
        pkgutil.find_loader = importlib.util.find_spec  # type: ignore[attr-defined]
    importlib.import_module("app.main")


if __name__ == "__main__":
    main()
