#!/usr/bin/env python3
"""
run.py
======
Wygodny launcher uruchamiający pełną analizę z katalogu głównego projektu.

Użycie:
    python run.py                # standardowo (yfinance -> fallback symulacja)
    python run.py --simulate     # wymuszenie symulacji danych
"""

from __future__ import annotations
import sys
from pathlib import Path

# Dodaj katalog src/ do ścieżki importów
SRC = Path(__file__).resolve().parent / "src"
sys.path.insert(0, str(SRC))

import main  # noqa: E402


if __name__ == "__main__":
    args = main._parse_args(sys.argv[1:])
    main.run(force_simulation=args.simulate)
