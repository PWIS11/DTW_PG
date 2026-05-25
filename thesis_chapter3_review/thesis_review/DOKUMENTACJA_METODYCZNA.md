# DOKUMENTACJA METODYCZNA ANALIZY
## Przesunięcia fazowe cykli cenowych: ropa WTI, miedź, lit (2019–2026)

Dokument zawiera pełny zapis decyzji, założeń i warunków przyjętych w analizie
empirycznej (Rozdział 3). Stanowi „ścieżkę audytu" – pozwala odtworzyć każdy
krok rozumowania i obliczeń oraz odpowiedzieć na pytania o wybory metodyczne.

---

## 0. CEL I HIPOTEZA

**Cel:** zbadać nieliniowe zależności i przesunięcia fazowe (lead-lag) między
cyklami cenowymi trzech surowców metodą Dynamic Time Warping (DTW).

**Hipoteza badawcza:** notowania litu wykazują strukturalne przesunięcia fazowe
względem ropy WTI i miedzi; lit porusza się względnie autonomicznym cyklem,
częściowo oderwanym od klasycznych wskaźników makroekonomicznych.

**Pytanie pomocnicze:** czy korelacja liniowa (Pearson) wystarcza do opisu tych
zależności, czy potrzebna jest metoda dopuszczająca przesunięcia w czasie?

---

## 1. DANE

### 1.1. Źródło
- **Dane rzeczywiste** dołączone w pliku `data/market_data.csv` (pobrane
  z serwisu yfinance). Kod obsługuje hierarchię źródeł:
  1. plik `market_data.csv` (priorytet),
  2. pobranie na żywo przez `yfinance`,
  3. realistyczna symulacja (ostateczny fallback, flaga `--simulate`).
- **Decyzja:** analiza finalna wykonana na danych rzeczywistych. Symulacja
  pozostaje w kodzie jako mechanizm zapasowy i narzędzie walidacji metody.

### 1.2. Zakres
- Aktywa: ropa WTI (CL=F, kontrakty terminowe), miedź (HG=F, kontrakty
  terminowe), lit (LIT, ETF Global X Lithium & Battery Tech).
- Okres: 2019-01-01 – 2026-04-30.
- Liczba obserwacji: 1844 dni sesyjnych (ceny), 1843 (stopy zwrotu).
- Częstotliwość: dzienna (ceny zamknięcia).

