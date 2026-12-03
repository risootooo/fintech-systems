"""Stock exchange matching engine.

A single-instrument order book with strict price-time priority:

* Better prices match first (highest bid / lowest ask).
* At the same price, the order that arrived first matches first.
* Limit orders rest in the book for any unfilled remainder.
* Market orders are immediate-or-cancel: they take whatever liquidity is
  available (sweeping multiple price levels if needed) and any unfilled
  remainder is cancelled rather than rested.
* Every execution is recorded on a trade tape at the *maker's* price
  (the price of the order that was resting in the book), which is how
  real exchanges print trades.

The engine uses a logical sequence clock instead of wall time so that
simulations and tests are fully deterministic.
"""

from __future__ import annotations

import bisect
import random
from collections import deque
from dataclasses import dataclass, field
from enum import Enum


class Side(Enum):
    BUY = "BUY"
    SELL = "SELL"

    @property
    def opposite(self) -> "Side":
        return Side.SELL if self is Side.BUY else Side.BUY


class OrderType(Enum):
    LIMIT = "LIMIT"
    MARKET = "MARKET"


@dataclass
class Order:
    order_id: int
    side: Side
    order_type: OrderType
    quantity: int
    price: float | None = None  # required for LIMIT, ignored for MARKET
    trader: str = "anonymous"
    seq: int = 0  # arrival sequence, assigned by the engine
    remaining: int = field(init=False)

    def __post_init__(self) -> None:
        if self.quantity <= 0:
            raise ValueError("quantity must be positive")
        if self.order_type is OrderType.LIMIT:
            if self.price is None or self.price <= 0:
                raise ValueError("limit orders require a positive price")
        self.remaining = self.quantity

    @property
    def is_filled(self) -> bool:
        return self.remaining == 0


@dataclass(frozen=True)
class Trade:
    trade_id: int
    price: float
    quantity: int
    maker_order_id: int
    taker_order_id: int
    maker_side: Side
    seq: int


class MatchingEngine:
    """Price-time priority matching engine for one instrument."""

    def __init__(self, symbol: str = "ACME") -> None:
        self.symbol = symbol
        # price -> FIFO queue of resting orders
        self._bids: dict[float, deque[Order]] = {}
        self._asks: dict[float, deque[Order]] = {}
        self._bid_prices: list[float] = []  # sorted ascending
        self._ask_prices: list[float] = []  # sorted ascending
        self._resting: dict[int, Order] = {}
        self._seq = 0
        self._next_trade_id = 1
        self.trades: list[Trade] = []

    # ------------------------------------------------------------------ API

    def submit(self, order: Order) -> list[Trade]:
        """Match an incoming order, rest any limit remainder, return trades."""
        self._seq += 1
        order.seq = self._seq
        trades = self._match(order)
        if order.remaining > 0 and order.order_type is OrderType.LIMIT:
            self._rest(order)
        return trades

    def cancel(self, order_id: int) -> bool:
        """Remove a resting order. Returns False if it is not in the book."""
        order = self._resting.pop(order_id, None)
        if order is None:
            return False
        book, prices = self._book_for(order.side)
        level = book[order.price]
        level.remove(order)
        if not level:
            del book[order.price]
            prices.remove(order.price)
        return True

    def best_bid(self) -> float | None:
        return self._bid_prices[-1] if self._bid_prices else None

    def best_ask(self) -> float | None:
        return self._ask_prices[0] if self._ask_prices else None

    def spread(self) -> float | None:
        bid, ask = self.best_bid(), self.best_ask()
        if bid is None or ask is None:
            return None
        return round(ask - bid, 10)

    def depth(self, levels: int = 10) -> dict:
        """Aggregated quantity per price level, best first."""
        bids = [
            {"price": p, "quantity": sum(o.remaining for o in self._bids[p])}
            for p in reversed(self._bid_prices[-levels:])
        ]
        asks = [
            {"price": p, "quantity": sum(o.remaining for o in self._asks[p])}
            for p in self._ask_prices[:levels]
        ]
        return {"bids": bids, "asks": asks}

    def snapshot(self) -> dict:
        total_volume = sum(t.quantity for t in self.trades)
        vwap = (
            round(sum(t.price * t.quantity for t in self.trades) / total_volume, 4)
            if total_volume
            else None
        )
        return {
            "symbol": self.symbol,
            "best_bid": self.best_bid(),
            "best_ask": self.best_ask(),
            "spread": self.spread(),
            "depth": self.depth(),
            "open_orders": len(self._resting),
            "trades": len(self.trades),
            "volume": total_volume,
            "vwap": vwap,
            "last_price": self.trades[-1].price if self.trades else None,
        }

    def recent_trades(self, n: int = 25) -> list[dict]:
        return [
            {
                "trade_id": t.trade_id,
                "price": t.price,
                "quantity": t.quantity,
                "maker_side": t.maker_side.value,
                "maker_order_id": t.maker_order_id,
                "taker_order_id": t.taker_order_id,
                "seq": t.seq,
            }
            for t in self.trades[-n:]
        ][::-1]

    # ------------------------------------------------------------- internals

    def _book_for(self, side: Side):
        if side is Side.BUY:
            return self._bids, self._bid_prices
        return self._asks, self._ask_prices

    def _rest(self, order: Order) -> None:
        book, prices = self._book_for(order.side)
        if order.price not in book:
            book[order.price] = deque()
            bisect.insort(prices, order.price)
        book[order.price].append(order)
        self._resting[order.order_id] = order

    def _match(self, taker: Order) -> list[Trade]:
        trades: list[Trade] = []
        opp_book, opp_prices = self._book_for(taker.side.opposite)

        while taker.remaining > 0 and opp_prices:
            # Best opposing price: lowest ask for a buy, highest bid for a sell.
            best_price = opp_prices[0] if taker.side is Side.BUY else opp_prices[-1]
            if taker.order_type is OrderType.LIMIT:
                if taker.side is Side.BUY and best_price > taker.price:
                    break
                if taker.side is Side.SELL and best_price < taker.price:
                    break
            level = opp_book[best_price]
            maker = level[0]  # earliest arrival at this price (time priority)
            qty = min(taker.remaining, maker.remaining)
            taker.remaining -= qty
            maker.remaining -= qty
            self._seq += 1
            trade = Trade(
                trade_id=self._next_trade_id,
                price=maker.price,
                quantity=qty,
                maker_order_id=maker.order_id,
                taker_order_id=taker.order_id,
                maker_side=maker.side,
                seq=self._seq,
            )
            self._next_trade_id += 1
            self.trades.append(trade)
            trades.append(trade)
            if maker.is_filled:
                level.popleft()
                del self._resting[maker.order_id]
                if not level:
                    del opp_book[best_price]
                    opp_prices.remove(best_price)
        return trades


