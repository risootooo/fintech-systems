"""AML case manager.

Builds a directed transaction graph from transfers between accounts and
runs three classic anti-money-laundering detections over it:

* **Circular flows** -- funds leave an account and return to it through a
  chain of intermediaries (layering). Detected as simple cycles in the
  aggregated graph whose legs carry *comparable* amounts (the smallest
  leg at least half the largest): money genuinely being pushed around a
  loop is roughly conserved, while random payment noise is not. The case
  reports the cycle path and the bottleneck amount (the smallest leg,
  i.e. the most that could have made the full loop).
* **Fan-in / fan-out** -- the mule signature: many distinct accounts
  feeding one account (fan-in, a collector) or one account spraying funds
  to many distinct accounts (fan-out, a distributor).
* **Structuring (smurfing)** -- many transfers from one sender kept just
  below a reporting threshold inside a short window, the classic attempt
  to move a large sum without triggering a currency transaction report.

Every detection becomes a *case* carrying the accounts, amounts and the
underlying transfer evidence, exportable as Markdown or JSON for an
analyst's file. All demo data is synthetic and labelled.
"""

from __future__ import annotations

import json
import random
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

REPORTING_THRESHOLD = 10_000.0  # e.g. the US CTR threshold


@dataclass(frozen=True)
class Transfer:
    transfer_id: int
    sender: str
    receiver: str
    amount: float
    timestamp: datetime
    synthetic: bool = True

    def to_dict(self) -> dict:
        return {
            "transfer_id": self.transfer_id, "sender": self.sender,
            "receiver": self.receiver, "amount": self.amount,
            "timestamp": self.timestamp.isoformat(),
            "synthetic": self.synthetic,
        }


@dataclass
class Case:
    case_id: str
    pattern: str  # circular_flow | fan_in | fan_out | structuring
    accounts: list[str]
    total_amount: float
    summary: str
    evidence: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "case_id": self.case_id, "pattern": self.pattern,
            "accounts": self.accounts, "total_amount": round(self.total_amount, 2),
            "summary": self.summary, "evidence": self.evidence,
        }


class TransactionGraph:
    """Aggregated directed graph of transfers between accounts."""

    def __init__(self) -> None:
        self.transfers: list[Transfer] = []
        # (sender, receiver) -> aggregate
        self.edges: dict[tuple[str, str], dict] = {}
        self.out_edges: dict[str, set[str]] = {}
        self.in_edges: dict[str, set[str]] = {}

    def add(self, transfer: Transfer) -> None:
        if transfer.sender == transfer.receiver:
            raise ValueError("self-transfers are not valid transfers")
        self.transfers.append(transfer)
        key = (transfer.sender, transfer.receiver)
        agg = self.edges.setdefault(key, {"total": 0.0, "count": 0, "transfers": []})
        agg["total"] += transfer.amount
        agg["count"] += 1
        agg["transfers"].append(transfer)
        self.out_edges.setdefault(transfer.sender, set()).add(transfer.receiver)
        self.in_edges.setdefault(transfer.receiver, set()).add(transfer.sender)

    def add_many(self, transfers) -> None:
        for t in transfers:
            self.add(t)

    @property
    def accounts(self) -> set[str]:
        return set(self.out_edges) | set(self.in_edges)


