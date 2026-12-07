"""Synthetic workload with a controllable load level.

load = offered qubit-seconds per second / total fleet qubits. ~0.3 is light, ~0.7 busy,
>=1.0 overloaded (queues keep growing)."""
from __future__ import annotations
import math
import random
import statistics

from .models import Job, QPU

SIZE_MIX = [(0.55, 4, 16), (0.30, 17, 55), (0.12, 56, 127), (0.03, 128, 180)]  # last: must split
QOS_MIX = [(None, 0.4), (30.0, 0.2), (90.0, 0.2), (300.0, 0.2)]                 # max_wait seconds


def generate_jobs(n: int, seed: int, load: float, fleet: list[QPU],
                  overhead_s: float = 3.0) -> list[Job]:
    rng = random.Random(seed)
    raw = []
    for _ in range(n):
        r, acc = rng.random(), 0.0
        for p, lo, hi in SIZE_MIX:
            acc += p
            if r <= acc:
                break
        qubits = rng.randint(lo, hi)
        depth = rng.randint(5, 30)
        shots = int(math.exp(rng.uniform(math.log(1_000), math.log(50_000))))
        n2q = max(1, int(qubits * depth * rng.uniform(0.04, 0.12)))
        maxw = rng.choices([w for w, _ in QOS_MIX], [p for _, p in QOS_MIX])[0]
        raw.append((qubits, depth, shots, n2q, maxw))

    ref_clops = statistics.median(q.clops for q in fleet)
    mean_qs = statistics.mean(q * (overhead_s + s * d / ref_clops) for q, d, s, _, _ in raw)
    rate = load * sum(q.capacity for q in fleet) / mean_qs      # jobs per second
    t, jobs = 0.0, []
    for i, (q, d, s, g, w) in enumerate(raw):
        t += rng.expovariate(rate)
        jobs.append(Job(f"J{i:03d}", t, q, d, s, g, max_wait=w))
    return jobs
