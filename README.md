# sqb: scheduler for quantum backends

Question: given a quantum job and a fleet of different QPUs, where should it run (one QPU or
split across several) to balance **queue wait**, **fidelity** (result quality) and **cost**?

```
pip install -e ".[dev]"
python -m sqb.cli demo            # compare all policies at low/medium/high load -> results/
python -m sqb.cli run --policy slack_fidelity --load medium
pytest
```

## Architecture

```
workload.py ──► Job ──► scheduler.py ──► Scheduled records ──► metrics.py ──► experiment.py ──► plots.py / cli.py
                          │   ▲
          planner.py ─────┘   │ chooses among priced Options
   (candidate Plans)          │
          estimators.py ──► runtime, fidelity, comm      policies.py (pluggable decision rule)
          profile.py    ──► earliest start (availability profile, gang co-allocation)
          fleet.py / models.py: QPU and Job descriptions
```

| Module | Classical analogue | Swap/extend by |
|---|---|---|
| `profile.py` | Backfilling resource profile; gang scheduling (co-allocation) | per-QPU calibration windows |
| `planner.py` | Moldable-job allocation candidates | smarter split rules, topology-aware |
| `estimators.py` | Paragon/Quasar performance predictors | any object with `estimate(job, plan, fleet)` (e.g. a fitted model) |
| `policies.py` | Policy layer (Slurm priority/QoS, bounded slowdown, utility functions) | subclass `Policy`, implement `choose()` |
| `scheduler.py` | Reservation-based online scheduler | queue reordering, runtime noise (needs an event loop) |

Why no event queue: runtimes are deterministic estimates and quantum jobs cannot be
preempted or migrated, so handling jobs in arrival order with reservations is exact.

## Policies
`random`, `only_wait`, `only_fidelity` (baselines; the last two are Ravi et al.'s Only-WT / Only-Fid),
`utility` (Ravi-style weighted sum), `slack_fidelity` (best fidelity within a bounded-slowdown budget),
`time_to_answer` (experimental), `slack_fidelity+split` (allow splitting jobs that fit on one QPU).

## Honest limitations
- Synthetic fleet and workload; estimators are simple analytic models, not validated predictors.
- Fidelity of a split job is the product of per-QPU fidelities times `beta` per link
  (Luo et al. average them, which we think understates compounding noise).
- Split jobs divide qubits/gates by share, keep full depth and shots on every QPU, and pay
  comm time `0.02 s x qubits x links`. Under this model splitting never reduces runtime.
- Capacity is shared at qubit level (as in Luo et al.); real devices mostly run one job at a time
  (`default_fleet(exclusive=True)`). Crosstalk between co-running jobs is ignored.
- No calibration drift or queue reordering yet; jobs are placed in arrival order.
- Partition allocation is capacity-based, not topology-aware.
