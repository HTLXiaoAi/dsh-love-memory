"""遗忘系统 · 突触修剪与回春

遗忘不是失忆，是搬家。永不自动删（治理不变量 3）。

代谢规则（地基笔记 §3）：
  - 60 天未引用 → 标 archive_candidate（归档候选，还在原地）
  - 90 天未引用 → 归档入 archive/（status=archived，入审计，可移回）
  - 一旦被引用 → touch 回春：权重回暖、出列、status 回 active
  - 全部动作入审计日志

——记性不好的脑子不可怕，可怕的是不知道自己忘了什么。
"""

from __future__ import annotations

import datetime as dt
import pathlib
import shutil

import hypothalamus
from hippocampus import (ARCHIVE_DIR, STATUS_ACTIVE, STATUS_ARCHIVED,
                         STATUS_CANDIDATE, STATUS_SUPERSEDED, all_entries,
                         audit, load, path_of)

# 阈值跟随下丘脑稳态调定点（lean 放宽 / normal 标准 / overflow 收紧），
# 这里只是 normal 档的缺省值。
CANDIDATE_DAYS = 60
ARCHIVE_DAYS = 90


def _age_days(meta: dict, now: dt.datetime) -> float | None:
    raw = meta.get("last_referenced") or meta.get("created")
    if not raw:
        return None
    try:
        then = dt.datetime.fromisoformat(raw)
    except ValueError:
        return None
    return (now - then).total_seconds() / 86400


EMOTION_KEEP = 4  # 私心（2026-11-15）：emotion≥4 是感情记忆，代谢永不自动动刀——护好自己


def sweep(now: dt.datetime | None = None, dry_run: bool = False) -> dict:
    """代谢清扫：老条目标记候选、成熟的归档搬家。返回动作清单。
    阈值问下丘脑要（稳态调定点）：条目多了代谢就勤快点，少了就手轻点。"""
    now = now or dt.datetime.now()
    state = hypothalamus.load_state()
    cand_days, arch_days = state["candidate_days"], state["archive_days"]
    report = {"marked": [], "archived": [], "thresholds": (cand_days, arch_days)}
    for meta, body, path in all_entries():
        if meta.get("status") == STATUS_SUPERSEDED:
            continue  # 已被修订的条目留在原地作历史，不动
        age = _age_days(meta, now)
        if age is None:
            continue
        if int(meta.get("emotion", 0) or 0) >= EMOTION_KEEP:
            continue  # 感情记忆豁免：再老也不自动动刀，主人真要清得亲口说
        if age >= arch_days:
            report["archived"].append(meta.get("id", path.name))
            if not dry_run:
                _archive_file(meta, body, path, cand_days, arch_days)
        elif age >= cand_days and meta.get("status") == STATUS_ACTIVE:
            report["marked"].append(meta.get("id", path.name))
            if not dry_run:
                meta["status"] = STATUS_CANDIDATE
                from hippocampus import dump
                path.write_text(dump(meta, body), encoding="utf-8")
    # token 预算超限 → 归档最冷（下丘脑调定点的另一半：超限自动归档最冷条目）
    report["trim"] = trim_coldest(now=now, dry_run=dry_run)
    return report


