"""Which requests `shipit serve` accepts.

The served agent has real tools, and a web page open in the developer's browser
can reach 127.0.0.1. Three checks keep pages out:

* a POST must be ``application/json``: a page can send ``text/plain`` without a
  CORS preflight, but not JSON;
* a request that names a browser ``Origin`` must name an allowed one;
* on a loopback address the ``Host`` must be a loopback name, which stops a
  DNS-rebinding page that points its own domain at 127.0.0.1.

Bound anywhere else the server always needs a key; one is generated if none
was given.
"""

from __future__ import annotations

import hmac
import ipaddress
import threading
import time
from collections import deque
from typing import Any, Callable

__all__ = ["RateLimiter", "is_loopback", "key_matches", "request_problem"]

_LOOPBACK_NAMES = frozenset({"localhost", "localhost.", "ip6-localhost"})


def is_loopback(host: str) -> bool:
    """Whether *host* (a bind address or a Host header's name) is this machine only."""
    name = host.strip().strip("[]").lower()
    if name in _LOOPBACK_NAMES:
        return True
    try:
        return ipaddress.ip_address(name).is_loopback
    except ValueError:
        return False


def key_matches(header: str, key: str) -> bool:
    """A Bearer header against the key, in constant time."""
    return hmac.compare_digest(header.encode(), f"Bearer {key}".encode())


def _host_name(header: str) -> str:
    header = header.strip()
    if header.startswith("["):
        return header[1:].split("]", 1)[0]
    return header.rsplit(":", 1)[0] if header.count(":") == 1 else header


def request_problem(
    headers: Any, *, post: bool, bound_host: str, allowed_origins: frozenset[str]
) -> tuple[int, str] | None:
    """``(status, message)`` for a request to refuse, or ``None`` to serve it."""
    if is_loopback(bound_host) and not is_loopback(_host_name(headers.get("Host", ""))):
        return 421, "This server answers only to localhost."
    origin = headers.get("Origin")
    if origin and origin.rstrip("/") not in allowed_origins:
        return 403, f"Origin {origin} is not allowed; start the server with allowed_origins to permit it."
    if post and not headers.get("Content-Type", "").split(";")[0].strip().lower() == "application/json":
        return 415, "Send the request body as application/json."
    return None


class RateLimiter:
    """At most *per_minute* requests per client over any sliding 60 seconds."""

    WINDOW = 60.0

    def __init__(self, per_minute: int, *, clock: Callable[[], float] = time.monotonic) -> None:
        if per_minute < 1:
            raise ValueError(f"rate limit must be at least 1 request per minute, not {per_minute}")
        self.per_minute = per_minute
        self._clock = clock
        self._seen: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def wait_for(self, client: str) -> float | None:
        """Count a request from *client*; ``None`` to serve it, else seconds until it may retry."""
        with self._lock:
            now = self._clock()
            # Forget clients whose window has emptied, so the table stays bounded.
            for key in [k for k, times in self._seen.items() if times[-1] <= now - self.WINDOW]:
                del self._seen[key]
            times = self._seen.setdefault(client, deque())
            while times and times[0] <= now - self.WINDOW:
                times.popleft()
            if len(times) >= self.per_minute:
                return times[0] + self.WINDOW - now
            times.append(now)
            return None
