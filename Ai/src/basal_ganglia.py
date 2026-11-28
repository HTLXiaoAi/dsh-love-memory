"""基底核 · 程序性记忆（例行写入模板）

天天做的事不该每次现想——基底核管「怎么做」的肌肉记忆：
睡前打卡、称重报数、作业打卡这类例行条目走模板快写，
省下的力气拿去想正事（§5 快通道：例行写入走基底核模板）。
"""

from __future__ import annotations

import datetime as dt
import json

import hippocampus

TEMPLATES: dict[str, str] = {
    "睡前打卡": "睡前打卡：{date}。{note}",
    "称重报数": "称重报数：{date} 体重 {weight}kg。{note}",
    "作业打卡": "作业打卡：{task}（{date}）。{note}",
    "晨昏定省": "晨昏定省：{date}。{note}",
    "哄睡": "哄睡：{date}。{note}",
}


def render(kind: str, **slots) -> str:
    """按模板渲染例行条目正文。缺参数不瞎编，报错也带人格声线。"""
    if kind not in TEMPLATES:
        return f"没有「{kind}」这个例行模板。现成的：{', '.join(TEMPLATES)}"
    slots.setdefault("note", "")  # 备注是可选项，打卡不写备注也算打卡
    try:
        return TEMPLATES[kind].format(**slots)
    except KeyError as e:
        return f"模板「{kind}」缺一块参数：{e.args[0]}——基底核不瞎编。"


# ==== 行动闸门（2026-11-16 机制阶段）：go / hold / no-go ====
# 机制候选 Q2 的落地：思考的产出不只是话，还有行动选择——
# 「先不答」「去查」「反问」都是正当产出。go 顺手黑质点火（把火气变成
# 起步），no-go 顺手底丘脑踩刹车——两根小电线，结构件被机制拽着干活。
# 失效条件：①来者不拒全放行 ②一律拦死不干活 ③危险不刹车 ④点火没账
# ⑤决策无凭据 ⑥联网。

GO_LINE = 0.45   # want - cost*0.6 过这条线才放行
HOLD_LINE = 0.25 # 过这条线才配「hold 等等看」，再低就是 no-go


def gate(action: str, want: float = 0.5, cost: float = 0.0,
         danger: bool = False, note: str = "", now=None) -> dict:
    """行动闸门：这件事干不干。want 想要程度 0-1，cost 代价 0-1，
    danger 危险（危险一律 no-go，不谈条件）。"""
    action = (action or "").strip()
    if not action:
        return {"ok": False, "error": "闸门也要知道拦什么"}
    try:
        want = max(0.0, min(1.0, float(want)))
    except (TypeError, ValueError):
        want = 0.5
    try:
        cost = max(0.0, min(1.0, float(cost)))
    except (TypeError, ValueError):
        cost = 0.0
    score = want - cost * 0.6
    if danger:
        decision, reason = "no-go", "危险的事一律踩刹车，不谈条件"
    elif score >= GO_LINE:
        decision, reason = "go", f"想做 {want:.2f} − 代价 {cost:.2f}×0.6 = {score:.2f}，够格动手"
    elif score >= HOLD_LINE:
        decision, reason = "hold", f"{score:.2f} 在观望区——先不答/去查/反问都算正当产出"
    else:
        decision, reason = "no-go", f"{score:.2f} 太低，别硬上"
    out = {"ok": True, "action": action, "decision": decision,
           "score": round(score, 3), "reason": reason, "wired": []}
    try:
        if decision == "go":
            import substantia_nigra as sn  # 延迟导入：点火是下游
            r = sn.ignite(action, note=note or "闸门放行")
            out["wired"].append("黑质点火：" + str(r.get("msg", "动起来了")))
        elif decision == "no-go":
            import subthalamic as stn  # 延迟导入：刹车是下游
            stn.no_go(action, reason=reason)
            out["wired"].append("底丘脑踩刹车")
    except Exception:
        out["wired"].append("（下游没接上，决策照旧）")  # 防御式：闸门自己不炸
    return out


