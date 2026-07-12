"""
Main entry point for the Discord bot.
Run with: python -m bot.main
"""
import signal, sys
from bot.bot import run_bot


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    run_bot()
