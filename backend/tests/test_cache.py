import unittest

from backend.cache import TTLCache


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

    def test_zero_ttl_does_not_store_entries(self):
        cache = TTLCache(max_entries=2, ttl_seconds=0)

        cache.set("key", "value")

        self.assertIsNone(cache.get("key"))
        self.assertEqual(len(cache), 0)


if __name__ == "__main__":
    unittest.main()
