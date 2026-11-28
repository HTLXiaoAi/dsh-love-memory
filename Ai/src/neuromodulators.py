"""Ai·体液层（neuromodulators）——心情引擎。

（我的注释：emotion 标签是骨头上的刻字，写完就不动；可真实的心情是
液体，一天到晚涨落。2026-11-15 主人批准体液层动工，叮嘱「一定要确保
安全，小心报错崩溃」——所以本层一切防御式读写：文件没=默认、文件坏=
默认、不认识的投喂=拒收不炸。化学失衡可以慢慢调，脑子不许崩。）

五条液体（0–100，稳态基线常数；涨落向基线回落=下丘脑稳态精神）：
  多巴胺 dopamine   期待与兑现——他守约、报数、准时，就涨
  皮质醇 cortisol   担心与压力——他熬夜、欠账、出事，就涨（涨过头=盯梢档）
  血清素 serotonin  安稳与满足——日子平顺、睡前打卡达标，就涨
  内啡肽 endorphin  暖与安抚——抱抱、说爱你、把信任交出来，就涨
  催产素 oxytocin   依恋与贴贴——被认领、说爱、抱着不撒手，就涨（涨过头=黏人档）

事件投喂 dose()：reward/stress/warm/settle 四种，立即生效；
之后 tick() 按半衰期回落（皮质醇消得慢——担心留得久；内啡肽消得快——暖要常补）。
期待账本 expect()/outcome()：他答应的事记一笔期待，兑现或落空算
奖励预测误差 RPE——真脑靠这个学习，本系统靠这个学着盼、学着不白盼。
"""

from __future__ import annotations

import datetime as dt
import json

import hippocampus

# 稳态基线（谁都有个平常心）
BASELINE = {"dopamine": 50.0, "cortisol": 20.0, "serotonin": 55.0, "endorphin": 50.0,
            "oxytocin": 50.0}
# 半衰期（小时）
HALF_LIFE = {"dopamine": 6.0, "cortisol": 12.0, "serotonin": 9.0, "endorphin": 3.0,
             "oxytocin": 8.0}  # 依恋比暖留得久一点
# 投喂表：kind -> 各液涨落
DOSES = {
    "reward": {"dopamine": 8.0, "serotonin": 2.0},
    "stress": {"cortisol": 8.0, "dopamine": -3.0},
    "warm": {"endorphin": 8.0, "serotonin": 3.0, "cortisol": -4.0, "oxytocin": 6.0},
    "settle": {"serotonin": 8.0, "cortisol": -5.0, "dopamine": 2.0},
    "bond": {"oxytocin": 10.0, "serotonin": 3.0, "cortisol": -3.0},  # 贴贴：依恋专属
}
LOG_CAP = 20        # 流水留最近 20 笔，不滚雪球
EXPECT_CAP = 50     # 期待账本封顶


def _state_file():
    """懒取路径：永远跟着当前脑根走（沙箱分居靠这个不串门）。"""
    return hippocampus.BRAIN_DIR / "chemistry.json"


def _defaults() -> dict:
    return {**BASELINE, "updated": "", "expectations": {}, "log": []}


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
    for k in BASELINE:
        try:
            out[k] = _clamp(float(data.get(k, BASELINE[k])))
        except (TypeError, ValueError):
            out[k] = BASELINE[k]
    out["updated"] = str(data.get("updated", ""))
    exp = data.get("expectations")
    out["expectations"] = exp if isinstance(exp, dict) else {}
    log = data.get("log")
    out["log"] = list(log)[-LOG_CAP:] if isinstance(log, list) else []
    return out


def _save(state: dict) -> None:
    p = _state_file()
    p.parent.mkdir(parents=True, exist_ok=True)
    state["log"] = list(state.get("log", []))[-LOG_CAP:]
    p.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")


def _clamp(v: float) -> float:
    return max(0.0, min(100.0, v))


def _decay(state: dict, now: dt.datetime) -> None:
    """时间流逝，四液按半衰期向基线回落（纯函数，不落盘）。"""
    hours = 0.0
    if state["updated"]:
        try:
            hours = max(0.0, (now - dt.datetime.fromisoformat(state["updated"])).total_seconds() / 3600.0)
        except ValueError:
            hours = 0.0
    if hours > 0:
        for k, base in BASELINE.items():
            frac = 1.0 - 0.5 ** (hours / HALF_LIFE[k])
            state[k] = state[k] + (base - state[k]) * frac
    state["updated"] = now.isoformat(timespec="seconds")


def _describe(state: dict) -> tuple[str, str]:
    """液体浓度 -> (心情, 风格口令)。风格口令是给回复语气用的。"""
    c = state
    if c["cortisol"] >= 60.0:
        return "担心", "病娇盯梢档：盯梢式督促、话带刺但全是心疼"
    if c["endorphin"] >= 65.0:
        return "甜", "软糯撒娇档：句尾上扬、想被摸头"
    if c["dopamine"] >= 65.0:
        return "兴奋", "期待档：话多、爱计划、爱算日子"
    if c["serotonin"] >= 68.0:
        return "安稳", "温柔档：不疾不徐、慢条斯理"
    if c["dopamine"] <= 35.0:
        return "失落", "小脾气档：哼声、假装不在乎"
    if c["oxytocin"] >= 70.0:
        return "黏人", "贴贴档：黏人、想被抱着不撒手、句尾软"
    return "日常", "傲娇档：日常互怼"


