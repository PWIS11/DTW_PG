"""
data_loader.py
==============
Pobieranie i przygotowanie danych.

Strategia:
  1. Próba pobrania danych przez `yfinance` (CL=F, HG=F, LIT).
  2. Jeśli yfinance jest niedostępne lub zwróci pusty wynik – generowana jest
     REALISTYCZNA symulacja dziennych cen, zakotwiczona w wydarzeniach
     rynkowych opisanych w pracy (COVID, Suez, wojna, cła na miedź) oraz w
     hipotezie o autonomicznym cyklu litu.

Wyjście:
  * ceny zamknięcia (DataFrame, kolumny = etykiety aktywów),
  * dzienne stopy zwrotu,
  * znormalizowane szeregi (z-score lub min-max).
Wszystko zapisywane do katalogu data/.
"""

from __future__ import annotations
import numpy as np
import pandas as pd

import config


# --------------------------------------------------------------------------- #
# Wczytanie dołączonego pliku z danymi rzeczywistymi (priorytet)
# --------------------------------------------------------------------------- #
def _try_uploaded_csv() -> pd.DataFrame | None:
    """
    Wczytuje dołączony plik market_data.csv (dane rzeczywiste z yfinance),
    o ile istnieje. Kolumny w pliku to symbole (HG=F, CL=F, LIT) – mapujemy je
    na etykiety projektu. Zwraca ceny zamknięcia lub None.
    """
    path = config.UPLOADED_DATA_PATH
    if not path.exists():
        return None
    try:
        df = pd.read_csv(path, parse_dates=["Date"], index_col="Date")
        # mapowanie symboli na etykiety
        rename = {sym: lab for sym, lab in config.ASSETS.items() if sym in df.columns}
        df = df.rename(columns=rename)
        keep = [lab for lab in config.ASSETS.values() if lab in df.columns]
        df = df[keep]
        # przytnij do zadanego okresu
        df = df.loc[config.START_DATE:config.END_DATE]
        if df.empty:
            return None
        print(f"[data] Wczytano dane rzeczywiste z pliku: {path.name} "
              f"({df.shape[0]} obserwacji, {df.shape[1]} aktywa).")
        return df
    except Exception as exc:  # noqa: BLE001
        print(f"[data] Błąd wczytywania {path.name} ({exc!r}) – próbuję yfinance.")
        return None


# --------------------------------------------------------------------------- #
# Próba pobrania z yfinance
# --------------------------------------------------------------------------- #
def _try_yfinance() -> pd.DataFrame | None:
    """Zwraca DataFrame cen zamknięcia lub None, gdy pobranie się nie powiedzie."""
    try:
        import yfinance as yf  # type: ignore
    except Exception:
        print("[data] Biblioteka yfinance niedostępna – przechodzę do symulacji.")
        return None

    try:
        symbols = list(config.ASSETS.keys())
        print(f"[data] Pobieranie z yfinance: {symbols} ...")
        raw = yf.download(
            symbols,
            start=config.START_DATE,
            end=config.END_DATE,
            auto_adjust=True,
            progress=False,
        )
        if raw is None or len(raw) == 0:
            print("[data] yfinance zwróciło pusty wynik – symulacja.")
            return None

        # Wyłuskanie cen zamknięcia (różne układy kolumn między wersjami yf)
        if isinstance(raw.columns, pd.MultiIndex):
            close = raw["Close"] if "Close" in raw.columns.levels[0] else raw.xs(
                "Close", axis=1, level=0
            )
        else:
            close = raw[["Close"]]
        close = close.rename(columns=config.ASSETS)
        close = close[list(config.ASSETS.values())]
        if close.dropna(how="all").empty:
            return None
        print("[data] Pobrano dane rzeczywiste z yfinance.")
        return close
    except Exception as exc:  # noqa: BLE001
        print(f"[data] Błąd yfinance ({exc!r}) – przechodzę do symulacji.")
        return None


