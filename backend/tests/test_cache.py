import threading
import unittest

from backend.cache import TTLCache
from backend.single_flight import SingleFlight


class TTLCacheTests(unittest.TestCase):
    def test_evicts_least_recently_used_entry(self):
        cache = TTLCache(max_entries=2, ttl_seconds=60)
        cache.set("one", 1)
        cache.set("two", 2)
        self.assertEqual(cache.get("one"), 1)
        cache.set("three", 3)

        self.assertIsNone(cache.get("two"))
        self.assertEqual(len(cache), 2)

    def test_expires_entries(self):
        now = [0]
        cache = TTLCache(max_entries=2, ttl_seconds=10, clock=lambda: now[0])
        cache.set("key", "value")
        now[0] = 10

        self.assertIsNone(cache.get("key"))


class SingleFlightTests(unittest.TestCase):
    def test_serializes_the_same_key(self):
        single_flight = SingleFlight()
        barrier = threading.Barrier(3)
        active = 0
        maximum_active = 0
        state_lock = threading.Lock()

        def work():
            nonlocal active, maximum_active
            barrier.wait()
            with single_flight.acquire("same"):
                with state_lock:
                    active += 1
                    maximum_active = max(maximum_active, active)
                with state_lock:
                    active -= 1

        threads = [threading.Thread(target=work) for _ in range(2)]
        for thread in threads:
            thread.start()
        barrier.wait()
        for thread in threads:
            thread.join()

        self.assertEqual(maximum_active, 1)


if __name__ == "__main__":
    unittest.main()
