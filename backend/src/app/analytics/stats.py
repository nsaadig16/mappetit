"""Pure analytics computation functions (no DB): Jaccard, Spearman, proportions, tests and time series."""
import math
import re
from collections.abc import Hashable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from itertools import combinations
from statistics import fmean, median
from typing import Literal

from scipy import stats as scipy_stats

Granularity = Literal["day", "week", "month"]

DECIMALS = 4

# Fish or seafood ingredient (whole word), except the sauces ("fish sauce", "oyster sauce").
# Same syntax in Python and in MongoDB ($regexMatch, PCRE): it is used in both places.
SEAFOOD_REGEX = (
    r"^(?!.*\bsauce\b).*\b(fish|salmon|tuna|cod|haddock|mackerel|sardines?|anchov(y|ies)|prawns?|shrimps?|"
    r"crabs?|lobsters?|mussels?|clams?|oysters?|scallops?|squid|octopus|calamari|monkfish|tilapia|trout|"
    r"herring|sea ?bass|kippers?|halibut|plaice|sole|hake|swordfish|cockles?|langoustines?)\b"
)
_SEAFOOD = re.compile(SEAFOOD_REGEX)


def is_seafood_ingredient(name: str) -> bool:
    """Whether a normalized (lowercase) ingredient is fish or seafood."""
    return _SEAFOOD.search(name) is not None


def rounded(value: float | None) -> float | None:
    """Rounds to 4 decimals (None is kept)."""
    return None if value is None else round(value, DECIMALS)


def jaccard(a: set[str], b: set[str]) -> float:
    """Jaccard index |A ∩ B| / |A ∪ B| (0 if both sets are empty)."""
    union = a | b
    return len(a & b) / len(union) if union else 0.0


def pairwise_jaccard[K: Hashable](sets: Mapping[K, set[str]]) -> list[tuple[K, K, float, int]]:
    """Jaccard of each pair (without repeats or self-comparison): `(a, b, jaccard, shared ingredients)`."""
    keys = sorted(sets)  # type: ignore[type-var]
    return [(a, b, jaccard(sets[a], sets[b]), len(sets[a] & sets[b])) for a, b in combinations(keys, 2)]


def similarity_matrix(labels: Sequence[str], sets: Mapping[str, set[str]]) -> list[list[float]]:
    """Symmetric Jaccard matrix in the order of `labels` (diagonal = 1 if the set is not empty)."""
    return [[rounded(jaccard(sets[a], sets[b])) for b in labels] for a in labels]  # type: ignore[misc]


def average_ranks(values: Sequence[float]) -> list[float]:
    """Ranks (1..n) with ties resolved as the mean of the ranks they occupy, as Spearman does."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        for k in range(i, j + 1):
            ranks[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return ranks


def pearson(x: Sequence[float], y: Sequence[float]) -> float | None:
    """Pearson correlation coefficient; None if either variable is constant."""
    mx, my = fmean(x), fmean(y)
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y, strict=True))
    sxx = sum((a - mx) ** 2 for a in x)
    syy = sum((b - my) ** 2 for b in y)
    if sxx == 0 or syy == 0:
        return None
    return sxy / math.sqrt(sxx * syy)


@dataclass(frozen=True)
class Correlation:
    """Result of a correlation: coefficient, p-value (two-sided) and number of observations."""

    rho: float | None
    p_value: float | None
    n: int


def spearman(x: Sequence[float], y: Sequence[float]) -> Correlation:
    """Spearman rank correlation: Pearson on the ranks; p-value with Student's t approximation (n-2 d.f.).

    Returns `rho = None` if there are fewer than 3 observations or a variable is constant.
    """
    if len(x) != len(y):
        raise ValueError("x and y must have the same length")
    n = len(x)
    if n < 3:
        return Correlation(None, None, n)
    rho = pearson(average_ranks(x), average_ranks(y))
    if rho is None:
        return Correlation(None, None, n)
    rho = max(-1.0, min(1.0, rho))
    if abs(rho) == 1.0:
        return Correlation(rho, 0.0, n)
    t = rho * math.sqrt((n - 2) / (1 - rho**2))
    return Correlation(rho, float(2 * scipy_stats.t.sf(abs(t), n - 2)), n)


def strength(rho: float | None) -> str | None:
    """Label of the strength of a correlation by |rho| (Cohen's convention)."""
    if rho is None:
        return None
    r = abs(rho)
    if r < 0.1:
        return "negligible"
    if r < 0.3:
        return "weak"
    if r < 0.5:
        return "moderate"
    return "strong"


def share(part: int, total: int) -> float | None:
    """Proportion `part / total` (None if the total is 0)."""
    return rounded(part / total) if total else None


def per_million(count: int, population: int | None) -> float | None:
    """`count` per million inhabitants (None if the population is unknown)."""
    return rounded(count / population * 1_000_000) if population else None


def summary(values: Sequence[float]) -> dict[str, float | int | None]:
    """Number of observations, mean and median (None if there are none)."""
    if not values:
        return {"count": 0, "mean": None, "median": None}
    return {"count": len(values), "mean": rounded(fmean(values)), "median": rounded(median(values))}


def two_proportion_p_value(success_a: int, total_a: int, success_b: int, total_b: int) -> float | None:
    """Two-sided p-value of the two-proportion z-test (pooled). None if it cannot be computed."""
    if total_a == 0 or total_b == 0:
        return None
    pooled = (success_a + success_b) / (total_a + total_b)
    if pooled in (0.0, 1.0):
        return None
    se = math.sqrt(pooled * (1 - pooled) * (1 / total_a + 1 / total_b))
    z = (success_a / total_a - success_b / total_b) / se
    return math.erfc(abs(z) / math.sqrt(2))


def mann_whitney_greater_p(a: Sequence[float], b: Sequence[float]) -> float | None:
    """One-sided Mann-Whitney U p-value: the values of `a` tend to be larger than those of `b`."""
    if not a or not b:
        return None
    return float(scipy_stats.mannwhitneyu(a, b, alternative="greater").pvalue)


# --- Time series ------------------------------------------------------------------------------


def truncate(day: date, unit: Granularity) -> date:
    """Start of the period (day, week starting on Monday, month) that contains `day`."""
    if unit == "week":
        return day - timedelta(days=day.weekday())
    if unit == "month":
        return day.replace(day=1)
    return day


def next_period(start: date, unit: Granularity) -> date:
    """Start of the next period."""
    if unit == "week":
        return start + timedelta(days=7)
    if unit == "month":
        return date(start.year + start.month // 12, start.month % 12 + 1, 1)
    return start + timedelta(days=1)


def periods(start: date, end: date, unit: Granularity) -> list[date]:
    """Starts of all the periods between `start` and `end` (inclusive), also those without data."""
    result, current = [], truncate(start, unit)
    while current <= end:
        result.append(current)
        current = next_period(current, unit)
    return result


def align_series(
    starts: Sequence[date],
    counts: Mapping[date, int],
    baseline: int,
    first_data: date | None,
    unit: Granularity,
) -> list[tuple[date, int | None, int | None]]:
    """Aligns the counts to all the periods: `(start, new, cumulative)`.

    Periods without records are 0; those that end before the first data point (`first_data`)
    are None because nothing was being ingested then (incomplete period, not "zero recipes").
    """
    result: list[tuple[date, int | None, int | None]] = []
    cumulative = baseline
    for start in starts:
        if first_data is None or next_period(start, unit) <= first_data:
            result.append((start, None, None))
            continue
        new = counts.get(start, 0)
        cumulative += new
        result.append((start, new, cumulative))
    return result
