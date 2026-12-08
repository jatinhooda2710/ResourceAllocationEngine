from collections.abc import Iterable
from dataclasses import dataclass
from statistics import median
from time import perf_counter

from sklearn.tree import DecisionTreeClassifier

from .domain import Priority, Scenario
from .engine import AllocationResult, Strategy, allocate
from .learning import train_ranker
from .scenarios import PROFILES, held_out_scenarios, scarce_skill_demo, training_scenarios


@dataclass(frozen=True)
class Measurement:
    result: AllocationResult
    runtime_ms: float


@dataclass(frozen=True)
class Comparison:
    visits: int
    high_priority: int
    measurements: dict[Strategy, Measurement]


def compare(scenarios: Iterable[Scenario], model: DecisionTreeClassifier) -> list[Comparison]:
    cases = []
    for scenario in scenarios:
        measurements = {}
        for strategy in Strategy:
            trials = [allocate(scenario, strategy, model=model) for _ in range(3)]
            measurements[strategy] = Measurement(
                trials[0], median(result.runtime_ns for result in trials) / 1_000_000,
            )
        cases.append(Comparison(
            len(scenario.visits), sum(visit.priority == Priority.HIGH for visit in scenario.visits), measurements,
        ))
    return cases


def print_results(label: str, cases: list[Comparison]) -> None:
    total_visits = sum(case.visits for case in cases)
    high_priority_visits = sum(case.high_priority for case in cases)
    print(f"\n{label} ({len(cases)} scenarios)")
    print(f"{'Strategy':<10} {'High priority':>14} {'All visits':>12} {'Travel min':>12} {'Median ms':>11} {'W/T/L vs greedy':>17}")
    for strategy in Strategy:
        measurements = [case.measurements[strategy] for case in cases]
        high = sum(item.result.high_priority_covered for item in measurements)
        covered = sum(len(item.result.assignments) for item in measurements)
        travel = sum(item.result.travel_minutes for item in measurements)
        runtime = median(item.runtime_ms for item in measurements)
        wins = ties = losses = 0
        for case in cases:
            objective = case.measurements[strategy].result.objective
            baseline = case.measurements[Strategy.GREEDY].result.objective
            wins += objective > baseline
            ties += objective == baseline
            losses += objective < baseline
        comparison = f"{wins}/{ties}/{losses}" if strategy is not Strategy.GREEDY else "—"
        print(f"{strategy.value:<10} {f'{high}/{high_priority_visits}':>14} {f'{covered}/{total_visits}':>12} {travel:>12} {runtime:>11.3f} {comparison:>17}")


def main() -> None:
    started = perf_counter()
    training = list(training_scenarios())
    model = train_ranker(training)
    print(f"Trained on {len(training)} synthetic scenarios in {perf_counter() - started:.2f} s.")
    demo = compare([scarce_skill_demo()], model)
    groups = {profile: compare(held_out_scenarios(profile), model) for profile in PROFILES}
    print_results("Held-out total", [case for group in groups.values() for case in group])
    for profile, cases in groups.items():
        print_results(profile, cases)
    print_results("Handwritten scarce-skill example (outside benchmark)", demo)
    for strategy, measurement in demo[0].measurements.items():
        assignments = ", ".join(
            f"{assignment.candidate.visit_id} → {assignment.candidate.clinician_id}"
            for assignment in measurement.result.assignments
        )
        print(f"  {strategy.value:<8} {assignments}")


if __name__ == "__main__":
    main()
