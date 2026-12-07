"""Turn a list of scheduling decisions into comparable numbers."""
from __future__ import annotations
import statistics

from .models import QPU, Scheduled


def _p95(xs):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(0.95 * len(xs)))] if xs else 0.0


def summarize(sched: list[Scheduled], fleet: list[QPU]) -> dict:
    if not sched:
        return {}
    waits = [s.option.wait for s in sched]
    t0 = min(s.job.arrival for s in sched)
    makespan = max(s.option.end for s in sched) - t0
    busy = {q.qpu_id: 0.0 for q in fleet}
    for s in sched:
        for qid, a in s.option.plan.allocation:
            busy[qid] += a * s.option.runtime
    util = statistics.mean(busy[q.qpu_id] / (q.capacity * makespan) for q in fleet)
    qos = [s for s in sched if s.job.max_wait is not None]
    fid = [s.option.fidelity for s in sched]
    tta = [s.option.turnaround + s.option.runtime * (1 / max(s.option.fidelity, 1e-6) ** 2 - 1)
           for s in sched]
    biggest = max(q.capacity for q in fleet)
    return {
        "jobs": len(sched),
        "mean_wait_s": statistics.mean(waits),
        "p95_wait_s": _p95(waits),
        "mean_turnaround_s": statistics.mean(s.option.turnaround for s in sched),
        "makespan_s": makespan,
        "mean_fidelity": statistics.mean(fid),
        "median_time_to_answer_s": statistics.median(tta),
        "pct_split": 100 * sum(s.option.plan.k > 1 for s in sched) / len(sched),
        "pct_split_optional": 100 * sum(s.option.plan.k > 1 and s.job.qubits <= biggest
                                        for s in sched) / len(sched),
        "comm_total_s": sum(s.option.comm for s in sched),
        "utilization": util,
        "qos_met_pct": 100 * sum(s.option.wait <= s.job.max_wait for s in qos) / len(qos) if qos else float("nan"),
    }
