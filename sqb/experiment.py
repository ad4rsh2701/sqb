"""Run the same workloads through every policy; aggregate over seeds."""
from __future__ import annotations
import pandas as pd

from .fleet import default_fleet
from .metrics import summarize
from .policies import POLICY_NAMES, make_policy
from .scheduler import Scheduler
from .workload import generate_jobs

LOADS = {"low": 0.4, "medium": 1.5, "high": 4.0}


def run_one(policy: str, load: float, seed: int, n_jobs: int = 300, fleet=None, **pkw):
    fleet = fleet or default_fleet()
    jobs = generate_jobs(n_jobs, seed, load, fleet)       # identical across policies
    sch = Scheduler(fleet, make_policy(policy, **pkw), seed=seed)
    sch.run(jobs)
    return sch, summarize(sch.scheduled, fleet)


def sweep(policies=None, loads=None, seeds=range(5), n_jobs: int = 300) -> pd.DataFrame:
    rows = []
    for lname, load in (loads or LOADS).items():
        for pol in (policies or POLICY_NAMES):
            for seed in seeds:
                _, s = run_one(pol, load, seed, n_jobs)
                rows.append({"load": lname, "load_value": load, "policy": pol, "seed": seed, **s})
    return pd.DataFrame(rows)


def aggregate(df: pd.DataFrame) -> pd.DataFrame:
    keys = ["load", "policy"]
    cols = [c for c in df.columns if c not in ("load", "load_value", "policy", "seed", "jobs")]
    out = df.groupby(keys, sort=False)[cols].mean()
    out["fid_std"] = df.groupby(keys, sort=False)["mean_fidelity"].std()
    out["wait_std"] = df.groupby(keys, sort=False)["mean_wait_s"].std()
    return out.reset_index()


KNOBS = [("slack_fidelity", "alpha", [1.0, 1.5, 2, 3, 5, 10, 25]),
         ("slack_fidelity+split", "alpha", [1.5, 3, 10]),
         ("utility", "w_fid", [0.25, 0.5, 1, 2, 4])]


def frontier(load: float, seeds=range(3), n_jobs: int = 300) -> pd.DataFrame:
    """Sweep each tunable policy's knob to trace its fidelity-vs-wait curve."""
    rows = []
    for pol, knob, vals in KNOBS:
        for v in vals:
            for seed in seeds:
                _, s = run_one(pol, load, seed, n_jobs, **{knob: v})
                rows.append({"policy": pol, "knob": f"{knob}={v}", "value": v, "seed": seed, **s})
    for pol in ("random", "only_wait", "only_fidelity"):
        for seed in seeds:
            _, s = run_one(pol, load, seed, n_jobs)
            rows.append({"policy": pol, "knob": "", "value": 0, "seed": seed, **s})
    df = pd.DataFrame(rows)
    return df.groupby(["policy", "knob", "value"], sort=False)[["mean_wait_s", "mean_fidelity", "pct_split"]].mean().reset_index()
