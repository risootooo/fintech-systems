"""Tests for the fraud monitor's three rules, firing and not firing."""

from datetime import datetime, timedelta, timezone

from fintech_systems.fraud_monitor import FraudMonitor, Transaction, TransactionGenerator

T0 = datetime(2026, 1, 5, 9, 0, tzinfo=timezone.utc)
_id = [0]


def txn(account, amount, city, when, merchant="grocery"):
    _id[0] += 1
    return Transaction(_id[0], account, amount, when, city, merchant)


def rules(alerts):
    return [a.rule for a in alerts]


# --------------------------------------------------------------- velocity

def test_velocity_fires_on_burst():
    m = FraudMonitor()
    alerts = []
    for i in range(7):
        alerts += m.process(txn("a1", 3.0, "New York", T0 + timedelta(seconds=30 * i)))
    assert "velocity" in rules(alerts)


def test_velocity_does_not_fire_on_normal_spacing():
    m = FraudMonitor()
    alerts = []
    for i in range(7):
        alerts += m.process(txn("a1", 40.0, "New York", T0 + timedelta(hours=3 * i)))
    assert "velocity" not in rules(alerts)


# -------------------------------------------------------- geo-impossibility

def test_geo_impossibility_fires_on_transatlantic_jump():
    m = FraudMonitor()
    m.process(txn("a1", 50.0, "New York", T0))
    alerts = m.process(txn("a1", 300.0, "London", T0 + timedelta(minutes=30)))
    assert "geo_impossibility" in rules(alerts)


def test_geo_does_not_fire_on_plausible_travel():
    m = FraudMonitor()
    m.process(txn("a1", 50.0, "New York", T0))
    # New York -> Chicago is ~1,150 km; 3 hours is a plausible flight + taxi.
    alerts = m.process(txn("a1", 60.0, "Chicago", T0 + timedelta(hours=3)))
    assert "geo_impossibility" not in rules(alerts)


def test_geo_does_not_fire_same_city():
    m = FraudMonitor()
    m.process(txn("a1", 50.0, "Mumbai", T0))
    alerts = m.process(txn("a1", 60.0, "Mumbai", T0 + timedelta(minutes=5)))
    assert alerts == []


# ----------------------------------------------------------- amount anomaly

def baseline(m, account="a1", n=8):
    for i in range(n):
        m.process(txn(account, 100.0, "Delhi", T0 + timedelta(hours=5 * i)))


def test_amount_anomaly_fires_on_spike():
    m = FraudMonitor()
    baseline(m)
    alerts = m.process(txn("a1", 4_000.0, "Delhi", T0 + timedelta(days=3)))
    assert "amount_anomaly" in rules(alerts)


def test_amount_anomaly_does_not_fire_on_normal_amount():
    m = FraudMonitor()
    baseline(m)
    alerts = m.process(txn("a1", 130.0, "Delhi", T0 + timedelta(days=3)))
    assert "amount_anomaly" not in rules(alerts)


def test_amount_anomaly_needs_a_baseline_first():
    m = FraudMonitor()
    # A brand-new account's first large purchase is not, by itself, an anomaly.
    alerts = m.process(txn("new", 9_000.0, "Delhi", T0))
    assert alerts == []


# -------------------------------------------------------------- end to end

def test_demo_stream_catches_all_three_injected_patterns():
    gen = TransactionGenerator(seed=42)
    txns = gen.generate(count=300)
    monitor = FraudMonitor()
    monitor.process_stream(txns)
    summary = monitor.summary()
    assert summary["transactions_processed"] == len(txns)
    for rule in ("velocity", "geo_impossibility", "amount_anomaly"):
        assert summary["alerts_by_rule"].get(rule, 0) >= 1, rule
    # The flagged transactions include the injected ones.
    flagged = {a.txn_id for a in monitor.alerts}
    injected_ids = {tid for p in gen.injected for tid in p["txn_ids"]}
    assert flagged & injected_ids