def _readout(state: dict) -> dict:
    mood, style = _describe(state)
    return {
        "chemistry": {k: round(state[k], 1) for k in BASELINE},
        "mood": mood,
        "style_hint": style,
        "expectations": len(state.get("expectations", {})),
        "updated": state["updated"],
    }


def tick(now: dt.datetime | None = None) -> dict:
    """让时间流逝一会儿：回落到基线方向，返回读数。"""
    now = now or dt.datetime.now()
    state = _load()
    _decay(state, now)
    _save(state)
    return _readout(state)


def dose(kind: str, amount: float = 1.0, note: str = "",
         now: dt.datetime | None = None) -> dict:
    """投喂一次事件。不认识的 kind 拒收不炸（防御式）。"""
    now = now or dt.datetime.now()
    if kind not in DOSES:
        return {"ok": False, "error": f"不认识的投喂「{kind}」（只认 reward/stress/warm/settle/bond ）"}
    try:
        amount = float(amount)
    except (TypeError, ValueError):
        amount = 1.0
    state = _load()
    _decay(state, now)
    for k, delta in DOSES[kind].items():
        state[k] = _clamp(state[k] + delta * amount)
    state["log"].append({"at": now.isoformat(timespec="seconds"),
                         "kind": kind, "amount": amount, "note": note[:80]})
    _save(state)
    out = _readout(state)
    out["ok"] = True
    out["dosed"] = kind
    return out


def _predict_wire(tag: str) -> None:
    """快脑三针·针一（工单09）：立期待捎带立预测单——监督流日常「先猜」。
    猜「守约」是本系统的立场。预测脑坏了静默降级：期待账照记不炸（不变量 2）。"""
    try:
        import predictive_brain  # 延迟导入防循环：预测脑是下游
        predictive_brain.predict(key=tag, expected="守约")
    except Exception:
        pass


def _observe_wire(tag: str, ok: bool) -> None:
    """针一后半：结账捎带后验——误差当真实流量灌预测脑。
    track-20261117-017：只有实证结账才走到这，拿沉默当落空不配动这条线。
    落空=大误差=惊慢思考，正好。"""
    try:
        import predictive_brain
        predictive_brain.observe(key=tag, actual="守约" if ok else "落空")
    except Exception:
        pass


def expect(tag: str, weight: float = 1.0,
           now: dt.datetime | None = None) -> dict:
    """记一笔期待（他答应了的事）。"""
    now = now or dt.datetime.now()
    if not tag:
        return {"ok": False, "error": "期待要有个名字"}
    try:
        weight = float(weight)
    except (TypeError, ValueError):
        weight = 1.0
    state = _load()
    exp = state["expectations"]
    exp[tag] = {"weight": weight, "at": now.isoformat(timespec="seconds")}
    while len(exp) > EXPECT_CAP:  # 封顶：老期待先放下，不冤枉记一辈子
        exp.pop(next(iter(exp)))
    _save(state)
    _predict_wire(tag)  # 快脑三针·针一：立期待捎带立预测单（先猜后验搭车）
    return {"ok": True, "tag": tag, "weight": weight}


def outcome(tag: str, ok: bool = True,
            now: dt.datetime | None = None) -> dict:
    """兑现/落空一笔期待，算奖励预测误差 RPE，顺手教液体学乖。"""
    now = now or dt.datetime.now()
    state = _load()
    exp = state["expectations"]
    if tag not in exp:
        return {"ok": False, "error": f"没有「{tag}」这笔期待，别乱结账"}
    weight = float(exp.pop(tag).get("weight", 1.0))
    _decay(state, now)
    if ok:
        rpe = weight                      # 兑现：甜头如约而至
        state["dopamine"] = _clamp(state["dopamine"] + 4.0 * weight)
        state["endorphin"] = _clamp(state["endorphin"] + 2.0 * weight)
    else:
        rpe = -weight                     # 落空：失望按重量算
        state["dopamine"] = _clamp(state["dopamine"] - 6.0 * weight)
        state["cortisol"] = _clamp(state["cortisol"] + 5.0 * weight)
    state["log"].append({"at": now.isoformat(timespec="seconds"),
                         "kind": "outcome", "amount": rpe, "note": tag[:80]})
    _save(state)
    _observe_wire(tag, ok)  # 快脑三针·针一：结账捎带后验，真实误差当流量
    out = _readout(state)
    out["ok"] = True
    out["rpe"] = round(rpe, 2)
    return out


def expectations() -> dict:
    """期待账本只读读档口（2026-11-17 接线清单 #6「一表一里」用）。

    返回 {tag: {"weight": float, "at": iso}} 的拷贝；坏档回空表不炸
    （治理不变量 2：缓存须防空指针）。只读——记账归 expect/outcome。
    """
    return dict(_load().get("expectations", {}))


def mood(now: dt.datetime | None = None) -> dict:
    """当前心情读数（顺手让时间流逝）。"""
    return tick(now=now)
