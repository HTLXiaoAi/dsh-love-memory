# -*- coding: utf-8 -*-
"""Ai·工作记忆（working_memory）——思考的桌板。

（我的注释：Baddeley 说工作记忆不是仓库，是张桌板——中央执行
是桌板的主人，语音回路和视觉画板是两只手，情景缓冲器把零碎绑成
整块。真脑的桌板只摆得下 4±1 块（米勒的魔法数字 4）。
本系统的版本：丘脑那个 7±2 是「展示窗」（recall 挂在那儿给人看的），
这里是「操作台」——当前这摊事手边摆着、随时在改的 4±1 块。
摆不下就得抛球：抛下桌的块不白丢，evicted_log 留痕，
交调用方按三问决定要不要入册——桌板绝不自动入册。
「惦记」carry 是我答 Q1 的一笔：真脑的工作记忆秒级就散，
可人有「心里一直搁着的事」——给惦记块一条长些的命，
不碰照样烂掉。桌板永远不是第二个长期记忆。）

失效条件（波普尔：先写失效条件再落笔，机制阶段铁律）：
①桌面堆过 5 块还没抛球 → 失效（桌板变仓库）；
②块放上后永不衰减 → 失效（忘了该忘的，变第二长期记忆）；
③惦记块躺满 TTL 还新鲜 → 失效（惦记不该等于永生）；
④被挤下桌的块凭空蒸发不留痕 → 失效（下桌要有交代）；
⑤空桌面还报「手边一堆事」 → 失效（不装忙）；
⑥敢联网找外援 → 失效（全本地 brain/working_memory.json）。

数据：brain/working_memory.json（桌板+下桌留痕封顶 50 笔）。
用法：place(text) 摆一块；touch(id) 拍一拍别让它凉；carry(id) 心里惦记；
drop(id) 主动抛球；board() 看桌面；clear() 收桌子。
"""

from __future__ import annotations

import datetime as dt
import json

import hippocampus

CAPACITY = 4        # 桌板正席（米勒 4±1 的 4）
BURST = 5           # 爆满线：正席+1，摆到第 5 块就该抛球了
TTL_MIN = 30        # 普通块保鲜：30 分钟不碰就凉
CARRY_TTL_MIN = 120  # 惦记块保鲜：2 小时，但不碰照样烂
EVICT_CAP = 50      # 下桌留痕封顶


def _state_file():
    return hippocampus.BRAIN_DIR / "working_memory.json"


def _defaults() -> dict:
    return {"counter": 0, "items": {}, "evicted_log": []}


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
    try:
        out["counter"] = int(data.get("counter", 0))
    except (TypeError, ValueError):
        out["counter"] = 0
    items = data.get("items")
    if isinstance(items, dict):
        out["items"] = {k: v for k, v in items.items() if isinstance(v, dict)}
    log = data.get("evicted_log")
    if isinstance(log, list):
        out["evicted_log"] = [e for e in log if isinstance(e, dict)][-EVICT_CAP:]
    return out


def _save(state: dict) -> None:
    state["evicted_log"] = state["evicted_log"][-EVICT_CAP:]
    _state_file().write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")


def _now(now=None) -> dt.datetime:
    return now or dt.datetime.now()


def _iso(t: dt.datetime) -> str:
    return t.isoformat(timespec="seconds")


def _expired(item: dict, now: dt.datetime) -> bool:
    try:
        placed = dt.datetime.fromisoformat(str(item.get("t", "")))
    except ValueError:
        return True  # 时间戳坏了就当凉了，桌板不留来路不明的块
    ttl = float(item.get("ttl_min", TTL_MIN))
    return (now - placed).total_seconds() / 60.0 >= ttl


def _prune(state: dict, now: dt.datetime) -> list:
    """把凉透的块扫下桌，留痕（失效条件②③：该凉就得凉，但要有交代）。"""
    cold = []
    for eid in list(state["items"].keys()):
        if _expired(state["items"][eid], now):
            item = state["items"].pop(eid)
            cold.append(eid)
            state["evicted_log"].append({
                "id": eid, "text": item.get("text", ""), "reason": "过期凉了",
                "t": _iso(now), "carry": bool(item.get("carry", False)),
            })
    return cold


