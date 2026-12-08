"""Optimize clinician routes jointly with a local CP-SAT model."""

from dataclasses import dataclass
from math import ceil

from ortools.sat.python import cp_model

from .domain import Priority, travel_estimate
from .shift import RouteProblem, Stop, schedule_route


@dataclass(frozen=True)
class VisitVariables:
    assigned: cp_model.IntVar
    start: cp_model.IntVar
    depart: cp_model.IntVar
    travel: cp_model.IntVar


def add_route(
    model: cp_model.CpModel, problem: RouteProblem, clinician_id: str, seed: tuple[Stop, ...],
) -> tuple[dict[str, VisitVariables], dict[tuple[str | None, str | None], cp_model.IntVar]]:
    worker = problem.clinicians[clinician_id]
    shift = worker.clinician.availability
    begin = max(problem.checkpoint, shift.start)
    options = [row.visit for row in problem.visits.values() if schedule_route(problem, clinician_id, (row.visit.id,))]
    if not options:
        return {}, {}

    prefix = clinician_id
    by_id = {}
    arcs = {}
    intervals = []
    idle = model.new_bool_var(f"{prefix}_idle")
    circuit = [(0, 0, idle)]
    incoming = {node: [] for node in range(1, len(options) + 1)}
    for node, visit in enumerate(options, 1):
        label = f"{prefix}_{visit.id}"
        selected = model.new_bool_var(f"{label}_selected")
        booking = problem.locked.get(visit.id)
        earliest = booking.start if booking else max(begin, visit.window.start)
        latest = booking.start if booking else min(shift.end, visit.window.end) - visit.duration
        start = model.new_int_var(earliest, latest, f"{label}_start")
        depart = model.new_int_var(begin, shift.end, f"{label}_depart")
        arrive = model.new_int_var(begin, shift.end, f"{label}_arrive")
        travel = model.new_int_var(0, shift.end - begin, f"{label}_travel")
        model.add(arrive <= start).only_enforce_if(selected)
        intervals.append(model.new_optional_interval_var(depart, travel, arrive, selected, f"{label}_drive"))
        intervals.append(model.new_optional_fixed_size_interval_var(start, visit.duration, selected, f"{label}_care"))
        by_id[visit.id] = VisitVariables(selected, start, depart, travel)
        circuit.append((node, node, ~selected))

    for source, predecessor in enumerate([None, *options]):
        for target, visit in enumerate([None, *options]):
            if source == target:
                continue
            source_id = predecessor.id if predecessor else None
            target_id = visit.id if visit else None
            edge = model.new_bool_var(f"{prefix}_leg_{source}_{target}")
            arcs[source_id, target_id] = edge
            circuit.append((source, target, edge))
            if visit is None:
                continue  # A clinician's route ends at the last home visit.
            origin = predecessor.location if predecessor else problem.origins[clinician_id]
            distance_minutes = ceil(travel_estimate(origin, visit.location))
            incoming[target].append(distance_minutes * edge)
            if predecessor:
                model.add(
                    by_id[visit.id].depart >= by_id[predecessor.id].start + predecessor.duration
                ).only_enforce_if(edge)

    for node, visit in enumerate(options, 1):
        model.add(by_id[visit.id].travel == sum(incoming[node]))
    model.add_circuit(circuit)
    model.add(sum(value.assigned for value in by_id.values()) == 0).only_enforce_if(idle)
    if worker.break_window:
        pause = worker.break_window
        intervals.append(model.new_fixed_size_interval_var(pause.start, pause.end - pause.start, f"{prefix}_break"))
    model.add_no_overlap(intervals)

    seed_by_id = {stop.visit_id: stop for stop in seed}
    path = [None, *seed_by_id, None]
    seed_edges = set(zip(path, path[1:]))
    model.add_hint(idle, not seed)
    for visit_id, variables in by_id.items():
        model.add_hint(variables.assigned, visit_id in seed_by_id)
        if visit_id in seed_by_id:
            model.add_hint(variables.start, seed_by_id[visit_id].start)
    for endpoints, edge in arcs.items():
        model.add_hint(edge, endpoints in seed_edges)
    return by_id, arcs


def optimize_routes(
    problem: RouteProblem, seed: dict[str, tuple[Stop, ...]],
) -> tuple[dict[str, tuple[Stop, ...]], str]:
    if not problem.clinicians or not problem.visits:
        return seed, "Optimal"

    model = cp_model.CpModel()
    route_models = {key: add_route(model, problem, key, seed[key]) for key in problem.clinicians}
    travel_bound = len(problem.visits) * 1_440
    continuity_value = travel_bound + 1
    released_value = (len(problem.visits) + 1) * continuity_value
    coverage_value = (len(problem.released) + 1) * released_value
    priority_value = (len(problem.visits) + 1) * coverage_value
    objective = []
    scores = {}
    for visit_id, item in problem.visits.items():
        options = [(key, variables[visit_id]) for key, (variables, _) in route_models.items() if visit_id in variables]
        selected = [variables.assigned for _, variables in options]
        model.add(sum(selected) == 1 if visit_id in problem.locked else sum(selected) <= 1)
        for clinician_id, variables in options:
            value = coverage_value
            if item.visit.priority == Priority.HIGH:
                value += priority_value
            if visit_id in problem.released:
                value += released_value
            if clinician_id == item.usual_clinician:
                value += continuity_value
            scores[clinician_id, visit_id] = value
            objective.append(value * variables.assigned - variables.travel)
    model.maximize(sum(objective))

    solver = cp_model.CpSolver()
    solver.parameters.num_search_workers = 1
    solver.parameters.max_time_in_seconds = 1.5
    status = solver.solve(model)
    if status == cp_model.UNKNOWN:
        return seed, "Greedy fallback (search limit)"
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        raise RuntimeError(f"Route model failed: {solver.status_name(status)}")
    seed_score = sum(scores[stop.clinician_id, stop.visit_id] - stop.travel_minutes for route in seed.values() for stop in route)
    if solver.objective_value < seed_score:
        return seed, "Greedy fallback (search limit)"

    routes = {}
    for clinician_id, (_, arcs) in route_models.items():
        next_visit = {source: target for (source, target), edge in arcs.items() if solver.boolean_value(edge)}
        sequence = []
        visit_id = next_visit.get(None)
        while visit_id is not None:
            sequence.append(visit_id)
            visit_id = next_visit[visit_id]
        route = schedule_route(problem, clinician_id, tuple(sequence))
        if route is None:
            raise RuntimeError("The solver returned an invalid route.")
        routes[clinician_id] = route
    return routes, "Optimal" if status == cp_model.OPTIMAL else "Feasible (search limit)"
