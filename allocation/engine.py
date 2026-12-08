from dataclasses import dataclass
from enum import Enum
from time import perf_counter_ns

from sklearn.tree import DecisionTreeClassifier

from .batch import solve_batch
from .domain import (
    Candidate, Priority, Scenario, available_options, eligible_candidates, travel_order, visit_order,
)
from .learning import decision_features, rank_options


class Strategy(str, Enum):
    GREEDY = "greedy"
    BATCH = "batch"
    ML = "ml"


@dataclass(frozen=True)
class Assignment:
    candidate: Candidate
    explanation: str


@dataclass(frozen=True)
class Unassigned:
    visit_id: str
    explanation: str


@dataclass(frozen=True)
class AllocationResult:
    strategy: Strategy
    assignments: tuple[Assignment, ...]
    unassigned: tuple[Unassigned, ...]
    high_priority_covered: int
    travel_minutes: int
    runtime_ns: int

    @property
    def objective(self) -> tuple[int, int, int]:
        return self.high_priority_covered, len(self.assignments), -self.travel_minutes


def allocate(scenario: Scenario, strategy: Strategy, *, model: DecisionTreeClassifier | None = None) -> AllocationResult:
    strategy = Strategy(strategy)
    if strategy is Strategy.ML and model is None:
        raise ValueError("ML allocation requires a trained decision tree.")

    started = perf_counter_ns()
    eligible = eligible_candidates(scenario)
    visits = visit_order(scenario)
    available = {clinician.id for clinician in scenario.clinicians}
    decisions: dict[str, Assignment] = {}

    if strategy is Strategy.BATCH:
        for visit_id, candidate in solve_batch(visits, available, eligible).items():
            decisions[visit_id] = Assignment(
                candidate, "Part of the batch plan that maximizes priority coverage and total coverage, then minimizes travel."
            )
    else:
        for index, visit in enumerate(visits):
            options = available_options(visit, available, eligible)
            if not options:
                continue
            if len(options) == 1:
                candidate, explanation = options[0], "Only eligible clinician remaining."
            elif strategy is Strategy.ML:
                assert model is not None
                options.sort(key=travel_order)
                features = decision_features(options, visits[index + 1 :], available, eligible)
                selected, explanation = rank_options(model, features)
                candidate = options[selected]
            else:
                candidate = min(options, key=travel_order)
                explanation = "Shortest estimated travel among eligible clinicians remaining."

            decisions[visit.id] = Assignment(candidate, explanation)
            available.remove(candidate.clinician_id)

    unassigned = []
    for visit in visits:
        if visit.id in decisions:
            continue
        if eligible[visit.id]:
            reason = "The eligible clinicians were allocated to other visits."
        elif not scenario.clinicians:
            reason = "No clinicians in this dispatch run."
        elif not any(visit.skills <= clinician.skills for clinician in scenario.clinicians):
            reason = "No clinician has all required skills."
        else:
            reason = "No qualified clinician can finish within both time windows after travel."
        unassigned.append(Unassigned(visit.id, reason))

    high_priority_covered = sum(
        visit.priority == Priority.HIGH and visit.id in decisions for visit in visits
    )
    travel_minutes = sum(assignment.candidate.travel_minutes for assignment in decisions.values())
    return AllocationResult(
        strategy, tuple(decisions.values()), tuple(unassigned), high_priority_covered,
        travel_minutes, perf_counter_ns() - started,
    )
