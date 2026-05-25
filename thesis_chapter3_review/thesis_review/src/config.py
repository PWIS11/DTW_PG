"""
config.py
=========
Centralna konfiguracja projektu: ścieżki, symbole, okres badawczy,
parametry DTW oraz kluczowe wydarzenia rynkowe wykorzystywane w analizie
i na wykresach.

Praca magisterska – analiza przesunięć fazowych (lead-lag) między cyklami
cenowymi ropy WTI, miedzi i litu (2019–2026) metodą Dynamic Time Warping.
"""

from __future__ import annotations
from pathlib import Path

# --------------------------------------------------------------------------- #
# ŚCIEŻKI
# --------------------------------------------------------------------------- #
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
OUTPUT_DIR = PROJECT_ROOT / "output"
FIG_DIR = OUTPUT_DIR / "figures"
TAB_DIR = OUTPUT_DIR / "tables"

for _d in (DATA_DIR, OUTPUT_DIR, FIG_DIR, TAB_DIR):
    _d.mkdir(parents=True, exist_ok=True)

# --------------------------------------------------------------------------- #
# AKTYWA I OKRES
# --------------------------------------------------------------------------- #
# symbol yfinance -> etykieta używana w całym projekcie
ASSETS: dict[str, str] = {
    "CL=F": "Ropa WTI",   # kontrakty terminowe na ropę WTI
    "HG=F": "Miedź",      # kontrakty terminowe na miedź
    "LIT":  "Lit",        # Global X Lithium & Battery Tech ETF
}

# odwrotne mapowanie etykieta -> symbol (wygodne w kodzie)
LABEL_TO_SYMBOL: dict[str, str] = {v: k for k, v in ASSETS.items()}

START_DATE = "2019-01-01"
END_DATE = "2026-04-30"

# Ścieżka do dołączonego pliku z danymi rzeczywistymi (priorytet nad yfinance).
# Jeśli plik istnieje, używamy go; w przeciwnym razie yfinance -> symulacja.
UPLOADED_DATA_PATH = PROJECT_ROOT / "data" / "market_data.csv"

# --------------------------------------------------------------------------- #
# PARAMETRY DTW / SLIDING WINDOW
# --------------------------------------------------------------------------- #
WINDOW_SIZE = 60          # długość okna w dniach sesyjnych (~3 miesiące)
WINDOW_STEP = 20          # krok przesunięcia okna w dniach sesyjnych
SAKOE_CHIBA_RADIUS = 10   # promień pasma Sakoe-Chiba (ogranicza pathological warping)
                          # interpretowany jako maks. przesunięcie fazowe +/- 10 dni

# Normalizacja: "zscore" lub "minmax"
NORMALIZATION = "zscore"

# --------------------------------------------------------------------------- #
# PARY ANALIZOWANE (kolejność: A, B). Lead-lag liczony A względem B.
# --------------------------------------------------------------------------- #
PAIRS: list[tuple[str, str]] = [
    ("Miedź", "Ropa WTI"),   # Para 1 – synchronizacja cykli przemysłowych (3.2)
    ("Ropa WTI", "Lit"),     # Para 2 – "Stara Energia" vs "Nowa Energia"   (3.3)
    ("Miedź", "Lit"),        # Para 3 – dodatkowa walidacja
]

# --------------------------------------------------------------------------- #
# KLUCZOWE WYDARZENIA RYNKOWE (do adnotacji na wykresach)
# --------------------------------------------------------------------------- #
EVENTS: list[dict] = [
    {"date": "2020-03-15", "label": "Pandemia COVID-19",      "short": "COVID"},
    {"date": "2021-03-23", "label": "Blokada Kanału Sueskiego", "short": "Suez"},
    {"date": "2022-02-24", "label": "Wojna w Ukrainie",        "short": "Wojna"},
    {"date": "2025-07-01", "label": "Cła USA na miedź",        "short": "Cła Cu"},
]

# Ziarno losowości – pełna powtarzalność symulacji
RANDOM_SEED = 42

# --------------------------------------------------------------------------- #
# PARAMETRY TESTU ISTOTNOŚCI (bootstrap permutacyjny)
# --------------------------------------------------------------------------- #
N_BOOTSTRAP = 1000        # liczba losowań w teście permutacyjnym
BOOTSTRAP_ALPHA = 0.05    # poziom istotności

# --------------------------------------------------------------------------- #
# PARAMETRY ANALIZY WRAŻLIWOŚCI (robustness)
# --------------------------------------------------------------------------- #
SENSITIVITY_WINDOWS = [40, 60, 90]        # różne długości okna [dni sesyjne]
SENSITIVITY_RADII = [5, 10, 15]           # różne promienie pasma Sakoe-Chiba

# --------------------------------------------------------------------------- #
# ANALIZA KONTROLNA
# --------------------------------------------------------------------------- #
# DTW na stopach zwrotu jako kontrola: weryfikuje, że wyniki na cenach nie są
# wyłącznie artefaktem wspólnego trendu. Domyślnie włączona.
RUN_RETURNS_CONTROL = True

# Parametry wykresów
FIG_DPI = 300
PALETTE = {
    "Ropa WTI": "#1f1f1f",   # czarny – "stara energia"
    "Miedź":    "#b87333",   # miedziany
    "Lit":      "#2a9d8f",   # zielono-morski – "nowa energia"
}
