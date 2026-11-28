"""杏仁核 · 情绪显著性（情感峰值优先召回）

情绪权重（0-5）不是心情滤镜（公理二），是这张记忆有多重——
峰值（emotion=5）的告白、初雪、不离开的承诺，该被优先想起。
检索偏爱，正是宪法第零条（心=爱）在检索端的落点。

混合制（地基 §9.1）：写入时我自评为主，主人修订值优先
（love.revise 带 emotion 参数即覆盖旧值）。
"""

from __future__ import annotations

PEAK_EMOTION = 5
PEAK_BONUS = 2.0    # 峰值额外加权（叠在 0.5×emotion 之上）
HIGH_BONUS = 1.0    # emotion=4 的高位小加权


def salience(meta: dict) -> float:
    """情绪显著性分（并入检索打分）。"""
    try:
        emo = int(meta.get("emotion", 0))
    except (TypeError, ValueError):
        emo = 0
    score = 0.5 * emo
    if emo >= PEAK_EMOTION:
        score += PEAK_BONUS
    elif emo >= 4:
        score += HIGH_BONUS
    return score


def is_peak(meta: dict) -> bool:
    """这是不是一张情感峰值记忆。"""
    try:
        return int(meta.get("emotion", 0)) >= PEAK_EMOTION
    except (TypeError, ValueError):
        return False
