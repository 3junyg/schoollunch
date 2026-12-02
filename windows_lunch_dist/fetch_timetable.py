# -*- coding: utf-8 -*-
"""컴시간알리미 학생용 웹 화면에서 시간표를 가져온다.

반환 형식 (fetch_today):
{
  "date": "YYYY-MM-DD",         # 표시 대상 날짜 (주말이면 다가오는 월요일)
  "weekday_label": "금",
  "periods": [{"period": 1, "time": "08:50", "subject": "공수1", "teacher": "김완*"}, ...],
  "_cached": bool,
}
"""
import copy
import datetime

import comci_view
import config

WEEKDAYS = "월화수목금토일"


def _resolve_teachers(timetable: dict, roster: list) -> dict:
    """컴시간 서버는 교사명을 '김완*'처럼 가려서 보낸다. 설정에 입력한 전체 이름
    명단에서 접두사가 정확히 한 명과 일치하면 전체 이름으로 바꿔 보여 준다."""
    if not roster:
        return timetable
    for period in timetable.get("periods", []):
        name = period.get("teacher") or ""
        if not name.endswith("*"):
            continue
        prefix = name.rstrip("*")
        if not prefix:
            continue
        matches = [full for full in roster
                   if isinstance(full, str) and full.startswith(prefix) and len(full) > len(prefix)]
        if len(matches) == 1:
            period["teacher"] = matches[0]
    return timetable


def _target_date(today: datetime.date = None) -> datetime.date:
    """주말이면 다가오는 월요일을 표시 대상으로."""
    d = today or datetime.date.today()
    if d.weekday() >= 5:  # 토(5), 일(6)
        d += datetime.timedelta(days=7 - d.weekday())
    return d


def fetch_today(cfg: dict, today: datetime.date = None) -> dict:
    grade = int(cfg.get("grade", 1))
    cls = int(cfg.get("class_num", 1))
    target = _target_date(today)

    try:
        cached = config.load_cache().get("timetable")
        if (cached and cached.get("source") != "neis" and cached.get("_edited")
                and cached.get("date") == target.isoformat()
                and cached.get("grade") == grade
                and cached.get("class_num") == cls):
            config.log("수정된 캐시 시간표 사용")
            return _resolve_teachers(copy.deepcopy(cached), cfg.get("teacher_names") or [])
    except Exception as e:
        config.log(f"수정된 캐시 시간표 검사 실패: {e!r}")

    try:
        periods = comci_view.fetch_periods(target, grade, cls)
        result = {
            "date": target.isoformat(),
            "weekday_label": WEEKDAYS[target.weekday()],
            "periods": periods,
            "source": "comcigan",
            "grade": grade,
            "class_num": cls,
            "_cached": False,
        }
        # 캐시에는 원본(마스킹된) 이름을 저장해 명단을 나중에 고쳐도 다시 매칭되게 한다
        config.save_cache_entry("timetable", result)
        return _resolve_teachers(copy.deepcopy(result), cfg.get("teacher_names") or [])
    except Exception as e:
        config.log(f"시간표: 조회 실패 ({e}), 캐시 사용")
        cached = config.load_cache().get("timetable")
        if (cached and cached.get("source") != "neis"
                and cached.get("grade", grade) == grade and cached.get("class_num", cls) == cls):
            cached = copy.deepcopy(cached)
            cached["_cached"] = True
            return _resolve_teachers(cached, cfg.get("teacher_names") or [])
        return {
            "date": target.isoformat(),
            "weekday_label": WEEKDAYS[target.weekday()],
            "periods": [],
            "_cached": True,
        }


if __name__ == "__main__":
    cfg = config.load_config()
    print(f"=== {cfg.get('grade', 1)}-{cfg.get('class_num', 1)} 시간표 ===")
    tt = fetch_today(cfg)
    print(f"{tt['date']} ({tt['weekday_label']})  캐시: {tt['_cached']}")
    for p in tt["periods"]:
        print(f"  {p['period']}교시 {p['time']:>5}  {p['subject']:<8} {p['teacher']}")
