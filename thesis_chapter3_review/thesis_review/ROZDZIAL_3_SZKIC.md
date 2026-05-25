# ROZDZIAŁ 3
## Analiza empiryczna współzależności cykli cenowych surowców (2019–2026)

> **Status:** szkic do konsultacji z Promotorem.
> Liczby pochodzą z analizy na danych rzeczywistych (yfinance).
> Odwołania do rysunków → `output/figures/`, do tabel → `output/tables/`.

---

Celem niniejszego rozdziału jest empiryczna weryfikacja hipotezy o względnej
autonomii cyklu cenowego litu wobec ropy WTI i miedzi. Ze względu na charakter
badanych zależności — potencjalnie nieliniowych i przesuniętych w czasie —
podstawową metodą analizy jest Dynamic Time Warping (DTW), a korelacja Pearsona
pełni rolę punktu odniesienia ilustrującego ograniczenia podejścia liniowego.

---

## 3.1. Charakterystyka zbioru danych i proces Data Processing

Zbiór danych obejmuje dzienne ceny zamknięcia trzech instrumentów w okresie od
2 stycznia 2019 r. do 29 kwietnia 2026 r., co daje **1 844 obserwacje** dla
każdego aktywa. Analizowane instrumenty to: kontrakty terminowe na ropę WTI
(CL=F), kontrakty terminowe na miedź (HG=F) oraz fundusz ETF na lit i
technologie bateryjne Global X Lithium & Battery Tech (LIT). Dane rzeczywiste
pozyskano z serwisu Yahoo Finance za pośrednictwem biblioteki yfinance.

Proces przetwarzania danych obejmował kolejno: oczyszczenie szeregów (usunięcie
dni bez sesji oraz uzupełnienie pojedynczych luk metodą *forward-fill*),
obliczenie dziennych stóp zwrotu według wzoru r_t = P_t / P_{t-1} − 1 oraz
normalizację metodą z-score przeprowadzoną osobno dla każdego aktywa.
Normalizacja jest konieczna, ponieważ analizowane surowce różnią się rzędem
wielkości cen — ropa ok. 68,57 USD/bbl, miedź ok. 3,90 USD/lb, lit (ETF)
ok. 52,07 USD — a metoda DTW operuje na odległościach bezwzględnych, przez co
bez normalizacji aktywo o największej skali zdominowałoby wynik.

**Tabela 3.1. Statystyki opisowe cen zamknięcia (2019–2026)**

| | Ropa WTI [USD/bbl] | Miedź [USD/lb] | LIT ETF [USD] |
|---|---|---|---|
| Min | −37,63 | 2,12 | 18,13 |
| Max | 123,70 | 6,18 | 96,31 |
| Średnia | 68,57 | 3,90 | 52,07 |
| Odch. std. | 18,05 | 0,88 | 18,93 |

*Źródło: opracowanie własne na podstawie danych Yahoo Finance.*
*Plik: `output/tables/3_1_statystyki_opisowe.csv`*

Szczególnej uwagi wymaga epizod z 20 kwietnia 2020 r., gdy cena kontraktu
*front-month* na ropę WTI spadła do −37,63 USD — bezprecedensowa sytuacja
ujemnej ceny surowca wynikająca z technicznego przesilenia kontraktów i braku
pojemności magazynowej. Przejście ceny przez zero powoduje matematyczną
niestabilność procentowej stopy zwrotu, dlatego skrajne wartości stóp
poddano winsoryzacji na poziomie percentyli 0,1% i 99,9%. Zabieg ten dotyczy
wyłącznie analizy korelacji Pearsona; analiza DTW prowadzona jest na cenach
i pozostaje na niego odporna.

Rysunek 3.1 przedstawia znormalizowane szeregi cenowe wraz z zaznaczonymi
kluczowymi wydarzeniami rynkowymi. Pozwala na wstępną, wizualną ocenę
współbieżności cykli: o ile ropa i miedź wykazują zbliżoną reakcję na szoki
makroekonomiczne (pandemia, blokada Suezu, wojna w Ukrainie), o tyle lit
podąża wyraźnie odmienną trajektorią, z własnym cyklem wzrostowym
kulminującym na przełomie 2022 i 2023 r., wyraźnie oderwanym od dynamiki
obu pozostałych aktywów.

*→ Rysunek 3.1: `output/figures/wykres_1_szeregi_znormalizowane.png`*

### Walidacja proxy: LIT ETF a fizyczne ceny spot węglanu litu

