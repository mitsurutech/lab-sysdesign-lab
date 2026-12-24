"""One copy of the shop's web service. Two copies run, app1 and app2, behind the load balancer
lb, and every answer says which copy gave it.

A copy answers one request at a time, like a single worker process, and every request costs it
20 ms of its own work. An item from the database takes another 100 ms, so one copy answers
about eight items a second.

    GET  /item/<id>              an item: from the cache when the cache is on, else the database
    PUT  /item/<id>?price=<p>    changes the item's price in the database
    POST /order/<id>             an order: its receipt is sent now, or queued for the worker

The switches are in the cache, so both copies read the same ones: python3 ctl.py in worker.
"""
import json
import os
import signal
import sys
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse

import valkey

COPY = os.environ.get("COPY", "app")
DATABASE = "http://db:8000"
WORK_SECONDS = 0.02
RECEIPT_SECONDS = 0.5
store = valkey.Valkey()


def database(method, path):
    try:
        with urllib.request.urlopen(urllib.request.Request(DATABASE + path, method=method), timeout=10) as answer:
            return answer.status, json.load(answer)
    except urllib.error.HTTPError as refused:
        return refused.code, json.load(refused)


class Shop(BaseHTTPRequestHandler):
    def answer(self, status, body):
        data = (json.dumps(dict(body, copy=COPY)) + "\n").encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Copy", COPY)
        self.end_headers()
        self.wfile.write(data)

    def target(self, kind):
        parts = urlparse(self.path).path.strip("/").split("/")
        if len(parts) == 2 and parts[0] == kind and parts[1].isdigit():
            return parts[1]
        return None

    def do_GET(self):
        if self.path in ("/", "/health"):
            return self.answer(200, {"shop": "open", "try": "/item/1 to /item/20"})
        number = self.target("item")
        if number is None:
            return self.answer(404, {"try": "/item/1 to /item/20"})
        time.sleep(WORK_SECONDS)
        on = valkey.settings(store)
        key = "cache:item:" + number
        if on["cache"] == "on":
            kept = store.call("GET", key)
            if kept:
                return self.answer(200, dict(json.loads(kept), source="cache"))
        status, item = database("GET", "/item/" + number)
        if status == 200 and on["cache"] == "on":
            store.call("SET", key, json.dumps(item), "EX", on["ttl"])
        self.answer(status, dict(item, source="database") if status == 200 else item)

    def do_PUT(self):
        number = self.target("item")
        if number is None:
            return self.answer(404, {"try": "PUT /item/<id>?price=<pence>"})
        time.sleep(WORK_SECONDS)
        status, item = database("PUT", self.path)
        if status == 200 and valkey.settings(store)["invalidate"] == "on":
            store.call("DEL", "cache:item:" + number)
        self.answer(status, item)

    def do_POST(self):
        number = self.target("order")
        if number is None:
            return self.answer(404, {"try": "POST /order/<id>"})
        time.sleep(WORK_SECONDS)
        order = {"order": store.call("INCR", "orders"), "item": int(number)}
        if valkey.settings(store)["queue"] == "on":
            store.call("LPUSH", "receipts", json.dumps(order))
            return self.answer(200, dict(order, receipt="queued"))
        time.sleep(RECEIPT_SECONDS)  # sending the receipt now, while the customer waits
        self.answer(200, dict(order, receipt="sent"))

    def log_message(self, *args):
        pass


signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))  # so docker stop app2 stops it at once
HTTPServer.request_queue_size = 64
HTTPServer(("", 8000), Shop).serve_forever()
