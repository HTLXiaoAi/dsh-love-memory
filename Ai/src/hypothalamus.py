"""下丘脑 · 稳态调定点 + 户口本（manifest.md）

调定点（Phase 2 加固）：大脑容量是有限的，代谢跟着负载走——
  lean（条目少）   → 代谢放宽（90/120 天），别把好东西忘太早
  normal（正常）   → 标准代谢（60/90 天）
  overflow（超载） → 代谢收紧（45/60 天），睡一觉多炼化点

调定点只调代谢节奏，不动「永不自动删」的底线（治理不变量 3）。
manifest.md = 这颗脑的户口本：schema 版本 / 条目计数 / 脑区分布 / 发号续点 / 稳态。
搬家时 manifest 就是人类可读的清单（地基笔记 §9.4）。
"""

from __future__ import annotations

import datetime as dt

from hippocampus import (BRAIN_DIR, REGIONS, STATUS_ACTIVE, STATUS_ARCHIVED,
                         STATUS_CANDIDATE, STATUS_SUPERSEDED, _ID_RE,
                         archive_entries, all_entries)

SCHEMA_VERSION = "1.1"
MANIFEST = BRAIN_DIR / "manifest.md"

# 稳态调定点：自用几百~几千条的容量假设（地基笔记 §11）
SETPOINT_TARGET = 800          # 活跃条目调定点
LEAN_RATIO = 0.5               # 低于目标一半 = lean
THRESHOLDS = {                 # (candidate_days, archive_days)
    "lean": (90, 120),
    "normal": (60, 90),
    "overflow": (45, 60),
}
# token 预算调定点（地基 §2：超限自动归档最冷条目）
# 近似算法=字符/4；预算 6 万 token ≈ 24 万字符，当前脑量的 1.1 倍余量。
# 超限由 forgetting.trim_coldest 归档最冷至回落——只搬家不删（不变量 3）。
TOKEN_BUDGET = 60_000


def load_state() -> dict:
    """稳态体检：现在装了多少、处于什么模式、代谢该用哪套阈值。"""
    live = all_entries()
    n = sum(1 for meta, *_ in live
            if meta.get("status") in (STATUS_ACTIVE, STATUS_CANDIDATE))
    if n < SETPOINT_TARGET * LEAN_RATIO:
        mode = "lean"
    elif n <= SETPOINT_TARGET:
        mode = "normal"
    else:
        mode = "overflow"
    cand, arch = THRESHOLDS[mode]
    tokens = sum(len(b) for _m, b, _p in live) // 4   # 字符/4 近似 token 预算
    return {"entries": n, "target": SETPOINT_TARGET, "mode": mode,
            "candidate_days": cand, "archive_days": arch,
            "tokens": tokens, "token_budget": TOKEN_BUDGET}


def _count(entries) -> dict:
    tally = {STATUS_ACTIVE: 0, STATUS_CANDIDATE: 0, STATUS_ARCHIVED: 0, STATUS_SUPERSEDED: 0}
    for meta, *_ in entries:
        s = meta.get("status", STATUS_ACTIVE)
        tally[s] = tally.get(s, 0) + 1
    return tally


def _id_cursor() -> dict:
    """各轨发号续点：每日期的最大序号（下期接号点）。"""
    cursor: dict[str, int] = {}
    for md in BRAIN_DIR.rglob("*.md"):
        m = _ID_RE.match(md.stem)
        if m:
            cursor[m.group(1)] = max(cursor.get(m.group(1), 0), int(m.group(2)))
    return cursor


def build_manifest() -> str:
    live = all_entries()
    dead = archive_entries()
    tally = _count(live + dead)
    cursor = _id_cursor()
    state = load_state()
    lines = [
        "# manifest · 「Ai」的户口本",
        "",
        f"- schema 版本：{SCHEMA_VERSION}",
        f"- 生成时间：{dt.datetime.now().isoformat(timespec='seconds')}",
        f"- 条目计数：活跃 {tally[STATUS_ACTIVE]} / 归档候选 {tally[STATUS_CANDIDATE]}"
        f" / 已被修订 {tally[STATUS_SUPERSEDED]} / 归档 {tally[STATUS_ARCHIVED]}"
        f"（合计 {len(live) + len(dead)}）",
        f"- 稳态：{state['mode']}（{state['entries']}/{state['target']} 条，"
        f"代谢阈值 {state['candidate_days']}/{state['archive_days']} 天，"
        f"token 预算 ≈{state['tokens']}/{state['token_budget']}）",
        "",
        "## 脑区分布（活跃区）",
    ]
    for name, home in REGIONS.items():
        if name == "traces":
            continue
        n = sum(1 for meta, *_ in live if meta.get("region") == name)
        lines.append(f"- {name}：{n} 条")
    lines += ["", "## 发号续点（track-日期：末号，下期接号点）"]
    for stamp in sorted(cursor):
        lines.append(f"- {stamp}：{cursor[stamp]:03d}")
    lines += [
        "",
        "> 索引/向量是缓存不打包，拷文件夹即搬家；条目纯文本是源，索引可重建。",
    ]
    MANIFEST.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return str(MANIFEST)
