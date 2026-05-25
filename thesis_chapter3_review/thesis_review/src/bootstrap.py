"""
bootstrap.py
============
Test istotności statystycznej przesunięcia fazowego (lead-lag) metodą
permutacyjnego bootstrapu.

Problem
-------
DTW zawsze zwróci jakąś ścieżkę i jakieś przesunięcie fazowe – nawet dla
dwóch niezależnych szeregów. Pytanie brzmi: czy zaobserwowany lead-lag jest
SYSTEMATYCZNY, czy mógł powstać przypadkowo?

Idea testu
----------
Hipoteza zerowa H0: między szeregami nie ma systematycznego przesunięcia
fazowego (obserwowany lead-lag = przypadek).

Konstruujemy rozkład lead-lag „pod H0", wielokrotnie zaburzając strukturę
czasową jednego z szeregów (block bootstrap – losowe przesunięcie cykliczne
o pełne bloki, zachowujące lokalną autokorelację) i licząc lead-lag dla każdej
takiej realizacji. Następnie porównujemy obserwowany lead-lag z tym rozkładem:

    p_value = udział realizacji bootstrap o |lead-lag| >= |obserwowany|

Mała wartość p (< alpha) oznacza, że zaobserwowane przesunięcie jest istotnie
różne od przypadkowego.

Uwaga metodologiczna
--------------------
Stosujemy *circular block bootstrap*: zamiast pełnej permutacji (która niszczy
autokorelację i sztucznie zaniża p), przesuwamy szereg cyklicznie o losowe
przesunięcie. Zachowuje to wewnętrzną dynamikę szeregu, a zrywa jedynie jego
synchronizację z drugim szeregiem – co jest właściwą hipotezą zerową dla
analizy lead-lag.
"""

from __future__ import annotations
import numpy as np
import pandas as pd

import config
from dtw_core import compute_dtw, lead_lag_from_path


def _windowed_mean_lag(
    a: np.ndarray,
    b: np.ndarray,
    window: int,
    step: int,
    radius: int,
    detrend_fn,
    wa_cache: list[np.ndarray] | None = None,
) -> float:
    """
    Średni lead-lag po wszystkich oknach (jak w analysis.sliding_window_dtw).

    `wa_cache` – opcjonalnie wstępnie zdetrendowane okna szeregu A (nie
    zmieniają się między iteracjami bootstrapu, więc liczymy je raz).
    """
    n = len(a)
    lags = []
    start = 0
    idx = 0
    while start + window <= n:
        wa = wa_cache[idx] if wa_cache is not None else detrend_fn(a[start:start + window])
        wb = detrend_fn(b[start:start + window])
        _, path, _ = compute_dtw(wa, wb, radius=radius, method="classic")
        lags.append(lead_lag_from_path(path))
        start += step
        idx += 1
    return float(np.mean(lags)) if lags else 0.0


def bootstrap_lead_lag(
    series_a: pd.Series,
    series_b: pd.Series,
    observed_lag: float,
    detrend_fn,
    n_boot: int | None = None,
    window: int | None = None,
    step: int | None = None,
    radius: int | None = None,
    seed: int | None = None,
) -> dict:
    """
    Permutacyjny (circular block) bootstrap dla średniego lead-lag pary.

    Zwraca słownik z: p_value, rozkładem null (lista), przedziałem ufności
    rozkładu null oraz informacją o istotności.
    """
    n_boot = n_boot or config.N_BOOTSTRAP
    window = window or config.WINDOW_SIZE
    step = step or config.WINDOW_STEP
    radius = config.SAKOE_CHIBA_RADIUS if radius is None else radius
    rng = np.random.default_rng(config.RANDOM_SEED if seed is None else seed)

    a = series_a.to_numpy(dtype=float)
    b = series_b.to_numpy(dtype=float)
    n = len(a)

    # Wstępne zdetrendowanie okien szeregu A (stałe między iteracjami).
    wa_cache = []
    start = 0
    while start + window <= n:
        wa_cache.append(detrend_fn(a[start:start + window]))
        start += step

    null_lags = np.empty(n_boot, dtype=float)
    for k in range(n_boot):
        # cykliczne przesunięcie szeregu b o losowy offset (>= window,
        # by realnie zerwać synchronizację z a)
        shift = int(rng.integers(window, n - window)) if n > 2 * window else \
            int(rng.integers(1, n))
        b_perm = np.roll(b, shift)
        null_lags[k] = _windowed_mean_lag(a, b_perm, window, step, radius,
                                          detrend_fn, wa_cache=wa_cache)

    # dwustronny test: jak skrajny jest obserwowany |lag| względem rozkładu null
    abs_obs = abs(observed_lag)
    p_value = float((np.abs(null_lags) >= abs_obs).mean())
    # zabezpieczenie: p nie może być 0 przy skończonej liczbie losowań
    p_value = max(p_value, 1.0 / (n_boot + 1))

    ci_low, ci_high = np.percentile(null_lags, [2.5, 97.5])

    return {
        "observed_lag": observed_lag,
        "p_value": p_value,
        "significant": p_value < config.BOOTSTRAP_ALPHA,
        "null_mean": float(null_lags.mean()),
        "null_std": float(null_lags.std(ddof=0)),
        "null_ci95": (float(ci_low), float(ci_high)),
        "n_boot": n_boot,
        "null_distribution": null_lags,
    }


def run_bootstrap_all_pairs(norm_prices: pd.DataFrame, summary: pd.DataFrame,
                            detrend_fn) -> pd.DataFrame:
    """
    Uruchamia test bootstrap dla wszystkich par i zwraca tabelę wyników:
    obserwowany lead-lag, p-value, istotność, przedział ufności H0.
    """
    obs_map = dict(zip(summary["Para surowców"],
                       summary["Średnie przesunięcie fazowe [dni]"]))
    rows = []
    distributions = {}
    for a, b in config.PAIRS:
        key = f"{a} vs {b}"
        observed = float(obs_map.get(key, 0.0))
        print(f"  [bootstrap] {key} (obs lead-lag = {observed:+.3f}) ...")
        res = bootstrap_lead_lag(norm_prices[a], norm_prices[b], observed, detrend_fn)
        distributions[(a, b)] = res["null_distribution"]
        rows.append({
            "Para surowców": key,
            "Obserwowany lead-lag [dni]": round(observed, 3),
            "p-value": round(res["p_value"], 4),
            "Istotny (α=0.05)": "TAK" if res["significant"] else "NIE",
            "H0 średnia": round(res["null_mean"], 3),
            "H0 przedział 95%": f"[{res['null_ci95'][0]:.2f}, {res['null_ci95'][1]:.2f}]",
        })
    table = pd.DataFrame(rows)
    return table, distributions
