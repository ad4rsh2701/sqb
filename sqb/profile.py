"""Availability profile: free capacity of one QPU over time.

Same idea as the resource profile in backfilling batch schedulers. A job can slide into
any gap in the future schedule, so we ask "earliest time T >= t0 where `units` stay free
for `duration`?" rather than only looking at the end of a queue.
"""
from __future__ import annotations
from bisect import bisect_right

INF = float("inf")


class Profile:
    def __init__(self, capacity: int):
        self.capacity = capacity
        self.reservations: list[tuple[float, float, int]] = []  # (start, end, units)
        self._steps: tuple[list[float], list[int]] | None = None

    def _build(self):
        if self._steps is None:
            delta: dict[float, int] = {}
            for s, e, u in self.reservations:
                delta[s] = delta.get(s, 0) + u
                delta[e] = delta.get(e, 0) - u
            times = sorted(delta)
            used, cur = [], 0
            for t in times:
                cur += delta[t]
                used.append(cur)          # usage during [t, next breakpoint)
            self._steps = (times, used)
        return self._steps

    def earliest_start(self, units: int, duration: float, not_before: float) -> float:
        if units > self.capacity:
            return INF
        times, used = self._build()
        limit, n, s = self.capacity - units, len(times), not_before
        while True:
            end = s + duration
            k = bisect_right(times, s) - 1          # segment containing s (-1 = before any)
            blocker = None
            while True:
                if (used[k] if k >= 0 else 0) > limit:
                    blocker = k
                    break
                nxt = times[k + 1] if k + 1 < n else INF
                if nxt >= end:
                    break
                k += 1
            if blocker is None:
                return s
            s = times[blocker + 1]                   # jump past the blocking segment

    def reserve(self, start: float, end: float, units: int) -> None:
        self.reservations.append((start, end, units))
        self._steps = None

    def peak_usage(self) -> int:
        times, used = self._build()
        return max(used, default=0)


def earliest_common_start(requests, profiles, duration: float, not_before: float) -> float:
    """Co-allocation (gang scheduling): earliest time ALL requested pieces fit together.

    requests: iterable of (qpu_id, units). Reserved as one atomic decision by the caller,
    so there is no hold-and-wait and no deadlock.
    """
    s = not_before
    while True:
        s2 = max(profiles[q].earliest_start(u, duration, s) for q, u in requests)
        if s2 == s:
            return s
        s = s2
