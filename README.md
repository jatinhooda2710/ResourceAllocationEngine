# CareDispatch

CareDispatch compares Greedy and Batch for assigning pending home visits to available clinicians. The React dashboard shows both spatial views, assignment decisions, and metrics for the same synthetic scenario. The experiment archive includes the ML-guided strategy's recorded benchmark and workload sensitivity results.

Each clinician can take one visit per dispatch run. Locations use a synthetic coordinate grid, and estimated travel time assumes straight-line travel at 30 km/h. Each strategy requires the clinician to have the visit's skills, have time to reach it, and finish within both time windows.

## Run locally

Use Python 3.12 and Node.js 22.12 or newer. Run these commands from the project root.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
npm --prefix frontend ci
npm --prefix frontend run build
python -m uvicorn allocation.api:app --host 127.0.0.1 --port 8000
```

Open [the local dashboard](http://127.0.0.1:8000/). FastAPI serves the React build and the JSON API at the same address. Once dependencies are installed, the application runs offline with no API keys or map tiles. For frontend development, start the backend on port 8000 and run `npm --prefix frontend run dev` in a separate terminal.

Choose a scenario to run a fresh comparison. Select a clinician or visit on either map to inspect both decisions. The **Two-visit walkthrough** demonstrates how assigning the only wound-care clinician to the nearer routine visit can leave the wound-care request unfilled. The default specialist scenario illustrates the same kind of competition on a larger queue. These examples are separate from the benchmark totals.

## Verify and reproduce

```sh
python -m unittest discover -s tests -v
python -m allocation.benchmark
python -m allocation.audit
```

The API routes are `GET /api/scenarios`, `GET /api/scenarios/{scenario_id}/comparison`, and `GET /api/archive/ml`. Tests cover eligibility, optimality on small cases, and the comparison and archive API contracts.

## Allocation strategies

- **Greedy** processes high-priority visits first and breaks priority ties by earliest deadline. For each visit it commits the eligible clinician with the shortest estimated travel time.
- **Batch** solves a one-to-one assignment with SciPy and allows visits to remain unassigned. Its objective is to maximize high-priority coverage, then overall coverage, then minimize total travel minutes.
- **ML-guided** uses the same sequential visit order as greedy and scores eligible clinicians with a shallow decision tree. During training, the batch solver measures the remaining coverage after each possible commitment. The tree learns which candidates preserve high-priority and overall coverage, using travel, scheduling slack, and competing demand for each clinician. Travel time breaks score ties.

The tests check timing and skills, compare batch with exhaustive search on small instances, and verify that each strategy returns valid assignments. The handwritten two-visit demo is separate from the benchmark. Greedy covers one visit, while batch and ML both preserve the cross-trained clinician for wound care and cover both visits.

## Initial benchmark

The benchmark trains on 320 synthetic scenarios and evaluates 120 scenarios generated with separate seeds. The evaluation has 30 scenarios each for ordinary demand, scarce skills, tight windows, and overloaded capacity. Runtime includes eligibility checks, allocation, and explanations. ML training runs once before benchmarking. Timings are medians of three runs per scenario, then taken across scenarios on the development machine.

| Strategy | High priority covered | All visits covered | Estimated travel (min) | Median runtime (ms) | Wins / ties / losses vs greedy |
| --- | ---: | ---: | ---: | ---: | ---: |
| Greedy | 416 / 455 | 1,018 / 1,489 | 7,836 | 0.061 | — |
| Batch | 425 / 455 | 1,035 / 1,489 | 6,680 | 0.070 | 108 / 12 / 0 |
| ML-guided | 420 / 455 | 1,025 / 1,489 | 8,733 | 0.348 | 21 / 38 / 61 |

Wins and losses use the batch objective in order. Total travel counts only assigned visits, so interpret travel alongside coverage. The benchmark command also prints results for each scenario profile.

Batch covered 17 more visits than greedy while using 1,156 fewer estimated travel minutes. ML covered seven more visits than greedy, all in the scarce-skills group, and used 897 more travel minutes across the benchmark. When clinician supply was tight, batch and ML covered the same number of visits as greedy, but batch served six more high-priority visits and ML served two more.

These results support greedy and batch as the main dashboard comparison. The ML experiment shows when learning about scarce skills can improve coverage and when it leads to unnecessary travel. The comparison uses synthetic data and scenarios with at most 13 clinicians and 22 visits.

## Sensitivity to the synthetic data

Run `python -m allocation.audit` to evaluate 600 additional scenarios with the same trained model. The original generator samples inputs from fixed ranges with reproducible seeds. Its equal mix of four profiles, uniform geography, and prescribed skill mix are modeling choices. Those choices affect how often clinicians compete for the same visits.

| Workload | Cases | Greedy visits covered | Batch visits covered | ML visits covered | Batch travel saved at equal coverage (min) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original profiles, fresh seeds | 400 | 3,405 | 3,479 | 3,438 | 4,295 across 329 cases |
| Surplus interchangeable clinicians | 100 | 599 | 599 | 599 | 60 across 100 cases |
| Clustered neighborhoods | 100 | 1,047 | 1,092 | 1,043 | 1,076 across 64 cases |

Equal coverage means the strategies served the same number of high-priority visits and the same number of visits overall within a scenario. The batch solver directly optimizes the objective used for the win/tie/loss score, so its result is an upper bound under that objective with the full pending queue available. The audit measures how large the advantage is under different synthetic workloads. Results apply to the static dispatch snapshot. Measuring dispatch with visits arriving over time would require a separate evaluation.
