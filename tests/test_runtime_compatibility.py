import pkgutil

import app  # noqa: F401


def test_legacy_loader_discovery_is_available_for_nicegui_dependencies():
    assert callable(pkgutil.find_loader)
