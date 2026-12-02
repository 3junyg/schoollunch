"""Regression tests for the Comcigan source and the previous NEIS cache."""
import datetime
import unittest
from unittest.mock import patch

import fetch_timetable


class ComciganTimetable(unittest.TestCase):
    def setUp(self):
        self.cfg = {"grade": 1, "class_num": 2}
        self.day = datetime.date(2026, 11, 26)
        self.previous = {"date": self.day.isoformat(), "grade": 1, "class_num": 2,
                         "source": "neis", "periods": [{"subject": "공통영어2"}]}

    def test_replaces_neis_cache_and_keeps_comcigan_change_marker(self):
        periods = [{"period": 7, "subject": "과탐", "teacher": "이상", "time": "15:30", "changed": True}]
        with patch("config.load_cache", return_value={"timetable": self.previous}), \
             patch("config.save_cache_entry") as save, \
             patch("comci_view.fetch_periods", return_value=periods) as fetch:
            result = fetch_timetable.fetch_today(self.cfg, self.day)
        fetch.assert_called_once_with(self.day, 1, 2)
        self.assertEqual(result["source"], "comcigan")
        self.assertEqual(result["periods"], periods)
        save.assert_called_once_with("timetable", result)

    def test_neis_is_never_used_on_comcigan_failure(self):
        with patch("config.load_cache", return_value={"timetable": self.previous}), \
             patch("comci_view.fetch_periods", side_effect=RuntimeError("offline")):
            result = fetch_timetable.fetch_today(self.cfg, self.day)
        self.assertEqual(result["periods"], [])
        self.assertTrue(result["_cached"])

    def test_weekend_requests_monday(self):
        with patch("config.load_cache", return_value={}), patch("config.save_cache_entry"), \
             patch("comci_view.fetch_periods", return_value=[]) as fetch:
            fetch_timetable.fetch_today(self.cfg, datetime.date(2026, 11, 28))
        fetch.assert_called_once_with(datetime.date(2026, 11, 30), 1, 2)
