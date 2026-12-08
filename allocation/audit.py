"""Check comparison sensitivity to scenario design and report coverage-matched travel."""

from collections.abc import Iterator
from random import Random

from .benchmark import Comparison, compare, print_results
from .domain import Clinician, Location, Priority, Scenario, Visit, Window
from .engine import Strategy
from .learning import train_ranker
from .scenarios import INJECTIONS, PROFILES, ROUTINE, WOUND_CARE, generate_scenario, training_scenarios


def surplus_scenarios(seeds: range) -> Iterator[Scenario]:
    """Give a small queue many interchangeable clinicians and wide time windows."""
    all_skills = ROUTINE | WOUND_CARE | INJECTIONS
    for seed in seeds:
        rng = Random(f"surplus-audit-{seed}")
        clinicians = tuple(
            Clinician(
                f"c{index:02d}", Location(rng.uniform(0, 12), rng.uniform(0, 12)),
                Window(480, 720), all_skills,
            )
            for index in range(rng.randint(18, 24))
        )
        visits = tuple(
            Visit(
                f"v{index:02d}", Location(rng.uniform(0, 12), rng.uniform(0, 12)),
                Window(480, 660), rng.randint(20, 45), rng.choice((ROUTINE, WOUND_CARE, INJECTIONS)),
                Priority.HIGH if rng.random() < 0.3 else Priority.ROUTINE,
            )
            for index in range(rng.randint(5, 7))
        )
        yield Scenario(f"surplus-audit-{seed}", 480, clinicians, visits)


def neighborhood_scenarios(seeds: range) -> Iterator[Scenario]:
    """Correlate demand and supply geographically and draw skill sets independently."""
    centers = ((2, 2), (9, 3), (6, 10))
    for seed in seeds:
        rng = Random(f"neighborhood-audit-{seed}")
        clinicians, visits = [], []
        for x, y in centers:
            for _ in range(rng.randint(3, 5)):
                skills = ROUTINE | (WOUND_CARE if rng.random() < 0.4 else frozenset())
                if rng.random() < 0.5:
                    skills = skills | INJECTIONS
                clinicians.append(Clinician(
                    f"c{len(clinicians):02d}", Location(rng.gauss(x, 1), rng.gauss(y, 1)),
                    Window(rng.randint(480, 510), rng.randint(620, 690)), skills,
                ))
            for _ in range(rng.randint(2, 6)):
                start = rng.randint(480, 590)
                visits.append(Visit(
                    f"v{len(visits):02d}", Location(rng.gauss(x, 1), rng.gauss(y, 1)),
                    Window(start, start + rng.randint(45, 100)), rng.randint(20, 45),
                    rng.choice((ROUTINE, ROUTINE, WOUND_CARE, INJECTIONS)),
                    Priority.HIGH if rng.random() < 0.3 else Priority.ROUTINE,
                ))
        yield Scenario(f"neighborhood-audit-{seed}", 480, tuple(clinicians), tuple(visits))


def print_paired_travel(cases: list[Comparison]) -> None:
    for strategy in (Strategy.BATCH, Strategy.ML):
        coverage_better = coverage_equal = coverage_worse = 0
        travel_difference = 0
        for case in cases:
            baseline = case.measurements[Strategy.GREEDY].result
            result = case.measurements[strategy].result
            baseline_coverage = baseline.objective[:2]
            coverage = result.objective[:2]
            if coverage == baseline_coverage:
                coverage_equal += 1
                travel_difference += result.travel_minutes - baseline.travel_minutes
            elif coverage > baseline_coverage:
                coverage_better += 1
            else:
                coverage_worse += 1
        print(
            f"{strategy.value:<5} coverage better/equal/worse: "
            f"{coverage_better}/{coverage_equal}/{coverage_worse}. "
            f"Travel difference at equal coverage: {travel_difference:+d} min."
        )


def main() -> None:
    model = train_ranker(training_scenarios())
    seeds = range(40_001, 40_101)
    workloads = {
        "Original profiles with fresh seeds": (
            generate_scenario(profile, seed) for profile in PROFILES for seed in seeds
        ),
        "Surplus interchangeable clinicians": surplus_scenarios(seeds),
        "Clustered neighborhoods": neighborhood_scenarios(seeds),
    }
    for label, scenarios in workloads.items():
        cases = compare(scenarios, model)
        print_results(label, cases)
        print_paired_travel(cases)


if __name__ == "__main__":
    main()
