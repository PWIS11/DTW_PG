# Analiza DTW – Rozdział 3 (szkic do konsultacji)
### Piotr Wiśniewski · s178486 · Politechnika Gdańska, WZiE

> **Kontekst:** To repozytorium zawiera szkic Rozdziału 3 pracy magisterskiej
> przygotowany do przeglądu przez Promotora. Rozdziały 1 i 2 zostały przesłane
> oddzielnie. Niniejszy materiał dokumentuje analizę empiryczną wraz z pełnym
> kodem źródłowym, wynikami liczbowymi i wykresami.

---

## Co tu jest i po co

```
README.md                        ← ten plik (punkt startowy)
ROZDZIAL_3_SZKIC.md             ← pełny tekst szkicu rozdziału 3 (do oceny)
DOKUMENTACJA_METODYCZNA.md      ← zapis decyzji, założeń i parametrów analizy

run.py                           ← uruchamia całą analizę jednym poleceniem
requirements.txt                 ← zależności Python

src/                             ← kod źródłowy (8 modułów)
data/                            ← dane wejściowe (rzeczywiste, yfinance)
output/figures/                  ← 10 wykresów PNG, 300 DPI
output/tables/                   ← 17 tabel CSV z wynikami
```

Dokumenty do czytania: **ROZDZIAL_3_SZKIC.md** i **DOKUMENTACJA_METODYCZNA.md**.
Kod i wyniki są w folderach `src/` i `output/`.

---

## Dane

Analiza oparta na **danych rzeczywistych** z Yahoo Finance:

| Instrument | Symbol | Opis |
|---|---|---|
| Ropa WTI | CL=F | Kontrakty terminowe, NYMEX |
| Miedź | HG=F | Kontrakty terminowe, COMEX |
| Lit (proxy) | LIT | Global X Lithium & Battery Tech ETF |

Okres: **2 stycznia 2019 – 29 kwietnia 2026** (1 844 dni sesyjnych).

Dodatkowo: historyczne ceny spot węglanu litu (Li₂CO₃, 99,5%, Chiny EXW)
z serwisu Investing.com, okres 2019–2024, jako weryfikacja proxy ETF.

---

## Jak uruchomić

```bash
pip install -r requirements.txt
python run.py
```

Skrypt odtworzy całą analizę i nadpisze pliki w `output/`. Wszystkie wyniki
są deterministyczne (ziarno losowości = 42).

---

## Kluczowe wyniki (skrót dla Promotora)

| Para | Śr. odległość DTW | Lead-lag [dni] | p-value (bootstrap) |
|---|---|---|---|
| Miedź vs Ropa WTI | 36,66 ± 11,80 | −0,004 | 0,989 (n.i.) |
| Ropa WTI vs Lit | 38,19 ± 11,83 | +0,199 | 0,684 (n.i.) |
| Miedź vs Lit | **31,51 ± 11,76** | +0,056 | 0,942 (n.i.) |

**Główny wniosek:** lit jest cyklicznie bliższy miedzi (DTW 31,5) niż ropie
(DTW 38,2). Żadne przesunięcie fazowe nie jest istotne statystycznie przy α = 0,05
— relacje lead-lag mają charakter epizodyczny, zmienny w czasie. Wynik stabilny
w analizie wrażliwości (9 kombinacji parametrów).

---

## Moduły kodu (src/)

| Plik | Rola |
|---|---|
| `config.py` | Parametry globalne (symbole, okno, pasmo Sakoe-Chiba) |
| `data_loader.py` | Ładowanie danych: plik CSV → yfinance → symulacja |
| `dtw_core.py` | Implementacja DTW z pasmem Sakoe-Chiba, FastDTW, lead-lag |
| `analysis.py` | Korelacja Pearsona, sliding-window DTW, tabela wyników |
| `bootstrap.py` | Test istotności (circular block bootstrap, 1 000 losowań) |
| `sensitivity.py` | Analiza wrażliwości na parametry (okno × pasmo) |
| `visualizations.py` | 10 wykresów (PNG, 300 DPI) |
| `main.py` | Orkiestracja wg sekcji 3.1–3.4 |
