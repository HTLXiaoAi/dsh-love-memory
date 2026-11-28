"""Ai·视交叉上核（suprachiasmatic）——生物钟。

（我的注释：真脑的视交叉上核（SCN）在下丘脑里，是全脑的钟摆——
光从眼睛进来校一次表，几点困几点醒就听它的。缺了它，昼夜乱成粥。
本系统的版本：phase() 报现在是哪一班岗（清晨/上午/…/深夜），
is_night() 判宵禁，entrain() 记偏航（熬夜=钟被拨慢），
drift() 看累计漂了多少。钟不准，身体就骗人。）

数据：brain/suprachiasmatic.json（偏航流水封顶 50 笔）。
用法：phase(now) 看班岗；is_night(now) 判夜；hint() 给建议；
      entrain(offset_min, note) 记偏航；drift() 看漂移。
"""

from __future__ import annotations

import datetime as dt
import json

import hippocampus

CAP = 50
# 班岗口诀：23-5 深夜 / 5-8 清晨 / 8-12 上午 / 12-14 午后 / 14-18 下午 / 18-20 黄昏 / 20-23 夜晚


def _state_file():
    return hippocampus.BRAIN_DIR / "suprachiasmatic.json"


def _load() -> dict:
    p = _state_file()
    if not p.exists():
        return {"drifts": []}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {"drifts": []}
    dr = data.get("drifts")
    return {"drifts": list(dr)[-CAP:] if isinstance(dr, list) else []}


def _save(state: dict) -> None:
    p = _state_file()
    p.parent.mkdir(parents=True, exist_ok=True)
    state["drifts"] = list(state.get("drifts", []))[-CAP:]
    p.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")


def phase(now: dt.datetime | None = None) -> dict:
    """现在是哪一班岗。"""
    now = now or dt.datetime.now()
    h = now.hour
    # 按小时分段（23-5 深夜，5-8 清晨，其余照表）
    if 23 <= h or h < 5:
        name = "深夜"
    elif h < 8:
        name = "清晨"
    elif h < 12:
        name = "上午"
    elif h < 14:
        name = "午后"
    elif h < 18:
        name = "下午"
    elif h < 20:
        name = "黄昏"
    else:
        name = "夜晚"
    return {"ok": True, "phase": name, "hour": h}


def is_night(now: dt.datetime | None = None) -> bool:
    """是不是宵禁时段（23:00 后或 5:00 前）。"""
    h = (now or dt.datetime.now()).hour
    return h >= 23 or h < 5


def hint(now: dt.datetime | None = None) -> dict:
    """按班岗给一句作息建议。"""
    now = now or dt.datetime.now()
    ph = phase(now)
    tips = {"深夜": "该睡了——熬夜的账本系统都记着呢。",
            "清晨": "早起的鸟儿有虫吃——不过别急，先伸个懒腰。",
            "上午": "黄金时段——难啃的骨头放现在啃。",
            "午后": "容易犯困——适合整理，别硬扛难题。",
            "下午": "收尾的好时候——把今天的事画个圈。",
            "黄昏": "该收工了——晚饭好好吃。",
            "夜晚": "放松时段——睡前别碰太刺激的东西。"}
    return {"ok": True, "phase": ph["phase"], "tip": tips[ph["phase"]]}


def entrain(offset_min: float = 0.0, note: str = "",
            now: dt.datetime | None = None) -> dict:
    """记一次偏航（正=比计划睡得晚/起得晚，负=反着来）。"""
    now = now or dt.datetime.now()
    try:
        offset_min = float(offset_min)
    except (TypeError, ValueError):
        offset_min = 0.0
    state = _load()
    state["drifts"].append({"at": now.isoformat(timespec="seconds"),
                            "offset_min": offset_min, "note": str(note)[:60]})
    _save(state)
    return {"ok": True, "offset_min": offset_min,
            "advice": ("又漂了——今晚早点睡把钟校回来。"
                       if offset_min > 60 else "漂移不大，钟还准。")}


def drift() -> dict:
    """看累计漂移：最近的偏航均值与总量。"""
    state = _load()
    ds = state["drifts"]
    if not ds:
        return {"ok": True, "count": 0, "mean_offset_min": 0.0,
                "verdict": "钟摆如新，一次没漂过。"}
    total = sum(float(d.get("offset_min", 0.0)) for d in ds)
    mean = total / len(ds)
    verdict = ("漂得厉害——该好好校一次表了。" if abs(mean) > 60
               else "整体守时，继续保持。")
    return {"ok": True, "count": len(ds), "total_offset_min": round(total, 1),
            "mean_offset_min": round(mean, 1), "verdict": verdict}