Jako instrument reprezentujący lit wybrano ETF Global X Lithium & Battery Tech
(LIT). Wybór ten wymaga metodycznego uzasadnienia: ETF nie jest ceną spot
surowca, lecz odzwierciedla wycenę rynkową spółek z całego łańcucha
bateryjnego, zawierając komponent rynku akcji.

W celu weryfikacji adekwatności tego proxy zestawiono LIT ETF z historycznymi
cenami spot węglanu litu (Li₂CO₃, 99,5%, Chiny EXW) pozyskanymi z serwisu
Investing.com za okres styczeń 2019 – listopad 2024 (1 393 obserwacje przed
oczyszczeniem). Ze względu na niższą płynność rynku fizycznego litu ceny spot
zmieniają się przeciętnie raz na 2–3 dni sesyjne — 990 spośród 1 471 obserwacji
stanowi powtórzenie poprzedniej wartości (67%). Dane interpolowano metodą
*forward-fill* do dziennej rozdzielczości.

Korelacja obu szeregów na poziomie cen wyniosła **r = 0,623**, potwierdzając
że ETF uchwytuje strukturę cyklu cenowego litu. Na poziomie dziennych stóp
zwrotu korelacja spada do r = 0,062 — co nie wynika z braku realnego
powiązania, lecz ze wspomnianej nieciągłości kwotowań rynku spot.

Rysunek 3.10 ilustruje oba szeregi w skali znormalizowanej (panel górny) oraz
rozbieżność między nimi w czasie (panel dolny). Analiza rozbieżności ujawnia
dwa wyraźne reżimy: w latach 2019–2020 ceny spot były relatywnie wyższe od
wyceny ETF (rynek fizyczny wyceniał surowiec powyżej oczekiwań finansowych),
natomiast w latach 2021–2022 ETF wyraźnie przewyższał ceny spot — rynek
kapitałowy zdyskontował przyszły boom litowy na kilka miesięcy przed jego
wystąpieniem w cenach fizycznych. Obserwacja ta jest spójna z hipotezą
finansjalizacji rynków surowcowych opisaną w podrozdziale 1.4.

*→ Rysunek 3.10: `output/figures/wykres_10_proxy_lit_etf_vs_spot.png`*
*→ Tabela: `output/tables/3_1_walidacja_proxy_lit_spot.csv`*

### Punkt odniesienia: korelacja Pearsona

Jako punkt odniesienia obliczono macierz korelacji Pearsona dla całego okresu
na dziennych stopach zwrotu. Wyniki przedstawia Tabela 3.2.

**Tabela 3.2. Korelacja Pearsona (cały okres, stopy zwrotu)**

| | Ropa WTI | Miedź | LIT ETF |
|---|---|---|---|
| Ropa WTI | 1,000 | 0,209 | 0,158 |
| Miedź | 0,209 | 1,000 | 0,407 |
| LIT ETF | 0,158 | 0,407 | 1,000 |

*Źródło: opracowanie własne. Plik: `output/tables/korelacja_pearsona_pelny_okres.csv`*

Analiza korelacji w oknach rocznych (Rysunek 3.2) ujawnia istotną niestabilność
tych zależności. Współczynnik korelacji dla par z udziałem litu waha się znacznie
między latami, co stanowi główny argument za zastosowaniem metody dopuszczającej
elastyczne przesunięcia czasowe. Korelacja Pearsona, mierząc wyłącznie
synchroniczne zależności liniowe, systematycznie niedoszacowuje powiązań między
surowcami o niesynchronicznych cyklach.

*→ Rysunek 3.2: `output/figures/wykres_2_heatmapa_korelacji_roczna.png`*

---

## 3.2. Weryfikacja synchronizacji cykli przemysłowych: Miedź a Ropa WTI

Para miedź–ropa WTI stanowi naturalny punkt wyjścia, ponieważ oba surowce są
powszechnie traktowane jako barometry globalnej koniunktury przemysłowej —
miedź jako wskaźnik popytu inwestycyjnego (tzw. *Dr Copper*), ropa jako
pierwotny nośnik kosztów logistycznych. Oczekiwanym wynikiem jest stosunkowo
wysoka synchronizacja ich cykli, z potencjalnym wyprzedzeniem miedzi wobec ropy
wynikającym z wcześniejszej reakcji rynku metali na sygnały z Chin.

Analiza DTW w oknie przesuwnym (60 dni sesyjnych, krok 20 dni, pasmo
Sakoe-Chiba ±10 dni) wykazała dla tej pary:

- **średnia odległość DTW: 36,66** (odch. std. 11,80),
- **średnie przesunięcie fazowe: −0,004 dnia** — praktycznie zero,
- korelacja Pearsona: **r = 0,209**.

Wynik wskazuje na umiarkowane powiązanie obu surowców bez wyraźnego,
systematycznego lidera fazowego. Brak stabilnego kierunku wyprzedzania
potwierdzają roczne analizy przesunięć (Rysunek 3.5): w poszczególnych latach
znak lead-lag zmienia się, co wskazuje że relacja nie ma trwałego charakteru,
lecz podlega zmianom reżimu zależnie od dominujących czynników rynkowych
(polityka OPEC, popyt chiński, szoki geopolityczne). Obserwacja ta jest zgodna
z literaturą, według której uporządkowanie lead-lag między surowcami bywa
niestabilne (Miljkovic i Vatsa, 2023).

*→ Rysunek 3.3: `output/figures/wykres_3_dtw_odleglosci_czas.png`*

---

## 3.3. Porównanie dynamiki „Starej Energii" i „Nowej Energii" (Ropa vs Lit)

Kluczowa dla hipotezy badawczej jest relacja między ropą WTI — reprezentantem
„starej energii" — a litem, surowcem kluczowym dla elektromobilności
i magazynowania energii.

Analiza DTW wykazała dla pary ropa–lit:

- **średnia odległość DTW: 38,19** (odch. std. 11,83),
- **średnie przesunięcie fazowe: +0,199 dnia**,
- korelacja Pearsona: **r = 0,158**.

Jest to **najwyższa odległość DTW** spośród wszystkich trzech badanych par,
oznaczająca że cykle cenowe ropy i litu są wzajemnie najbardziej rozbieżne
pod względem kształtu — najsłabiej zsynchronizowane. Spostrzeżenie to wzmacnia
niska korelacja Pearsona (0,158 — najniższa w badaniu).

**Kluczowe zestawienie — para miedź–lit:**

- **średnia odległość DTW: 31,51** (odch. std. 11,76) — **najniższa w badaniu**,
- korelacja Pearsona: **r = 0,407** — **najwyższa w badaniu**,
- średnie przesunięcie fazowe: +0,056 dnia.

Wynik ten prowadzi do istotnego wniosku: lit nie jest oderwany od wszystkich
surowców w równym stopniu. Pozostaje cyklicznie bliższy miedzi — drugiemu
metalowi kluczowemu dla transformacji energetycznej — natomiast wyraźnie
dystansuje się od ropy naftowej. Innymi słowy, „nowa energia" odrywa się
przede wszystkim od „starej energii" (paliw kopalnych), zachowując związek
z metalami elektryfikacji. Jest to wynik spójny z teorią supercykli surowcowych
— oba metale (miedź i lit) napędzane są tym samym strukturalnym szokiem
popytowym: transformacją energetyczną i rozwojem elektromobilności.

Rysunek 3.3 przedstawia ewolucję odległości DTW w czasie dla wszystkich trzech
par. Widoczne jest, że para miedź–ropa utrzymuje relatywnie niskie i stabilne
odległości, podczas gdy pary z udziałem litu cechują się wyraźnie wyższymi
wartościami, z wyraźnymi epizodami rozejścia cykli — szczególnie w 2022 r.
(szczyt boomu litowego) i 2025 r. (cła na miedź).

*→ Rysunek 3.3: `output/figures/wykres_3_dtw_odleglosci_czas.png`*

**Tabela 3.3. Główne wyniki analizy DTW**

| Para surowców | Śr. odl. DTW | Odch. std. | Lead-lag [dni] |
|---|---|---|---|
| Miedź vs Ropa WTI | 36,66 | 11,80 | −0,004 |
| Ropa WTI vs Lit | 38,19 | 11,83 | +0,199 |
| **Miedź vs Lit** | **31,51** | **11,76** | **+0,056** |

*Źródło: opracowanie własne. Plik: `output/tables/podsumowanie_dtw.csv`*

---

## 3.4. Identyfikacja przesunięć czasowych na podstawie ścieżek dopasowania DTW

Sednem analizy DTW jest ścieżka dopasowania (*warping path*), która obrazuje
sposób, w jaki obserwacje jednego szeregu odpowiadają obserwacjom drugiego
w optymalnym wyrównaniu. W przypadku idealnej synchronizacji ścieżka pokrywa
się z diagonalą macierzy kosztów; każde odchylenie wskazuje na przesunięcie
fazowe, a jego kierunek i skala — na charakter zależności (Fousekis, 2025).