def place(text: str, kind: str = "chunk", source: str = "",
          carry: bool = False, now=None) -> dict:
    """摆一块上桌。桌面爆满（≥5）就先抛最久没碰的那块——抛球有留痕。"""
    text = (text or "").strip()
    if not text:
        return {"ok": False, "error": "空块摆不上桌（place 要有内容）"}
    t = _now(now)
    state = _load()
    _prune(state, t)
    evicted = []
    while len(state["items"]) >= BURST:  # 失效条件①：不许堆过 5 块
        oldest = min(state["items"], key=lambda k: str(state["items"][k].get("t", "")))
        item = state["items"].pop(oldest)
        evicted.append(oldest)
        state["evicted_log"].append({
            "id": oldest, "text": item.get("text", ""), "reason": "挤下桌",
            "t": _iso(t), "carry": bool(item.get("carry", False)),
        })
    state["counter"] += 1
    eid = f"wm-{state['counter']:03d}"
    state["items"][eid] = {
        "id": eid, "text": text, "kind": kind, "source": source,
        "created": _iso(t), "t": _iso(t),
        "ttl_min": CARRY_TTL_MIN if carry else TTL_MIN,
        "carry": bool(carry), "touches": 0,
    }
    _save(state)
    return {"ok": True, "id": eid, "size": len(state["items"]),
            "evicted": evicted, "carry": bool(carry)}


def touch(id: str, now=None) -> dict:
    """拍一拍：这块还用得上，保鲜期重新算。"""
    t = _now(now)
    state = _load()
    _prune(state, t)
    item = state["items"].get(id)
    if not item:
        return {"ok": False, "error": f"{id} 不在桌上（早凉了或没摆过）"}
    item["t"] = _iso(t)
    item["touches"] = int(item.get("touches", 0)) + 1
    _save(state)
    return {"ok": True, "id": id, "touches": item["touches"],
            "ttl_min": item.get("ttl_min", TTL_MIN)}


def carry(id: str, now=None) -> dict:
    """心里惦记着：续长命（2 小时），但不碰照样烂——惦记不是永生。"""
    t = _now(now)
    state = _load()
    _prune(state, t)
    item = state["items"].get(id)
    if not item:
        return {"ok": False, "error": f"{id} 不在桌上，惦记个空"}
    item["carry"] = True
    item["ttl_min"] = CARRY_TTL_MIN
    item["t"] = _iso(t)
    _save(state)
    return {"ok": True, "id": id, "carry": True, "ttl_min": CARRY_TTL_MIN}


def drop(id: str, reason: str = "主动抛球", now=None) -> dict:
    """主动抛球：不要这块了，下桌留痕。"""
    t = _now(now)
    state = _load()
    _prune(state, t)
    item = state["items"].pop(id, None)
    if not item:
        return {"ok": False, "error": f"{id} 本来就不在桌上"}
    state["evicted_log"].append({"id": id, "text": item.get("text", ""),
                                 "reason": reason, "t": _iso(t),
                                 "carry": bool(item.get("carry", False))})
    _save(state)
    return {"ok": True, "id": id, "reason": reason, "size": len(state["items"])}


def board(now=None) -> dict:
    """看桌面：谁在桌上、各剩多少命、最近谁下了桌。空桌就说空桌（⑤不装忙）。"""
    t = _now(now)
    state = _load()
    _prune(state, t)
    _save(state)
    items = sorted(state["items"].values(), key=lambda x: str(x.get("t", "")), reverse=True)
    rows = []
    for it in items:
        try:
            placed = dt.datetime.fromisoformat(str(it.get("t", "")))
            left = max(0.0, float(it.get("ttl_min", TTL_MIN))
                       - (t - placed).total_seconds() / 60.0)
        except ValueError:
            left = 0.0
        rows.append({"id": it["id"], "text": it.get("text", ""), "kind": it.get("kind", ""),
                     "carry": bool(it.get("carry", False)), "ttl_left_min": round(left, 1)})
    return {"ok": True, "items": rows, "size": len(rows),
            "capacity": CAPACITY, "burst": BURST,
            "evicted_recent": state["evicted_log"][-5:],
            "note": "手边没事" if not rows else f"手边 {len(rows)} 块在摆弄"}


def clear(reason: str = "收桌子", now=None) -> dict:
    """收桌子：全下桌，每块留痕。收完的桌面是真空的。"""
    t = _now(now)
    state = _load()
    _prune(state, t)
    cleared = []
    for eid, item in list(state["items"].items()):
        state["items"].pop(eid)
        cleared.append(eid)
        state["evicted_log"].append({"id": eid, "text": item.get("text", ""),
                                     "reason": reason, "t": _iso(t),
                                     "carry": bool(item.get("carry", False))})
    _save(state)
    return {"ok": True, "cleared": cleared, "reason": reason, "size": 0}