class OrderFlowSimulator:
    """Deterministic synthetic order flow around a wandering mid price.

    Every event is driven by a seeded RNG, so a given (seed, steps) pair
    always produces the same tape -- useful for demos and regression tests.
    """

    def __init__(self, engine: MatchingEngine, seed: int = 42,
                 start_price: float = 100.0, tick: float = 0.05) -> None:
        self.engine = engine
        self.rng = random.Random(seed)
        self.mid = start_price
        self.tick = tick
        self._next_order_id = 1
        self.stats = {"submitted": 0, "market": 0, "limit": 0,
                      "cancels": 0, "cancel_hits": 0}

    def _order_id(self) -> int:
        oid = self._next_order_id
        self._next_order_id += 1
        return oid

    def step(self) -> None:
        rng = self.rng
        # Random-walk the mid price.
        self.mid = max(self.tick, self.mid + rng.choice([-2, -1, 0, 1, 2]) * self.tick)
        roll = rng.random()
        if roll < 0.08:
            # Occasionally cross the spread with a market order.
            side = rng.choice([Side.BUY, Side.SELL])
            order = Order(self._order_id(), side, OrderType.MARKET,
                          quantity=rng.randint(1, 60),
                          trader=f"sim-{rng.randint(1, 12)}")
            self.stats["market"] += 1
        elif roll < 0.14 and self.engine._resting:
            # Occasionally cancel a random resting order.
            target = rng.choice(list(self.engine._resting))
            self.stats["cancels"] += 1
            if self.engine.cancel(target):
                self.stats["cancel_hits"] += 1
            return
        else:
            side = rng.choice([Side.BUY, Side.SELL])
            # Limit orders cluster around the mid, some crossing it.
            offset = rng.randint(-4, 4) * self.tick
            price = round(self.mid + offset, 2)
            order = Order(self._order_id(), side, OrderType.LIMIT,
                          quantity=rng.randint(1, 100), price=price,
                          trader=f"sim-{rng.randint(1, 12)}")
            self.stats["limit"] += 1
        self.engine.submit(order)
        self.stats["submitted"] += 1

    def run(self, steps: int) -> dict:
        for _ in range(steps):
            self.step()
        snap = self.engine.snapshot()
        snap["simulator"] = dict(self.stats)
        return snap
