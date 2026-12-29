#!/usr/bin/env bash
# What compose.yaml's header promises, checked from inside the lab's own network (curl, as the
# platform's terminal has it) and through docker exec, in the order the lesson runs it. Timings
# move from run to run, so they are held to the shape the lesson relies on; which copy answered,
# the errors, the database reads and the prices are held exactly. Run by check.sh.
set -euo pipefail
: "${NET:?run through test/check.sh}"
: "${WORKER:?run through test/check.sh}"
probe() { docker run --rm --network "$NET" lab-check-probe bash -c "$1"; }
has() { # has <output> <text that must be in it>...
  local out="$1"; shift
  for want in "$@"; do
    echo "$out" | grep -Fq -- "$want" || { echo "missing '$want' in: $out" >&2; exit 1; }
  done
}
lines() { # lines <output> <text that must be a whole line of it>...
  local out="$1"; shift
  for want in "$@"; do
    echo "$out" | grep -Fxq -- "$want" || { echo "missing line '$want' in: $out" >&2; exit 1; }
  done
}
in_lab() { docker exec "$WORKER" "$@"; }
per_second() { echo "$1" | sed -n 's/^requests a second: //p'; }
p50() { echo "$1" | sed -n 's/^latency in ms: p50 \([0-9]*\),.*/\1/p'; }

echo "- src/ holds exactly the files the compose file writes"
for f in valkey.py worker.py ctl.py load.py; do diff <(docker exec "$WORKER" cat "/tmp/$f") "$ROOT/src/$f"; done
for f in valkey.py app.py; do diff <(docker exec "$APP1" cat "/tmp/$f") "$ROOT/src/$f"; done
diff <(docker exec "$DB" cat /tmp/db.py) "$ROOT/src/db.py"

echo "- the shop answers on the lab's network, from both copies, and nothing answers outside it"
both=$(probe 'curl -s http://lb/item/3; curl -s http://lb/item/3')
has "$both" '"name": "rubber", "price": 85, "source": "database"' '"copy": "app1"' '"copy": "app2"'
probe 'if curl -s -m 4 -o /dev/null https://example.com; then echo "the lab reached the internet" >&2; exit 1; fi'

echo "- one copy, then two behind lb: the same reads, twice the requests a second"
one=$(in_lab python3 load.py --to http://app1:8000)
lines "$one" "80 requests to http://app1:8000/item/<1 to 20>, 4 at a time" "answered by: app1 80" "errors: 0" "database reads: 80"
two=$(in_lab python3 load.py)
lines "$two" "80 requests to http://lb/item/<1 to 20>, 4 at a time" "answered by: app1 40, app2 40" "errors: 0" "database reads: 80"
python3 -c "import sys; a, b = map(float, sys.argv[1:]); sys.exit(0 if b > 1.6 * a else 'two copies were not faster')" \
  "$(per_second "$one")" "$(per_second "$two")"

echo "- app2 stopped: app1 answers every request, with no errors, and the tail passes a second"
docker stop "$APP2" >/dev/null
sleep 5
stopped=$(in_lab python3 load.py)
lines "$stopped" "answered by: app1 80" "errors: 0"
# nginx keeps app2's last address on the internal network and tries it now and then: each try
# waits proxy_connect_timeout (1 s) before going to app1, so p99 passes a second.
p99=$(echo "$stopped" | sed -n 's/^latency in ms: .*, p99 \([0-9]*\)$/\1/p')
[ "$p99" -gt 1000 ] || { echo "no request waited for the stopped copy: p99 $p99" >&2; exit 1; }
docker start "$APP2" >/dev/null
sleep 8

echo "- the cache: 20 reads, then none, and a stale price until the TTL runs out"
lines "$(in_lab python3 ctl.py cache on)" "cache: on   ttl: 30   invalidate: off   queue: off"
lines "$(in_lab python3 load.py)" "database reads: 20" "errors: 0"
lines "$(in_lab python3 load.py)" "database reads: 0" "errors: 0"
has "$(probe 'curl -s -X PUT "http://lb/item/3?price=99"')" '"price": 99'
has "$(probe 'curl -s http://lb/item/3')" '"price": 85, "source": "cache"'

echo "- the queue: orders answer at once and the worker sends the receipts"
inline=$(in_lab python3 load.py --orders --requests 20)
lines "$inline" "answered by: app1 10, app2 10" "errors: 0"
lines "$(in_lab python3 ctl.py queue on)" "cache: on   ttl: 30   invalidate: off   queue: on"
queued=$(in_lab python3 load.py --orders --requests 20)
lines "$queued" "answered by: app1 10, app2 10" "errors: 0"
[ "$(p50 "$inline")" -ge 500 ] && [ "$(p50 "$queued")" -lt 200 ] || { echo "the queue did not speed orders up" >&2; exit 1; }
sleep 3
docker logs --tail 3 "$WORKER" | grep -Eq '^worker: sent the receipt for order [0-9]+ with [0-9]+ left on the queue$'

echo "- ctl.py refuses a TTL out of range and resets"
if out=$(in_lab python3 ctl.py ttl 0 2>&1); then echo "ttl 0 was accepted" >&2; exit 1; fi
lines "$out" "ttl is a number of seconds from 1 to 3600"
lines "$(in_lab python3 ctl.py reset)" "cache: off   ttl: 30   invalidate: off   queue: off"
