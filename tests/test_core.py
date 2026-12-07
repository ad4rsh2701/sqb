import math
import pytest
from sqb import Job, QPU, Scheduler, make_policy, default_fleet, generate_jobs, POLICY_NAMES
from sqb.estimators import AnalyticEstimator
from sqb.models import Plan
from sqb.planner import generate_plans
from sqb.profile import Profile, earliest_common_start


def test_profile_fits_in_gap_and_after():
    p = Profile(10)
    p.reserve(0, 10, 8)
    assert p.earliest_start(2, 5, 0) == 0        # fits alongside
    assert p.earliest_start(3, 5, 0) == 10       # must wait for the end
    p.reserve(10, 20, 10)
    p.reserve(30, 40, 10)
    assert p.earliest_start(10, 10, 0) == 20     # slots into the gap [20,30)
    assert p.earliest_start(10, 11, 0) == 40     # too long for the gap


def test_profile_too_big_is_infinite():
    assert Profile(5).earliest_start(6, 1, 0) == math.inf


def test_co_allocation_waits_for_the_slowest_resource():
    a, b = Profile(10), Profile(10)
    a.reserve(0, 5, 10); b.reserve(0, 12, 10)
    assert earliest_common_start([("a", 4), ("b", 4)], {"a": a, "b": b}, 3, 0) == 12


def test_fidelity_decreases_with_gates_and_links():
    fleet = {"x": QPU("x", 20, 1e5, 1e-4, 5e-3, 1e-2), "y": QPU("y", 20, 1e5, 1e-4, 5e-3, 1e-2)}
    est = AnalyticEstimator()
    small = Job("a", 0, 10, 10, 1000, 20)
    big = Job("b", 0, 10, 10, 1000, 200)
    one = Plan((("x", 10),))
    assert est.estimate(big, one, fleet).fidelity < est.estimate(small, one, fleet).fidelity
    two = Plan((("x", 5), ("y", 5)))
    # identical devices: splitting only adds the link penalty and comm time
    assert est.estimate(small, two, fleet).fidelity == pytest.approx(est.estimate(small, one, fleet).fidelity * 0.95)
    assert est.estimate(small, two, fleet).runtime > est.estimate(small, one, fleet).runtime


def test_planner_forces_split_for_oversized_job():
    fleet = default_fleet()
    plans = generate_plans(Job("big", 0, 150, 10, 1000, 50), fleet, 2)
    assert plans and all(p.k >= 2 for p in plans)
    for p in plans:
        assert sum(a for _, a in p.allocation) == 150
        for qid, a in p.allocation:
            assert a <= next(q.capacity for q in fleet if q.qpu_id == qid)


@pytest.mark.parametrize("name", POLICY_NAMES)
def test_never_exceeds_capacity_and_schedules_everything(name):
    fleet = default_fleet()
    jobs = generate_jobs(80, 7, 2.0, fleet)
    sch = Scheduler(fleet, make_policy(name), seed=7)
    sch.run(jobs)
    assert len(sch.scheduled) == len(jobs) and not sch.rejected
    for q in fleet:
        assert sch.profiles[q.qpu_id].peak_usage() <= q.capacity
    for s in sch.scheduled:
        assert s.option.start >= s.job.arrival


def test_deterministic_for_same_seed():
    fleet = default_fleet()
    runs = []
    for _ in range(2):
        sch = Scheduler(fleet, make_policy("random"), seed=3)
        sch.run(generate_jobs(40, 3, 1.0, fleet))
        runs.append([(s.job.job_id, s.option.plan) for s in sch.scheduled])
    assert runs[0] == runs[1]


def test_qos_fallback_picks_min_wait_when_unsatisfiable():
    fleet = [QPU("only", 10, 1e5, 1e-4, 5e-3, 1e-2)]
    sch = Scheduler(fleet, make_policy("slack_fidelity"))
    sch.submit(Job("hog", 0, 10, 10, 50_000, 10))                      # occupies the machine
    rec = sch.submit(Job("tight", 0, 5, 5, 1000, 5, max_wait=0.1))     # QoS impossible
    assert rec is not None and rec.option.wait > 0.1                   # still scheduled (fallback)
