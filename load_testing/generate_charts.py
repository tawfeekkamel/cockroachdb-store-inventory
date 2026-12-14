"""Generate editorial, print-grade Matplotlib charts matching the report typography and palette."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

RESULTS_DIR = Path(__file__).resolve().parent / "results"
RESULTS_FILE = RESULTS_DIR / "benchmark_results.json"

# Cohesive Editorial Palette (Swiss Monograph / Print)
INK = "#1C1917"
STONE = "#57534E"
MUTED = "#A8A29E"
GRID = "#E7E5E4"
TERRACOTTA = "#C2410C"
TEAL = "#0F4C5C"
PINE = "#15803D"
OCHRE = "#B45309"
SAND_FILL = "#FDECE4"

plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "text.color": INK,
        "axes.labelcolor": INK,
        "xtick.color": STONE,
        "ytick.color": STONE,
        "axes.edgecolor": INK,
        "axes.linewidth": 0.9,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "grid.color": GRID,
        "grid.linestyle": "--",
        "grid.linewidth": 0.7,
        "figure.facecolor": "#FFFFFF",
        "axes.facecolor": "#FFFFFF",
    }
)


def _despine(ax, keep_right: bool = False) -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(keep_right)
    ax.spines["left"].set_color(INK)
    ax.spines["bottom"].set_color(INK)
    if keep_right:
        ax.spines["right"].set_color(STONE)


def make_node_distribution_chart(data: dict) -> Path:
    dist = data["node_distribution"]
    hits = dist["haproxy_connection_hits"]
    replicas = dist["replicas_per_node"]
    leases = dist["leaseholders_per_node"]

    nodes = sorted(set(hits.keys()) | set(replicas.keys()) | set(leases.keys()), key=int)
    labels = [f"roach{n} (n{n})" for n in nodes]
    x = list(range(len(nodes)))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.6, 3.8), dpi=220)

    hit_vals = [hits.get(n, 0) for n in nodes]
    bars1 = ax1.bar(x, hit_vals, color=[TEAL, TERRACOTTA, OCHRE][: len(nodes)], width=0.46, edgecolor="none")
    _despine(ax1)
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels, fontsize=9.5, fontweight="bold")
    ax1.set_ylabel("Connections Served", fontsize=9.5)
    ax1.set_ylim(0, max(hit_vals or [30]) * 1.22)
    ax1.set_title(f"HAProxy Round-Robin ({dist['probes']} Fresh Connections)", fontsize=10.5, fontweight="bold", loc="left", pad=10)
    ax1.grid(axis="y", alpha=0.9)
    ax1.set_axisbelow(True)
    for b in bars1:
        ax1.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.8, f"{int(b.get_height())}", ha="center", fontsize=9.5, fontweight="bold", color=INK)

    rep_vals = [replicas.get(n, 0) for n in nodes]
    lease_vals = [leases.get(n, 0) for n in nodes]
    w = 0.34
    b_rep = ax2.bar([i - w / 2 for i in x], rep_vals, width=w, label="Raft Replicas (RF = 3)", color=TEAL)
    b_ls = ax2.bar([i + w / 2 for i in x], lease_vals, width=w, label="Leaseholders", color=TERRACOTTA)
    _despine(ax2)
    ax2.set_xticks(x)
    ax2.set_xticklabels(labels, fontsize=9.5, fontweight="bold")
    ax2.set_ylabel("Range Count (store DB)", fontsize=9.5)
    ax2.set_ylim(0, max(rep_vals or [50]) * 1.22)
    ax2.set_title("Raft Replica & Leaseholder Distribution", fontsize=10.5, fontweight="bold", loc="left", pad=10)
    ax2.legend(frameon=False, fontsize=8.5, loc="upper right")
    ax2.grid(axis="y", alpha=0.9)
    ax2.set_axisbelow(True)
    for b in list(b_rep) + list(b_ls):
        ax2.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.8, f"{int(b.get_height())}", ha="center", fontsize=8.8, fontweight="bold", color=INK)

    fig.tight_layout(w_pad=2.8)
    out = RESULTS_DIR / "chart_node_distribution.png"
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    return out


def make_concurrency_scaling_chart(data: dict) -> Path:
    ins = data["concurrent_insertions"]
    workers = [r["workers"] for r in ins]
    tps = [r["tps"] for r in ins]
    p95 = [r["p95_ms"] for r in ins]

    fig, ax1 = plt.subplots(figsize=(8.6, 3.9), dpi=220)
    _despine(ax1, keep_right=True)

    ax1.plot(workers, tps, marker="o", linewidth=2.5, markersize=7, color=TEAL, label="Throughput (tx/s)")
    ax1.set_xlabel("Concurrent Worker Threads", fontsize=9.5)
    ax1.set_ylabel("Throughput (Transactions / sec)", color=TEAL, fontsize=9.5, fontweight="bold")
    ax1.tick_params(axis="y", labelcolor=TEAL)
    ax1.set_xticks(workers)
    ax1.set_ylim(0, max(tps) * 1.18)
    ax1.grid(axis="y", alpha=0.9)

    for w_val, t_val in zip(workers, tps):
        ax1.annotate(
            f"{t_val:.1f}",
            (w_val, t_val),
            textcoords="offset points",
            xytext=(0, 9),
            ha="center",
            fontsize=8.8,
            color=TEAL,
            fontweight="bold",
        )

    ax2 = ax1.twinx()
    ax2.spines["top"].set_visible(False)
    ax2.spines["left"].set_visible(False)
    ax2.spines["right"].set_color(TERRACOTTA)
    ax2.plot(workers, p95, marker="s", linestyle="--", linewidth=2.0, markersize=5.8, color=TERRACOTTA, label="p95 Latency (ms)")
    ax2.set_ylabel("p95 Latency (ms)", color=TERRACOTTA, fontsize=9.5, fontweight="bold")
    ax2.tick_params(axis="y", labelcolor=TERRACOTTA)
    ax2.set_ylim(0, max(p95) * 1.18)

    ax1.set_title("Concurrent Insertions Scaling (Products + Inventory = 2 Rows / Tx)", fontsize=10.5, fontweight="bold", loc="left", pad=12)
    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc="upper left", frameon=False, fontsize=8.8)

    fig.tight_layout()
    out = RESULTS_DIR / "chart_concurrency_scaling.png"
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    return out


def make_latency_comparison_chart(data: dict) -> Path:
    ins_16 = next((r for r in data["concurrent_insertions"] if r["workers"] == 16), data["concurrent_insertions"][-1])
    chk = data["concurrent_checkouts"]
    chs = data["chaos_failover"]["overall"]

    workloads = ["Concurrent Inserts\n(16 workers)", "ACID Checkouts\n(16 workers + hot rows)", "Chaos Failover Run\n(45s w/ node kill)"]
    p50s = [ins_16["p50_ms"], chk["p50_ms"], chs["p50_ms"]]
    p95s = [ins_16["p95_ms"], chk["p95_ms"], chs["p95_ms"]]
    p99s = [ins_16["p99_ms"], chk["p99_ms"], chs["p99_ms"]]

    x = list(range(len(workloads)))
    w = 0.23
    fig, ax = plt.subplots(figsize=(8.8, 3.8), dpi=220)
    _despine(ax)

    b1 = ax.bar([i - w for i in x], p50s, width=w, label="p50 (Median)", color=TEAL)
    b2 = ax.bar(x, p95s, width=w, label="p95", color=OCHRE)
    b3 = ax.bar([i + w for i in x], p99s, width=w, label="p99", color=TERRACOTTA)

    ax.set_xticks(x)
    ax.set_xticklabels(workloads, fontsize=9)
    ax.set_ylabel("Latency (ms)", fontsize=9.5)
    ax.set_ylim(0, max(p99s) * 1.14)
    ax.set_title("Tail Latency Percentiles Across Workloads", fontsize=10.5, fontweight="bold", loc="left", pad=10)
    ax.legend(frameon=False, fontsize=8.8, loc="upper left")
    ax.grid(axis="y", alpha=0.9)
    ax.set_axisbelow(True)

    for b in list(b1) + list(b2) + list(b3):
        ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 100, f"{b.get_height():.0f}", ha="center", fontsize=8.2, fontweight="bold", color=INK)

    fig.tight_layout()
    out = RESULTS_DIR / "chart_latency_comparison.png"
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    return out


def make_chaos_failover_chart(data: dict) -> Path:
    chaos = data["chaos_failover"]
    buckets = chaos["per_second_buckets"]
    secs = [b["sec"] for b in buckets]
    tps = [b["tps"] for b in buckets]
    avg_ms = [b["avg_ms"] for b in buckets]
    stop_t = chaos["roach2_stopped_at_sec"]
    start_t = chaos["roach2_started_at_sec"]

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(9.8, 4.9), dpi=220, sharex=True)
    _despine(ax1)
    _despine(ax2)

    ax1.axvspan(stop_t, start_t, color=SAND_FILL, alpha=0.9, label="roach2 DOWN (2/3 Quorum)")
    ax1.plot(secs, tps, color=TEAL, linewidth=2.2, marker="o", markersize=3.6, label="Committed Orders / sec")
    ax1.axvline(stop_t, color=TERRACOTTA, linestyle="--", linewidth=1.3)
    ax1.axvline(start_t, color=PINE, linestyle="--", linewidth=1.3)
    ax1.text(stop_t + 0.5, max(tps or [10]) * 0.88, "docker stop roach2", color=TERRACOTTA, fontsize=8.5, fontweight="bold")
    ax1.text(start_t + 0.5, max(tps or [10]) * 0.88, "docker start roach2", color=PINE, fontsize=8.5, fontweight="bold")
    ax1.set_ylabel("Throughput (orders/s)", fontsize=9.2)
    ax1.set_title("Live Fault-Tolerance & Chaos Failover Timeline (527/527 Orders, 0 Errors)", fontsize=10.5, fontweight="bold", loc="left", pad=10)
    ax1.legend(loc="lower right", frameon=False, fontsize=8.5)
    ax1.grid(axis="y", alpha=0.9)

    ax2.axvspan(stop_t, start_t, color=SAND_FILL, alpha=0.9)
    ax2.plot(secs, avg_ms, color=OCHRE, linewidth=2.0, marker="s", markersize=3.3, label="Avg Latency (ms)")
    ax2.axvline(stop_t, color=TERRACOTTA, linestyle="--", linewidth=1.3)
    ax2.axvline(start_t, color=PINE, linestyle="--", linewidth=1.3)
    ax2.set_xlabel("Elapsed Time (seconds)", fontsize=9.2)
    ax2.set_ylabel("Avg Latency (ms)", fontsize=9.2)
    ax2.legend(loc="upper right", frameon=False, fontsize=8.5)
    ax2.grid(axis="y", alpha=0.9)

    fig.tight_layout()
    out = RESULTS_DIR / "chart_chaos_failover.png"
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    return out


def main() -> None:
    data = json.loads(RESULTS_FILE.read_text(encoding="utf-8"))
    outputs = [
        make_node_distribution_chart(data),
        make_concurrency_scaling_chart(data),
        make_latency_comparison_chart(data),
        make_chaos_failover_chart(data),
    ]
    for p in outputs:
        print("Generated chart:", p)


if __name__ == "__main__":
    main()
