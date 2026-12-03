"""Command-line demos for the three FinTech systems.

Usage:
    python -m fintech_systems exchange [--steps N] [--seed S]
    python -m fintech_systems fraud    [--count N] [--seed S]
    python -m fintech_systems aml      [--seed S] [--report-md PATH] [--report-json PATH]
    python -m fintech_systems all

All data is synthetic and labelled as such.
"""

from __future__ import annotations

import argparse
import json

from .aml import AMLDetector, SyntheticNetwork, TransactionGraph, cases_to_json, cases_to_markdown
from .fraud_monitor import FraudMonitor, TransactionGenerator
from .matching_engine import MatchingEngine, OrderFlowSimulator


def run_exchange(steps: int, seed: int) -> dict:
    engine = MatchingEngine("ACME")
    sim = OrderFlowSimulator(engine, seed=seed)
    snap = sim.run(steps)
    print(f"== Matching engine: {steps} simulated events (seed {seed}) ==")
    print(f"orders submitted : {snap['simulator']['submitted']} "
          f"(limit {snap['simulator']['limit']}, market {snap['simulator']['market']}, "
          f"cancel attempts {snap['simulator']['cancels']})")
    print(f"trades executed  : {snap['trades']}  volume {snap['volume']}  "
          f"VWAP {snap['vwap']}  last {snap['last_price']}")
    print(f"book now         : best bid {snap['best_bid']} / best ask "
          f"{snap['best_ask']} (spread {snap['spread']}), "
          f"{snap['open_orders']} orders resting")
    return snap


def run_fraud(count: int, seed: int) -> dict:
    gen = TransactionGenerator(seed=seed)
    txns = gen.generate(count=count)
    monitor = FraudMonitor()
    monitor.process_stream(txns)
    summary = monitor.summary()
    print(f"== Fraud monitor: {len(txns)} synthetic transactions (seed {seed}) ==")
    print(f"alerts raised    : {summary['alerts']}  by rule {summary['alerts_by_rule']}")
    print(f"injected patterns: {[p['pattern'] for p in gen.injected]} "
          f"(account {gen.injected[0]['account'] if gen.injected else '-'})")
    for alert in monitor.alerts[:12]:
        print(f"  [{alert.rule}] txn {alert.txn_id} {alert.account}: {alert.reason}")
    if len(monitor.alerts) > 12:
        print(f"  ... and {len(monitor.alerts) - 12} more")
    return summary


def run_aml(seed: int, report_md: str | None, report_json: str | None) -> list[dict]:
    net = SyntheticNetwork(seed=seed)
    transfers = net.generate()
    graph = TransactionGraph()
    graph.add_many(transfers)
    cases = AMLDetector(graph).run_all()
    print(f"== AML case manager: {len(transfers)} synthetic transfers, "
          f"{len(graph.accounts)} accounts (seed {seed}) ==")
    print(f"planted patterns : {[p['pattern'] for p in net.planted]}")
    print(f"cases opened     : {len(cases)}")
    for case in cases[:15]:
        print(f"  [{case.case_id}] {case.pattern}: {case.summary}")
    if len(cases) > 15:
        print(f"  ... and {len(cases) - 15} more (see the exported report)")
    if report_md:
        with open(report_md, "w") as fh:
            fh.write(cases_to_markdown(cases))
        print(f"markdown report  : {report_md}")
    if report_json:
        with open(report_json, "w") as fh:
            fh.write(cases_to_json(cases))
        print(f"json report      : {report_json}")
    return [c.to_dict() for c in cases]


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="fintech_systems")
    sub = parser.add_subparsers(dest="command", required=True)

    p_ex = sub.add_parser("exchange", help="matching engine demo")
    p_ex.add_argument("--steps", type=int, default=500)
    p_ex.add_argument("--seed", type=int, default=42)

    p_fr = sub.add_parser("fraud", help="fraud monitor demo")
    p_fr.add_argument("--count", type=int, default=300)
    p_fr.add_argument("--seed", type=int, default=42)

    p_aml = sub.add_parser("aml", help="AML case manager demo")
    p_aml.add_argument("--seed", type=int, default=42)
    p_aml.add_argument("--report-md")
    p_aml.add_argument("--report-json")

    p_all = sub.add_parser("all", help="run all three demos")
    p_all.add_argument("--seed", type=int, default=42)

    args = parser.parse_args(argv)
    if args.command == "exchange":
        run_exchange(args.steps, args.seed)
    elif args.command == "fraud":
        run_fraud(args.count, args.seed)
    elif args.command == "aml":
        run_aml(args.seed, args.report_md, args.report_json)
    elif args.command == "all":
        run_exchange(500, args.seed)
        print()
        run_fraud(300, args.seed)
        print()
        run_aml(args.seed, None, None)


if __name__ == "__main__":
    main()
