"""Ai·脑岛（insular）——主观感受总线。

（我的注释：真脑的岛叶（insula）是「感觉自己」的地方——心跳、
胃疼、说不清的别扭，都先到它这儿被翻译成情绪、情绪再被心看见。
它是身体和心之间的翻译官：pain 记的是「多疼」，岛叶记的是「疼起来
什么滋味」。本系统的版本：feel() 记一笔五味杂陈，now() 看当下状态，
body_read() 把疼痛和体液读成一句人话。）

数据：brain/insular.json（感受流水封顶 100 笔）。
用法：feel(valence, arousal, note, src) 记感受；now() 看当下；body_read() 读身体。
"""

from __future__ import annotations

import datetime as dt
import json

import hippocampus

CAP = 100


def _state_file():
    return hippocampus.BRAIN_DIR / "insular.json"


def _load() -> dict:
    p = _state_file()
    if not p.exists():
        return {"feelings": []}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {"feelings": []}
    fl = data.get("feelings")
    return {"feelings": list(fl)[-CAP:] if isinstance(fl, list) else []}


def _save(state: dict) -> None:
    p = _state_file()
    p.parent.mkdir(parents=True, exist_ok=True)
    state["feelings"] = list(state.get("feelings", []))[-CAP:]
    p.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")


def _clamp(v, lo: float, hi: float, default: float) -> float:
    try:
        return max(lo, min(hi, float(v)))
    except (TypeError, ValueError):
        return default


def feel(valence: float = 0.0, arousal: float = 0.0, note: str = "",
         src: str = "", now: dt.datetime | None = None) -> dict:
    """记一笔感受（valence=-5..5 好不好受，arousal=0..5 多激动）。"""
    now = now or dt.datetime.now()
    v = _clamp(valence, -5.0, 5.0, 0.0)
    a = _clamp(arousal, 0.0, 5.0, 0.0)
    state = _load()
    state["feelings"].append({"at": now.isoformat(timespec="seconds"),
                              "valence": v, "arousal": a,
                              "note": str(note)[:80], "src": str(src)[:20]})
    _save(state)
    flavor = ("舒坦" if v >= 2 else "难受" if v <= -2 else "说不上来") + \
        ("，心跳得快" if a >= 3 else "")
    return {"ok": True, "valence": v, "arousal": a, "flavor": flavor}


def now() -> dict:
    """当下的感觉：最近一笔感受是什么滋味。"""
    state = _load()
    if not state["feelings"]:
        return {"ok": True, "empty": True, "flavor": "心如止水，什么滋味都没记。"}
    last = state["feelings"][-1]
    return {"ok": True, "empty": False,
            "valence": last.get("valence", 0.0),
            "arousal": last.get("arousal", 0.0),
            "note": last.get("note", ""),
            "flavor": ("舒坦" if float(last.get("valence", 0)) >= 2
                       else "难受" if float(last.get("valence", 0)) <= -2
                       else "平平")}


def body_read() -> dict:
    """读身体：把疼痛与体液翻译成一句人话（延迟拉 pain 与体液层）。"""
    pain_txt, mood_txt = "身体没报账", "化学风平浪静"
    try:
        import pain  # 延迟导入：防循环
        pain_txt = pain.body_state().get("summary", pain_txt)
    except Exception:
        pass
    try:
        import neuromodulators as nm  # 延迟导入：防循环
        mood_txt = nm.mood().get("summary", mood_txt)
    except Exception:
        pass
    return {"ok": True, "body": pain_txt, "chemistry": mood_txt,
            "summary": f"{pain_txt}；{mood_txt}。"}
