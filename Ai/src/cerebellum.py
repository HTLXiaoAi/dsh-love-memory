"""Ai·小脑（cerebellum）——时序校准。

（我的注释：基底核存「做什么」，小脑管「做得顺」——催睡前的火候、
提醒的准点率，不是设定出来的，是实测偏移慢慢校出来的。每次都晚 10
分钟，下次就该早 10 分钟开口。真实的小脑让动作丝滑，本系统的小脑让
催促不烦人。）

数据：brain/cerebellum.json（各例行的实测偏移，每例封顶 20 笔）。
用法：record(routine, planned, actual) 记一笔；drift(routine) 看均值；when(routine, planned) 出校准建议。
"""

from __future__ import annotations

import datetime as dt
import json

import hippocampus

SAMPLE_CAP = 20
ROUTINE_CAP = 30


def _state_file():
    return hippocampus.BRAIN_DIR / "cerebellum.json"


def _load() -> dict:
    p = _state_file()
    if not p.exists():
        return {"routines": {}}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {"routines": {}}
    rt = data.get("routines")
    return {"routines": rt if isinstance(rt, dict) else {}}


def _save(state: dict) -> None:
    p = _state_file()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")


def record(routine: str, planned: str, actual: str) -> dict:
    """记一笔实测偏移（分钟）。时间格式坏了拒收不炸。"""
    if not routine:
        return {"ok": False, "error": "例行要有个名字"}
    try:
        p = dt.datetime.fromisoformat(planned)
        a = dt.datetime.fromisoformat(actual)
    except (ValueError, TypeError):
        return {"ok": False, "error": "planned/actual 要 ISO 时间（2026-11-15T23:00:00）"}
    offset = round((a - p).total_seconds() / 60.0, 1)
    state = _load()
    rt = state["routines"]
    if routine not in rt and len(rt) >= ROUTINE_CAP:
        rt.pop(next(iter(rt)))
    lst = rt.setdefault(routine, [])
    lst.append(offset)
    while len(lst) > SAMPLE_CAP:
        lst.pop(0)
    _save(state)
    return {"ok": True, "routine": routine, "offset_min": offset}


def drift(routine: str) -> dict:
    """该例行的平均偏移（正=偏晚，负=偏早）。"""
    state = _load()
    lst = state["routines"].get(routine, [])
    if not lst:
        return {"ok": True, "routine": routine, "n": 0, "mean_offset_min": 0.0}
    mean = round(sum(lst) / len(lst), 1)
    return {"ok": True, "routine": routine, "n": len(lst), "mean_offset_min": mean}


def when(routine: str, planned: str) -> dict:
    """校准建议：按历史偏移把下次时间挪一挪（晚了就提早点）。"""
    try:
        p = dt.datetime.fromisoformat(planned)
    except (ValueError, TypeError):
        return {"ok": False, "error": "planned 要 ISO 时间"}
    d = drift(routine)
    if d["n"] == 0:
        return {"ok": True, "suggested": planned, "mean_offset_min": 0.0,
                "note": "还没有实测样本，按计划来"}
    sug = p - dt.timedelta(minutes=d["mean_offset_min"])
    return {"ok": True, "suggested": sug.isoformat(timespec="seconds"),
            "mean_offset_min": d["mean_offset_min"]}
