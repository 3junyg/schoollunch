"""Read the public student timetable as displayed by Comcigan's own web page."""
import datetime
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

URL = "http://comci.net:4082/st"
SCHOOL = "인천과학고등학교"


def fetch_periods(target, grade, class_num):
    """Run the page in its own WebView process, independent of the settings UI."""
    entry = [sys.executable]
    if not getattr(sys, "frozen", False):
        entry.append(str(Path(__file__).with_name("main.py")))
    with tempfile.TemporaryDirectory(prefix="schoolunch-") as directory:
        output = Path(directory) / "timetable.json"
        try:
            subprocess.run(
                [*entry, "--comci-view", target.isoformat(), f"{grade}-{class_num}", str(output)],
                timeout=35, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
            )
        except subprocess.TimeoutExpired:
            raise RuntimeError("컴시간 학생용 화면이 응답하지 않음") from None
        if not output.exists():
            raise RuntimeError("컴시간 학생용 화면을 열지 못함")
        result = json.loads(output.read_text(encoding="utf-8"))
        if "error" in result:
            raise RuntimeError(result["error"])
        return result["periods"]


def _wait_for(window, script, message, timeout=8):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = window.evaluate_js(script)
        if value:
            return value
        time.sleep(0.2)
    raise RuntimeError(message)


def _read_page(window, target, class_label):
    _wait_for(window, "Boolean(document.querySelector('#sc'))", "학교 검색란을 찾을 수 없음")
    window.evaluate_js("""
        document.querySelector('#sc').value = '인천과학고';
        document.querySelector('input[value="검색"]').click();
    """)
    school_link = (
        "[...document.querySelectorAll('#학교명단검색 a')].find("
        f"link => link.textContent.trim() === {json.dumps(SCHOOL)})"
    )
    _wait_for(window, f"Boolean({school_link})", "컴시간에서 인천과학고등학교를 찾을 수 없음")
    window.evaluate_js(f"({school_link}).click()")
    weeks = _wait_for(window, """
        (() => {
            const options = [...(document.querySelector('#nal')?.options || [])]
                .filter(o => /[0-9]{2}-[0-9]{2}-[0-9]{2}/.test(o.text));
            return options.length ? options.map(o => ({label: o.text, selected: o.selected})) : null;
        })()
    """, "조회할 주간 목록을 찾을 수 없음")
    for week in weeks:
        bounds = re.findall(r"\b(\d{2,4}-\d{2}-\d{2})\b", week["label"])
        if len(bounds) == 2:
            start, end = (datetime.date.fromisoformat("20" + d if len(d) == 8 else d)
                          for d in bounds)
            if start <= target <= end:
                if not week["selected"]:
                    _select_option(window, "nal", week["label"])
                break
    else:
        raise RuntimeError("컴시간에 해당 날짜의 시간표가 아직 없음")

    label = f"{'월화수목금토일'[target.weekday()]}({target.day})"
    _wait_for(window, f"document.body.innerText.includes({json.dumps(label)})",
              "컴시간에서 선택한 날짜를 찾을 수 없음")
    _select_option(window, "ba", class_label)
    grade, class_num = class_label.split("-")
    heading = f"제 {grade} 학년 {class_num} 반 시간표"
    return _wait_for(window, fr"""
        (() => {{
            const day = {json.dumps(label)};
            for (const table of document.querySelectorAll('table')) {{
                if (!table.getClientRects().length) continue;
                const rows = [...table.rows];
                if (!rows[0] || ![...rows[0].cells].some(
                    cell => cell.textContent.trim() === {json.dumps(heading)}
                )) continue;
                const column = [...(rows[1]?.cells || [])].findIndex(cell => cell.textContent.trim() === day);
                if (column < 1) continue;
                const periods = [];
                for (const row of rows.slice(2)) {{
                    const match = row.cells[0]?.textContent.trim().match(/^(\d+)\s*\((\d{{2}}:\d{{2}})\)/);
                    const cell = row.cells[column];
                    if (!match || !cell) continue;
                    const [subject = '', teacher = ''] = cell.innerText.trim().split(/\r?\n/);
                    periods.push({{period: Number(match[1]), time: match[2], subject: subject.trim(),
                                  teacher: teacher.trim(), changed: cell.classList.contains('변경')}});
                }}
                while (periods.length && !periods.at(-1).subject) periods.pop();
                return {{periods}};
            }}
            return null;
        }})()
    """, "선택한 반과 날짜의 컴시간 표를 찾을 수 없음")["periods"]


def _select_option(window, element_id, label):
    selector = json.dumps("#" + element_id)
    label = json.dumps(label)
    _wait_for(window, f"""
        (() => {{
            const field = document.querySelector({selector});
            const option = [...(field?.options || [])].find(o => o.text.trim() === {label}.trim());
            if (!option) return false;
            if (!option.selected) {{
                field.value = option.value;
                field.dispatchEvent(new Event('change', {{bubbles: true}}));
            }}
            return true;
        }})()
    """, "컴시간 날짜 또는 학급 선택 항목을 찾을 수 없음")


def run_worker(date_text, class_label, output):
    import webview

    window = webview.create_window("Schoolunch · 컴시간 조회", URL, hidden=True)

    def collect():
        try:
            if not window.events.loaded.wait(12):
                raise RuntimeError("컴시간 학생용 화면 로딩 시간 초과")
            result = {"periods": _read_page(window, datetime.date.fromisoformat(date_text), class_label)}
        except Exception as exc:
            result = {"error": str(exc)}
        try:
            Path(output).write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
        finally:
            window.destroy()

    webview.start(collect, gui="edgechromium" if sys.platform == "win32" else None)
