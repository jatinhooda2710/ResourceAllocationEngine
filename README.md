# CareDispatch

CareDispatch compares Greedy and Batch for scheduling full-shift home healthcare routes under normal staffing and after a clinician calls out. The React dashboard shows both sets of metrics, the sequence of visits on each clinician's route, and the appointments that changed. The experiment archive preserves the original single-visit comparison and recorded ML results.

Locations use a synthetic coordinate grid, and estimated travel time assumes straight-line travel at 30 km/h rounded up to whole minutes. Both planners check clinician skills, time to reach each visit, and completion within the visit and shift windows.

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

Choose a shift scenario to run the paired comparison. Switch between **Normal staffing** and **After callout** to inspect the route maps, select a visit to see its timing or unassigned reason, and expand any clinician's schedule. The **Experiment archive** links to the original single-visit dashboard and its two-visit walkthrough.

## Full-shift comparison

Both staffing runs use the same 11:00 checkpoint and completed morning visits. A remaining clinician starts from their last completed visit or their original location if they have no completed visits. Confirmed visits keep their original clinician and start time whenever that clinician is available. In the callout run, the absent clinician's future confirmed visits return to the queue. Protected break intervals block both travel and visits. Routes end at the final home visit. The demo models a single event at the checkpoint with all remaining requests already known.

- **Greedy insertion** processes visits by priority, whether a confirmation was released by the callout, and earliest deadline. It tries every feasible insertion, preferring the usual clinician and then the smallest extra travel time.
- **Batch** uses local OR-Tools CP-SAT to choose clinician assignments and stop order jointly. It maximizes high-priority coverage, total coverage, recovery of released confirmations, and continuity of care in that order, then minimizes travel. It reports whether optimality was proven within its 1.5-second search budget and can use the feasible Greedy plan if search runs out of time.

| Scenario | Strategy | Visits covered, normal → callout | High-priority coverage, normal → callout | Travel, normal → callout | Appointments moved after callout |
| --- | --- | ---: | ---: | ---: | ---: |
| Specialist callout | Greedy | 16 → 14 | 4 → 3 | 56 → 57 min | 1 |
| Specialist callout | Batch | 16 → 15 | 4 → 3 | 56 → 84 min | 4 |
| Callout with a float clinician | Greedy | 16 → 16 | 4 → 4 | 48 → 65 min | 3 |
| Callout with a float clinician | Batch | 16 → 16 | 4 → 4 | 48 → 61 min | 3 |

In the specialist callout, Batch recovers one more visit than Greedy at the cost of 27 more estimated travel minutes and three more appointments moved. With the cross-trained float clinician, both plans maintain full coverage. Batch then saves four minutes of travel. These are two illustrative synthetic shifts. A moved appointment is one served in both staffing runs whose clinician or start time changed. Coverage and travel include the shared morning history.

## Verify and reproduce

```sh
python -m unittest discover -s tests -v
python -m allocation.benchmark
python -m allocation.audit
```

The dashboard uses `GET /api/shifts` and `GET /api/shifts/{shift_id}/comparison` for the paired results. The original scenario and archive endpoints remain available. Tests cover eligibility, optimality on small cases, confirmed visits, protected breaks, and the comparison and archive API contracts. The benchmark and audit commands reproduce the archived single-visit experiments.

## Original single-visit allocation strategies

The original experiment assigns each clinician at most one visit per dispatch run.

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
