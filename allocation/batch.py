from collections.abc import Collection, Sequence

import numpy as np
from scipy.optimize import linear_sum_assignment

from .domain import Candidate, Visit


def solve_batch(
    visits: Sequence[Visit],
    clinicians: Collection[str],
    eligible: dict[str, dict[str, Candidate]],
) -> dict[str, Candidate]:
    """Maximize high-priority coverage, then overall coverage, then minimize travel."""
    if not visits or not clinicians:
        return {}

    clinician_ids = sorted(clinicians)
    column_for = {clinician_id: col for col, clinician_id in enumerate(clinician_ids)}
    costs = np.full((len(visits), len(clinicians) + len(visits)), np.inf)
    max_travel = 0
    for row, visit in enumerate(visits):
        for clinician_id, candidate in eligible[visit.id].items():
            if clinician_id in column_for:
                costs[row, column_for[clinician_id]] = candidate.travel_minutes
                max_travel = max(max_travel, candidate.travel_minutes)

    # One coverage penalty outweighs all possible travel. One priority penalty
    # outweighs all possible coverage and travel differences combined.
    travel_bound = len(visits) * max_travel
    coverage_penalty = travel_bound + 1
    priority_penalty = len(visits) * coverage_penalty + travel_bound + 1
    for row, visit in enumerate(visits):
        costs[row, len(clinicians) + row] = coverage_penalty + visit.priority * priority_penalty

    rows, cols = linear_sum_assignment(costs)
    return {
        visits[row].id: eligible[visits[row].id][clinician_ids[col]]
        for row, col in zip(rows, cols)
        if col < len(clinicians)
    }


def outcome(visits: Sequence[Visit], assignments: dict[str, Candidate]) -> tuple[int, int, int]:
    """A larger tuple is always preferable under the dispatch objective."""
    return (
        sum(visit.priority for visit in visits if visit.id in assignments),
        len(assignments),
        -sum(candidate.travel_minutes for candidate in assignments.values()),
    )
