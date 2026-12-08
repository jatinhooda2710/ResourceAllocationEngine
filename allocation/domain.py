from dataclasses import dataclass
from enum import IntEnum
from math import ceil, hypot, isfinite


class Priority(IntEnum):
    ROUTINE = 0
    HIGH = 1


@dataclass(frozen=True)
class Location:
    x_km: float
    y_km: float

    def __post_init__(self) -> None:
        if not (isfinite(self.x_km) and isfinite(self.y_km)):
            raise ValueError("Location coordinates must be finite.")


@dataclass(frozen=True)
class Window:
    start: int
    end: int

    def __post_init__(self) -> None:
        if not 0 <= self.start < self.end <= 24 * 60:
            raise ValueError("Windows must have positive length within one day.")


@dataclass(frozen=True)
class Clinician:
    id: str
    location: Location
    availability: Window
    skills: frozenset[str]


@dataclass(frozen=True)
class Visit:
    id: str
    location: Location
    window: Window
    duration: int
    skills: frozenset[str]
    priority: Priority = Priority.ROUTINE

    def __post_init__(self) -> None:
        if not 0 < self.duration <= 24 * 60:
            raise ValueError("Visit duration must be positive and fit within one day.")


@dataclass(frozen=True)
class Scenario:
    id: str
    dispatch_at: int
    clinicians: tuple[Clinician, ...]
    visits: tuple[Visit, ...]

    def __post_init__(self) -> None:
        if not 0 <= self.dispatch_at < 24 * 60:
            raise ValueError("Dispatch time must be within the same day as the visits.")
        if len({clinician.id for clinician in self.clinicians}) != len(self.clinicians):
            raise ValueError("Clinician IDs must be unique.")
        if len({visit.id for visit in self.visits}) != len(self.visits):
            raise ValueError("Visit IDs must be unique.")


@dataclass(frozen=True)
class Candidate:
    clinician_id: str
    visit_id: str
    travel_minutes: int
    start: int
    finish: int
    slack_minutes: int


def travel_estimate(origin: Location, destination: Location) -> float:
    """Estimated minutes at 30 km/h on the synthetic coordinate grid."""
    return 2 * hypot(origin.x_km - destination.x_km, origin.y_km - destination.y_km)


def schedule(scenario: Scenario, clinician: Clinician, visit: Visit) -> Candidate | None:
    if not visit.skills <= clinician.skills:
        return None

    depart = max(scenario.dispatch_at, clinician.availability.start)
    finish_by = min(visit.window.end, clinician.availability.end)
    travel = travel_estimate(clinician.location, visit.location)
    if travel > finish_by - depart - visit.duration:
        return None

    travel_minutes = ceil(travel)
    start = max(depart + travel_minutes, visit.window.start)
    finish = start + visit.duration
    if finish > finish_by:
        return None

    return Candidate(clinician.id, visit.id, travel_minutes, start, finish, finish_by - finish)


def eligible_candidates(scenario: Scenario) -> dict[str, dict[str, Candidate]]:
    return {
        visit.id: {
            clinician.id: candidate
            for clinician in scenario.clinicians
            if (candidate := schedule(scenario, clinician, visit)) is not None
        }
        for visit in scenario.visits
    }


def visit_order(scenario: Scenario) -> list[Visit]:
    return sorted(scenario.visits, key=lambda visit: (-visit.priority, visit.window.end, visit.id))


def travel_order(candidate: Candidate) -> tuple[int, str]:
    return candidate.travel_minutes, candidate.clinician_id


def available_options(
    visit: Visit, available: set[str], eligible: dict[str, dict[str, Candidate]]
) -> list[Candidate]:
    return [pair for clinician_id, pair in eligible[visit.id].items() if clinician_id in available]
