"""The worker: takes each order's receipt off the queue in the cache and sends it. Sending is
pretend: it waits 500 ms, as an email service might, and prints a line that docker logs
worker shows. Nothing leaves the lab."""
import json
import signal
import sys
import time

import valkey

RECEIPT_SECONDS = 0.5
signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))  # so docker stop worker stops it at once
queue = valkey.Valkey()
print("worker: waiting for receipts on the queue", flush=True)
while True:
    try:
        _, job = queue.call("BRPOP", "receipts", 0)
    except OSError:
        time.sleep(1)
        continue
    order = json.loads(job)
    time.sleep(RECEIPT_SECONDS)
    print("worker: sent the receipt for order", order["order"], "with",
          queue.call("LLEN", "receipts"), "left on the queue", flush=True)