Rysunek 3.4 przedstawia reprezentatywne ścieżki dopasowania dla trzech par,
z zaznaczonym odchyleniem od diagonali synchronizacji. Rysunek 3.6 ilustruje
mechanizm dopasowania na przykładzie pary ropa–lit, zestawiając przebieg
szeregów przed i po wyrównaniu DTW.

*→ Rysunek 3.4: `output/figures/wykres_4_sciezki_dopasowania.png`*
*→ Rysunek 3.6: `output/figures/wykres_6_przed_po_dopasowaniu.png`*

Średnie przesunięcia fazowe dla wszystkich par są bliskie zeru (tabela 3.3).
Rysunek 3.5 przedstawia ich rozkład w poszczególnych latach, ujawniając wyraźną
zmienność kierunku w czasie.

*→ Rysunek 3.5: `output/figures/wykres_5_lead_lag_roczny.png`*

### Test istotności statystycznej (bootstrap permutacyjny)

W celu zweryfikowania, czy zaobserwowane przesunięcia mają charakter
systematyczny, przeprowadzono test istotności metodą *circular block bootstrap*
(1 000 losowań). Metoda ta, w odróżnieniu od pełnej permutacji, zachowuje
wewnętrzną autokorelację szeregu zrywając jedynie jego synchronizację z drugim
szeregiem — co odpowiada właściwej hipotezie zerowej dla analizy lead-lag.

**Tabela 3.4. Wyniki testu istotności lead-lag (bootstrap, N = 1 000)**

| Para surowców | Lead-lag obs. | p-value | Istotny (α=0,05) | Przedział 95% H0 |
|---|---|---|---|---|
| Miedź vs Ropa WTI | −0,004 | 0,989 | NIE | [−0,87; 0,90] |
| Ropa WTI vs Lit | +0,199 | 0,684 | NIE | [−0,83; 1,01] |
| Miedź vs Lit | +0,056 | 0,942 | NIE | [−0,99; 1,10] |

*Źródło: opracowanie własne. Plik: `output/tables/3_4_bootstrap_istotnosc.csv`*

Test nie wykazał istotności statystycznej żadnego z przesunięć fazowych.
Obserwowane wartości lead-lag mieszczą się w środku rozkładów zerowych
(Rysunek 3.7), z p-value znacznie powyżej α = 0,05. Wynik ten ma istotne
znaczenie interpretacyjne: na poziomie dziennej rozdzielczości żaden z surowców
nie pełni trwałej roli wskaźnika wyprzedzającego względem pozostałych.
Przesunięcia fazowe, jeśli występują, mają charakter epizodyczny i zmienny —
nie zaś systematyczny. Jest to w pełni zgodne z literaturą (Miljkovic i Vatsa,
2023; Vatsa i in., 2024), która wskazuje że relacje lead-lag między surowcami
są niestabilne i podlegają zmianom kierunku.

*→ Rysunek 3.7: `output/figures/wykres_7_bootstrap_istotnosc.png`*

W konsekwencji głównym, statystycznie wiarygodnym wynikiem badania jest nie
konkretny kierunek wyprzedzania w dniach, lecz **zróżnicowanie stopnia
synchronizacji cykli** mierzone odległością DTW — i to ono niesie informację
o strukturze zależności między surowcami.

### Analiza wrażliwości na dobór parametrów

Aby wykluczyć, że wnioski są artefaktem arbitralnego doboru parametrów,
przeprowadzono analizę wrażliwości dla dziewięciu kombinacji długości okna
(40, 60, 90 dni) i promienia pasma Sakoe-Chiba (5, 10, 15 dni).

**Tabela 3.5. Stabilność wyników w siatce parametrów**

| Para surowców | DTW min | DTW max | Lead-lag min | Lead-lag max | Kierunek stały? |
|---|---|---|---|---|---|
| Miedź vs Ropa WTI | 23,66 | 64,74 | −0,43 | +0,37 | NIE |
| Ropa WTI vs Lit | 23,96 | 71,56 | −0,30 | +0,54 | NIE |
| Miedź vs Lit | 21,35 | 54,64 | −0,13 | +0,90 | NIE |

*Źródło: opracowanie własne. Plik: `output/tables/analiza_wrazliwosci_podsumowanie.csv`*

Rysunek 3.8 potwierdza, że **uporządkowanie par według odległości DTW jest
stabilne**: para miedź–lit konsekwentnie wykazuje najniższą odległość, a para
ropa–lit najwyższą, niezależnie od kombinacji parametrów. Kierunek przesunięć
fazowych pozostaje natomiast niestabilny — spójnie z wynikami testu bootstrap.

