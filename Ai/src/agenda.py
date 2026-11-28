"""agenda.py —— 日历口（2026-11-26 记忆系统升级维修①·track-20261126-016 ①）。

「未来要发生的事」合表成一张清单：
  闹钟到期账（reward_system expectations 里带 deadline 的）＋ 日程账本（accounts\\日程账本.md 日期行）。
口径：重要东西不该靠翻该靠账——日历口一开，问「接下来有什么事」不许再说「不知道」。
只读件：不写不删；防空指针照家规（哪边坏了就少一边照常出表，不炸）。
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
LEDGER = ROOT / "accounts" / "日程账本.md"

_DATE_RE = re.compile(r"(\d{4})-(\d{2})-(\d{2})")


def _bells() -> list[dict]:
    """闹钟到期账：reward_system expectations 带 deadline 的（结清即销=expectation pop 后自动消失）。"""
    out = []
    try:
        import reward_system

        p = reward_system._state_file()
        st = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
        exp = st.get("expectations") or {}
    except Exception:
        return out
    for key, e in exp.items():
        dl = (e or {}).get("deadline")
        if not dl:
            continue
        m = _DATE_RE.search(str(dl))
        if not m:
            continue  # 坏日期宽容跳过（防空指针）
        out.append({"date": dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3))),
                    "text": str(key), "src": "闹钟"})
    return out


def _ledger(now: dt.datetime | None = None) -> list[dict]:
    """日程账本.md 表格行进日历：首列带 YYYY-MM-DD 的直接用；
    「每周X」「每晚/每天」这类 🔄 例行（2026-11-26 二轮）按下次出现日进表——
    无日期锚的例行也得进铃，不许永远不响。「待他点开确认」这种真没锚的仍不硬猜。"""
    out = []
    try:
        raw = LEDGER.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return out
    today = (now or dt.datetime.now()).date()
    week_re = re.compile(r"每(?:周|星期)([一二三四五六日天])")
    wk = {"一": 0, "二": 1, "三": 2, "四": 3, "五": 4, "六": 5, "日": 6, "天": 6}
    for line in raw.splitlines():
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 2 or cells[0].startswith("---") or cells[0] == "日期":
            continue
        if "✅" in line:
            continue  # 已完的不占位
        m = _DATE_RE.search(cells[0])
        if m:
            date = dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        else:
            mr = week_re.search(cells[0])
            if mr:  # 每周X：今天就是那天=今天，否则=下一个那天（T-1 也能预告）
                date = today + dt.timedelta(days=(wk[mr.group(1)] - today.weekday()) % 7)
            elif any(w in cells[0] for w in ("每晚", "每天", "每日")):
                date = today  # 天天的事=今天就该做
            else:
                continue
        text = cells[1].replace("**", "").replace("`", "")
        out.append({"date": date, "text": text[:60], "src": "日程账本"})
    return out


def _dedupe(items: list[dict]) -> list[dict]:
    """双响去重（2026-11-27 冲突冗余对账③·track-20261127-017）：同一件事若两本账各记一笔
    （同日期＋一方文本是另一方的子串），合成一条——src 合并标「闹钟＋日程账本」，text 取信息长的。
    口径保守：只认包含关系且两边文本非空，宁双响不漏响。"""
    out: list[dict] = []
    for x in items:
        hit = None
        for y in out:
            if y["date"] != x["date"] or not x["text"] or not y["text"]:
                continue
            if x["text"] in y["text"] or y["text"] in x["text"]:
                hit = y
                break
        if hit is None:
            out.append(dict(x))
            continue
        if hit["src"] != x["src"]:
            hit["src"] = "闹钟＋日程账本"
        if len(x["text"]) > len(hit["text"]):
            hit["text"] = x["text"]
    return out


def due_list(now: dt.datetime | None = None, days: float = 1.0) -> list[dict]:
    """催办铃口（2026-11-26 自查维修）：过期没结＋未来 days 天内到期的条目合表。

    口径：闹钟到点只响一天，日程账本欠的账（他亲口「你需要提醒我」那种）过期了
    也得有人喊——greet/checkup 的催办铃从这里进货。按日期升序，防空指针照旧。
    """
    now = now or dt.datetime.now()
    today = now.date()
    horizon = today + dt.timedelta(days=float(days))
    items = sorted(_dedupe(_bells() + _ledger(now)), key=lambda x: (x["date"], x["src"], x["text"]))
    return [x for x in items if x["date"] <= horizon]


def render(now: dt.datetime | None = None, days: float = 45.0) -> str:
    now = now or dt.datetime.now()
    today = now.date()
    items = sorted(_dedupe(_bells() + _ledger(now)), key=lambda x: (x["date"], x["src"], x["text"]))
    horizon = today + dt.timedelta(days=float(days))
    lines = []
    overdue = [x for x in items if x["date"] < today][-5:]
    ahead = [x for x in items if today <= x["date"] <= horizon]
    if overdue:
        lines.append("【过期没结·要清账】")
        for x in overdue:
            lines.append("  %s（%d 天前）%s〔%s〕" % (x["date"], (today - x["date"]).days, x["text"], x["src"]))
    if ahead:
        lines.append("【%.0f 天内要发生的事】" % float(days))
        for x in ahead:
            d = (x["date"] - today).days
            tag = "今天" if d == 0 else "还有 %d 天" % d
            lines.append("  %s（%s）%s〔%s〕" % (x["date"], tag, x["text"], x["src"]))
    if not lines:
        return "日历口：未来 %.0f 天内没有带日期的事——不对劲就去翻日程账本系统。" % float(days)
    return "日历口（闹钟到期账＋日程账本合表）：\n" + "\n".join(lines)


if __name__ == "__main__":
    import sys

    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8")
        except Exception:
            pass
    print(render())