class AMLDetector:
    def __init__(self, graph: TransactionGraph,
                 fan_threshold: int = 8,
                 structuring_threshold: float = REPORTING_THRESHOLD,
                 structuring_band: float = 0.90,
                 structuring_min_count: int = 5,
                 structuring_window_hours: int = 24,
                 max_cycle_length: int = 5,
                 cycle_amount_consistency: float = 0.5) -> None:
        self.graph = graph
        self.fan_threshold = fan_threshold
        self.structuring_threshold = structuring_threshold
        self.structuring_band = structuring_band
        self.structuring_min_count = structuring_min_count
        self.structuring_window = timedelta(hours=structuring_window_hours)
        self.max_cycle_length = max_cycle_length
        # A cycle only counts as a circular flow if its smallest leg is at
        # least this fraction of its largest leg (amount conservation).
        self.cycle_amount_consistency = cycle_amount_consistency

    # ---------------------------------------------------------- public API

    def run_all(self) -> list[Case]:
        cases: list[Case] = []
        cases.extend(self.detect_circular_flows())
        cases.extend(self.detect_fan_patterns())
        cases.extend(self.detect_structuring())
        for i, case in enumerate(cases, start=1):
            case.case_id = f"AML-{i:03d}"
        return cases

    # ------------------------------------------------------- circular flow

    def detect_circular_flows(self) -> list[Case]:
        cycles = self._simple_cycles()
        cases: list[Case] = []
        for cycle in cycles:
            legs = []
            bottleneck = float("inf")
            largest = 0.0
            total = 0.0
            for i, src in enumerate(cycle):
                dst = cycle[(i + 1) % len(cycle)]
                agg = self.graph.edges[(src, dst)]
                bottleneck = min(bottleneck, agg["total"])
                largest = max(largest, agg["total"])
                total += agg["total"]
                legs.append({
                    "from": src, "to": dst,
                    "total_amount": round(agg["total"], 2),
                    "transfers": agg["count"],
                })
            if bottleneck < self.cycle_amount_consistency * largest:
                continue  # amounts not conserved around the loop: noise
            path = " -> ".join(list(cycle) + [cycle[0]])
            cases.append(Case(
                case_id="",
                pattern="circular_flow",
                accounts=list(cycle),
                total_amount=bottleneck,
                summary=(f"Circular flow {path}: {total:,.2f} moved around the "
                         f"loop; up to {bottleneck:,.2f} (the smallest leg) "
                         f"could have returned to its origin."),
                evidence=legs,
            ))
        return cases

    def _simple_cycles(self) -> list[tuple[str, ...]]:
        """All simple cycles of length 3..max_cycle_length, deduplicated.

        Each cycle is canonicalised by rotating it to start at its
        lexicographically smallest account, so the same loop found from
        different starting points is reported once.
        """
        found: set[tuple[str, ...]] = set()
        adj = self.graph.out_edges

        def dfs(start: str, current: str, path: list[str], visited: set[str]):
            for nxt in adj.get(current, ()):
                if nxt == start and len(path) >= 3:
                    cyc = tuple(path)
                    pivot = cyc.index(min(cyc))
                    found.add(cyc[pivot:] + cyc[:pivot])
                elif nxt not in visited and len(path) < self.max_cycle_length:
                    visited.add(nxt)
                    path.append(nxt)
                    dfs(start, nxt, path, visited)
                    path.pop()
                    visited.remove(nxt)

        for node in sorted(self.graph.accounts):
            dfs(node, node, [node], {node})
        return sorted(found)

    # --------------------------------------------------------- fan in / out

    def detect_fan_patterns(self) -> list[Case]:
        cases: list[Case] = []
        for account in sorted(self.graph.accounts):
            senders = self.graph.in_edges.get(account, set())
            if len(senders) >= self.fan_threshold:
                evidence = []
                total = 0.0
                for s in sorted(senders):
                    agg = self.graph.edges[(s, account)]
                    total += agg["total"]
                    evidence.append({"from": s, "to": account,
                                     "total_amount": round(agg["total"], 2),
                                     "transfers": agg["count"]})
                cases.append(Case(
                    case_id="", pattern="fan_in", accounts=[account] + sorted(senders),
                    total_amount=total,
                    summary=(f"Fan-in: {account} received {total:,.2f} from "
                             f"{len(senders)} distinct senders "
                             f"(threshold {self.fan_threshold}) -- collector "
                             f"pattern consistent with a mule account."),
                    evidence=evidence))
            receivers = self.graph.out_edges.get(account, set())
            if len(receivers) >= self.fan_threshold:
                evidence = []
                total = 0.0
                for r in sorted(receivers):
                    agg = self.graph.edges[(account, r)]
                    total += agg["total"]
                    evidence.append({"from": account, "to": r,
                                     "total_amount": round(agg["total"], 2),
                                     "transfers": agg["count"]})
                cases.append(Case(
                    case_id="", pattern="fan_out", accounts=[account] + sorted(receivers),
                    total_amount=total,
                    summary=(f"Fan-out: {account} sent {total:,.2f} to "
                             f"{len(receivers)} distinct receivers "
                             f"(threshold {self.fan_threshold}) -- distributor "
                             f"pattern consistent with a mule account."),
                    evidence=evidence))
        return cases

    # ------------------------------------------------------------ structuring

    def detect_structuring(self) -> list[Case]:
        low = self.structuring_threshold * self.structuring_band
        high = self.structuring_threshold
        by_sender: dict[str, list[Transfer]] = {}
        for t in self.graph.transfers:
            if low <= t.amount < high:
                by_sender.setdefault(t.sender, []).append(t)

        cases: list[Case] = []
        for sender, band_txns in sorted(by_sender.items()):
            band_txns.sort(key=lambda t: t.timestamp)
            # Sliding window: largest number of in-band transfers inside
            # any structuring_window span.
            best: list[Transfer] = []
            left = 0
            for right, txn in enumerate(band_txns):
                while txn.timestamp - band_txns[left].timestamp > self.structuring_window:
                    left += 1
                if right - left + 1 > len(best):
                    best = band_txns[left:right + 1]
            if len(best) >= self.structuring_min_count:
                total = sum(t.amount for t in best)
                cases.append(Case(
                    case_id="", pattern="structuring", accounts=[sender],
                    total_amount=total,
                    summary=(f"Structuring: {sender} made {len(best)} transfers "
                             f"of {low:,.0f}-{high:,.0f} (just below the "
                             f"{high:,.0f} reporting threshold) within "
                             f"{self.structuring_window.total_seconds() / 3600:.0f}h, "
                             f"totalling {total:,.2f}."),
                    evidence=[t.to_dict() for t in best]))
        return cases


