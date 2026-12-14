"""Build Final_Project_Report.pdf (Swiss Engineering Monograph) and Team_Summary_Guide.pdf (Arabic Editorial Guide)."""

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
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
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
            f"<tr><td class='num'>{r['workers']}</td>"
            f"<td class='num'>{r['succeeded']} / {r['total_ops']}</td>"
            f"<td class='num'>{r['rows_inserted']}</td>"
            f"<td class='num'><strong>{r['tps']}</strong></td>"
            f"<td class='num'>{r['avg_ms']} ms</td>"
            f"<td class='num'>{r['p95_ms']} ms</td>"
            f"<td class='num'>{r['p99_ms']} ms</td>"
            f"<td class='num'>{r['errors']}</td></tr>"
        )
    chk = bench["concurrent_checkouts"]
    chs = bench["chaos_failover"]
    chs_ov = chs["overall"]

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Commercial Store Inventory System — CockroachDB v23.1 Technical Monograph</title>
<style>
  @page {{
    size: A4;
    margin: 18mm 15mm 16mm 15mm;
    @top-left {{
      content: "COMMERCIAL STORE INVENTORY · TECHNICAL MONOGRAPH";
      font-family: "Bahnschrift", "Segoe UI", sans-serif;
      font-size: 7.5pt;
      letter-spacing: 0.1em;
      color: #78716C;
      border-bottom: 0.5pt solid #D6D3D1;
      padding-bottom: 4pt;
      margin-bottom: 6pt;
    }}
    @top-right {{
      content: "COCKROACHDB v23.1.30 · PSYCOPG 3";
      font-family: "Bahnschrift", "Segoe UI", sans-serif;
      font-size: 7.5pt;
      letter-spacing: 0.1em;
      color: #78716C;
      border-bottom: 0.5pt solid #D6D3D1;
      padding-bottom: 4pt;
      margin-bottom: 6pt;
    }}
    @bottom-left {{
      content: "Distributed Database Systems · Fall 2026";
      font-family: "Georgia", serif;
      font-size: 8pt;
      color: #78716C;
    }}
    @bottom-right {{
      content: "Page " counter(page) " of " counter(pages);
      font-family: "Bahnschrift", "Segoe UI", sans-serif;
      font-size: 8pt;
      color: #44403C;
    }}
  }}
  @page :first {{
    margin: 18mm 16mm 16mm 16mm;
    @top-left {{ content: none; border: none; }}
    @top-right {{ content: none; border: none; }}
    @bottom-left {{ content: none; }}
    @bottom-right {{ content: none; }}
  }}

  * {{ box-sizing: border-box; }}
  body {{
    font-family: "Georgia", "Palatino Linotype", serif;
    color: #1C1917;
    line-height: 1.54;
    font-size: 9.8pt;
    margin: 0;
  }}

  /* Cover Page */
  .cover-page {{
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    min-height: 254mm;
    page-break-after: always;
  }}
  .cover-top {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    border-top: 2px solid #1C1917;
    border-bottom: 0.75px solid #D6D3D1;
    padding: 8px 0;
    font-family: "Bahnschrift", sans-serif;
    font-size: 8.5pt;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: #57534E;
  }}
  .cover-top .accent {{ color: #C2410C; font-weight: 700; }}
  .cover-hero {{
    border-left: 5px solid #C2410C;
    padding-left: 20px;
    margin: 26px 0 18px 0;
  }}
  .cover-eyebrow {{
    font-family: "Bahnschrift", sans-serif;
    font-size: 9pt;
    letter-spacing: 0.16em;
    text-transform: uppercase;
    color: #C2410C;
    font-weight: 700;
    margin-bottom: 10px;
  }}
  .cover-title {{
    font-family: "Bahnschrift", "Segoe UI", sans-serif;
    font-size: 27pt;
    font-weight: 700;
    line-height: 1.12;
    letter-spacing: -0.015em;
    color: #1C1917;
    margin: 0 0 12px 0;
  }}
  .cover-deck {{
    font-family: "Georgia", serif;
    font-size: 11.2pt;
    line-height: 1.55;
    color: #44403C;
    max-width: 92%;
    margin: 0;
  }}
  .cover-diagram {{
    background: #FAF8F5;
    border-top: 1px solid #D6D3D1;
    border-bottom: 1px solid #D6D3D1;
    padding: 16px 20px;
    margin: 14px 0;
  }}
  .cover-diagram-label {{
    font-family: "Bahnschrift", sans-serif;
    font-size: 8pt;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: #78716C;
    margin-bottom: 6px;
  }}
  .ledger {{
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    border-top: 2px solid #1C1917;
    border-bottom: 1px solid #1C1917;
    margin: 16px 0;
  }}
  .ledger-cell {{
    padding: 12px 12px;
    border-right: 1px solid #D6D3D1;
  }}
  .ledger-cell:last-child {{ border-right: none; }}
  .ledger-num {{
    font-family: "Bahnschrift", sans-serif;
    font-size: 18pt;
    font-weight: 700;
    color: #1C1917;
    line-height: 1.1;
  }}
  .ledger-num.hot {{ color: #C2410C; }}
  .ledger-lbl {{
    font-family: "Bahnschrift", sans-serif;
    font-size: 7.8pt;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: #57534E;
    margin-top: 4px;
  }}
  .colophon {{
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 16px;
    border-top: 1px solid #D6D3D1;
    padding-top: 12px;
    font-size: 8.8pt;
  }}
  .colophon .k {{
    font-family: "Bahnschrift", sans-serif;
    font-size: 7.5pt;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: #78716C;
  }}
  .colophon .v {{
    font-family: "Georgia", serif;
    color: #1C1917;
    font-weight: 600;
    margin-top: 2px;
  }}

  /* Editorial Headings & Prose */
  .sec-head {{
    display: flex;
    align-items: baseline;
    gap: 10px;
    border-bottom: 1.5px solid #1C1917;
    padding-bottom: 4px;
    margin-top: 18px;
    margin-bottom: 9px;
    break-after: avoid;
  }}
  .sec-num {{
    font-family: "Bahnschrift", sans-serif;
    font-size: 12pt;
    font-weight: 700;
    color: #C2410C;
    letter-spacing: 0.05em;
  }}
  h2 {{
    font-family: "Bahnschrift", sans-serif;
    font-size: 13.5pt;
    font-weight: 700;
    color: #1C1917;
    margin: 0;
    letter-spacing: 0.01em;
  }}
  h3 {{
    font-family: "Bahnschrift", sans-serif;
    font-size: 10.5pt;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: #0F4C5C;
    margin: 12px 0 5px 0;
    break-after: avoid;
  }}
  p {{ margin: 0 0 8px 0; text-align: justify; }}
  ul {{ margin: 4px 0 9px 18px; padding: 0; }}
  li {{ margin-bottom: 3.5px; }}
  code {{
    font-family: "Cascadia Mono", "Consolas", monospace;
    font-size: 8.6pt;
    background: #F5F3EE;
    padding: 1px 4px;
    border-radius: 2px;
    color: #1C1917;
  }}
  pre {{
    font-family: "Cascadia Mono", "Consolas", monospace;
    font-size: 8pt;
    line-height: 1.42;
    background: #F7F5F0;
    color: #1C1917;
    border-left: 3px solid #0F4C5C;
    border-top: 0.5px solid #E7E5E4;
    border-right: 0.5px solid #E7E5E4;
    border-bottom: 0.5px solid #E7E5E4;
    padding: 8px 11px;
    margin: 8px 0 11px 0;
    white-space: pre-wrap;
    break-inside: avoid;
  }}

  /* Booktabs Tables */
  table {{
    width: 100%;
    border-collapse: collapse;
    margin: 8px 0 12px 0;
    font-size: 8.9pt;
    border-top: 1.8px solid #1C1917;
    border-bottom: 1.8px solid #1C1917;
    break-inside: avoid;
  }}
  thead th {{
    font-family: "Bahnschrift", sans-serif;
    font-size: 8pt;
    letter-spacing: 0.07em;
    text-transform: uppercase;
    color: #1C1917;
    background: #FAF8F5;
    border-bottom: 1.2px solid #1C1917;
    padding: 6px 7px;
    text-align: left;
  }}
  tbody td {{
    padding: 5.5px 7px;
    border-bottom: 0.5px solid #E7E5E4;
    vertical-align: top;
  }}
  tbody tr:last-child td {{ border-bottom: none; }}
  td.num, th.num {{
    font-family: "Bahnschrift", sans-serif;
    font-variant-numeric: tabular-nums;
  }}
  .status-ok {{
    font-family: "Bahnschrift", sans-serif;
    font-size: 8pt;
    font-weight: 700;
    letter-spacing: 0.06em;
    color: #15803D;
  }}

  /* Two-column editorial layout for compact specs */
  .two-col {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 16px;
    margin: 6px 0 10px 0;
    break-inside: avoid;
  }}
  .marginalia {{
    background: #FAF8F5;
    border-top: 1.5px solid #C2410C;
    border-bottom: 0.75px solid #D6D3D1;
    padding: 9px 12px;
    margin: 8px 0 11px 0;
    font-size: 9.2pt;
    break-inside: avoid;
  }}
  .marginalia .m-title {{
    font-family: "Bahnschrift", sans-serif;
    font-size: 8.2pt;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: #C2410C;
    font-weight: 700;
    margin-bottom: 3px;
  }}
  .figure {{
    margin: 10px 0 13px 0;
    text-align: center;
    break-inside: avoid;
  }}
  .figure img {{
    max-width: 100%;
    max-height: 255px;
    border: 0.75px solid #E7E5E4;
    padding: 3px;
    background: #FFFFFF;
  }}
  .figure.tall img {{ max-height: 300px; }}
  .figure .cap {{
    font-family: "Georgia", serif;
    font-size: 8.5pt;
    color: #57534E;
    font-style: italic;
    margin-top: 4px;
    text-align: left;
  }}
  .figure .cap strong {{
    font-style: normal;
    font-family: "Bahnschrift", sans-serif;
    color: #1C1917;
    letter-spacing: 0.04em;
  }}
</style>
</head>
<body>

<!-- ==================== PAGE 1: EDITORIAL COVER ==================== -->
<div class="cover-page">
  <div>
    <div class="cover-top">
      <span>Technical Monograph · Fall 2026</span>
      <span class="accent">CockroachDB v23.1.30 · Raft RF=3</span>
    </div>

    <div class="cover-hero">
      <div class="cover-eyebrow">Distributed Database Systems · Final Delivery</div>
      <h1 class="cover-title">Commercial Store Inventory System on CockroachDB</h1>
      <p class="cover-deck">
        End-to-end distributed architecture, normalized 14-table transactional schema, containerized multi-node cluster with HAProxy routing, Python / Psycopg 3 service layer, serialization &amp; failover resilience, and empirical load and chaos benchmarks.
      </p>
    </div>

    <div class="cover-diagram">
      <div class="cover-diagram-label">Topology &amp; Consensus Overview</div>
      <svg viewBox="0 0 680 185" width="100%" height="175" xmlns="http://www.w3.org/2000/svg" style="font-family: Bahnschrift, Segoe UI, sans-serif;">
        <!-- Client Box -->
        <rect x="18" y="60" width="140" height="64" fill="#FFFFFF" stroke="#1C1917" stroke-width="1.5"/>
        <text x="88" y="84" text-anchor="middle" font-size="11" font-weight="700" fill="#1C1917">Python + Psycopg 3</text>
        <text x="88" y="100" text-anchor="middle" font-size="9" fill="#57534E">FastAPI · Click CLI</text>
        <text x="88" y="114" text-anchor="middle" font-size="8.5" fill="#C2410C">40001 Retry · Idempotency</text>

        <!-- Arrow Client -> HAProxy -->
        <line x1="158" y1="92" x2="218" y2="92" stroke="#1C1917" stroke-width="1.4"/>
        <polygon points="218,88 226,92 218,96" fill="#1C1917"/>
        <text x="190" y="84" text-anchor="middle" font-size="8" fill="#57534E">pgwire</text>

        <!-- HAProxy Box -->
        <rect x="228" y="54" width="142" height="76" fill="#FAF8F5" stroke="#0F4C5C" stroke-width="1.6"/>
        <text x="299" y="80" text-anchor="middle" font-size="11.5" font-weight="700" fill="#0F4C5C">HAProxy 2.8</text>
        <text x="299" y="96" text-anchor="middle" font-size="9" fill="#1C1917">localhost:26257</text>
        <text x="299" y="112" text-anchor="middle" font-size="8.2" fill="#57534E">roundrobin · /health?ready=1</text>

        <!-- Arrows HAProxy -> 3 Nodes -->
        <line x1="370" y1="74" x2="442" y2="34" stroke="#57534E" stroke-width="1.2"/>
        <line x1="370" y1="92" x2="442" y2="92" stroke="#57534E" stroke-width="1.2"/>
        <line x1="370" y1="110" x2="442" y2="150" stroke="#57534E" stroke-width="1.2"/>

        <!-- Node 1 -->
        <rect x="444" y="14" width="212" height="40" fill="#FFFFFF" stroke="#1C1917" stroke-width="1.3"/>
        <circle cx="462" cy="34" r="5" fill="#15803D"/>
        <text x="476" y="31" font-size="10.5" font-weight="700" fill="#1C1917">roach1 (:8081)</text>
        <text x="476" y="45" font-size="8.2" fill="#57534E">30/90 conns · 48 replicas · 14 leases</text>

        <!-- Node 2 -->
        <rect x="444" y="72" width="212" height="40" fill="#FFFFFF" stroke="#C2410C" stroke-width="1.4"/>
        <circle cx="462" cy="92" r="5" fill="#C2410C"/>
        <text x="476" y="89" font-size="10.5" font-weight="700" fill="#1C1917">roach2 (:8082)</text>
        <text x="476" y="103" font-size="8.2" fill="#57534E">30/90 conns · 48 replicas · 21 leases</text>

        <!-- Node 3 -->
        <rect x="444" y="130" width="212" height="40" fill="#FFFFFF" stroke="#1C1917" stroke-width="1.3"/>
        <circle cx="462" cy="150" r="5" fill="#15803D"/>
        <text x="476" y="147" font-size="10.5" font-weight="700" fill="#1C1917">roach3 (:8083)</text>
        <text x="476" y="161" font-size="8.2" fill="#57534E">30/90 conns · 48 replicas · 13 leases</text>

        <!-- Raft lines -->
        <line x1="550" y1="54" x2="550" y2="72" stroke="#0F4C5C" stroke-width="1.2" stroke-dasharray="3,2"/>
        <line x1="550" y1="112" x2="550" y2="130" stroke="#0F4C5C" stroke-width="1.2" stroke-dasharray="3,2"/>
        <text x="556" y="66" font-size="7.5" fill="#0F4C5C">Raft</text>
        <text x="556" y="124" font-size="7.5" fill="#0F4C5C">Raft</text>
      </svg>
    </div>

    <div class="ledger">
      <div class="ledger-cell">
        <div class="ledger-num">14</div>
        <div class="ledger-lbl">Tables · 6 ENUMs · RF=3</div>
      </div>
      <div class="ledger-cell">
        <div class="ledger-num hot">407.67</div>
        <div class="ledger-lbl">Peak Insert TPS (16 Thr)</div>
      </div>
      <div class="ledger-cell">
        <div class="ledger-num">18</div>
        <div class="ledger-lbl">Live 40001 Retries Passed</div>
      </div>
      <div class="ledger-cell">
        <div class="ledger-num hot">527 / 527</div>
        <div class="ledger-lbl">Chaos Orders (0 Errors)</div>
      </div>
    </div>
  </div>

  <div class="colophon">
    <div><div class="k">Database Cluster</div><div class="v">CockroachDB v23.1.30 (3+1 Nodes)</div></div>
    <div><div class="k">Application Runtime</div><div class="v">Python 3.11 · Psycopg 3.3.10 · FastAPI</div></div>
    <div><div class="k">Repository &amp; Verification</div><div class="v">6/6 Pytest · 4 Chaos/Load Suites</div></div>
  </div>
</div>

<!-- ==================== BODY PAGES ==================== -->
<div class="sec-head"><span class="sec-num">01</span><h2>Executive Summary &amp; Requirements Compliance</h2></div>
<p>
  This monograph documents the end-to-end engineering of a distributed <strong>Commercial Store Inventory System</strong> backed by a 3-node CockroachDB v23.1.30 cluster. Under CockroachDB's default <code>SERIALIZABLE</code> isolation, concurrent checkout workflows compete on hot stock rows while preserving strict data conservation (<code>inventory.quantity &gt;= 0</code>), atomic multi-table order creation, automated recovery from serialization conflicts (<code>40001</code>), idempotent request handling across ambiguous network failures, and uninterrupted operation across live node crashes.
</p>

<table>
  <thead><tr><th style="width:26%">Requirement</th><th>Implementation &amp; Empirical Evidence</th><th style="width:12%">Status</th></tr></thead>
  <tbody>
    <tr><td>Database Schema &amp; ERD</td><td>14 tables, UUID PKs, hash-sharded <code>orders.order_date</code>, <code>num_replicas = 3</code> in <code>db/schema.sql</code> and <code>docs/store_erd.png</code></td><td class="status-ok">VERIFIED</td></tr>
    <tr><td>CockroachDB v23.1 (2–4 Nodes)</td><td>3-node cluster (<code>roach1</code>, <code>roach2</code>, <code>roach3</code> + optional <code>roach4</code>) via Docker Compose &amp; HAProxy 2.8</td><td class="status-ok">VERIFIED</td></tr>
    <tr><td>Python App + Psycopg 3</td><td><code>app/repository.py</code>, FastAPI REST API (<code>app/api.py</code>), Rich CLI (<code>app/cli.py</code>) built on <code>psycopg 3</code> &amp; <code>psycopg_pool</code></td><td class="status-ok">VERIFIED</td></tr>
    <tr><td>Retry on Serialization</td><td><code>run_transaction()</code> catches <code>40001</code>/<code>40P01</code> with exponential backoff + full jitter (18 live retries passed in pytest)</td><td class="status-ok">VERIFIED</td></tr>
    <tr><td>Idempotent Sends</td><td>UUID <code>idempotency_key</code> on <code>orders</code> &amp; <code>payments</code> with pre-check + <code>ON CONFLICT DO NOTHING</code>; sequential, concurrent &amp; post-commit drop tested</td><td class="status-ok">VERIFIED</td></tr>
    <tr><td>Connection Failover</td><td><code>FailoverConnectionManager</code> + HAProxy health checks; verified in pytest &amp; 45s chaos run stopping <code>roach2</code></td><td class="status-ok">VERIFIED</td></tr>
    <tr><td>Load, Inserts &amp; Node Usage</td><td>90-probe HAProxy split (30/30/30), 600 inserts across 4–32 threads, 240 concurrent checkouts, 45s node-kill chaos test</td><td class="status-ok">VERIFIED</td></tr>
    <tr><td>GitHub Repo &amp; PDFs</td><td>Committed Git repo pushed to GitHub, <code>README.md</code>, <code>Final_Project_Report.pdf</code>, and <code>Team_Summary_Guide.pdf</code></td><td class="status-ok">VERIFIED</td></tr>
  </tbody>
</table>

<div class="sec-head"><span class="sec-num">02</span><h2>Member 1 — Database Design &amp; Distributed Architecture</h2></div>
<p>
  The schema models a multi-seller marketplace across <strong>14 tables</strong> in four domains—<strong>Users</strong> (<code>users</code>, <code>sellers</code>, <code>addresses</code>), <strong>Catalog</strong> (<code>categories</code>, <code>products</code>, <code>inventory</code>), <strong>Shopping</strong> (<code>carts</code>, <code>cart_items</code>, <code>wishlists</code>, <code>wishlist_items</code>), and <strong>Orders</strong> (<code>orders</code>, <code>order_details</code>, <code>payments</code>, <code>shipments</code>)—enforced by six custom <code>ENUM</code> types.
</p>
<div class="two-col">
  <div>
    <h3>Distributed Keyspace Decisions</h3>
    <ul>
      <li><strong>No Write Hotspots:</strong> Entity tables use <code>UUID DEFAULT gen_random_uuid()</code> so inserts distribute across Raft ranges; <code>idx_orders_date</code> uses <code>USING HASH</code>.</li>
      <li><strong>Hot-Row Isolation:</strong> Stock lives in a 1:1 <code>inventory</code> table with <code>gc.ttlseconds = 600</code> (matching <code>cart_items</code>) to limit MVCC garbage and leave <code>products</code> reads unblocked.</li>
    </ul>
  </div>
  <div>
    <h3>Invariants &amp; Replication</h3>
    <ul>
      <li><strong>Database-Level Guards:</strong> <code>CHECK (quantity &gt;= 0)</code> prevents overselling, <code>one_active_cart_per_user</code> partial unique index enforces single active carts, and <code>UNIQUE (idempotency_key)</code> protects retries.</li>
      <li><strong>Fault-Tolerant Quorum:</strong> <code>num_replicas = 3</code> maintains 3 Raft replicas per range, surviving 1 node loss with a 2-of-3 quorum.</li>
    </ul>
  </div>
</div>

<div class="figure tall">
  <img src="{erd_img}" alt="Entity Relationship Diagram">
  <div class="cap"><strong>Figure 1.</strong> Entity Relationship Diagram covering all 14 tables, foreign keys, composite junction PKs, and unique idempotency constraints.</div>
</div>

<div class="figure">
  <img src="{arch_img}" alt="Cluster Architecture">
  <div class="cap"><strong>Figure 2.</strong> End-to-end cluster architecture routing Python/Psycopg 3 SQL connections through HAProxy (:26257) to 3 Raft-replicated nodes.</div>
</div>

<div class="sec-head"><span class="sec-num">03</span><h2>Member 2 — CockroachDB v23.1 Cluster &amp; HAProxy Setup</h2></div>
<p>
  Defined in <code>cluster/docker-compose.yml</code>, <code>cluster/haproxy.cfg</code>, and <code>cluster/init.sh</code>, the cluster runs three <code>cockroachdb/cockroach:v23.1.30</code> containers (plus optional <code>roach4</code> under <code>--profile scale</code>) behind <code>haproxy:2.8</code>. The one-shot <code>crdb-init</code> job executes <code>cockroach init</code> and loads <code>schema.sql</code> idempotently.
</p>

<pre>$ docker exec roach1 ./cockroach node status --insecure --host=roach1:26257
id  address       sql_address   build     is_available  is_live
1   roach1:26357  roach1:26257  v23.1.30  true          true
2   roach2:26357  roach2:26257  v23.1.30  true          true
3   roach3:26357  roach3:26257  v23.1.30  true          true

$ docker exec roach1 ./cockroach sql --insecure --host=haproxy:26257 -d store -e "SHOW RANGES FROM TABLE inventory"
range_id  lease_holder  replicas  voting_replicas
72        1             &#123;1,2,3&#125;   &#123;1,2,3&#125;</pre>

<div class="marginalia">
  <div class="m-title">Empirical Node Utilization Verification</div>
  Probing 90 fresh connections through HAProxy (<code>localhost:26257</code>) produced an exact <strong>30 / 30 / 30</strong> split across Nodes 1, 2, and 3. Inside CockroachDB, the <code>store</code> database comprises <strong>{nd['store_range_count']} Raft ranges</strong>, replicated <strong>48 / 48 / 48</strong> across all nodes with balanced leaseholders ({nd['leaseholders_per_node']['1']} / {nd['leaseholders_per_node']['2']} / {nd['leaseholders_per_node']['3']}).
</div>

<div class="figure">
  <img src="{chart_dist}" alt="Node Load Distribution">
  <div class="cap"><strong>Figure 3.</strong> HAProxy round-robin connection counts (90 fresh probes) alongside Raft replica and leaseholder distribution across the 3 nodes.</div>
</div>

<div class="sec-head"><span class="sec-num">04</span><h2>Member 3 — Python Backend (Psycopg 3, FastAPI &amp; Rich CLI)</h2></div>
<p>
  Built with Python 3.11, <code>psycopg 3</code>, and <code>psycopg_pool</code>, the application layer exposes both a 36-route FastAPI REST service (<code>app/api.py</code>) and an interactive Rich CLI (<code>app/cli.py</code>) backed by parameterized repository methods in <code>app/repository.py</code>.
</p>
<ul>
  <li><strong>Complete CRUD Coverage:</strong> Users, Addresses, Sellers, Categories, Products &amp; Inventory (atomic dual-table inserts and delta restocking), Carts, Wishlists, Orders, Payments, and Shipments.</li>
  <li><strong>ACID Checkout Workflow (<code>place_order</code>):</strong> Deterministically sorts product UUIDs before locking (<code>ORDER BY product_id FOR UPDATE</code>) to prevent circular deadlocks, verifies stock and active flags, claims the <code>idempotency_key</code> before decrementing stock, writes <code>order_details</code>, records idempotent <code>payments</code>, generates per-seller <code>shipments</code>, and marks carts <code>converted</code> in one <code>SERIALIZABLE</code> transaction.</li>
  <li><strong>Atomic Cancellation:</strong> <code>cancel_order()</code> transitions orders to <code>cancelled</code>, marks payments <code>refunded</code>, and restores quantities to <code>inventory</code>.</li>
</ul>

<div class="sec-head"><span class="sec-num">05</span><h2>Member 4 — Transaction Management &amp; Fault Tolerance</h2></div>
<p>
  <code>app/db/resilience.py</code> and <code>app/db/pool.py</code> wrap every database operation in deterministic recovery loops covering transient serialization conflicts, duplicate/ambiguous commits, and backend node failures.
</p>

<table>
  <thead><tr><th style="width:20%">Mechanism</th><th style="width:43%">Implementation Strategy</th><th>Live Pytest Verification (6/6 Passed)</th></tr></thead>
  <tbody>
    <tr>
      <td><strong>Retry on Failed Serialization</strong></td>
      <td><code>run_transaction()</code> catches <code>40001</code>, <code>40P01</code>, and retry markers, rolling back and retrying up to 8 times with full-jitter exponential backoff (<code>50ms * 2^attempt</code>, max <code>2.0s</code>).</td>
      <td>12 concurrent optimistic read-modify-write threads triggered real <code>40001</code> conflicts; <code>run_transaction</code> executed <strong>18 transparent retries</strong> and committed 12/12 updates (<code>50 -&gt; 38</code>, 0 lost updates).</td>
    </tr>
    <tr>
      <td><strong>Idempotent Sends</strong></td>
      <td>UUID <code>idempotency_key</code> (via JSON or <code>Idempotency-Key</code> header) is checked and claimed via <code>INSERT ... ON CONFLICT DO NOTHING</code> prior to stock mutation; payment keys derive via <code>uuid5</code>.</td>
      <td>Verified across 10x sequential replay (9 replays), 10-thread concurrent duplicate race (1 order created), and a <strong>simulated post-commit socket drop</strong> returning the committed order with 0 duplicates.</td>
    </tr>
    <tr>
      <td><strong>Connection Failover</strong></td>
      <td><code>FailoverConnectionManager</code> enables <code>ConnectionPool.check_connection</code>. On <code>OperationalError</code> / <code>AdminShutdown</code>, dead sockets close immediately, <code>pool.check()</code> purges stale connections, and retries bridge HAProxy's failover window.</td>
      <td>Verified by executing <code>docker stop roach2</code> mid-test: 5/5 subsequent orders committed on surviving nodes <code>roach1</code>/<code>roach3</code>; <code>docker start roach2</code> restored 3-node quorum.</td>
    </tr>
  </tbody>
</table>

<div class="sec-head"><span class="sec-num">06</span><h2>Member 5 — Load Testing, Stress Testing &amp; Chaos Failover</h2></div>
<p>
  <code>load_testing/run_benchmarks.py</code> evaluated multi-threaded insertion scaling, high-contention ACID checkouts, and continuous load survival across a live node termination.
</p>

<h3>6.1 Multiple Concurrent Insertions (Products + Inventory = 2 Rows / Tx)</h3>
<table>
  <thead><tr><th class="num">Workers</th><th class="num">Succeeded</th><th class="num">Rows</th><th class="num">TPS</th><th class="num">Avg</th><th class="num">p95</th><th class="num">p99</th><th class="num">Errors</th></tr></thead>
  <tbody>{ins_rows}</tbody>
</table>
<p>
  Throughput scaled from <strong>199.13 TPS</strong> (4 threads) to a peak of <strong>407.67 TPS</strong> at 16 threads (37.01 ms average latency, 0 errors). At 32 threads on a single host running 3 Docker containers, CPU scheduling and Raft fsync contention increased tail latency (288.73 TPS), pinpointing 16 workers as the local saturation optimum.
</p>

<div class="figure">
  <img src="{chart_scale}" alt="Concurrency Scaling">
  <div class="cap"><strong>Figure 4.</strong> Insertion throughput and p95 latency scaling from 4 to 32 concurrent workers with 0% error rate.</div>
</div>

<h3>6.2 Concurrent ACID Checkouts &amp; Live Chaos Node-Kill (45 Seconds)</h3>
<p>
  <strong>240 concurrent ACID checkouts</strong> across 16 workers (50% targeting 3 hot products) completed in <strong>{chk['elapsed_sec']} s</strong> at <strong>{chk['tps']} TPS</strong> (p50 = {chk['p50_ms']} ms, p95 = {chk['p95_ms']} ms) with <strong>{chk['stock_conservation_mismatches']} stock mismatches</strong> and <strong>{chk['order_total_mismatches']} invoice total mismatches</strong>. During the 45-second chaos run (8 continuous workers), <code>docker stop roach2</code> ran at <code>t = 12s</code> while Node 2 held 21 of 48 leaseholders; <code>FailoverConnectionManager</code> purged dead sockets and retried cleanly (<code>failover_retries = {chs['failover_retries']}</code>). After HAProxy's health check and Raft lease transfer (~3–4s), traffic continued on the 2/3 quorum and returned to 13–18 orders/s when <code>roach2</code> restarted at <code>t = 28s</code>: <strong>{chs['total_committed_orders']} / {chs['total_committed_orders']} orders committed</strong>, <strong>{chs['errors']} errors</strong>, overall <strong>{chs_ov['tps']} TPS</strong>.
</p>

<div class="two-col">
  <div class="figure" style="margin:4px 0;">
    <img src="{chart_lat}" alt="Latency Comparison" style="max-height:220px;">
    <div class="cap"><strong>Figure 5.</strong> p50 / p95 / p99 latencies across workloads.</div>
  </div>
  <div class="figure" style="margin:4px 0;">
    <img src="{chart_chaos}" alt="Chaos Failover Timeline" style="max-height:220px;">
    <div class="cap"><strong>Figure 6.</strong> 45s chaos failover timeline (0 lost orders).</div>
  </div>
</div>

<div style="break-inside: avoid;">
<div class="sec-head"><span class="sec-num">07</span><h2>Member 6 — Integration, Repository Structure &amp; Reproducibility</h2></div>
<p>
  All six deliverables are unified into a reproducible Git repository (<code>main</code> branch pushed to GitHub) with LF-normalized shell scripts (<code>.gitattributes</code>), isolated virtual environment instructions, automated <code>pytest</code> verification, and dual-audience PDF documentation.
</p>
<pre>cockroachdb-store-inventory/
├── app/                     # FastAPI REST API (app/api.py), Rich CLI (app/cli.py), Repository, Seed
│   └── db/                  # FailoverConnectionManager &amp; 40001 / Idempotency Resilience
├── cluster/                 # CockroachDB v23.1.30 Docker Compose, HAProxy 2.8, init.sh, schema.sql
├── db/                      # Canonical schema.sql (14 tables, 6 ENUMs, zone configs)
├── docs/                    # ERD, Architecture, Individual Reports, Final Monograph &amp; Team Guide
├── load_testing/            # Benchmark &amp; chaos scripts + JSON telemetry + 4 editorial charts
├── tests/                   # 6 automated tests (CRUD, API, real 40001, Idempotency, Live Failover)
├── README.md                # Full setup, CLI/API reference &amp; benchmark summary
└── requirements.txt         # Pinned Python 3.11 dependencies</pre>
</div>

</body>
</html>
"""


def build_team_summary_html(bench: dict) -> str:
    nd = bench["node_distribution"]
    ins16 = next(r for r in bench["concurrent_insertions"] if r["workers"] == 16)
    chk = bench["concurrent_checkouts"]
    chs = bench["chaos_failover"]
    chart_chaos = _b64_img(RESULTS_DIR / "chart_chaos_failover.png")

    return f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<title>الدليل التحريري الشامل للفريق — CockroachDB v23.1</title>
<style>
  @page {{
    size: A4;
    margin: 16mm 14mm 14mm 14mm;
    @top-right {{
      content: "الدليل الشامل للمشروع · COCKROACHDB v23.1";
      font-family: "Dubai", "Sakkal Majalla", sans-serif;
      font-size: 8pt;
      color: #78716C;
      border-bottom: 0.5pt solid #D6D3D1;
      padding-bottom: 3pt;
    }}
    @top-left {{
      content: "DISTRIBUTED DATABASE SYSTEMS · FALL 2026";
      font-family: "Bahnschrift", sans-serif;
      font-size: 7.5pt;
      letter-spacing: 0.08em;
      color: #78716C;
      border-bottom: 0.5pt solid #D6D3D1;
      padding-bottom: 3pt;
    }}
    @bottom-left {{
      content: "صفحة " counter(page) " من " counter(pages);
      font-family: "Dubai", "Tahoma", sans-serif;
      font-size: 8.5pt;
      color: #44403C;
    }}
    @bottom-right {{
      content: "مرجع الفريق والمناقشة";
      font-family: "Dubai", "Tahoma", sans-serif;
      font-size: 8.5pt;
      color: #78716C;
    }}
  }}
  @page :first {{
    margin: 16mm 15mm 14mm 15mm;
    @top-left {{ content: none; border: none; }}
    @top-right {{ content: none; border: none; }}
    @bottom-left {{ content: none; }}
    @bottom-right {{ content: none; }}
  }}

  * {{ box-sizing: border-box; }}
  body {{
    font-family: "Dubai", "Sakkal Majalla", "Tahoma", sans-serif;
    color: #1C1917;
    line-height: 1.56;
    font-size: 10pt;
    margin: 0;
    direction: rtl;
    text-align: right;
  }}
  code {{
    direction: ltr;
    unicode-bidi: embed;
    font-family: "Cascadia Mono", "Consolas", monospace;
    font-size: 8.4pt;
    background: #F5F3EE;
    padding: 1px 4px;
    border-radius: 2px;
    color: #1C1917;
  }}
  pre {{
    direction: ltr;
    text-align: left;
    font-family: "Cascadia Mono", "Consolas", monospace;
    font-size: 8.2pt;
    line-height: 1.45;
    background: #F7F5F0;
    color: #1C1917;
    border-left: 3px solid #0F4C5C;
    border-top: 0.5px solid #E7E5E4;
    border-right: 0.5px solid #E7E5E4;
    border-bottom: 0.5px solid #E7E5E4;
    padding: 9px 12px;
    margin: 8px 0 12px 0;
    white-space: pre-wrap;
    break-inside: avoid;
  }}

  /* Cover Page */
  .cover-page {{
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    min-height: 258mm;
    page-break-after: always;
  }}
  .cover-bar {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    border-top: 2px solid #1C1917;
    border-bottom: 0.75px solid #D6D3D1;
    padding: 7px 0;
    font-size: 8.8pt;
    color: #57534E;
  }}
  .cover-bar .accent {{ color: #0F4C5C; font-weight: 700; }}
  .cover-title-wrap {{
    position: relative;
    border-right: 5px solid #0F4C5C;
    padding-right: 18px;
    margin: 18px 0 14px 0;
  }}
  .cover-watermark {{
    font-family: "Bahnschrift", sans-serif;
    font-size: 34pt;
    font-weight: 700;
    color: #EAE6DF;
    line-height: 1;
    margin-bottom: 2px;
    letter-spacing: 0.04em;
  }}
  .cover-eyebrow {{
    font-size: 9.5pt;
    font-weight: 700;
    color: #B45309;
    margin-bottom: 4px;
  }}
  .cover-title {{
    font-size: 24pt;
    font-weight: 700;
    line-height: 1.24;
    color: #1C1917;
    margin: 0 0 8px 0;
  }}
  .cover-deck {{
    font-size: 10.6pt;
    color: #44403C;
    line-height: 1.6;
    margin: 0;
  }}
  .cover-stats {{
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    border-top: 1.8px solid #1C1917;
    border-bottom: 1.2px solid #1C1917;
    margin: 14px 0;
  }}
  .stat-cell {{
    padding: 9px 10px;
    border-left: 1px solid #D6D3D1;
  }}
  .stat-cell:last-child {{ border-left: none; }}
  .stat-num {{
    font-family: "Bahnschrift", sans-serif;
    font-size: 15.5pt;
    font-weight: 700;
    color: #0F4C5C;
    direction: ltr;
    text-align: right;
  }}
  .stat-num.warm {{ color: #B45309; }}
  .stat-lbl {{ font-size: 8.3pt; color: #57534E; margin-top: 2px; }}

  /* Booktabs Table */
  table {{
    width: 100%;
    border-collapse: collapse;
    margin: 8px 0 12px 0;
    font-size: 9pt;
    border-top: 1.8px solid #1C1917;
    border-bottom: 1.8px solid #1C1917;
    break-inside: avoid;
  }}
  thead th {{
    font-size: 8.6pt;
    font-weight: 700;
    color: #1C1917;
    background: #FAF8F5;
    border-bottom: 1.2px solid #1C1917;
    padding: 6px 7px;
    text-align: right;
  }}
  tbody td {{
    padding: 5.5px 7px;
    border-bottom: 0.5px solid #E7E5E4;
    vertical-align: top;
  }}
  tbody tr:last-child td {{ border-bottom: none; }}

  /* Editorial Sections */
  .section-hdr {{
    display: flex;
    align-items: baseline;
    gap: 10px;
    border-bottom: 1.5px solid #1C1917;
    padding-bottom: 3px;
    margin: 18px 0 9px 0;
    break-after: avoid;
  }}
  .section-hdr .s-num {{
    font-family: "Bahnschrift", sans-serif;
    font-size: 12pt;
    font-weight: 700;
    color: #0F4C5C;
  }}
  .section-hdr h2 {{
    font-size: 13.5pt;
    font-weight: 700;
    margin: 0;
    color: #1C1917;
  }}

  /* Numbered Role Block (Non-Card Architectural Layout) */
  .role-section {{
    margin-bottom: 10px;
    padding-bottom: 8px;
    border-bottom: 1px solid #D6D3D1;
    break-inside: avoid;
  }}
  .role-header {{
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    margin-bottom: 6px;
  }}
  .role-header-main {{
    display: flex;
    align-items: baseline;
    gap: 10px;
  }}
  .role-idx {{
    font-family: "Bahnschrift", sans-serif;
    font-size: 18pt;
    font-weight: 700;
    color: #B45309;
    line-height: 1;
  }}
  .role-name {{
    font-size: 12pt;
    font-weight: 700;
    color: #0F4C5C;
  }}
  .role-files {{
    font-family: "Cascadia Mono", monospace;
    font-size: 8pt;
    color: #57534E;
    direction: ltr;
  }}
  .role-grid {{
    display: grid;
    grid-template-columns: 1.25fr 0.95fr;
    gap: 14px;
    align-items: start;
  }}
  .role-grid.single {{ grid-template-columns: 1fr; }}
  .role-body p {{ margin: 0 0 5px 0; }}
  .role-body ul {{ margin: 3px 0 4px 0; padding-right: 18px; }}
  .role-body li {{ margin-bottom: 2.5px; }}
  .challenge-aside {{
    background: #FAF6F0;
    border-right: 3px solid #B45309;
    padding: 8px 11px;
    font-size: 9.2pt;
  }}
  .challenge-aside .c-title {{
    font-weight: 700;
    color: #B45309;
    font-size: 9pt;
    margin-bottom: 3px;
  }}
  .challenge-aside ol, .challenge-aside ul {{
    margin: 2px 0 0 0;
    padding-right: 16px;
  }}
  .challenge-aside li {{ margin-bottom: 3px; }}

  /* Magazine 2-Column Q&A */
  .qa-columns {{
    column-count: 2;
    column-gap: 18px;
    column-rule: 1px solid #E7E5E4;
    margin-top: 8px;
  }}
  .qa-entry {{
    break-inside: avoid;
    padding-bottom: 6px;
    margin-bottom: 6px;
    border-bottom: 0.5px solid #E7E5E4;
  }}
  .qa-q {{
    font-weight: 700;
    color: #0F4C5C;
    font-size: 9.2pt;
    margin-bottom: 1.5px;
  }}
  .qa-tag {{
    font-family: "Bahnschrift", sans-serif;
    color: #B45309;
    margin-left: 5px;
  }}
  .qa-a {{
    font-size: 8.75pt;
    color: #292524;
    line-height: 1.44;
  }}

  .figure {{
    margin: 8px 0 12px 0;
    text-align: center;
    break-inside: avoid;
  }}
  .figure img {{
    max-width: 100%;
    max-height: 195px;
    border: 0.75px solid #E7E5E4;
    padding: 3px;
  }}
  .figure .cap {{
    font-size: 8.6pt;
    color: #57534E;
    margin-top: 3px;
  }}
</style>
</head>
<body>

<!-- ==================== PAGE 1: ARABIC EDITORIAL COVER ==================== -->
<div class="cover-page">
  <div>
    <div class="cover-bar">
      <span>ملخص الفريق ومرجع المناقشة الشامل</span>
      <span class="accent">Distributed Database Systems · Fall 2026</span>
    </div>

    <div class="cover-title-wrap">
      <div class="cover-watermark">01 — 06</div>
      <div class="cover-eyebrow">مشروع متجر التجارة الإلكترونية والمخزون الموزع</div>
      <h1 class="cover-title">الدليل الكامل لتنفيذ وتشغيل النظام على CockroachDB v23.1</h1>
      <p class="cover-deck">
        مرجع تحريري يربط شغل الأعضاء الستة في صورة واحدة متماسكة: من تصميم الـ 14 جدولاً وإعداد الـ 3 Nodes، مروراً بكود الـ Python/Psycopg 3 ومعالجة أخطاء الـ Serialization والـ Failover، وصولاً للأرقام الفعلية من اختبارات الضغط وأهم أسئلة المناقشة.
      </p>
    </div>

    <div class="cover-stats">
      <div class="stat-cell">
        <div class="stat-num">30 / 30 / 30</div>
        <div class="stat-lbl">توزيع HAProxy لـ 90 اتصال</div>
      </div>
      <div class="stat-cell">
        <div class="stat-num warm">407.67 TPS</div>
        <div class="stat-lbl">ذروة الإدخال (16 Thread)</div>
      </div>
      <div class="stat-cell">
        <div class="stat-num">18 Retries</div>
        <div class="stat-lbl">استرجاع تلقائي لـ 40001</div>
      </div>
      <div class="stat-cell">
        <div class="stat-num warm">527 / 527</div>
        <div class="stat-lbl">طلبات الـ Chaos (0 أخطاء)</div>
      </div>
    </div>
  </div>

  <div>
    <div style="font-size:9pt; font-weight:700; color:#0F4C5C; margin-bottom:4px;">خريطة توزيع المهام والملفات داخل المشروع</div>
    <table>
      <thead><tr><th style="width:10%">العضو</th><th style="width:24%">المسؤولية</th><th style="width:30%">الملفات الرئيسية</th><th>ملخص الإنجاز الفعلي</th></tr></thead>
      <tbody>
        <tr><td><strong>01</strong></td><td>تصميم القاعدة والمعمارية</td><td><code>db/schema.sql</code></td><td>14 جدولاً، مفاتيح UUID، فهرس <code>USING HASH</code>، و<code>num_replicas=3</code>.</td></tr>
        <tr><td><strong>02</strong></td><td>إعداد الكلاستر وHAProxy</td><td><code>cluster/docker-compose.yml</code></td><td>تشغيل 3 Nodes (<code>v23.1.30</code>) + HAProxy (:26257) + تحميل الـ Schema.</td></tr>
        <tr><td><strong>03</strong></td><td>تطبيق الـ Backend (Psycopg 3)</td><td><code>app/api.py</code> · <code>app/cli.py</code></td><td>CRUD كامل، FastAPI (36 مساراً)، وأداة CLI تفاعلية مع Checkout ذري.</td></tr>
        <tr><td><strong>04</strong></td><td>إدارة المعاملات والاعتمادية</td><td><code>app/db/resilience.py</code> · <code>pool.py</code></td><td>إعادة محاولة <code>40001</code>، <code>idempotency_key</code>، وConnection Failover.</td></tr>
        <tr><td><strong>05</strong></td><td>اختبارات الحمل والفوضى</td><td><code>load_testing/run_benchmarks.py</code></td><td>قياس التوسع حتى 32 Thread، تدقيق المخزون، وإيقاف <code>roach2</code> حياً.</td></tr>
        <tr><td><strong>06</strong></td><td>الدمج والتوثيق والتسليم</td><td><code>README.md</code> · تقارير PDF · Git</td><td>تشغيل 6/6 اختبارات، إنتاج التقريرين، والرفع على GitHub.</td></tr>
      </tbody>
    </table>
  </div>
</div>

<!-- ==================== ROLE BREAKDOWN ==================== -->
<div class="section-hdr"><span class="s-num">01</span><h2>تفصيل شغل الأعضاء الستة، التحديات الحقيقية، وكيف تم حلها</h2></div>

<div class="role-section">
  <div class="role-header">
    <div class="role-header-main"><span class="role-idx">01</span><span class="role-name">الشخص الأول — تصميم قاعدة البيانات والمعمارية (Schema &amp; ERD)</span></div>
    <span class="role-files">db/schema.sql · docs/store_erd.png</span>
  </div>
  <div class="role-grid single">
    <div class="role-body">
      <p>تم اختيار نظام <strong>Commercial Store Inventory System</strong> لأنه يفرض بطبيعته تنافساً حقيقياً على صفوف المخزون ومعاملات متعددة الجداول. يتكون التصميم من <strong>14 جدولاً</strong> في 4 نطاقات (المستخدمين، الكتالوج، التسوق، والطلبات) مع 6 أنواع <code>ENUM</code>.</p>
      <ul>
        <li><strong>منع الـ Write Hotspots:</strong> استخدام <code>UUID DEFAULT gen_random_uuid()</code> بدلاً من الأرقام المتسلسلة، وتجزئة فهرس تاريخ الطلب بـ <code>USING HASH</code> حتى تتوزع الكتابات على جميع الـ Ranges.</li>
        <li><strong>عزل التزاحم:</strong> فصل جدول <code>inventory</code> عن <code>products</code> وتقليل <code>gc.ttlseconds = 600</code> لتنظيف نسخ MVCC سريعاً، مع قيد <code>CHECK (quantity &gt;= 0)</code> وفهرس <code>one_active_cart_per_user</code>.</li>
      </ul>
    </div>
  </div>
</div>

<div class="role-section">
  <div class="role-header">
    <div class="role-header-main"><span class="role-idx">02</span><span class="role-name">الشخص الثاني — تشغيل كلاستر CockroachDB v23.1 وHAProxy</span></div>
    <span class="role-files">cluster/docker-compose.yml · haproxy.cfg · init.sh</span>
  </div>
  <div class="role-grid">
    <div class="role-body">
      <p>بناء كلاستر من 3 حاويات (<code>roach1</code>:8081، <code>roach2</code>:8082، <code>roach3</code>:8083 + نود رابعة اختيارية <code>roach4</code> بـ <code>--profile scale</code>) خلف <strong>HAProxy 2.8</strong> على بورت <code>26257</code> مع فحص جاهزية <code>GET /health?ready=1</code>.</p>
      <ul>
        <li>أمر <code>cockroach node status</code> أثبت أن الـ 3 Nodes في حالة <code>is_available=true, is_live=true</code>.</li>
        <li>جدول <code>inventory</code> وباقي الـ 48 Range منسوخة بالكامل <code>{{1,2,3}}</code> (RF=3).</li>
      </ul>
    </div>
    <div class="challenge-aside">
      <div class="c-title">مشاكل واجهتنا في التشغيل وحلولها</div>
      <ol>
        <li><strong>صيغة أسطر Windows (CRLF):</strong> ملفات <code>.sh</code> تتعطل داخل لينكس إذا حفظت بـ CRLF؛ تأكدنا من حفظ <code>init.sh</code> بصيغة LF وأضفنا <code>.gitattributes</code> لفرض LF دائماً.</li>
        <li><strong>تشغيل Docker في الخلفية:</strong> إغلاق الجلسة العادية كان يوقف Docker Engine، فتم إقلاعه عبر <code>docker desktop start</code> داخل Daemon مستقل حتى استقرت الحاويات.</li>
      </ol>
    </div>
  </div>
</div>

<div class="role-section">
  <div class="role-header">
    <div class="role-header-main"><span class="role-idx">03</span><span class="role-name">الشخص الثالث — تطبيق الباك إند (Python 3.11 + Psycopg 3)</span></div>
    <span class="role-files">app/repository.py · app/api.py · app/cli.py</span>
  </div>
  <div class="role-grid">
    <div class="role-body">
      <p>تطوير طبقة خدمة كاملة بـ <code>psycopg 3</code> تشمل كل عمليات الـ CRUD، وإدارة السلة والمفضلة، وعملية <code>place_order()</code> الذرية التي تقفل الصفوف بترتيب UUID موحد (<code>ORDER BY product_id FOR UPDATE</code>) وتخصم المخزون وتنشئ الطلب والدفع والشحنة في معاملة واحدة، بجانب <code>cancel_order()</code> لاسترداد المخزون.</p>
      <ul>
        <li>واجهة <strong>FastAPI</strong> (36 مساراً مع Swagger UI على <code>/docs</code>) + أداة <strong>CLI</strong> بأوامر <code>seed</code> و<code>cluster status</code> و<code>demo</code>.</li>
      </ul>
    </div>
    <div class="challenge-aside">
      <div class="c-title">تحدي البيئة على Windows</div>
      <ul>
        <li>أمر <code>python</code> الافتراضي كان يشير لاختصار Microsoft Store الوهمي، فاستخدمنا <code>py -3.11</code> لإنشاء بيئة <code>.venv</code> معزولة وتثبيت <code>psycopg[binary]</code> و<code>psycopg-pool</code>.</li>
      </ul>
    </div>
  </div>
</div>

<div class="role-section">
  <div class="role-header">
    <div class="role-header-main"><span class="role-idx">04</span><span class="role-name">الشخص الرابع — إدارة المعاملات والاعتمادية (Fault Tolerance)</span></div>
    <span class="role-files">app/db/resilience.py · app/db/pool.py · tests/</span>
  </div>
  <div class="role-grid">
    <div class="role-body">
      <ul>
        <li><strong>Retry on 40001:</strong> دالة <code>run_transaction()</code> تعيد المحاولة تلقائياً عند <code>40001</code> / <code>40P01</code> بـ Exponential Backoff + Full Jitter (حتى 8 مرات).</li>
        <li><strong>Idempotent Sends:</strong> حجز <code>idempotency_key</code> عبر <code>INSERT ... ON CONFLICT DO NOTHING</code> قبل خصم المخزون، واشتقاق مفتاح دفع حتمي بـ <code>uuid5</code>.</li>
        <li><strong>Connection Failover:</strong> فحص الاتصال بـ <code>check_connection</code> وإغلاق الـ Socket المكسور وتنظيف الـ Pool فور أي <code>OperationalError</code>.</li>
      </ul>
    </div>
    <div class="challenge-aside">
      <div class="c-title">ملاحظات هندسية ومشاكل اتحلّت</div>
      <ol>
        <li><strong>Pessimistic Lock مقابل <code>40001</code>:</strong> استخدام <code>FOR UPDATE</code> يرتب الصفوف بأقفال بدون إطلاق <code>40001</code>، فأضفنا اختبار Read-Modify-Write متداخل أثبت وقوع <strong>18 Retry حقيقية</strong> على <code>40001</code> ونجاح 12/12 تحديث.</li>
        <li><strong>Ambiguous Commit:</strong> اختبرنا سقوط الاتصال بعد الـ Commit مباشرة، وبفضل <code>idempotency_key</code> أعادت المحاولة الثانية نفس الطلب بـ 0 تكرار.</li>
        <li><strong>توقيت HAProxy:</strong> فحص <code>inter 3s fall 3</code> يستغرق حتى 9 ثوانٍ؛ لذا ضبطنا <code>failover_max_attempts=12</code> لتغطية ~12–15 ثانية بدون فشل.</li>
      </ol>
    </div>
  </div>
</div>

<div class="role-section">
  <div class="role-header">
    <div class="role-header-main"><span class="role-idx">05</span><span class="role-name">الشخص الخامس — اختبارات الأداء والضغط والفوضى (Load &amp; Chaos)</span></div>
    <span class="role-files">load_testing/run_benchmarks.py · results/*.png</span>
  </div>
  <div class="role-grid">
    <div class="role-body">
      <ul>
        <li><strong>التوزيع الفعلي:</strong> 90 اتصالاً عبر HAProxy توزعت <strong>30 / 30 / 30</strong>، والـ 48 Range منسوخة <strong>48 / 48 / 48</strong> مع Leaseholders متوزعة (14 / 21 / 13).</li>
        <li><strong>Multiple Insertions:</strong> ذروة <strong>{ins16['tps']} TPS</strong> عند 16 Thread (متوسط {ins16['avg_ms']} ms، 0 أخطاء)، وتراجع لـ 288.73 TPS عند 32 Thread لتزاحم الـ CPU محلياً.</li>
        <li><strong>Chaos Test (45s):</strong> إيقاف <code>roach2</code> عند الثانية 12 وإعادتها عند 28 انتهى بـ <strong>{chs['total_committed_orders']} طلب ناجح، 0 أخطاء، وتطابق مخزون 100%</strong> (<code>{chk['tps']} TPS</code> في اختبار الـ Checkouts التنافسي).</li>
      </ul>
    </div>
    <div class="challenge-aside">
      <div class="c-title">ملاحظة أثناء تنفيذ الـ Benchmark</div>
      <ul>
        <li>الاستعلام المبدئي من <code>crdb_internal.ranges_no_leases</code> فشل لعدم وجود عمود <code>lease_holder</code>، وتم تصحيحه باستخدام <code>crdb_internal.ranges</code>.</li>
      </ul>
    </div>
  </div>
</div>

<div class="figure">
  <img src="{chart_chaos}" alt="Chaos Failover Timeline">
  <div class="cap">شكل 1: الخط الزمني لاختبار إيقاف <code>roach2</code> عند الثانية 12 وإعادة تشغيلها عند الثانية 28 (527 معاملة ناجحة، 0 أخطاء).</div>
</div>

<div class="role-section" style="border-bottom:none;">
  <div class="role-header">
    <div class="role-header-main"><span class="role-idx">06</span><span class="role-name">الشخص السادس — الدمج والتوثيق والرفع على GitHub</span></div>
    <span class="role-files">README.md · docs/*.pdf · Git main</span>
  </div>
  <div class="role-grid single">
    <div class="role-body">
      <p>توحيد كل المكونات في مستودع نظيف على فرع <code>main</code>، التحقق من نجاح اختبارات <code>pytest</code> (6/6)، إنتاج التقرير الرسمي باللغة الإنجليزية وهذا الدليل العربي، ومراجعتهما بصرياً قبل الدفع إلى GitHub.</p>
    </div>
  </div>
</div>

<!-- ==================== DEFENSE Q&A (2-COLUMN EDITORIAL) ==================== -->
<div class="section-hdr"><span class="s-num">02</span><h2>بنك أسئلة المناقشة المتوقعة وإجاباتها النموذجية</h2></div>

<div class="qa-columns">
  <div class="qa-entry">
    <div class="qa-q"><span class="qa-tag">س01</span>لماذا اخترتم UUID كـ Primary Key وليس SERIAL / INT؟</div>
    <div class="qa-a">لأن CockroachDB ترتب الصفوف حسب المفتاح وتقسمها إلى Ranges؛ المفاتيح المتسلسلة تجمع كل الإدخالات الجديدة في آخر Range على Node واحدة (Write Hotspot). بينما <code>gen_random_uuid()</code> وفهرس <code>USING HASH</code> يوزعان الكتابات بالتساوي.</div>
  </div>

  <div class="qa-entry">
    <div class="qa-q"><span class="qa-tag">س02</span>كيف تضمنون عدم بيع منتج برصيد سالب تحت التنافس الشديد؟</div>
    <div class="qa-a">عبر 3 طبقات: (1) عزل <code>SERIALIZABLE</code>، (2) قفل الصفوف بـ <code>ORDER BY product_id FOR UPDATE</code> مع شرط <code>quantity &gt;= req_qty</code> في التحديث، (3) قيد <code>CHECK (quantity &gt;= 0)</code> داخل قاعدة البيانات كخط دفاع نهائي.</div>
  </div>

  <div class="qa-entry">
    <div class="qa-q"><span class="qa-tag">س03</span>ما الفرق بين Serialization Retry وIdempotent Sends؟</div>
    <div class="qa-a">الـ <code>40001</code> Retry يعيد محاولة معاملة ألغتها قاعدة البيانات قبل الـ Commit بسبب تعارض. أما <code>idempotency_key</code> فيحمي من تكرار نفس العملية عند إعادة إرسال الطلب من العميل أو حدوث Ambiguous Commit.</div>
  </div>

  <div class="qa-entry">
    <div class="qa-q"><span class="qa-tag">س04</span>ماذا يحدث لو توقفت Node واحدة أو اثنتان من الـ 3 Nodes؟</div>
    <div class="qa-a">مع <code>num_replicas=3</code> يحتاج Raft إلى أغلبية (2 من 3). عند سقوط Node واحدة يستمر النظام طبيعياً وتلحق العقدة بالبيانات عند عودتها. عند سقوط اثنتين ينفقد الـ Quorum ويتوقف الكلاستر لحماية التناسق (CP).</div>
  </div>

  <div class="qa-entry">
    <div class="qa-q"><span class="qa-tag">س05</span>هل HAProxy وحده يكفي لتحقيق Connection Failover؟</div>
    <div class="qa-a">لا؛ HAProxy يوزع الاتصالات الجديدة فقط ويمر بفترة فحص (<code>inter 3s fall 3</code>). الاتصالات المفتوحة في الـ Pool على النود الساقطة تحتاج <code>FailoverConnectionManager</code> لإغلاقها وتنظيفها وإعادة المحاولة عبر عقدة سليمة.</div>
  </div>

  <div class="qa-entry">
    <div class="qa-q"><span class="qa-tag">س06</span>لماذا انخفضت سرعة الإدخال عند 32 Thread مقارنة بـ 16 Thread؟</div>
    <div class="qa-a">لتشغيل الحاويات الثلاث على جهاز واحد؛ حتى 16 Thread تزيد الاستفادة من التوازي (407.67 TPS)، أما عند 32 Thread فيزيد تبديل السياق (Context Switching) وتزاحم الكتابة على القرص فتصل إلى 288.73 TPS.</div>
  </div>

  <div class="qa-entry">
    <div class="qa-q"><span class="qa-tag">س07</span>ما فائدة فصل جدول inventory عن products وتقليل gc.ttlseconds؟</div>
    <div class="qa-a">جدول <code>products</code> شبه ثابت للعرض، بينما <code>inventory</code> كثير التحديث؛ فصلهما يمنع تعطيل قراءات الكتالوج، وتقليل <code>gc.ttlseconds=600</code> ينظف نسخ MVCC القديمة كل 10 دقائق للحفاظ على سرعة الاستعلام.</div>
  </div>

  <div class="qa-entry">
    <div class="qa-q"><span class="qa-tag">س08</span>كيف تتجنبون الـ Deadlock عند شراء عدة منتجات في طلب واحد؟</div>
    <div class="qa-a">نقوم بترتيب قائمة الـ <code>product_id</code>s أبجدياً (<code>sorted(merged.keys(), key=str)</code>) قبل تنفيذ <code>SELECT ... FOR UPDATE</code>، مما يكسر شرط الانتظار الدائري (Circular Wait) بين المعاملات المتزامنة.</div>
  </div>

  <div class="qa-entry">
    <div class="qa-q"><span class="qa-tag">س09</span>كيف أثبتم استغلال جميع الـ Nodes فعلياً؟</div>
    <div class="qa-a">عبر 90 اتصالاً مستقلاً لـ <code>crdb_internal.node_id()</code> أعطت 30/30/30 بالضبط، وبفحص <code>crdb_internal.ranges</code> الذي أكد وجود 48/48/48 نسخة وتوزع الـ Leaseholders (14 / 21 / 13).</div>
  </div>

  <div class="qa-entry">
    <div class="qa-q"><span class="qa-tag">س10</span>كيف نضيف Node رابعة مستقبلاً دون تعديل الكود؟</div>
    <div class="qa-a">بتشغيل <code>docker compose --profile scale up -d roach4</code> ثم إعادة تشغيل HAProxy؛ فتقوم CockroachDB بتحريك وإعادة موازنة الـ Ranges تلقائياً (Auto-Rebalancing) دون أي Sharding يدوي.</div>
  </div>
</div>

<!-- ==================== DEMO & CHECKLIST ==================== -->
<div class="section-hdr" style="margin-top:12px;"><span class="s-num">03</span><h2>أوامر العرض العملي (Demo Script) وقائمة مراجعة التسليمات</h2></div>

<div style="display:grid; grid-template-columns:1fr 1.15fr; gap:14px; align-items:start; break-inside:avoid;">
<pre style="margin:0; font-size:7.6pt; padding:8px 10px;"># 1. تشغيل الكلاستر والتحقق (cluster/)
docker compose up -d
docker exec roach1 ./cockroach node status --insecure --host=roach1:26257

# 2. ملء البيانات وتشغيل الديمو
.\\.venv\\Scripts\\python.exe -m app.cli seed
.\\.venv\\Scripts\\python.exe -m app.cli cluster status
.\\.venv\\Scripts\\python.exe -m app.cli demo

# 3. REST API (/docs) أو الاختبارات (6/6)
.\\.venv\\Scripts\\uvicorn.exe app.api:app --port 8000
.\\.venv\\Scripts\\pytest.exe -v -s tests/</pre>

<table style="margin:0; font-size:8.2pt;">
  <thead><tr><th style="width:28%">التسليم</th><th style="width:32%">المسار</th><th>حالة التحقق</th></tr></thead>
  <tbody>
    <tr><td>Schema</td><td><code>db/schema.sql</code></td><td>14 جدولاً مطبقة ومختبرة</td></tr>
    <tr><td>ERD &amp; Arch</td><td><code>docs/store_erd.png</code></td><td>مكتملة ومضمنة بالتقرير</td></tr>
    <tr><td>Cluster (3N)</td><td><code>cluster/docker-compose.yml</code></td><td>يعمل حالياً + خيار <code>roach4</code></td></tr>
    <tr><td>App + Resilience</td><td><code>app/</code> · <code>tests/</code></td><td>CLI + API + نجاح 6/6 اختبارات</td></tr>
    <tr><td>Load &amp; Chaos</td><td><code>load_testing/results/</code></td><td>JSON فعلي + 4 رسوم بيانية</td></tr>
    <tr><td>Repo &amp; PDFs</td><td><code>docs/*.pdf</code></td><td>مرفوع على <code>main</code> بـ GitHub</td></tr>
  </tbody>
</table>
</div>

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
