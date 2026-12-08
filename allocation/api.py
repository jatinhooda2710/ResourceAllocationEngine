import json
from dataclasses import dataclass
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .domain import Scenario
from .engine import AllocationResult, Strategy, allocate
from .scenarios import generate_scenario, scarce_skill_demo
from .shift import PlanChanges, ShiftPlan, ShiftScenario, compare_plans, plan_shift
from .shift_scenarios import sample_shifts


@dataclass(frozen=True)
class ScenarioSummary:
    id: str
    title: str
    description: str


@dataclass(frozen=True)
class ComparisonResponse:
    summary: ScenarioSummary
    scenario: Scenario
    results: tuple[AllocationResult, AllocationResult]


@dataclass(frozen=True)
class ShiftComparison:
    strategy: str
    normal: ShiftPlan
    callout: ShiftPlan
    changes: PlanChanges


@dataclass(frozen=True)
class ShiftResponse:
    scenario: ShiftScenario
    results: tuple[ShiftComparison, ShiftComparison]


SCENARIOS = {
    "scarce-skills": (
        ScenarioSummary("scarce-skills", "Scarce specialist skills", "Wound-care visits share a single qualified clinician."),
        generate_scenario("scarce-skills", 65),
    ),
    "ordinary": (
        ScenarioSummary("ordinary", "Typical morning", "A mix of routine visits and specialist care across the service area."),
        generate_scenario("ordinary", 42),
    ),
    "tight-windows": (
        ScenarioSummary("tight-windows", "Tight appointment windows", "Travel and visit duration leave little room before appointments close."),
        generate_scenario("tight-windows", 42),
    ),
    "overloaded": (
        ScenarioSummary("overloaded", "High demand", "The pending visit queue exceeds the number of available clinicians."),
        generate_scenario("overloaded", 43),
    ),
    "two-visit-demo": (
        ScenarioSummary("two-visit-demo", "Two-visit walkthrough", "Two nurses can make the routine visit. Only one can provide wound care."),
        scarce_skill_demo(),
    ),
}
SHIFTS = {shift.id: shift for shift in sample_shifts()}

APP_DIR = Path(__file__).resolve().parent
WEB_BUILD = APP_DIR.parent / "frontend" / "dist"
ARCHIVED_RESULT = json.loads((APP_DIR / "archived_ml.json").read_text(encoding="utf-8"))

app = FastAPI(title="Care Dispatch", redoc_url=None, docs_url=None)


@app.get("/api/scenarios")
def list_scenarios() -> list[ScenarioSummary]:
    return [summary for summary, _ in SCENARIOS.values()]


@app.get("/api/scenarios/{scenario_id}/comparison")
def compare_scenario(scenario_id: str) -> ComparisonResponse:
    if scenario_id not in SCENARIOS:
        raise HTTPException(404, "Unknown dispatch scenario.")
    summary, scenario = SCENARIOS[scenario_id]
    return ComparisonResponse(
        summary,
        scenario,
        (allocate(scenario, Strategy.GREEDY), allocate(scenario, Strategy.BATCH)),
    )


@app.get("/api/archive/ml")
def get_ml_archive() -> dict:
    return ARCHIVED_RESULT


@app.get("/api/shifts")
def list_shifts() -> list[ScenarioSummary]:
    return [ScenarioSummary(shift.id, shift.title, shift.description) for shift in SHIFTS.values()]


def run_shift_comparison(shift: ShiftScenario, strategy: str) -> ShiftComparison:
    normal = plan_shift(shift, strategy)
    callout = plan_shift(shift, strategy, shift.callout_clinician)
    return ShiftComparison(strategy, normal, callout, compare_plans(normal, callout, shift.callout_clinician))


@app.get("/api/shifts/{shift_id}/comparison")
def compare_shift(shift_id: str) -> ShiftResponse:
    if shift_id not in SHIFTS:
        raise HTTPException(404, "Unknown shift scenario.")
    shift = SHIFTS[shift_id]
    return ShiftResponse(shift, (run_shift_comparison(shift, "greedy"), run_shift_comparison(shift, "batch")))


app.mount("/assets", StaticFiles(directory=WEB_BUILD / "assets", check_dir=False), name="assets")


@app.get("/", include_in_schema=False)
def dashboard() -> FileResponse:
    index = WEB_BUILD / "index.html"
    if not index.is_file():
        raise HTTPException(503, "Build the frontend with npm run build in the frontend directory.")
    return FileResponse(index)
