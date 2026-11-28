"""Ai·前扣带回（anterior_cingulate）——惊讶表。

（我的注释：真脑的前扣带回（ACC）专管两件事：撞上冲突就报警、
算一算值不值得费劲。它是「猜错了要修正」这个循环里的裁判——
没有它，预测误差没人听得见。本系统的版本：expected 跟 actual 一比，
差多少就记多少；差距大到刺眼就喊一声「不对劲」。
它不判谁的错，只负责说「这里对不上」。）

数据：brain/anterior_cingulate.json（冲突流水封顶 60 笔 + 努力计分）。
用法：conflict(kind, expected, actual, note) 记一次冲突；
      effort(cost) 记一笔努力；tally() 看近况读数。
"""

from __future__ import annotations

import datetime as dt
import json

import hippocampus

EVENT_CAP = 60
ALARM_GAP = 3.0


def _state_file():
    return hippocampus.BRAIN_DIR / "anterior_cingulate.json"


def _load() -> dict:
    p = _state_file()
    if not p.exists():
        return {"conflicts": [], "effort": 0.0}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {"conflicts": [], "effort": 0.0}
    cf = data.get("conflicts")
    try:
        effort = float(data.get("effort", 0.0))
    except (TypeError, ValueError):
        effort = 0.0
    return {"conflicts": list(cf)[-EVENT_CAP:] if isinstance(cf, list) else [],
            "effort": effort}


def _save(state: dict) -> None:
    p = _state_file()
    p.parent.mkdir(parents=True, exist_ok=True)
    state["conflicts"] = list(state.get("conflicts", []))[-EVENT_CAP:]
    p.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")


def _gap(expected, actual) -> float:
    """误差幅度：能减就减，不能减就看像不像（0/1）。"""
    try:
        return abs(float(actual) - float(expected))
    except (TypeError, ValueError):
        return 0.0 if str(expected) == str(actual) else 1.0


def conflict(kind: str, expected, actual, note: str = "",
             now: dt.datetime | None = None) -> dict:
    """记一次冲突/误差。kind 照收（不对劲就是不对劲），gap 大了报警。"""
    now = now or dt.datetime.now()
    g = _gap(expected, actual)
    state = _load()
    state["conflicts"].append({"at": now.isoformat(timespec="seconds"),
                               "kind": str(kind)[:20], "gap": round(g, 2),
                               "expected": str(expected)[:40],
                               "actual": str(actual)[:40], "note": note[:80]})
    _save(state)
    alarm = g >= ALARM_GAP
    return {"ok": True, "kind": kind, "gap": round(g, 2), "alarm": alarm,
            "advice": ("差得有点远，值得慢下来查一遍。"
                       if alarm else "记下了，毛刺在案。")}


def effort(cost: float = 1.0, note: str = "") -> dict:
    """记一笔努力（谁在硬撑什么，ACC 的另一份工）。"""
    try:
        cost = max(0.0, float(cost))
    except (TypeError, ValueError):
        cost = 1.0
    state = _load()
    state["effort"] = round(state["effort"] + cost, 2)
    _save(state)
    return {"ok": True, "cost": cost, "effort_total": state["effort"]}


def tally(now: dt.datetime | None = None) -> dict:
    """近况读数：24h 冲突数、误差热区、努力总分。"""
    now = now or dt.datetime.now()
    state = _load()
    recent, kinds = [], {}
    for e in state["conflicts"]:
        try:
            at = dt.datetime.fromisoformat(str(e.get("at", "")))
        except (ValueError, TypeError):
            continue
        if (now - at).total_seconds() <= 86400:
            recent.append(e)
            k = str(e.get("kind", "?"))
            kinds[k] = kinds.get(k, 0) + 1
    top = sorted(kinds.items(), key=lambda kv: -kv[1])[:3]
    return {"ok": True, "conflicts_24h": len(recent),
            "hot_kinds": [{"kind": k, "n": n} for k, n in top],
            "effort_total": state["effort"],
            "note": "裁判在线。" if recent else "一片祥和，没有对不上的地方。"}
