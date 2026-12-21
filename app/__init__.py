"""Application package initialization and runtime compatibility."""
import importlib.util
import pkgutil

# vbuild (a NiceGUI dependency) still calls pkgutil.find_loader, which was
# removed in Python 3.14. find_spec provides the compatible discovery behavior.
if not hasattr(pkgutil, "find_loader"):
    pkgutil.find_loader = importlib.util.find_spec
