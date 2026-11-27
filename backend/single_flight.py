from contextlib import contextmanager
from threading import Lock


class SingleFlight:
    """Serialize concurrent work for the same key without leaking locks."""

    def __init__(self):
        self._guard = Lock()
        self._entries = {}

    @contextmanager
    def acquire(self, key):
        with self._guard:
            entry = self._entries.get(key)
            if entry is None:
                entry = {"lock": Lock(), "users": 0}
                self._entries[key] = entry
            entry["users"] += 1

        entry["lock"].acquire()
        try:
            yield
        finally:
            entry["lock"].release()
            with self._guard:
                entry["users"] -= 1
                if entry["users"] == 0:
                    self._entries.pop(key, None)
