# -*- coding: utf-8 -*-
"""D-day 일정 파싱·표시 테스트."""
import datetime
import unittest

import dday
import render


class DdayTests(unittest.TestCase):
    today = datetime.date(2026, 12, 3)

    def test_parse_formats(self):
        self.assertEqual(dday.parse_line("2026-12-15 기말고사"), {"date": "2026-12-15", "name": "기말고사"})
        self.assertEqual(dday.parse_line("2026.1.5. 겨울 방학"), {"date": "2026-01-05", "name": "겨울 방학"})
        self.assertIsNone(dday.parse_line("기말고사"))
        self.assertIsNone(dday.parse_line("2026-02-30 없는 날"))

    def test_normalize_mixed_and_broken(self):
        events = dday.normalize(["2027-01-05 방학", {"date": "2026-12-15", "name": "기말"},
                                 {"date": "bad", "name": "x"}, 3, None, "메모"])
        self.assertEqual([e["name"] for e in events], ["기말", "방학"])
        self.assertEqual(dday.normalize("not a list"), [])

    def test_upcoming_skips_past_and_sorts(self):
        events = ["2026-12-01 지난 일정", "2027-01-05 방학", "2026-12-15 기말고사", "2026-12-03 오늘 일정"]
        self.assertEqual(dday.upcoming(events, self.today),
                         [("D-DAY", "오늘 일정"), ("D-12", "기말고사")])
        self.assertEqual(dday.text(events, self.today, limit=1), "D-DAY 오늘 일정")
        self.assertEqual(dday.text([], self.today), "")

    def test_render_with_dday_all_themes(self):
        cfg = {"grade": 1, "class_num": 2, "quote_enabled": False,
               "dday_events": [{"date": "2099-01-01", "name": "아주 먼 미래의 아주 긴 일정 이름"}]}
        meals = {"중식": ["밥"], "석식": ["국"], "조식": []}
        tt = {"date": "2026-12-03", "weekday_label": "목", "periods": [
            {"period": 1, "time": "08:50", "subject": "수학", "teacher": "김*"}]}
        for theme in ("daily", "black_on_white", "cyber_terminal"):
            image = render.render_wallpaper_image(meals, tt, {**cfg, "ui_theme": theme}, size=(1280, 720))
            self.assertEqual(image.size, (1280, 720))


if __name__ == "__main__":
    unittest.main()
