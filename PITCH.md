# Pitch — FinTech Systems

**One-liner:** The three systems that move money — an exchange matching
engine, a real-time fraud monitor, and an AML case manager — rebuilt as
small, readable, runnable Python models with live demos and tests.

## Why this exists

Most people in finance use these systems every day without ever seeing
the logic inside them. This repo opens the box:

- An order book is not magic: it is price–time priority, partial fills and
  a trade tape. Here it is in ~200 lines, with a live dashboard.
- Fraud monitoring starts as rules an analyst can explain: velocity,
  impossible travel, amount vs. the account's own baseline.
- AML detection starts as graph patterns: money going in circles, mules
  fanning in and out, transfers sliced just under a reporting threshold.

Each system is deterministic and seeded, so a demo shows the *same*
catches every time — and each ships with tests proving the rules fire on
fraud and stay quiet on normal behaviour.

## Who it is for

- Finance students and CFA/FRM candidates who want infrastructure
  intuition, not just formulas.
- Junior quants / fintech engineers preparing for interviews on market
  microstructure, payments risk or financial crime.
- Instructors who need runnable, dependency-free teaching models.

## Draft forum posts (drafts only — nothing has been posted)

### Reddit (r/algotrading / r/fintech) — draft

> I rebuilt the three systems that move money as small Python models:
> a price–time-priority matching engine with a live order-book
> dashboard, a streaming fraud monitor (velocity / impossible-travel /
> amount-anomaly rules), and an AML detector that finds circular flows,
> mule fan-in/fan-out and structuring in a transaction graph. All
> stdlib-only, all synthetic data, 36 tests. The AML part was the
> surprise: a naive cycle finder drowns in false positives until you
> require the amounts around a loop to be roughly conserved. Repo in
> comments — feedback on the detection logic welcome.

### LinkedIn — draft

> What does an exchange matching engine actually *do*? I built one —
> plus a real-time fraud monitor and an AML case manager — as readable
> Python models with a live dashboard and tests. Three lessons: price
> priority beats time priority; a fraud rule is only as good as its
> false-positive rate on normal customers; and money going in a circle
> is only suspicious when the amounts survive the trip. Open source,
> synthetic data throughout.

### X / Twitter — draft

> Built the 3 systems that move money as one Python repo: matching
> engine (price–time priority, live book), fraud monitor (velocity /
> geo-impossibility / amount anomaly), AML graph detector (circles,
> mule fans, structuring). Stdlib only, 36 tests, seeded demos.
