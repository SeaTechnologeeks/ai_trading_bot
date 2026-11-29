"""
Main CLI entry point for the trading bot.

This is the primary interface when running the application.
"""

from __future__ import annotations

import sys
from .cli_demo import main_cli


def main() -> None:
    """Main entry point."""
    try:
        main_cli()
    except KeyboardInterrupt:
        print("\n✗ Interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"✗ Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()