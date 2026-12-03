# FinTech Systems

Three working models of the core systems that move money — built to learn
how financial infrastructure actually works, and to demo it live.

| System | What it models | Run it |
|---|---|---|
| **Stock Exchange Matching Engine** | An order book with price–time priority | `python -m fintech_systems exchange` |
| **Real-Time Transaction Fraud Monitor** | A rule engine scoring a payment stream | `python -m fintech_systems fraud` |
| **AML Case Manager** | Graph-based laundering-pattern detection | `python -m fintech_systems aml` |

Pure Python 3.12 standard library — no dependencies, no servers to install.

> **Honest limits.** Every transaction, order and account in this repo is
> **synthetic** (seeded, reproducible, and labelled as such in the data
> itself). Nothing connects to a real exchange, card network or bank.
> These are educational models of the *logic* of these systems, not
> production infrastructure: a real matching engine is a latency-critical
> distributed system, and real fraud/AML platforms add ML models, case
> workflows and regulatory reporting on top of rules like these.

---

## 1. Stock Exchange Matching Engine (flagship)

`fintech_systems/matching_engine.py`

A single-instrument order book with strict **price–time priority**:

- Better prices match first (highest bid / lowest ask); at the same price,
  the earliest arrival matches first.
- **Limit** orders rest in the book for any unfilled remainder.
- **Market** orders are immediate-or-cancel — they sweep as many price
  levels as needed and any remainder is cancelled, never rested.
- Partial fills, cancellations, and a full trade tape. Trades print at the
  **maker's** price (the resting order), as on real exchanges.
- A deterministic, seeded order-flow simulator (random-walk mid price,
  clustered limit orders, occasional market orders and cancels), so any
  run can be reproduced exactly.

```bash
python -m fintech_systems exchange --steps 1000 --seed 42
# orders submitted : 928 (limit 842, market 86, cancel attempts 72)
# trades executed  : 765  volume 19285  VWAP 100.1586  last 100.65
# book now         : best bid 100.55 / best ask 100.65 (spread 0.1), 78 resting
```

### Live dashboard

```bash
python server.py --port 8000
# -> http://127.0.0.1:8000  (dashboard)
# -> /api/book  /api/trades  /api/stats  (JSON)
```

A background thread keeps feeding the engine simulated flow; the dashboard
page polls the JSON API and renders the live book and trade tape.

## 2. Real-Time Transaction Fraud Monitor

`fintech_systems/fraud_monitor.py`

A streaming rule engine. Each transaction is scored against the account's
own history as it arrives; alerts carry human-readable reasons.

| Rule | Logic |
|---|---|
| **Velocity** | More than 5 transactions inside 10 minutes |
| **Geo-impossibility** | Consecutive locations implying travel faster than 900 km/h |
| **Amount anomaly** | Amount over 5× the account's rolling average (needs ≥5 prior transactions) |

The seeded generator models six accounts' normal spending and injects one
of each fraud pattern, so you can watch the monitor catch them:

```bash
python -m fintech_systems fraud --count 300 --seed 42
# 310 transactions -> 7 alerts: velocity 2, geo-impossibility 2, amount anomaly 3
# e.g. "Mumbai -> Los Angeles is 13,991 km in 30 minutes (implied 27,982 km/h)"
```

## 3. AML Case Manager

`fintech_systems/aml.py`

Builds a directed transaction graph (pure stdlib — no graph database) and
runs three classic laundering detections. Each hit becomes a **case** with
the accounts, amounts and transfer-level evidence, exportable for an
analyst's file.

| Pattern | Logic |
|---|---|
| **Circular flow** | A cycle in the graph whose legs carry comparable amounts (smallest leg ≥ ½ the largest — funds are roughly conserved around a real ring); the case reports the path and the bottleneck amount |
| **Fan-in / fan-out** | ≥8 distinct senders into one account (collector) or ≥8 distinct receivers from one account (distributor) — the mule signature |
| **Structuring** | ≥5 transfers from one sender in the 9,000–10,000 band (just below the 10,000 reporting threshold) inside 24 hours |

```bash
python -m fintech_systems aml --seed 42 \
    --report-md examples/aml_case_report.md \
    --report-json examples/aml_case_report.json
# 199 synthetic transfers, 76 accounts -> 8 cases
# including the planted ring (bottleneck 46,600), a 10-sender collector
# (33,881.98) and a structuring run of 57,404.04 in sub-threshold transfers
```

The synthetic network plants one pattern of each kind among sparse
background traffic. The detector also surfaces a few small background
cycles — that is realistic: detection produces *candidates*, and an
analyst triages them. The planted ring is identifiable by its amount,
two orders of magnitude above the background candidates.

Sample output: [`examples/aml_case_report.md`](examples/aml_case_report.md) ·
[`examples/aml_case_report.json`](examples/aml_case_report.json)

---

## Tests

```bash
python -m pytest tests/ -q     # 36 passed
```

Coverage includes price priority beating time priority (and vice versa),
partial-fill arithmetic on both sides, market orders sweeping three
levels, cancel semantics, each fraud rule firing *and* staying quiet on
normal flow, each AML pattern firing *and* staying quiet on benign
graphs, and end-to-end runs of both generators.

## Project layout

```
fintech_systems/
    matching_engine.py   order book, engine, seeded simulator
    fraud_monitor.py     transaction generator + rule engine
    aml.py               transaction graph, detectors, case export
    cli.py               `python -m fintech_systems exchange|fraud|aml|all`
server.py                live dashboard + JSON API for the matching engine
tests/                   36 pytest tests
examples/                a generated AML case report (Markdown + JSON)
```

## Licence

MIT — see `LICENSE`. Not financial advice; an educational model.
