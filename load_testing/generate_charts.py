"""Generate publication-quality Matplotlib charts from benchmark_results.json."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

RESULTS_DIR = Path(__file__).resolve().parent / "results"
RESULTS_FILE = RESULTS_DIR / "benchmark_results.json"

plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "axes.edgecolor": "#CBD5E1",
        "axes.linewidth": 0.8,
        "grid.color": "#E2E8F0",
        "grid.linestyle": "--",
        "grid.linewidth": 0.6,
    }
)


def make_node_distribution_chart(data: dict) -> Path:
    dist = data["node_distribution"]
    hits = dist["haproxy_connection_hits"]
    replicas = dist["replicas_per_node"]
    leases = dist["leaseholders_per_node"]

    nodes = sorted(set(hits.keys()) | set(replicas.keys()) | set(leases.keys()), key=int)
    labels = [f"Node {n} (roach{n})" for n in nodes]
    x = list(range(len(nodes)))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.3), dpi=200)

    hit_vals = [hits.get(n, 0) for n in nodes]
    bars1 = ax1.bar(x, hit_vals, color=["#2563EB", "#0D9488", "#7C3AED"][: len(nodes)], width=0.52)
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels)
    ax1.set_ylabel("Connections Served")
    ax1.set_title(f"HAProxy Round-Robin ({dist['probes']} Connections)", fontweight="bold")
    ax1.grid(axis="y", alpha=0.7)
    ax1.set_axisbelow(True)
    for b in bars1:
        ax1.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.8, f"{int(b.get_height())}", ha="center", fontsize=9, fontweight="bold")

    rep_vals = [replicas.get(n, 0) for n in nodes]
    lease_vals = [leases.get(n, 0) for n in nodes]
    w = 0.34
    b_rep = ax2.bar([i - w / 2 for i in x], rep_vals, width=w, label="Raft Replicas (RF=3)", color="#0284C7")
    b_ls = ax2.bar([i + w / 2 for i in x], lease_vals, width=w, label="Leaseholders", color="#F59E0B")
    ax2.set_xticks(x)
    ax2.set_xticklabels(labels)
    ax2.set_ylabel("Count (store database)")
    ax2.set_title("CockroachDB Range & Leaseholder Balance", fontweight="bold")
    ax2.legend(frameon=True, fontsize=8.5)
    ax2.grid(axis="y", alpha=0.7)
    ax2.set_axisbelow(True)
    for b in list(b_rep) + list(b_ls):
        ax2.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.6, f"{int(b.get_height())}", ha="center", fontsize=8.5)

    fig.tight_layout()
    out = RESULTS_DIR / "chart_node_distribution.png"
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    return out


def make_concurrency_scaling_chart(data: dict) -> Path:
    ins = data["concurrent_insertions"]
    workers = [r["workers"] for r in ins]
    tps = [r["tps"] for r in ins]
    p95 = [r["p95_ms"] for r in ins]

    fig, ax1 = plt.subplots(figsize=(8.8, 4.4), dpi=200)
    color_tps = "#1D4ED8"
    color_lat = "#DC2626"

    ax1.plot(workers, tps, marker="o", linewidth=2.4, markersize=7, color=color_tps, label="Throughput (tx/s)")
    ax1.set_xlabel("Concurrent Worker Threads")
    ax1.set_ylabel("Throughput (Transactions / sec)", color=color_tps, fontweight="bold")
    ax1.tick_params(axis="y", labelcolor=color_tps)
    ax1.set_xticks(workers)
    ax1.grid(True, alpha=0.7)

    for w_val, t_val in zip(workers, tps):
        ax1.annotate(f"{t_val:.1f} tx/s", (w_val, t_val), textcoords="offset points", xytext=(0, 8), ha="center", fontsize=8.5, color=color_tps, fontweight="bold")

    ax2 = ax1.twinx()
    ax2.plot(workers, p95, marker="s", linestyle="--", linewidth=2.0, markersize=6, color=color_lat, label="p95 Latency (ms)")
    ax2.set_ylabel("p95 Latency (ms)", color=color_lat, fontweight="bold")
    ax2.tick_params(axis="y", labelcolor=color_lat)

    plt.title("Concurrent Insertions Scaling (Products + Inventory Transactions)", fontweight="bold", pad=12)
    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc="upper left", frameon=True)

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
    w = 0.24
    fig, ax = plt.subplots(figsize=(9.2, 4.4), dpi=200)
    b1 = ax.bar([i - w for i in x], p50s, width=w, label="p50 (Median)", color="#0EA5E9")
    b2 = ax.bar(x, p95s, width=w, label="p95", color="#F59E0B")
    b3 = ax.bar([i + w for i in x], p99s, width=w, label="p99", color="#EF4444")

    ax.set_xticks(x)
    ax.set_xticklabels(workloads)
    ax.set_ylabel("Latency (ms)")
    ax.set_title("Transaction Latency Percentiles Across Workloads", fontweight="bold")
    ax.legend(frameon=True)
    ax.grid(axis="y", alpha=0.7)
    ax.set_axisbelow(True)

    for b in list(b1) + list(b2) + list(b3):
        ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 2, f"{b.get_height():.0f}", ha="center", fontsize=8)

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

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10.2, 5.6), dpi=200, sharex=True)

    ax1.axvspan(stop_t, start_t, color="#FEE2E2", alpha=0.65, label="roach2 DOWN (2/3 Quorum)")
    ax1.plot(secs, tps, color="#1D4ED8", linewidth=2.0, marker="o", markersize=3.5, label="Committed Orders / sec")
    ax1.axvline(stop_t, color="#DC2626", linestyle="--", linewidth=1.4)
    ax1.axvline(start_t, color="#16A34A", linestyle="--", linewidth=1.4)
    ax1.text(stop_t + 0.4, max(tps or [10]) * 0.9, "docker stop roach2", color="#B91C1C", fontsize=8.5, fontweight="bold")
    ax1.text(start_t + 0.4, max(tps or [10]) * 0.9, "docker start roach2", color="#15803D", fontsize=8.5, fontweight="bold")
    ax1.set_ylabel("Throughput (orders/s)")
    ax1.set_title("Live Fault-Tolerance & Chaos Failover Timeline (Zero Data Loss)", fontweight="bold")
    ax1.legend(loc="lower right", frameon=True, fontsize=8.5)
    ax1.grid(True, alpha=0.6)

    ax2.axvspan(stop_t, start_t, color="#FEE2E2", alpha=0.65)
    ax2.plot(secs, avg_ms, color="#D97706", linewidth=2.0, marker="s", markersize=3.5, label="Avg Latency (ms)")
    ax2.axvline(stop_t, color="#DC2626", linestyle="--", linewidth=1.4)
    ax2.axvline(start_t, color="#16A34A", linestyle="--", linewidth=1.4)
    ax2.set_xlabel("Elapsed Time (seconds)")
    ax2.set_ylabel("Avg Latency (ms)")
    ax2.legend(loc="upper right", frameon=True, fontsize=8.5)
    ax2.grid(True, alpha=0.6)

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
