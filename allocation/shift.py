"""Plan remaining home visits from a shared mid-shift checkpoint."""

from dataclasses import dataclass
from math import ceil
from time import perf_counter_ns

from .domain import Clinician, Location, Priority, Visit, Window, travel_estimate


@dataclass(frozen=True)
class ShiftClinician:
    clinician: Clinician
    name: str
    break_window: Window | None = None


@dataclass(frozen=True)
class HomeVisit:
    visit: Visit
    name: str
    usual_clinician: str | None = None


@dataclass(frozen=True)
class Booking:
    visit_id: str
    clinician_id: str
    start: int


@dataclass(frozen=True)
class ShiftScenario:
    id: str
    title: str
    description: str
    checkpoint: int
    clinicians: tuple[ShiftClinician, ...]
    visits: tuple[HomeVisit, ...]
    completed: tuple[Booking, ...]
    confirmed: tuple[Booking, ...]
    callout_clinician: str


@dataclass(frozen=True)
class Stop:
    visit_id: str
    clinician_id: str
    start: int
    finish: int
    travel_minutes: int
    completed: bool = False
    locked: bool = False


@dataclass(frozen=True)
class RouteProblem:
    clinicians: dict[str, ShiftClinician]
    visits: dict[str, HomeVisit]
    origins: dict[str, Location]
    checkpoint: int
    locked: dict[str, Booking]
    released: frozenset[str]
    completed: tuple[Stop, ...]


@dataclass(frozen=True)
class ShiftMetrics:
    covered: int
    high_priority: int
    continuity: int
    travel_minutes: int
    runtime_ms: float


@dataclass(frozen=True)
class UnplannedVisit:
    visit_id: str
    explanation: str


@dataclass(frozen=True)
class ShiftPlan:
    solver_status: str
    stops: tuple[Stop, ...]
    unassigned: tuple[UnplannedVisit, ...]
    metrics: ShiftMetrics


@dataclass(frozen=True)
class PlanChanges:
    moved: tuple[str, ...]
    dropped: tuple[str, ...]
    newly_scheduled: tuple[str, ...]
    recovered: tuple[str, ...]


def prepare(scenario: ShiftScenario, absent: str | None = None) -> RouteProblem:
    roster = {row.clinician.id: row for row in scenario.clinicians}
    jobs = {row.visit.id: row for row in scenario.visits}
    origins = {key: row.clinician.location for key, row in roster.items()}
    completed = []
    for booking in sorted(scenario.completed, key=lambda row: row.start):
        visit = jobs.pop(booking.visit_id).visit
        finish = booking.start + visit.duration
        if finish > scenario.checkpoint:
            raise ValueError("A completed visit must finish by the checkpoint.")
        travel = ceil(travel_estimate(origins[booking.clinician_id], visit.location))
        completed.append(Stop(visit.id, booking.clinician_id, booking.start, finish, travel, completed=True))
        origins[booking.clinician_id] = visit.location
    if absent is not None:
        del roster[absent]
    locked = {booking.visit_id: booking for booking in scenario.confirmed if booking.clinician_id in roster}
    released = frozenset(booking.visit_id for booking in scenario.confirmed if booking.clinician_id == absent)
    return RouteProblem(roster, jobs, origins, scenario.checkpoint, locked, released, tuple(completed))


def after_break(start: int, duration: int, pause: Window | None) -> int:
    if pause and duration and start < pause.end and start + duration > pause.start:
        return pause.end
    return start


def schedule_route(problem: RouteProblem, clinician_id: str, visit_ids: tuple[str, ...]) -> tuple[Stop, ...] | None:
    worker = problem.clinicians[clinician_id]
    clinician = worker.clinician
    departure = max(problem.checkpoint, clinician.availability.start)
    current = problem.origins[clinician_id]
    stops = []
    for visit_id in visit_ids:
        visit = problem.visits[visit_id].visit
        booking = problem.locked.get(visit_id)
        if not visit.skills <= clinician.skills or (booking and booking.clinician_id != clinician_id):
            return None
        travel = ceil(travel_estimate(current, visit.location))
        arrival = after_break(departure, travel, worker.break_window) + travel
        earliest = after_break(max(arrival, visit.window.start), visit.duration, worker.break_window)
        start = booking.start if booking else earliest
        finish = start + visit.duration
        if start < earliest or finish > min(visit.window.end, clinician.availability.end):
            return None
        if after_break(start, visit.duration, worker.break_window) != start:
            return None
        stops.append(Stop(visit_id, clinician_id, start, finish, travel, locked=booking is not None))
        departure, current = finish, visit.location
    return tuple(stops)


