"""
dtw_core.py
===========
Samodzielna implementacja Dynamic Time Warping (DTW) wraz z:

* klasycznym DTW z ograniczeniem pasma Sakoe-Chiba (zapobiega pathological warping),
* ekstrakcją ścieżki dopasowania (warping path),
* aproksymacją FastDTW (rekurencyjne zawężanie obszaru poszukiwań),
* estymacją przesunięcia fazowego (lead-lag) na podstawie ścieżki.

Projekt dąży do wykorzystania bibliotek `fastdtw` i `tslearn`, jeśli są
zainstalowane. Gdy ich brak (np. brak dostępu do sieci), wszystkie funkcje
działają na czystym NumPy – wyniki pozostają w pełni odtwarzalne.

Konwencja lead-lag
------------------
Dla pary szeregów (A, B) ścieżka dopasowania to lista par indeksów (i, j),
gdzie i indeksuje A, a j indeksuje B. Średnie przesunięcie definiujemy jako

        lag = mean(j - i)

Interpretacja:
  * lag > 0  ->  obserwacjom A o indeksie i odpowiadają PÓŹNIEJSZE obserwacje B
                 (j większe), czyli B "nadąża" za A  ->  A WYPRZEDZA B.
  * lag < 0  ->  B WYPRZEDZA A.
Wartość |lag| wyrażamy w dniach sesyjnych.
"""

from __future__ import annotations
import numpy as np

# --------------------------------------------------------------------------- #
# Opcjonalne biblioteki – wykrywane miękko
# --------------------------------------------------------------------------- #
try:                                  # pragma: no cover
    from fastdtw import fastdtw as _ext_fastdtw  # type: ignore
    _HAS_FASTDTW = True
except Exception:                     # noqa: BLE001
    _HAS_FASTDTW = False

try:                                  # pragma: no cover
    from tslearn.metrics import dtw_path as _ts_dtw_path  # type: ignore
    _HAS_TSLEARN = True
except Exception:                     # noqa: BLE001
    _HAS_TSLEARN = False


# --------------------------------------------------------------------------- #
# Klasyczne DTW z pasmem Sakoe-Chiba (czysty NumPy)
# --------------------------------------------------------------------------- #
def dtw_sakoe_chiba(
    a: np.ndarray,
    b: np.ndarray,
    radius: int | None = None,
) -> tuple[float, list[tuple[int, int]], np.ndarray]:
    """
    Oblicza DTW między jednowymiarowymi szeregami `a` i `b` z ograniczeniem
    pasma Sakoe-Chiba o zadanym promieniu.

    Parameters
    ----------
    a, b : np.ndarray
        Jednowymiarowe szeregi czasowe.
    radius : int | None
        Promień pasma Sakoe-Chiba (maks. dopuszczalne |i - j|). None = brak
        ograniczenia (pełne DTW).

    Returns
    -------
    distance : float
        Odległość DTW (koszt optymalnej ścieżki).
    path : list[tuple[int, int]]
        Ścieżka dopasowania jako lista par indeksów (i, j).
    acc : np.ndarray
        Macierz kosztów skumulowanych (do wizualizacji / diagnostyki).
    """
    a = np.asarray(a, dtype=float).ravel()
    b = np.asarray(b, dtype=float).ravel()
    n, m = len(a), len(b)

    if n == 0 or m == 0:
        raise ValueError("Szeregi nie mogą być puste.")

    # Dla nierównych długości dopuszczamy szersze pasmo, by ścieżka mogła
    # przejść z (0,0) do (n-1, m-1).
    if radius is None:
        band = max(n, m)
    else:
        band = radius + abs(n - m)

    INF = np.inf
    acc = np.full((n + 1, m + 1), INF, dtype=float)
    acc[0, 0] = 0.0

    for i in range(1, n + 1):
        # ograniczenie pasma: |i - j| <= band  (w indeksacji 1..)
        j_start = max(1, i - band)
        j_end = min(m, i + band)
        ai = a[i - 1]
        # zwektoryzowane koszty lokalne dla całego pasma w tym wierszu
        costs = np.abs(ai - b[j_start - 1:j_end])
        prev_row = acc[i - 1]
        cur_row = acc[i]
        for offset, j in enumerate(range(j_start, j_end + 1)):
            cur_row[j] = costs[offset] + min(
                prev_row[j],       # wstawienie
                cur_row[j - 1],    # usunięcie
                prev_row[j - 1],   # dopasowanie
            )

    distance = float(acc[n, m])

    # Backtracking ścieżki
    path: list[tuple[int, int]] = []
    i, j = n, m
    while i > 0 and j > 0:
        path.append((i - 1, j - 1))
        diag = acc[i - 1, j - 1]
        up = acc[i - 1, j]
        left = acc[i, j - 1]
        step = min(diag, up, left)
        if step == diag:
            i, j = i - 1, j - 1
        elif step == up:
            i -= 1
        else:
            j -= 1
    path.reverse()

    return distance, path, acc[1:, 1:]


# --------------------------------------------------------------------------- #
# Aproksymacja FastDTW (rekurencyjna) – używana gdy brak biblioteki fastdtw
# --------------------------------------------------------------------------- #
def _reduce_by_half(x: np.ndarray) -> np.ndarray:
    """Uśrednia sąsiednie próbki – krok 'coarsening' w FastDTW."""
    if len(x) % 2 == 1:
        x = np.append(x, x[-1])
    return (x[0::2] + x[1::2]) / 2.0