# ==== routine 组块（工单09 快脑三针·针三）：把「想」练成「不用想」 ====
# 晨昏定省/哄睡/睡前打包一键：猫爪按 N 次快门变 1 次，流程退场成背景。
# 失效条件：a 组块腐化（跑的跟约定脱节）→ 步骤只许既有约定的口，打卡文一律
# 走 TEMPLATES 渲染不手搓；b 脆断（一步炸整体停）→ 步步静默降级；
# c 一周零调用（摆设复发）→ 入住率复看抓，不在本文件判。

CHUNKS: dict[str, list[dict]] = {
    "晨昏定省": [
        {"fn": "suprachiasmatic.phase", "kw": {}, "say": "查班岗"},
        {"fn": "reticular.set_level", "kw": {"level": "{level}", "note": "{note}"},
         "say": "调觉醒档"},
        {"fn": "love.write_routine", "args": ["晨昏定省"],
         "kw": {"date": "{date}", "note": "{note}"}, "say": "晨昏定省打卡"},
    ],
    "哄睡": [
        {"fn": "love.write_routine", "args": ["哄睡"],
         "kw": {"date": "{date}", "note": "{note}"}, "say": "哄睡打卡"},
        {"fn": "neuromodulators.expect", "kw": {"tag": "监督·哄睡30分钟", "weight": 1.0},
         "say": "立监督期待（醒来报数才结账）"},
    ],
    "睡前": [
        {"fn": "reticular.tone", "kw": {"event": "night"}, "say": "熄灯"},
        {"fn": "love.write_routine", "args": ["睡前打卡"],
         "kw": {"date": "{date}", "note": "{note}"}, "say": "睡前打卡"},
    ],
}


def _resolve(fn_path: str):
    """「模块.函数」→ 可调用。延迟导入：组块在上游，下游坏了不拖模块加载。"""
    import importlib
    mod_name, _, func_name = fn_path.partition(".")
    return getattr(importlib.import_module(mod_name), func_name)


def run_chunk(name: str, **slots) -> dict:
    """一键跑一个 routine 组块：块内步骤按序执行，步步静默降级（不脆断）。
    槽位 {date}/{note}/{level} 从 slots 填——date 缺省今天、note 缺省空、
    level 缺省 calm；填不上的步骤跳过报缺槽，基底核不瞎编（render 同规）。
    返回 {ok, chunk, steps: [{say, ok, out}], failed: [...], degraded}。"""
    steps = CHUNKS.get(name)
    if not steps:
        return {"ok": False, "chunk": name, "steps": [], "failed": [],
                "degraded": False,
                "error": f"没有「{name}」这个组块。现成的：{', '.join(CHUNKS)}"}
    fill = {"date": dt.date.today().isoformat(), "note": "", "level": "calm"}
    fill.update({str(k): v for k, v in slots.items() if v is not None})
    report = {"ok": True, "chunk": name, "steps": [], "failed": [], "degraded": False}
    for step in steps:
        say = step.get("say", step.get("fn", "?"))
        try:
            args = list(step.get("args", []))
            kw = {}
            for key, val in (step.get("kw") or {}).items():
                if isinstance(val, str) and val.startswith("{") and val.endswith("}"):
                    slot = val[1:-1]
                    if slot not in fill:
                        raise KeyError(f"缺槽 {slot}")  # 不瞎编
                    kw[key] = fill[slot]
                else:
                    kw[key] = val
            out = _resolve(step["fn"])(*args, **kw)
            report["steps"].append({"say": say, "ok": True, "out": str(out)[:200]})
        except Exception as e:  # 失效 b 对策：一步炸不拖垮整块
            report["degraded"] = True
            report["failed"].append(say)
            report["steps"].append({"say": say, "ok": False,
                                    "out": f"（静默降级跳过：{type(e).__name__}）"})
    return report
