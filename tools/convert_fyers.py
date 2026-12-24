#!/usr/bin/env python3
"""Compatibility entry point; see bundled FYERS adapter."""
import sys
from pathlib import Path
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "india-common"))
from fyers_adapter import main
if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError) as e:
        sys.exit("DATA UNAVAILABLE: " + str(e))