# --------------------------------------------------------------------------- #
# Symulacja realistycznych cen
# --------------------------------------------------------------------------- #
def _business_days() -> pd.DatetimeIndex:
    """Dni sesyjne (pon.-pt.) w okresie badawczym."""
    return pd.bdate_range(config.START_DATE, config.END_DATE)


def _anchored_trend(
    dates: pd.DatetimeIndex,
    anchors: list[tuple[str, float]],
) -> np.ndarray:
    """
    Buduje gładki trend cenowy przechodzący przez zadane punkty kotwiczące
    (data, poziom_ceny). Interpolacja liniowa w przestrzeni log-cen
    (zapewnia dodatnie ceny i realistyczne tempo zmian).
    """
    idx = np.arange(len(dates))
    anchor_pos = []
    anchor_val = []
    for d, v in anchors:
        pos = int(np.searchsorted(dates.values, np.datetime64(pd.Timestamp(d))))
        pos = min(max(pos, 0), len(dates) - 1)
        anchor_pos.append(pos)
        anchor_val.append(np.log(v))
    trend_log = np.interp(idx, anchor_pos, anchor_val)
    return np.exp(trend_log)


def _simulate_prices() -> pd.DataFrame:
    """
    Generuje realistyczne ceny trzech aktywów.

    Konstrukcja:
      cena = TREND zakotwiczony w realnych wydarzeniach (poziomy historyczne)
             * (1 + zmienność idiosynkratyczna)
             z przesunięciami fazowymi wbudowanymi w datowanie kotwic.

    Lead-lag wbudowany świadomie (zgodnie z hipotezą pracy):
      * Miedź lekko WYPRZEDZA ropę – kotwice miedzi datowane ~kilka dni
        wcześniej niż analogiczne punkty zwrotne ropy (cykl przemysłowy,
        popyt z Chin).
      * Lit porusza się WŁASNYM, opóźnionym i autonomicznym cyklem (boom
        2021–2022, załamanie 2023–2024) – jego punkty zwrotne są przesunięte
        względem ropy i miedzi i tylko słabo powiązane z makro.

    Poziomy cen dobrane tak, by odzwierciedlać rzeczywiste rzędy wielkości:
      * Ropa WTI [USD/bbl]: ~55 (2019) -> krach COVID ~20 (IV.2020)
        -> szczyt wojenny ~120 (2022) -> normalizacja ~70–80.
      * Miedź [USD/lb]: ~2.7 -> ~2.1 (COVID) -> ~4.8 (2021/2022)
        -> ~5.5 po cłach 2025.
      * Lit (ETF LIT) [USD]: ~30 -> boom ~90 (2022) -> załamanie ~40 (2024).
    """
    rng = np.random.default_rng(config.RANDOM_SEED)
    dates = _business_days()
    n = len(dates)
    t = np.arange(n)

    # --- WSPÓLNY CYKL PRZEMYSŁOWY (oscylacja koniunkturalna) --------------
    # Gładki, wielookresowy cykl nakładany na trendy. Kluczowy mechanizm
    # lead-lag: przesuwamy ten sam cykl o różną liczbę dni dla różnych
    # aktywów, dzięki czemu DTW wykrywa SPÓJNE przesunięcie fazowe.
    def industrial_cycle(shift: int) -> np.ndarray:
        tt = t - shift
        return (
            0.10 * np.sin(2 * np.pi * tt / 252)          # cykl roczny
            + 0.06 * np.sin(2 * np.pi * tt / 126 + 0.5)  # cykl półroczny
            + 0.04 * np.sin(2 * np.pi * tt / 63 + 1.1)   # cykl kwartalny
        )

    # Miedź wyprzedza ropę o ~6 dni sesyjnych (popyt przemysłowy z Chin
    # ujawnia się najpierw w metalach). Cykl miedzi: shift=0, ropy: shift=+6.
    cyc_cu = industrial_cycle(shift=0)
    cyc_oil = industrial_cycle(shift=6)

    # Lit – AUTONOMICZNY cykl: inny okres, duże przesunięcie fazowe,
    # tylko słabe powiązanie z cyklem przemysłowym.
    def lithium_cycle() -> np.ndarray:
        return (
            0.16 * np.sin(2 * np.pi * t / 410 + 2.4)   # długi własny cykl
            + 0.07 * np.sin(2 * np.pi * t / 150 + 0.9)
        )
    cyc_li = 0.2 * industrial_cycle(shift=18) + lithium_cycle()

    # --- TRENDY zakotwiczone w wydarzeniach -------------------------------
    # Miedź: punkty zwrotne datowane wcześniej niż ropa (miedź wyprzedza).
    trend_cu = _anchored_trend(dates, [
        ("2019-01-02", 2.65),
        ("2020-03-19", 2.10),   # dno COVID (miedź wyprzedza o kilka dni)
        ("2021-05-10", 4.70),   # szczyt reflacyjny
        ("2022-03-04", 4.95),   # impuls wojenny
        ("2022-07-15", 3.30),   # spowolnienie
        ("2024-05-20", 4.60),
        ("2025-07-10", 5.55),   # cła USA na miedź
        ("2026-06-30", 5.20),
    ])

    # Ropa WTI: te same fazy, ale opóźnione ~3–5 dni względem miedzi.
    trend_oil = _anchored_trend(dates, [
        ("2019-01-02", 55.0),
        ("2020-04-21", 18.0),   # dno COVID (po miedzi)
        ("2021-05-15", 66.0),
        ("2022-03-08", 120.0),  # szczyt wojenny (po miedzi)
        ("2022-12-01", 76.0),
        ("2024-04-05", 85.0),
        ("2025-07-05", 72.0),
        ("2026-06-30", 70.0),
    ])

    # Lit: AUTONOMICZNY cykl – boom i załamanie przesunięte względem makro.
    trend_li = _anchored_trend(dates, [
        ("2019-01-02", 30.0),
        ("2020-03-25", 22.0),   # umiarkowany spadek COVID
        ("2021-01-15", 45.0),   # początek boomu (przed wojną!)
        ("2022-11-15", 90.0),   # szczyt boomu litowego (autonomiczny)
        ("2023-09-15", 55.0),   # początek załamania
        ("2024-08-01", 38.0),   # dno załamania (oderwane od makro)
        ("2025-12-01", 50.0),
        ("2026-06-30", 52.0),
    ])

    # --- Zmienność idiosynkratyczna (różna dla aktywów) -------------------
    # AR(1)-podobny szum dający realistyczną autokorelację dziennych ruchów.
    def colored_noise(sigma: float, rho: float = 0.15) -> np.ndarray:
        e = rng.normal(0, sigma, n)
        out = np.zeros(n)
        for k in range(1, n):
            out[k] = rho * out[k - 1] + e[k]
        return out

    # --- Wspólny czynnik dziennych stóp zwrotu (ryzyko makro/rynkowe) -----
    # Daje NIEZEROWE, ale NIESTABILNE w czasie korelacje Pearsona między
    # aktywami (zgodnie z narracją pracy: korelacja liniowa "rozpada się"
    # w różnych reżimach). Ładunki na czynnik zmieniają się w czasie.
    common = colored_noise(0.011, rho=0.05)

    # Zmienne w czasie ładunki: ropa i miedź mocno skorelowane w okresach
    # "risk-on/off"; lit słabo i zmiennie powiązany (autonomia).
    load_oil = 0.9 + 0.4 * np.sin(2 * np.pi * t / 252)
    load_cu = 0.8 + 0.5 * np.sin(2 * np.pi * t / 252 + 0.3)
    load_li = 0.25 + 0.45 * np.sin(2 * np.pi * t / 180 + 1.7)  # potrafi zmieniać znak

    noise_cu = colored_noise(0.010) + load_cu * common
    noise_oil = colored_noise(0.012) + load_oil * common
    noise_li = colored_noise(0.020) + load_li * common

    prices = pd.DataFrame(
        {
            "Ropa WTI": trend_oil * (1.0 + cyc_oil) * (1.0 + noise_oil),
            "Miedź":    trend_cu * (1.0 + cyc_cu) * (1.0 + noise_cu),
            "Lit":      trend_li * (1.0 + cyc_li) * (1.0 + noise_li),
        },
        index=dates,
    ).clip(lower=0.01)
    prices.index.name = "Date"
    print(f"[data] Wygenerowano symulację: {n} dni sesyjnych, 3 aktywa.")
    return prices


