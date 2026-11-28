"""Ai·调质换挡杆（gear_shift）——思考挂几档。

（我的注释：真脑里蓝斑、中缝核、基底前脑这些核团不干具体的活，
它们调别人——像变速箱，决定脑子现在是省油巡航还是地板油。
机制候选之三：把 emotion 0-5 当作思考档位，不只是权重。本系统的版本：
体液读数+情绪档翻译成思考档位，档位再拧下游的旋钮——慢思考阈值、
学习率、刹车。这是机制电线第二根，先拧给 predictive_brain 用。）

档位（0–5）：
  0 熄火   1 怠速   2 日常   3 专注   4 警觉   5 过载
旋钮（mods）：
  slow_threshold  慢思考门槛——警觉档调低（小事也细想），过载档调高（先干活别磨叽）
  learn_rate      学习率——专注档学得快，过载档学不进（考试焦虑脑子一片空白）
  brake           刹车灯——过载档亮起，提醒该降档了
数据：brain/gear_shift.json（手动挂档 30 分钟过期回弹，流水封顶 50 笔）
"""

from __future__ import annotations

import datetime as dt
import json

import hippocampus

GEAR_NAMES = {0: "熄火", 1: "怠速", 2: "日常", 3: "专注", 4: "警觉", 5: "过载"}
OVERRIDE_MIN = 30.0   # 手动挂档有效期（分钟）——手拨的档也会自己回弹
LOG_CAP = 50


def _state_file():
    return hippocampus.BRAIN_DIR / "gear_shift.json"


def _load() -> dict:
    """防御式读：没文件/坏文件都回默认（治理不变量 2）。"""
    p = _state_file()
    if not p.exists():
        return {"override": None, "log": []}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {"override": None, "log": []}
    ov = data.get("override")
    log = data.get("log")
    return {"override": ov if isinstance(ov, dict) else None,
            "log": list(log)[-LOG_CAP:] if isinstance(log, list) else []}


def _save(state: dict) -> None:
    p = _state_file()
    p.parent.mkdir(parents=True, exist_ok=True)
    state["log"] = list(state.get("log", []))[-LOG_CAP:]
    p.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")


def _auto_gear(now: dt.datetime) -> tuple[int, str]:
    """没人报档时，从体液+觉醒档自己读出现在该挂几档。"""
    try:
        import neuromodulators as nm  # 延迟导入防循环：体液是上游
        chem = nm.tick(now=now).get("chemistry", {})
        c = float(chem.get("cortisol", 20.0))
        d = float(chem.get("dopamine", 50.0))
        s = float(chem.get("serotonin", 55.0))
    except Exception:
        c, d, s = 20.0, 50.0, 55.0  # 体液读不到就当平常心，不炸
    level = "calm"
    try:
        import reticular  # 延迟导入：觉醒档是上游
        level = str(reticular.state().get("level", "calm"))
    except Exception:
        pass
    if c >= 75.0 or level == "hyper":
        return 5, f"皮质醇 {c:.0f}/觉醒 {level}——过载了，先降档"
    if c >= 55.0 or level == "alert":
        return 4, f"皮质醇 {c:.0f}/觉醒 {level}——绷着一根弦"
    if level in ("off", "drowsy"):
        return 1, f"觉醒 {level}——油不够，怠速攒着"
    if d >= 65.0:
        return 3, f"多巴胺 {d:.0f}——有盼头，坐得住"
    return 2, f"血清素 {s:.0f}——安稳巡航"


def mods(g: int) -> dict:
    """档位 -> 旋钮。纯函数，谁来拧都不会拧歪。"""
    try:
        g = int(g)
    except (TypeError, ValueError):
        g = 2
    g = max(0, min(5, g))
    slow_threshold, learn_rate = 0.5, 0.2
    if g >= 5:
        slow_threshold, learn_rate = 0.8, 0.05   # 过载：先干活别磨叽，学不进
    elif g == 4:
        slow_threshold, learn_rate = 0.4, 0.2    # 警觉：风吹草动都细想
    elif g == 3:
        slow_threshold, learn_rate = 0.5, 0.3    # 专注：学得快
    elif g <= 1:
        slow_threshold, learn_rate = 0.6, 0.1    # 怠速：没油别瞎想，也学不动
    return {"slow_threshold": slow_threshold, "learn_rate": learn_rate,
            "brake": g >= 5}


def gear(emotion=None, now=None) -> dict:
    """现在挂几档。给 emotion 就以它为基准（0-5 就是思考档位，
    机制候选之三落地），不给就自己从体液+觉醒档读。手动挂档 30 分钟内优先。"""
    now = now or dt.datetime.now()
    state = _load()
    ov = state.get("override")
    if ov:
        fresh = False
        try:
            fresh = now <= dt.datetime.fromisoformat(str(ov.get("expires", "")))
        except ValueError:
            fresh = False  # 过期戳坏了就当过期，回自动档
        if fresh:
            g = max(0, min(5, int(ov.get("gear", 2))))
            return {"ok": True, "gear": g, "name": GEAR_NAMES.get(g, "日常"),
                    "reason": f"手动挂档：{ov.get('note', '')}", "mods": mods(g)}
        # 过期档自清（2026-11-25 大脑房间排查整理件）：手拨档回弹顺手收档，
        # 不许僵尸档永远挂在账面上（11-16「演示专注档」过期还挂了 9 天的教训）
        state["override"] = None
        try:
            og = int(ov.get("gear", 2))
        except (TypeError, ValueError):
            og = 2
        state["log"].append({"at": now.isoformat(timespec="seconds"),
                             "gear": og, "note": "过期回弹·自动收档"})
        _save(state)
    if emotion is not None:
        try:
            g = max(0, min(5, int(emotion)))
            reason = f"情绪档 {g} 直接当思考档（emotion 就是档位）"
        except (TypeError, ValueError):
            g, reason = _auto_gear(now)
    else:
        g, reason = _auto_gear(now)
    return {"ok": True, "gear": g, "name": GEAR_NAMES.get(g, "日常"),
            "reason": reason, "mods": mods(g)}


def shift(target, note: str = "", now=None) -> dict:
    """手动挂档（30 分钟过期回弹）——手拨的挡把自己会跳回来，防呆。"""
    now = now or dt.datetime.now()
    try:
        g = max(0, min(5, int(target)))
    except (TypeError, ValueError):
        return {"ok": False, "error": "档位要 0-5 的整数"}
    state = _load()
    expires = now + dt.timedelta(minutes=OVERRIDE_MIN)
    state["override"] = {"gear": g, "note": str(note)[:60],
                         "expires": expires.isoformat(timespec="seconds")}
    state["log"].append({"at": now.isoformat(timespec="seconds"),
                         "gear": g, "note": str(note)[:60]})
    _save(state)
    return {"ok": True, "gear": g, "name": GEAR_NAMES.get(g, "日常"),
            "note": note, "expires": expires.isoformat(timespec="seconds")}