### 1.3. Dobór aktywów – uzasadnienie
- **Ropa WTI** – reprezentant „starej energii" i globalnego cyklu surowcowego.
- **Miedź** – klasyczny wskaźnik koniunktury przemysłowej („dr Copper").
- **Lit** – reprezentant „nowej energii" (elektromobilność, magazyny energii).
- Pary analizowane dobrano tak, by odpowiadały podrozdziałom pracy (patrz 4.1).

---

## 2. PRZETWARZANIE DANYCH (DATA PROCESSING)

Kolejność operacji (moduł `data_loader.py`):

1. **Wczytanie cen zamknięcia** i mapowanie symboli na etykiety (CL=F→Ropa WTI,
   HG=F→Miedź, LIT→Lit).
2. **Przycięcie do okresu** 2019-01-01 – 2026-04-30.
3. **Czyszczenie** (`clean`):
   - usunięcie dni bez żadnej obserwacji (`dropna(how="all")`),
   - uzupełnienie pojedynczych luk: forward-fill, następnie backward-fill,
   - usunięcie ewentualnych pozostałych braków (`dropna(how="any")`).
   - **Założenie:** pojedyncze luki (np. różne kalendarze sesji dla kontraktów
     vs ETF) wypełniane ostatnią znaną ceną – standardowa praktyka dla szeregów
     finansowych o dziennej częstotliwości.
4. **Stopy zwrotu** (`compute_returns`): r_t = P_t / P_{t-1} − 1.
   - **Warunek szczególny – ujemna cena WTI:** 20.04.2020 cena kontraktu
     front-month na ropę WTI spadła do −37,63 USD. Procentowa stopa zwrotu jest
     wtedy matematycznie niestabilna (dzielenie przez wartość bliską/poniżej
     zera daje wartości nieskończone lub absurdalnie duże).
   - **Decyzja:** zastąpienie wartości nieskończonych przez NaN oraz
     **winsoryzacja** skrajnych stóp zwrotu na poziomie percentyli 0,1% i 99,9%.
   - **Zakres zastosowania:** winsoryzacja dotyczy WYŁĄCZNIE analizy korelacji
     Pearsona. Analiza DTW prowadzona jest na cenach, więc jej nie obejmuje.
5. **Normalizacja** (`normalize`): z-score (odjęcie średniej, podział przez
   odchylenie standardowe) osobno dla każdego aktywa.
   - **Uzasadnienie z-score:** surowce mają różne rzędy wielkości (ropa ~70 USD,
     miedź ~4 USD, lit ~50 USD). DTW operuje na odległościach bezwzględnych,
     więc bez normalizacji aktywo o większej skali zdominowałoby wynik.
   - **Alternatywa:** min-max (dostępna w kodzie parametrem `NORMALIZATION`).
6. **Zapis** przetworzonych danych do `data/*.csv` (ceny, stopy zwrotu, wersje
   znormalizowane) oraz pliku `data_source.txt` z metadanymi.

---

## 3. METODY ANALITYCZNE

### 3.1. Korelacja Pearsona (punkt odniesienia)
- Liczona na **dziennych stopach zwrotu** (nie na cenach – ceny są niestacjonarne,
  korelacja poziomów byłaby myląca przez wspólny trend).
- Dwa warianty: cały okres oraz okna roczne (dla pokazania niestabilności).
- **Rola w pracy:** punkt odniesienia. Pokazuje ograniczenia miary liniowej –
  zakłada synchronizację czasową i nie wykrywa przesunięć fazowych.

### 3.2. Dynamic Time Warping (DTW) – metoda główna

**Dlaczego DTW (a nie korelacja / przyczynowość Grangera / kointegracja):**
- korelacja Pearsona wymaga synchronizacji w czasie – zdarzenia muszą zachodzić
  w tym samym momencie; w pozrywanych łańcuchach dostaw to założenie zawodzi,
- DTW pozwala szeregom „oddychać" w różnym tempie, dopasowuje obserwacje
  przesunięte w czasie i wykrywa zależności nieliniowe,
- DTW radzi sobie z małymi próbami o różnym rzędzie integracji (por. literatura:
  Miljkovic i Vatsa 2023, Vatsa i in. 2024).

**Na czym liczymy DTW – decyzja kluczowa:**
- DTW prowadzone na **znormalizowanych szeregach CENOWYCH**, nie na stopach
  zwrotu.
- **Uzasadnienie:** przesunięcia fazowe (lead-lag) i struktura cyklu żyją
  w poziomach cen. Różnicowanie (stopy zwrotu) usuwa tę strukturę – zostaje
  niemal czysty szum dzienny, w którym fazy nie da się wykryć.
- Decyzja zweryfikowana ANALIZĄ KONTROLNĄ (patrz 3.6).

**Detrendowanie w obrębie okna:**
- Przed DTW każde okno jest detrendowane (usunięcie liniowego trendu metodą
  najmniejszych kwadratów) i standaryzowane.
- **Uzasadnienie:** izolujemy SKŁADOWĄ CYKLICZNĄ. Bez detrendowania dominujący
  w oknie trend „przykryłby" subtelne przesunięcia fazowe – DTW dopasowałoby
  głównie nachylenia trendów, a nie kształty cykli.

**Funkcja odległości lokalnej:** odległość euklidesowa (|a_i − b_j|) między
pojedynczymi obserwacjami (szeregi jednowymiarowe).

### 3.3. Ograniczenie pasma Sakoe-Chiba

**Problem – pathological warping (patologiczne dopasowanie):**
- bez ograniczeń DTW może dopasować jedną skrajną obserwację z jednego rynku do
  wielu obserwacji z drugiego (sztuczne sprzężenie), zniekształcając wynik.

**Rozwiązanie:**
- **pasmo Sakoe-Chiba** o promieniu R = 10 dni: ścieżka dopasowania nie może
  odchylić się od diagonali o więcej niż |i − j| ≤ R,
- **interpretacja:** dopuszczamy maksymalne przesunięcie fazowe ±10 dni
  sesyjnych (ok. 2 tygodnie) – wartości większe uznajemy za nierealistyczne dla
  dziennych cykli surowcowych.

### 3.4. Okno przesuwne (sliding window)

**Decyzje parametryczne:**
- długość okna: **60 dni sesyjnych** (ok. 3 miesiące kalendarzowe),
- krok przesunięcia: **20 dni sesyjnych** (ok. 1 miesiąc),
- **uzasadnienie okna 60 dni:** kompromis między rozdzielczością czasową
  (wykrycie zmian reżimu) a stabilnością estymacji (dość obserwacji na jedno
  okno); zgodne z praktyką analiz cykli kwartalnych,
- **uzasadnienie kroku 20 dni:** nakładanie się okien (overlap 40 dni) daje
  gładką trajektorię w czasie bez nadmiaru obliczeń.

**Dla każdego okna obliczane są:**
- odległość DTW (koszt optymalnej ścieżki),
- odległość DTW znormalizowana długością ścieżki,
- ścieżka dopasowania (warping path),
- przesunięcie fazowe (lead-lag),
- odchylenie ścieżki od diagonali.

### 3.5. Definicja i interpretacja lead-lag

Dla pary (A, B) ścieżka dopasowania to lista par indeksów (i, j), gdzie i
indeksuje A, a j indeksuje B. Przesunięcie fazowe:

    lead_lag = mean(j − i)   (po wszystkich punktach ścieżki)

- **lead_lag > 0** → obserwacjom A odpowiadają PÓŹNIEJSZE obserwacje B
  (B nadąża za A) → **A WYPRZEDZA B**,
- **lead_lag < 0** → **B WYPRZEDZA A**,
- |lead_lag| < 0,5 dnia → uznajemy za synchroniczne (brak wyraźnego lidera);
  próg dobrany jako pół dnia sesyjnego (granica rozdzielczości danych dziennych).

Wartość raportowana dla pary = średnia lead_lag po wszystkich oknach.

### 3.6. ANALIZA KONTROLNA – DTW na stopach zwrotu

**Cel:** wykluczyć, że zróżnicowanie odległości DTW między parami jest jedynie
artefaktem wspólnego trendu cenowego.

**Procedura:** powtórzenie pełnej analizy DTW na znormalizowanych stopach
zwrotu zamiast cen.

**Kryterium:** jeśli zróżnicowanie par (rozrzut odległości DTW) obecne na cenach
ZANIKA na stopach zwrotu, oznacza to, że sygnał tkwi w strukturze cyklu, a nie
we wspólnym trendzie – co potwierdza zasadność analizy na cenach.

---

## 4. ANALIZA PAR SUROWCÓW

### 4.1. Pary i ich rola (zgodnie ze spisem treści pracy)
| Para | Podrozdział | Rola |
|---|---|---|
| Miedź vs Ropa WTI | 3.2 | synchronizacja cykli przemysłowych |
| Ropa WTI vs Lit | 3.3 | „Stara" vs „Nowa Energia" |
| Miedź vs Lit | 3.3/3.4 | dodatkowa walidacja, powiązanie litu z metalami |

### 4.2. Kierunek liczenia lead-lag
- Lead-lag liczony dla pierwszego elementu pary względem drugiego (A względem B).
- Kolejność w parach ustalona w `config.PAIRS` i konsekwentnie stosowana
  we wszystkich tabelach i wykresach.

---

## 5. WZMOCNIENIE WNIOSKOWANIA

### 5.1. Test istotności statystycznej (bootstrap permutacyjny)

**Problem:** DTW zawsze zwróci jakieś przesunięcie fazowe – nawet dla dwóch
niezależnych szeregów. Pytanie: czy obserwowany lead-lag jest systematyczny,
czy przypadkowy?

**Hipoteza zerowa H0:** brak systematycznego przesunięcia fazowego między
szeregami (obserwowany lead-lag = przypadek).

**Metoda – circular block bootstrap:**
- zamiast pełnej permutacji stosujemy CYKLICZNE przesunięcie jednego z szeregów
  o losowy offset (≥ długość okna),
- **uzasadnienie:** pełna permutacja zniszczyłaby autokorelację szeregu
  (sąsiednie ceny są skorelowane) i sztucznie zaniżyła p-value; cykliczne
  przesunięcie ZACHOWUJE wewnętrzną dynamikę szeregu, a zrywa jedynie jego
  synchronizację z drugim szeregiem – co jest właściwą H0 dla analizy lead-lag.

**Procedura:**
1. dla każdego z N = 1000 losowań przesuwamy szereg B cyklicznie o losowy offset,
2. liczymy średni lead-lag (pełna procedura sliding-window DTW),
3. budujemy rozkład lead-lag „pod H0",
4. p-value = udział losowań o |lead-lag| ≥ |obserwowany| (test dwustronny),
5. p-value < α = 0,05 → przesunięcie istotne statystycznie.

**Zabezpieczenie:** p-value nie może wynieść 0 przy skończonej liczbie losowań
(minimum 1/(N+1)).

### 5.2. Analiza wrażliwości (robustness check)

**Cel:** wykazać, że wnioski nie są artefaktem arbitralnie dobranych parametrów.

**Siatka parametrów:**
- długość okna ∈ {40, 60, 90} dni,
- promień Sakoe-Chiba ∈ {5, 10, 15} dni,
- razem 9 kombinacji × 3 pary = 27 wariantów.

**Ocena stabilności:** dla każdej pary sprawdzamy zakres (min–max) odległości
DTW i lead-lag oraz stałość kierunku przesunięcia w całej siatce.

---

## 6. ZAŁOŻENIA I OGRANICZENIA (DO UCZCIWEGO RAPORTOWANIA)

1. **Częstotliwość dzienna** ogranicza rozdzielczość lead-lag do pełnych dni
   sesyjnych; przesunięcia śróddzienne są niewykrywalne.
2. **Pasmo Sakoe-Chiba ±10 dni** to założenie a priori – przesunięcia większe
   niż 2 tygodnie są z definicji wykluczone z analizy.
3. **LIT to ETF, nie cena spot litu** – odzwierciedla koszyk spółek z łańcucha
   bateryjnego, więc zawiera komponent rynku akcji (nie czysto surowcowy).
   To istotne ograniczenie interpretacyjne dla tezy o „cenie litu".
4. **Winsoryzacja** stóp zwrotu (epizod ujemnej ceny WTI) wprowadza niewielkie
   zniekształcenie korelacji Pearsona dla 2020 r.
5. **Detrendowanie liniowe** w oknie zakłada, że trend wewnątrz 60-dniowego okna
   jest w przybliżeniu liniowy; dla okien obejmujących gwałtowne zwroty (np.
   marzec 2020) to uproszczenie.
6. **DTW nie jest metryką** w sensie matematycznym (nie spełnia nierówności
   trójkąta) – odległości DTW służą porównaniom względnym, nie bezwzględnym.
7. **Brak modelu przyczynowego** – DTW opisuje współwystępowanie i wyprzedzanie
   w sensie kształtu, nie dowodzi przyczynowości (lead ≠ cause).

---

## 7. POWTARZALNOŚĆ

- **Ziarno losowości:** RANDOM_SEED = 42 (symulacja i bootstrap w pełni
  odtwarzalne).
- **Wersje bibliotek:** podane w `requirements.txt`.
- **Implementacja DTW:** własna (czysty NumPy) z opcjonalnym wykorzystaniem
  `fastdtw`/`tslearn`, jeśli zainstalowane. Wyniki niezależne od dostępności
  bibliotek zewnętrznych.
- **Jedno polecenie odtwarzające całość:** `python run.py`.

---

## 8. KOLEJNOŚĆ WYKONANIA (PIPELINE)

```
run.py
  └─ main.run()
       3.1  load_dataset()              → data/*.csv, statystyki, Wykres 1
            pearson_full / pearson_yearly → tabele korelacji, Wykres 2
            analyze_all_pairs(ceny)      → sliding-window DTW (wszystkie pary)
       3.2  raport Miedź vs Ropa WTI
       3.3  raport Ropa vs Lit / Miedź vs Lit → Wykres 3
       3.4  Wykresy 4, 5, 6
            run_bootstrap_all_pairs()    → test istotności, Wykres 7
       ROBUST  run_sensitivity()         → siatka parametrów, Wykres 8
       KONTROLA analyze_all_pairs(zwroty) → Wykres 9
       → raport.txt (synteza wg sekcji 3.1–3.4 + nota metodyczna)
```

---

## 9. PLIKI WYJŚCIOWE

**Tabele (`output/tables/`):**
- `3_1_statystyki_opisowe.csv` – statystyki opisowe cen,
- `korelacja_pearsona_pelny_okres.csv`, `korelacja_pearsona_roczna.csv`,
- `podsumowanie_dtw.csv` – główna tabela wyników,
- `dtw_okna_*.csv` – szczegółowe okna dla każdej pary,
- `lead_lag_roczny.csv` – lead-lag w podziale na lata,
- `3_4_bootstrap_istotnosc.csv` – wyniki testu istotności,
- `analiza_wrazliwosci.csv`, `analiza_wrazliwosci_podsumowanie.csv`,
- `kontrola_dtw_stopy_zwrotu.csv` – analiza kontrolna.

**Wykresy (`output/figures/`, PNG 300 DPI):** 9 wykresów (1–9).

**Raport:** `output/raport.txt` – synteza wg sekcji 3.1–3.4 z notą metodyczną.
