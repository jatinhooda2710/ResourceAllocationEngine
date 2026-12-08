from dataclasses import replace

from .domain import Clinician, Location, Priority, Visit, Window
from .scenarios import INJECTIONS, ROUTINE, WOUND_CARE
from .shift import Booking, HomeVisit, ShiftClinician, ShiftScenario


def visit(visit_id, name, x, y, opens, closes, duration, skills, usual, priority=Priority.ROUTINE) -> HomeVisit:
    return HomeVisit(Visit(visit_id, Location(x, y), Window(opens, closes), duration, skills, priority), name, usual)


def sample_shifts() -> tuple[ShiftScenario, ...]:
    main = ShiftScenario(
        id="specialist-callout",
        title="Specialist callout",
        description="One of two wound-care clinicians calls out. The remaining teams share a tight midday queue.",
        checkpoint=660,
        clinicians=(
            ShiftClinician(Clinician("avery", Location(1, 5), Window(480, 960), ROUTINE | INJECTIONS), "Avery", Window(720, 750)),
            ShiftClinician(Clinician("mina", Location(5, 6), Window(480, 960), ROUTINE | WOUND_CARE), "Mina", Window(740, 770)),
            ShiftClinician(Clinician("priya", Location(10, 6), Window(480, 930), ROUTINE | WOUND_CARE), "Priya", Window(745, 775)),
            ShiftClinician(Clinician("eli", Location(5, 1), Window(480, 930), ROUTINE | INJECTIONS), "Eli", Window(710, 740)),
        ),
        visits=(
            visit("birch", "Birch Walk", 2, 5, 510, 565, 30, ROUTINE, "avery"),
            visit("willow", "Willow Court", 6, 7, 540, 595, 30, WOUND_CARE, "mina"),
            visit("acacia", "Acacia Lane", 10, 7, 550, 630, 30, WOUND_CARE, "priya"),
            visit("fern", "Fern Terrace", 5, 2, 570, 635, 25, INJECTIONS, "eli"),
            visit("cedar", "Cedar Close", 5, 7, 680, 735, 25, WOUND_CARE, "mina", Priority.HIGH),
            visit("maple", "Maple Row", 10, 6, 780, 835, 30, WOUND_CARE, "priya", Priority.HIGH),
            visit("linden", "Linden Square", 2, 5, 765, 825, 25, INJECTIONS, "avery"),
            visit("ash", "Ash Drive", 9, 7, 665, 720, 35, WOUND_CARE, "priya", Priority.HIGH),
            visit("hazel", "Hazel Court", 8, 9, 700, 745, 30, WOUND_CARE, "mina", Priority.HIGH),
            visit("elm", "Elm Park", 4, 8, 787, 875, 30, WOUND_CARE, "mina"),
            visit("rose", "Rose Alley", 3, 4, 665, 725, 25, ROUTINE, "avery"),
            visit("juniper", "Juniper Lane", 6, 3, 740, 805, 25, INJECTIONS, "eli"),
            visit("spruce", "Spruce Street", 8, 3, 800, 870, 30, ROUTINE, "eli"),
            visit("poplar", "Poplar Grove", 11, 7, 800, 870, 25, ROUTINE, "priya"),
            visit("olive", "Olive Gardens", 2, 7, 830, 920, 30, ROUTINE, "avery"),
            visit("pear", "Pear Court", 5, 4, 870, 925, 30, INJECTIONS, "eli"),
        ),
        completed=(Booking("birch", "avery", 510), Booking("willow", "mina", 540), Booking("acacia", "priya", 550), Booking("fern", "eli", 570)),
        confirmed=(Booking("cedar", "mina", 690), Booking("maple", "priya", 780), Booking("linden", "avery", 770)),
        callout_clinician="mina",
    )
    float_clinician = ShiftClinician(Clinician("sam", Location(8, 8), Window(660, 900), ROUTINE | WOUND_CARE), "Sam", Window(755, 785))
    reserve = replace(
        main,
        id="float-coverage",
        title="Callout with a float clinician",
        description="The same visits and callout, with a cross-trained clinician coming on shift at 11:00.",
        clinicians=(*main.clinicians, float_clinician),
    )
    return main, reserve
