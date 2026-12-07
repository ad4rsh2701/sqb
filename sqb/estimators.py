"""Runtime / fidelity / communication estimates for a plan.

This is the swap-in point: anything with `estimate(job, plan, fleet) -> Estimate` works,
so an empirical or ML predictor (as in Ravi et al.) can replace the analytic one later.

Modelling choices (all simplifications, documented rather than hidden):
* Fidelity ~ probability nothing went wrong. Independent error sources MULTIPLY.
  Luo et al. average per-device fidelities across a split job; we multiply them, because
  errors on different devices compound.
* A split job divides qubits and gates in proportion to the qubits each QPU holds,
  keeps the same depth and full shots on every QPU, and pays `beta` per extra link.
* Runtime of a split job = slowest QPU + classical communication delay.
"""
from __future__ import annotations
from dataclasses import dataclass
from typing import Protocol

from .models import Job, Plan, QPU


@dataclass(frozen=True)
class Estimate:
    runtime: float
    comm: float
    fidelity: float


class Estimator(Protocol):
    def estimate(self, job: Job, plan: Plan, fleet: dict[str, QPU]) -> Estimate: ...


@dataclass
class AnalyticEstimator:
    beta: float = 0.95             # fidelity multiplier per inter-QPU link (Luo et al.)
    comm_per_qubit: float = 0.02   # seconds per qubit per link (Luo et al.)
    overhead_s: float = 3.0        # fixed per-job setup/load time on a QPU

    def estimate(self, job: Job, plan: Plan, fleet: dict[str, QPU]) -> Estimate:
        t_dev, fid = [], 1.0
        for qid, a in plan.allocation:
            q = fleet[qid]
            share = a / job.qubits
            t_dev.append(self.overhead_s + job.shots * job.depth / q.clops)
            fid *= ((1 - q.e1q) ** (job.n1q * share)
                    * (1 - q.e2q) ** (job.n2q * share)
                    * (1 - q.ero) ** a)
        comm = self.comm_per_qubit * job.qubits * (plan.k - 1)
        return Estimate(runtime=max(t_dev) + comm, comm=comm,
                        fidelity=fid * self.beta ** (plan.k - 1))
