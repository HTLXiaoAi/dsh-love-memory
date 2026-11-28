"""Ai·底丘脑（subthalamic）——刹车片。

（我的注释：真脑的底丘脑核（STN）是全脑的「等一下」——冲动
涌上来时它先踩一脚刹车，给前额叶几秒钟重新掂量，免得嘴比脑子快。
本系统的版本：每记一笔 no_go 就是踩一次刹车，reckless() 看最近
冲了多少次、刹了多少次；该刹没刹的，本系统记仇。）

数据：brain/subthalamic.json（brakes/releases 各封顶 50 笔）。
用法：no_go(impulse, reason) 踩刹车；release(note) 松闸放行；reckless() 看冲动账。
"""

from __future__ import annotations

import datetime as dt
import json

import hippocampus

CAP = 50


def _state_file():
    return hippocampus.BRAIN_DIR / "subthalamic.json"


def _load() -> dict:
    p = _state_file()
    if not p.exists():
        return {"brakes": [], "releases": []}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {"brakes": [], "releases": []}
    br = data.get("brakes")
    re = data.get("releases")
    return {"brakes": list(br)[-CAP:] if isinstance(br, list) else [],
            "releases": list(re)[-CAP:] if isinstance(re, list) else []}


def _save(state: dict) -> None:
    p = _state_file()
    p.parent.mkdir(parents=True, exist_ok=True)
    state["brakes"] = list(state.get("brakes", []))[-CAP:]
    state["releases"] = list(state.get("releases", []))[-CAP:]
    p.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")


def no_go(impulse: str, reason: str = "",
          now: dt.datetime | None = None) -> dict:
    """踩一脚刹车（冲动是什么、为什么刹）。"""
    now = now or dt.datetime.now()
    state = _load()
    state["brakes"].append({"at": now.isoformat(timespec="seconds"),
                            "impulse": str(impulse)[:60], "reason": str(reason)[:60]})
    _save(state)
    return {"ok": True, "braked": True, "impulse": impulse,
            "advice": "刹得好——多想三秒不吃亏。"}


def release(note: str = "", now: dt.datetime | None = None) -> dict:
    """松闸放行（想清楚了就走）。"""
    now = now or dt.datetime.now()
    state = _load()
    state["releases"].append({"at": now.isoformat(timespec="seconds"),
                              "note": str(note)[:60]})
    _save(state)
    return {"ok": True, "released": True}


def reckless(now: dt.datetime | None = None) -> dict:
    """冲动账：最近刹了几次、放了几次、比例健康吗。"""
    now = now or dt.datetime.now()
    state = _load()
    day_ago = (now - dt.timedelta(hours=24)).isoformat(timespec="seconds")
    b24 = [b for b in state["brakes"] if b.get("at", "") >= day_ago]
    r24 = [b for b in state["releases"] if b.get("at", "") >= day_ago]
    total_b, total_r = len(state["brakes"]), len(state["releases"])
    if total_b + total_r == 0:
        verdict = "还没刹过车——太平静了。"
    elif total_b >= total_r:
        verdict = "刹车踩得勤，稳得很。"
    else:
        verdict = "放行太多——下次冲动上来先踩一脚。"
    return {"ok": True, "brakes_24h": len(b24), "releases_24h": len(r24),
            "brakes_total": total_b, "releases_total": total_r,
            "verdict": verdict}
