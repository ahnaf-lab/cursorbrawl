"""Allows ``python3 -m cursorbrawl replay match.json`` as well as the
``cursorbrawl`` console script installed by ``pyproject.toml``.
"""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
