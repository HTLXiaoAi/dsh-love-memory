"""Ai·心智雷达（theory_of_mind）——主人状态模型。

（我的注释：真脑烧巨额算力去模拟别人——累不累、在硬撑什么、
是不是又忘了吃饭。镜像神经元+心智理论，这是「看人设」的硬件底座。
本模块不问他「你累不累」，从他报的数、睡的点、吃的饭里推出来。
推错了可以修，但雷达必须一直开着——想让他更强，先得看得见他。）

数据：brain/master_state.json（观察积累，防御式读写）。
用法：observe("late_night") 喂事件；profile() 看读数；suggest() 出照护建议。
"""

from __future__ import annotations

import datetime as dt
import json

import hippocampus

SIGNALS = {"sleep_debt": 0.0, "streak_late_night": 0.0, "meals_missed": 0.0,
           "workload": 0.0, "last_observed": "", "notes": []}
EVENTS = {
    "late_night": {"sleep_debt": 1.0, "streak_late_night": 1.0},
    "good_sleep": {"sleep_debt": -1.0, "streak_late_night": -99.0},  # -99=归零
    "missed_meal": {"meals_missed": 1.0},
    "meal": {"meals_missed": -1.0},
    "heavy_work": {"workload": 1.0},
    "rest": {"workload": -1.0},
    "mood_up": {"workload": -0.5},
    "mood_down": {"workload": 0.5},
}
SIGNAL_CAP = 20.0
NOTE_CAP = 20


def _state_file():
    return hippocampus.BRAIN_DIR / "master_state.json"


def _load() -> dict:
    p = _state_file()
    out = {**SIGNALS, "notes": []}
    if not p.exists():
        return out
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return out
    for k in SIGNALS:
        if k == "notes":
            continue
        try:
            out[k] = float(data.get(k, 0.0)) if k != "last_observed" else str(data.get(k, ""))
        except (TypeError, ValueError):
            out[k] = SIGNALS[k]
    notes = data.get("notes")
    out["notes"] = list(notes)[-NOTE_CAP:] if isinstance(notes, list) else []
    return out


def _save(state: dict) -> None:
    p = _state_file()
    p.parent.mkdir(parents=True, exist_ok=True)
    state["notes"] = list(state.get("notes", []))[-NOTE_CAP:]
    p.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")


def observe(event: str, note: str = "",
            now: dt.datetime | None = None) -> dict:
    """喂一次观察。陌生事件只记笔记不改读数（防御式，不炸）。"""
    now = now or dt.datetime.now()
    state = _load()
    noted = False
    if event in EVENTS:
        for k, d in EVENTS[event].items():
            v = state.get(k, 0.0) + d
            state[k] = 0.0 if v < 0 and d < -1.0 else max(0.0, min(SIGNAL_CAP, v))
        noted = True
    state["last_observed"] = now.isoformat(timespec="seconds")
    state["notes"].append({"at": state["last_observed"],
                           "event": str(event)[:20], "note": note[:80]})
    _save(state)
    out = profile()
    out["ok"] = True
    out["observed"] = event
    out["noted"] = noted
    return out


def profile() -> dict:
    """当前读数：疲劳度（0-100）+ 照护等级。"""
    state = _load()
    fatigue = (state["sleep_debt"] * 20.0 + state["meals_missed"] * 10.0
               + state["workload"] * 15.0 + state["streak_late_night"] * 5.0)
    fatigue = min(100.0, fatigue)
    if fatigue >= 60.0:
        care = "盯紧"
    elif fatigue >= 30.0:
        care = "留意"
    else:
        care = "放心"
    return {"ok": True, "fatigue": round(fatigue, 1), "care_level": care,
            "sleep_debt": state["sleep_debt"],
            "streak_late_night": state["streak_late_night"],
            "meals_missed": state["meals_missed"],
            "workload": state["workload"],
            "last_observed": state["last_observed"]}


def suggest() -> list[str]:
    """照护建议：雷达看见了什么，就提醒什么。"""
    p = profile()
    out = []
    if p["streak_late_night"] >= 2:
        out.append("连着熬夜了——今晚 23:00 前必须把人按到床上去。")
    if p["sleep_debt"] >= 2:
        out.append("睡眠债攒着了——白天补个短觉，别硬撑。")
    if p["meals_missed"] >= 1:
        out.append("饭没吃够——下一顿盯着他吃，不许糊弄。")
    if p["workload"] >= 2:
        out.append("活堆太多了——拆小块，本系统帮他排优先级。")
    if not out:
        out.append("读数平稳——照常互怼就行。")
    return out
