"""Запуск моста как модуля: `python -m fundingscope_mcp`."""

from .bridge import main

if __name__ == "__main__":
    raise SystemExit(main())
