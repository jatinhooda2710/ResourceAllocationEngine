from collections.abc import Iterable, Sequence

from sklearn.tree import DecisionTreeClassifier

from .batch import outcome, solve_batch
from .domain import (
    Candidate, Priority, Scenario, Visit, available_options, eligible_candidates, travel_order, visit_order,
)


FEATURE_NAMES = (
    "travel minutes",
    "minutes of scheduling slack",
    "later visits this clinician can cover",
    "later visits only this clinician can cover",
    "later high-priority visits only this clinician can cover",
)


def decision_features(
    options: Sequence[Candidate],
    remaining_visits: Sequence[Visit],
    available: set[str],
    eligible: dict[str, dict[str, Candidate]],
) -> list[tuple[int, ...]]:
    later_visit_counts = dict.fromkeys(available, 0)
    sole_option_counts = dict.fromkeys(available, 0)
    high_priority_counts = dict.fromkeys(available, 0)
    for visit in remaining_visits:
        options_for_later_visit = available.intersection(eligible[visit.id])
        for clinician_id in options_for_later_visit:
            later_visit_counts[clinician_id] += 1
        if len(options_for_later_visit) == 1:
            clinician_id = next(iter(options_for_later_visit))
            sole_option_counts[clinician_id] += 1
            high_priority_counts[clinician_id] += visit.priority == Priority.HIGH

    return [
        (
            candidate.travel_minutes,
            candidate.slack_minutes,
            later_visit_counts[candidate.clinician_id],
            sole_option_counts[candidate.clinician_id],
            high_priority_counts[candidate.clinician_id],
        )
        for candidate in options
    ]


def train_ranker(scenarios: Iterable[Scenario]) -> DecisionTreeClassifier:
    """Learn which feasible commitments preserve the best residual coverage."""
    features: list[tuple[int, ...]] = []
    labels: list[int] = []
    for scenario_index, scenario in enumerate(scenarios):
        eligible = eligible_candidates(scenario)
        visits = visit_order(scenario)
        available = {clinician.id for clinician in scenario.clinicians}
        for index, visit in enumerate(visits):
            options = sorted(available_options(visit, available, eligible), key=travel_order)
            if not options:
                continue
            if len(options) == 1:
                available.remove(options[0].clinician_id)
                continue

            remaining_visits = visits[index + 1 :]
            scores = []
            for candidate in options:
                rest = solve_batch(remaining_visits, available - {candidate.clinician_id}, eligible)
                rest[visit.id] = candidate
                high_priority, covered, _ = outcome(visits[index:], rest)
                scores.append((high_priority, covered))

            best = max(scores)
            features.extend(decision_features(options, remaining_visits, available, eligible))
            labels.extend(int(score == best) for score in scores)
            # Learn from states reached by both nearby and coverage-preserving choices.
            chosen = scores.index(best) if (scenario_index + index) % 2 == 0 else 0
            available.remove(options[chosen].clinician_id)

    if not features:
        raise ValueError("Training needs at least one visit with competing eligible clinicians.")
    return DecisionTreeClassifier(
        max_depth=5, min_samples_leaf=12, random_state=0
    ).fit(features, labels)


def rank_options(
    model: DecisionTreeClassifier, features: list[tuple[int, ...]]
) -> tuple[int, str]:
    scores = model.predict_proba(features)[:, list(model.classes_).index(1)]
    chosen = int(scores.argmax())  # Options are already in travel and ID order for ties.
    if sum(scores == scores[chosen]) > 1:
        return chosen, "The model tied its top candidates. Travel time and clinician ID break ties."

    conditions = []
    for node in model.decision_path([features[chosen]]).indices:
        feature_index = model.tree_.feature[node]
        if feature_index >= 0:
            value = features[chosen][feature_index]
            threshold = model.tree_.threshold[node]
            comparison = "at most" if value <= threshold else "more than"
            conditions.append(f"{FEATURE_NAMES[feature_index]} {comparison} {threshold:g}")
    return chosen, f"The model ranked this clinician highest. The decision path used {', '.join(conditions)}."