def greedy_routes(problem: RouteProblem) -> dict[str, tuple[Stop, ...]]:
    routes = {}
    bookings = sorted(problem.locked.values(), key=lambda item: item.start)
    for clinician_id in problem.clinicians:
        reserved = tuple(item.visit_id for item in bookings if item.clinician_id == clinician_id)
        plan = schedule_route(problem, clinician_id, reserved)
        if plan is None:
            raise ValueError(f"Confirmed appointments conflict for {clinician_id}.")
        routes[clinician_id] = plan

    remaining = (item for item in problem.visits.values() if item.visit.id not in problem.locked)
    for item in sorted(remaining, key=lambda row: (
        -row.visit.priority, row.visit.id not in problem.released, row.visit.window.end, row.visit.id,
    )):
        best = None
        for clinician_id, route in routes.items():
            ids = tuple(stop.visit_id for stop in route)
            travel = sum(stop.travel_minutes for stop in route)
            for index in range(len(ids) + 1):
                candidate = schedule_route(problem, clinician_id, ids[:index] + (item.visit.id,) + ids[index:])
                if candidate is None:
                    continue
                increase = sum(stop.travel_minutes for stop in candidate) - travel
                score = (clinician_id != item.usual_clinician, increase, clinician_id, index)
                if best is None or score < best[0]:
                    best = score, candidate
        if best:
            routes[best[0][2]] = best[1]
    return routes


def plan_shift(scenario: ShiftScenario, strategy: str, absent: str | None = None) -> ShiftPlan:
    if strategy == "batch":
        from .shift_batch import optimize_routes
    elif strategy != "greedy":
        raise ValueError(f"Unknown shift strategy {strategy!r}.")

    started = perf_counter_ns()
    problem = prepare(scenario, absent)
    seed = greedy_routes(problem)
    if strategy == "batch":
        routes, status = optimize_routes(problem, seed)
    else:
        routes, status = seed, "Greedy insertion"

    stops = problem.completed + tuple(stop for route in routes.values() for stop in route)
    covered = {stop.visit_id for stop in stops}
    by_id = {item.visit.id: item for item in scenario.visits}
    unassigned = []
    for visit_id, item in problem.visits.items():
        if visit_id in covered:
            continue
        qualified = [key for key, row in problem.clinicians.items() if item.visit.skills <= row.clinician.skills]
        if not qualified:
            reason = "No available clinician has all required skills."
        elif not any(schedule_route(problem, key, (visit_id,)) for key in qualified):
            reason = "No qualified clinician can reach and complete this visit within its window, shift, and break."
        else:
            reason = "Left uncovered in the selected plan with competing visits and confirmed appointments."
        unassigned.append(UnplannedVisit(visit_id, reason))
    metrics = ShiftMetrics(
        len(stops),
        sum(by_id[stop.visit_id].visit.priority == Priority.HIGH for stop in stops),
        sum(by_id[stop.visit_id].usual_clinician == stop.clinician_id for stop in stops),
        sum(stop.travel_minutes for stop in stops),
        (perf_counter_ns() - started) / 1_000_000,
    )
    return ShiftPlan(status, stops, tuple(unassigned), metrics)


def compare_plans(before: ShiftPlan, after: ShiftPlan, absent: str) -> PlanChanges:
    normal = {stop.visit_id: stop for stop in before.stops if not stop.completed}
    callout = {stop.visit_id: stop for stop in after.stops if not stop.completed}
    shared = normal.keys() & callout.keys()
    moved = [key for key in shared if (normal[key].clinician_id, normal[key].start)
             != (callout[key].clinician_id, callout[key].start)]
    return PlanChanges(
        tuple(sorted(moved)),
        tuple(sorted(normal.keys() - callout.keys())),
        tuple(sorted(callout.keys() - normal.keys())),
        tuple(sorted(key for key in shared if normal[key].clinician_id == absent)),
    )
