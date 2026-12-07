"""Candidate generation: every sensible way to place one job (single QPU or a split)."""
from __future__ import annotations
from itertools import combinations

from .models import Job, Plan, QPU


def _proportional(qubits: int, combo: tuple[QPU, ...]) -> list[int]:
    total = sum(q.capacity for q in combo)
    alloc = [qubits * q.capacity // total for q in combo]
    left = qubits - sum(alloc)
    order = sorted(range(len(combo)), key=lambda i: -combo[i].capacity)
    while left > 0:
        for i in order:
            if left > 0 and alloc[i] < combo[i].capacity:
                alloc[i] += 1
                left -= 1
    return alloc


def _best_first(qubits: int, combo: tuple[QPU, ...]) -> list[int]:
    """Fill the lowest two-qubit-error QPU first, then the next, ..."""
    alloc = [0] * len(combo)
    left = qubits
    for i in sorted(range(len(combo)), key=lambda i: combo[i].e2q):
        alloc[i] = min(combo[i].capacity, left)
        left -= alloc[i]
    return alloc


def generate_plans(job: Job, fleet: list[QPU], max_qpus: int = 2) -> list[Plan]:
    plans: list[Plan] = [Plan(((q.qpu_id, job.qubits),)) for q in fleet if q.capacity >= job.qubits]
    seen: set[tuple] = set()
    for k in range(2, max_qpus + 1):
        for combo in combinations(fleet, k):
            if sum(q.capacity for q in combo) < job.qubits:
                continue
            for rule in (_proportional, _best_first):
                alloc = rule(job.qubits, combo)
                pairs = tuple(sorted((q.qpu_id, a) for q, a in zip(combo, alloc) if a > 0))
                if len(pairs) >= 2 and pairs not in seen:   # drop degenerate "split" onto 1 QPU
                    seen.add(pairs)
                    plans.append(Plan(pairs))
    return plans
