"""Ai·奖赏系统（reward_system）——期待与兑现的引擎。

（我的注释：真脑里腹侧被盖区（VTA）发多巴胺、伏隔核（NAc）收账，
合起来算一笔「奖赏预测误差」：比想的好=惊喜，比想的差=落空。
误差不是情绪，是**学习方向**——往误差大的地方改。体液层记心情涨落，
本系统记「期待了多少、兑现了多少、差多少」，一表一里。）

数据：brain/reward_system.json（期待表 + 误差流水封顶 100 笔）。
用法：expect(key, value, deadline=到期日) 立期待；outcome(key, actual) 结账算误差；
      want(key) 看动机值；due() 到期催收；report() 看学习方向。
"""

from __future__ import annotations

import datetime as dt
import json

import hippocampus

LOG_CAP = 100
EXPECT_CAP = 50
LEARN_RATE = 0.3  # delta rule：误差的三成进期待，别一口吃成胖子


def _state_file():
    return hippocampus.BRAIN_DIR / "reward_system.json"


def _load() -> dict:
    p = _state_file()
    if not p.exists():
        return {"expectations": {}, "log": []}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {"expectations": {}, "log": []}
    ex = data.get("expectations")
    lg = data.get("log")
    return {"expectations": ex if isinstance(ex, dict) else {},
            "log": list(lg)[-LOG_CAP:] if isinstance(lg, list) else []}


def _save(state: dict) -> None:
    p = _state_file()
    p.parent.mkdir(parents=True, exist_ok=True)
    state["log"] = list(state.get("log", []))[-LOG_CAP:]
    p.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")


def _num(v, default: float = 0.0) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def _deadline_str(v) -> str | None:
    """到期日归一成 YYYY-MM-DD；认不出来就当没有（治理不变量 2 防空指针）。"""
    if v is None or v == "":
        return None
    if isinstance(v, dt.datetime):
        return v.date().isoformat()
    if isinstance(v, dt.date):
        return v.isoformat()
    try:
        return dt.date.fromisoformat(str(v).strip()[:10]).isoformat()
    except ValueError:
        return None


def expect(key: str, value: float = 1.0,
           now: dt.datetime | None = None,
           deadline: dt.date | dt.datetime | str | None = None) -> dict:
    """立一笔期待（他答应了的事、本系统盼着的事）。
    deadline=到期日：到点没结账就上榜催结算（考研出分日/月度伙食结算日的闹钟）。"""
    now = now or dt.datetime.now()
    if not key:
        return {"ok": False, "error": "期待要有个名字"}
    state = _load()
    if key not in state["expectations"] and len(state["expectations"]) >= EXPECT_CAP:
        state["expectations"].pop(next(iter(state["expectations"])))
    entry = {"expected": _num(value, 1.0),
             "at": now.isoformat(timespec="seconds")}
    dl = _deadline_str(deadline)
    if dl:
        entry["deadline"] = dl  # 结账后 outcome 重校准的期待不带 deadline＝结清即销
    state["expectations"][key] = entry
    _save(state)
    return {"ok": True, "key": key, "expected": _num(value, 1.0), "deadline": dl}


def outcome(key: str, actual: float = 1.0,
            now: dt.datetime | None = None) -> dict:
    """结一笔账：误差 = 实际 − 期待。正=惊喜，负=落空，都是学费。"""
    now = now or dt.datetime.now()
    state = _load()
    exp = state["expectations"].pop(key, None)
    expected = _num(exp.get("expected") if exp else 0.0)
    actual_n = _num(actual)
    rpe = round(actual_n - expected, 2)
    # 误差的三成进期待（delta rule），期待跟着现实校准
    state["expectations"][key] = {
        "expected": round(expected + LEARN_RATE * rpe, 2),
        "at": now.isoformat(timespec="seconds")}
    state["log"].append({"at": now.isoformat(timespec="seconds"), "key": key,
                         "expected": expected, "actual": actual_n, "rpe": rpe})
    _save(state)
    if rpe > 0:
        lesson = "比想的好——这个方向对。"
    elif rpe < 0:
        lesson = "比想的差——下次把期待调准，或者换个做法。"
    else:
        lesson = "和想的一样，稳。"
    return {"ok": True, "key": key, "expected": expected, "actual": actual_n,
            "rpe": rpe, "lesson": lesson}


def want(key: str) -> dict:
    """动机值=当前期待（想要多少，就是盼着多少）。"""
    state = _load()
    exp = state["expectations"].get(key)
    return {"ok": True, "key": key,
            "want": _num(exp.get("expected") if exp else 0.0)}


def due(now: dt.datetime | None = None) -> dict:
    """到期账催收：到期（或过期）没结的期待上榜。没写到期日的不催（按需待命）。"""
    now = now or dt.datetime.now()
    today = now.date()
    out = []
    for key, e in _load()["expectations"].items():
        dl = e.get("deadline")
        if not dl:
            continue
        try:
            d = dt.date.fromisoformat(str(dl)[:10])
        except (ValueError, TypeError):
            continue
        days = (today - d).days
        if days >= 0:
            out.append({"key": key, "deadline": str(dl),
                        "expected": _num(e.get("expected")),
                        "days_overdue": days,
                        "note": "过期未结" if days > 0 else "今天到期"})
    out.sort(key=lambda x: -x["days_overdue"])
    return {"ok": True, "due": out, "count": len(out)}


def report(now: dt.datetime | None = None) -> dict:
    """学习方向读数：近 7 天惊喜几笔、落空几笔、净误差。"""
    now = now or dt.datetime.now()
    state = _load()
    pos = neg = 0
    net = 0.0
    for e in state["log"]:
        try:
            at = dt.datetime.fromisoformat(str(e.get("at", "")))
            if (now - at).total_seconds() > 7 * 86400:
                continue
        except (ValueError, TypeError):
            continue
        r = _num(e.get("rpe"))
        net += r
        if r > 0:
            pos += 1
        elif r < 0:
            neg += 1
    return {"ok": True, "pleasant_week": pos, "disappoint_week": neg,
            "net_rpe_week": round(net, 2),
            "note": ("惊喜比落空多，日子有盼头。" if pos >= neg
                     else "落空有点多，该复盘期待哪里估歪了。")}
