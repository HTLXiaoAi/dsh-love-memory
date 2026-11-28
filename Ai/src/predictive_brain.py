# -*- coding: utf-8 -*-
"""Ai·预测脑（predictive_brain）——先猜后验的思考引擎。

（我的注释：真脑不是等刺激来了才反应，是永远在「先猜」——
丘脑皮层拿旧经验预演下一秒，现实来了只把「猜错的部分」
（预测误差）往上传。Karl Friston 管这个叫预测加工，
人话就是：老师改卷只改你错的题，对的题看都不看。
本系统的版本：predict() 先猜、observe() 后验，误差小走快通道
随手修正，误差大就喊慢思考（惊动惊讶表 anterior_cingulate），
并按 delta 规则更新每个题目的「猜得准不准」置信度。
从此 recall 不只是「查」，思考学会了「猜」。）

失效条件（机制阶段铁律：先写失效条件再落笔）：
①拿到结果却不算误差——先猜后验流于形式；
②误差大小不决定思考深度——大误差也走快通道；
③模型永不更新——猜对猜错都不学；
④没猜就验、验了没对上账——单子对不上；
⑤大误差不喊人——惊讶表（ACC）没被惊动；
⑥敢联网或日志无限长——本地 brain/predictive_brain.json，封顶。

数据：brain/predictive_brain.json（预测单+误差流水封顶 60 笔+题目置信表）。
用法：predict(key, expected) 先猜；observe(key, actual) 后验；
status() 看在猜的单子和各题的置信度。
"""

from __future__ import annotations

import datetime as dt
import json

import hippocampus

LOG_CAP = 60          # 误差流水封顶
SLOW_THRESHOLD = 0.5  # 误差到这条线就喊慢思考
LEARN_RATE = 0.2      # 置信度 delta 规则步长
CONF_MIN = 0.01
CONF_MAX = 0.99


def _state_file():
    return hippocampus.BRAIN_DIR / "predictive_brain.json"


def _defaults() -> dict:
    return {"predictions": {}, "models": {}, "log": []}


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
    preds = data.get("predictions")
    if isinstance(preds, dict):
        out["predictions"] = {k: v for k, v in preds.items() if isinstance(v, dict)}
    models = data.get("models")
    if isinstance(models, dict):
        out["models"] = {k: v for k, v in models.items() if isinstance(v, dict)}
    log = data.get("log")
    if isinstance(log, list):
        out["log"] = [e for e in log if isinstance(e, dict)][-LOG_CAP:]
    return out


def _save(state: dict) -> None:
    state["log"] = state["log"][-LOG_CAP:]
    _state_file().write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")


def _now(now=None) -> str:
    return (now or dt.datetime.now()).isoformat(timespec="seconds")


def _error(expected, actual) -> float:
    """预测误差：数字看归一化距离，非数字看对没对上（0 或 1）。"""
    try:
        e = float(expected)
        a = float(actual)
        denom = max(1.0, abs(e), abs(a))
        return round(min(1.0, abs(e - a) / denom), 4)
    except (TypeError, ValueError):
        return 0.0 if str(expected) == str(actual) else 1.0


def _update_conf(old: float, hit: bool, lr: float = LEARN_RATE) -> float:
    """delta 规则：猜对往 1 靠，猜错往 0 靠——模型是学出来的。
    学习步长由换挡杆按档位拧（电线第二根），拧不动就用出厂值。"""
    target = 1.0 if hit else 0.0
    new = float(old) + lr * (target - float(old))
    return round(min(CONF_MAX, max(CONF_MIN, new)), 3)


def _mods() -> tuple[float, float]:
    """问换挡杆现在拧到几档：(慢思考门槛, 学习步长)。换挡杆坏了回出厂值。"""
    try:
        import gear_shift  # 延迟导入防循环：变速箱是上游
        m = gear_shift.mods(gear_shift.gear().get("gear", 2))
        return float(m.get("slow_threshold", SLOW_THRESHOLD)), float(m.get("learn_rate", LEARN_RATE))
    except Exception:
        return SLOW_THRESHOLD, LEARN_RATE


def predict(key: str, expected, confidence: float = 0.5, now=None) -> dict:
    """先猜：给 key 立一张预测单。同 key 旧单没验就被换掉（换猜不留双单）。"""
    key = (key or "").strip()
    if not key:
        return {"ok": False, "error": "猜也要有个题目名"}
    try:
        confidence = min(CONF_MAX, max(CONF_MIN, float(confidence)))
    except (TypeError, ValueError):
        confidence = 0.5
    state = _load()
    replaced = key in state["predictions"]
    state["predictions"][key] = {"key": key, "expected": expected,
                                 "confidence": confidence, "created": _now(now)}
    _save(state)
    return {"ok": True, "key": key, "expected": expected,
            "confidence": confidence, "replaced": replaced}


def observe(key: str, actual, now=None) -> dict:
    """后验：拿现实对答案——误差小快通道修正，误差大喊慢思考。"""
    key = (key or "").strip()
    state = _load()
    pred = state["predictions"].pop(key, None)  # 失效条件④：没猜就验不许糊弄
    if pred is None:
        return {"ok": False, "error": f"「{key}」没猜过怎么验（先 predict）"}
    err = _error(pred.get("expected"), actual)
    slow_th, lr = _mods()  # 失效条件③补：学习率也归换挡杆调
    slow = err >= slow_th
    verdict = "慢思考：误差太大，叫醒慢系统" if slow else "快通道修正：小误差随手改"
    acc_logged = False
    if slow:  # 失效条件⑤：大误差必须惊动惊讶表
        try:
            import anterior_cingulate as acc  # 延迟导入防循环：惊讶表是下游
            acc.conflict(kind="预测误差", expected=pred.get("expected"),
                         actual=actual, note=key)
            acc_logged = True
        except Exception:
            pass  # 惊讶表没接上也不炸，但账上记着 acc_logged=False
    model = state["models"].setdefault(
        key, {"hits": 0, "misses": 0, "confidence": float(pred.get("confidence", 0.5)),
              "last_error": None, "updated": ""})
    hit = err < slow_th
    if hit:
        model["hits"] = int(model.get("hits", 0)) + 1
    else:
        model["misses"] = int(model.get("misses", 0)) + 1
    model["confidence"] = _update_conf(model.get("confidence", 0.5), hit, lr)  # 失效条件③：学
    model["last_error"] = err
    model["updated"] = _now(now)
    state["log"].append({"t": _now(now), "key": key, "expected": pred.get("expected"),
                         "actual": actual, "error": err, "slow": slow})
    _save(state)
    return {"ok": True, "key": key, "error": err, "slow": slow, "verdict": verdict,
            "acc_logged": acc_logged, "confidence": model["confidence"],
            "hits": model["hits"], "misses": model["misses"]}


def status(now=None) -> dict:
    """看账：在猜的单子、各题的置信度、最近几笔误差。"""
    state = _load()
    outstanding = [{"key": k, "expected": v.get("expected"),
                    "confidence": v.get("confidence"), "created": v.get("created")}
                   for k, v in state["predictions"].items()]
    slow_n = sum(1 for e in state["log"] if e.get("slow"))
    weak = [k for k, v in state["models"].items()
            if float(v.get("confidence", 0.5)) < 0.2]
    return {"ok": True, "outstanding": outstanding,
            "models": state["models"], "recent": state["log"][-5:],
            "slow_thinks": slow_n,
            "verdict": (f"在猜 {len(outstanding)} 张单；慢思考喊过 {slow_n} 回"
                        + (f"；{','.join(weak)} 的模型置信度太低该重建" if weak else ""))}
