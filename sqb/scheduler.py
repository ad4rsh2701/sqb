"""Reservation-based online scheduler.

For each arriving job: generate plans -> price each against the current availability
profiles (earliest common start) -> let the policy choose -> reserve atomically.

Because runtimes are deterministic estimates and quantum jobs cannot be preempted or
migrated, processing jobs in arrival order is exact; no event queue is needed yet.
EXTENSION POINTS: runtime noise / calibration windows (needs an event loop), queue
reordering (Slurm-style priorities), a learned estimator (swap `estimator`).
"""
from __future__ import annotations
import random

from .estimators import AnalyticEstimator
from .models import Job, Option, QPU, Scheduled
from .planner import generate_plans
from .policies import Policy
from .profile import Profile, earliest_common_start


class Scheduler:
    def __init__(self, fleet: list[QPU], policy: Policy, estimator=None,
                 max_qpus: int = 2, seed: int = 0):
        self.fleet_list = list(fleet)
        self.fleet = {q.qpu_id: q for q in fleet}
        self.profiles = {q.qpu_id: Profile(q.capacity) for q in fleet}
        self.policy, self.max_qpus = policy, max_qpus
        self.estimator = estimator or AnalyticEstimator()
        self.rng = random.Random(seed)
        self.scheduled: list[Scheduled] = []
        self.rejected: list[Job] = []

    def _units(self, qid: str, qubits: int) -> int:
        q = self.fleet[qid]
        return q.capacity if q.exclusive else qubits

    def price(self, job: Job) -> list[Option]:
        opts = []
        for plan in generate_plans(job, self.fleet_list, self.max_qpus):
            est = self.estimator.estimate(job, plan, self.fleet)
            req = [(q, self._units(q, a)) for q, a in plan.allocation]
            start = earliest_common_start(req, self.profiles, est.runtime, job.arrival)
            opts.append(Option(plan, job.arrival, start, est.runtime, est.comm, est.fidelity))
        return opts

    def submit(self, job: Job) -> Scheduled | None:
        opts = self.price(job)
        if not opts:
            self.rejected.append(job)
            return None
        singles = [o for o in opts if o.plan.k == 1]
        if singles and not self.policy.split_when_fits:
            opts = singles
        chosen = self.policy.choose(job, opts, self.rng)
        for qid, a in chosen.plan.allocation:
            self.profiles[qid].reserve(chosen.start, chosen.end, self._units(qid, a))
        rec = Scheduled(job, chosen)
        self.scheduled.append(rec)
        return rec

    def run(self, jobs: list[Job]) -> list[Scheduled]:
        for job in sorted(jobs, key=lambda j: j.arrival):
            self.submit(job)
        return self.scheduled
