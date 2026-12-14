"""Live Load, Stress & Chaos Benchmarks against the 3-node CockroachDB v23.1 Cluster.

Runs 4 benchmarks:
1. Node Load Distribution (90 fresh HAProxy connections + Raft replica/leaseholder balance)
2. Multiple Concurrent Insertions across concurrency levels [4, 8, 16, 32]
3. Concurrent ACID Checkout Transactions (distributed + hot contention) + Integrity Audit
4. Chaos / Live Node-Kill Test (docker stop roach2 -> 2-node survival -> docker start roach2)

Outputs JSON results to ``load_testing/results/benchmark_results.json``.
"""

from __future__ import annotations

import json
import os
import random
import statistics
import subprocess
import sys
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from decimal import Decimal
from pathlib import Path

import psycopg

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.config import Settings
from app.db.pool import FailoverConnectionManager
from app.db.resilience import TransactionMetrics
from app.repository import InsufficientStockError, StoreRepository
from app.seed import seed_database

RESULTS_DIR = Path(__file__).resolve().parent / "results"
RESULTS_DIR.mkdir(parents=True, exist_ok=True)


def _percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = min(len(sorted_vals) - 1, max(0, int(round((pct / 100.0) * (len(sorted_vals) - 1)))))
    return round(sorted_vals[idx], 2)


def _summarize_latencies(latencies_ms: list[float], elapsed_sec: float, errors: int) -> dict[str, float | int]:
    s = sorted(latencies_ms)
    count = len(s)
    return {
        "total_ops": count + errors,
        "succeeded": count,
        "errors": errors,
        "elapsed_sec": round(elapsed_sec, 3),
        "tps": round(count / elapsed_sec, 2) if elapsed_sec > 0 else 0.0,
        "avg_ms": round(statistics.mean(s), 2) if s else 0.0,
        "p50_ms": _percentile(s, 50),
        "p95_ms": _percentile(s, 95),
        "p99_ms": _percentile(s, 99),
        "min_ms": round(s[0], 2) if s else 0.0,
        "max_ms": round(s[-1], 2) if s else 0.0,
    }


def benchmark_node_distribution(dsn: str, probes: int = 90) -> dict:
    """Verify HAProxy round-robin across nodes and CockroachDB replica/leaseholder distribution."""
    hits: dict[str, int] = {}
    for _ in range(probes):
        with psycopg.connect(dsn) as conn:
            nid = str(conn.execute("SELECT crdb_internal.node_id()").fetchone()[0])
            hits[nid] = hits.get(nid, 0) + 1

    with psycopg.connect(dsn) as conn:
        gossip = conn.execute(
            "SELECT node_id, address, is_live FROM crdb_internal.gossip_nodes ORDER BY node_id"
        ).fetchall()
        ranges_rows = conn.execute(
            """
            SELECT range_id, lease_holder, replicas
            FROM crdb_internal.ranges
            WHERE database_name = 'store'
            """
        ).fetchall()

    replica_counts: dict[str, int] = {}
    lease_counts: dict[str, int] = {}
    for _range_id, lease_holder, replicas in ranges_rows:
        lh = str(lease_holder)
        lease_counts[lh] = lease_counts.get(lh, 0) + 1
        for rep in replicas:
            rk = str(rep)
            replica_counts[rk] = replica_counts.get(rk, 0) + 1

    return {
        "probes": probes,
        "haproxy_connection_hits": dict(sorted(hits.items())),
        "store_range_count": len(ranges_rows),
        "replicas_per_node": dict(sorted(replica_counts.items())),
        "leaseholders_per_node": dict(sorted(lease_counts.items())),
        "gossip_nodes": [
            {"node_id": int(r[0]), "address": str(r[1]), "is_live": bool(r[2])} for r in gossip
        ],
    }


