"""n.watchdog: контроль за терминальными сеансами пользователей сервера для n.suite."""

__version__ = "1.0"
__build__ = 3
__label__ = f"{__version__} (Build {__build__})"
PRODUCT = "n.watchdog"

import os as _os
import sys as _sys
try:
    import nui as _nui  # noqa: F401
except ImportError:  # pragma: no cover
    _repo_ui = _os.path.normpath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "n.ui"))
    if _os.path.isdir(_os.path.join(_repo_ui, "nui")):
        _sys.path.insert(0, _repo_ui)
