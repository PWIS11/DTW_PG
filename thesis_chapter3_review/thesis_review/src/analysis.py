"""
analysis.py
===========
Warstwa analityczna projektu:

  1. Korelacja Pearsona – pełny okres oraz okna roczne (punkt odniesienia).
  2. Sliding-window DTW dla trzech par surowców:
       * odległość DTW w każdym oknie,
       * ścieżka dopasowania (warping path),
       * przesunięcie fazowe (lead-lag) w dniach sesyjnych.
  3. Agregacja wyników do tabeli podsumowującej.

Wyniki numeryczne zwracane są jako struktury w pamięci oraz – w warstwie
main.py – zapisywane do CSV.
"""

from __future__ import annotations
import numpy as np
import pandas as pd

import config
from dtw_core import (
    compute_dtw,
    lead_lag_from_path,
    path_diagonal_deviation,
    direction_label,
)


# --------------------------------------------------------------------------- #
# 1. KORELACJA PEARSONA
# --------------------------------------------------------------------------- #
def pearson_full(returns: pd.DataFrame) -> pd.DataFrame:
    """Macierz korelacji Pearsona dla całego okresu (na stopach zwrotu)."""
    return returns.corr(method="pearson")


def pearson_yearly(returns: pd.DataFrame) -> pd.DataFrame:
    """
    Korelacja Pearsona liczona w oknach rocznych dla każdej pary.
    Zwraca DataFrame: wiersze = lata, kolumny = pary "A–B".
    """
    pairs = config.PAIRS
    years = sorted(returns.index.year.unique())
    rows = []
    for y in years:
        sub = returns[returns.index.year == y]
        row = {"Rok": y, "N_obs": len(sub)}
        for a, b in pairs:
            if len(sub) > 5:
                row[f"{a}–{b}"] = sub[a].corr(sub[b])
            else:
                row[f"{a}–{b}"] = np.nan
        rows.append(row)
    return pd.DataFrame(rows).set_index("Rok")


# --------------------------------------------------------------------------- #
# 2. SLIDING-WINDOW DTW
# --------------------------------------------------------------------------- #
def _detrend(x: np.ndarray) -> np.ndarray:
    """
    Usuwa liniowy trend z okna i standaryzuje. Dzięki temu DTW porównuje
    KSZTAŁT CYKLU (a nie bezwzględny poziom czy nachylenie trendu), co jest
    właściwym podejściem do wykrywania przesunięć fazowych lead-lag.
    """
    n = len(x)
    t = np.arange(n)
    # dopasowanie liniowe metodą najmniejszych kwadratów
    coeffs = np.polyfit(t, x, deg=1)
    resid = x - np.polyval(coeffs, t)
    sd = resid.std()
    if sd > 1e-12:
        resid = resid / sd
    return resid


def sliding_window_dtw(
    series_a: pd.Series,
    series_b: pd.Series,
    window: int | None = None,
    step: int | None = None,
    radius: int | None = None,
    detrend: bool = True,
) -> pd.DataFrame:
    """
    Wykonuje DTW w przesuwających się oknach.

    Dla każdego okna zwraca:
      * datę środka okna (data odniesienia),
      * datę początku/końca okna,
      * odległość DTW (oraz znormalizowaną długością ścieżki),
      * lead-lag [dni sesyjne],
      * odchylenie ścieżki od diagonali.

    Pasmo Sakoe-Chiba (`radius`) zapobiega pathological warping.
    Gdy `detrend=True`, każde okno jest detrendowane i standaryzowane przed
    DTW – izolujemy składową cykliczną, w której żyją przesunięcia fazowe.
    """
    window = window or config.WINDOW_SIZE
    step = step or config.WINDOW_STEP
    radius = config.SAKOE_CHIBA_RADIUS if radius is None else radius

    a = series_a.to_numpy(dtype=float)
    b = series_b.to_numpy(dtype=float)
    idx = series_a.index
    n = len(a)

    records = []
    start = 0
    while start + window <= n:
        end = start + window
        wa = a[start:end]
        wb = b[start:end]
        if detrend:
            wa = _detrend(wa)
            wb = _detrend(wb)

        # Klasyczne DTW z pasmem Sakoe-Chiba (zwraca ścieżkę i koszt).
        dist, path, _ = compute_dtw(wa, wb, radius=radius, method="classic")

        norm_dist = dist / max(len(path), 1)   # normalizacja długością ścieżki
        lag = lead_lag_from_path(path)
        dev = path_diagonal_deviation(path)

        center_pos = start + window // 2
        records.append({
            "center_date": idx[center_pos],
            "start_date": idx[start],
            "end_date": idx[end - 1],
            "dtw_distance": dist,
            "dtw_distance_norm": norm_dist,
            "lead_lag_days": lag,
            "diag_deviation": dev,
            "path_len": len(path),
        })
        start += step

    return pd.DataFrame(records).set_index("center_date")