def benchmark_concurrent_insertions(repo: StoreRepository, seller_id, category_id) -> list[dict]:
    """Insert 150 products (+ 150 inventory rows) at each concurrency level [4, 8, 16, 32]."""
    levels = [4, 8, 16, 32]
    ops_per_level = 150
    results = []

    for workers in levels:
        latencies: list[float] = []
        errors = 0
        lock = threading.Lock()
        tag = uuid.uuid4().hex[:6]

        def _insert_one(idx: int) -> None:
            nonlocal errors
            t0 = time.perf_counter()
            try:
                repo.create_product(
                    seller_id=seller_id,
                    category_id=category_id,
                    product_name=f"BenchProd_{workers}_{tag}_{idx}",
                    price=Decimal("29.99"),
                    brand="BenchBrand",
                    initial_quantity=100,
                )
                dt = (time.perf_counter() - t0) * 1000.0
                with lock:
                    latencies.append(dt)
            except Exception:
                with lock:
                    errors += 1

        t_start = time.perf_counter()
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = [pool.submit(_insert_one, i) for i in range(ops_per_level)]
            for f in as_completed(futures):
                f.result()
        elapsed = time.perf_counter() - t_start

        summary = _summarize_latencies(latencies, elapsed, errors)
        summary["workers"] = workers
        summary["rows_inserted"] = summary["succeeded"] * 2  # products + inventory
        results.append(summary)
        print(f"  [Insertions workers={workers:2d}] TPS={summary['tps']:6.2f}, avg={summary['avg_ms']:6.2f}ms, p95={summary['p95_ms']:6.2f}ms, errors={errors}")

    return results


def benchmark_concurrent_checkouts(
    repo: StoreRepository,
    manager: FailoverConnectionManager,
    buyer_id,
    address_id,
    seller_id,
    category_id,
    total_orders: int = 240,
    workers: int = 16,
) -> dict:
    """Stress test ACID checkouts across distributed + 3 hot-contention products with audit."""
    tag = uuid.uuid4().hex[:6]
    initial_per_product = 1000
    product_ids = []
    for i in range(12):
        p = repo.create_product(
            seller_id=seller_id,
            category_id=category_id,
            product_name=f"CheckoutTarget_{tag}_{i}",
            price=Decimal("45.00"),
            initial_quantity=initial_per_product,
        )
        product_ids.append(p["product_id"])

    hot_products = product_ids[:3]
    before_ser_retries = repo.metrics.serialization_retries
    latencies: list[float] = []
    errors = 0
    order_ids: list = []
    idem_keys: list = []
    lock = threading.Lock()

    def _checkout_one(idx: int) -> None:
        nonlocal errors
        # 50% hit the 3 hot products to trigger real contention; 50% spread across all 12
        pid = random.choice(hot_products) if idx % 2 == 0 else random.choice(product_ids)
        idem = uuid.uuid4()
        t0 = time.perf_counter()
        try:
            order = repo.place_order(
                user_id=buyer_id,
                address_id=address_id,
                items=[{"product_id": pid, "quantity": 1}],
                idempotency_key=idem,
            )
            dt = (time.perf_counter() - t0) * 1000.0
            with lock:
                latencies.append(dt)
                order_ids.append(order["order_id"])
                idem_keys.append(idem)
        except InsufficientStockError:
            with lock:
                errors += 1
        except Exception:
            with lock:
                errors += 1

    t_start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(_checkout_one, i) for i in range(total_orders)]
        for f in as_completed(futures):
            f.result()
    elapsed = time.perf_counter() - t_start
    ser_retries_delta = repo.metrics.serialization_retries - before_ser_retries

    # Integrity Audit against CockroachDB
    with manager.connection() as conn:
        inv_rows = conn.execute(
            "SELECT product_id, quantity FROM inventory WHERE product_id = ANY(%s)",
            (product_ids,),
        ).fetchall()
        sold_rows = conn.execute(
            """
            SELECT od.product_id, COALESCE(SUM(od.quantity), 0) AS sold
            FROM order_details od
            WHERE od.order_id = ANY(%s)
            GROUP BY od.product_id
            """,
            (order_ids,),
        ).fetchall()
        mismatch_totals = conn.execute(
            """
            SELECT count(*) AS bad
            FROM orders o
            JOIN (
                SELECT order_id, SUM(total_price) AS expected_total
                FROM order_details
                WHERE order_id = ANY(%s)
                GROUP BY order_id
            ) d ON o.order_id = d.order_id
            WHERE o.total_amount <> d.expected_total
            """,
            (order_ids,),
        ).fetchone()["bad"]

    sold_map = {r["product_id"]: int(r["sold"]) for r in sold_rows}
    stock_mismatches = 0
    for r in inv_rows:
        pid = r["product_id"]
        current_qty = int(r["quantity"])
        sold_qty = sold_map.get(pid, 0)
        if initial_per_product - current_qty != sold_qty:
            stock_mismatches += 1

    summary = _summarize_latencies(latencies, elapsed, errors)
    summary.update(
        {
            "workers": workers,
            "serialization_retries": ser_retries_delta,
            "unique_orders_committed": len(set(order_ids)),
            "stock_conservation_mismatches": stock_mismatches,
            "order_total_mismatches": int(mismatch_totals),
        }
    )
    print(
        f"  [Checkouts workers={workers}] TPS={summary['tps']:.2f}, p95={summary['p95_ms']:.2f}ms, "
        f"ser_retries={ser_retries_delta}, stock_mismatches={stock_mismatches}, total_mismatches={mismatch_totals}"
    )
    return summary