# ------------------------------------------------------------ case reports

def cases_to_markdown(cases: list[Case], title: str = "AML Case Report") -> str:
    lines = [f"# {title}", "",
             f"Generated {datetime.now(timezone.utc).isoformat()} · "
             f"{len(cases)} case(s) · all underlying data is synthetic.",
             ""]
    if not cases:
        lines.append("No suspicious patterns detected.")
    for case in cases:
        lines.append(f"## {case.case_id} -- {case.pattern}")
        lines.append("")
        lines.append(f"- **Accounts:** {', '.join(case.accounts)}")
        lines.append(f"- **Amount:** {case.total_amount:,.2f}")
        lines.append(f"- **Summary:** {case.summary}")
        lines.append("- **Evidence:**")
        for ev in case.evidence:
            lines.append(f"  - `{json.dumps(ev)}`")
        lines.append("")
    return "\n".join(lines)


def cases_to_json(cases: list[Case]) -> str:
    return json.dumps([c.to_dict() for c in cases], indent=2)


# ------------------------------------------------------- synthetic network

class SyntheticNetwork:
    """Seeded synthetic transfer network with planted laundering patterns.

    Plants, on top of ordinary-looking random transfers:
    * one circular flow  (ring-a -> ring-b -> ring-c -> ring-a)
    * one fan-in collector fed by 10 mule accounts
    * one structuring sender making 6 transfers just below 10,000
    The planted patterns are listed in ``planted`` so a demo can state
    exactly what the detector should find.
    """

    def __init__(self, seed: int = 42,
                 start: datetime | None = None) -> None:
        self.rng = random.Random(seed)
        self.start = start or datetime(2026, 1, 5, 9, 0, tzinfo=timezone.utc)
        self.planted: list[dict] = []

    def generate(self, normal_transfers: int = 180) -> list[Transfer]:
        rng = self.rng
        tid = 0
        out: list[Transfer] = []

        def emit(sender: str, receiver: str, amount: float,
                 when: datetime) -> Transfer:
            nonlocal tid
            tid += 1
            return Transfer(tid, sender, receiver, round(amount, 2), when)

        # A sparse, realistic background: 60 people, a few transfers each.
        people = [f"person-{i:02d}" for i in range(1, 61)]
        for _ in range(normal_transfers):
            sender, receiver = rng.sample(people, 2)
            when = self.start + timedelta(hours=rng.uniform(0, 24 * 14))
            amount = max(5.0, rng.gauss(450, 300))
            out.append(emit(sender, receiver, amount, when))

        t0 = self.start + timedelta(days=2)

        # Circular flow: 48,000 pushed around a 3-account ring.
        ring = ["ring-a", "ring-b", "ring-c"]
        for i, src in enumerate(ring):
            dst = ring[(i + 1) % len(ring)]
            out.append(emit(src, dst, 48_000 - i * 700,
                            t0 + timedelta(hours=5 * i)))
        self.planted.append({"pattern": "circular_flow", "accounts": ring})

        # Fan-in: 10 mules feed one collector.
        mules = [f"mule-{i:02d}" for i in range(1, 11)]
        for i, mule in enumerate(mules):
            out.append(emit(mule, "collector-1", rng.uniform(2_000, 4_500),
                            t0 + timedelta(days=1, hours=i)))
        self.planted.append({"pattern": "fan_in", "accounts": ["collector-1"] + mules})

        # Structuring: 6 transfers of 9,2xx-9,8xx inside one morning.
        for i in range(6):
            out.append(emit("smurf-1", "vendor-9", rng.uniform(9_200, 9_800),
                            t0 + timedelta(days=2, hours=1, minutes=35 * i)))
        self.planted.append({"pattern": "structuring", "accounts": ["smurf-1"]})

        out.sort(key=lambda t: (t.timestamp, t.transfer_id))
        return out
