"""The shop's database, slow on purpose: every read waits 100 ms, standing in for a slow
query, so that you can see what a cache saves. Like a real database server it answers many
requests at once, and it counts the reads and writes it has answered.

    GET /item/<id>             one item, after 100 ms
    PUT /item/<id>?price=<p>   changes an item's price, in pence
    GET /stats                 how many reads and writes it has answered
"""
import json
import signal
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

READ_SECONDS = 0.1
NAMES = ["pencil", "ruler", "rubber", "notebook", "glue stick", "scissors", "calculator",
         "protractor", "compass", "highlighter", "stapler", "folder", "sticky notes", "sharpener",
         "set square", "graph paper", "marker", "index cards", "paper clips", "pen"]
ITEMS = {n: {"id": n, "name": name, "price": 40 + 15 * n} for n, name in enumerate(NAMES, 1)}
COUNTS = {"reads": 0, "writes": 0}
LOCK = threading.Lock()


class Database(BaseHTTPRequestHandler):
    def answer(self, status, body):
        data = (json.dumps(body) + "\n").encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def item(self):
        parts = urlparse(self.path).path.strip("/").split("/")
        if len(parts) == 2 and parts[0] == "item" and parts[1].isdigit():
            return ITEMS.get(int(parts[1]))
        return None

    def do_GET(self):
        if self.path in ("/stats", "/health"):
            with LOCK:
                return self.answer(200, dict(COUNTS))
        item = self.item()
        if item is None:
            return self.answer(404, {"error": "no such item"})
        time.sleep(READ_SECONDS)
        with LOCK:
            COUNTS["reads"] += 1
            item = dict(item)
        self.answer(200, item)

    def do_PUT(self):
        item = self.item()
        price = parse_qs(urlparse(self.path).query).get("price", [""])[0]
        if item is None or not price.isdigit():
            return self.answer(400, {"error": "PUT /item/<id>?price=<pence>"})
        with LOCK:
            item["price"] = int(price)
            COUNTS["writes"] += 1
            item = dict(item)
        self.answer(200, item)

    def log_message(self, *args):
        pass


signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))  # so docker stop db stops it at once
ThreadingHTTPServer.request_queue_size = 64
ThreadingHTTPServer(("", 8000), Database).serve_forever()