def benchmark_chaos_failover(
    repo: StoreRepository,
    manager: FailoverConnectionManager,
    buyer_id,
    address_id,
    seller_id,
    category_id,
) -> dict:
    """Continuous 45-second stress run with live `docker stop roach2` at t=12s and `docker start roach2` at t=28s."""
    tag = uuid.uuid4().hex[:6]
    prod = repo.create_product(
        seller_id=seller_id,
        category_id=category_id,
        product_name=f"ChaosTarget_{tag}",
        price=Decimal("19.99"),
        initial_quantity=5000,
    )
    prod_id = prod["product_id"]

    stop_event = threading.Event()
    lock = threading.Lock()
    records: list[dict] = []
    errors_list: list[str] = []
    t_zero = time.perf_counter()

    before_failover_retries = repo.metrics.connection_failover_retries

    def _worker() -> None:
        while not stop_event.is_set():
            req_start = time.perf_counter()
            try:
                order = repo.place_order(
                    user_id=buyer_id,
                    address_id=address_id,
                    items=[{"product_id": prod_id, "quantity": 1}],
                )
                req_end = time.perf_counter()
                with lock:
                    records.append(
                        {
                            "t_sec": req_end - t_zero,
                            "latency_ms": (req_end - req_start) * 1000.0,
                            "order_id": str(order["order_id"]),
                        }
                    )
            except Exception as exc:
                with lock:
                    errors_list.append(str(exc))
                time.sleep(0.05)

    # Probe active node count in parallel every 2 seconds
    node_timeline: list[dict] = []

    def _chaos_controller() -> None:
        # Phase 1: 0..12s (3 nodes healthy)
        time.sleep(12)
        print("  [CHAOS] Executing: docker stop roach2 ...")
        subprocess.run(["docker", "stop", "roach2"], check=True, capture_output=True, text=True)
        # Phase 2: 12..28s (2 nodes surviving)
        time.sleep(16)
        print("  [CHAOS] Executing: docker start roach2 ...")
        subprocess.run(["docker", "start", "roach2"], check=True, capture_output=True, text=True)
        # Phase 3: 28..45s (3rd node rejoins)
        time.sleep(17)
        stop_event.set()

    def _node_observer() -> None:
        while not stop_event.is_set():
            t_now = round(time.perf_counter() - t_zero, 1)
            live_cnt = 0
            try:
                info = repo.get_cluster_info()
                live_cnt = sum(1 for n in info["gossip_nodes"] if n["is_live"])
            except Exception:
                live_cnt = 0
            node_timeline.append({"t_sec": t_now, "live_nodes": live_cnt})
            time.sleep(2.0)

    workers = 8
    with ThreadPoolExecutor(max_workers=workers + 2) as pool:
        futs = [pool.submit(_worker) for _ in range(workers)]
        f_ctrl = pool.submit(_chaos_controller)
        f_obs = pool.submit(_node_observer)
        f_ctrl.result()
        f_obs.result()
        for f in futs:
            f.result()

    # Wait until all 3 nodes are live again before returning
    deadline = time.time() + 45
    while time.time() < deadline:
        try:
            info = repo.get_cluster_info()
            if sum(1 for n in info["gossip_nodes"] if n["is_live"]) >= 3:
                break
        except Exception:
            pass
        time.sleep(2)

    # Bucket records into 1-second intervals
    total_secs = 45
    buckets = []
    for sec in range(total_secs):
        in_sec = [r for r in records if sec <= r["t_sec"] < sec + 1]
        phase = "normal_3nodes" if sec < 12 else ("degraded_2nodes" if sec < 28 else "recovery_3nodes")
        buckets.append(
            {
                "sec": sec,
                "phase": phase,
                "tps": len(in_sec),
                "avg_ms": round(statistics.mean(r["latency_ms"] for r in in_sec), 2) if in_sec else 0.0,
                "p95_ms": _percentile(sorted(r["latency_ms"] for r in in_sec), 95) if in_sec else 0.0,
            }
        )

    final_qty = repo.get_product(prod_id)["quantity"]
    committed = len({r["order_id"] for r in records})
    failover_retries_delta = repo.metrics.connection_failover_retries - before_failover_retries

    all_lats = [r["latency_ms"] for r in records]
    return {
        "duration_sec": total_secs,
        "workers": workers,
        "roach2_stopped_at_sec": 12,
        "roach2_started_at_sec": 28,
        "total_committed_orders": committed,
        "inventory_deducted": 5000 - final_qty,
        "stock_conservation_ok": (5000 - final_qty) == committed,
        "errors": len(errors_list),
        "failover_retries": failover_retries_delta,
        "overall": _summarize_latencies(all_lats, float(total_secs), len(errors_list)),
        "per_second_buckets": buckets,
        "node_timeline": node_timeline,
    }


