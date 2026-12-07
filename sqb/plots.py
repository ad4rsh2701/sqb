"""Figures for the demo: trade-off plot and a schedule (Gantt) view."""
from __future__ import annotations
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

COLORS = {"random": "#9aa0a6", "only_wait": "#d95f02", "only_fidelity": "#1b9e77",
          "utility": "#7570b3", "slack_fidelity": "#e7298a", "time_to_answer": "#66a61e", "slack_fidelity+split": "#f0a3cf"}


def tradeoff(agg, path):
    loads = list(dict.fromkeys(agg["load"]))
    fig, axes = plt.subplots(1, len(loads), figsize=(5 * len(loads), 4.2), sharey=True)
    for ax, load in zip(axes, loads):
        d = agg[agg["load"] == load]
        for _, r in d.iterrows():
            ax.errorbar(r["mean_wait_s"], r["mean_fidelity"], xerr=r["wait_std"], yerr=r["fid_std"],
                        fmt="o", ms=9, color=COLORS[r["policy"]], capsize=3, label=r["policy"])
        ax.set_xscale("symlog", linthresh=1)
        ax.set_title(f"{load} load")
        ax.set_xlabel("mean queue wait (s, log-ish)  ← better")
        ax.grid(alpha=.3)
    axes[0].set_ylabel("mean fidelity  ↑ better")
    axes[-1].legend(fontsize=8, loc="best")
    fig.suptitle("Fidelity vs wait: each dot is a policy (mean ± std over seeds)")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def gantt(panels, fleet, path):
    """panels: list of (title, scheduled_list). One row per QPU; bars are job reservations."""
    fig, axes = plt.subplots(len(panels), 1, figsize=(11, 3.6 * len(panels)), sharex=True)
    axes = [axes] if len(panels) == 1 else axes
    rows = {q.qpu_id: i for i, q in enumerate(fleet)}
    for ax, (title, sched) in zip(axes, panels):
        for qid, y in rows.items():
            segs = sorted(((s.option.start, s.option.end, s.option.plan.k, s.job.job_id)
                           for s in sched if qid in s.option.plan.qpu_ids))
            lanes: list[float] = []
            placed = []
            for st, en, k, jid in segs:
                for li, free in enumerate(lanes):
                    if free <= st:
                        lanes[li] = en; break
                else:
                    lanes.append(en); li = len(lanes) - 1
                placed.append((st, en, k, li))
            n = max(len(lanes), 1)
            for st, en, k, li in placed:
                h = 0.8 / n
                ax.barh(y - 0.4 + li * h + h / 2, en - st, left=st, height=h * 0.92,
                        color="#e7298a" if k > 1 else "#4c78a8", edgecolor="white", lw=.3)
        ax.set_yticks(list(rows.values()), [f"{q.qpu_id} ({q.capacity}q)" for q in fleet])
        ax.invert_yaxis(); ax.set_title(title, loc="left", fontsize=10); ax.grid(axis="x", alpha=.3)
    axes[-1].set_xlabel("time (s)")
    fig.text(0.99, 0.01, "blue = single-QPU job   pink = job split across QPUs", ha="right", fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def frontier(fr, load_name, path):
    fig, ax = plt.subplots(figsize=(7.5, 5))
    for pol in ("slack_fidelity", "slack_fidelity+split", "utility"):
        d = fr[fr["policy"] == pol].sort_values("value")
        ax.plot(d["mean_wait_s"], d["mean_fidelity"], "-o", color=COLORS[pol], label=f"{pol} (knob swept)", ms=5)
        for _, r in d.iterrows():
            ax.annotate(r["knob"].split("=")[1], (r["mean_wait_s"], r["mean_fidelity"]),
                        textcoords="offset points", xytext=(4, 4), fontsize=7, color=COLORS[pol])
    for pol in ("random", "only_wait", "only_fidelity"):
        r = fr[fr["policy"] == pol].iloc[0]
        ax.scatter(r["mean_wait_s"], r["mean_fidelity"], s=110, marker="s", color=COLORS[pol], label=pol, zorder=3)
    ax.set_xscale("log"); ax.grid(alpha=.3)
    ax.set_xlabel("mean queue wait (s, log scale)   ← better")
    ax.set_ylabel("mean estimated fidelity   ↑ better")
    ax.set_title(f"Trade-off frontier at {load_name} load (up-and-left is better)")
    ax.legend(fontsize=8); fig.tight_layout(); fig.savefig(path, dpi=150); plt.close(fig)