def illustrative_path(
    series_a: pd.Series,
    series_b: pd.Series,
    window: int | None = None,
    radius: int | None = None,
    smooth: int = 5,
) -> dict:
    """
    Wybiera okno NAJBARDZIEJ czytelne dydaktycznie do Wykresu 6: okno o
    najwyższym stosunku sygnału cyklicznego do szumu (gładki, wyraźny cykl
    z widocznym przesunięciem fazowym). Serie są lekko wygładzane (średnia
    krocząca o szerokości `smooth`) wyłącznie na potrzeby wizualizacji –
    samo DTW liczone jest na zdetrendowanych danych.
    """
    window = window or config.WINDOW_SIZE
    radius = config.SAKOE_CHIBA_RADIUS if radius is None else radius

    a = series_a.to_numpy(dtype=float)
    b = series_b.to_numpy(dtype=float)
    idx = series_a.index
    n = len(a)
    step = config.WINDOW_STEP

    def smooth_arr(x: np.ndarray, k: int) -> np.ndarray:
        if k <= 1:
            return x
        kernel = np.ones(k) / k
        return np.convolve(x, kernel, mode="same")

    best = None
    start = 0
    while start + window <= n:
        end = start + window
        wa = _detrend(a[start:end])
        wb = _detrend(b[start:end])
        # gładkość: niska wariancja różnic = mało szumu, czytelny cykl
        rough = np.std(np.diff(wa)) + np.std(np.diff(wb))
        amp = np.ptp(wa) + np.ptp(wb)
        snr = amp / (rough + 1e-9)         # im wyższe, tym czytelniej
        dist, path, acc = compute_dtw(wa, wb, radius=radius, method="classic")
        lag = lead_lag_from_path(path)
        # preferuj wyraźne, dodatnie przesunięcie i wysoki SNR
        score = snr + abs(lag)
        if best is None or score > best["score"]:
            best = {
                "score": score,
                "start": start, "end": end,
                "path": path, "acc": acc,
                "wa": smooth_arr(wa, smooth),
                "wb": smooth_arr(wb, smooth),
                "lag": lag,
                "dev": path_diagonal_deviation(path),
                "dist": dist,
                "start_date": idx[start], "end_date": idx[end - 1],
            }
        start += step
    return best


def representative_path(
    series_a: pd.Series,
    series_b: pd.Series,
    window: int | None = None,
    radius: int | None = None,
    which: str = "max_deviation",
) -> dict:
    """
    Zwraca jedną reprezentatywną ścieżkę dopasowania dla pary – do wizualizacji
    Wykresu 4 (warping paths). Domyślnie wybiera okno o NAJWIĘKSZYM odchyleniu
    od diagonali (najbardziej wyrazista asynchronia).

    Zwraca słownik: window indeks, ścieżkę, surowe okna szeregów, daty.
    """
    window = window or config.WINDOW_SIZE
    radius = config.SAKOE_CHIBA_RADIUS if radius is None else radius

    a = series_a.to_numpy(dtype=float)
    b = series_b.to_numpy(dtype=float)
    idx = series_a.index
    n = len(a)
    step = config.WINDOW_STEP

    best = None
    start = 0
    while start + window <= n:
        end = start + window
        wa = _detrend(a[start:end])
        wb = _detrend(b[start:end])
        dist, path, acc = compute_dtw(wa, wb, radius=radius, method="classic")
        dev = path_diagonal_deviation(path)
        lag = lead_lag_from_path(path)
        score = dev if which == "max_deviation" else -dist
        if best is None or score > best["score"]:
            best = {
                "score": score,
                "start": start,
                "end": end,
                "path": path,
                "acc": acc,
                "wa": wa,
                "wb": wb,
                "lag": lag,
                "dev": dev,
                "dist": dist,
                "start_date": idx[start],
                "end_date": idx[end - 1],
            }
        start += step
    return best


