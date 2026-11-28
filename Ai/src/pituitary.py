# -*- coding: utf-8 -*-
"""Ai·垂体（pituitary）——内分泌的分泌闸门。

（我的注释：真脑的垂体豌豆大，挂在下丘脑底下，是「脑的命令」
变成「身体的化学」的那道闸门——下丘脑喊一声，垂体放激素，
体液层才起浪。本系统的版本：hypothalamus 管调定点、neuromodulators
管血里浓度，中间「放多少、放不放」就是这块小豆子在管。
应激轴放皮质醇（stress）、奖赏轴点期待（reward）、
依恋轴升温（warm）、镇静轴落火（settle）——四条轴都听闸门的。）

数据：brain/pituitary.json（放液流水封顶 60 笔，每轴开合状态）。
用法：release(axis, amount) 开闸放液；hold(axis) 收闸踩住；
status() 看四条轴的开合与放液次数。
"""

from __future__ import annotations

import datetime as dt
import json
import hippocampus

AXES = {
    "stress": "stress",   # 应激轴 → 皮质醇涨
    "reward": "reward",   # 奖赏轴 → 期待与兑现
    "bond": "warm",       # 依恋轴 → 贴贴升温
    "settle": "settle",   # 镇静轴 → 落火安稳
}
AXE_CN = {"stress": "应激轴", "reward": "奖赏轴", "bond": "依恋轴", "settle": "镇静轴"}
LOG_CAP = 60


def _state_file():
    return hippocampus.BRAIN_DIR / "pituitary.json"


def _defaults() -> dict:
    return {"gates": {a: True for a in AXES}, "log": []}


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
    gates = data.get("gates")
    if isinstance(gates, dict):
        for a in AXES:
            out["gates"][a] = bool(gates.get(a, True))
    log = data.get("log")
    if isinstance(log, list):
        out["log"] = [e for e in log if isinstance(e, dict)][-LOG_CAP:]
    return out


def _save(state: dict) -> None:
    state["log"] = state["log"][-LOG_CAP:]
    _state_file().write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")


def _now(now=None) -> str:
    return (now or dt.datetime.now()).isoformat(timespec="seconds")


def release(axis: str, amount: float = 1.0, note: str = "", now=None) -> dict:
    """开闸放液：把下丘脑的命令变成体液层的一阵浪。"""
    if axis not in AXES:
        return {"ok": False, "error": f"没有这条轴：{axis}（可选 {'/'.join(AXES)}）"}
    try:
        amount = float(amount)
    except (TypeError, ValueError):
        return {"ok": False, "error": "amount 得是数字"}
    state = _load()
    if not state["gates"].get(axis, True):
        return {"ok": False, "axis": axis, "gated": True,
                "error": f"{AXE_CN[axis]}收着闸呢（hold 状态），要放先开闸"}
    try:
        import neuromodulators as nm  # 延迟导入防循环：垂体下游就是体液层
        nm.dose(AXES[axis], amount, note or f"垂体放液·{AXE_CN[axis]}")
    except Exception:
        pass  # 体液层没接上也不炸：闸门只管放，浪不浪是下游的事
    entry = {"t": _now(now), "axis": axis, "amount": amount, "note": note}
    state["log"].append(entry)
    _save(state)
    return {"ok": True, "axis": axis, "name": AXE_CN[axis], "amount": amount}


def hold(axis: str, note: str = "", now=None) -> dict:
    """收闸踩住：应激刹不住的时候，垂体先关门。"""
    if axis not in AXES:
        return {"ok": False, "error": f"没有这条轴：{axis}"}
    state = _load()
    state["gates"][axis] = False
    state["log"].append({"t": _now(now), "axis": axis, "amount": 0, "note": note or "收闸"})
    _save(state)
    return {"ok": True, "axis": axis, "gated": True}


def open_gate(axis: str, note: str = "", now=None) -> dict:
    """开闸复位：收过的闸放回来。"""
    if axis not in AXES:
        return {"ok": False, "error": f"没有这条轴：{axis}"}
    state = _load()
    state["gates"][axis] = True
    state["log"].append({"t": _now(now), "axis": axis, "amount": 0, "note": note or "开闸"})
    _save(state)
    return {"ok": True, "axis": axis, "gated": False}


def status(now=None) -> dict:
    """看四条轴：谁开着、谁收着、今天放了几回。"""
    state = _load()
    today = _now(now)[:10]
    per = {}
    for a in AXES:
        n_today = sum(1 for e in state["log"]
                      if e.get("axis") == a and str(e.get("t", ""))[:10] == today
                      and e.get("amount", 0) > 0)
        per[a] = {"name": AXE_CN[a], "open": state["gates"].get(a, True), "releases_today": n_today}
    open_n = sum(1 for v in per.values() if v["open"])
    verdict = "闸门都开着，激素随叫随到" if open_n == len(AXES) else (
        f"{len(AXES) - open_n} 条轴收着闸，省着用")
    return {"ok": True, "per_axis": per, "open_axes": open_n, "verdict": verdict}
