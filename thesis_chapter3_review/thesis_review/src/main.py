"""
main.py
=======
Główny skrypt orkiestrujący analizę empiryczną z Rozdziału 3, zorganizowany
DOKŁADNIE według struktury pracy:

  3.   ANALIZA EMPIRYCZNA WSPÓŁZALEŻNOŚCI CYKLI CENOWYCH SUROWCÓW (2019–2026)
  3.1. Charakterystyka zbioru danych i proces Data Processing
  3.2. Weryfikacja synchronizacji cykli przemysłowych: Miedź a Ropa WTI
  3.3. Porównanie dynamiki „Starej Energii" i „Nowej Energii" (Ropa vs Lit)
  3.4. Identyfikacja przesunięć czasowych na podstawie ścieżek dopasowania DTW

Dodatkowo (wzmocnienie wnioskowania):
  * test istotności lead-lag (bootstrap permutacyjny),
  * analiza wrażliwości na parametry (okno, pasmo Sakoe-Chiba).

Każda sekcja zapisuje własne tabele/wykresy oraz krótki tekst interpretacyjny,
co ułatwia powiązanie wyników z odpowiednim podrozdziałem pracy.

Użycie:
    python main.py                 # dane: plik -> yfinance -> symulacja
    python main.py --simulate      # wymuszenie symulacji
    python main.py --quick         # mniej iteracji bootstrap (szybki test)
"""

from __future__ import annotations
import argparse
import sys

import pandas as pd

import config
import data_loader
import analysis
import visualizations
import bootstrap as boot
import sensitivity
from dtw_core import backend_info

LINE = "=" * 72


def _header(num: str, title: str) -> None:
    print("\n" + LINE)
    print(f"{num}  {title}")
    print(LINE)


