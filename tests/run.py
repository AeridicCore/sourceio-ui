"""Headless test runner.

Usage::

    blender -b --factory-startup --python-exit-code 1 --python tests/run.py -- SANDBOX [PATTERN]

``SANDBOX`` is a folder containing a ``SourceIO`` package (never the user's
installed copy). ``PATTERN`` is an optional test-module glob such as
``test_flex_plan*``; the default runs every ``test_*.py``.
"""

import sys
import unittest
from pathlib import Path

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
if not args:
    raise SystemExit('usage: ... --python tests/run.py -- SANDBOX [PATTERN]')
pattern = args[1] if len(args) > 1 else 'test_*'
if not pattern.endswith('.py'):
    pattern += '.py'
sandbox = Path(args[0]).resolve()

tests_dir = Path(__file__).resolve().parent
repo = tests_dir.parent
sys.path[:0] = [str(sandbox), str(repo.parent)]

import SourceIO  # noqa: E402
import sourceio_character_builder  # noqa: E402

SourceIO.register()
sourceio_character_builder.register()

suite = unittest.defaultTestLoader.discover(str(tests_dir), pattern=pattern,
                                             top_level_dir=str(repo.parent))
result = unittest.TextTestRunner(verbosity=1).run(suite)
sys.exit(0 if result.wasSuccessful() else 1)
