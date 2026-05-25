"""
visualizations.py
==================
Generuje sześć wykresów (PNG, 300 DPI) wymaganych w Rozdziale 3:

  Wykres 1 – trzy znormalizowane szeregi cenowe z adnotacjami wydarzeń.
  Wykres 2 – heatmapa korelacji Pearsona w oknach rocznych.
  Wykres 3 – odległości DTW w czasie (sliding window) dla trzech par.
  Wykres 4 – ścieżki dopasowania (warping paths) z odchyleniem od diagonali.
  Wykres 5 – przesunięcia fazowe (lead-lag) w dniach w podziale na lata.
  Wykres 6 – porównanie szeregów przed i po dopasowaniu DTW (Ropa vs Lit).
"""

from __future__ import annotations
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.lines import Line2D
import seaborn as sns

import config

# --------------------------------------------------------------------------- #
# Globalny styl
# --------------------------------------------------------------------------- #
plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 11,
    "axes.titlesize": 13,
    "axes.titleweight": "bold",
    "axes.labelsize": 11,
    "axes.grid": True,
    "grid.alpha": 0.25,
    "grid.linewidth": 0.6,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
    "savefig.bbox": "tight",
    "savefig.facecolor": "white",
})

DPI = config.FIG_DPI
PAL = config.PALETTE


def _save(fig, name: str) -> str:
    path = config.FIG_DIR / name
    fig.savefig(path, dpi=DPI)
    plt.close(fig)
    print(f"[viz] Zapisano: {path.name}")
    return str(path)


def _annotate_events(ax, y_frac: float = 0.96):
    """Pionowe linie i etykiety kluczowych wydarzeń rynkowych."""
    ymin, ymax = ax.get_ylim()
    for ev in config.EVENTS:
        d = pd.Timestamp(ev["date"])
        ax.axvline(d, color="#888888", linestyle="--", linewidth=1.0, alpha=0.7, zorder=1)
        ax.text(
            d, ymin + y_frac * (ymax - ymin), f" {ev['short']}",
            rotation=90, va="top", ha="left", fontsize=8.5,
            color="#444444", alpha=0.9,
        )


