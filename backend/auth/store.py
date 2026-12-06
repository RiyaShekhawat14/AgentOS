"""Small key-value store for short-lived security data (failed logins, revoked tokens).

Uses Redis when REDIS_URL is set and reachable, so the data is shared by every backend
process and survives a restart. Falls back to memory in this process otherwise, so the
app keeps working (with per-process limits) when Redis is down.
"""
import os
import threading
import time

_RETRY_SECONDS = 30  # how long to wait before trying Redis again after a failure


class _MemoryStore:
    def __init__(self):
        self._data: dict[str, tuple[int, float]] = {}  # key -> (value, expires_at)
        self._lock = threading.Lock()

    def _alive(self, key: str, now: float) -> tuple[int, float] | None:
        item = self._data.get(key)
        if item and item[1] <= now:
            del self._data[key]
            return None
        return item

    def incr(self, key: str, ttl: int) -> int:
        """Add 1 and return the new value. The countdown starts with the first add."""
        now = time.monotonic()
        with self._lock:
            item = self._alive(key, now)
            value, expires = (item[0] + 1, item[1]) if item else (1, now + ttl)
            self._data[key] = (value, expires)
            return value

    def get(self, key: str) -> int:
        with self._lock:
            item = self._alive(key, time.monotonic())
            return item[0] if item else 0

    def set(self, key: str, value: int, ttl: int) -> None:
        with self._lock:
            self._data[key] = (value, time.monotonic() + ttl)

    def ttl(self, key: str) -> int:
        with self._lock:
            item = self._alive(key, time.monotonic())
            return max(1, int(item[1] - time.monotonic())) if item else 0

    def delete(self, key: str) -> None:
        with self._lock:
            self._data.pop(key, None)


class _RedisStore:
    def __init__(self, client):
        self.r = client

    def incr(self, key: str, ttl: int) -> int:
        value = self.r.incr(key)
        if value == 1:
            self.r.expire(key, ttl)
        return int(value)

    def get(self, key: str) -> int:
        return int(self.r.get(key) or 0)

    def set(self, key: str, value: int, ttl: int) -> None:
        self.r.set(key, value, ex=ttl)

    def ttl(self, key: str) -> int:
        return max(1, int(self.r.ttl(key)))

    def delete(self, key: str) -> None:
        self.r.delete(key)


class Store:
    """Tries Redis for every call and quietly uses memory while Redis is unavailable."""

    def __init__(self, url: str | None):
        self.url = url
        self.memory = _MemoryStore()
        self._redis: _RedisStore | None = None
        self._failed_at = 0.0
        self._warned = False

    def _backend(self):
        if not self.url:
            return self.memory
        if self._redis is None and time.monotonic() - self._failed_at > _RETRY_SECONDS:
            try:
                import redis
                client = redis.Redis.from_url(self.url, socket_timeout=1, socket_connect_timeout=1)
                client.ping()
                self._redis = _RedisStore(client)
            except Exception as e:
                self._failed_at = time.monotonic()
                if not self._warned:
                    print(f"Redis not reachable ({type(e).__name__}); using in-memory limits for now.")
                    self._warned = True
        return self._redis or self.memory

    def _call(self, name: str, *args):
        backend = self._backend()
        try:
            return getattr(backend, name)(*args)
        except Exception:
            if backend is self.memory:
                raise
            self._redis, self._failed_at = None, time.monotonic()  # Redis dropped: use memory
            return getattr(self.memory, name)(*args)

    def incr(self, key: str, ttl: int) -> int:
        return self._call("incr", key, ttl)

    def get(self, key: str) -> int:
        return self._call("get", key)

    def set(self, key: str, value: int, ttl: int) -> None:
        self._call("set", key, value, ttl)

    def ttl(self, key: str) -> int:
        return self._call("ttl", key)

    def delete(self, key: str) -> None:
        self._call("delete", key)


store = Store(os.getenv("REDIS_URL"))
