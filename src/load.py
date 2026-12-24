"""A small load generator: sends requests from several threads at once, then prints how many
were answered a second, how long they took, which copy answered and how many failed.

    python3 load.py                          80 item requests, 4 at a time, through lb
    python3 load.py --to http://app1:8000    the same, straight to one copy
    python3 load.py --orders                 POST /order/<id> instead of GET /item/<id>
    python3 load.py --requests 200 --at-once 8

Request n asks for item (n mod 20) + 1, so every run asks for the same items in the same order.
"""
import argparse
import json
import math
import threading
import time
import urllib.error
import urllib.request
from collections import Counter

parser = argparse.ArgumentParser(description="Load for the shop: requests a second, latency and errors.")
parser.add_argument("--to", default="http://lb", help="where to send them (default http://lb)")
parser.add_argument("--requests", type=int, default=80, help="how many (default 80, at most 2000)")
parser.add_argument("--at-once", type=int, default=4, help="how many at the same time (default 4, at most 32)")
parser.add_argument("--orders", action="store_true", help="place orders instead of reading items")
args = parser.parse_args()
if not (1 <= args.requests <= 2000 and 1 <= args.at_once <= 32):
    parser.error("--requests is 1 to 2000 and --at-once is 1 to 32")
PATH = "/order/" if args.orders else "/item/"
numbers, lock = iter(range(args.requests)), threading.Lock()
took, copies, errors = [], Counter(), Counter()


def database_reads():
    try:
        with urllib.request.urlopen("http://db:8000/stats", timeout=5) as answer:
            return json.load(answer)["reads"]
    except OSError:
        return None


def one(n):
    request = urllib.request.Request(args.to + PATH + str(n % 20 + 1), method="POST" if args.orders else "GET",
                                     data=b"" if args.orders else None)
    start, copy, error = time.perf_counter(), None, None
    try:
        with urllib.request.urlopen(request, timeout=10) as answer:
            answer.read()
            copy = answer.headers.get("X-Copy", "?")
    except urllib.error.HTTPError as failed:
        error = "HTTP " + str(failed.code)
    except OSError:
        error = "no answer"
    with lock:
        took.append((time.perf_counter() - start) * 1000)
        copies.update([copy] if copy else [])
        errors.update([error] if error else [])


def sender():
    while True:
        with lock:
            n = next(numbers, None)
        if n is None:
            return
        one(n)


def percentile(p):
    ordered = sorted(took)
    return round(ordered[max(0, math.ceil(p / 100 * len(ordered)) - 1)])


reads = database_reads()
began = time.perf_counter()
threads = [threading.Thread(target=sender) for _ in range(args.at_once)]
for thread in threads:
    thread.start()
for thread in threads:
    thread.join()
seconds = time.perf_counter() - began
print(args.requests, "requests to", args.to + PATH + "<1 to 20>,", args.at_once, "at a time")
print("answered by:", ", ".join(name + " " + str(count) for name, count in sorted(copies.items())) or "nobody")
detail = ", ".join(kind + " " + str(count) for kind, count in sorted(errors.items()))
print("errors: " + str(sum(errors.values())) + (" (" + detail + ")" if errors else ""))
print("requests a second:", round(args.requests / seconds, 1))
print("latency in ms: p50 " + str(percentile(50)) + ", p95 " + str(percentile(95)) + ", p99 " + str(percentile(99)))
after = database_reads()
if reads is not None and after is not None and not args.orders:
    print("database reads:", after - reads)