# --------------------------------------------------------------------------- #
# WYKRES 1 – znormalizowane szeregi cenowe
# --------------------------------------------------------------------------- #
def fig1_normalized_series(norm_prices: pd.DataFrame) -> str:
    fig, ax = plt.subplots(figsize=(13, 6))
    for label in ["Ropa WTI", "Miedź", "Lit"]:
        ax.plot(norm_prices.index, norm_prices[label],
                label=label, color=PAL[label], linewidth=1.6, alpha=0.9)

    ax.set_title("Wykres 1. Znormalizowane szeregi cenowe surowców (2019–2026)\n"
                 "z zaznaczonymi kluczowymi wydarzeniami rynkowymi")
    ax.set_xlabel("Data")
    ax.set_ylabel("Cena znormalizowana (z-score)")
    ax.xaxis.set_major_locator(mdates.YearLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.legend(loc="upper left", framealpha=0.9)
    _annotate_events(ax)
    fig.tight_layout()
    return _save(fig, "wykres_1_szeregi_znormalizowane.png")


# --------------------------------------------------------------------------- #
# WYKRES 2 – heatmapa korelacji Pearsona w oknach rocznych
# --------------------------------------------------------------------------- #
def fig2_yearly_pearson(yearly_corr: pd.DataFrame) -> str:
    data = yearly_corr.drop(columns=["N_obs"], errors="ignore")
    fig, ax = plt.subplots(figsize=(9, 6.5))
    sns.heatmap(
        data, annot=True, fmt=".2f", cmap="RdBu_r", center=0,
        vmin=-1, vmax=1, linewidths=0.5, linecolor="white",
        cbar_kws={"label": "Korelacja Pearsona"}, ax=ax,
    )
    ax.set_title("Wykres 2. Korelacja Pearsona w oknach rocznych\n"
                 "(niestabilność zależności liniowych między surowcami)")
    ax.set_xlabel("Para surowców")
    ax.set_ylabel("Rok")
    plt.setp(ax.get_xticklabels(), rotation=20, ha="right")
    fig.tight_layout()
    return _save(fig, "wykres_2_heatmapa_korelacji_roczna.png")


# --------------------------------------------------------------------------- #
# WYKRES 3 – odległości DTW w czasie (sliding window)
# --------------------------------------------------------------------------- #
def fig3_dtw_distance_over_time(windows: dict) -> str:
    fig, ax = plt.subplots(figsize=(13, 6))
    colors = ["#1f77b4", "#d62728", "#2ca02c"]
    for (pair, wdf), c in zip(windows.items(), colors):
        a, b = pair
        ax.plot(wdf.index, wdf["dtw_distance"], label=f"{a} vs {b}",
                color=c, linewidth=1.8, alpha=0.85)

    ax.set_title("Wykres 3. Odległość DTW w czasie (okno przesuwne 60 dni, krok 20 dni)\n"
                 "Wyższa wartość = większa rozbieżność dynamiki cykli")
    ax.set_xlabel("Data (środek okna)")
    ax.set_ylabel("Odległość DTW")
    ax.xaxis.set_major_locator(mdates.YearLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.legend(loc="upper right", framealpha=0.9)
    _annotate_events(ax, y_frac=0.99)
    fig.tight_layout()
    return _save(fig, "wykres_3_dtw_odleglosci_czas.png")


# --------------------------------------------------------------------------- #
# WYKRES 4 – ścieżki dopasowania (warping paths)
# --------------------------------------------------------------------------- #
def fig4_warping_paths(paths: dict) -> str:
    fig, axes = plt.subplots(1, 3, figsize=(16, 5.5))
    for ax, (pair, info) in zip(axes, paths.items()):
        a, b = pair
        path = np.array(info["path"])
        w = config.WINDOW_SIZE
        # diagonala idealnej synchronizacji
        ax.plot([0, w - 1], [0, w - 1], color="#999999", linestyle="--",
                linewidth=1.4, label="Idealna synchronizacja (diagonala)")
        # ścieżka dopasowania
        ax.plot(path[:, 0], path[:, 1], color="#d62728", linewidth=2.2,
                label="Ścieżka dopasowania DTW")
        # wypełnienie odchylenia od diagonali
        ax.fill_between(path[:, 0], path[:, 0], path[:, 1],
                        color="#d62728", alpha=0.12)

        lag = info["lag"]
        dev = info["dev"]
        sd = pd.Timestamp(info["start_date"]).strftime("%m.%Y")
        ed = pd.Timestamp(info["end_date"]).strftime("%m.%Y")
        ax.set_title(f"{a} vs {b}\nokno {sd}–{ed}\n"
                     f"lead-lag = {lag:+.1f} dni, odchylenie = {dev:.1f}",
                     fontsize=11)
        ax.set_xlabel(f"Indeks: {a}")
        ax.set_ylabel(f"Indeks: {b}")
        ax.set_xlim(0, w - 1)
        ax.set_ylim(0, w - 1)
        ax.set_aspect("equal", adjustable="box")
        ax.legend(loc="upper left", fontsize=8)

    fig.suptitle("Wykres 4. Ścieżki dopasowania DTW (warping paths) "
                 "z odchyleniem od diagonali synchronizacji",
                 fontsize=14, fontweight="bold", y=1.02)
    fig.tight_layout()
    return _save(fig, "wykres_4_sciezki_dopasowania.png")


# --------------------------------------------------------------------------- #
# WYKRES 5 – lead-lag w dniach, w podziale na lata
# --------------------------------------------------------------------------- #
def fig5_lead_lag_yearly(yearly_lag: pd.DataFrame) -> str:
    pivot = yearly_lag.pivot(index="Rok", columns="Para",
                             values="Średni lead-lag [dni]")
    # zachowanie kolejności par z config
    pair_order = [f"{a} vs {b}" for a, b in config.PAIRS]
    pivot = pivot.reindex(columns=[p for p in pair_order if p in pivot.columns])

    fig, ax = plt.subplots(figsize=(13, 6.5))
    years = pivot.index.to_numpy()
    n_pairs = pivot.shape[1]
    bar_w = 0.8 / n_pairs
    colors = ["#1f77b4", "#d62728", "#2ca02c"]

    for i, (col, c) in enumerate(zip(pivot.columns, colors)):
        offset = (i - (n_pairs - 1) / 2) * bar_w
        ax.bar(years + offset, pivot[col].to_numpy(), width=bar_w,
               label=col, color=c, alpha=0.85, edgecolor="white", linewidth=0.5)

    ax.axhline(0, color="#333333", linewidth=1.0)
    ax.set_title("Wykres 5. Średnie przesunięcie fazowe (lead-lag) w podziale na lata\n"
                 "Wartość > 0: pierwszy surowiec w parze wyprzedza drugi; < 0: odwrotnie")
    ax.set_xlabel("Rok")
    ax.set_ylabel("Średni lead-lag [dni sesyjne]")
    ax.set_xticks(years)
    ax.legend(loc="best", framealpha=0.9)
    fig.tight_layout()
    return _save(fig, "wykres_5_lead_lag_roczny.png")


# --------------------------------------------------------------------------- #
# WYKRES 6 – porównanie przed/po dopasowaniu DTW (Ropa vs Lit)
# --------------------------------------------------------------------------- #
def fig6_alignment_before_after(results: dict) -> str:
    pair = ("Ropa WTI", "Lit")
    illustrative = results.get("illustrative", {})
    info = illustrative.get(pair)
    if info is None:                       # fallback na ścieżkę reprezentatywną
        info = results["paths"].get(pair) or list(results["paths"].values())[0]
        pair = next((k for k, v in results["paths"].items() if v is info), pair)
    a_label, b_label = pair

    wa = np.asarray(info["wa"])   # zdetrendowane (i lekko wygładzone) okno
    wb = np.asarray(info["wb"])
    path = np.asarray(info["path"])

    fig, axes = plt.subplots(1, 2, figsize=(15, 5.8))

    # --- przed dopasowaniem (wspólna oś czasu) ---
    ax0 = axes[0]
    ax0.plot(wa, color=PAL[a_label], linewidth=2.2, label=a_label)
    ax0.plot(wb, color=PAL[b_label], linewidth=2.2, label=b_label)
    ax0.set_title("Przed dopasowaniem (wspólna oś czasu)\n"
                  "widoczne przesunięcie fazowe między cyklami")
    ax0.set_xlabel("Dzień w oknie")
    ax0.set_ylabel("Składowa cykliczna (znormalizowana)")
    ax0.legend(loc="upper right")

    # --- po dopasowaniu DTW: linie łączą dopasowane obserwacje ---
    ax1 = axes[1]
    offset = max(np.ptp(wa), np.ptp(wb)) * 0.9 + 0.5
    ax1.plot(np.arange(len(wa)), wa + offset, color=PAL[a_label],
             linewidth=2.2, label=a_label)
    ax1.plot(np.arange(len(wb)), wb - offset, color=PAL[b_label],
             linewidth=2.2, label=b_label)
    # rysujemy co trzecią parę dopasowania, by wykres był czytelny
    for (i, j) in path[::3]:
        ax1.plot([i, j], [wa[i] + offset, wb[j] - offset],
                 color="#9aa0a6", linewidth=0.6, alpha=0.55, zorder=0)
    ax1.set_title(f"Po dopasowaniu DTW\n"
                  f"szare linie łączą dopasowane obserwacje "
                  f"(lead-lag = {info['lag']:+.1f} dni)")
    ax1.set_xlabel("Dzień w oknie")
    ax1.set_ylabel("Składowa cykliczna (z przesunięciem pionowym)")
    ax1.legend(loc="upper right")

    sd = pd.Timestamp(info["start_date"]).strftime("%m.%Y")
    ed = pd.Timestamp(info["end_date"]).strftime("%m.%Y")
    fig.suptitle(f"Wykres 6. Porównanie szeregów przed i po dopasowaniu DTW: "
                 f"{a_label} vs {b_label} (okno {sd}–{ed})",
                 fontsize=14, fontweight="bold", y=1.02)
    fig.tight_layout()
    return _save(fig, "wykres_6_przed_po_dopasowaniu.png")


# --------------------------------------------------------------------------- #
# WYKRES 7 – rozkłady bootstrap (istotność lead-lag)
# --------------------------------------------------------------------------- #
def fig7_bootstrap(distributions: dict, summary: pd.DataFrame) -> str:
    obs_map = dict(zip(summary["Para surowców"],
                       summary["Średnie przesunięcie fazowe [dni]"]))
    n = len(distributions)
    fig, axes = plt.subplots(1, n, figsize=(5.2 * n, 5))
    if n == 1:
        axes = [axes]
    colors = ["#1f77b4", "#d62728", "#2ca02c"]

    for ax, ((a, b), null), c in zip(axes, distributions.items(), colors):
        key = f"{a} vs {b}"
        observed = float(obs_map.get(key, 0.0))
        ax.hist(null, bins=40, color=c, alpha=0.55, edgecolor="white",
                label="Rozkład H0 (bootstrap)")
        lo, hi = np.percentile(null, [2.5, 97.5])
        ax.axvline(lo, color="#555555", linestyle=":", linewidth=1.2)
        ax.axvline(hi, color="#555555", linestyle=":", linewidth=1.2,
                   label="Przedział 95% H0")
        ax.axvline(observed, color="black", linewidth=2.4,
                   label=f"Obserwowany ({observed:+.2f})")
        p = (np.abs(null) >= abs(observed)).mean()
        p = max(p, 1.0 / (len(null) + 1))
        sig = "istotny" if p < config.BOOTSTRAP_ALPHA else "nieistotny"
        ax.set_title(f"{key}\np = {p:.3f} ({sig})", fontsize=11)
        ax.set_xlabel("Lead-lag [dni]")
        ax.set_ylabel("Liczność")
        ax.legend(fontsize=8, loc="upper right")

    fig.suptitle("Wykres 7. Test istotności przesunięcia fazowego "
                 "(bootstrap permutacyjny)",
                 fontsize=14, fontweight="bold", y=1.03)
    fig.tight_layout()
    return _save(fig, "wykres_7_bootstrap_istotnosc.png")


# --------------------------------------------------------------------------- #
# WYKRES 8 – analiza wrażliwości (odległość DTW vs parametry)
# --------------------------------------------------------------------------- #
def fig8_sensitivity(sens: pd.DataFrame) -> str:
    pairs = list(dict.fromkeys(sens["Para surowców"]))
    fig, axes = plt.subplots(1, len(pairs), figsize=(5.2 * len(pairs), 4.8),
                             sharey=True)
    if len(pairs) == 1:
        axes = [axes]

    for ax, pair in zip(axes, pairs):
        sub = sens[sens["Para surowców"] == pair]
        pivot = sub.pivot(index="Okno [dni]", columns="Promień Sakoe-Chiba",
                          values="Średnia odległość DTW")
        sns.heatmap(pivot, annot=True, fmt=".1f", cmap="viridis",
                    cbar_kws={"label": "Śr. odległość DTW"}, ax=ax)
        ax.set_title(pair, fontsize=11)
        ax.set_xlabel("Promień Sakoe-Chiba")
        ax.set_ylabel("Okno [dni]")

    fig.suptitle("Wykres 8. Analiza wrażliwości: średnia odległość DTW "
                 "w siatce parametrów",
                 fontsize=14, fontweight="bold", y=1.04)
    fig.tight_layout()
    return _save(fig, "wykres_8_analiza_wrazliwosci.png")


# --------------------------------------------------------------------------- #
# WYKRES 9 – kontrola: DTW na cenach vs na stopach zwrotu
# --------------------------------------------------------------------------- #
def fig9_price_vs_return_control(summary_prices: pd.DataFrame,
                                 summary_returns: pd.DataFrame) -> str:
    pairs = summary_prices["Para surowców"].tolist()
    dist_p = summary_prices["Średnia odległość DTW"].to_numpy()
    dist_r = summary_returns.set_index("Para surowców").loc[
        pairs, "Średnia odległość DTW"].to_numpy()

    fig, ax = plt.subplots(figsize=(11, 6))
    x = np.arange(len(pairs))
    bw = 0.38
    ax.bar(x - bw / 2, dist_p, width=bw, label="DTW na cenach (analiza główna)",
           color="#2a6f97", alpha=0.9, edgecolor="white")
    ax.bar(x + bw / 2, dist_r, width=bw, label="DTW na stopach zwrotu (kontrola)",
           color="#bc6c25", alpha=0.9, edgecolor="white")

    for xi, (vp, vr) in enumerate(zip(dist_p, dist_r)):
        ax.text(xi - bw / 2, vp + 0.4, f"{vp:.1f}", ha="center", fontsize=9)
        ax.text(xi + bw / 2, vr + 0.4, f"{vr:.1f}", ha="center", fontsize=9)

    ax.set_title("Wykres 9. Analiza kontrolna: odległość DTW na cenach vs na stopach zwrotu\n"
                 "Zróżnicowanie par widoczne na cenach zanika na stopach zwrotu "
                 "(sygnał tkwi w strukturze cyklu, nie w dziennym szumie)")
    ax.set_ylabel("Średnia odległość DTW")
    ax.set_xticks(x)
    ax.set_xticklabels(pairs)
    ax.legend(loc="lower right", framealpha=0.9)
    fig.tight_layout()
    return _save(fig, "wykres_9_kontrola_ceny_vs_zwroty.png")


# --------------------------------------------------------------------------- #
# WYKRES 10 – walidacja proxy: LIT ETF vs ceny spot węglanu litu
# --------------------------------------------------------------------------- #
def fig10_proxy_validation(prices: pd.DataFrame,
                           li_spot: "pd.Series") -> str:
    import pandas as pd
    # Wyrównaj indeksy do wspólnego okresu
    common = prices.index.intersection(li_spot.index)
    lit  = prices.loc[common, "Lit"]
    spot = li_spot.loc[common]

    def z(s): return (s - s.mean()) / s.std()
    lit_z  = z(lit)
    spot_z = z(spot)
    diff   = lit_z - spot_z

    corr_price = lit_z.corr(spot_z)

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(13, 8), sharex=True)

    ax1.plot(lit_z.index,  lit_z,  color=PAL["Lit"],   lw=1.8,
             label="LIT ETF (dzienna rozdzielczość)")
    ax1.plot(spot_z.index, spot_z, color="#e76f51",     lw=2.2, alpha=0.85,
             label="Li₂CO₃ spot – Chiny EXW (tygodniowy, interpolowany)")
    ax1.set_title(
        f"Wykres 10a. LIT ETF vs fizyczna cena spot węglanu litu "
        f"(znormalizowane, 2019–2024)\n"
        f"Korelacja na poziomie cen: r = {corr_price:.2f}  |  "
        f"Wniosek: ETF uchwytuje strukturę cyklu, zawiera komponent spekulacyjny",
        fontsize=11, fontweight="bold")
    ax1.set_ylabel("Wartość znormalizowana (z-score)")
    ax1.legend(loc="upper left", framealpha=0.9)
    ax1.grid(True, alpha=0.25)
    ax1.axhline(0, color="#aaa", lw=0.7)

    for d, lab in [("2020-03-15", "COVID"), ("2022-02-24", "Wojna"),
                   ("2022-11-01", "Szczyt\nlitu")]:
        ts = pd.Timestamp(d)
        if ts in lit_z.index or (lit_z.index.min() < ts < lit_z.index.max()):
            ax1.axvline(ts, color="#888", ls="--", lw=1.0, alpha=0.7)
            ax1.text(ts, ax1.get_ylim()[1] * 0.85, f" {lab}",
                     fontsize=8, color="#444")

    ax2.fill_between(diff.index, diff, 0, where=diff > 0,
                     alpha=0.45, color=PAL["Lit"],
                     label="LIT ETF > spot (premia spekulacyjna ETF)")
    ax2.fill_between(diff.index, diff, 0, where=diff < 0,
                     alpha=0.45, color="#e76f51",
                     label="Spot > LIT ETF (rynek fizyczny droższy)")
    ax2.axhline(0, color="#333", lw=0.8)
    ax2.set_title(
        "Wykres 10b. Rozbieżność LIT ETF – spot (składowa spekulacyjna ETF)\n"
        "Zielony: ETF zdyskontował przyszły boom; pomarańczowy: spot droższy od wyceny rynkowej",
        fontsize=11)
    ax2.set_ylabel("Różnica (z-score)")
    ax2.set_xlabel("Data")
    ax2.legend(loc="upper left", framealpha=0.9)
    ax2.grid(True, alpha=0.25)
    ax2.xaxis.set_major_locator(mdates.YearLocator())
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))

    fig.tight_layout()
    return _save(fig, "wykres_10_proxy_lit_etf_vs_spot.png")
def generate_all(norm_prices, yearly_corr, results) -> list[str]:
    paths_out = []
    paths_out.append(fig1_normalized_series(norm_prices))
    paths_out.append(fig2_yearly_pearson(yearly_corr))
    paths_out.append(fig3_dtw_distance_over_time(results["windows"]))
    paths_out.append(fig4_warping_paths(results["paths"]))
    paths_out.append(fig5_lead_lag_yearly(results["yearly_lag"]))
    paths_out.append(fig6_alignment_before_after(results))
    return paths_out
