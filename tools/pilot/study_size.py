# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""R1 design sensitivities only. Never calculate confidence limits from the purposive pilot."""

from fractions import Fraction
from itertools import accumulate, islice
from math import ceil, comb, expm1, fsum, lcm, log, log1p, sqrt
from statistics import NormalDist

from . import study, study_time

ALPHA = Fraction(1, 20)
MARGIN = 0.02


def lower(n: int, successes: int) -> float:
    """One-sided Clopper-Pearson lower bound for small illustrative counts."""
    if not 0 <= successes <= n or not 1 <= n <= 100:
        raise ValueError("expected small illustrative counts")
    if not successes:
        return 0.0
    lo, hi = 0.0, 1.0
    for _ in range(60):
        p = (lo + hi) / 2
        tail = fsum(comb(n, k) * p ** k * (1 - p) ** (n - k) for k in range(successes, n + 1))
        if tail < ALPHA:
            lo = p
        else:
            hi = p
    return lo


def weights(n: int, percent: int):
    """Exact binomial numerators in increasing count order, common denominator 100**n."""
    if n < 0 or not 0 <= percent <= 100:
        raise ValueError("expected a non-negative count and an event percentage")
    if percent == 100:
        for _ in range(n):
            yield 0
        yield 100 ** n
        return
    other = 100 - percent
    weight = other ** n
    for k in range(n + 1):
        yield weight
        weight = weight * (n - k) * percent // ((k + 1) * other)


def error_limit(n: int, target: int) -> int:
    """Largest error count with a one-sided 95% lower bound at least target%, or -1."""
    if n < 1 or not 0 < target <= 100:
        raise ValueError("expected a positive denominator and a target in 1 to 100 percent")
    denominator = 100 ** n
    # Retain equality. Comparing integers avoids rounding small tail probabilities.
    for k, cumulative in enumerate(accumulate(weights(n, 100 - target))):
        if ALPHA.denominator * cumulative > ALPHA.numerator * denominator:
            return k - 1
    raise ValueError("invalid binomial threshold")


def allowances(answerable: int, controls: int) -> list[int]:
    """Index by missed answerable tasks. Limit non-exact selections across both task kinds."""
    upper = error_limit(answerable + controls, 99)
    limits = []
    for misses in range(error_limit(answerable, 95) + 1):
        exact = answerable - misses
        # For fixed exact, precision falls when another wrong answer is selected.
        # For fewer exact answers, an already excluded error count stays excluded.
        while upper >= 0 and upper > error_limit(exact + upper, 99):
            upper -= 1
        limits.append(min(upper, misses + controls))
    return limits


def joint(answerable: int, controls: int, limits: list[int], exact: int, select_miss: int, select_control: int) -> dict:
    """Chance of crossing both numerical cut-offs, conditional on explicit response assumptions."""
    control_counts = list(accumulate(islice(weights(controls, select_control), max(limits, default=-1) + 1)))
    miss_weight = 0
    both_weight = 0
    for m, (limit, mass) in enumerate(zip(limits, weights(answerable, 100 - exact))):
        miss_weight += mass
        if limit < 0:
            continue
        # Conditional on m misses, only these m and the controls can add incorrect
        # selections. Lift all terms to the same denominator before summing.
        allowed = sum(w * control_counts[min(controls, limit - j)] for j, w in
                      enumerate(islice(weights(m, select_miss), limit + 1)))
        both_weight += mass * allowed * 100 ** (len(limits) - 1 - m)
    probability = both_weight / 100 ** (answerable + controls + max(0, len(limits) - 1))
    return {
        "exact_percent": exact, "select_given_miss_percent": select_miss,
        "select_control_percent": select_control,
        "probability_exact_cutoff": miss_weight / 100 ** answerable,
        "probability_both_cutoffs": probability,
        "probability_both_in_all_settings_if_independent": probability ** len(study.SETTINGS),
    }


