"""Small statistics helpers: bootstrap, Wilson interval, t-test, Benjamini-Hochberg."""

import math
import random

SEED = 12345
RESAMPLES = 2000
Z95 = 1.959963984540054


def mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs) if xs else float("nan")


def percentile(sorted_xs, q):
    """Linear interpolation between closest ranks, q in [0, 1]."""
    if not sorted_xs:
        return float("nan")
    k = (len(sorted_xs) - 1) * q
    f, c = math.floor(k), math.ceil(k)
    if f == c:
        return sorted_xs[int(k)]
    return sorted_xs[f] + (sorted_xs[c] - sorted_xs[f]) * (k - f)


def bootstrap(units, stat, resamples=RESAMPLES, seed=SEED):
    """95% percentile interval of stat(sample) over resamples of the units, with replacement."""
    rng = random.Random(seed)
    n = len(units)
    vals = []
    for _ in range(resamples):
        sample = [units[rng.randrange(n)] for _ in range(n)]
        v = stat(sample)
        if v == v:  # skip NaN
            vals.append(v)
    vals.sort()
    return percentile(vals, 0.025), percentile(vals, 0.975)


def wilson(k, n, z=Z95):
    """Wilson score interval for k successes in n trials."""
    if n <= 0 or k < 0 or k > n:
        return None, None
    p = k / n
    d = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, centre - half), min(1.0, centre + half)


def _betacf(a, b, x):
    """Continued fraction for the incomplete beta function (Numerical Recipes, betacf)."""
    tiny = 1e-300
    qab, qap, qam = a + b, a + 1, a - 1
    c, d = 1.0, 1 - qab * x / qap
    d = 1 / (d if abs(d) > tiny else tiny)
    h = d
    for m in range(1, 301):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1 + aa * d
        d = 1 / (d if abs(d) > tiny else tiny)
        c = 1 + aa / c if abs(1 + aa / c) > tiny else tiny
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1 + aa * d
        d = 1 / (d if abs(d) > tiny else tiny)
        c = 1 + aa / c if abs(1 + aa / c) > tiny else tiny
        de = d * c
        h *= de
        if abs(de - 1) < 3e-14:
            break
    return h


def betai(a, b, x):
    """Regularised incomplete beta function I_x(a, b)."""
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    lbt = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1 - x)
    if x < (a + 1) / (a + b + 2):
        return math.exp(lbt) * _betacf(a, b, x) / a
    return 1 - math.exp(lbt) * _betacf(b, a, 1 - x) / b


def t_test(xs):
    """Two-sided one-sample t-test of mean zero. Returns (t, df, p)."""
    n = len(xs)
    if n < 2:
        return float("nan"), 0, float("nan")
    m = sum(xs) / n
    var = sum((x - m) ** 2 for x in xs) / (n - 1)
    df = n - 1
    if var == 0:
        return (0.0, df, 1.0) if m == 0 else (math.copysign(float("inf"), m), df, 0.0)
    t = m / math.sqrt(var / n)
    p = betai(df / 2, 0.5, df / (df + t * t))
    return t, df, min(1.0, p)


def bh_adjust(ps):
    """Benjamini-Hochberg adjusted p-values, in the input order."""
    n = len(ps)
    order = sorted(range(n), key=lambda i: ps[i])
    adj = [0.0] * n
    running = 1.0
    for rank in range(n, 0, -1):
        i = order[rank - 1]
        running = min(running, ps[i] * n / rank)
        adj[i] = running
    return adj


def slope(xs, ys):
    """Least-squares slope of ys on xs."""
    n = len(xs)
    if n < 2:
        return float("nan")
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx == 0:
        return float("nan")
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx


def r(x, digits=4):
    """Round for output, keeping None and NaN readable."""
    if x is None:
        return None
    if isinstance(x, float) and x != x:
        return None
    return round(x, digits) + 0.0  # no negative zero
