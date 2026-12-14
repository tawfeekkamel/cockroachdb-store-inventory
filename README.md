# Commercial Store Inventory System — Distributed Database Systems (CockroachDB v23.1)

A fault-tolerant, distributed e-commerce & inventory backend built on a **3-node CockroachDB v23.1.30** cluster behind **HAProxy 2.8**, using **Python 3.11 + Psycopg 3 + FastAPI + Click/Rich**.

---

## Architecture Overview

```
Clients (REST API / Rich CLI / Load & Chaos Runner)
        │
        ▼
Python Application (app/api.py · app/cli.py)
  ├─ StoreRepository (app/repository.py)
  ├─ Transaction Resilience: 40001 Retry + Backoff/Jitter + Idempotency Keys (app/db/resilience.py)
  └─ FailoverConnectionManager + Health Check Pool (app/db/pool.py)
        │  SQL (pgwire) -> postgresql://root@localhost:26257/store?sslmode=disable
        ▼
HAProxy 2.8 Load Balancer (:26257 SQL · :8404 Stats · /health?ready=1)
        │
        ├──────────────┬──────────────┐
        ▼              ▼              ▼
    roach1 (:8081)  roach2 (:8082)  roach3 (:8083)   [+ optional roach4 :8084]
         ▲──── Raft Consensus (num_replicas = 3, quorum 2/3) ────▲
```

---

## Team Task Mapping (Persons 1–6)

| Role | Scope | Key Deliverables |
|---|---|---|
| **Person 1** | Database Design & Architecture | [`db/schema.sql`](db/schema.sql), [`docs/store_erd.png`](docs/store_erd.png), [`docs/architecture.png`](docs/architecture.png), [`docs/Database_Design_Report.pdf`](docs/Database_Design_Report.pdf) |
| **Person 2** | CockroachDB v23.1 Cluster & HAProxy Setup | [`cluster/docker-compose.yml`](cluster/docker-compose.yml), [`cluster/haproxy.cfg`](cluster/haproxy.cfg), [`cluster/init.sh`](cluster/init.sh), [`docs/CockroachDB_Setup_Report.pdf`](docs/CockroachDB_Setup_Report.pdf) |
| **Person 3** | Python Backend (Psycopg 3, REST API & CLI) | [`app/repository.py`](app/repository.py), [`app/models.py`](app/models.py), [`app/api.py`](app/api.py), [`app/cli.py`](app/cli.py), [`app/seed.py`](app/seed.py) |
| **Person 4** | Transaction Management & Fault Tolerance | [`app/db/resilience.py`](app/db/resilience.py), [`app/db/pool.py`](app/db/pool.py), [`tests/test_fault_tolerance.py`](tests/test_fault_tolerance.py) |
| **Person 5** | Load Testing, Stress Testing & Chaos Failover | [`load_testing/run_benchmarks.py`](load_testing/run_benchmarks.py), [`load_testing/generate_charts.py`](load_testing/generate_charts.py), [`load_testing/results/`](load_testing/results/) |
| **Person 6** | Integration, Documentation & Final Delivery | [`README.md`](README.md), [`docs/Final_Project_Report.pdf`](docs/Final_Project_Report.pdf), [`docs/Team_Summary_Guide.pdf`](docs/Team_Summary_Guide.pdf), GitHub-ready repo |

---

## Prerequisites

- **Docker Desktop** (with Docker Compose v2)
- **Python 3.11+**

---

## Quick Start

### 1. Start the CockroachDB v23.1 Cluster
```powershell
cd cluster
docker compose up -d
docker logs -f crdb-init   # wait until "Done." and 14 tables are listed
```

Verify cluster health:
```powershell
docker exec roach1 ./cockroach node status --insecure --host=roach1:26257
docker exec roach1 ./cockroach sql --insecure --host=haproxy:26257 -d store -e "SHOW TABLES"
```

Web consoles:
- CockroachDB Admin UI: `http://localhost:8081`, `8082`, `8083`
- HAProxy Stats Dashboard: `http://localhost:8404`

### 2. Setup Python Virtual Environment & Seed Sample Data
```powershell
cd ..
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m app.cli seed
```

### 3. Run the CLI or REST API

**CLI Walkthrough:**
```powershell
.\.venv\Scripts\python.exe -m app.cli cluster status
.\.venv\Scripts\python.exe -m app.cli products list
.\.venv\Scripts\python.exe -m app.cli demo
```

**FastAPI REST API:**
```powershell
.\.venv\Scripts\uvicorn.exe app.api:app --host 0.0.0.0 --port 8000
```
Interactive OpenAPI docs available at `http://localhost:8000/docs`.

---

## Running Tests & Benchmarks

### Automated Test Suite (CRUD + Fault Tolerance)
```powershell
.\.venv\Scripts\pytest.exe -v -s tests/
```
Includes:
- Full Store CRUD & Cart-to-Order Checkout + Order Cancellation lifecycle (`tests/test_crud_and_api.py`)
- 20-thread hot-stock race & real SQLSTATE `40001` retry verification (`tests/test_fault_tolerance.py`)
- Sequential, concurrent, and simulated ambiguous-commit `idempotency_key` replay tests
- Live node-failure test (`docker stop roach2` -> continued commits -> `docker start roach2` recovery)

### Load, Stress & Chaos Benchmarks
```powershell
.\.venv\Scripts\python.exe load_testing/run_benchmarks.py
.\.venv\Scripts\python.exe load_testing/generate_charts.py
```

### Measured Results Summary (Live 3-Node Cluster)

| Benchmark / Verification | Key Measured Result |
|---|---|
| **HAProxy Round-Robin (90 probes)** | Exact 30 / 30 / 30 split across Nodes 1, 2, 3 |
| **Raft Replicas (`store` DB, 48 ranges)** | 48 / 48 / 48 replicas (RF=3); Leaseholders: 14 / 21 / 13 |
| **Concurrent Insertions (16 workers, 300 rows)** | **407.67 TPS**, avg 37.01 ms, p95 49.30 ms, 0 errors |
| **ACID Checkouts w/ Hot Contention (240 tx, 16 workers)** | **51.90 TPS**, p95 727.01 ms, 0 stock/total mismatches |
| **Optimistic `40001` Contention Test (12 threads)** | 12/12 committed, **18 transparent serialization retries**, 0 lost updates |
| **Live Chaos Failover (45s w/ `docker stop roach2`)** | **527 committed orders**, **0 errors**, **100% stock conservation** |

---

## Final Deliverables Checklist

- [x] **Schema**: [`db/schema.sql`](db/schema.sql) (14 tables, 6 ENUMs, UUID PKs, hash-sharded `orders.order_date`, `num_replicas = 3`)
- [x] **ERD & Architecture**: [`docs/store_erd.png`](docs/store_erd.png), [`docs/store_erd.svg`](docs/store_erd.svg), [`docs/architecture.png`](docs/architecture.png)
- [x] **CockroachDB v23.1 Cluster**: [`cluster/docker-compose.yml`](cluster/docker-compose.yml) + HAProxy + `init.sh`
- [x] **Application + Fault Tolerance**: [`app/`](app/) + [`tests/`](tests/) (6/6 passing)
- [x] **Load & Chaos Testing**: [`load_testing/`](load_testing/) + 4 PNG charts
- [x] **Technical Submission Report**: [`docs/Final_Project_Report.pdf`](docs/Final_Project_Report.pdf)
- [x] **Team Arabic Summary & Defense Guide**: [`docs/Team_Summary_Guide.pdf`](docs/Team_Summary_Guide.pdf)