# --------------------------------------------------------------------------- #
# 3. ANALIZA WSZYSTKICH PAR + TABELA PODSUMOWUJĄCA
# --------------------------------------------------------------------------- #
def analyze_all_pairs(norm_prices: pd.DataFrame) -> dict:
    """
    Pełna analiza DTW dla wszystkich par z config.PAIRS.

    DTW prowadzimy na ZNORMALIZOWANYCH SZEREGACH CENOWYCH, ponieważ to one
    niosą strukturę CYKLU i przesunięć fazowych (lead-lag). Stopy zwrotu są
    zróżnicowane i niemal pozbawione pamięci fazy, więc służą wyłącznie do
    analizy korelacji Pearsona (punkt odniesienia).

    Zwraca słownik:
      {
        'windows': {(A,B): DataFrame sliding-window},
        'paths':   {(A,B): dict reprezentatywnej ścieżki},
        'summary': DataFrame tabeli podsumowującej,
        'yearly_lag': DataFrame lead-lag w podziale na lata,
      }
    """
    windows: dict[tuple[str, str], pd.DataFrame] = {}
    paths: dict[tuple[str, str], dict] = {}
    summary_rows = []
    yearly_lag_records = []

    for a, b in config.PAIRS:
        wdf = sliding_window_dtw(norm_prices[a], norm_prices[b])
        windows[(a, b)] = wdf
        paths[(a, b)] = representative_path(norm_prices[a], norm_prices[b])

        mean_dist = wdf["dtw_distance"].mean()
        std_dist = wdf["dtw_distance"].std(ddof=0)
        mean_lag = wdf["lead_lag_days"].mean()
        direction = direction_label(mean_lag, a, b)

        summary_rows.append({
            "Para surowców": f"{a} vs {b}",
            "Średnia odległość DTW": round(mean_dist, 4),
            "Odchylenie std. DTW": round(std_dist, 4),
            "Średnie przesunięcie fazowe [dni]": round(mean_lag, 3),
            "Kierunek (co wyprzedza)": direction,
        })

        # lead-lag w podziale na lata (do Wykresu 5)
        wdf_year = wdf.copy()
        wdf_year["rok"] = wdf_year.index.year
        for year, grp in wdf_year.groupby("rok"):
            yearly_lag_records.append({
                "Para": f"{a} vs {b}",
                "Rok": int(year),
                "Średni lead-lag [dni]": grp["lead_lag_days"].mean(),
            })

    summary = pd.DataFrame(summary_rows)
    yearly_lag = pd.DataFrame(yearly_lag_records)

    # Reprezentatywne okno do Wykresu 6 (czytelny cykl Ropa vs Lit)
    fig6_pair = ("Ropa WTI", "Lit")
    illustrative = illustrative_path(norm_prices[fig6_pair[0]],
                                     norm_prices[fig6_pair[1]])

    return {
        "windows": windows,
        "paths": paths,
        "summary": summary,
        "yearly_lag": yearly_lag,
        "illustrative": {fig6_pair: illustrative},
    }


if __name__ == "__main__":
    import data_loader
    ds = data_loader.load_dataset()
    res = analyze_all_pairs(ds["norm_prices"])
    print("\n=== Korelacja Pearsona (cały okres) ===")
    print(pearson_full(ds["returns"]).round(3))
    print("\n=== Tabela podsumowująca DTW ===")
    print(res["summary"].to_string(index=False))
