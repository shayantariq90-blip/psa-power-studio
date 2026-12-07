"""Environment helper so scripts work seamlessly from IDLE or alternate Python 3.14 installs."""

from __future__ import annotations

from pathlib import Path
import site
import sys


def bootstrap_environment(project_root: Path | None = None) -> None:
    """Ensure project root is on sys.path and locate installed scientific packages if needed."""
    root = project_root or Path(__file__).resolve().parents[1]
    root_str = str(root)
    if root_str not in sys.path:
        sys.path.insert(0, root_str)

    try:
        import numpy  # noqa: F401
        return
    except ImportError:
        pass

    # Fallback for Windows machines where IDLE uses Programs/Python/Python314 while pip
    # installed scientific packages into AppData/Local/Python/pythoncore-3.14-64.
    if sys.version_info[:2] == (3, 14):
        candidate = Path.home() / "AppData" / "Local" / "Python" / "pythoncore-3.14-64" / "Lib" / "site-packages"
        if candidate.is_dir():
            site.addsitedir(str(candidate))
