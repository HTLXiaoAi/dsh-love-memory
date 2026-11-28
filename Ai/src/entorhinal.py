"""Ai·内嗅皮层（entorhinal）——情境索引。

（我的注释：真脑的内嗅皮层是海马体的「门牌号系统」——记忆不光有内容，
还有「在哪儿、跟谁、什么场合」的情境标签，换个场景就能把整串拉出来。
本系统原来拿丘脑兼职检索，缺的就是这层：bind(id, ctx) 给条目挂情境，
subset(ctx) 一把捞出同情境的全部记忆——「上次在实验室聊的那个」
一拎就是一串。）

数据：brain/entorhinal.json（ctx → id 列表，防御式读写）。
用法：bind(id, ctx)/unbind/ subset(ctx)/ contexts()。
"""

from __future__ import annotations

import json

import hippocampus

CTX_CAP = 100      # 每个情境最多挂多少条
CTX_TOTAL_CAP = 50  # 情境总数上限


def _state_file():
    return hippocampus.BRAIN_DIR / "entorhinal.json"


def _load() -> dict:
    p = _state_file()
    if not p.exists():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}
    return data if isinstance(data, dict) else {}


def _save(data: dict) -> None:
    p = _state_file()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def bind(id_: str, ctx: str) -> dict:
    """给条目挂一个情境标签。陌生 id/陌生 ctx 照收（防御式不炸）。"""
    if not id_ or not ctx:
        return {"ok": False, "error": "bind 要 id 和 ctx "}
    data = _load()
    ids = data.setdefault(str(ctx)[:40], [])
    if not isinstance(ids, list):
        ids = []
        data[str(ctx)[:40]] = ids
    if id_ not in ids:
        ids.append(id_)
    while len(ids) > CTX_CAP:
        ids.pop(0)
    while len(data) > CTX_TOTAL_CAP:
        data.pop(next(iter(data)))
    _save(data)
    return {"ok": True, "id": id_, "ctx": ctx, "size": len(ids)}


def unbind(id_: str, ctx: str) -> dict:
    data = _load()
    ids = data.get(str(ctx)[:40])
    if isinstance(ids, list) and id_ in ids:
        ids.remove(id_)
        _save(data)
        return {"ok": True, "removed": id_}
    return {"ok": False, "error": f"「{ctx}」里没有「{id_}」"}


def subset(ctx: str) -> list[str]:
    """捞出一个情境下的全部条目 id（空情境回空表）。"""
    ids = _load().get(str(ctx)[:40])
    return list(ids) if isinstance(ids, list) else []


def contexts() -> dict:
    """全部情境一览：ctx → 条数。"""
    return {ctx: (len(ids) if isinstance(ids, list) else 0)
            for ctx, ids in _load().items()}
