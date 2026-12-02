# Production Control Tower

## Project roadmap — concept to sale

![Production-Control-Tower roadmap with navy current-position line](docs/project-roadmap.svg)

## Manufacturing planning workspace · v2.0

An executable Streamlit demonstration for capacity-constrained manufacturing planning: linked operations, work-center assignment, material readiness, disruption simulation, OEE and persistent scenario review. Built by Enzo. All included operational data are synthetic.

The model contains 12 actuator batches with machining, assembly and inspection steps, 36 operations and four work centers. The existing project CRUD workspace is retained under **Project register**; it remains separate from the manufacturing model.

![Actual running control room with synthetic data](assets/control-room-v2.jpg)

![Actual disruption scenario workspace with synthetic data](assets/scenario-laboratory-v2.jpg)

## Business case

A planner needs to know which deliveries will slip when capacity, material availability or maintenance windows change. Rather than displaying disconnected alerts, this workspace recomputes a feasible resource schedule, exposes delivery exceptions, compares alternatives and stores the reviewed input snapshot.

```mermaid
flowchart LR
    A[Orders and resources] --> B[Validate constraints]
    B --> C[Schedule and simulate]
    C --> D[Compare impact]
    D --> E[Human review]
```

## Implemented workspaces

| Workspace | Working behavior |
|---|---|
| Control room | Schedule timeline, final-delivery exceptions, capacity-load ratios and deterministic decision brief |
| Schedule & work orders | Editable session input snapshot, dependency/skill validation, computed operation schedule and CSV export |
| Scenario laboratory | Machine outage windows, three dispatch rules, processing-demand multiplier, baseline deltas and persistent scenario submission |
| Equipment & OEE | Validated availability, performance, quality and overall equipment effectiveness from editable shift observations |
| Review & audit | SQLite scenario snapshots, pending-to-accepted/rejected transition, recorded rationale, event history and JSON export |
| Project register | Original project creation, editing, deletion and workforce demonstration |

## Scheduling method

The scheduler uses a deterministic greedy dispatch heuristic, **not an optimal solver**. It selects eligible operations using due date, priority or shortest processing time, then assigns the compatible work center with the earliest feasible finish. Operations are nonpreemptive; predecessors and material release times constrain the earliest start. A machine outage occupies a blocked interval. Dedicated crews are assumed for each work center; there is no shared-labor allocation.

Duration = setup hours + base run hours × scenario demand multiplier ÷ work-center speed. Processing cost = scheduled duration × center hourly rate. This estimate excludes material, freight, outage and penalty costs. Scenario demand scales processing time only, not setup time or commercial values.

Final-batch delivery KPIs use inspection operations, falling back to all operations if no inspections exist. A 40-hour horizon flags overflow; operations may finish beyond it. Constraint load = total queued processing hours / net available hours in the horizon. This is a capacity-pressure measure, not observed utilization.

The plotted dates are illustrative labels on a continuous elapsed-hour timeline. Shifts, weekends and labor calendars are not modeled. Commercial values are synthetic input context, not realized revenue.

## Run on Windows

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Run checks with `python -m pytest -q tests` and `python tools/verify_repository.py --visibility public`.

## Storage and governance

- Work-order/resource edits last in the current session. Export the computed schedule as CSV.
- Saved scenarios contain the complete input snapshot, scenario parameters and output schedule in local `production_reviews.db`.
- Review statuses are pending, accepted for planning, or rejected. Each transition adds an application event.
- Names are user-entered and **not authenticated**. Local acceptance does not authorize production execution.
- SQLite files are local, single-user demonstration storage. Event history is append-only through the application, not tamper-proof.
- No ERP writeback, live sensor feed, notification delivery or external purchasing/dispatch is connected.
- The decision brief is deterministic. No generative AI or predictive failure model is connected.

## Design references

IBM's public [Decision Optimization](https://www.ibm.com/products/decision-optimization) and [Maximo](https://www.ibm.com/products/maximo) descriptions inspired connected scheduling, scenario comparison and maintenance-impact workflows. This is an independent implementation; it does not use IBM software, branding or proprietary code and does not claim functional equivalence.

## Future integration boundaries

Authenticated roles and separation of duties; ERP/MES adapters; shift and shared-labor calendars; material/BOM availability; sequence-dependent setup; uncertainty modeling; production-grade storage and security. These capabilities are not implemented by this release.

## Validation

See [VERIFICATION.md](VERIFICATION.md). Public showcase code and screenshots do not certify private implementation or production readiness. No measured customer outcomes are claimed.
