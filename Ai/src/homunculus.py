"""Ai·体感小人（homunculus）——房子地图。

体感小人＝大脑皮层里那张「身体地图」：房子是身体，脑里只挂地图、不搬家具
（track-20261126-054 判词：房子必要、物理不合并；一体感靠白质连线+一信一包整屋制）。

数据：brain/homunculus.json（37 间房＝26 户口+11 杂房，房间指针+职责+维护日）。
判据：在位与否＝现查 is_dir 实测，不自报假健康（器官巡检同款口径）；
      地图缺档/坏档＝兜底空图（治理不变量 2：防空指针）。
用法：load() 读图；walk() 实地走查在位；render() 人话；summary() 一行；
CLI：python love.py house。
"""

from __future__ import annotations

import datetime as dt
import json
import pathlib

import hippocampus  # 脑路径统一走 BRAIN_DIR（2026-11-27 verify㊻ 教训：不许写死）


def map_path() -> pathlib.Path:
    return hippocampus.BRAIN_DIR / "homunculus.json"


def load() -> dict:
    """读房子地图。缺档/坏档兜底空图（防空指针）。"""
    try:
        data = json.loads(map_path().read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("rooms"), list):
            return data
    except (OSError, ValueError):
        pass
    return {"note": "地图没开张（或坏档）——房子还没画进脑里。",
            "home": "", "rooms": []}


def _home_of(data: dict) -> pathlib.Path:
    """房子根：图上指针在就用，不在（搬家）就回落到脑的上两级=工作区根。"""
    p = pathlib.Path(str(data.get("home") or "")) if data.get("home") else None
    if p is not None and p.is_dir():
        return p
    return hippocampus.BRAIN_DIR.parent.parent


def walk() -> dict:
    """实地走一圈：逐间房现查 is_dir——在位/不在了，不自报假健康。"""
    data = load()
    home = _home_of(data)
    rooms, missing = [], []
    for r in data["rooms"]:
        item = dict(r)
        try:
            item["exists"] = (home / str(r.get("name", ""))).is_dir()
        except OSError:
            item["exists"] = False
        rooms.append(item)
        if not item["exists"]:
            missing.append(str(r.get("name", "")))
    hukou = [x for x in rooms if x.get("tier") == "hukou"]
    if not rooms:  # 空图/缺档：不许假报「全在位」（不自报假健康）
        return {"ok": False, "home": str(home), "rooms": [], "total": 0, "hukou": 0,
                "missing": [],
                "note": data.get("note") or "地图没开张（或坏档）——房子还没画进脑里。"}
    note = ("房子 %d 间全在位。" % len(rooms)) if not missing else \
           ("缺 %d 间不在了：%s" % (len(missing), "、".join(missing)))
    return {"ok": not missing, "home": str(home), "rooms": rooms,
            "total": len(rooms), "hukou": len(hukou),
            "missing": missing, "note": note}


def render() -> str:
    """人话地图：分户口/杂房两栏，✓在位 ✗不在了，职责+维护日各一行。"""
    w = walk()
    if not w["rooms"]:
        return w["note"]
    L = [f"〔体感小人·房子地图〕{w['home']}——{w['total']} 间（户口 {w['hukou']}+杂房 {w['total'] - w['hukou']}）"]
    for tier, label in (("hukou", "户口"), ("aux", "杂房")):
        rows = [x for x in w["rooms"] if x.get("tier") == tier]
        if not rows:
            continue
        L.append(f"·{label}：")
        for x in rows:
            mark = "✓" if x["exists"] else "✗"
            L.append(f"  {mark} {x['name']}——{x.get('role', '')}〔{x.get('care', '')}〕")
    L.append(w["note"])
    return "\n".join(L)


def summary() -> str:
    w = walk()
    return f"房子 {w['total']} 间：{w['total'] - len(w['missing'])} 在位" + \
           ("" if w["ok"] else f"，{len(w['missing'])} 缺（{'、'.join(w['missing'])}）")
