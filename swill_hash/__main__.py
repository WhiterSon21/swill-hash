"""Точка входа: python -m swill_hash [args]."""
import sys

if __name__ == "__main__" and not __package__:
    import os
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from swill_hash.cli import main
else:
    from .cli import main

if __name__ == "__main__":
    sys.exit(main())