def main() -> None:
    cfg = Settings(pool_min_size=8, pool_max_size=48)
    mgr = FailoverConnectionManager(cfg)
    mgr.open()
    metrics = TransactionMetrics()
    repo = StoreRepository(mgr, metrics)

    try:
        seed_info = seed_database(repo)
        buyer_id = uuid.UUID(seed_info["buyer1_id"])
        address_id = uuid.UUID(seed_info["buyer1_address_id"])
        seller_id = repo.list_sellers()[0]["seller_id"]
        category_id = repo.list_categories()[0]["category_id"]

        print("1) Running Node Load Distribution Benchmark...")
        dist_res = benchmark_node_distribution(mgr.active_dsn, probes=90)
        print("  HAProxy hits:", dist_res["haproxy_connection_hits"])
        print("  Replicas/node:", dist_res["replicas_per_node"])

        print("2) Running Concurrent Insertions Benchmark...")
        insert_res = benchmark_concurrent_insertions(repo, seller_id, category_id)

        print("3) Running Concurrent ACID Checkouts Benchmark...")
        checkout_res = benchmark_concurrent_checkouts(
            repo, mgr, buyer_id, address_id, seller_id, category_id, total_orders=240, workers=16
        )

        print("4) Running Live Chaos / Node-Kill Benchmark (45s)...")
        chaos_res = benchmark_chaos_failover(
            repo, mgr, buyer_id, address_id, seller_id, category_id
        )
        print(
            f"  [CHAOS] committed={chaos_res['total_committed_orders']}, "
            f"stock_ok={chaos_res['stock_conservation_ok']}, "
            f"failover_retries={chaos_res['failover_retries']}, errors={chaos_res['errors']}"
        )

        payload = {
            "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "cluster_dsn": mgr.active_dsn,
            "node_distribution": dist_res,
            "concurrent_insertions": insert_res,
            "concurrent_checkouts": checkout_res,
            "chaos_failover": chaos_res,
            "resilience_totals": metrics.snapshot(),
        }

        out_path = RESULTS_DIR / "benchmark_results.json"
        out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        print(f"\nSaved benchmark results to {out_path}")
    finally:
        mgr.close()


if __name__ == "__main__":
    main()
