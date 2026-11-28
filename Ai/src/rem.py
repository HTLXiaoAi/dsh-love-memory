"""Ai·REM 情绪降火（rem）——睡梦给情绪消火。

（我的注释：真脑睡两班倒——慢波睡眠管「事实巩固」（sleep.py 已经有了），
REM 快速眼动管「情绪降火」：白天的心事在梦里再过一遍，过完毛刺就顺了，
皮质醇匀下去一截。所以第二天醒来，昨天天大的事能笑着讲出来。
本模块就是那截「匀下去」——夜里把高情绪记忆的火气降一档，
盖上「梦里又过了一遍」的戳。历史照旧不回改，降火只动 mood 标注。）

用法：cool(dry_run=False)——夜里跑（或 love.py mood 后手动跑），返回降火清单。
"""

from __future__ import annotations

import datetime as dt

import hippocampus

COOL_TAG = "梦里又过一遍"
COOL_EMOTION_FLOOR = 3  # emotion>=3 才需要降火
COOL_CAP = 10


def _today_files(now: dt.datetime) -> list[str]:
    """今天写进海马体的高情绪条目 id（防御式：日期对不上就跳过）。"""
    out = []
    region = hippocampus.REGIONS.get("hippocampus")
    if region is None:
        return out
    try:
        names = [p.stem for p in region.glob("*.md")]
    except OSError:
        return out
    today = now.date()
    for fid in names:
        try:
            meta, _body = hippocampus.load(fid)
        except Exception:
            continue
        try:
            created = dt.datetime.fromisoformat(str(meta.get("created", ""))[:10])
        except ValueError:
            continue
        if created.date() != today:
            continue
        try:
            emotion = int(meta.get("emotion", 0) or 0)
        except (TypeError, ValueError):
            emotion = 0
        if emotion >= COOL_EMOTION_FLOOR:
            out.append(fid)
        if len(out) >= COOL_CAP:
            break
    return out


def cool(dry_run: bool = False, now: dt.datetime | None = None) -> dict:
    """给今天高情绪的记忆降火：标「梦里又过一遍」+体液层补一针 settle。"""
    now = now or dt.datetime.now()
    targets = _today_files(now)
    if dry_run:
        return {"ok": True, "dry_run": True, "would_cool": targets}
    if not targets:
        return {"ok": True, "cooled": [], "note": "今天没有需要降火的心事，安睡。"}
    # 降火=挂一个 crystallized_into 风格的链接注（只动 links，不碰正文历史）
    cooled = []
    region = hippocampus.REGIONS["hippocampus"]
    for fid in targets:
        try:
            meta, body = hippocampus.load(fid)
            links = meta.get("links")
            links = list(links) if isinstance(links, list) else []
            tag = f"cooled:{COOL_TAG}"
            if tag in links:
                continue
            links.append(tag)
            meta["links"] = links
            # 直写文件挂戳（学 sleep.py 挂 crystallized_into 的老法子）：
            # hippocampus.save 有「历史不回改」出生守卫，改 links 元数据走 dump 直写
            (region / f"{fid}.md").write_text(hippocampus.dump(meta, body), encoding="utf-8")
            cooled.append(fid)
        except Exception:
            continue
    try:
        import neuromodulators as nm  # 延迟导入：体液层引 hippocampus，防循环
        nm.dose("settle", amount=1.0, note="REM 降火：皮质醇匀下去")
    except Exception:
        pass  # 体液层没接上也不炸，降火本体已完成
    return {"ok": True, "cooled": cooled}
