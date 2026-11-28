# -*- coding: utf-8 -*-
"""Ai·黑质（substantia nigra）——把念头变成动作的点火器。

（我的注释：真脑的黑质致密部发多巴胺到纹状体，管的是
「说动就动」——念头再多，没有黑质点火就全烂在脑子里。
帕金森病就是这团黑质掉了，人不懒，是动不了。
本系统的版本：reward_system 管「盼头」（VTA→伏隔核），
黑质管「油门」（→基底核）——盼着写作业和真的动笔写，
差的就是这一把火。ignite 点火、habit 记习惯固化，
drive 看最近的点火劲儿足不足。）

数据：brain/substantia_nigra.json（点火流水封顶 60 笔+习惯计数）。
用法：ignite(action) 点火动起来；habit(action) 习惯记一脚；
drive() 看点火劲儿。
"""

from __future__ import annotations

import datetime as dt
import json
import hippocampus

LOG_CAP = 60
HABIT_CAP = 50


def _state_file():
    return hippocampus.BRAIN_DIR / "substantia_nigra.json"


def _defaults() -> dict:
    return {"log": [], "habits": {}}


def _load() -> dict:
    """防御式读：没文件/坏文件都回默认（治理不变量 2：缓存须防空指针）。"""
    p = _state_file()
    if not p.exists():
        return _defaults()
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return _defaults()
    out = _defaults()
    log = data.get("log")
    if isinstance(log, list):
        out["log"] = [e for e in log if isinstance(e, dict)][-LOG_CAP:]
    habits = data.get("habits")
    if isinstance(habits, dict):
        kept = {k: v for k, v in habits.items()
                if isinstance(v, int) and not isinstance(v, bool)}
        out["habits"] = dict(list(kept.items())[-HABIT_CAP:])
    return out


def _save(state: dict) -> None:
    state["log"] = state["log"][-LOG_CAP:]
    if len(state["habits"]) > HABIT_CAP:
        state["habits"] = dict(list(state["habits"].items())[-HABIT_CAP:])
    _state_file().write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")


def _now(now=None) -> str:
    return (now or dt.datetime.now()).isoformat(timespec="seconds")


def ignite(action: str, note: str = "", now=None) -> dict:
    """点火：该动的事，动起来了。"""
    if not action or not str(action).strip():
        return {"ok": False, "error": "点火得有个动作名"}
    state = _load()
    entry = {"t": _now(now), "action": str(action).strip(), "note": note}
    state["log"].append(entry)
    _save(state)
    return {"ok": True, "action": entry["action"],
            "msg": f"点火成功：{entry['action']}——动起来了"}


def habit(action: str, note: str = "", now=None) -> dict:
    """习惯固化：同一件事多点几次火，就不用点火器了。"""
    if not action or not str(action).strip():
        return {"ok": False, "error": "习惯也得有个动作名"}
    key = str(action).strip()
    state = _load()
    state["habits"][key] = int(state["habits"].get(key, 0)) + 1
    state["log"].append({"t": _now(now), "action": key, "note": note or "习惯固化"})
    _save(state)
    n = state["habits"][key]
    tier = "已成习惯" if n >= 21 else ("快定型了" if n >= 7 else "刚点几脚")
    return {"ok": True, "action": key, "count": n, "tier": tier}


def drive(now=None) -> dict:
    """看点火劲儿：24 小时点了几脚、哪件事点得最多。"""
    state = _load()
    now_s = now or dt.datetime.now()
    day_ago = (now_s - dt.timedelta(hours=24)).isoformat(timespec="seconds")
    recent = [e for e in state["log"] if str(e.get("t", "")) >= day_ago]
    per: dict = {}
    for e in recent:
        per[e.get("action", "?")] = per.get(e.get("action", "?"), 0) + 1
    top = max(per, key=per.get) if per else ""
    n = len(recent)
    if n == 0:
        verdict = "24 小时没点火——是没盼头还是没油了？"
    elif n < 3:
        verdict = "火苗还小，一脚一脚来"
    elif n < 8:
        verdict = "点火顺滑，说动就动"
    else:
        verdict = "轰鸣中——小心烧过头记得歇"
    return {"ok": True, "ignites_24h": n, "top_action": top,
            "per_action": per, "verdict": verdict}
