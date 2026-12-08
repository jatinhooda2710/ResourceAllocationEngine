from collections.abc import Iterator
from random import Random

from .domain import Clinician, Location, Priority, Scenario, Visit, Window


ROUTINE = frozenset({"routine"})
WOUND_CARE = frozenset({"wound_care"})
INJECTIONS = frozenset({"injections"})
PROFILES = ("ordinary", "scarce-skills", "tight-windows", "overloaded")


def scarce_skill_demo() -> Scenario:
    return Scenario(
        "two-visit-demo",
        480,
        (
            Clinician("cross-trained", Location(1, 0), Window(480, 660), ROUTINE | WOUND_CARE),
            Clinician("generalist", Location(4, 0), Window(480, 660), ROUTINE),
        ),
        (
            Visit("routine", Location(0, 0), Window(480, 540), 20, ROUTINE),
            Visit("wound-care", Location(2, 0), Window(500, 570), 30, WOUND_CARE),
        ),
    )


def generate_scenario(profile: str, seed: int) -> Scenario:
    if profile not in PROFILES:
        raise ValueError(f"Unknown scenario profile {profile!r}.")

    rng = Random(f"{profile}-{seed}")
    clinicians = []
    visits = []
    clinician_count = rng.randint(6, 9) if profile == "overloaded" else rng.randint(9, 13)
    visit_count = rng.randint(16, 22) if profile == "overloaded" else rng.randint(8, 13)
    wound_clinicians = 1 if profile == "scarce-skills" else clinician_count // 2
    specialties = [ROUTINE | WOUND_CARE] * wound_clinicians + [ROUTINE] * (clinician_count - wound_clinicians)
    rng.shuffle(specialties)

    for index, skills in enumerate(specialties):
        if index % 3 != 0:
            skills = skills | INJECTIONS
        clinicians.append(Clinician(
            f"clinician-{index:02d}", Location(rng.uniform(0, 12), rng.uniform(0, 12)),
            Window(480 + rng.randrange(0, 31, 5), 660 + rng.randrange(0, 61, 5)), skills,
        ))

    for index in range(visit_count):
        start = rng.randrange(480, 601, 5)
        window_length = rng.randrange(35, 66, 5) if profile == "tight-windows" else rng.randrange(60, 121, 5)
        skills = rng.choices((ROUTINE, WOUND_CARE, INJECTIONS), weights=(6, 2, 2))[0]
        visits.append(Visit(
            f"visit-{index:02d}", Location(rng.uniform(0, 12), rng.uniform(0, 12)),
            Window(start, start + window_length), rng.randrange(20, 51, 5), skills,
            Priority.HIGH if rng.random() < 0.3 else Priority.ROUTINE,
        ))
    return Scenario(f"{profile}-{seed}", 480, tuple(clinicians), tuple(visits))


def training_scenarios() -> Iterator[Scenario]:
    for seed in range(1, 81):
        for profile in PROFILES:
            yield generate_scenario(profile, seed)


def held_out_scenarios(profile: str) -> Iterator[Scenario]:
    for seed in range(20_001, 20_031):
        yield generate_scenario(profile, seed)
