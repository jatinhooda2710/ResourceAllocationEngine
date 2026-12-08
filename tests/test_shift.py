import unittest

from allocation.domain import Clinician, Location, Priority, Visit, Window
from allocation.scenarios import ROUTINE, WOUND_CARE
from allocation.shift import HomeVisit, ShiftClinician, ShiftScenario, compare_plans, plan_shift, prepare, schedule_route
from allocation.shift_scenarios import sample_shifts


class ShiftPlannerTests(unittest.TestCase):
    def test_drive_that_would_overlap_break_starts_after_it(self) -> None:
        worker = ShiftClinician(Clinician("nurse", Location(0, 0), Window(660, 810), ROUTINE), "Nurse", Window(710, 740))
        visit = HomeVisit(Visit("visit", Location(6, 0), Window(700, 780), 15, ROUTINE), "Visit")
        scenario = ShiftScenario("break", "Break", "", 700, (worker,), (visit,), (), (), "nurse")
        for strategy in ("greedy", "batch"):
            stop = plan_shift(scenario, strategy).stops[0]
            self.assertEqual((stop.start, stop.finish, stop.travel_minutes), (752, 767, 12))

    def test_batch_preserves_a_specialist_when_greedy_cannot_insert_both_visits(self) -> None:
        specialists = ShiftClinician(Clinician("specialist", Location(1, 0), Window(660, 800), ROUTINE | WOUND_CARE), "Specialist")
        generalist = ShiftClinician(Clinician("generalist", Location(2, 0), Window(660, 800), ROUTINE), "Generalist")
        visits = (
            HomeVisit(Visit("routine", Location(0, 0), Window(660, 694), 30, ROUTINE), "Routine"),
            HomeVisit(Visit("wound", Location(2, 1), Window(675, 710), 30, WOUND_CARE), "Wound"),
        )
        scenario = ShiftScenario("scarcity", "Scarcity", "", 660, (specialists, generalist), visits, (), (), "specialist")
        self.assertEqual(plan_shift(scenario, "greedy").metrics.covered, 1)
        batch = plan_shift(scenario, "batch")
        self.assertEqual(batch.solver_status, "Optimal")
        self.assertEqual({stop.visit_id: stop.clinician_id for stop in batch.stops}, {"routine": "generalist", "wound": "specialist"})

    def test_paired_runs_preserve_history_and_confirmed_survivor_visits(self) -> None:
        for scenario in sample_shifts():
            completed = {booking.visit_id for booking in scenario.completed}
            jobs = {item.visit.id: item for item in scenario.visits}
            for strategy in ("greedy", "batch"):
                normal = plan_shift(scenario, strategy)
                after = plan_shift(scenario, strategy, scenario.callout_clinician)
                changes = compare_plans(normal, after, scenario.callout_clinician)
                self.assertEqual([stop for stop in normal.stops if stop.completed], [stop for stop in after.stops if stop.completed])
                self.assertFalse(completed & set(changes.moved + changes.dropped + changes.newly_scheduled))
                for absent, plan in ((None, normal), (scenario.callout_clinician, after)):
                    with self.subTest(scenario=scenario.id, strategy=strategy, absent=absent):
                        problem = prepare(scenario, absent)
                        planned = {stop.visit_id: stop for stop in plan.stops}
                        self.assertEqual(len(planned), len(plan.stops))
                        self.assertEqual(set(planned) | {item.visit_id for item in plan.unassigned}, set(jobs))
                        self.assertEqual(plan.metrics.high_priority, sum(jobs[key].visit.priority == Priority.HIGH for key in planned))
                        for booking in problem.locked.values():
                            stop = planned[booking.visit_id]
                            self.assertTrue(stop.locked)
                            self.assertEqual((stop.clinician_id, stop.start), (booking.clinician_id, booking.start))
                        for clinician_id in problem.clinicians:
                            route = tuple(stop for stop in plan.stops if stop.clinician_id == clinician_id and not stop.completed)
                            self.assertEqual(schedule_route(problem, clinician_id, tuple(stop.visit_id for stop in route)), route)
                        if absent:
                            self.assertFalse(any(stop.clinician_id == absent and not stop.completed for stop in plan.stops))