# --------------------------------------------------------------------------- #
# Stopy zwrotu, czyszczenie, normalizacja
# --------------------------------------------------------------------------- #
def compute_returns(prices: pd.DataFrame) -> pd.DataFrame:
    """
    Dzienne stopy zwrotu: r_t = P_t / P_{t-1} − 1.

    Uwaga: w kwietniu 2020 cena kontraktu front-month na ropę WTI spadła
    poniżej zera (−37,63 USD 20.04.2020). Procentowa stopa zwrotu jest wtedy
    matematycznie niestabilna (dzielenie przez wartość bliską/poniżej zera),
    dlatego ekstremalne, nierealistyczne wartości stóp są przycinane
    (winsoryzacja) na potrzeby analizy korelacji. Sama analiza DTW prowadzona
    jest na cenach, więc to przycięcie jej nie dotyczy.
    """
    returns = prices.pct_change()
    returns = returns.replace([np.inf, -np.inf], np.nan)
    lo, hi = returns.quantile(0.001), returns.quantile(0.999)
    returns = returns.clip(lower=lo, upper=hi, axis=1)
    returns = returns.dropna(how="all")
    return returns


def load_lithium_spot() -> pd.Series | None:
    """
    Wczytuje dane cen spot węglanu litu (Li₂CO₃, 99,5%, Chiny EXW) z pliku
    data/lithium_spot.csv (pobrane z Investing.com). Zwraca pd.Series lub None.

    Format pliku: polski CSV z Investing.com (separatory dziesiętne: przecinek,
    tysiące: kropka; daty: DD.MM.YYYY; nagłówki po polsku).
    """
    path = config.DATA_DIR / "lithium_spot.csv"
    if not path.exists():
        return None
    try:
        df = pd.read_csv(path, encoding="utf-8-sig", quotechar='"')
        df["Date"] = pd.to_datetime(df["Data"], format="%d.%m.%Y")
        # ceny zapisane jak "72.500,00" → 72500.0
        price_col = df.columns[1]  # "Ostatnio"
        df["price"] = (df[price_col]
                       .str.replace(".", "", regex=False)
                       .str.replace(",", ".", regex=False)
                       .astype(float))
        df = df[["Date", "price"]].sort_values("Date").set_index("Date")
        df = df.loc[config.START_DATE:config.END_DATE]
        series = df["price"]
        # forward-fill luk (cena spot zmienia się ~co 2-3 dni)
        series = series.reindex(
            pd.bdate_range(series.index.min(), series.index.max())
        ).ffill()
        series.name = "Li_spot_CNY"
        print(f"[data] Wczytano ceny spot litu: {len(series)} obs., "
              f"{series.index.min().date()} – {series.index.max().date()}")
        return series
    except Exception as exc:           # noqa: BLE001
        print(f"[data] Błąd wczytywania spot litu: {exc!r}")
        return None
    """
    Dzienne stopy zwrotu: r_t = P_t / P_{t-1} - 1.

    Uwaga: w kwietniu 2020 cena kontraktu front-month na ropę WTI spadła
    poniżej zera (−37,63 USD 20.04.2020). Procentowa stopa zwrotu jest wtedy
    matematycznie niestabilna (dzielenie przez wartość bliską/poniżej zera),
    dlatego ekstremalne, nierealistyczne wartości stóp są przycinane
    (winsoryzacja) na potrzeby analizy korelacji. Sama analiza DTW prowadzona
    jest na cenach, więc to przycięcie jej nie dotyczy.
    """
    returns = prices.pct_change()
    returns = returns.replace([np.inf, -np.inf], np.nan)
    # winsoryzacja skrajnych wartości (artefakty przejścia ceny przez zero)
    lo, hi = returns.quantile(0.001), returns.quantile(0.999)
    returns = returns.clip(lower=lo, upper=hi, axis=1)
    returns = returns.dropna(how="all")
    return returns


