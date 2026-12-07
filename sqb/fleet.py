"""A synthetic heterogeneous fleet, loosely IBM-shaped. NOT real hardware numbers.
Trade-off space on purpose: fast-but-noisy, slow-but-accurate, small-but-excellent."""
from .models import QPU


def default_fleet(exclusive: bool = False) -> list[QPU]:
    spec = [  # id, qubits, clops, e1q, e2q, readout
        ("fast_big",   127, 220_000, 3.0e-4, 8.0e-3, 1.4e-2),
        ("acc_big",    127,  30_000, 2.5e-4, 5.0e-3, 1.0e-2),
        ("mid_fast",    65, 100_000, 3.0e-4, 6.0e-3, 1.3e-2),
        ("mid_acc",     53,  60_000, 2.5e-4, 4.0e-3, 1.1e-2),
        ("small_acc",   27,  40_000, 2.0e-4, 2.5e-3, 0.8e-2),
        ("small_fast",  16,  80_000, 2.5e-4, 3.5e-3, 1.0e-2),
    ]
    return [QPU(i, c, clops, e1, e2, ro, exclusive) for i, c, clops, e1, e2, ro in spec]
