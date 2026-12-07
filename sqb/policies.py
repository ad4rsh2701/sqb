"""Placement policies. A policy only *chooses* among priced options; it never touches the
simulator, so new schedulers are a ~15-line class.

Baselines (QoS-agnostic):   random, only_wait, only_fidelity
Ravi-style utility:         utility          (normalized weighted sum + hard QoS filter)
Ours (classical-inspired):  slack_fidelity   (the best fidelity within a bounded-slowdown budget)
                            time_to_answer   (experimental: noise costs extra shots)
"""
from __future__ import annotations
import random
from typing import Sequence

from .models import Job, Option


def _qos_filter(job: Job, opts: Sequence[Option]) -> tuple[list[Option], bool]:
    ok = [o for o in opts
          if (job.max_wait is None or o.wait <= job.max_wait)
          and (job.min_fidelity is None or o.fidelity >= job.min_fidelity)]
    return (ok, True) if ok else (list(opts), False)


def _min_wait(opts: Sequence[Option]) -> Option:
    return min(opts, key=lambda o: (o.wait, o.runtime))


class Policy:
    name = "base"

    def __init__(self, split: bool = False):
        # May a job that already fits on one QPU still be split? Default no: in our
        # experiments optional splits hurt under load (a split job holds 2+ machines at once).
        self.split_when_fits = split

    def choose(self, job: Job, opts: Sequence[Option], rng: random.Random) -> Option:
        raise NotImplementedError


class Random(Policy):
    name = "random"

    def choose(self, job, opts, rng):
        return rng.choice(list(opts))


class OnlyWait(Policy):
    """Ravi's Only-WT / classical 'earliest start' (join-the-shortest-queue analogue)."""
    name = "only_wait"

    def choose(self, job, opts, rng):
        return _min_wait(opts)


class OnlyFidelity(Policy):
    name = "only_fidelity"

    def choose(self, job, opts, rng):
        return max(opts, key=lambda o: (o.fidelity, -o.wait))


class Utility(Policy):
    """Ravi-style utility: weighted sum of normalised fidelity and turnaround."""
    name = "utility"

    def __init__(self, w_fid: float = 1.0, w_time: float = 1.0, split: bool = False):
        super().__init__(split)
        self.w_fid, self.w_time = w_fid, w_time

    @staticmethod
    def _norm(vals):
        lo, hi = min(vals), max(vals)
        return [0.0 if hi == lo else (v - lo) / (hi - lo) for v in vals]

    def choose(self, job, opts, rng):
        cand, ok = _qos_filter(job, opts)
        if not ok:
            return _min_wait(opts)       # Ravi's tight-QoS behaviour: degrade to wait-only
        f = self._norm([o.fidelity for o in cand])
        t = self._norm([o.turnaround for o in cand])
        best = max(range(len(cand)), key=lambda i: self.w_fid * f[i] - self.w_time * t[i])
        return cand[best]


class SlackFidelity(Policy):
    """Bounded slowdown: take the highest-fidelity option whose turnaround is within
    `alpha` x the best achievable turnaround. Low load -> lots of slack -> chase fidelity;
    high load -> the budget is eaten by queueing -> behaves like earliest-start."""
    name = "slack_fidelity"

    def __init__(self, alpha: float = 1.5, split: bool = False):
        super().__init__(split)
        self.alpha = alpha

    def choose(self, job, opts, rng):
        cand, ok = _qos_filter(job, opts)
        if not ok:
            return _min_wait(opts)
        budget = self.alpha * min(o.turnaround for o in cand)
        within = [o for o in cand if o.turnaround <= budget]
        return max(within, key=lambda o: (o.fidelity, -o.turnaround))


class TimeToAnswer(Policy):
    """Experimental. Noise weakens the signal, so ~1/F^2 more shots are needed for the same
    confidence. Minimise wait + runtime / F^2. (Hypothesis to validate, not a fact.)"""
    name = "time_to_answer"

    def choose(self, job, opts, rng):
        cand, ok = _qos_filter(job, opts)
        if not ok:
            return _min_wait(opts)
        return min(cand, key=lambda o: o.wait + o.runtime / max(o.fidelity, 1e-6) ** 2)


_REGISTRY = {c.name: c for c in (Random, OnlyWait, OnlyFidelity, Utility, SlackFidelity, TimeToAnswer)}
POLICY_NAMES = list(_REGISTRY) + ["slack_fidelity+split"]   # "+split" = allow optional splitting


def make_policy(name: str, **kwargs) -> Policy:
    if name.endswith("+split"):
        return _REGISTRY[name[:-6]](split=True, **kwargs)
    return _REGISTRY[name](**kwargs)
