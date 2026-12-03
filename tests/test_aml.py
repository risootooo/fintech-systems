"""Tests for the AML detector's three patterns."""

import json
from datetime import datetime, timedelta, timezone

from fintech_systems.aml import (
    AMLDetector, SyntheticNetwork, TransactionGraph, Transfer,
    cases_to_json, cases_to_markdown,
)

T0 = datetime(2026, 1, 5, 9, 0, tzinfo=timezone.utc)
_id = [0]


def xfer(sender, receiver, amount, when=None):
    _id[0] += 1
    return Transfer(_id[0], sender, receiver, amount, when or T0)


def graph_of(transfers):
    g = TransactionGraph()
    g.add_many(transfers)
    return g


def patterns(cases):
    return [c.pattern for c in cases]


# ------------------------------------------------------------ circular flow

def test_circular_flow_detected_with_path_and_bottleneck():
    g = graph_of([
        xfer("a", "b", 50_000), xfer("b", "c", 49_000), xfer("c", "a", 48_500),
        xfer("a", "d", 300), xfer("d", "e", 200),
    ])
    cases = AMLDetector(g).detect_circular_flows()
    assert len(cases) == 1
    case = cases[0]
    assert set(case.accounts) == {"a", "b", "c"}
    assert case.total_amount == 48_500  # smallest leg = bottleneck
    assert "a" in case.summary and "b" in case.summary


def test_no_circular_flow_in_acyclic_graph():
    g = graph_of([
        xfer("a", "b", 100), xfer("b", "c", 100), xfer("a", "c", 50),
        xfer("c", "d", 75),
    ])
    assert AMLDetector(g).detect_circular_flows() == []


def test_two_node_ping_pong_is_not_a_circular_case():
    g = graph_of([xfer("a", "b", 1_000), xfer("b", "a", 1_000)])
    assert AMLDetector(g).detect_circular_flows() == []


def test_cycle_with_inconsistent_amounts_is_noise_not_a_case():
    # A loop whose legs differ by 50x is random payment noise, not funds
    # being pushed around a ring: amounts are not conserved.
    g = graph_of([
        xfer("a", "b", 100), xfer("b", "c", 5_000), xfer("c", "a", 120),
    ])
    assert AMLDetector(g).detect_circular_flows() == []


# -------------------------------------------------------------- fan in / out

def test_fan_in_detected():
    transfers = [xfer(f"mule-{i}", "collector", 2_500) for i in range(9)]
    transfers.append(xfer("person-1", "person-2", 120))
    cases = AMLDetector(graph_of(transfers)).detect_fan_patterns()
    fan_in = [c for c in cases if c.pattern == "fan_in"]
    assert len(fan_in) == 1
    assert fan_in[0].accounts[0] == "collector"
    assert fan_in[0].total_amount == 9 * 2_500


def test_fan_out_detected():
    transfers = [xfer("distributor", f"drop-{i}", 1_800) for i in range(9)]
    cases = AMLDetector(graph_of(transfers)).detect_fan_patterns()
    fan_out = [c for c in cases if c.pattern == "fan_out"]
    assert len(fan_out) == 1
    assert fan_out[0].accounts[0] == "distributor"


def test_ordinary_account_below_fan_threshold_is_quiet():
    transfers = [xfer(f"friend-{i}", "person", 80) for i in range(4)]
    transfers += [xfer("person", f"shop-{i}", 60) for i in range(3)]
    assert AMLDetector(graph_of(transfers)).detect_fan_patterns() == []


# -------------------------------------------------------------- structuring

def test_structuring_detected_just_below_threshold():
    transfers = [
        xfer("smurf", "vendor", 9_500, T0 + timedelta(minutes=30 * i))
        for i in range(6)
    ]
    cases = AMLDetector(graph_of(transfers)).detect_structuring()
    assert len(cases) == 1
    assert cases[0].accounts == ["smurf"]
    assert cases[0].total_amount == 6 * 9_500
    assert len(cases[0].evidence) == 6


def test_structuring_not_fired_by_one_large_reportable_transfer():
    g = graph_of([xfer("whale", "vendor", 55_000)])
    assert AMLDetector(g).detect_structuring() == []


def test_structuring_not_fired_by_a_few_small_transfers():
    transfers = [
        xfer("smurf", "vendor", 9_500, T0 + timedelta(minutes=30 * i))
        for i in range(3)
    ]
    assert AMLDetector(graph_of(transfers)).detect_structuring() == []


def test_structuring_not_fired_when_spread_over_weeks():
    transfers = [
        xfer("smurf", "vendor", 9_500, T0 + timedelta(days=3 * i))
        for i in range(6)
    ]
    assert AMLDetector(graph_of(transfers)).detect_structuring() == []


# -------------------------------------------------------------- end to end

def test_synthetic_network_yields_cases_for_each_planted_pattern():
    net = SyntheticNetwork(seed=42)
    g = graph_of(net.generate())
    cases = AMLDetector(g).run_all()
    found = patterns(cases)
    assert "circular_flow" in found
    assert "fan_in" in found
    assert "structuring" in found
    # Case IDs are assigned and unique.
    ids = [c.case_id for c in cases]
    assert all(ids) and len(set(ids)) == len(ids)
    # The planted ring is among the circular cases, with its real bottleneck.
    ring = [c for c in cases if c.pattern == "circular_flow"
            and set(c.accounts) == {"ring-a", "ring-b", "ring-c"}]
    assert len(ring) == 1
    assert ring[0].total_amount == 46_600


def test_case_reports_export():
    net = SyntheticNetwork(seed=42)
    g = graph_of(net.generate())
    cases = AMLDetector(g).run_all()
    md = cases_to_markdown(cases)
    assert "AML-001" in md and "synthetic" in md
    parsed = json.loads(cases_to_json(cases))
    assert len(parsed) == len(cases)
    assert parsed[0]["evidence"]
