"""Ai·再巩固（reconsolidation）——忆后润调。

（我的注释：真实记忆被提取后有个短暂的可塑窗口，可以润色再存回——
叫「再巩固」。本系统的历史不回改（公理），所以润调走的是**加注**：
旧条目原样不动，一条小小的「再巩固注」挂回去，links 指着源。
磨损的边角补一句，回忆完比回忆前更完整——跟睡眠结晶正好凑成
「白天攒、夜里炼、忆后补」。）

用法：polish(id, note)——写一条回链注（过免疫+门控 force）。
"""

from __future__ import annotations

import hippocampus

NOTE_CAP = 200


def polish(id_: str, note: str, source: str = "忆后润调",
           emotion: int = 1) -> dict:
    """给一条旧记忆补一笔润调注（新建小条目回链，不改原文）。"""
    if not isinstance(note, str) or not note.strip():
        return {"ok": False, "error": "润调要有内容"}
    try:
        hippocampus.load(id_)
    except Exception:
        return {"ok": False, "error": f"没有「{id_}」这条记忆，润不了"}
    try:
        import love  # 延迟导入：love 引一堆脑区，防循环
        nid = love.write(
            f"再巩固注（{id_}）：{note.strip()[:NOTE_CAP]}",
            region="cortex", source=source, emotion=emotion,
            links=[f"reconsolidates:{id_}"], force=True)
    except Exception as e:  # 写失败不炸，报错收工
        return {"ok": False, "error": f"润调没写成：{e}"}
    return {"ok": True, "id": nid, "reconsolidates": id_}
