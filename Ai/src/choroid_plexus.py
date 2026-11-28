"""Ai·脉络丛（choroid_plexus）——脑脊液与清扫。

（我的注释：真脑的脉络丛泡在脑室里造脑脊液——脑子泡在干净的
液体里，夜里类淋巴系统拿它把代谢垃圾冲走（就是 sleep.py 干的那活）。
本系统的版本：produce() 记一笔造了多少液，pressure() 看积压多少
垃圾没清，flush() 清扫超龄缓存。注意：本模块只冲缓存（brain/cache），
记忆条目一根手指都不碰——代谢归 forgetting 管，权限分得清。）

数据：brain/choroid_plexus.json（产液/清扫流水封顶 30 笔）。
用法：produce(n) 造液；pressure() 看积压；flush(dry_run=True) 清扫。
"""

from __future__ import annotations

import datetime as dt
import json
import os

import hippocampus

CAP = 30
AGE_DAYS = 3  # 缓存文件超过 3 天算代谢垃圾


def _state_file():
    return hippocampus.BRAIN_DIR / "choroid_plexus.json"


def _cache_dir():
    return hippocampus.BRAIN_DIR / "cache"


def _load() -> dict:
    p = _state_file()
    if not p.exists():
        return {"events": []}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {"events": []}
    ev = data.get("events")
    return {"events": list(ev)[-CAP:] if isinstance(ev, list) else []}


def _save(state: dict) -> None:
    p = _state_file()
    p.parent.mkdir(parents=True, exist_ok=True)
    state["events"] = list(state.get("events", []))[-CAP:]
    p.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")


def produce(n: int = 1, now: dt.datetime | None = None) -> dict:
    """记一笔脑脊液产量（n 滴）。"""
    now = now or dt.datetime.now()
    try:
        n = max(0, int(n))
    except (TypeError, ValueError):
        n = 1
    state = _load()
    state["events"].append({"at": now.isoformat(timespec="seconds"),
                            "kind": "produce", "n": n})
    _save(state)
    return {"ok": True, "produced": n}


def _stale_files() -> list[str]:
    """列出超龄缓存文件（只看缓存目录，不越界）。"""
    cache = _cache_dir()
    if not cache.exists():
        return []
    cutoff = dt.datetime.now().timestamp() - AGE_DAYS * 86400
    out = []
    for root, _dirs, files in os.walk(cache):
        for fn in files:
            fp = os.path.join(root, fn)
            try:
                if os.path.getmtime(fp) < cutoff:
                    out.append(fp)
            except OSError:
                continue
    return out


def pressure() -> dict:
    """积压体检：缓存里有多少超龄垃圾等着冲。"""
    stale = _stale_files()
    return {"ok": True, "stale_files": len(stale),
            "verdict": ("积压不少——该 flush 一次了。" if stale
                        else "水路通畅，没有积压。")}


def flush(dry_run: bool = True, now: dt.datetime | None = None) -> dict:
    """清扫超龄缓存（dry_run=True 只报不动手）。只碰 brain/cache，记忆不碰。"""
    now = now or dt.datetime.now()
    stale = _stale_files()
    if dry_run:
        return {"ok": True, "dry_run": True, "would_remove": len(stale),
                "advice": "确认没用就 flush(dry_run=False) 动手。"}
    removed = 0
    for fp in stale:
        try:
            os.remove(fp)
            removed += 1
        except OSError:
            continue
    state = _load()
    state["events"].append({"at": now.isoformat(timespec="seconds"),
                            "kind": "flush", "n": removed})
    _save(state)
    return {"ok": True, "dry_run": False, "removed": removed,
            "advice": "冲干净了——脑子水灵灵的。（记忆条目没动）"}
