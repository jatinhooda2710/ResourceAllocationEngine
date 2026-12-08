from dataclasses import replace
from itertools import product
import unittest

from allocation.batch import outcome
from allocation.domain import (
    Clinician, Location, Priority, Scenario, Visit, Window, eligible_candidates, schedule,
)
from allocation.engine import Strategy, allocate
from allocation.learning import decision_features, train_ranker
from allocation.scenarios import (
    PROFILES, ROUTINE, WOUND_CARE, generate_scenario, held_out_scenarios, scarce_skill_demo,
    training_scenarios,
)


class EligibilityTests(unittest.TestCase):
    def test_travel_wait_and_finishing_at_the_deadline(self) -> None:
        clinician = Clinician("c", Location(0, 0), Window(480, 525), ROUTINE)
        visit = Visit("v", Location(2, 0), Window(505, 525), 20, ROUTINE)
        scenario = Scenario("window-boundary", 480, (clinician,), (visit,))
        candidate = schedule(scenario, clinician, visit)
        self.assertIsNotNone(candidate)
        self.assertEqual((candidate.travel_minutes, candidate.start, candidate.finish), (4, 505, 525))
        self.assertIsNone(schedule(replace(scenario, dispatch_at=502), clinician, visit))
        self.assertIsNone(schedule(scenario, replace(clinician, availability=Window(480, 524)), visit))
        self.assertIsNone(schedule(scenario, clinician, replace(visit, skills=ROUTINE | WOUND_CARE)))

    def test_unassigned_explanations_distinguish_skills_and_timing(self) -> None:
        scenario = scarce_skill_demo()
        missing_skill = replace(scenario, clinicians=(scenario.clinicians[1],), visits=(scenario.visits[1],))
        late_dispatch = replace(scenario, dispatch_at=565)
        self.assertIn("skills", allocate(missing_skill, Strategy.BATCH).unassigned[0].explanation)
        self.assertTrue(all("time windows" in row.explanation for row in allocate(late_dispatch, Strategy.BATCH).unassigned))


class StrategyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.model = train_ranker(training_scenarios())

    def test_batch_avoids_the_greedy_scarce_skill_failure(self) -> None:
        scenario = scarce_skill_demo()
        greedy = allocate(scenario, Strategy.GREEDY)
        batch = allocate(scenario, Strategy.BATCH)
        self.assertEqual([row.candidate.clinician_id for row in greedy.assignments], ["cross-trained"])
        self.assertIn("other visits", greedy.unassigned[0].explanation)
        self.assertEqual(
            {row.candidate.visit_id: row.candidate.clinician_id for row in batch.assignments},
            {"routine": "generalist", "wound-care": "cross-trained"},
        )

    def test_batch_matches_exhaustive_search_on_small_scenarios(self) -> None:
        for profile in PROFILES:
            for seed in range(8):
                scenario = generate_scenario(profile, seed)
                scenario = replace(scenario, clinicians=scenario.clinicians[:4], visits=scenario.visits[:5])
                eligible = eligible_candidates(scenario)
                options = [[None, *eligible[visit.id].values()] for visit in scenario.visits]
                best = (0, 0, 0)
                for choices in product(*options):
                    chosen = [choice for choice in choices if choice is not None]
                    if len({choice.clinician_id for choice in chosen}) == len(chosen):
                        best = max(best, outcome(scenario.visits, {choice.visit_id: choice for choice in chosen}))
                with self.subTest(scenario=scenario.id):
                    self.assertEqual(allocate(scenario, Strategy.BATCH).objective, best)

    def test_priority_coverage_takes_precedence_over_shorter_travel(self) -> None:
        demo = scarce_skill_demo()
        high_priority = replace(demo.visits[1], location=Location(20, 0), priority=Priority.HIGH)
        scenario = replace(demo, clinicians=demo.clinicians[:1], visits=(demo.visits[0], high_priority))
        for strategy in Strategy:
            with self.subTest(strategy=strategy):
                result = allocate(scenario, strategy, model=self.model)
                self.assertEqual(result.high_priority_covered, 1)
                self.assertEqual(result.assignments[0].candidate.visit_id, "wound-care")

    def test_all_strategies_return_valid_partitions_and_batch_sets_the_ceiling(self) -> None:
        for profile in PROFILES:
            scenario = next(held_out_scenarios(profile))
            eligible = eligible_candidates(scenario)
            ceiling = allocate(scenario, Strategy.BATCH).objective
            for strategy in Strategy:
                with self.subTest(profile=profile, strategy=strategy):
                    result = allocate(scenario, strategy, model=self.model)
                    assigned = [row.candidate for row in result.assignments]
                    decided = [row.visit_id for row in assigned] + [row.visit_id for row in result.unassigned]
                    self.assertCountEqual(decided, [visit.id for visit in scenario.visits])
                    self.assertEqual(len({row.clinician_id for row in assigned}), len(assigned))
                    self.assertTrue(all(row == eligible[row.visit_id][row.clinician_id] for row in assigned))
                    self.assertLessEqual(result.objective, ceiling)

    def test_model_uses_the_current_roster_when_counting_scarce_options(self) -> None:
        scenario = scarce_skill_demo()
        eligible = eligible_candidates(scenario)
        options = list(eligible["routine"].values())
        features = decision_features(options, scenario.visits[1:], {"cross-trained", "generalist"}, eligible)
        self.assertEqual(features[0][3], 1)
        self.assertEqual(features[1][3], 0)

    def test_ml_preserves_the_specialist_on_the_scarce_skill_demo(self) -> None:
        result = allocate(scarce_skill_demo(), Strategy.ML, model=self.model)
        self.assertEqual(len(result.assignments), 2)
        self.assertEqual(result.assignments[0].candidate.clinician_id, "generalist")
        self.assertIn("decision path", result.assignments[0].explanation)

    def test_empty_inputs(self) -> None:
        scenario = scarce_skill_demo()
        for strategy in Strategy:
            with self.subTest(strategy=strategy):
                no_visits = allocate(replace(scenario, visits=()), strategy, model=self.model)
                no_roster = allocate(replace(scenario, clinicians=()), strategy, model=self.model)
                self.assertEqual(no_visits.objective, (0, 0, 0))
                self.assertEqual(no_roster.objective, (0, 0, 0))
                self.assertEqual(len(no_visits.unassigned), 0)
                self.assertEqual(len(no_roster.unassigned), len(scenario.visits))

    def test_training_and_benchmark_scenarios_are_disjoint(self) -> None:
        train_ids = {scenario.id for scenario in training_scenarios()}
        holdout_ids = {scenario.id for profile in PROFILES for scenario in held_out_scenarios(profile)}
        self.assertTrue(train_ids.isdisjoint(holdout_ids))


if __name__ == "__main__":
    unittest.main()