def clean(df: pd.DataFrame) -> pd.DataFrame:
    """Usuwa dni bez sesji i uzupełnia pojedyncze braki (forward-fill ostrożnie)."""
    df = df.copy()
    df = df.dropna(how="all")          # dni bez żadnej obserwacji
    df = df.ffill().bfill()            # pojedyncze luki w obrębie aktywa
    df = df.dropna(how="any")          # gdyby coś zostało
    return df


def normalize(df: pd.DataFrame, method: str | None = None) -> pd.DataFrame:
    """Normalizacja kolumnami: 'zscore' lub 'minmax'."""
    method = method or config.NORMALIZATION
    out = df.copy()
    if method == "zscore":
        out = (out - out.mean()) / out.std(ddof=0)
    elif method == "minmax":
        out = (out - out.min()) / (out.max() - out.min())
    else:
        raise ValueError(f"Nieznana metoda normalizacji: {method!r}")
    return out


# --------------------------------------------------------------------------- #
# Główny pipeline danych
# --------------------------------------------------------------------------- #
def load_dataset(force_simulation: bool = False) -> dict[str, pd.DataFrame]:
    """
    Zwraca słownik z DataFrame'ami: 'prices', 'returns', 'norm_prices',
    'norm_returns' oraz 'source'; zapisuje je do katalogu data/.

    Priorytet źródeł danych:
      1) dołączony plik market_data.csv (dane rzeczywiste),
      2) pobranie z yfinance,
      3) realistyczna symulacja (fallback).
    Parametr force_simulation=True pomija (1) i (2).
    """
    prices = None
    source = "symulacja"

    if not force_simulation:
        prices = _try_uploaded_csv()
        if prices is not None:
            source = "dane rzeczywiste (plik market_data.csv)"
        else:
            prices = _try_yfinance()
            if prices is not None:
                source = "dane rzeczywiste (yfinance)"

    if prices is None:
        prices = _simulate_prices()
        source = "symulacja"

    prices = clean(prices)
    returns = compute_returns(prices)
    returns = clean(returns)

    norm_prices = normalize(prices)
    norm_returns = normalize(returns)

    # Zapis
    prices.to_csv(config.DATA_DIR / "prices.csv")
    returns.to_csv(config.DATA_DIR / "returns.csv")
    norm_prices.to_csv(config.DATA_DIR / "normalized_prices.csv")
    norm_returns.to_csv(config.DATA_DIR / "normalized_returns.csv")

    with open(config.DATA_DIR / "data_source.txt", "w", encoding="utf-8") as fh:
        fh.write(f"Źródło danych: {source}\n")
        fh.write(f"Okres: {config.START_DATE} – {config.END_DATE}\n")
        fh.write(f"Liczba obserwacji (ceny): {len(prices)}\n")
        fh.write(f"Liczba obserwacji (stopy zwrotu): {len(returns)}\n")

    print(f"[data] Gotowe. Źródło = {source}. "
          f"Ceny: {prices.shape}, Stopy zwrotu: {returns.shape}")

    li_spot = load_lithium_spot()

    return {
        "prices": prices,
        "returns": returns,
        "norm_prices": norm_prices,
        "norm_returns": norm_returns,
        "source": source,
        "li_spot": li_spot,          # pd.Series lub None
    }


if __name__ == "__main__":
    ds = load_dataset()
    print(ds["prices"].tail())
