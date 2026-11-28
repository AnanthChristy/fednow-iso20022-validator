"""Compatibility entry point; install the package before running."""

from fednow_iso20022.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
