"""Tests for the price-time priority matching engine."""

from fintech_systems.matching_engine import (
    MatchingEngine, Order, OrderFlowSimulator, OrderType, Side,
)


def limit(oid, side, qty, price, trader="t"):
    return Order(oid, side, OrderType.LIMIT, qty, price=price, trader=trader)


def market(oid, side, qty):
    return Order(oid, side, OrderType.MARKET, qty)


def test_simple_cross_trades_at_maker_price():
    e = MatchingEngine()
    e.submit(limit(1, Side.SELL, 10, 100.0))
    trades = e.submit(limit(2, Side.BUY, 10, 101.0))
    assert len(trades) == 1
    assert trades[0].price == 100.0  # resting (maker) price, not the taker's
    assert trades[0].quantity == 10
    assert e.best_ask() is None and e.best_bid() is None


def test_no_cross_no_trade_and_orders_rest():
    e = MatchingEngine()
    e.submit(limit(1, Side.SELL, 10, 105.0))
    trades = e.submit(limit(2, Side.BUY, 10, 100.0))
    assert trades == []
    assert e.best_bid() == 100.0
    assert e.best_ask() == 105.0
    assert e.spread() == 5.0


def test_price_priority_better_price_fills_first():
    e = MatchingEngine()
    e.submit(limit(1, Side.SELL, 10, 102.0))   # worse ask, arrives first
    e.submit(limit(2, Side.SELL, 10, 101.0))   # better ask, arrives second
    trades = e.submit(limit(3, Side.BUY, 10, 105.0))
    assert len(trades) == 1
    assert trades[0].maker_order_id == 2       # better price wins over time
    assert trades[0].price == 101.0
    assert e.best_ask() == 102.0


def test_time_priority_same_price_earliest_fills_first():
    e = MatchingEngine()
    e.submit(limit(1, Side.SELL, 5, 100.0, trader="early"))
    e.submit(limit(2, Side.SELL, 5, 100.0, trader="late"))
    trades = e.submit(limit(3, Side.BUY, 5, 100.0))
    assert len(trades) == 1
    assert trades[0].maker_order_id == 1
    # The later order is still resting, in full.
    assert e.depth()["asks"] == [{"price": 100.0, "quantity": 5}]


def test_partial_fill_leaves_remainder_resting():
    e = MatchingEngine()
    e.submit(limit(1, Side.SELL, 100, 100.0))
    trades = e.submit(limit(2, Side.BUY, 30, 100.0))
    assert len(trades) == 1 and trades[0].quantity == 30
    assert e.depth()["asks"] == [{"price": 100.0, "quantity": 70}]


def test_partial_fill_taker_remainder_rests():
    e = MatchingEngine()
    e.submit(limit(1, Side.SELL, 40, 100.0))
    trades = e.submit(limit(2, Side.BUY, 100, 100.0))
    assert len(trades) == 1 and trades[0].quantity == 40
    assert e.best_ask() is None
    assert e.depth()["bids"] == [{"price": 100.0, "quantity": 60}]


def test_market_order_sweeps_multiple_levels():
    e = MatchingEngine()
    e.submit(limit(1, Side.SELL, 10, 100.0))
    e.submit(limit(2, Side.SELL, 10, 101.0))
    e.submit(limit(3, Side.SELL, 10, 102.0))
    trades = e.submit(market(4, Side.BUY, 25))
    assert [t.price for t in trades] == [100.0, 101.0, 102.0]
    assert [t.quantity for t in trades] == [10, 10, 5]
    assert e.depth()["asks"] == [{"price": 102.0, "quantity": 5}]


def test_market_order_unfilled_remainder_is_cancelled_not_rested():
    e = MatchingEngine()
    e.submit(limit(1, Side.SELL, 10, 100.0))
    trades = e.submit(market(2, Side.BUY, 50))
    assert sum(t.quantity for t in trades) == 10
    assert e.best_bid() is None  # remainder did not rest in the book
    assert e.snapshot()["open_orders"] == 0


def test_market_order_into_empty_book_does_nothing():
    e = MatchingEngine()
    assert e.submit(market(1, Side.BUY, 10)) == []
    assert e.snapshot()["open_orders"] == 0


def test_cancel_removes_resting_order():
    e = MatchingEngine()
    e.submit(limit(1, Side.SELL, 10, 100.0))
    assert e.cancel(1) is True
    assert e.best_ask() is None
    # A later crossing order finds an empty book.
    assert e.submit(limit(2, Side.BUY, 10, 100.0)) == []


def test_cancel_unknown_or_filled_order_returns_false():
    e = MatchingEngine()
    assert e.cancel(999) is False
    e.submit(limit(1, Side.SELL, 10, 100.0))
    e.submit(limit(2, Side.BUY, 10, 100.0))
    assert e.cancel(1) is False  # already filled, no longer resting


def test_sell_side_matches_highest_bid_first():
    e = MatchingEngine()
    e.submit(limit(1, Side.BUY, 10, 99.0))
    e.submit(limit(2, Side.BUY, 10, 100.0))
    trades = e.submit(limit(3, Side.SELL, 10, 95.0))
    assert len(trades) == 1
    assert trades[0].maker_order_id == 2
    assert trades[0].price == 100.0


def test_simulator_is_deterministic():
    def run():
        e = MatchingEngine()
        snap = OrderFlowSimulator(e, seed=7).run(400)
        return snap["trades"], snap["volume"], snap["vwap"]
    assert run() == run()


def test_simulator_produces_trades_and_a_live_book():
    e = MatchingEngine()
    snap = OrderFlowSimulator(e, seed=42).run(500)
    assert snap["trades"] > 0
    assert snap["volume"] > 0
    assert snap["simulator"]["submitted"] > 0
