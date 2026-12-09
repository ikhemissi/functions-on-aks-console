import unittest
from datetime import datetime

from report import format_report


class FormatReportTests(unittest.TestCase):
    def test_an_empty_queue_is_reported_in_words(self):
        line = format_report(0, datetime(2026, 12, 9, 2, 0))

        self.assertEqual(line, "Report of 2026-12-09 02:00 UTC: no invoice request waiting")

    def test_one_request_is_singular(self):
        self.assertIn("1 invoice request waiting", format_report(1, datetime(2026, 12, 9)))

    def test_several_requests_are_counted(self):
        self.assertIn("12 invoice requests waiting", format_report(12, datetime(2026, 12, 9)))


if __name__ == "__main__":
    unittest.main()
