"""Access to SourceIO modules, whatever package name SourceIO is installed as."""

import sys
from importlib import import_module


def sourceio_module(path):
    """The SourceIO submodule ``blender_bindings.<path>``, or ``None``."""
    suffix = '.blender_bindings.' + path
    module = next((m for name, m in sys.modules.items() if name.endswith(suffix)), None)
    if module is None:
        try:
            module = import_module('SourceIO' + suffix)
        except ImportError:
            return None
    return module