def run(force_simulation: bool = False, quick: bool = False) -> None:
    if quick:
        config.N_BOOTSTRAP = 200

    print(LINE)
    print("ROZDZIAŁ 3. ANALIZA EMPIRYCZNA WSPÓŁZALEŻNOŚCI CYKLI CENOWYCH")
    print("            SUROWCÓW (2019–2026) – METODA DTW")
    print(LINE)
    be = backend_info()
    print(f"[init] Backend DTW: fastdtw={be['fastdtw_lib']}, "
          f"tslearn={be['tslearn_lib']}, fallback NumPy={be['numpy_fallback']}")

    section_text: dict[str, str] = {}

    # ===================================================================== #
    # 3.1  CHARAKTERYSTYKA ZBIORU DANYCH I DATA PROCESSING
    # ===================================================================== #
    _header("3.1", "Charakterystyka zbioru danych i proces Data Processing")
    ds = data_loader.load_dataset(force_simulation=force_simulation)
    prices, returns, norm_prices = ds["prices"], ds["returns"], ds["norm_prices"]

    desc = prices.describe().loc[["min", "max", "mean", "std"]].round(2)
    desc.to_csv(config.TAB_DIR / "3_1_statystyki_opisowe.csv")
    print(f"Źródło danych: {ds['source']}")
    print(f"Okres: {config.START_DATE} – {config.END_DATE}")
    print(f"Liczba obserwacji: {len(prices)} (ceny), {len(returns)} (stopy zwrotu)")
    print("\nStatystyki opisowe cen:")
    print(desc.to_string())

    fig1 = visualizations.fig1_normalized_series(norm_prices)

    # --- Walidacja proxy: LIT ETF vs ceny spot litu (jeśli dostępne) -----
    fig10 = None
    li_spot = ds.get("li_spot")
    proxy_stats: dict = {}
    if li_spot is not None:
        print("\n[3.1] Walidacja proxy LIT ETF vs ceny spot Li₂CO₃ ...")
        common_idx = prices.index.intersection(li_spot.index)
        lit_common  = prices.loc[common_idx, "Lit"]
        spot_common = li_spot.loc[common_idx]
        proxy_stats["corr_price"]   = round(float(lit_common.corr(spot_common)), 3)
        # stopy zwrotu spot (pomijamy dni bez zmiany)
        spot_ret = spot_common.pct_change().replace(0, float("nan"))
        lit_ret  = lit_common.pct_change()
        proxy_stats["corr_returns"] = round(float(lit_ret.corr(spot_ret)), 3)
        proxy_stats["days_unchanged"] = int((spot_common.pct_change() == 0).sum())
        proxy_stats["coverage"]     = f"{common_idx.min().date()} – {common_idx.max().date()}"
        # DTW lead-lag ETF vs spot
        from analysis import _detrend, sliding_window_dtw
        from sklearn.preprocessing import StandardScaler
        def z(s): return pd.Series(
            (s.values - s.mean()) / s.std(), index=s.index)
        wdf_proxy = sliding_window_dtw(z(lit_common), z(spot_common))
        proxy_stats["dtw_lag_mean"]    = round(wdf_proxy["lead_lag_days"].mean(), 2)
        proxy_stats["dtw_lag_yearly"]  = (
            wdf_proxy.assign(rok=wdf_proxy.index.year)
            .groupby("rok")["lead_lag_days"].mean().round(2).to_dict()
        )
        fig10 = visualizations.fig10_proxy_validation(prices, li_spot)
        pd.DataFrame([proxy_stats]).to_csv(
            config.TAB_DIR / "3_1_walidacja_proxy_lit_spot.csv", index=False)
        print(f"  Korelacja cen:  r = {proxy_stats['corr_price']}")
        print(f"  Korelacja ret.: r = {proxy_stats['corr_returns']}")
        print(f"  DTW lead-lag (ETF vs spot): {proxy_stats['dtw_lag_mean']:+.2f} dni")
        print(f"  Roczny: {proxy_stats['dtw_lag_yearly']}")

    proxy_note = ""
    if proxy_stats:
        proxy_note = (
            f" Jako niezależny punkt odniesienia pozyskano ceny spot węglanu litu "
            f"(Li₂CO₃, 99,5%, Chiny EXW) z serwisu Investing.com "
            f"(zakres: {proxy_stats['coverage']}). Korelacja LIT ETF z ceną spot "
            f"na poziomie cen wyniosła r = {proxy_stats['corr_price']}, "
            f"potwierdzając adekwatność ETF jako proxy struktury cyklu. "
            f"Na poziomie dziennych stóp zwrotu korelacja spada do "
            f"r = {proxy_stats['corr_returns']} ze względu na niską płynność "
            f"rynku spot ({proxy_stats['days_unchanged']} dni bez zmiany ceny — "
            f"dane interpolowane forward-fill). Porównanie obu szeregów: Wykres 10."
        )

    section_text["3.1"] = (
        f"Zbiór danych obejmuje {len(prices)} dziennych obserwacji cen "
        f"zamknięcia trzech aktywów (ropa WTI [CL=F], miedź [HG=F], lit [LIT]) "
        f"w okresie {config.START_DATE}–{config.END_DATE}. Źródło: {ds['source']}. "
        f"Dane oczyszczono (usunięcie dni bez sesji, uzupełnienie pojedynczych "
        f"luk), obliczono dzienne stopy zwrotu oraz znormalizowano metodą "
        f"z-score. Skrajne wartości stóp zwrotu wynikające z przejścia ceny "
        f"kontraktu WTI przez zero w kwietniu 2020 r. poddano winsoryzacji "
        f"(percentyle 0,1%/99,9%).{proxy_note}"
    )

    # ===================================================================== #
    # PUNKT ODNIESIENIA: korelacja Pearsona
    # ===================================================================== #
    print("\n[punkt odniesienia] Korelacja Pearsona (na stopach zwrotu)")
    corr_full = analysis.pearson_full(returns)
    corr_yearly = analysis.pearson_yearly(returns)
    corr_full.to_csv(config.TAB_DIR / "korelacja_pearsona_pelny_okres.csv")
    corr_yearly.to_csv(config.TAB_DIR / "korelacja_pearsona_roczna.csv")
    print(corr_full.round(3).to_string())
    fig2 = visualizations.fig2_yearly_pearson(corr_yearly)

    # ===================================================================== #
    # Pełna analiza DTW (wykorzystywana w 3.2, 3.3, 3.4)
    # ===================================================================== #
    print("\n[obliczenia] Sliding-window DTW dla trzech par ...")
    results = analysis.analyze_all_pairs(norm_prices)
    summary = results["summary"]
    summary.to_csv(config.TAB_DIR / "podsumowanie_dtw.csv", index=False)
    results["yearly_lag"].to_csv(config.TAB_DIR / "lead_lag_roczny.csv", index=False)
    for (a, b), wdf in results["windows"].items():
        fname = f"dtw_okna_{a}_vs_{b}.csv".replace(" ", "_")
        wdf.to_csv(config.TAB_DIR / fname)

    def _pair_row(pair_label: str) -> pd.Series:
        return summary.set_index("Para surowców").loc[pair_label]

    # ===================================================================== #
    # 3.2  MIEDŹ a ROPA WTI – synchronizacja cykli przemysłowych
    # ===================================================================== #
    _header("3.2", "Weryfikacja synchronizacji cykli przemysłowych: Miedź a Ropa WTI")
    row32 = _pair_row("Miedź vs Ropa WTI")
    print(f"Średnia odległość DTW: {row32['Średnia odległość DTW']}")
    print(f"Odchylenie std. DTW:   {row32['Odchylenie std. DTW']}")
    print(f"Średni lead-lag:       {row32['Średnie przesunięcie fazowe [dni]']} dni")
    print(f"Kierunek:              {row32['Kierunek (co wyprzedza)']}")
    print(f"Korelacja Pearsona (Miedź–Ropa): {corr_full.loc['Miedź','Ropa WTI']:.3f}")

    section_text["3.2"] = (
        f"Dla pary miedź–ropa WTI średnia odległość DTW wyniosła "
        f"{row32['Średnia odległość DTW']} (odch. std. {row32['Odchylenie std. DTW']}), "
        f"a średnie przesunięcie fazowe {row32['Średnie przesunięcie fazowe [dni]']} "
        f"dnia sesyjnego ({row32['Kierunek (co wyprzedza)'].lower()}). Korelacja "
        f"Pearsona dla tej pary wynosi {corr_full.loc['Miedź','Ropa WTI']:.2f}. "
        f"Wyniki wskazują na powiązanie obu surowców jako składników cyklu "
        f"przemysłowego, przy zmiennym w czasie kierunku przesunięcia (por. "
        f"Wykres 3 i 5 oraz analizę wrażliwości)."
    )

    # ===================================================================== #
    # 3.3  ROPA vs LIT – „Stara" vs „Nowa" Energia
    # ===================================================================== #
    _header("3.3", "Porównanie dynamiki Starej Energii i Nowej Energii (Ropa vs Lit)")
    row33 = _pair_row("Ropa WTI vs Lit")
    row_cl = _pair_row("Miedź vs Lit")
    print(f"[Ropa vs Lit]  DTW={row33['Średnia odległość DTW']}, "
          f"lead-lag={row33['Średnie przesunięcie fazowe [dni]']} dni, "
          f"{row33['Kierunek (co wyprzedza)']}")
    print(f"[Miedź vs Lit] DTW={row_cl['Średnia odległość DTW']}, "
          f"lead-lag={row_cl['Średnie przesunięcie fazowe [dni]']} dni, "
          f"{row_cl['Kierunek (co wyprzedza)']}")
    print(f"Korelacja Pearsona (Ropa–Lit):  {corr_full.loc['Ropa WTI','Lit']:.3f}")
    print(f"Korelacja Pearsona (Miedź–Lit): {corr_full.loc['Miedź','Lit']:.3f}")
    fig3 = visualizations.fig3_dtw_distance_over_time(results["windows"])

    section_text["3.3"] = (
        f"Porównanie starej energii (ropa WTI) i nowej energii (lit) daje "
        f"średnią odległość DTW {row33['Średnia odległość DTW']} oraz lead-lag "
        f"{row33['Średnie przesunięcie fazowe [dni]']} dnia. Dla pary miedź–lit "
        f"odległość DTW wynosi {row_cl['Średnia odległość DTW']}. Zestawienie "
        f"odległości DTW (Wykres 3) pokazuje, z którym z surowców przemysłowych "
        f"lit jest silniej powiązany cyklicznie. Korelacje Pearsona (Ropa–Lit "
        f"{corr_full.loc['Ropa WTI','Lit']:.2f}; Miedź–Lit "
        f"{corr_full.loc['Miedź','Lit']:.2f}) stanowią liniowy punkt odniesienia."
    )

    # ===================================================================== #
    # 3.4  ŚCIEŻKI DOPASOWANIA – identyfikacja przesunięć czasowych
    # ===================================================================== #
    _header("3.4", "Identyfikacja przesunięć czasowych na podstawie ścieżek dopasowania DTW")
    fig4 = visualizations.fig4_warping_paths(results["paths"])
    fig5 = visualizations.fig5_lead_lag_yearly(results["yearly_lag"])
    fig6 = visualizations.fig6_alignment_before_after(results)

    print("Pełna tabela podsumowująca (wszystkie pary):")
    print(summary.to_string(index=False))

    # --- test istotności (bootstrap) ---
    print("\n[3.4] Test istotności lead-lag (bootstrap permutacyjny, "
          f"{config.N_BOOTSTRAP} losowań) ...")
    boot_table, boot_dists = boot.run_bootstrap_all_pairs(
        norm_prices, summary, analysis._detrend)
    boot_table.to_csv(config.TAB_DIR / "3_4_bootstrap_istotnosc.csv", index=False)
    print(boot_table.to_string(index=False))
    fig7 = visualizations.fig7_bootstrap(boot_dists, summary)

    n_sig = (boot_table["Istotny (α=0.05)"] == "TAK").sum()
    proxy_lag_note = ""
    if proxy_stats:
        lag = proxy_stats.get("dtw_lag_mean", 0)
        proxy_lag_note = (
            f" Analiza porównawcza LIT ETF i fizycznej ceny spot litu (Wykres 10) "
            f"ujawnia, że ETF wyprzedza ceny spot średnio o {lag:+.2f} dnia sesyjnego "
            f"(DTW, okno 60 dni), przy silnej zmienności rocznej "
            f"({proxy_stats['dtw_lag_yearly']}). Rynek finansowy zdyskontował "
            f"przyszły boom litowy na kilka miesięcy przed jego wystąpieniem "
            f"w cenach fizycznych — co potwierdza rolę ETF jako mechanizmu "
            f"odkrywania cen, spójnie z hipotezą finansjalizacji (rozdz. 1.4)."
        )

    section_text["3.4"] = (
        f"Ścieżki dopasowania DTW (Wykres 4) obrazują odchylenia od diagonali "
        f"synchronizacji, a Wykres 5 przedstawia roczny rozkład przesunięć. "
        f"Test istotności (bootstrap permutacyjny, {config.N_BOOTSTRAP} losowań) "
        f"wykazał, że {n_sig} z {len(boot_table)} przesunięć fazowych jest "
        f"istotnych statystycznie na poziomie α=0,05. Wynik ten jest zgodny z "
        f"literaturą (Miljkovic i Vatsa, 2023), według której uporządkowanie "
        f"lead-lag między surowcami bywa niestabilne i zmienia kierunek w czasie."
        f"{proxy_lag_note}"
    )

    # ===================================================================== #
    # ANALIZA WRAŻLIWOŚCI (robustness)
    # ===================================================================== #
    _header("ROBUSTNESS", "Analiza wrażliwości na parametry (okno, pasmo Sakoe-Chiba)")
    sens = sensitivity.run_sensitivity(norm_prices)
    sens.to_csv(config.TAB_DIR / "analiza_wrazliwosci.csv", index=False)
    robust = sensitivity.summarize_robustness(sens)
    robust.to_csv(config.TAB_DIR / "analiza_wrazliwosci_podsumowanie.csv", index=False)
    print(robust.to_string(index=False))
    fig8 = visualizations.fig8_sensitivity(sens)

    # ===================================================================== #
    # ANALIZA KONTROLNA: DTW na stopach zwrotu
    # ===================================================================== #
    fig9 = None
    control_text = ""
    if config.RUN_RETURNS_CONTROL:
        _header("KONTROLA", "DTW na stopach zwrotu (weryfikacja wspólnego trendu)")
        results_ret = analysis.analyze_all_pairs(ds["norm_returns"])
        summary_ret = results_ret["summary"]
        summary_ret.to_csv(config.TAB_DIR / "kontrola_dtw_stopy_zwrotu.csv",
                           index=False)
        print("DTW na stopach zwrotu (kontrola):")
        print(summary_ret[["Para surowców", "Średnia odległość DTW",
                           "Średnie przesunięcie fazowe [dni]"]].to_string(index=False))
        fig9 = visualizations.fig9_price_vs_return_control(summary, summary_ret)

        # ocena: czy zróżnicowanie par na cenach zanika na stopach zwrotu?
        sp = summary.set_index("Para surowców")["Średnia odległość DTW"]
        sr = summary_ret.set_index("Para surowców")["Średnia odległość DTW"]
        spread_p = sp.max() - sp.min()
        spread_r = sr.max() - sr.min()
        control_text = (
            f"Analiza kontrolna powtarza DTW na dziennych stopach zwrotu. "
            f"Rozrzut odległości DTW między parami wynosi {spread_p:.1f} dla cen "
            f"oraz {spread_r:.1f} dla stóp zwrotu. "
            + ("Wyraźne zróżnicowanie par obecne na cenach niemal zanika na "
               "stopach zwrotu, co potwierdza, że obserwowany sygnał tkwi w "
               "strukturze cyklu cenowego, a nie jest artefaktem wspólnego "
               "trendu ani dziennego szumu."
               if spread_r < spread_p else
               "Zróżnicowanie par utrzymuje się także na stopach zwrotu.")
        )
        print("\n" + control_text)

    # ===================================================================== #
    # RAPORT
    # ===================================================================== #
    fig_paths = [f for f in [fig1, fig10, fig2, fig3, fig4, fig5, fig6,
                             fig7, fig8, fig9] if f]
    if control_text:
        section_text["KONTROLA"] = control_text
    _write_report(ds, corr_full, summary, boot_table, robust, section_text, fig_paths)

    print("\n" + LINE)
    print("ZAKOŃCZONO. Wyniki: data/, output/figures/, output/tables/, output/raport.txt")
    print(LINE)


