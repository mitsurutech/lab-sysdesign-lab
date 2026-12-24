"""A very small Valkey client, enough of its protocol (RESP) for this lab, and the lab's
switches, which are kept in the cache so that both copies of the app read the same ones."""
import socket

SETTINGS = {"cache": "off", "ttl": "30", "invalidate": "off", "queue": "off"}
BULK = b"\x24"  # the dollar sign that starts a string in RESP, written so compose leaves it alone


class Valkey:
    def __init__(self, host="cache", port=6379):
        self.address, self.sock, self.file = (host, port), None, None

    def close(self):
        if self.file:
            self.file.close()
            self.sock.close()
        self.file = None

    def call(self, *words):
        """Sends one command, such as call("SET", "key", "value"), and returns the reply."""
        data = b"*%d\r\n" % len(words)
        for word in words:
            word = str(word).encode()
            data += BULK + b"%d\r\n%s\r\n" % (len(word), word)
        for attempt in (1, 2):
            try:
                if self.file is None:
                    self.sock = socket.create_connection(self.address, timeout=5)
                    self.sock.settimeout(None)
                    self.file = self.sock.makefile("rb")
                self.sock.sendall(data)
                return self.reply()
            except OSError:
                self.close()
                if attempt == 2:
                    raise

    def reply(self):
        line = self.file.readline()
        if not line:
            raise ConnectionError("the cache closed the connection")
        kind, rest = line[:1], line[1:-2].decode()
        if kind == b"+":
            return rest
        if kind == b"-":
            raise RuntimeError(rest)
        if kind == b":":
            return int(rest)
        if kind == BULK:
            return None if rest == "-1" else self.file.read(int(rest) + 2)[:-2].decode()
        if kind == b"*":
            return None if rest == "-1" else [self.reply() for _ in range(int(rest))]
        raise ConnectionError("a reply this client cannot read")


def settings(store):
    """Every switch, as the cache holds it, or as the lab started when it holds none."""
    values = store.call("MGET", *["setting:" + name for name in SETTINGS])
    return {name: value or SETTINGS[name] for name, value in zip(SETTINGS, values)}
