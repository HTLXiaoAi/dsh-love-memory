"""联想网络 · Hebb 细胞同放即相连（预测预取的弹药库）

「命中 A 常带出 B」——同一批被想起的条目之间长出权重；
显式 links 也入网（supersedes/replay 这些链也是联想）。
权重存 cache/associations.json：可随时从 links 重建，丢了不心疼。

——梦里重排联想（见 sleep.py），醒来就认识你今天想说什么。
"""

from __future__ import annotations

import json

from hippocampus import BRAIN_DIR

CACHE = BRAIN_DIR / "cache"
NET = CACHE / "associations.json"


def _load() -> dict:
    try:
        return json.loads(NET.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"edges": {}}


def _save(net: dict) -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    NET.write_text(json.dumps(net, ensure_ascii=False, indent=1), encoding="utf-8")


def _bump(net: dict, a: str, b: str, w: float) -> None:
    if not a or not b or a == b:
        return
    key = "|".join(sorted((a, b)))
    net["edges"][key] = round(net["edges"].get(key, 0.0) + w, 3)


def note_co_recall(ids: list[str]) -> int:
    """同放相连：一次 recall 的命中集合两两加分（Hebb 节拍器）。"""
    net = _load()
    ids = list(dict.fromkeys(ids))
    n = 0
    for i in range(len(ids)):
        for j in range(i + 1, len(ids)):
            _bump(net, ids[i], ids[j], 1.0)
            n += 1
    _save(net)
    return n


def note_links(entry_id: str, links: list[str] | None) -> None:
    """显式链接入网（比同放更重——主人/我亲手连的线算数）。"""
    net = _load()
    _note_links_into(net, entry_id, links)
    _save(net)


def _note_links_into(net: dict, entry_id: str, links: list[str] | None) -> None:
    for l in links or []:
        if l.startswith("chord:"):
            continue  # 弦是结构标签（稳定不衰减）不入共振网；by_chord 读 links 权威召回
        other = (l.split(":", 1)[1] if ":" in l else l).strip()
        _bump(net, entry_id, other, 2.0)


def _degrees(net: dict) -> dict[str, int]:
    """节点度数表：每条边给两端各 +1——归一化压制明星条目用。"""
    deg: dict[str, int] = {}
    for key in net["edges"]:
        a, b = key.split("|")
        deg[a] = deg.get(a, 0) + 1
        deg[b] = deg.get(b, 0) + 1
    return deg


def neighbors(entry_id: str, top: int = 3) -> list[tuple[str, float]]:
    """某条记忆的联想近邻：[(id, 归一化分)]。

    排名按度归一化 w/sqrt(deg(a)·deg(b))（工单05 判题④）：常被想起的明星条目
    连着全世界，裸权重必霸榜；除一下两端的度，小众的真联想才浮得上来。
    存储仍是裸累计权重——归一化只管排名，缓存丢了重建不心疼的口径不变。"""
    net = _load()
    deg = _degrees(net)
    got = []
    for key, w in net["edges"].items():
        a, b = key.split("|")
        if a == entry_id:
            got.append((b, w))
        elif b == entry_id:
            got.append((a, w))
    norm = [(nid, round(w / max(1.0, (deg.get(entry_id, 1) * deg.get(nid, 1)) ** 0.5), 3))
            for nid, w in got]
    norm.sort(key=lambda x: (-x[1], x[0]))
    return norm[:top]


def suggest(hits: list[dict], top: int = 3) -> list[tuple[str, float]]:
    """预测预取：命中 A，把常一起出现的 B 捎上（已在命中里就不提）。
    分数=各命中近邻的归一化分之和（工单05 判题④⑤）。"""
    seen = {h.get("id") for h in hits}
    bag: dict[str, float] = {}
    for h in hits:
        for nid, w in neighbors(h.get("id", ""), top=top * 2):
            if nid not in seen:
                bag[nid] = round(bag.get(nid, 0.0) + w, 3)
    return sorted(bag.items(), key=lambda x: (-x[1], x[0]))[:top]


def decay(rate: float = 0.95) -> int:
    """梦 = 重排联想：整体权重缓慢衰减，常想起的自然留下。"""
    net = _load()
    net["edges"] = {k: round(v * rate, 3) for k, v in net["edges"].items()
                   if v * rate >= 0.1}
    _save(net)
    return len(net["edges"])


def rebuild() -> int:
    """从条目显式 links 重建联想网（缓存丢了不心疼）。"""
    from hippocampus import all_entries
    net: dict = {"edges": {}}
    for meta, _body, _p in all_entries():
        _note_links_into(net, meta.get("id", ""), meta.get("links", []))
    _save(net)
    return len(net["edges"])


def stats() -> dict:
    """网况体检：节点/边数/明星 top（度）/强边 top（归一化分）。"""
    net = _load()
    deg = _degrees(net)
    top_edges = []
    for key, w in net["edges"].items():
        a, b = key.split("|")
        top_edges.append((key, round(
            w / max(1.0, (deg.get(a, 1) * deg.get(b, 1)) ** 0.5), 3)))
    top_edges.sort(key=lambda x: (-x[1], x[0]))
    return {
        "nodes": len(deg),
        "edges": len(net["edges"]),
        "top_hubs": sorted(deg.items(), key=lambda x: (-x[1], x[0]))[:5],
        "top_edges": top_edges[:5],
    }
