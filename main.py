# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""數獨簡化版：基本玩法 + 暫停 + 每日挑戰。規格見 PRD.md。執行：uv run main.py"""
import datetime as dt
import json
import os
import random
import sys
import tkinter as tk
from pathlib import Path
from tkinter import messagebox

sys.dont_write_bytecode = True

RANGES = {"easy": (40, 45), "medium": (32, 36), "hard": (26, 30)}   # 題目格數（PRD 4.1）
LABEL = {"easy": "簡單", "medium": "中等", "hard": "困難"}

# ───────────── 解題與產題（不依賴畫面，tests/ 直接測） ─────────────
ROW = [i // 9 for i in range(81)]
COL = [i % 9 for i in range(81)]
BOX = [(i // 27) * 3 + (i % 9) // 3 for i in range(81)]
ALL_DIGITS = 0b1111111110          # 第 1–9 位元代表數字 1–9


def count_solutions(grid, limit=2, rng=None, out=None):
    """回溯搜尋，每步挑候選最少的空格。回傳解的個數（數到 limit 就停）；out 是 list 時放入第一個解。"""
    g = list(grid)
    rows, cols, boxes = [0] * 9, [0] * 9, [0] * 9
    for i, v in enumerate(g):
        if v:
            b = 1 << v
            if (rows[ROW[i]] | cols[COL[i]] | boxes[BOX[i]]) & b:
                return 0                                   # 題目本身就有重複
            rows[ROW[i]] |= b; cols[COL[i]] |= b; boxes[BOX[i]] |= b
    empties = [i for i in range(81) if not g[i]]
    found = 0

    def search():
        nonlocal found
        best, best_mask, best_n = -1, 0, 10
        for i in empties:
            if not g[i]:
                m = ALL_DIGITS & ~(rows[ROW[i]] | cols[COL[i]] | boxes[BOX[i]])
                n = m.bit_count()
                if n < best_n:
                    best, best_mask, best_n = i, m, n
                    if n <= 1:
                        break
        if best < 0:                                       # 沒有空格：找到一個解
            found += 1
            if out is not None and not out:
                out.extend(g)
            return found >= limit
        digits = [d for d in range(1, 10) if best_mask >> d & 1]
        if rng:
            rng.shuffle(digits)
        r, c, x = ROW[best], COL[best], BOX[best]
        for d in digits:
            b = 1 << d
            g[best] = d; rows[r] |= b; cols[c] |= b; boxes[x] |= b
            if search():
                return True
            g[best] = 0; rows[r] ^= b; cols[c] ^= b; boxes[x] ^= b
        return False

    search()
    return found


def generate(difficulty, rng=None):
    """產生 (題目, 答案)。先隨機填滿一個合法盤面，再隨機挖空，每挖一格都確認仍是唯一解。"""
    rng = rng or random.Random()
    lo, hi = RANGES[difficulty]
    while True:
        solution = []
        count_solutions([0] * 81, 1, rng, solution)
        target = rng.randint(lo, hi)
        puzzle, givens = solution[:], 81
        order = list(range(81))
        rng.shuffle(order)
        for i in order:
            if givens == target:
                return puzzle, solution
            keep, puzzle[i] = puzzle[i], 0
            if count_solutions(puzzle, 2) == 1:
                givens -= 1
            else:
                puzzle[i] = keep                           # 挖了會多解，放回去
        if givens == target:
            return puzzle, solution
        # 挖不到目標格數（困難偶爾會）就整題重來


def daily_puzzle(date):
    """每日挑戰：日期當種子，同一天永遠同一題；難度固定中等（PRD 4.5）。"""
    return generate("medium", random.Random(f"daily-{date.isoformat()}"))


def today():
    s = os.environ.get("SUDOKU_TODAY")                    # 測試用：指定今天日期
    return dt.date.fromisoformat(s) if s else dt.date.today()


def streak(dates, today):
    """連續天數：從今天往回數；今天還沒做就從昨天開始數（PRD 4.6）。"""
    done = {dt.date.fromisoformat(d) if isinstance(d, str) else d for d in dates}
    day = today if today in done else today - dt.timedelta(days=1)
    n = 0
    while day in done:
        n += 1
        day -= dt.timedelta(days=1)
    return n


# ───────────── 存檔：只存每日挑戰完成紀錄 {日期: 用時秒數}（PRD 4.7） ─────────────
def record_path():
    return Path(os.environ.get("SUDOKU_LITE_FILE") or Path.home() / ".sudoku_lite.json")


def load_records(path=None):
    path = Path(path or record_path())
    try:
        daily = json.loads(path.read_text(encoding="utf-8"))["daily"]
        if not isinstance(daily, dict):
            raise ValueError("daily 不是物件")
        return {dt.date.fromisoformat(k).isoformat(): int(v) for k, v in daily.items()}
    except FileNotFoundError:
        return {}
    except (OSError, ValueError, KeyError, TypeError):
        try:                                               # 壞檔改名保留，當作沒有紀錄
            os.replace(path, path.with_name(path.name + ".bak"))
        except OSError:
            pass
        return {}


def save_records(daily, path=None):
    path = Path(path or record_path())
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps({"daily": daily}, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)                                  # 先寫暫存檔再取代，寫到一半當掉也不會壞


def fmt(sec):
    return f"{sec // 60:02d}:{sec % 60:02d}"


# ───────────── 畫面 ─────────────
CELL, EDGE = 56, 3                                         # 格子邊長；外框粗線的留白
UI = {"win32": "Microsoft JhengHei UI", "darwin": "PingFang TC"}.get(sys.platform, "Noto Sans CJK TC")
C = {"bg": "#EEF2F7", "cell": "#FFFFFF", "sel": "#C9DAF8", "thin": "#C3CBD8", "thick": "#2E3645",
     "given": "#1F2933", "user": "#2F66DE", "wrong": "#D22929", "wrong_bg": "#FCE6E6",
     "cover": "#DDE3EC", "sub": "#5B6675"}


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("數獨簡化版")
        self.configure(bg=C["bg"])
        self.resizable(False, False)
        self.records = load_records()
        self.diff = tk.StringVar(value=LABEL["medium"])

        bar = tk.Frame(self, bg=C["bg"])
        bar.pack(fill="x", padx=10, pady=(10, 0))
        btn = dict(font=(UI, 11), padx=8)
        menu = tk.OptionMenu(bar, self.diff, *LABEL.values())
        menu.config(font=(UI, 11))
        menu.pack(side="left")
        tk.Button(bar, text="新局", command=self.new_game, **btn).pack(side="left", padx=(6, 0))
        tk.Button(bar, text="每日挑戰", command=self.daily, **btn).pack(side="left", padx=(6, 0))
        self.pause_btn = tk.Button(bar, text="⏸ 暫停", width=7, command=self.toggle_pause, **btn)
        self.pause_btn.pack(side="left", padx=(6, 0))
        lbl = dict(bg=C["bg"], fg=C["given"], font=(UI, 11))
        self.streak_lbl = tk.Label(bar, **lbl)
        self.streak_lbl.pack(side="right")
        self.time_lbl = tk.Label(bar, text="00:00", width=6, **{**lbl, "font": (UI, 12, "bold")})
        self.time_lbl.pack(side="right", padx=8)
        self.mode_lbl = tk.Label(bar, **lbl)
        self.mode_lbl.pack(side="right", padx=(16, 0))

        side = CELL * 9 + EDGE * 2
        self.canvas = tk.Canvas(self, width=side, height=side, bg=C["cell"], highlightthickness=0)
        self.canvas.pack(padx=10, pady=10)
        self.canvas.bind("<Button-1>", self.on_click)
        self.bind("<Key>", self.on_key)
        self.bind("<Unmap>", self.on_unmap)

        self.start("medium")                               # 一打開就是一局中等題
        self.after(1000, self.tick)

    # ---- 開局 ----
    def start(self, difficulty, mode="free", date=None):
        self.puzzle, self.solution = daily_puzzle(date) if mode == "daily" else generate(difficulty)
        self.values = self.puzzle[:]
        self.mode, self.date = mode, date
        self.sel, self.elapsed, self.paused, self.done = None, 0, False, False
        self.mode_lbl.config(text=f"每日挑戰 {date.isoformat()}" if mode == "daily" else LABEL[difficulty])
        self.pause_btn.config(text="⏸ 暫停")
        self.time_lbl.config(text=fmt(0))
        self.update_streak()
        self.draw()

    def new_game(self):
        if self.mode == "daily" and not self.done and not messagebox.askyesno(
                "放棄每日挑戰", "今日挑戰還沒完成，確定要放棄嗎？", parent=self):
            return
        self.start(next(k for k, v in LABEL.items() if v == self.diff.get()))

    def daily(self):
        d = today()
        if d.isoformat() in self.records:
            messagebox.showinfo("每日挑戰", f"今天已完成，用時 {fmt(self.records[d.isoformat()])}，"
                                f"連續 {streak(self.records, d)} 天", parent=self)
            return
        if self.mode == "daily" and self.date == d and not self.done:
            return                                         # 已經在玩今日題
        self.start("medium", "daily", d)

    def update_streak(self):
        self.streak_lbl.config(text=f"連續 {streak(self.records, today())} 天")

    # ---- 計時與暫停 ----
    def tick(self):
        if not self.paused and not self.done:
            self.elapsed += 1
            self.time_lbl.config(text=fmt(self.elapsed))
        self.after(1000, self.tick)

    def toggle_pause(self):
        if self.done:
            return                                         # 完成的局不能暫停
        self.paused = not self.paused
        self.pause_btn.config(text="▶ 繼續" if self.paused else "⏸ 暫停")
        self.draw()

    def on_unmap(self, e):
        if e.widget is self and not self.paused and not self.done:
            self.toggle_pause()                            # 視窗縮小時自動暫停

    # ---- 輸入 ----
    def on_click(self, e):
        if self.paused or self.done:
            return
        r, c = (e.y - EDGE) // CELL, (e.x - EDGE) // CELL
        if 0 <= r < 9 and 0 <= c < 9:
            self.sel = r * 9 + c
            self.draw()

    def on_key(self, e):
        k, ch = e.keysym, e.char
        if k == "Escape":
            self.toggle_pause()
            return
        if self.paused or self.done:
            return
        moves = {"Up": (-1, 0), "Down": (1, 0), "Left": (0, -1), "Right": (0, 1)}
        if k in moves:
            if self.sel is None:
                self.sel = 40
            else:
                r, c = divmod(self.sel, 9)
                dr, dc = moves[k]
                self.sel = min(8, max(0, r + dr)) * 9 + min(8, max(0, c + dc))
            self.draw()
            return
        if self.sel is None or self.puzzle[self.sel]:
            return                                         # 沒選格子，或是題目格（不能改）
        if ch and ch in "123456789":
            self.values[self.sel] = int(ch)
        elif k in ("Delete", "BackSpace") or ch == "0":
            self.values[self.sel] = 0
        else:
            return
        self.draw()
        if self.values == self.solution:
            self.finish()

    def finish(self):
        self.done, self.sel = True, None
        self.draw()
        msg = f"完成！用時 {fmt(self.elapsed)}"
        if self.mode == "daily":
            self.records[self.date.isoformat()] = self.elapsed
            try:
                save_records(self.records)
            except OSError as ex:
                msg += f"\n（紀錄存檔失敗：{ex}）"
            self.update_streak()
            msg += f"\n每日挑戰連續 {streak(self.records, today())} 天"
        messagebox.showinfo("完成", msg, parent=self)

    # ---- 繪製 ----
    def draw(self):
        cv, S, O = self.canvas, CELL * 9, EDGE
        cv.delete("all")
        if self.paused:                                    # 暫停：整個盤面蓋住，看不到數字
            cv.create_rectangle(0, 0, S + 2 * O, S + 2 * O, fill=C["cover"], outline="")
            cv.create_text(O + S / 2, O + S / 2 - 16, text="已暫停", font=(UI, 24, "bold"), fill=C["given"])
            cv.create_text(O + S / 2, O + S / 2 + 22, text="按 Esc 或「▶ 繼續」回到遊戲",
                           font=(UI, 12), fill=C["sub"])
            return
        for i in range(81):
            r, c = divmod(i, 9)
            x, y, v = O + c * CELL, O + r * CELL, self.values[i]
            wrong = bool(v) and v != self.solution[i]
            fill = C["sel"] if i == self.sel else C["wrong_bg"] if wrong else C["cell"]
            cv.create_rectangle(x, y, x + CELL, y + CELL, fill=fill, outline="")
            if v:
                given = bool(self.puzzle[i])
                cv.create_text(x + CELL / 2, y + CELL / 2, text=str(v),
                               fill=C["given"] if given else C["wrong"] if wrong else C["user"],
                               font=(UI, 20, "bold" if given else "normal"))
        for k in range(10):                                # 宮線粗、格線細
            w, col = (3, C["thick"]) if k % 3 == 0 else (1, C["thin"])
            p = O + k * CELL
            cv.create_line(p, O, p, O + S, width=w, fill=col)
            cv.create_line(O, p, O + S, p, width=w, fill=col)


if __name__ == "__main__":
    App().mainloop()
