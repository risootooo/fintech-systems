"""Live dashboard server for the matching engine (stdlib only).

    python server.py [--port 8000] [--seed 42] [--interval 0.4]

Serves:
    /              a small HTML dashboard that polls the JSON API
    /api/book      order-book depth + best bid/ask + stats
    /api/trades    most recent trades from the tape
    /api/stats     headline engine statistics

A background thread keeps feeding the engine with simulated (seeded,
synthetic) order flow so the book and tape move in real time.
"""

from __future__ import annotations

import argparse
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from fintech_systems.matching_engine import MatchingEngine, OrderFlowSimulator

ENGINE = MatchingEngine("ACME")
SIM = OrderFlowSimulator(ENGINE, seed=42)
LOCK = threading.Lock()

DASHBOARD = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>FinTech Systems - Matching Engine</title>
<style>
  body { font-family: system-ui, sans-serif; margin: 2rem; background: #0d1117; color: #e6edf3; }
  h1 { font-size: 1.3rem; } .sub { color: #8b949e; margin-bottom: 1rem; }
  .grid { display: flex; gap: 2rem; flex-wrap: wrap; }
  table { border-collapse: collapse; min-width: 240px; }
  th, td { padding: 0.3rem 0.7rem; text-align: right; border-bottom: 1px solid #30363d; }
  th { color: #8b949e; font-weight: 600; }
  .bid { color: #3fb950; } .ask { color: #f85149; }
  .card { background: #161b22; border: 1px solid #30363d; border-radius: 8px; padding: 1rem 1.2rem; }
  #stats { font-size: 1.05rem; margin-bottom: 1rem; }
</style>
</head>
<body>
<h1>Matching Engine - <span id="symbol">ACME</span></h1>
<div class="sub">Live order book &amp; trade tape - simulated order flow, synthetic data.</div>
<div id="stats">loading...</div>
<div class="grid">
  <div class="card"><h3 class="ask">Asks</h3><table id="asks"><tr><th>Price</th><th>Qty</th></tr></table></div>
  <div class="card"><h3 class="bid">Bids</h3><table id="bids"><tr><th>Price</th><th>Qty</th></tr></table></div>
  <div class="card"><h3>Recent trades</h3><table id="trades"><tr><th>Price</th><th>Qty</th><th>Maker side</th></tr></table></div>
</div>
<script>
function rows(el, items, cls) {
  el.innerHTML = '<tr><th>Price</th><th>Qty</th>' + (cls === '' ? '<th>Maker side</th>' : '') + '</tr>' +
    items.map(i => '<tr><td>' + i.price.toFixed(2) + '</td><td>' + i.quantity + '</td>' +
      (cls === '' ? '<td>' + i.maker_side + '</td>' : '') + '</tr>').join('');
}
async function refresh() {
  const book = await (await fetch('/api/book')).json();
  const trades = await (await fetch('/api/trades')).json();
  document.getElementById('symbol').textContent = book.symbol;
  document.getElementById('stats').textContent =
    'Best bid ' + book.best_bid + ' / Best ask ' + book.best_ask +
    ' (spread ' + book.spread + ') - trades ' + book.trades +
    ', volume ' + book.volume + ', VWAP ' + book.vwap +
    ', last ' + book.last_price + ', open orders ' + book.open_orders;
  rows(document.getElementById('asks'), [...book.depth.asks].reverse(), 'ask');
  rows(document.getElementById('bids'), book.depth.bids, 'bid');
  rows(document.getElementById('trades'), trades, '');
}
setInterval(refresh, 1500); refresh();
</script>
</body>
</html>"""


class Handler(BaseHTTPRequestHandler):
    def _json(self, payload) -> None:
        body = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802 - stdlib handler API
        with LOCK:
            snap = ENGINE.snapshot()
            trades = ENGINE.recent_trades(25)
        if self.path == "/api/book":
            self._json(snap)
        elif self.path == "/api/trades":
            self._json(trades)
        elif self.path == "/api/stats":
            self._json({k: snap[k] for k in
                        ("symbol", "trades", "volume", "vwap", "last_price",
                         "best_bid", "best_ask", "spread", "open_orders")})
        elif self.path == "/":
            body = DASHBOARD.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_error(404)

    def log_message(self, *args) -> None:  # keep the console quiet
        pass


def feed(interval: float) -> None:
    while True:
        with LOCK:
            for _ in range(5):
                SIM.step()
        time.sleep(interval)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--interval", type=float, default=0.4)
    args = parser.parse_args()
    threading.Thread(target=feed, args=(args.interval,), daemon=True).start()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"dashboard on http://127.0.0.1:{args.port}  (Ctrl+C to stop)")
    server.serve_forever()


if __name__ == "__main__":
    main()
