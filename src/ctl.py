"""The lab's switches, kept in the cache so that both copies of the app read the same ones.

    python3 ctl.py                 shows every switch
    python3 ctl.py cache on        cache-aside: an item is read from the cache, or from the
                                   database and then kept in the cache
    python3 ctl.py ttl 10          how many seconds an item stays in the cache
    python3 ctl.py invalidate on   a price change also deletes the item from the cache
    python3 ctl.py queue on        an order's receipt goes on the queue for the worker
    python3 ctl.py reset           every switch as the lab started, and the cache emptied
"""
import sys

import valkey

store = valkey.Valkey()
args = sys.argv[1:]
if args == ["reset"]:
    for key in ["setting:" + name for name in valkey.SETTINGS] + store.call("KEYS", "cache:*"):
        store.call("DEL", key)
elif len(args) == 2 and args[0] in valkey.SETTINGS:
    name, value = args
    if name == "ttl" and not (value.isdigit() and 1 <= int(value) <= 3600):
        sys.exit("ttl is a number of seconds from 1 to 3600")
    if name != "ttl" and value not in ("on", "off"):
        sys.exit(name + " is on or off")
    store.call("SET", "setting:" + name, value)
elif args:
    sys.exit(__doc__.strip())
print("   ".join(name + ": " + value for name, value in valkey.settings(store).items()))