def paired(n: int, discordance: float, power: float) -> dict:
    """Normal approximation at equal performance. Cluster the paired difference, not the attempts."""
    if n < 1 or not 0 < discordance <= 1 or not 0.5 < power < 1:
        raise ValueError("check paired design assumptions")
    normal = NormalDist()
    z = normal.inv_cdf(1 - float(ALPHA))
    required = discordance * ((z + normal.inv_cdf(power)) / MARGIN) ** 2
    rho = 0.05

    def workload(count: int, size: int) -> dict:
        # Both the 16 answerable tasks per block and the groups must be complete.
        unit = lcm(study.ANSWERABLE, size)
        rounded = unit * ceil(count / unit)
        blocks = rounded // study.ANSWERABLE
        work = study_time.forecast(True, blocks, study_time.Staff(), study_time.Rates())
        return {
            "blocks": blocks, "answerable_per_setting": rounded, "tasks_across_settings": work["tasks"],
            "paired_person_hours_at_default_rates": work["person_hours"],
        }

    def varying_groups(size: int) -> dict:
        inflation = 1 + (size - 1) * rho
        count = ceil(required * inflation)
        return {
            "variance_inflation": inflation,
            "approximate_power_at_requested_size": normal.cdf(MARGIN * sqrt(n / (discordance * inflation)) - z)
            if not n % size and n * discordance / inflation >= 20 else None,
            "approximate_required_answerable_per_setting": count,
            "rounded_workload": workload(count, size),
        }

    def fixed_groups(groups: int) -> int | None:
        # n / (1 + (n / groups - 1) * rho) cannot exceed groups / rho.
        if groups <= required * rho:
            return None
        size = required * (1 - rho) / (1 - required * rho / groups)
        unit = lcm(study.ANSWERABLE, groups)
        return unit * ceil(size / unit)

    return {
        "discordance": discordance, "maximum_common_exact_rate": 1 - discordance / 2,
        "expected_discordant_at_requested_size": n * discordance,
        "sparse_at_approximate_required_size": required * discordance < 20,
        "independent": varying_groups(1), "ten_per_group": varying_groups(10),
        "correlation_of_differences_within_group": rho,
        "answerable_per_setting_given_equal_groups": {str(k): fixed_groups(k) for k in (10, 40, 100, 200)},
    }


def analyse(blocks: int = 50, power_percent: int = 80) -> dict:
    if not 1 <= blocks <= 250 or power_percent not in (80, 90):
        raise ValueError("use 1 to 250 blocks and 80 or 90 percent power")
    a, c = study.ANSWERABLE * blocks, study.CONTROLS * blocks
    limits = allowances(a, c)
    return {
        "scope": "Hypothetical designs only. No pilot inference, validated test, clinical equivalence or safety decision.",
        "precision_scope": "Numerical cut-off only. A fixed mix of controls and answerable tasks can change precision.",
        "one_sided_alpha": float(ALPHA), "blocks": blocks, "answerable_per_setting": a, "controls_per_setting": c,
        "illustrative_independent_lower_limits": {f"{x}/{n}": lower(n, x)
                                                 for n, x in ((4, 3), (4, 4), (16, 14), (16, 16))},
        "illustrative_discordance_upper_limits": {f"{x}/16": 1 - lower(16, 16 - x) for x in (0, 1, 2)},
        "minimum_perfect_denominator_by_target_percent": {str(t): ceil(log(ALPHA) / log(t / 100)) for t in (95, 99)},
        "minimum_exact_for_95_percent": a - len(limits) + 1 if limits else None,
        "maximum_nonexact_selections_for_99_percent": {
            str(a - m): k if k >= 0 else None for m, k in enumerate(limits)
        },
        "independent_task_scenarios": [joint(a, c, limits, *rates) for rates in (
            (97, 5, 0), (97, 5, 1), (97, 10, 1), (97, 10, 2), (97, 25, 2), (96, 10, 1), (99, 10, 1),
        )],
        "approximate_paired_design": {
            "margin": MARGIN, "target_power_percent": power_percent, "assumed_difference": 0,
            "scope": "Separate normal approximation per setting. Omit power for incomplete groups or fewer than "
                     "20 expected discordances after variance adjustment. No joint power or test decision.",
            "scenarios": [paired(a, q, power_percent / 100) for q in (0.02, 0.04, 0.05, 0.08, 0.10)],
        },
        "independent_relevant_opportunities": {
            "minimum_with_no_events_for_upper_below_0.001": int(log(ALPHA) / log1p(-0.001)) + 1,
            "by_count": {str(n): {"upper_if_zero": -expm1(log(ALPHA) / n), "chance_of_zero_at_0.001": 0.999 ** n}
                         for n in (16, 96, 300, 800, 2995, 3000)},
        },
    }


def register(commands) -> None:
    cmd = commands.add_parser("study-size", help="Check the limits of hypothetical clinical study sizes")
    cmd.add_argument("--blocks", type=int, default=50, help="Sets of 20 tasks per setting, 1 to 250 (default 50)")
    cmd.add_argument("--power-percent", type=int, choices=(80, 90), default=80, help="Paired design only (default 80)")
    cmd.set_defaults(run=lambda args: analyse(args.blocks, args.power_percent))
