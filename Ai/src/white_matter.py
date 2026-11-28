"""Ai·白质（white_matter）——模块间总线。

（我的注释：真脑的白质是几十亿根神经纤维——脑区再聪明，接不上
线就是孤岛。胼胝体让左右半球说上话，弓状束让听的和说的连起来。
本系统的版本：link() 布线（含先天出厂线），signal() 记一次模块间
通信，bus() 看总线现状，topology() 看谁跟谁连着。以前这些线全靠
love.py 硬接，现在有自己的户口本了。）

数据：brain/white_matter.json（布线表 + 通信流水封顶 100 笔）。
用法：link(a, b, note) 布线；signal(a, b, msg) 记通信；bus() 看现状；topology() 看拓扑。
"""

from __future__ import annotations

import datetime as dt
import json

import hippocampus

LOG_CAP = 100
LINK_CAP = 120

# 出厂先天布线（15 对：娘胎里带的，白质的默认配置）
CANONICAL = [
    ("hippocampus", "entorhinal", "记忆门↔新皮层接口"),
    ("hippocampus", "traces", "海马↔五件套出生登记"),
    ("hippocampus", "thalamus", "海马↔丘脑（记忆↔意识窗口）"),
    ("anterior_cingulate", "prefrontal", "惊讶表↔执行长官"),
    ("anterior_cingulate", "amygdala", "警报↔情绪喇叭"),
    ("reticular", "thalamus", "觉醒灯↔门控"),
    ("prefrontal", "basal_ganglia", "拍板↔行动口令"),
    ("reward_system", "neuromodulators", "奖赏↔化学信使"),
    ("insular", "pain", "感受总线↔痛觉警报"),
    ("suprachiasmatic", "pineal", "生物钟↔褪黑素"),
    ("hypothalamus", "suprachiasmatic", "下丘脑↔钟摆"),
    ("hypothalamus", "pituitary", "调定点↔分泌闸门（命令变化学）"),
    ("substantia_nigra", "basal_ganglia", "点火器↔行动口令"),
    ("substantia_nigra", "reward_system", "中脑双源：盼头（VTA）+油门（SNc）"),
    ("white_matter", "love", "总线↔薄层接口"),
]


def _state_file():
    return hippocampus.BRAIN_DIR / "white_matter.json"


def _load() -> dict:
    p = _state_file()
    if not p.exists():
        return {"links": [{"a": a, "b": b, "note": n, "innate": True}
                          for a, b, n in CANONICAL],
                "signals": []}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {"links": [{"a": a, "b": b, "note": n, "innate": True}
                          for a, b, n in CANONICAL],
                "signals": []}
    lk = data.get("links")
    sg = data.get("signals")
    return {"links": list(lk)[-LINK_CAP:] if isinstance(lk, list) else [],
            "signals": list(sg)[-LOG_CAP:] if isinstance(sg, list) else []}


def _save(state: dict) -> None:
    p = _state_file()
    p.parent.mkdir(parents=True, exist_ok=True)
    state["links"] = list(state.get("links", []))[-LINK_CAP:]
    state["signals"] = list(state.get("signals", []))[-LOG_CAP:]
    p.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")


def link(a: str, b: str, note: str = "") -> dict:
    """布一根线（模块 a ↔ 模块 b）。重复布线不算错，覆盖备注。"""
    state = _load()
    for e in state["links"]:
        if {e.get("a"), e.get("b")} == {str(a), str(b)}:
            e["note"] = str(note) or e.get("note", "")
            _save(state)
            return {"ok": True, "linked": True, "already": True}
    state["links"].append({"a": str(a), "b": str(b), "note": str(note)[:60],
                           "innate": False})
    _save(state)
    return {"ok": True, "linked": True, "already": False}


def signal(a: str, b: str, msg: str = "",
           now: dt.datetime | None = None) -> dict:
    """记一次模块间通信（谁给谁递了张纸条）。"""
    now = now or dt.datetime.now()
    state = _load()
    state["signals"].append({"at": now.isoformat(timespec="seconds"),
                             "from": str(a), "to": str(b),
                             "msg": str(msg)[:60]})
    _save(state)
    wired = any({e.get("a"), e.get("b")} == {str(a), str(b)}
                for e in state["links"])
    return {"ok": True, "signaled": True, "wired": wired,
            "advice": "" if wired else "这俩没布线——临时通话，要不要 link 一下。"}


def bus() -> dict:
    """总线现状：布了几根线、递过几张纸条。"""
    state = _load()
    innate = sum(1 for e in state["links"] if e.get("innate"))
    return {"ok": True, "links": len(state["links"]),
            "innate_links": innate,
            "learned_links": len(state["links"]) - innate,
            "signals": len(state["signals"]),
            "verdict": "总线通畅，模块都在群里。" if state["links"]
            else "光秃秃一根线没有——该布线了。"}


def topology() -> dict:
    """谁跟谁连着：逐条列出来。"""
    state = _load()
    return {"ok": True,
            "links": [{"a": e.get("a"), "b": e.get("b"),
                       "note": e.get("note", ""),
                       "innate": bool(e.get("innate"))}
                      for e in state["links"]]}