def _expand_window(
    path: list[tuple[int, int]], n: int, m: int, radius: int
) -> set[tuple[int, int]]:
    """Rozszerza ścieżkę z grubszej rozdzielczości o promień `radius`."""
    window: set[tuple[int, int]] = set()
    for i, j in path:
        for di in range(-radius, radius + 1):
            for dj in range(-radius, radius + 1):
                window.add((i + di, j + dj))

    expanded: set[tuple[int, int]] = set()
    for i, j in window:
        for ci, cj in ((2 * i, 2 * j), (2 * i, 2 * j + 1),
                       (2 * i + 1, 2 * j), (2 * i + 1, 2 * j + 1)):
            if 0 <= ci < n and 0 <= cj < m:
                expanded.add((ci, cj))
    return expanded


def _dtw_constrained(
    a: np.ndarray, b: np.ndarray, window: set[tuple[int, int]] | None
) -> tuple[float, list[tuple[int, int]]]:
    """DTW ograniczone do zadanego zbioru komórek `window`."""
    n, m = len(a), len(b)
    if window is None:
        window = {(i, j) for i in range(n) for j in range(m)}
    # zapewnij obecność krawędzi
    window = set(window)
    window.add((0, 0))
    window.add((n - 1, m - 1))

    acc: dict[tuple[int, int], float] = {(-1, -1): 0.0}
    back: dict[tuple[int, int], tuple[int, int]] = {}

    for i in range(n):
        for j in range(m):
            if (i, j) not in window:
                continue
            cost = abs(a[i] - b[j])
            candidates = [
                (acc.get((i - 1, j - 1), np.inf), (i - 1, j - 1)),
                (acc.get((i - 1, j), np.inf), (i - 1, j)),
                (acc.get((i, j - 1), np.inf), (i, j - 1)),
            ]
            best_cost, best_prev = min(candidates, key=lambda t: t[0])
            acc[(i, j)] = cost + best_cost
            back[(i, j)] = best_prev

    # backtrack
    path: list[tuple[int, int]] = []
    cur = (n - 1, m - 1)
    while cur != (-1, -1):
        path.append(cur)
        cur = back.get(cur, (-1, -1))
    path.reverse()
    return float(acc[(n - 1, m - 1)]), path


def fastdtw_approx(
    a: np.ndarray, b: np.ndarray, radius: int = 1
) -> tuple[float, list[tuple[int, int]]]:
    """
    Rekurencyjna aproksymacja FastDTW (Salvador & Chan, 2007) w czystym NumPy.
    """
    a = np.asarray(a, dtype=float).ravel()
    b = np.asarray(b, dtype=float).ravel()
    min_size = radius + 2

    if len(a) <= min_size or len(b) <= min_size:
        return _dtw_constrained(a, b, None)

    a_half = _reduce_by_half(a)
    b_half = _reduce_by_half(b)
    _, low_path = fastdtw_approx(a_half, b_half, radius)
    window = _expand_window(low_path, len(a), len(b), radius)
    return _dtw_constrained(a, b, window)


# --------------------------------------------------------------------------- #
# Jednolity interfejs DTW dla całego projektu
# --------------------------------------------------------------------------- #
def compute_dtw(
    a: np.ndarray,
    b: np.ndarray,
    radius: int | None = None,
    method: str = "auto",
) -> tuple[float, list[tuple[int, int]], np.ndarray | None]:
    """
    Zwraca (distance, path, acc_matrix).

    method:
      * "classic" – własne DTW z pasmem Sakoe-Chiba (zwraca też macierz kosztów),
      * "fast"    – aproksymacja FastDTW (acc_matrix = None),
      * "auto"    – preferuje 'classic' (potrzebne do wizualizacji i kontroli pasma).
    """
    if method in ("classic", "auto"):
        return dtw_sakoe_chiba(a, b, radius=radius)
    if method == "fast":
        if _HAS_FASTDTW:                           # pragma: no cover
            dist, path = _ext_fastdtw(
                np.asarray(a, float), np.asarray(b, float),
                radius=radius if radius else 1,
            )
            return float(dist), [(int(i), int(j)) for i, j in path], None
        dist, path = fastdtw_approx(a, b, radius=radius if radius else 1)
        return dist, path, None
    raise ValueError(f"Nieznana metoda DTW: {method!r}")


# --------------------------------------------------------------------------- #
# Przesunięcie fazowe (lead-lag) ze ścieżki dopasowania
# --------------------------------------------------------------------------- #
def lead_lag_from_path(path: list[tuple[int, int]]) -> float:
    """
    Średnie przesunięcie fazowe = mean(j - i) po ścieżce dopasowania.

    > 0  -> A wyprzedza B (B nadąża później)
    < 0  -> B wyprzedza A
    """
    if not path:
        return 0.0
    diffs = np.array([j - i for (i, j) in path], dtype=float)
    return float(diffs.mean())


def path_diagonal_deviation(path: list[tuple[int, int]]) -> float:
    """Średnie odchylenie ścieżki od diagonali |i - j| (miara asynchronii)."""
    if not path:
        return 0.0
    dev = np.array([abs(i - j) for (i, j) in path], dtype=float)
    return float(dev.mean())


def direction_label(lag: float, label_a: str, label_b: str, tol: float = 0.5) -> str:
    """Słowny opis kierunku zależności na podstawie znaku lag."""
    if abs(lag) < tol:
        return "Synchroniczne (brak wyraźnego lidera)"
    if lag > 0:
        return f"{label_a} wyprzedza {label_b}"
    return f"{label_b} wyprzedza {label_a}"


# --------------------------------------------------------------------------- #
# Informacja o aktywnym backendzie (do logów / raportu)
# --------------------------------------------------------------------------- #
def backend_info() -> dict[str, bool]:
    return {
        "fastdtw_lib": _HAS_FASTDTW,
        "tslearn_lib": _HAS_TSLEARN,
        "numpy_fallback": not (_HAS_FASTDTW and _HAS_TSLEARN),
    }
