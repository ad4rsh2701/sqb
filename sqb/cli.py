"""Command line:  python -m sqb.cli demo   |   python -m sqb.cli run --policy slack_fidelity --load medium"""
from __future__ import annotations
import argparse
from pathlib import Path

import pandas as pd

from . import plots
from .experiment import LOADS, aggregate, frontier, run_one, sweep
from .fleet import default_fleet
from .policies import POLICY_NAMES

SHOW = ["load", "policy", "mean_wait_s", "p95_wait_s", "mean_fidelity", "median_time_to_answer_s",
        "pct_split", "utilization", "qos_met_pct"]


def main(argv=None):
    ap = argparse.ArgumentParser(prog="sqb")
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("demo", help="compare all policies at low/medium/high load")
    d.add_argument("--out", default="results"); d.add_argument("--seeds", type=int, default=5)
    d.add_argument("--jobs", type=int, default=300)
    r = sub.add_parser("run", help="one policy, one load, one seed")
    r.add_argument("--policy", choices=POLICY_NAMES, required=True)
    r.add_argument("--load", choices=list(LOADS), default="medium")
    r.add_argument("--seed", type=int, default=0); r.add_argument("--jobs", type=int, default=300)
    a = ap.parse_args(argv)
    pd.set_option("display.width", 200, "display.float_format", "{:.3f}".format)

    if a.cmd == "run":
        sch, s = run_one(a.policy, LOADS[a.load], a.seed, a.jobs)
        for k, v in s.items():
            print(f"{k:24s} {v:.3f}" if isinstance(v, float) else f"{k:24s} {v}")
        return

    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    df = sweep(seeds=range(a.seeds), n_jobs=a.jobs); agg = aggregate(df)
    df.to_csv(out / "runs.csv", index=False); agg.to_csv(out / "summary.csv", index=False)
    plots.tradeoff(agg, out / "tradeoff.png")
    fr = frontier(LOADS["medium"], seeds=range(min(a.seeds, 3)), n_jobs=a.jobs)
    fr.to_csv(out / "frontier.csv", index=False)
    plots.frontier(fr, "medium", out / "frontier.png")
    fleet = default_fleet()
    panels = []
    for pol in ("only_fidelity", "slack_fidelity"):
        sch, _ = run_one(pol, LOADS["medium"], 3, 40)
        panels.append((f"{pol}  (medium load, 40 jobs)", sch.scheduled))
    plots.gantt(panels, fleet, out / "schedule.png")
    print(agg[SHOW].to_string(index=False)); print(f"\nsaved to {out}/")


if __name__ == "__main__":
    main()