*→ Rysunek 3.8: `output/figures/wykres_8_analiza_wrazliwosci.png`*

### Analiza kontrolna: DTW na stopach zwrotu

Przeprowadzono analizę kontrolną powtarzając obliczenia DTW na dziennych stopach
zwrotu, w celu wykluczenia że zróżnicowanie par wynika wyłącznie ze wspólnego
trendu cenowego.

Na stopach zwrotu odległości DTW wszystkich par okazały się niemal identyczne
(36,76–37,78), podczas gdy na cenach para miedź–lit wyraźnie się wyróżniała
(31,51). Rozrzut odległości DTW między parami wynosi **6,7** na cenach, a jedynie
**1,0** na stopach zwrotu. Zanik zróżnicowania po różnicowaniu dowodzi, że sygnał
tkwi w strukturze cyklu cenowego, a nie w dziennym szumie ani we wspólnym
trendzie — potwierdzając zasadność prowadzenia głównej analizy na cenach.

*→ Rysunek 3.9: `output/figures/wykres_9_kontrola_ceny_vs_zwroty.png`*

### LIT ETF jako mechanizm odkrywania cen (*price discovery*)

Analiza porównawcza LIT ETF i fizycznej ceny spot węglanu litu (Rysunek 3.10)
ujawnia dodatkowe zjawisko: ETF **wyprzedza** ceny spot średnio o +0,66 dnia
sesyjnego (DTW, okno 60 dni), przy silnej zmienności rocznej:

| Rok | Lead-lag ETF vs spot [dni] | Interpretacja |
|---|---|---|
| 2019 | −1,26 | Spot wyprzedza ETF |
| 2020 | **+4,11** | ETF silnie wyprzedza — dyskontowanie przyszłego boomu |
| 2021 | −1,20 | Spot wyprzedza ETF |
| 2022 | +1,16 | ETF wyprzedza — boom trwa |
| 2023 | +2,00 | ETF wyprzedza — wycenia dalsze spadki |
| 2024 | −1,27 | Spot wyprzedza ETF |

Szczególnie wymowny jest rok 2020: ETF wyprzedził fizyczny rynek o ponad 4 dni
sesyjne, co w praktyce oznacza że kapitał finansowy zdyskontował przyszły boom
litowy na wiele miesięcy przed jego wystąpieniem w cenach surowca (ETF osiągnął
szczyt w listopadzie 2021, spot — w listopadzie 2022). Obserwacja ta potwierdza
mechanizm *price discovery* opisany w podrozdziale 1.4: rynki finansowe
(sfinansializowane) przetwarzają informacje szybciej niż rynki fizyczne.

*→ Rysunek 3.10: `output/figures/wykres_10_proxy_lit_etf_vs_spot.png`*

---

## Podsumowanie rozdziału

Przeprowadzona analiza prowadzi do czterech spójnych wniosków.

**Po pierwsze**, lit wykazuje odmienny profil synchronizacji cyklicznej: jest
cyklicznie bliższy miedzi (DTW = 31,51; r = 0,407) niż ropie (DTW = 38,19;
r = 0,158). Potwierdza to częściowe oderwanie „nowej energii" od „starej energii"
przy zachowaniu powiązania z metalami elektryfikacji.

**Po drugie**, nie istnieje trwałe, istotne statystycznie przywództwo fazowe
między badanymi surowcami (wszystkie p-value > 0,68). Relacje lead-lag mają
charakter epizodyczny i zmienny — zgodnie z literaturą przedmiotu.

**Po trzecie**, wyniki są odporne na dobór parametrów: hierarchia par według
odległości DTW utrzymuje się we wszystkich dziewięciu kombinacjach okna i pasma
Sakoe-Chiba. Analiza kontrolna na stopach zwrotu potwierdza że sygnał tkwi
w strukturze cyklu, nie w dziennym szumie.

**Po czwarte**, LIT ETF pełni rolę mechanizmu odkrywania cen wyprzedzającego
rynek fizyczny — co uzasadnia jego użycie jako proxy i jest spójne z hipotezą
finansjalizacji rynków surowcowych.

Hipoteza o względnej autonomii cyklu litu znajduje zatem potwierdzenie, jednak
w postaci **zróżnicowanego stopnia synchronizacji cykli** (bliżej miedzi niż
ropy), nie zaś w postaci stałego przesunięcia czasowego. Implikacje tego wyniku
dla zarządzania łańcuchem dostaw i ryzykiem cenowym omówiono w rozdziale 4.
