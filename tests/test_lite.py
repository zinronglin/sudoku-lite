"""PRD 第 6 節中可以自動驗的條件（#2 #3 #4 #10 #13 #14）。執行：見 README.md。"""
import datetime as dt
import json
import random
import sys
import time
from pathlib import Path

import pytest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import main as lite  # noqa: E402

D = dt.date


def is_valid_solution(s):
    units = [[r * 9 + c for c in range(9)] for r in range(9)]
    units += [[r * 9 + c for r in range(9)] for c in range(9)]
    units += [[(b // 3 * 3 + r) * 9 + b % 3 * 3 + c for r in range(3) for c in range(3)] for b in range(9)]
    return all(sorted(s[i] for i in u) == list(range(1, 10)) for u in units)


@pytest.mark.parametrize("difficulty", ["easy", "medium", "hard"])
def test_givens_in_range_unique_and_consistent(difficulty):      # 驗收 #2 #3
    lo, hi = lite.RANGES[difficulty]
    for seed in range(10):
        puzzle, solution = lite.generate(difficulty, random.Random(seed))
        assert lo <= sum(1 for v in puzzle if v) <= hi
        assert lite.count_solutions(puzzle, 2) == 1
        assert is_valid_solution(solution)
        assert all(v in (0, solution[i]) for i, v in enumerate(puzzle))


@pytest.mark.parametrize("difficulty", ["easy", "medium", "hard"])
def test_generate_under_one_second(difficulty):                   # 驗收 #4
    worst = 0.0
    for seed in range(10):
        t = time.perf_counter()
        lite.generate(difficulty, random.Random(1000 + seed))
        worst = max(worst, time.perf_counter() - t)
    assert worst < 1.0, f"{difficulty} 最慢 {worst:.2f}s"


def test_count_solutions_detects_multiple_and_invalid():
    assert lite.count_solutions([0] * 81, 2) == 2
    bad = [0] * 81
    bad[0] = bad[1] = 5                                           # 同列重複
    assert lite.count_solutions(bad, 2) == 0


def test_daily_same_day_same_puzzle():                            # 驗收 #10
    a = lite.daily_puzzle(D(2026, 11, 30))
    assert a == lite.daily_puzzle(D(2026, 11, 30))
    assert a != lite.daily_puzzle(D(2026, 12, 1))
    lo, hi = lite.RANGES["medium"]
    assert lo <= sum(1 for v in a[0] if v) <= hi


TODAY = D(2026, 11, 30)


@pytest.mark.parametrize("dates, expected", [                     # 驗收 #13：PRD 4.6 的六個例子
    ([], 0),
    (["2026-11-30"], 1),
    (["2026-11-28", "2026-11-29"], 2),
    (["2026-11-28", "2026-11-29", "2026-11-30"], 3),
    (["2026-11-27", "2026-11-28"], 0),
    (["2026-11-26", "2026-11-28", "2026-11-29", "2026-11-30"], 3),
])
def test_streak_examples(dates, expected):
    assert lite.streak(dates, TODAY) == expected


def test_streak_crosses_month_and_year():
    assert lite.streak(["2026-12-30", "2026-12-31", "2027-01-01"], D(2027, 1, 1)) == 3


def test_records_roundtrip(tmp_path):                             # 驗收 #14
    p = tmp_path / "rec.json"
    assert lite.load_records(p) == {}                             # 沒有檔案
    lite.save_records({"2026-11-30": 312}, p)
    assert lite.load_records(p) == {"2026-11-30": 312}
    assert not (tmp_path / "rec.json.tmp").exists()


@pytest.mark.parametrize("content", ["{oops", '{"daily": [1, 2]}', '{"daily": {"昨天": 5}}', "[]"])
def test_corrupt_file_renamed_to_bak(tmp_path, content):
    p = tmp_path / "rec.json"
    p.write_text(content, encoding="utf-8")
    assert lite.load_records(p) == {}
    assert not p.exists()
    assert (tmp_path / "rec.json.bak").read_text(encoding="utf-8") == content


def test_default_path_is_home(monkeypatch):
    monkeypatch.delenv("SUDOKU_LITE_FILE", raising=False)
    assert lite.record_path() == Path.home() / ".sudoku_lite.json"
    monkeypatch.setenv("SUDOKU_LITE_FILE", "x.json")
    assert lite.record_path() == Path("x.json")


def test_today_override(monkeypatch):
    monkeypatch.setenv("SUDOKU_TODAY", "2026-11-30")
    assert lite.today() == TODAY
    monkeypatch.delenv("SUDOKU_TODAY")
    assert lite.today() == D.today()


def test_saved_json_format(tmp_path):
    p = tmp_path / "rec.json"
    lite.save_records({"2026-11-30": 75}, p)
    assert json.loads(p.read_text(encoding="utf-8")) == {"daily": {"2026-11-30": 75}}
