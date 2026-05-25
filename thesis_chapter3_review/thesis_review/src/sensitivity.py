"""
sensitivity.py
==============
Analiza wrażliwości (robustness check) wyników DTW na dobór parametrów.

Cel
---
Wykazać, że główne wnioski (uporządkowanie par według odległości DTW oraz
kierunek/skala przesunięć fazowych) nie są artefaktem arbitralnie dobranych
parametrów, lecz utrzymują się dla różnych:
  * długości okna przesuwnego (config.SENSITIVITY_WINDOWS),
  * promieni pasma Sakoe-Chiba (config.SENSITIVITY_RADII).

Wynik
-----
Tabela: dla każdej kombinacji (okno, promień) i każdej pary – średnia
odległość DTW oraz średni lead-lag. Pozwala ocenić stabilność wniosków.
"""

from __future__ import annotations
import pandas as pd

import config
import analysis


def run_sensitivity(norm_prices: pd.DataFrame) -> pd.DataFrame:
    """
    Przelicza sliding-window DTW dla siatki parametrów (okno × promień)
    i zwraca tabelę zbiorczą.
    """
    rows = []
    for window in config.SENSITIVITY_WINDOWS:
        for radius in config.SENSITIVITY_RADII:
            for a, b in config.PAIRS:
                wdf = analysis.sliding_window_dtw(
                    norm_prices[a], norm_prices[b],
                    window=window, radius=radius,
                )
                rows.append({
                    "Okno [dni]": window,
                    "Promień Sakoe-Chiba": radius,
                    "Para surowców": f"{a} vs {b}",
                    "Średnia odległość DTW": round(wdf["dtw_distance"].mean(), 3),
                    "Średni lead-lag [dni]": round(wdf["lead_lag_days"].mean(), 3),
                    "Std lead-lag": round(wdf["lead_lag_days"].std(ddof=0), 3),
                })
    return pd.DataFrame(rows)


def summarize_robustness(sens: pd.DataFrame) -> pd.DataFrame:
    """
    Dla każdej pary podaje zakres (min–max) odległości DTW i lead-lag w całej
    siatce parametrów – syntetyczna ocena stabilności wniosków.
    """
    rows = []
    for pair, grp in sens.groupby("Para surowców", sort=False):
        rows.append({
            "Para surowców": pair,
            "DTW min": grp["Średnia odległość DTW"].min(),
            "DTW max": grp["Średnia odległość DTW"].max(),
            "lead-lag min": grp["Średni lead-lag [dni]"].min(),
            "lead-lag max": grp["Średni lead-lag [dni]"].max(),
            "Kierunek stały?":
                "TAK" if (grp["Średni lead-lag [dni]"] >= 0).all()
                or (grp["Średni lead-lag [dni]"] <= 0).all() else "NIE",
        })
    return pd.DataFrame(rows)
