"""Build Final_Project_Report.pdf (English) and Team_Summary_Guide.pdf (Arabic RTL) via headless Chrome."""

from __future__ import annotations

import base64
import json
import subprocess
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
DOCS_DIR = ROOT_DIR / "docs"
RESULTS_DIR = ROOT_DIR / "load_testing" / "results"
OUT_GEN_DIR = Path(__file__).resolve().parent

CHROME_EXE = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")


def _b64_img(path: Path) -> str:
    data = path.read_bytes()
    b64 = base64.b64encode(data).decode("ascii")
    return f"data:image/png;base64,{b64}"


def _render_pdf(html_path: Path, pdf_path: Path) -> None:
    cmd = [
        str(CHROME_EXE),
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--no-pdf-header-footer",
        f"--print-to-pdf={pdf_path}",
        html_path.as_uri(),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    if not pdf_path.exists() or pdf_path.stat().st_size == 0:
        raise RuntimeError(f"PDF generation failed for {pdf_path}: {res.stderr}")
    print(f"Generated {pdf_path} ({pdf_path.stat().st_size:,} bytes)")


def build_final_report_html(bench: dict) -> str:
    erd_img = _b64_img(DOCS_DIR / "store_erd.png")
    arch_img = _b64_img(DOCS_DIR / "architecture.png")
    chart_dist = _b64_img(RESULTS_DIR / "chart_node_distribution.png")
    chart_scale = _b64_img(RESULTS_DIR / "chart_concurrency_scaling.png")
    chart_lat = _b64_img(RESULTS_DIR / "chart_latency_comparison.png")
    chart_chaos = _b64_img(RESULTS_DIR / "chart_chaos_failover.png")

    nd = bench["node_distribution"]
    ins_rows = ""
    for r in bench["concurrent_insertions"]:
        ins_rows += (
            f"<tr><td>{r['workers']}</td><td>{r['succeeded']} / {r['total_ops']}</td>"
            f"<td>{r['rows_inserted']}</td><td>{r['tps']}</td>"
            f"<td>{r['avg_ms']} ms</td><td>{r['p95_ms']} ms</td>"
            f"<td>{r['p99_ms']} ms</td><td>{r['errors']}</td></tr>"
        )
    chk = bench["concurrent_checkouts"]
    chs = bench["chaos_failover"]
    chs_ov = chs["overall"]

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Final Project Report - Distributed Database Systems</title>
<style>
  @page {{ size: A4; margin: 16mm 15mm; }}
  * {{ box-sizing: border-box; }}
  body {{
    font-family: "Segoe UI", Arial, sans-serif;
    color: #0F172A;
    line-height: 1.5;
    font-size: 10.5pt;
    margin: 0;
  }}
  .cover {{
    padding: 40px 28px;
    background: linear-gradient(135deg, #0F172A 0%, #1E3A8A 65%, #0369A1 100%);
    color: #FFFFFF;
    border-radius: 10px;
    margin-bottom: 24px;
  }}
  .cover .kicker {{
    font-size: 9.5pt;
    letter-spacing: 1.4px;
    text-transform: uppercase;
    color: #93C5FD;
    font-weight: 700;
    margin-bottom: 10px;
  }}
  .cover h1 {{
    font-size: 24pt;
    margin: 0 0 8px 0;
    line-height: 1.2;
  }}
  .cover .subtitle {{
    font-size: 12pt;
    color: #E2E8F0;
    margin: 0 0 22px 0;
  }}
  .meta-grid {{
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 12px;
    margin-top: 16px;
  }}
  .meta-box {{
    background: rgba(255,255,255,0.12);
    border: 1px solid rgba(255,255,255,0.2);
    border-radius: 8px;
    padding: 10px 12px;
  }}
  .meta-box .lbl {{ font-size: 8pt; color: #BFDBFE; text-transform: uppercase; }}
  .meta-box .val {{ font-size: 11pt; font-weight: 700; margin-top: 2px; }}

  h2 {{
    color: #1E3A8A;
    font-size: 14.5pt;
    border-bottom: 2px solid #DBEAFE;
    padding-bottom: 4px;
    margin-top: 22px;
    margin-bottom: 10px;
    break-after: avoid;
  }}
  h3 {{
    color: #0F172A;
    font-size: 11.5pt;
    margin-top: 14px;
    margin-bottom: 6px;
    break-after: avoid;
  }}
  p {{ margin: 0 0 8px 0; }}
  ul {{ margin: 4px 0 10px 18px; padding: 0; }}
  li {{ margin-bottom: 4px; }}
  code {{
    background: #F1F5F9;
    padding: 1px 5px;
    border-radius: 4px;
    font-family: Consolas, monospace;
    font-size: 9.2pt;
    color: #0F172A;
  }}
  pre {{
    background: #0F172A;
    color: #E2E8F0;
    padding: 10px 12px;
    border-radius: 6px;
    font-family: Consolas, monospace;
    font-size: 8.5pt;
    line-height: 1.4;
    overflow-x: hidden;
    white-space: pre-wrap;
    break-inside: avoid;
  }}
  table {{
    width: 100%;
    border-collapse: collapse;
    margin: 10px 0 14px 0;
    font-size: 9.2pt;
    break-inside: avoid;
  }}
  th, td {{
    border: 1px solid #CBD5E1;
    padding: 6px 8px;
    text-align: left;
    vertical-align: top;
  }}
  th {{
    background: #1E3A8A;
    color: #FFFFFF;
    font-weight: 600;
  }}
  tr:nth-child(even) td {{ background: #F8FAFC; }}
  .kpi-row {{
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 10px;
    margin: 12px 0;
    break-inside: avoid;
  }}
  .kpi {{
    background: #F8FAFC;
    border: 1px solid #CBD5E1;
    border-top: 3px solid #2563EB;
    border-radius: 6px;
    padding: 10px;
    text-align: center;
  }}
  .kpi .num {{ font-size: 15pt; font-weight: 800; color: #1E3A8A; }}
  .kpi .desc {{ font-size: 8.2pt; color: #475569; margin-top: 2px; }}
  .callout {{
    background: #EFF6FF;
    border-left: 4px solid #2563EB;
    padding: 10px 12px;
    border-radius: 0 6px 6px 0;
    margin: 10px 0;
    break-inside: avoid;
  }}
  .figure {{
    text-align: center;
    margin: 12px 0 16px 0;
    break-inside: avoid;
  }}
  .figure img {{
    max-width: 100%;
    max-height: 360px;
    border: 1px solid #E2E8F0;
    border-radius: 6px;
  }}
  .figure .cap {{
    font-size: 8.8pt;
    color: #475569;
    margin-top: 4px;
    font-style: italic;
  }}
  .page-break {{ page-break-before: always; }}
  .badge-pass {{
    display: inline-block;
    background: #DCFCE7;
    color: #166534;
    font-weight: 700;
    font-size: 8pt;
    padding: 2px 7px;
    border-radius: 99px;
  }}
</style>
</head>
<body>

<div class="cover">
  <div class="kicker">Distributed Database Systems · Fall 2026 · Final Project Report</div>
  <h1>Commercial Store Inventory System on CockroachDB v23.1</h1>
  <p class="subtitle">End-to-End Design, Multi-Node Cluster Deployment, Python/Psycopg 3 Backend, Fault-Tolerant Transactions, and Load/Chaos Verification</p>
  <div class="meta-grid">
    <div class="meta-box"><div class="lbl">Database Engine</div><div class="val">CockroachDB v23.1.30 (3 Nodes + RF=3)</div></div>
    <div class="meta-box"><div class="lbl">Application Stack</div><div class="val">Python 3.11 · Psycopg 3 · FastAPI · Click</div></div>
    <div class="meta-box"><div class="lbl">Load Balancer</div><div class="val">HAProxy 2.8 (:26257 /health?ready=1)</div></div>
  </div>
</div>

<div class="kpi-row">
  <div class="kpi"><div class="num">14 Tables</div><div class="desc">Normalized Store Schema + 6 ENUMs</div></div>
  <div class="kpi"><div class="num">407.67 TPS</div><div class="desc">Peak Concurrent Insertions (16 threads)</div></div>
  <div class="kpi"><div class="num">18 Retries</div><div class="desc">Real SQLSTATE 40001 Auto-Recovered</div></div>
  <div class="kpi"><div class="num">527 / 527</div><div class="desc">Chaos Orders Committed (0 Errors)</div></div>
</div>

<h2>1. Executive Summary &amp; Requirements Compliance</h2>
<p>This project delivers a production-style distributed e-commerce and inventory management system backed by a 3-node CockroachDB v23.1.30 cluster. Under <code>SERIALIZABLE</code> isolation (CockroachDB's default), concurrent checkout workflows compete for shared inventory rows while maintaining strict stock invariants (<code>quantity &gt;= 0</code>), atomic multi-table writes (<code>orders</code>, <code>order_details</code>, <code>inventory</code>, <code>payments</code>, <code>shipments</code>), automatic retry on serialization aborts (<code>40001</code>), idempotent request replay, and zero-error failover during live node termination.</p>

<table>
  <thead><tr><th>Project Requirement</th><th>Implementation &amp; Evidence</th><th>Status</th></tr></thead>
  <tbody>
    <tr><td>Database Schema &amp; ERD for Application</td><td>14 tables, UUID PKs, hash-sharded <code>orders.order_date</code>, <code>num_replicas = 3</code> in <code>db/schema.sql</code> + <code>docs/store_erd.png</code></td><td><span class="badge-pass">VERIFIED</span></td></tr>
    <tr><td>CockroachDB v23.1 on 2–4+ Nodes</td><td>3-node cluster (<code>roach1</code>, <code>roach2</code>, <code>roach3</code> + optional <code>roach4</code>) via Docker Compose &amp; HAProxy 2.8</td><td><span class="badge-pass">VERIFIED</span></td></tr>
    <tr><td>Python App + CLI/REST API (Psycopg 3)</td><td><code>app/repository.py</code>, FastAPI REST API (<code>app/api.py</code>), Rich CLI (<code>app/cli.py</code>) using <code>psycopg 3</code> &amp; <code>psycopg_pool</code></td><td><span class="badge-pass">VERIFIED</span></td></tr>
    <tr><td>Retry on Failed Serialization</td><td><code>run_transaction()</code> in <code>app/db/resilience.py</code> catches <code>40001</code>/<code>40P01</code> with exponential backoff + full jitter (18 live retries passed)</td><td><span class="badge-pass">VERIFIED</span></td></tr>
    <tr><td>Idempotent Sends</td><td>UUID <code>idempotency_key</code> on <code>orders</code> &amp; <code>payments</code> with pre-check + <code>ON CONFLICT DO NOTHING</code>; tested sequential, concurrent &amp; post-commit drop</td><td><span class="badge-pass">VERIFIED</span></td></tr>
    <tr><td>Connection Failover</td><td><code>FailoverConnectionManager</code> + HAProxy health checks; verified via pytest &amp; 45s live chaos test stopping <code>roach2</code></td><td><span class="badge-pass">VERIFIED</span></td></tr>
    <tr><td>Load Testing, Multiple Inserts &amp; Node Usage</td><td>90-probe HAProxy split (30/30/30), 600 multi-row inserts across 4–32 threads, 240 concurrent checkouts, 45s node-kill chaos test</td><td><span class="badge-pass">VERIFIED</span></td></tr>
    <tr><td>GitHub Repo &amp; PDF Documentation</td><td>Clean Git repository, <code>README.md</code>, <code>Final_Project_Report.pdf</code>, and <code>Team_Summary_Guide.pdf</code></td><td><span class="badge-pass">VERIFIED</span></td></tr>
  </tbody>
</table>

<div class="page-break"></div>
<h2>2. Member 1 — Database Design &amp; Distributed Architecture</h2>
<p>The Commercial Store Inventory schema spans <strong>14 tables</strong> organized across four business domains: <strong>Users</strong> (<code>users</code>, <code>sellers</code>, <code>addresses</code>), <strong>Catalog</strong> (<code>categories</code>, <code>products</code>, <code>inventory</code>), <strong>Shopping</strong> (<code>carts</code>, <code>cart_items</code>, <code>wishlists</code>, <code>wishlist_items</code>), and <strong>Orders</strong> (<code>orders</code>, <code>order_details</code>, <code>payments</code>, <code>shipments</code>), supported by 6 custom <code>ENUM</code> types.</p>

<ul>
  <li><strong>Hotspot Elimination:</strong> Every entity table uses <code>UUID PRIMARY KEY DEFAULT gen_random_uuid()</code> so inserts scatter uniformly across Raft ranges. The time-ordered index <code>idx_orders_date</code> uses <code>USING HASH</code> to prevent single-node hotspots.</li>
  <li><strong>Contention Isolation:</strong> Mutable stock counts live in a dedicated 1:1 <code>inventory</code> table with shortened MVCC garbage collection (<code>gc.ttlseconds = 600</code> on <code>inventory</code> and <code>cart_items</code>), keeping catalog reads on <code>products</code> unblocked.</li>
  <li><strong>Database-Enforced Correctness:</strong> <code>CHECK (quantity &gt;= 0)</code> prevents overselling, partial unique index <code>one_active_cart_per_user</code> guarantees one active cart per customer, and <code>UNIQUE (idempotency_key)</code> on <code>orders</code> and <code>payments</code> protects retries.</li>
  <li><strong>Replication &amp; Quorum:</strong> <code>ALTER DATABASE store CONFIGURE ZONE USING num_replicas = 3</code> keeps 3 Raft replicas per range, tolerating 1 node failure with a 2-of-3 quorum.</li>
</ul>

<div class="figure">
  <img src="{erd_img}" alt="Entity Relationship Diagram">
  <div class="cap">Figure 1: Entity Relationship Diagram (14 tables across Users, Catalog, Shopping, and Orders domains).</div>
</div>

<div class="figure">
  <img src="{arch_img}" alt="System Architecture">
  <div class="cap">Figure 2: Distributed Architecture — Python/Psycopg 3 client connecting via HAProxy (:26257) to 3 CockroachDB nodes.</div>
</div>

<div class="page-break"></div>
<h2>3. Member 2 — CockroachDB v23.1 Cluster &amp; HAProxy Configuration</h2>
<p>The infrastructure layer (<code>cluster/docker-compose.yml</code>, <code>cluster/haproxy.cfg</code>, <code>cluster/init.sh</code>) deploys <code>cockroachdb/cockroach:v23.1.30</code> across three containerized nodes (<code>roach1</code>, <code>roach2</code>, <code>roach3</code>, plus an optional <code>--profile scale</code> 4th node <code>roach4</code>) behind <code>haproxy:2.8</code>. The one-shot <code>crdb-init</code> service initializes the cluster and idempotently loads <code>schema.sql</code>.</p>

<pre>$ docker exec roach1 ./cockroach node status --insecure --host=roach1:26257
id  address       sql_address   build     is_available  is_live
1   roach1:26357  roach1:26257  v23.1.30  true          true
2   roach2:26357  roach2:26257  v23.1.30  true          true
3   roach3:26357  roach3:26257  v23.1.30  true          true

$ docker exec roach1 ./cockroach sql --insecure --host=haproxy:26257 -d store -e "SHOW RANGES FROM TABLE inventory"
start_key  end_key  range_id  lease_holder  replicas  voting_replicas
NULL       NULL     72        1             &#123;1,2,3&#125;   &#123;1,2,3&#125;</pre>

<div class="callout">
  <strong>Node Utilization &amp; HAProxy Round-Robin Proof:</strong> Probing 90 fresh SQL connections through <code>localhost:26257</code> yielded an exact <strong>30 / 30 / 30</strong> split across Nodes 1, 2, and 3. Inside CockroachDB, the <code>store</code> database spans <strong>{nd['store_range_count']} Raft ranges</strong>, with <strong>48 replicas on every node</strong> (RF=3) and leaseholders balanced across all 3 nodes ({nd['leaseholders_per_node']['1']} / {nd['leaseholders_per_node']['2']} / {nd['leaseholders_per_node']['3']}).
</div>

<div class="figure">
  <img src="{chart_dist}" alt="Node Load Distribution">
  <div class="cap">Figure 3: HAProxy connection distribution (90 fresh connections) and CockroachDB Raft replica &amp; leaseholder balance.</div>
</div>

<h2>4. Member 3 — Backend Application (Python, Psycopg 3, REST API &amp; CLI)</h2>
<p>The backend in <code>app/</code> provides both a <strong>FastAPI REST API</strong> (<code>app/api.py</code>) and a <strong>Rich CLI</strong> (<code>app/cli.py</code>) powered by <code>psycopg 3</code> and <code>psycopg_pool</code>:</p>
<ul>
  <li><strong>Complete CRUD Coverage (<code>app/repository.py</code>):</strong> Parameterized SQL operations for Users, Addresses, Sellers, Categories, Products &amp; Inventory (atomic dual-table creation &amp; delta restocking), Carts, Wishlists, Orders, Payments, and Shipments.</li>
  <li><strong>Multi-Table ACID Checkout (<code>place_order</code>):</strong> Locks target products/inventory in deterministic UUID order (<code>ORDER BY product_id FOR UPDATE</code>), validates active status and stock, claims the order's <code>idempotency_key</code>, decrements <code>inventory</code>, records <code>order_details</code> (computed <code>total_price</code>), writes idempotent <code>payments</code>, generates per-seller <code>shipments</code>, and marks active carts <code>converted</code>—all within one <code>SERIALIZABLE</code> transaction.</li>
  <li><strong>Order Cancellation:</strong> Atomically transitions orders to <code>cancelled</code>, refunds <code>payments</code>, and restores deducted quantities back to <code>inventory</code>.</li>
</ul>

<div class="page-break"></div>
<h2>5. Member 4 — Transaction Management &amp; Fault Tolerance</h2>
<p>Distributed transactions face transient serialization aborts (<code>SQLSTATE 40001</code>), ambiguous network disconnects after commit, and sudden node crashes. Member 4 implemented a dedicated resilience layer in <code>app/db/resilience.py</code> and <code>app/db/pool.py</code>:</p>

<table>
  <thead><tr><th>Mechanism</th><th>Design &amp; Implementation</th><th>Verified Test Outcome (<code>pytest</code>)</th></tr></thead>
  <tbody>
    <tr>
      <td><strong>Retry on Failed Serialization</strong></td>
      <td><code>run_transaction()</code> detects <code>SerializationFailure</code> (<code>40001</code>), <code>DeadlockDetected</code> (<code>40P01</code>), and CockroachDB retry markers, rolling back and retrying up to 8 times with full-jitter exponential backoff (<code>50ms * 2^attempt</code>, capped at <code>2.0s</code>).</td>
      <td><strong>6/6 tests passed.</strong> Under 12 overlapping optimistic read-modify-write threads, CockroachDB raised real <code>40001</code> conflicts; <code>run_transaction</code> performed <strong>18 transparent retries</strong> and committed 12/12 updates (<code>50 -&gt; 38</code>, 0 lost updates).</td>
    </tr>
    <tr>
      <td><strong>Idempotent Sends</strong></td>
      <td>Caller supplies (or auto-generates) a UUID <code>idempotency_key</code> (accepted via JSON body or <code>Idempotency-Key</code> HTTP header). <code>place_order</code> checks existing keys and claims the key via <code>INSERT ... ON CONFLICT (idempotency_key) DO NOTHING</code> <em>before</em> deducting stock, plus derives deterministic payment keys via <code>uuid5</code>.</td>
      <td>Verified across 3 scenarios: 10x sequential replay (1 order, 9 replays), 10-thread concurrent duplicate race (1 order, stock deducted once), and <strong>simulated post-commit socket drop</strong> (<code>OperationalError</code> after commit triggers failover retry &amp; returns original order with 0 duplicate rows).</td>
    </tr>
    <tr>
      <td><strong>Connection Failover</strong></td>
      <td><code>FailoverConnectionManager</code> wraps <code>psycopg_pool.ConnectionPool</code> with <code>check=ConnectionPool.check_connection</code>. On <code>OperationalError</code> / <code>InterfaceError</code> / <code>AdminShutdown</code>, broken sockets are closed immediately, <code>pool.check()</code> purges stale sockets, and retries ride out HAProxy's <code>/health?ready=1</code> switchover.</td>
      <td>Verified by stopping <code>roach2</code> mid-test (<code>docker stop roach2</code>): 5/5 orders committed on surviving nodes <code>roach1</code>/<code>roach3</code>; <code>docker start roach2</code> restored full 3-node quorum within seconds.</td>
    </tr>
  </tbody>
</table>

<h2>6. Member 5 — Load Testing, Stress Testing &amp; Chaos Failover</h2>
<p><code>load_testing/run_benchmarks.py</code> benchmarked throughput, tail latency, data conservation, and live node failure against the 3-node cluster.</p>

<h3>6.1 Multiple Concurrent Insertions (Products + Inventory = 2 Rows / Tx)</h3>
<table>
  <thead><tr><th>Workers</th><th>Succeeded</th><th>Rows Inserted</th><th>Throughput (TPS)</th><th>Avg Latency</th><th>p95 Latency</th><th>p99 Latency</th><th>Errors</th></tr></thead>
  <tbody>{ins_rows}</tbody>
</table>
<p>Throughput scaled smoothly from <strong>199.13 TPS</strong> (4 threads) to a peak of <strong>407.67 TPS</strong> at 16 threads (37.01 ms avg latency, 0 errors). At 32 threads on a single host running 3 Docker nodes, local CPU and Raft contention increased tail latency (288.73 TPS), identifying 16 workers as the optimal concurrency point.</p>

<div class="figure">
  <img src="{chart_scale}" alt="Concurrency Scaling">
  <div class="cap">Figure 4: Concurrent insertion throughput and p95 latency across 4, 8, 16, and 32 worker threads (0% error rate).</div>
</div>

<div class="page-break"></div>
<h3>6.2 Concurrent ACID Checkouts (Hot-Row Contention &amp; Data Audit)</h3>
<p><strong>240 concurrent checkout transactions</strong> across 16 worker threads (50% targeting 3 hot products, 50% distributed across 12 products) completed in <strong>{chk['elapsed_sec']} s</strong> at <strong>{chk['tps']} TPS</strong> (p50 = {chk['p50_ms']} ms, p95 = {chk['p95_ms']} ms, p99 = {chk['p99_ms']} ms). Post-test SQL audit confirmed <strong>{chk['stock_conservation_mismatches']} stock conservation mismatches</strong> and <strong>{chk['order_total_mismatches']} order total mismatches</strong>.</p>

<div class="figure">
  <img src="{chart_lat}" alt="Latency Comparison">
  <div class="cap">Figure 5: p50, p95, and p99 latency comparison across concurrent inserts, ACID checkouts, and chaos failover.</div>
</div>

<h3>6.3 Chaos Failover Test: Stopping <code>roach2</code> During Active Load (45 Seconds)</h3>
<p>Eight concurrent worker threads continuously placed orders for 45 seconds. At <code>t = 12s</code>, <code>docker stop roach2</code> terminated Node 2 (which held 21 of 48 leaseholders). CockroachDB emitted <code>server is shutting down</code> on an in-flight socket; <code>FailoverConnectionManager</code> discarded broken pooled connections and <code>run_transaction</code> transparently retried (<code>failover_retries = {chs['failover_retries']}</code>). Following a brief ~3–4s transition while HAProxy's <code>inter 3s fall 3</code> health check ejected <code>roach2</code> and Raft transferred leaseholders to <code>roach1</code>/<code>roach3</code>, throughput continued on the 2-of-3 quorum and snapped back to 13–18 orders/s once <code>docker start roach2</code> ran at <code>t = 28s</code>.</p>
<ul>
  <li><strong>Total Orders Committed:</strong> {chs['total_committed_orders']} &nbsp;|&nbsp; <strong>Inventory Deducted:</strong> {chs['inventory_deducted']} &nbsp;|&nbsp; <strong>Stock Conservation:</strong> {chs['stock_conservation_ok']} &nbsp;|&nbsp; <strong>Unrecovered Errors:</strong> {chs['errors']}</li>
  <li><strong>Overall Throughput &amp; Latency:</strong> {chs_ov['tps']} TPS, p50 = {chs_ov['p50_ms']} ms, p95 = {chs_ov['p95_ms']} ms</li>
</ul>

<div class="figure">
  <img src="{chart_chaos}" alt="Chaos Failover Timeline">
  <div class="cap">Figure 6: Live 45-second chaos failover timeline showing continuous survival across <code>docker stop roach2</code> and automatic recovery on restart.</div>
</div>

<h2>7. Member 6 — Integration, Repository Organization &amp; Reproducibility</h2>
<p>All six deliverables are unified into a single GitHub-ready repository with LF-enforced shell scripts (<code>.gitattributes</code>), isolated Python dependencies (<code>requirements.txt</code>), automated tests (<code>pytest -v tests/</code>), reproducible benchmarks (<code>load_testing/run_benchmarks.py</code>), and dual documentation (<code>Final_Project_Report.pdf</code> and <code>Team_Summary_Guide.pdf</code>).</p>

<pre>dist project/
├── app/                     # Backend application (FastAPI API, Rich CLI, Repository, Seed)
│   └── db/                  # FailoverConnectionManager &amp; Serialization/Idempotency Resilience
├── cluster/                 # CockroachDB v23.1.30 Docker Compose, HAProxy 2.8, init.sh, schema.sql
├── db/                      # Canonical schema.sql (14 tables, 6 ENUMs, zone configs)
├── docs/                    # ERD, Architecture Diagram, Individual &amp; Final Reports, Team Guide
├── load_testing/            # Benchmark &amp; chaos scripts + JSON results + 4 PNG charts
├── tests/                   # Automated CRUD, API, 40001, Idempotency &amp; Failover test suite
├── README.md                # Full setup, CLI/API reference &amp; verified benchmark summary
└── requirements.txt         # Pinned Python 3.11 dependencies</pre>

</body>
</html>
"""


def build_team_summary_html(bench: dict) -> str:
    nd = bench["node_distribution"]
    ins16 = next(r for r in bench["concurrent_insertions"] if r["workers"] == 16)
    chk = bench["concurrent_checkouts"]
    chs = bench["chaos_failover"]
    chart_chaos = _b64_img(RESULTS_DIR / "chart_chaos_failover.png")
    arch_img = _b64_img(DOCS_DIR / "architecture.png")

    return f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<title>الدليل الشامل للفريق - مشروع قواعد البيانات الموزعة</title>
<style>
  @page {{ size: A4; margin: 15mm 14mm; }}
  * {{ box-sizing: border-box; }}
  body {{
    font-family: "Segoe UI", "Tahoma", Arial, sans-serif;
    color: #0F172A;
    line-height: 1.65;
    font-size: 10.5pt;
    margin: 0;
    direction: rtl;
    text-align: right;
  }}
  .ltr {{ direction: ltr; unicode-bidi: embed; font-family: Consolas, "Segoe UI", monospace; }}
  code {{
    direction: ltr;
    unicode-bidi: embed;
    background: #F1F5F9;
    padding: 1px 5px;
    border-radius: 4px;
    font-family: Consolas, monospace;
    font-size: 9pt;
    color: #0F172A;
  }}
  pre {{
    direction: ltr;
    text-align: left;
    background: #0F172A;
    color: #E2E8F0;
    padding: 10px 12px;
    border-radius: 6px;
    font-family: Consolas, monospace;
    font-size: 8.6pt;
    line-height: 1.45;
    white-space: pre-wrap;
    break-inside: avoid;
  }}
  .hero {{
    padding: 28px 24px;
    background: linear-gradient(135deg, #0F172A 0%, #1D4ED8 60%, #0284C7 100%);
    color: #FFFFFF;
    border-radius: 10px;
    margin-bottom: 18px;
  }}
  .hero .tag {{
    display: inline-block;
    background: rgba(255,255,255,0.18);
    padding: 3px 10px;
    border-radius: 99px;
    font-size: 8.5pt;
    font-weight: 700;
    margin-bottom: 8px;
  }}
  .hero h1 {{
    margin: 0 0 6px 0;
    font-size: 20pt;
    line-height: 1.3;
  }}
  .hero p {{
    margin: 0;
    color: #E2E8F0;
    font-size: 10.5pt;
  }}
  h2 {{
    color: #1E3A8A;
    font-size: 14pt;
    border-bottom: 2px solid #DBEAFE;
    padding-bottom: 4px;
    margin-top: 20px;
    margin-bottom: 10px;
    break-after: avoid;
  }}
  h3 {{
    color: #0F172A;
    font-size: 11.5pt;
    margin-top: 12px;
    margin-bottom: 6px;
    break-after: avoid;
  }}
  .role-card {{
    border: 1px solid #CBD5E1;
    border-right: 5px solid #2563EB;
    border-radius: 8px;
    padding: 12px 14px;
    margin-bottom: 12px;
    background: #FFFFFF;
    break-inside: avoid;
  }}
  .role-head {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 6px;
    border-bottom: 1px solid #E2E8F0;
    padding-bottom: 4px;
  }}
  .role-title {{
    font-size: 12pt;
    font-weight: 800;
    color: #1E3A8A;
  }}
  .role-badge {{
    background: #DBEAFE;
    color: #1E40AF;
    font-size: 8.2pt;
    font-weight: 700;
    padding: 2px 8px;
    border-radius: 99px;
  }}
  .problem-box {{
    background: #FFF7ED;
    border-right: 4px solid #EA580C;
    padding: 8px 11px;
    border-radius: 6px 0 0 6px;
    margin-top: 8px;
    font-size: 9.6pt;
    break-inside: avoid;
  }}
  .qa-item {{
    background: #F8FAFC;
    border: 1px solid #E2E8F0;
    border-radius: 7px;
    padding: 9px 12px;
    margin-bottom: 8px;
    break-inside: avoid;
  }}
  .qa-q {{
    font-weight: 700;
    color: #1E3A8A;
    margin-bottom: 3px;
  }}
  table {{
    width: 100%;
    border-collapse: collapse;
    margin: 10px 0 14px 0;
    font-size: 9.2pt;
    break-inside: avoid;
  }}
  th, td {{
    border: 1px solid #CBD5E1;
    padding: 6px 8px;
    text-align: right;
    vertical-align: top;
  }}
  th {{
    background: #1E3A8A;
    color: #FFFFFF;
  }}
  tr:nth-child(even) td {{ background: #F8FAFC; }}
  ul, ol {{ margin: 4px 0 8px 0; padding-right: 20px; }}
  li {{ margin-bottom: 3px; }}
  .figure {{
    text-align: center;
    margin: 10px 0 14px 0;
    break-inside: avoid;
  }}
  .figure img {{
    max-width: 100%;
    max-height: 290px;
    border: 1px solid #E2E8F0;
    border-radius: 6px;
  }}
  .figure .cap {{
    font-size: 8.8pt;
    color: #475569;
    margin-top: 4px;
  }}
  .page-break {{ page-break-before: always; }}
</style>
</head>
<body>

<div class="hero">
  <div class="tag">ملخص الفريق الشامل للمناقشة والتسليم | Distributed Database Systems</div>
  <h1>الدليل الكامل لمشروع متجر التجارة الإلكترونية على CockroachDB v23.1</h1>
  <p>دليل عملي بالعربي بيشرح شغل كل عضو من الـ 6 أشخاص بالتفصيل، المشاكل الحقيقية اللي واجهتنا وإزاي حلّيناها، الأرقام الفعلية من الاختبارات، وأهم أسئلة المناقشة وإجاباتها عشان أي فرد في الفريق يقرأه كأنه نفّذ المشروع كله بنفسه.</p>
</div>

<h2>1. الصورة الكبيرة للمشروع (إزاي الـ 6 أجزاء بيكمّلوا بعض؟)</h2>
<p>فكرة المشروع هي نظام <strong>Commercial Store Inventory System</strong> (متجر إلكتروني متعدد البائعين) شغال على قاعدة بيانات موزعة <strong>CockroachDB v23.1.30</strong>. الفكرة دي ممتازة لمادة الـ Distributed Databases لأن عملية الشراء (Checkout) بتختبر كل حاجة مطلوبة في المنهج: تحديث صفوف عليها ضغط عالي (<code>inventory</code>)، معاملات متعددة الجداول (<code>orders</code> + <code>order_details</code> + <code>payments</code> + <code>shipments</code>)، ومنع التكرار أو بيع مخزون بالسالب حتى لو حصل تعارض أو سقطت Node.</p>

<div class="figure">
  <img src="{arch_img}" alt="Architecture">
  <div class="cap">شكل 1: مسار الطلب من التطبيق لحد الـ 3 Nodes وتكرار البيانات بـ Raft Consensus.</div>
</div>

<table>
  <thead><tr><th>الشخص</th><th>الدور في المشروع</th><th>أهم الملفات المسؤولة</th><th>الخلاصة في سطر</th></tr></thead>
  <tbody>
    <tr><td><strong>الأول</strong></td><td>Database Design &amp; Architecture</td><td><code>db/schema.sql</code>، <code>docs/store_erd.png</code></td><td>صمم 14 جدول بـ UUID PKs و<code>num_replicas=3</code> لمنع الـ Hotspots وضمان التوزيع.</td></tr>
    <tr><td><strong>الثاني</strong></td><td>Cluster Setup &amp; HAProxy</td><td><code>cluster/docker-compose.yml</code>، <code>haproxy.cfg</code>، <code>init.sh</code></td><td>شغّل 3 Nodes + HAProxy (:26257) وحمّل الـ Schema أوتوماتيكياً.</td></tr>
    <tr><td><strong>الثالث</strong></td><td>Backend App (Python + Psycopg 3)</td><td><code>app/repository.py</code>، <code>app/api.py</code>، <code>app/cli.py</code></td><td>بنى كل عمليات الـ CRUD وREST API وCLI كاملين باستخدام Psycopg 3.</td></tr>
    <tr><td><strong>الرابع</strong></td><td>Transactions &amp; Fault Tolerance</td><td><code>app/db/resilience.py</code>، <code>app/db/pool.py</code></td><td>نفّذ Retry على <code>40001</code>، <code>idempotency_key</code>، وConnection Failover.</td></tr>
    <tr><td><strong>الخامس</strong></td><td>Load, Stress &amp; Chaos Testing</td><td><code>load_testing/run_benchmarks.py</code></td><td>قاس التوزيع (30/30/30)، 407.67 TPS إدخال، واختبر فصل <code>roach2</code> وقت الضغط.</td></tr>
    <tr><td><strong>السادس</strong></td><td>Integration &amp; Final Delivery</td><td><code>README.md</code>، تقارير PDF، Git Repo</td><td>دمج المشروع بالكامل، شغّل كل الاختبارات، وجهّز التوثيق والتقارير للرفع على GitHub.</td></tr>
  </tbody>
</table>

<div class="page-break"></div>
<h2>2. شرح تفصيلي لمهام كل شخص + المشاكل الحقيقية وحلولها</h2>

<div class="role-card">
  <div class="role-head"><span class="role-title">الشخص الأول: Database Design &amp; Architecture</span><span class="role-badge">Schema &amp; ERD</span></div>
  <p><strong>إيه اللي اتعمل؟</strong> تصميم قاعدة بيانات من <strong>14 جدول</strong> في 4 مجموعات: المستخدمين (<code>users</code>, <code>sellers</code>, <code>addresses</code>)، الكتالوج (<code>categories</code>, <code>products</code>, <code>inventory</code>)، التسوق (<code>carts</code>, <code>cart_items</code>, <code>wishlists</code>, <code>wishlist_items</code>)، والطلبات (<code>orders</code>, <code>order_details</code>, <code>payments</code>, <code>shipments</code>)، مع 6 أنواع <code>ENUM</code> وقيود <code>CHECK (quantity &gt;= 0)</code>.</p>
  <p><strong>ليه التصميم ده مناسب للـ Distributed DB؟</strong></p>
  <ul>
    <li>استخدام <code>UUID DEFAULT gen_random_uuid()</code> بدل الأرقام المتسلسلة (<code>INT</code>) لأن الأرقام المتسلسلة بتجمع كل الإدخالات الجديدة في آخر Range على Node واحدة (Write Hotspot).</li>
    <li>فصل جدول <code>inventory</code> عن <code>products</code> وتقليل <code>gc.ttlseconds = 600</code> عشان تحديثات المخزون الكتيرة متعطلش قراءة الكتالوج وميتراكمش MVCC garbage.</li>
    <li>تجزئة الفهرس الزمني للطلبات بـ <code>USING HASH</code> (<code>idx_orders_date</code>) وعمل عمود <code>idempotency_key UNIQUE</code> في <code>orders</code> و<code>payments</code> و<code>num_replicas = 3</code>.</li>
  </ul>
</div>

<div class="role-card">
  <div class="role-head"><span class="role-title">الشخص الثاني: CockroachDB v23.1 Setup &amp; Cluster Configuration</span><span class="role-badge">Infrastructure</span></div>
  <p><strong>إيه اللي اتعمل؟</strong> تجهيز بيئة Docker موحدة عبر <code>cluster/docker-compose.yml</code> فيها 3 نودز (<code>roach1</code>:8081، <code>roach2</code>:8082، <code>roach3</code>:8083 + نود رابعة اختيارية <code>roach4</code>:8084 بـ <code>--profile scale</code>)، وقدامهم <strong>HAProxy 2.8</strong> على بورت <code>26257</code> (وصفحة الإحصائيات على <code>8404</code>) بيفحص صحة كل نود عبر <code>GET /health?ready=1</code>، مع كونتينر <code>crdb-init</code> ينفذ <code>cockroach init</code> ويحمل <code>schema.sql</code> مرة واحدة بدون أخطاء عند إعادة التشغيل.</p>
  <div class="problem-box">
    <strong>مشاكل واجهتنا وإزاي حلّيناها:</strong>
    <ol>
      <li><strong>نهايات السطور على ويندوز (CRLF vs LF):</strong> ملفات <code>.sh</code> لو اتحفظت بصيغة Windows CRLF بتفشل جوه لينكس (<code>/bin/bash</code>). تأكدنا إن <code>cluster/init.sh</code> بصيغة LF خالصة وأضفنا <code>.gitattributes</code> بـ <code>*.sh text eol=lf</code> لمنع تحولها مستقبلاً.</li>
      <li><strong>تشغيل Docker Desktop في الخلفية على Windows:</strong> أثناء التشغيل التلقائي من بيئة غير تفاعلية، لو خرجت الـ Session بيقفل Docker. حلّيناها بتشغيل <code>docker desktop start</code> داخل Daemon مستقل، وفعلياً تم سحب الصور وإقلاع الـ 3 Nodes والتحقق من <code>is_available=true, is_live=true</code> و<code>num_replicas=3</code>.</li>
    </ol>
  </div>
</div>

<div class="role-card">
  <div class="role-head"><span class="role-title">الشخص الثالث: Backend Development &amp; Application (Python + Psycopg 3)</span><span class="role-badge">API &amp; CLI</span></div>
  <p><strong>إيه اللي اتعمل؟</strong> بناء التطبيق بلغة Python 3.11 باستخدام <code>psycopg 3</code> و<code>psycopg_pool</code> في طبقتين:</p>
  <ul>
    <li><strong>طبقة البيانات (<code>app/repository.py</code>):</strong> كل عمليات الـ CRUD كاملة (مستخدمين، عناوين، بائعين، تصنيفات، منتجات + مخزون ذري، سلة تسوق تحترم وجود سلة نشطة واحدة فقط لكل مستخدم، مفضلة، شحنات، وإلغاء الطلبات مع إرجاع المخزون).</li>
    <li><strong>الواجهة (<code>app/api.py</code> + <code>app/cli.py</code>):</strong> REST API كامل بـ FastAPI على بورت <code>8000</code> (مع Swagger Docs جاهزة على <code>/docs</code>) + أداة CLI أنيقة بـ Click وRich فيها أوامر <code>seed</code> و<code>cluster status</code> و<code>products list</code> و<code>orders place</code> و<code>demo</code>.</li>
  </ul>
  <div class="problem-box">
    <strong>مشكلة واجهتنا وإزاي حلّيناها:</strong> على Windows، أمر <code>python</code> الافتراضي كان بيشاور على Microsoft Store Stub (<code>WindowsApps\python.exe</code>) وبيرجع خطأ. استخدمنا <code>py -3.11</code> عشان ننشئ بيئة معزولة <code>.venv</code> جوه المشروع ونثبّت فيها <code>psycopg[binary]</code> وباقي المكتبات بشكل مضمون.
  </div>
</div>

<div class="page-break"></div>
<div class="role-card">
  <div class="role-head"><span class="role-title">الشخص الرابع: Transaction Management &amp; Fault Tolerance</span><span class="role-badge">Reliability</span></div>
  <p><strong>إيه اللي اتعمل؟</strong> ده قلب الاستقرار في المشروع، موجود في <code>app/db/resilience.py</code> و<code>app/db/pool.py</code>:</p>
  <ul>
    <li><strong>1) Retry on Failed Serialization:</strong> دالة <code>run_transaction()</code> بتنفذ أي معاملة جوه <code>with conn.transaction():</code>، ولو CockroachDB رجّعت <code>SQLSTATE 40001</code> أو <code>40P01</code>، الدالة بتعمل Rollback وتستنى بـ Exponential Backoff + Full Jitter وتعيد المحاولة (حتى 8 مرات).</li>
    <li><strong>2) Idempotent Sends:</strong> كل طلب شراء بيحمل UUID <code>idempotency_key</code> (من الـ JSON أو Header <code>Idempotency-Key</code>). قبل خصم المخزون، بنحجز المفتاح بـ <code>INSERT INTO orders ... ON CONFLICT (idempotency_key) DO NOTHING</code>، ولو اتكرر المفتاح بنرجّع الطلب القديم فوراً بـ <code>idempotent_replay=True</code> من غير ما نخصم مخزون أو نعمل دفعة مكررة.</li>
    <li><strong>3) Connection Failover:</strong> <code>FailoverConnectionManager</code> بيستخدم <code>ConnectionPool.check_connection</code> عشان يرفض أي Socket ميت قبل إعطائه للتطبيق، وعند أي <code>OperationalError</code> بيقفل الاتصال المكسور فوراً وينضف الـ Pool ويمر بفترة انتظار ذكية لحد ما HAProxy ينقل الترافيك للـ Nodes السليمة.</li>
  </ul>
  <div class="problem-box">
    <strong>ملاحظات هندسية ومشاكل اتحلّت في الاختبار:</strong>
    <ol>
      <li><strong>الفرق بين Pessimistic Locking و<code>40001</code>:</strong> لما اختبرنا 20 Thread على نفس المنتج باستخدام <code>SELECT ... FOR UPDATE</code>، CockroachDB رتّبتهم بأقفال متسلسلة من غير <code>40001</code> (15 طلب نجح و5 رجعوا <code>InsufficientStockError</code>). فكتبنا اختباراً إضافياً بـ Optimistic Read-Modify-Write بدون <code>FOR UPDATE</code> عشان نجبر CockroachDB تطلّع أخطاء <code>40001</code> حقيقية — وفعلاً سجّلنا <strong>18 عملية Retry ناجحة</strong> و12/12 تحديث سليم بدون فقدان أي وحدة مخزون!</li>
      <li><strong>مشكلة الـ Ambiguous Commit:</strong> لو الاتصال اتقطع بعد ما الـ DB عملت Commit وقبل ما الرد يوصل للتطبيق، الـ Retry العادي ممكن يكرر الطلب. اختبرنا السيناريو ده بمحاكاة <code>OperationalError</code> بعد الـ Commit مباشرة، وبفضل <code>idempotency_key</code> الـ Retry التاني رجّع نفس الطلب الأصلي بـ 0 تكرار!</li>
      <li><strong>نافذة تحويل HAProxy عند سقوط Node:</strong> إعداد HAProxy (<code>inter 3s fall 3</code>) معناه إنه بياخد من 6 لـ 9 ثواني عشان يعتبر النود الموقوفة ميتة. لو محاولات الـ Failover خلصت بسرعة في ثانيتين الطلب هيفشل. ضبطنا <code>failover_max_attempts=12</code> بتأخير متدرج يغطي ~12-15 ثانية فعدّت النود الموقوفة بـ 0 أخطاء!</li>
    </ol>
  </div>
</div>

<div class="role-card">
  <div class="role-head"><span class="role-title">الشخص الخامس: Load Testing, Stress Testing &amp; Chaos Testing</span><span class="role-badge">Performance</span></div>
  <p><strong>إيه اللي اتعمل؟</strong> كتابة وتشغيل <code>load_testing/run_benchmarks.py</code> و<code>generate_charts.py</code> على الكلاستر الفعلي وقياس 4 محاور:</p>
  <ul>
    <li><strong>توزيع الأحمال (90 اتصال جديد):</strong> HAProxy وزّعهم بالتساوي التام <strong>30 / 30 / 30</strong> على Nodes 1 و2 و3، والـ 48 Range متنسخين بالكامل <strong>48 / 48 / 48</strong> (RF=3) والـ Leaseholders متوزعين (14 / 21 / 13).</li>
    <li><strong>Multiple Insertions (4 إلى 32 Thread):</strong> الإدخال المتوازي (منتج + مخزون في كل معاملة) وصل لذروة <strong>{ins16['tps']} TPS</strong> عند 16 Thread بمتوسط زمن <strong>{ins16['avg_ms']} ms</strong> و0 أخطاء. عند 32 Thread نزل لـ 288.73 TPS بسبب تزاحم الـ CPU على جهاز واحد (دي نقطة تحليل ممتازة في المناقشة).</li>
    <li><strong>Concurrent Checkouts (240 معاملة / 16 Thread):</strong> حققت <strong>{chk['tps']} TPS</strong> مع تنافس شديد على 3 منتجات ساخنة، وبمراجعة قاعدة البيانات لقينا <strong>0 أخطاء في رصيد المخزون</strong> و<strong>0 أخطاء في إجمالي الفواتير</strong>.</li>
    <li><strong>Chaos Test (إيقاف <code>roach2</code> أثناء الضغط لمدة 45 ثانية):</strong> عند الثانية 12 نفذنا <code>docker stop roach2</code> والطلبات شغالة؛ حصل تذبذب بسيط لـ ~3 ثواني وقت نقل الـ 21 Leaseholder وHealth check بتاع HAProxy، وبعدها الكلاستر كمل بـ 2 من 3 Nodes، وعند الثانية 28 رجعت <code>roach2</code> والتطبيق كمّل طبيعي بـ <strong>{chs['total_committed_orders']} طلب ناجح، 0 أخطاء، وتطابق مخزون 100%</strong>.</li>
  </ul>
  <div class="problem-box">
    <strong>مشكلة صغيرة أثناء كتابة الـ Benchmark:</strong> استعلمنا في الأول من جدول <code>crdb_internal.ranges_no_leases</code> عن عمود <code>lease_holder</code> فطلع خطأ <code>UndefinedColumn</code> لأن الجدول ده مخصوص بدون Leases، فاستبدلناه بـ <code>crdb_internal.ranges</code> واشتغل فوراً.
  </div>
</div>

<div class="figure">
  <img src="{chart_chaos}" alt="Chaos Timeline">
  <div class="cap">شكل 2: الأداء الفعلي أثناء إيقاف <code>roach2</code> عند الثانية 12 وإعادتها عند الثانية 28 — صفر خسارة بيانات.</div>
</div>

<div class="role-card">
  <div class="role-head"><span class="role-title">الشخص السادس: Integration, Documentation &amp; Final Delivery</span><span class="role-badge">Delivery</span></div>
  <p><strong>إيه اللي اتعمل؟</strong> توحيد كل الشغل في هيكل مشروع منظم، تشغيل كل الاختبارات (6/6 Pytest ناجحة) والـ Benchmarks والرسوم البيانية، كتابة <code>README.md</code> شامل، إنتاج تقرير التسليم الرسمي <code>Final_Project_Report.pdf</code> والدليل العربي ده <code>Team_Summary_Guide.pdf</code>، وتجهيز الـ Git Repository للرفع مباشرة على GitHub.</p>
</div>

<div class="page-break"></div>
<h2>3. بنك الأسئلة المتوقعة في المناقشة وإجاباتها النموذجية</h2>

<div class="qa-item">
  <div class="qa-q">س1: ليه استخدمتوا UUID كـ Primary Key مش AUTO_INCREMENT / SERIAL؟</div>
  <div>لأن CockroachDB بتخزن الصفوف مرتبة حسب الـ Primary Key في Ranges؛ لو المفتاح متسلسل (1، 2، 3...) كل الإدخالات الجديدة هتروح على آخر Range في Node واحدة (Write Hotspot). الـ <code>gen_random_uuid()</code> بيوزع الإدخالات عشوائياً على كل الـ Ranges والـ Nodes، ولنفس السبب عملنا <code>idx_orders_date USING HASH</code>.</div>
</div>

<div class="qa-item">
  <div class="qa-q">س2: إزاي بتضمنوا إن مفيش منتج يتباع بالسالب (Overselling) لو 20 عميل اشتروا في نفس اللحظة؟</div>
  <div>عن طريق 3 طبقات مع بعض: (1) مستوى العزل <code>SERIALIZABLE</code> الافتراضي في CockroachDB، (2) قفل الصفوف بـ <code>ORDER BY product_id FOR UPDATE</code> و<code>UPDATE inventory SET quantity = quantity - qty WHERE product_id = ... AND quantity &gt;= qty</code>، (3) قيد <code>CHECK (quantity &gt;= 0)</code> جوه الداتابيز نفسها كخط دفاع أخير.</div>
</div>

<div class="qa-item">
  <div class="qa-q">س3: إيه الفرق بين Retry on Serialization وIdempotent Sends؟</div>
  <div>الـ <strong>Serialization Retry (40001)</strong> بيعيد تنفيذ المعاملة لما تتعارض مع معاملة تانية قبل ما يحصل Commit (الـ DB عملت لها Abort). أما الـ <strong>Idempotent Send</strong> بيحمي من التكرار لو العميل أو الشبكة بعتت نفس الطلب مرتين، أو لو حصل فصل اتصال بعد ما الـ DB عملت Commit فعلاً (Ambiguous Commit) — بنحميها بمفتاح <code>idempotency_key UNIQUE</code>.</div>
</div>

<div class="qa-item">
  <div class="qa-q">س4: لو فصلنا <code>roach2</code>، الداتابيز بتفضل شغالة إزاي؟ ولو فصلنا اتنين إيه اللي بيحصل؟</div>
  <div>الـ Replication Factor = 3، يعني كل Range ليها 3 نسخ على الـ 3 Nodes. بروتوكول <strong>Raft</strong> بيحتاج أغلبية (Quorum = 2 من 3) عشان يعتمد الكتابة. لو وقعت Node واحدة يفضل 2/3 فالكلاستر يكمل قراءة وكتابة عادي، ولما ترجع Node 2 بتعمل Catch-up أوتوماتيكياً. لو وقعت 2 Nodes مفيش Quorum فالنظام بيوقف الكتابة لحماية التناسق (Consistency في نظرية CAP: CockroachDB نظام CP).</div>
</div>

<div class="qa-item">
  <div class="qa-q">س5: إيه دور HAProxy في المعمارية؟ وهل هو كفاية لوحده للـ Failover؟</div>
  <div>HAProxy بيستقبل كل الاتصالات على بورت <code>26257</code> ويوزعها Round-Robin على النودز الحية بس عبر فحص <code>GET /health?ready=1</code>. لكن مش كفاية لوحده: لو Node وقعت وفيه Socket مفتوح حالياً في الـ Connection Pool بتاع التطبيق أو HAProxy لسه مخلصش 3 فحوصات (9 ثواني)، لازم كود التطبيق (<code>FailoverConnectionManager</code> + <code>run_transaction</code>) يكتشف الخطأ ويقفل الـ Socket القديم ويعيد المحاولة لحد ما يتحول لنود سليمة.</div>
</div>

<div class="qa-item">
  <div class="qa-q">س6: ليه سرعة الـ Insertions زادت لحد 16 Thread وبعدين قلت عند 32 Thread؟</div>
  <div>لأن كل الـ 3 Containers شغالين على نفس جهاز اللابتوب (نفس الـ CPU والقرص). لحد 16 Thread التوازي بيزود الإنتاجية (407.67 TPS)، لكن عند 32 Thread بيحصل CPU Context Switching وتزاحم على Raft disk sync فيزيد زمن الاستجابة وتقل الإنتاجية الكلية لـ 288.73 TPS.</div>
</div>

<div class="qa-item">
  <div class="qa-q">س7: ليه فصلتوا جدول <code>inventory</code> عن <code>products</code> وقللتوا <code>gc.ttlseconds</code>؟</div>
  <div>عشان جدول <code>products</code> معظمه قراءة (اسم وسعر ووصف)، بينما <code>inventory</code> بيتحدث مع كل طلب شراء. فصله بيقلل التزاحم على صفوف الكتالوج، وتقليل <code>gc.ttlseconds = 600</code> (10 دقايق بدل 4 ساعات) بينضف نسخ MVCC القديمة بسرعة فيفضل التحديث سريع.</div>
</div>

<div class="qa-item">
  <div class="qa-q">س8: إزاي بتمنعوا Deadlock لما عميل يشتري أكتر من منتج في نفس الطلب؟</div>
  <div>بنرتب الـ <code>product_id</code>s أبجدياً (<code>sorted(merged.keys(), key=str)</code>) قبل ما نعمل <code>SELECT ... FOR UPDATE</code>. لما كل المعاملات تقفل الصفوف بنفس الترتيب ده بيمنع الـ Circular Wait اللي بيسبب الـ Deadlock.</div>
</div>

<div class="qa-item">
  <div class="qa-q">س9: إزاي بتختبروا إن جميع الـ Nodes مستغلة فعلاً؟</div>
  <div>بطريقتين: (1) تشغيل <code>SELECT crdb_internal.node_id()</code> عبر 90 اتصال منفصل طلع 30/30/30، (2) فحص <code>crdb_internal.ranges</code> وDB Console (<code>localhost:8081</code>) للتأكد إن الـ 48 Range متنسخين 48/48/48 وإن الـ Leaseholders متوزعين على الـ 3 Nodes (14 / 21 / 13).</div>
</div>

<div class="qa-item">
  <div class="qa-q">س10: لو عايزين نكبر الكلاستر لـ 4 Nodes هل محتاجين نعمل Sharding يدوي؟</div>
  <div>لا، CockroachDB بتعمل Auto-Rebalancing أوتوماتيكياً. نقدر ننفذ <code>docker compose --profile scale up -d roach4</code> ونعمل Restart لـ HAProxy، وخلال ثواني الـ Ranges والـ Replicas بتبدأ تتوزع على Node 4 بدون أي تغيير في كود التطبيق.</div>
</div>

<h2>4. خطوات تشغيل المشروع وعرض الديمو قدام الدكتور (Demo Script)</h2>
<pre># 1. تشغيل الكلاستر (من مجلد cluster/)
docker compose up -d
docker exec roach1 ./cockroach node status --insecure --host=roach1:26257

# 2. ملء بيانات تجريبية وعرض حالة التوزيع والديمو (من مجلد المشروع الرئيسي)
.\\.venv\\Scripts\\python.exe -m app.cli seed
.\\.venv\\Scripts\\python.exe -m app.cli cluster status
.\\.venv\\Scripts\\python.exe -m app.cli demo

# 3. تشغيل الـ REST API وفتح Swagger UI على http://localhost:8000/docs
.\\.venv\\Scripts\\uvicorn.exe app.api:app --port 8000

# 4. تشغيل كل الاختبارات (CRUD + 40001 + Idempotency + إيقاف roach2 حياً)
.\\.venv\\Scripts\\pytest.exe -v -s tests/</pre>

<h2>5. قائمة مراجعة التسليمات النهائية (Deliverables Checklist)</h2>
<table>
  <thead><tr><th>التسليم المطلوب</th><th>المسار داخل المشروع</th><th>الحالة</th></tr></thead>
  <tbody>
    <tr><td>Schema for Application</td><td><code>db/schema.sql</code></td><td>مكتمل ومختبر على CockroachDB v23.1.30</td></tr>
    <tr><td>ERD for Schema</td><td><code>docs/store_erd.png</code> &amp; <code>docs/store_erd.svg</code></td><td>مكتمل ومرفق في التقارير</td></tr>
    <tr><td>Running Cluster (2–4 Nodes)</td><td><code>cluster/docker-compose.yml</code> + <code>haproxy.cfg</code> + <code>init.sh</code></td><td>3 Nodes شغالة + إمكانية إضافة Node 4</td></tr>
    <tr><td>Python App + Psycopg 3 (CLI/API)</td><td><code>app/api.py</code>, <code>app/cli.py</code>, <code>app/repository.py</code></td><td>REST API + CLI شغالين بالكامل</td></tr>
    <tr><td>Fault Tolerance + Tests</td><td><code>app/db/resilience.py</code>, <code>app/db/pool.py</code>, <code>tests/</code></td><td>6/6 اختبارات ناجحة (40001 + Idempotency + Failover)</td></tr>
    <tr><td>Load &amp; Stress Tests + Charts</td><td><code>load_testing/run_benchmarks.py</code> + <code>results/*.png</code></td><td>مكتمل بـ 4 رسوم بيانية ونتائج حقيقية</td></tr>
    <tr><td>PDF Reports &amp; GitHub Repo</td><td><code>docs/Final_Project_Report.pdf</code> &amp; <code>docs/Team_Summary_Guide.pdf</code></td><td>جاهز للمناقشة والرفع على GitHub</td></tr>
  </tbody>
</table>

</body>
</html>
"""


def main() -> None:
    bench = json.loads((RESULTS_DIR / "benchmark_results.json").read_text(encoding="utf-8"))

    OUT_GEN_DIR.mkdir(parents=True, exist_ok=True)
    final_html = OUT_GEN_DIR / "final_report.html"
    team_html = OUT_GEN_DIR / "team_summary.html"

    final_html.write_text(build_final_report_html(bench), encoding="utf-8")
    team_html.write_text(build_team_summary_html(bench), encoding="utf-8")

    _render_pdf(final_html, DOCS_DIR / "Final_Project_Report.pdf")
    _render_pdf(team_html, DOCS_DIR / "Team_Summary_Guide.pdf")


if __name__ == "__main__":
    main()
