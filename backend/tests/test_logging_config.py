import logging
import unittest

from backend.logging_config import SecretRedactionFormatter


class LoggingConfigTests(unittest.TestCase):
    def test_formatter_redacts_secret_without_mutating_record(self):
        record = logging.LogRecord(
            "test",
            logging.INFO,
            __file__,
            1,
            "token=%s",
            ("ghp_abcdefghijklmnopqrstuvwxyz",),
            None,
        )
        formatter = SecretRedactionFormatter("%(message)s")

        output = formatter.format(record)

        self.assertEqual(output, "token=[REDACTED]")
        self.assertEqual(record.msg, "token=%s")
        self.assertEqual(record.args, ("ghp_abcdefghijklmnopqrstuvwxyz",))


if __name__ == "__main__":
    unittest.main()