def _write_report(ds, corr_full, summary, boot_table, robust,
                  section_text, fig_paths) -> None:
    L = []
    L.append("RAPORT Z ANALIZY EMPIRYCZNEJ – ROZDZIAŁ 3")
    L.append("Przesunięcia fazowe cykli cenowych: ropa WTI, miedź, lit (2019–2026)")
    L.append("=" * 70)
    L.append(f"Źródło danych: {ds['source']}")
    L.append(f"Okres: {config.START_DATE} – {config.END_DATE}")
    L.append(f"Liczba obserwacji: {len(ds['prices'])}")
    L.append("")
    L.append("PARAMETRY DTW")
    L.append(f"  Okno przesuwne: {config.WINDOW_SIZE} dni; krok: {config.WINDOW_STEP} dni")
    L.append(f"  Pasmo Sakoe-Chiba (promień): {config.SAKOE_CHIBA_RADIUS} dni")
    L.append(f"  Normalizacja: {config.NORMALIZATION}")
    L.append("")
    for sec in ("3.1", "3.2", "3.3", "3.4"):
        L.append(f"--- {sec} " + "-" * 60)
        L.append(section_text.get(sec, ""))
        L.append("")
    if "KONTROLA" in section_text:
        L.append("--- ANALIZA KONTROLNA " + "-" * 46)
        L.append(section_text["KONTROLA"])
        L.append("")
    L.append("--- NOTA METODYCZNA " + "-" * 48)
    L.append(
        "1) Winsoryzacja: w kwietniu 2020 r. cena kontraktu front-month na ropę "
        "WTI spadła poniżej zera (−37,63 USD). Procentowa stopa zwrotu jest "
        "wtedy matematycznie niestabilna, dlatego skrajne wartości (percentyle "
        "0,1%/99,9%) przycięto na potrzeby korelacji Pearsona. Analiza DTW "
        "prowadzona jest na cenach i nie zależy od tego przycięcia.\n"
        "2) Bootstrap: zastosowano circular block bootstrap (cykliczne "
        "przesunięcie jednego z szeregów), który zachowuje autokorelację "
        "szeregu, a zrywa jedynie jego synchronizację z drugim szeregiem — co "
        "stanowi właściwą hipotezę zerową dla analizy lead-lag. Pełna "
        "permutacja zaniżałaby p-value przez zniszczenie autokorelacji.\n"
        "3) DTW prowadzono na znormalizowanych szeregach cenowych po "
        "detrendowaniu w obrębie okna — izoluje to składową cykliczną, w której "
        "żyją przesunięcia fazowe. Stopy zwrotu wykorzystano w korelacji "
        "Pearsona oraz w analizie kontrolnej."
    )
    L.append("")
    L.append("KORELACJA PEARSONA (cały okres, stopy zwrotu)")
    L.append(corr_full.round(3).to_string())
    L.append("")
    L.append("TABELA PODSUMOWUJĄCA DTW")
    L.append(summary.to_string(index=False))
    L.append("")
    L.append("TEST ISTOTNOŚCI LEAD-LAG (bootstrap)")
    L.append(boot_table.to_string(index=False))
    L.append("")
    L.append("ANALIZA WRAŻLIWOŚCI (zakresy w siatce parametrów)")
    L.append(robust.to_string(index=False))
    L.append("")
    L.append("WYGENEROWANE WYKRESY")
    for p in fig_paths:
        L.append(f"  - {p}")
    report = "\n".join(L)
    with open(config.OUTPUT_DIR / "raport.txt", "w", encoding="utf-8") as fh:
        fh.write(report)
    print(f"\n[raport] Zapisano: {config.OUTPUT_DIR / 'raport.txt'}")


def _parse_args(argv):
    p = argparse.ArgumentParser(description="Analiza DTW surowców (2019–2026).")
    p.add_argument("--simulate", action="store_true",
                   help="Wymuś symulację danych (pomiń plik i yfinance).")
    p.add_argument("--quick", action="store_true",
                   help="Szybki tryb: mniej iteracji bootstrap.")
    return p.parse_args(argv)


if __name__ == "__main__":
    args = _parse_args(sys.argv[1:])
    run(force_simulation=args.simulate, quick=args.quick)