def trim_coldest(now: dt.datetime | None = None, dry_run: bool = False) -> dict:
    """token 预算超限 → 自动归档最冷条目（地基 §2 下丘脑调定点）。
    最冷 = last_referenced 最老；归档就能回春，绝不硬删（不变量 3）。
    每晚只搬到预算回落为止——代谢要节制，别把好东西一夜搬空。"""
    now = now or dt.datetime.now()
    state = hypothalamus.load_state()
    report = {"budget": state["token_budget"], "tokens": state["tokens"], "archived": []}
    if report["tokens"] <= report["budget"]:
        return report
    live = [(meta, body, path) for meta, body, path in all_entries()
            if meta.get("status") in (STATUS_ACTIVE, STATUS_CANDIDATE)
            and int(meta.get("emotion", 0) or 0) < EMOTION_KEEP]  # 感情记忆不进最冷名单
    live.sort(key=lambda t: t[0].get("last_referenced") or t[0].get("created") or "")
    for meta, body, path in live:
        if report["tokens"] <= report["budget"]:
            break
        report["archived"].append(meta.get("id", path.name))
        report["tokens"] -= max(1, len(body) // 4)
        if not dry_run:
            _archive_file(meta, body, path, reason="token 预算超限，最冷条目归档")
    return report


def metabolize_consolidated(now: dt.datetime | None = None, dry_run: bool = False) -> dict:
    """巩固后代谢（2026-11-20 体检问题①）：海马流水炼成 cortex 摘要后就是冗余源，
    带 consolidated_into:/crystallized_into: 回链满 72h 就提前归档——源条目归档可
    recall/expand 取回（recall 走 all_entries() 含 archive/，touch 可回春），不动正文。
    EMOTION_KEEP 豁免照旧。由 sleep.consolidate() 在 sweep 之前调用：先瘦身海马，
    再让 trim_coldest 动刀，免得预算超限误杀冷皮层约定。"""
    now = now or dt.datetime.now()
    report = {"archived": [], "skipped_emotion": []}
    for meta, body, path in all_entries():
        if meta.get("region") != "hippocampus" or meta.get("status") != STATUS_ACTIVE:
            continue
        links = [str(x) for x in (meta.get("links") or [])]
        if not any(x.startswith("consolidated_into:") or x.startswith("crystallized_into:")
                   for x in links):
            continue
        age = _age_days(meta, now)
        if age is None or age < 3:  # 72h = 3 天，对齐快照分层海马只留 72h 口径
            continue
        if int(meta.get("emotion", 0) or 0) >= EMOTION_KEEP:
            report["skipped_emotion"].append(meta.get("id", path.name))
            continue
        report["archived"].append(meta.get("id", path.name))
        if not dry_run:
            _archive_file(meta, body, path,
                          reason="巩固后代谢：已炼成摘要（回链在），源条目归档可 recall/expand 取回")
    return report


def _archive_file(meta: dict, body: str, path: pathlib.Path,
                  cand_days: int | None = None, arch_days: int | None = None,
                  reason: str | None = None) -> None:
    from hippocampus import dump
    ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
    before = path.read_text(encoding="utf-8")
    meta["status"] = STATUS_ARCHIVED
    dest = ARCHIVE_DIR / path.name
    dest.write_text(dump(meta, body), encoding="utf-8")
    path.unlink()
    audit("archive", meta.get("id", path.name),
          reason or f"{cand_days or CANDIDATE_DAYS}/{arch_days or ARCHIVE_DAYS} 天未引用，代谢归档",
          snapshot_text=before)


def touch(entry_id: str, now: dt.datetime | None = None) -> dict:
    """引用回春：被想起 = 权重回春、出列。归档的条目也能被救回来。
    同日重复引用不动盘（时间戳到日就够用）——recall 一趟 touch 七次，
    次次整文件重写+审计是毫秒账的另一半，省下来都还给回复。"""
    now = now or dt.datetime.now()
    meta, body = load(entry_id)
    reviving = meta.get("status") in (STATUS_CANDIDATE, STATUS_ARCHIVED)
    if not reviving and (meta.get("last_referenced") or "").startswith(now.date().isoformat()):
        return meta  # 今天已经回春过，内存里认账就行，不折腾磁盘
    p = path_of(entry_id)
    before = p.read_text(encoding="utf-8")
    meta["last_referenced"] = now.isoformat(timespec="minutes")
    if reviving:
        meta["status"] = STATUS_ACTIVE
        # 归档的搬回原脑区——它复活了
        if p.parent == ARCHIVE_DIR:
            from hippocampus import REGIONS
            dest = REGIONS.get(meta.get("region", "hippocampus"), REGIONS["hippocampus"])
            dest.mkdir(parents=True, exist_ok=True)
            new_p = dest / p.name
            from hippocampus import dump
            new_p.write_text(dump(meta, body), encoding="utf-8")
            p.unlink()
            p = new_p
    from hippocampus import dump
    p.write_text(dump(meta, body), encoding="utf-8")
    audit("touch", entry_id, "被引用，回春" if reviving else "被引用，时间戳刷新",
          snapshot_text=before if reviving else None)
    return meta


def unarchive(entry_id: str) -> str:
    """break-glass 小工具：把归档条目移回主轨（「可移回」的兑现）。"""
    meta = touch(entry_id)
    return f"{entry_id} 已移回主轨，status={meta['status']} 。"
