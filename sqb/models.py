"""Plain data types. No behaviour lives here, so every other module can share them."""
from __future__ import annotations
from dataclasses import dataclass


@dataclass(frozen=True)
class Job:
    """A quantum job described only by the numbers a scheduler needs (no real circuit)."""
    job_id: str
    arrival: float          # seconds
    qubits: int             # how many qubits the circuit needs (fixed by the problem)
    depth: int              # circuit layers: how long the program is
    shots: int              # repetitions of the circuit (drives runtime)
    n2q: int                # two-qubit gates: the slow, noisy ones (drive fidelity loss)
    n1q: int | None = None  # single-qubit gates; derived from qubits*depth if omitted
    max_wait: float | None = None       # QoS: longest acceptable queue wait (s)
    min_fidelity: float | None = None   # QoS: lowest acceptable fidelity

    def __post_init__(self):
        if self.n1q is None:
            object.__setattr__(self, "n1q", self.qubits * self.depth // 2)


@dataclass(frozen=True)
class QPU:
    """One quantum machine. Think: a node with a speed rating and a reliability profile."""
    qpu_id: str
    capacity: int      # number of qubits
    clops: float       # speed rating (circuit layers per second), like MIPS
    e1q: float         # error per single-qubit gate
    e2q: float         # error per two-qubit gate
    ero: float         # error per qubit measurement (readout)
    exclusive: bool = False  # True: one job at a time owns the whole machine


@dataclass(frozen=True)
class Plan:
    """Where a job would run: ((qpu_id, qubits_on_that_qpu), ...). One entry = single QPU."""
    allocation: tuple[tuple[str, int], ...]

    @property
    def qpu_ids(self) -> tuple[str, ...]:
        return tuple(q for q, _ in self.allocation)

    @property
    def k(self) -> int:
        return len(self.allocation)


@dataclass(frozen=True)
class Option:
    """A plan priced against the *current* schedule: when it would start, how good it'd be."""
    plan: Plan
    arrival: float
    start: float
    runtime: float
    comm: float
    fidelity: float

    @property
    def wait(self) -> float:
        return self.start - self.arrival

    @property
    def end(self) -> float:
        return self.start + self.runtime

    @property
    def turnaround(self) -> float:
        return self.end - self.arrival


@dataclass(frozen=True)
class Scheduled:
    job: Job
    option: Option
