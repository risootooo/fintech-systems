"""Real-time transaction fraud monitor.

A rule engine that scores a stream of card/payment transactions as they
arrive and raises alerts with human-readable reasons. Three rules:

* **Velocity** -- too many transactions from one account inside a short
  window (classic card-testing / stolen-card burst behaviour).
* **Geo-impossibility** -- consecutive transactions whose locations imply
  the card travelled faster than any commercial flight (physically
  impossible without cloning or credential theft).
* **Amount anomaly** -- a transaction far above the account's own rolling
  baseline (the account's history defines "normal", not a global cap).

The transaction generator is seeded and entirely synthetic: it models
normal spending plus a few injected fraud patterns, all labelled, so the
monitor can be demonstrated and tested end to end without real data.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

# A small gazetteer of plausible card-present locations (lat, lon).
CITIES: dict[str, tuple[float, float]] = {
    "New York": (40.7128, -74.0060),
    "Chicago": (41.8781, -87.6298),
    "Los Angeles": (34.0522, -118.2437),
    "London": (51.5074, -0.1278),
    "Dubai": (25.2048, 55.2708),
    "Mumbai": (19.0760, 72.8777),
    "Delhi": (28.6139, 77.2090),
    "Singapore": (1.3521, 103.8198),
    "Sydney": (-33.8688, 151.2093),
}

MERCHANTS = ["grocery", "fuel", "coffee", "pharmacy", "online-retail",
             "restaurant", "transit", "electronics", "airline", "hotel"]


def haversine_km(a: str, b: str) -> float:
    lat1, lon1 = CITIES[a]
    lat2, lon2 = CITIES[b]
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlmb = math.radians(lon2 - lon1)
    h = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlmb / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


@dataclass(frozen=True)
class Transaction:
    txn_id: int
    account: str
    amount: float
    timestamp: datetime
    city: str
    merchant: str
    synthetic: bool = True

    def to_dict(self) -> dict:
        return {
            "txn_id": self.txn_id, "account": self.account,
            "amount": self.amount, "timestamp": self.timestamp.isoformat(),
            "city": self.city, "merchant": self.merchant,
            "synthetic": self.synthetic,
        }


@dataclass(frozen=True)
class Alert:
    txn_id: int
    account: str
    rule: str
    reason: str
    timestamp: datetime

    def to_dict(self) -> dict:
        return {
            "txn_id": self.txn_id, "account": self.account, "rule": self.rule,
            "reason": self.reason, "timestamp": self.timestamp.isoformat(),
        }


@dataclass
class FraudMonitor:
    """Streaming rule engine. Feed transactions in timestamp order."""

    velocity_max: int = 5            # transactions allowed inside the window
    velocity_window_seconds: int = 600   # 10 minutes
    max_speed_kmh: float = 900.0     # faster than any airliner with check-in
    anomaly_multiplier: float = 5.0  # x the account's rolling mean
    anomaly_min_history: int = 5     # baseline needs this many prior txns

    _history: dict[str, list[Transaction]] = field(default_factory=dict)
    alerts: list[Alert] = field(default_factory=list)
    processed: int = 0

    def process(self, txn: Transaction) -> list[Alert]:
        """Score one transaction; returns any alerts it raised."""
        history = self._history.setdefault(txn.account, [])
        raised: list[Alert] = []

        # --- velocity -------------------------------------------------
        window_start = txn.timestamp - timedelta(seconds=self.velocity_window_seconds)
        recent = [t for t in history if t.timestamp >= window_start]
        if len(recent) + 1 > self.velocity_max:
            raised.append(Alert(
                txn.txn_id, txn.account, "velocity",
                f"{len(recent) + 1} transactions within "
                f"{self.velocity_window_seconds // 60} minutes "
                f"(limit {self.velocity_max})",
                txn.timestamp))

        # --- geo-impossibility ---------------------------------------
        if history:
            prev = history[-1]
            if prev.city != txn.city:
                dist = haversine_km(prev.city, txn.city)
                hours = (txn.timestamp - prev.timestamp).total_seconds() / 3600.0
                if hours <= 0:
                    speed = float("inf")
                else:
                    speed = dist / hours
                if speed > self.max_speed_kmh:
                    raised.append(Alert(
                        txn.txn_id, txn.account, "geo_impossibility",
                        f"{prev.city} -> {txn.city} is {dist:,.0f} km in "
                        f"{hours * 60:.0f} minutes (implied {speed:,.0f} km/h, "
                        f"limit {self.max_speed_kmh:,.0f} km/h)",
                        txn.timestamp))

        # --- amount anomaly ------------------------------------------
        if len(history) >= self.anomaly_min_history:
            mean = sum(t.amount for t in history) / len(history)
            if txn.amount > self.anomaly_multiplier * mean:
                raised.append(Alert(
                    txn.txn_id, txn.account, "amount_anomaly",
                    f"amount {txn.amount:,.2f} is {txn.amount / mean:.1f}x the "
                    f"account's rolling average of {mean:,.2f} over "
                    f"{len(history)} prior transactions "
                    f"(limit {self.anomaly_multiplier:.0f}x)",
                    txn.timestamp))

        history.append(txn)
        self.alerts.extend(raised)
        self.processed += 1
        return raised

    def process_stream(self, txns) -> list[Alert]:
        out: list[Alert] = []
        for txn in txns:
            out.extend(self.process(txn))
        return out

    def summary(self) -> dict:
        by_rule: dict[str, int] = {}
        for a in self.alerts:
            by_rule[a.rule] = by_rule.get(a.rule, 0) + 1
        return {
            "transactions_processed": self.processed,
            "alerts": len(self.alerts),
            "alerts_by_rule": by_rule,
            "accounts_watched": len(self._history),
        }


class TransactionGenerator:
    """Seeded synthetic transaction stream with injected fraud patterns.

    Normal accounts spend near home with modest amounts. With
    ``inject_fraud=True`` (default) the stream also contains, in order:
    a velocity burst, a geo-impossible jump, and a large amount anomaly --
    each labelled in the returned ``injected`` list so demos can show
    exactly what the monitor should catch.
    """

    def __init__(self, seed: int = 42, accounts: int = 6,
                 start: datetime | None = None) -> None:
        self.rng = random.Random(seed)
        self.start = start or datetime(2026, 1, 5, 9, 0, tzinfo=timezone.utc)
        self.homes = {
            f"acct-{i + 1:03d}": city
            for i, city in enumerate(
                self.rng.choices(list(CITIES), k=accounts))
        }
        self.injected: list[dict] = []

    def generate(self, count: int = 300, inject_fraud: bool = True) -> list[Transaction]:
        rng = self.rng
        txns: list[Transaction] = []
        clocks = {a: self.start + timedelta(minutes=rng.randint(0, 240))
                  for a in self.homes}
        tid = 0

        def emit(account: str, amount: float, city: str, when: datetime,
                 merchant: str | None = None) -> Transaction:
            nonlocal tid
            tid += 1
            return Transaction(tid, account, round(amount, 2), when, city,
                               merchant or rng.choice(MERCHANTS))

        # Normal flow.
        for _ in range(count):
            account = rng.choice(list(self.homes))
            clocks[account] += timedelta(minutes=rng.randint(20, 600))
            amount = max(2.0, rng.gauss(60, 35))
            txns.append(emit(account, amount, self.homes[account], clocks[account]))

        if inject_fraud:
            victim = next(iter(self.homes))
            t0 = self.start + timedelta(days=1, hours=2)

            # 1. Velocity burst: 7 small test charges inside 3 minutes.
            burst = [emit(victim, rng.uniform(1, 4), self.homes[victim],
                          t0 + timedelta(seconds=25 * i), "online-retail")
                     for i in range(7)]
            self.injected.append({"pattern": "velocity", "account": victim,
                                  "txn_ids": [t.txn_id for t in burst]})
            txns.extend(burst)

            # 2. Geo-impossibility: home city, then a far city 30 min later.
            far = max(CITIES, key=lambda c: haversine_km(self.homes[victim], c))
            jump = [emit(victim, 240.0, self.homes[victim], t0 + timedelta(hours=3)),
                    emit(victim, 890.0, far, t0 + timedelta(hours=3, minutes=30),
                         "electronics")]
            self.injected.append({"pattern": "geo_impossibility", "account": victim,
                                  "txn_ids": [t.txn_id for t in jump]})
            txns.extend(jump)

            # 3. Amount anomaly: a charge ~50x the victim's normal spend.
            spike_time = t0 + timedelta(hours=6)
            spike = emit(victim, 4200.0, self.homes[victim], spike_time, "electronics")
            self.injected.append({"pattern": "amount_anomaly", "account": victim,
                                  "txn_ids": [spike.txn_id]})
            txns.append(spike)

        txns.sort(key=lambda t: (t.timestamp, t.txn_id))
        return txns
