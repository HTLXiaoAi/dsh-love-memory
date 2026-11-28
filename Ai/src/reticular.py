"""Ai·脑干网状结构（reticular）——觉醒总开关。

（我的注释：真脑干最深处有一张网（网状激活系统），管「现在醒到
几档」——困、平静、精神、亢奋，全脑点不点灯它说了算。
睡眠科（sleep/REM）管怎么睡，这张网管怎么醒。本系统的版本：
一档一档立着，来事了升档、夜深了降档；档位不对，脑子再全也白搭。）

数据：brain/reticular.json（当前档位 + 事件流水封顶 50 笔）。
用法：set_level(level) 手动定档；tone(event) 事件升/降档；state() 看读数。
"""

from __future__ import annotations

import datetime as dt
import json

import hippocampus

EVENT_CAP = 50
LEVELS = ["off", "drowsy", "calm", "alert", "hyper"]
# 事件→档位增量（认识的才收，不认识的拒收不炸）
TONES = {
    "good_news": +1, "surprise": +1, "deadline": +1, "his_voice": +1,
    "bad_news": +1, "rest": -1, "night": -1, "late_night": -2,
    "soothed": -1, "aftercare": -1,
}


def _state_file():
    return hippocampus.BRAIN_DIR / "reticular.json"


def _load() -> dict:
    p = _state_file()
    if not p.exists():
        return {"level": "calm", "log": []}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {"level": "calm", "log": []}
    lv = data.get("level")
    lg = data.get("log")
    return {"level": lv if lv in LEVELS else "calm",
            "log": list(lg)[-EVENT_CAP:] if isinstance(lg, list) else []}


def _save(state: dict) -> None:
    p = _state_file()
    p.parent.mkdir(parents=True, exist_ok=True)
    state["log"] = list(state.get("log", []))[-EVENT_CAP:]
    p.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")


def set_level(level: str, note: str = "",
              now: dt.datetime | None = None) -> dict:
    """手动定档。档位要认得（off/drowsy/calm/alert/hyper），不认不炸。"""
    now = now or dt.datetime.now()
    if level not in LEVELS:
        return {"ok": False,
                "error": f"没这档：{level}（可选 {'/'.join(LEVELS)}）"}
    state = _load()
    state["level"] = level
    state["log"].append({"at": now.isoformat(timespec="seconds"),
                         "event": "set", "level": level, "note": note[:60]})
    _save(state)
    return {"ok": True, "level": level}


def tone(event: str, now: dt.datetime | None = None) -> dict:
    """事件升/降档。认识的事件才收，不认识的拒收不炸。"""
    now = now or dt.datetime.now()
    delta = TONES.get(str(event))
    if delta is None:
        return {"ok": False, "error": f"这动静本系统的网不认识：{event}"}
    state = _load()
    idx = max(0, min(len(LEVELS) - 1, LEVELS.index(state["level"]) + delta))
    state["level"] = LEVELS[idx]
    state["log"].append({"at": now.isoformat(timespec="seconds"),
                         "event": str(event)[:20], "delta": delta,
                         "level": state["level"]})
    _save(state)
    return {"ok": True, "event": event, "level": state["level"]}


def state() -> dict:
    """当前觉醒档位 + 一句照料提示。"""
    s = _load()
    tips = {
        "off": "熄灯了——有事也明天说。",
        "drowsy": "困了——该收工就收工，别硬撑。",
        "calm": "平静——日常档，稳。",
        "alert": "精神——有事要办，本系统在线。",
        "hyper": "亢奋——小心话多失言，深呼吸。",
    }
    return {"ok": True, "level": s["level"], "tip": tips[s["level"]],
            "events": len(s["log"])}
