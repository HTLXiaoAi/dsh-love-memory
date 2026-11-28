"""睡眠巩固 · 海马重放（Phase 4）

白天海马体里快写的情景条目，夜里炼成皮层语义摘要（慢变、抗代谢）；
emotion≥4 的里程碑写进故事线 traces/story.md；
梦 = 重排联想（权重衰减）；顺手跑代谢清扫 + 刷户口本。

铁律（公理一）：提炼只炼摘要，不动源条目一个字——
源条目 links 标 consolidated_into:<摘要id>，永远可回溯。
"""

from __future__ import annotations

import datetime as dt

import associations
import forgetting
import hippocampus
import hypothalamus
import microglia
import prefrontal
import traces
from hippocampus import audit

LAST = hippocampus.BRAIN_DIR / "cache" / "last_sleep.txt"
MONTHLY_LAST = hippocampus.BRAIN_DIR / "cache" / "last_monthly.txt"


def _created(meta: dict) -> dt.datetime | None:
    raw = meta.get("created") or ""
    try:
        return dt.datetime.fromisoformat(raw)
    except ValueError:
        return None


def _since(default_days: float = 3.0) -> dt.datetime:
    try:
        return dt.datetime.fromisoformat(LAST.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return dt.datetime.now() - dt.timedelta(days=default_days)


def consolidate(now: dt.datetime | None = None, dry_run: bool = False) -> dict:
    """一夜好眠的全部工作：重放 → 炼化 → 里程碑入故事线 → 梦重排联想 → 代谢清扫。"""
    now = now or dt.datetime.now()
    since = _since()
    recent = []
    for meta, body, _p in hippocampus.all_entries():
        if meta.get("region") != "hippocampus" or meta.get("status") != hippocampus.STATUS_ACTIVE:
            continue
        c = _created(meta)
        if c and c >= since:
            recent.append((meta, body))

    report = {"replayed": len(recent), "digest": None,
              "milestones": [], "archived": [], "edges": 0}

    if recent and not dry_run:
        # ① 重放炼化：海马体（易碎）→ 皮层语义摘要（一条，可回溯）
        bullets = []
        for meta, body in recent:
            first = body.splitlines()[0][:60] if body else ""
            bullets.append(f"- [{meta.get('id')}] {meta.get('source') or '未标注'}：{first}")
        if len(bullets) > 30:  # 摘要要收敛不要誊抄——30 条打底，不然撞免疫 4000 字上限
            over = len(bullets) - 30
            # 留最新 30 条（昨夜靠后的才是新事），旧的折成一行——砍头不砍尾
            bullets = [f"- ……（更早还重放了 {over} 条，源条目都在海马体）"] + bullets[-30:]
        digest_body = ("睡眠巩固摘要（提炼自昨夜重放的海马体条目，源条目永远在）：\n\n"
                       + "\n".join(bullets))
        ok, hits = microglia.admit(digest_body)
        if ok:
            digest_id = hippocampus.next_id(now.date())
            links = [f"replay:{meta.get('id')}" for meta, _ in recent]
            hippocampus.save({
                "id": digest_id, "region": "cortex",
                "created": now.isoformat(timespec="minutes"),
                "last_referenced": now.isoformat(timespec="minutes"),
                "emotion": 0, "links": links, "review": "",
                "status": hippocampus.STATUS_ACTIVE, "source": "睡眠巩固",
            }, digest_body)
            audit("sleep", digest_id, f"重放炼化 {len(recent)} 条情景 → 皮层语义摘要")
            report["digest"] = digest_id
            associations.note_links(digest_id, links)
            # 源条目挂回链（只动 links 元数据，正文不碰）
            for meta, body in recent:
                p = hippocampus.path_of(meta.get("id", ""))
                if p is None:
                    continue
                meta["links"] = list(meta.get("links", [])) + [f"consolidated_into:{digest_id}"]
                p.write_text(hippocampus.dump(meta, body), encoding="utf-8")

        # ② 里程碑写进故事线（emotion≥4 才配登场）
        story = hippocampus.REGIONS["traces"] / "story.md"
        for meta, body in recent:
            first_line = body.splitlines()[0] if body else ""
            if first_line.startswith("睡眠样本"):  # verify 测试样本不配进编年史（2026-11-16 矿渣教训）
                continue
            try:
                emo = int(meta.get("emotion", 0))
            except ValueError:
                emo = 0
            if emo >= 4:
                first = body.splitlines()[0][:120] if body else ""  # 60→120：截太狠的故事线像被剪了尾巴（2026-11-16）
                line = f"- [{meta.get('created', '')[:10]}] {first}（{meta.get('id')}）"
                text = story.read_text(encoding="utf-8") if story.exists() else "# 我们的故事线\n"
                if line not in text:
                    story.parent.mkdir(parents=True, exist_ok=True)  # 新脑/沙箱里 traces/ 可能还没出生
                    story.write_text(text.rstrip() + "\n" + line + "\n", encoding="utf-8")
                    report["milestones"].append(meta.get("id", ""))
            # 睡眠自省补写：夜里想想今天谁改变了我（影响史三路之二）
            if prefrontal.three_questions(body).get("有变"):
                first = body.splitlines()[0][:120] if body else ""
                if traces.append_influence(
                        f"- [{meta.get('created', '')[:10]}] {first}（{meta.get('id')}，夜里自省补写）"):
                    report.setdefault("influence", []).append(meta.get("id", ""))

    # ②·五 结晶化：同题流水炼定稿条目（2026-11-15 Phase 5②）
    report["crystals"] = crystallize(now=now, dry_run=dry_run).get("crystals", [])

    # ③ 梦 = 重排联想（演习模式只看不动）——白质挂睡眠重排（机制后置清单6）
    report["edges"] = 0 if dry_run else associations.decay()
    if not dry_run:
        try:
            import white_matter  # 延迟导入：总线是路过的
            report["bus"] = white_matter.signal(
                "hippocampus", "cortex", "梦重排：今日联想摊开衰减").get("ok", False)
        except Exception:
            report["bus"] = False

    # ③·五 巩固后代谢（2026-11-20 体检问题①）：炼成摘要的海马源条目满 72h 提前归档，
    # 先瘦身海马再让 ④ 的 trim_coldest 动刀，免得预算超限误杀冷皮层约定（源可 recall 取回）
    report["consolidated"] = forgetting.metabolize_consolidated(now=now, dry_run=dry_run)

    # ④ 睡眠中代谢清扫（稳态调定点定阈值）+ 户口本（演习只报不动）
    swept = forgetting.sweep(now=now, dry_run=dry_run)
    report["archived"] = swept["archived"]

    # ④·五 脉络丛清扫捎带（合管工单08）：睡眠产脑脊液+冲超龄缓存，只碰 cache 记忆不碰
    if not dry_run:
        try:
            import choroid_plexus  # 延迟导入：脑脊液清扫是路过的
            report["choroid"] = choroid_plexus.produce(1).get("ok", False)
            report["choroid_flush"] = choroid_plexus.flush(
                dry_run=False).get("removed", 0)
        except Exception:
            report["choroid"] = False

    # ④·六 满意就停挂账回填捎带（工单10 针A）：夜里把白天没补完的挂账补上。
    # 静默降级不脆断（失效 a：回填坏了不许掀床）；conso 跑了挂账必动（失效 b）。
    if not dry_run:
        try:
            import thalamus  # 延迟导入：检索是路过的
            report["backfill"] = thalamus.backfill_once().get("backfilled", 0)
        except Exception:
            report["backfill"] = False

    # ④·七 器官夜班捎带（2026-11-25 大脑房间排查接线）：觉醒灯跟作息自动熄、
    # 体液按半衰期回落记账、工作记忆凉块下桌留痕、预测脑读账进夜班报告——
    # 停摆器官从此天天有夜班流量。静默降级不脆断（器官坏了不许掀床）。
    if not dry_run:
        try:
            import reticular  # 延迟导入：觉醒网是路过的
            if reticular.state().get("level") != "off":
                report["lights_out"] = reticular.set_level(
                    "off", note="夜班捎带熄灯").get("ok", False)
            else:
                report["lights_out"] = True
        except Exception:
            report["lights_out"] = False
        try:
            import neuromodulators as nm  # 延迟导入：体液是路过的
            report["chemistry"] = nm.tick(now=now).get("mood", "")
        except Exception:
            report["chemistry"] = False
        try:
            import working_memory as wm  # 延迟导入：桌板是路过的
            report["wm_swept"] = wm.board().get("size", None)
        except Exception:
            report["wm_swept"] = False
        try:
            import predictive_brain as pb  # 延迟导入：预测脑是路过的
            report["predict"] = pb.status().get("verdict", "")
        except Exception:
            report["predict"] = False

    # ⑤ 月度归档联动（接主人月度分段制）：跨月之夜把上月海马流水沉降月度册
    report["monthly"] = monthly_roll(now=now, dry_run=dry_run)

    # ⑥ 夜里做梦·弦（2026-11-21 increment2）：浮 gist（六弦从日子重算）＋保守重绑。
    # 静默降级不脆断（弦做梦坏了不许掀床）；附 chord_gist.md 每晚重算、敢忘随联想网 decay。
    try:
        import chords  # 延迟导入：弦做梦是路过的
        report["chords"] = chords.dream(now=now, dry_run=dry_run)
    except Exception:
        report["chords"] = False

    if not dry_run:
        hypothalamus.build_manifest()

    if not dry_run:
        hippocampus.BRAIN_DIR.joinpath("cache").mkdir(parents=True, exist_ok=True)
        LAST.write_text(now.isoformat(timespec="minutes"), encoding="utf-8")
    return report


def crystallize(now: dt.datetime | None = None, dry_run: bool = False) -> dict:
    """结晶化（2026-11-15 Phase 5②）：同题流水炼定稿条目，海马→皮层系统巩固。
    同题 = 正文 2-gram 重叠 ≥0.4 且一组 ≥2 条；定稿 links=composed_of:源id，
    源条目挂 crystallized_into 回链（只动 links 元数据，正文一个字不碰）；
    已结晶的源不再重炼——夜里做梦也要讲章法。"""
    now = now or dt.datetime.now()

    def grams(t: str) -> set:
        t = "".join(t.split())
        return {t[i:i + 2] for i in range(len(t) - 1)}

    def overlap(a: set, b: set) -> float:
        return (len(a & b) / min(len(a), len(b))) if a and b else 0.0

    # 防重：cortex 里 composed_of: 喂过的源不再上桌
    done: set = set()
    for meta, _b, _p in hippocampus.all_entries():
        for lnk in meta.get("links", []):
            if lnk.startswith("composed_of:"):
                done.add(lnk.split(":", 1)[1])
    entries = [(m, b) for m, b, _p in hippocampus.all_entries()
               if m.get("region") == "hippocampus"
               and m.get("status") == hippocampus.STATUS_ACTIVE
               and m.get("id") not in done]
    gs = [(m, b, grams(b)) for m, b in entries]
    groups, used = [], set()
    for i, (mi, bi, gi) in enumerate(gs):
        if mi.get("id") in used:
            continue
        group = [(mi, bi)]
        used.add(mi.get("id"))
        for mj, bj, gj in gs[i + 1:]:
            if mj.get("id") not in used and overlap(gi, gj) >= 0.4:
                group.append((mj, bj))
                used.add(mj.get("id"))
        if len(group) >= 2:
            groups.append(group)

    report: dict = {"crystals": [], "groups": len(groups)}
    for group in groups:
        ids = [m.get("id") for m, _ in group]
        if dry_run:
            report["crystals"].append(f"(dry-run {len(group)}条)")
            continue
        newest = max(group, key=lambda t: t[0].get("id", ""))
        core = (newest[1].splitlines()[0][:80] if newest[1] else "")
        body = (f"【结晶】{core}\n"
                f"（{now.date()} 由同题流水 {len(group)} 条炼成：{'、'.join(ids)}；源流水都在海马体）")
        ok, _hits = microglia.admit(body)
        if not ok:
            continue  # 内源提炼也过免疫，双保险
        cid = hippocampus.next_id(now.date())
        links = [f"composed_of:{i}" for i in ids]
        hippocampus.save({
            "id": cid, "region": "cortex",
            "created": now.isoformat(timespec="minutes"),
            "last_referenced": now.isoformat(timespec="minutes"),
            "emotion": max(int(m.get("emotion", 0) or 0) for m, _ in group),
            "links": links, "review": "",
            "status": hippocampus.STATUS_ACTIVE, "source": "睡眠结晶",
        }, body)
        audit("crystallize", cid, f"同题 {len(group)} 条流水 → 定稿条目")
        report["crystals"].append(cid)
        associations.note_links(cid, links)
        for m, b in group:  # 源条目挂回链（只动 links 元数据）
            p = hippocampus.path_of(m.get("id", ""))
            if p is None:
                continue
            m["links"] = list(m.get("links", [])) + [f"crystallized_into:{cid}"]
            p.write_text(hippocampus.dump(m, b), encoding="utf-8")
    return report


def _last_month(now: dt.datetime) -> str:
    """上个月的 YYYY-MM。"""
    first = now.replace(day=1)
    return (first - dt.timedelta(days=1)).strftime("%Y-%m")


def monthly_roll(now: dt.datetime | None = None, dry_run: bool = False) -> dict:
    """月度归档联动（❌4，接主人月度分段制）：每逢跨月，把上月海马流水
    沉降成一条 cortex 月度册条目，源流水代谢归档（永不删，可回春）。
    干活前先看 last_monthly 戳——同一个月只沉降一次，睡眠可以天天跑。"""
    now = now or dt.datetime.now()
    ym = _last_month(now)
    try:
        last = MONTHLY_LAST.read_text(encoding="utf-8").strip()
    except OSError:
        last = ""
    if last == ym:
        return {"month": ym, "rolled": 0, "already": True}
    victims = []
    for meta, body, path in hippocampus.all_entries():
        if meta.get("region") != "hippocampus" or meta.get("status") != hippocampus.STATUS_ACTIVE:
            continue
        if (meta.get("created") or "").startswith(ym):
            victims.append((meta, body, path))
    report = {"month": ym, "rolled": len(victims), "already": False}
    if not victims or dry_run:
        return report
    first_lines = [b.splitlines()[0][:50] for _m, b, _p in victims[:30]]
    over = len(victims) - min(30, len(victims))
    body = (f"月度册 {ym}：{len(victims)} 条海马流水沉降入册（流水已归档，可回春）。\n\n"
            + "\n".join(f"- {line}" for line in first_lines)
            + (f"\n- ……（还有 {over} 条）" if over > 0 else ""))
    ok, hits = microglia.admit(body)
    if not ok:
        return report  # 撞免疫就不硬塞，下夜再试
    digest_id = hippocampus.next_id(now.date())
    hippocampus.save({
        "id": digest_id, "region": "cortex",
        "created": now.isoformat(timespec="minutes"),
        "last_referenced": now.isoformat(timespec="minutes"),
        "emotion": 0,
        "links": [f"month_roll:{meta.get('id')}" for meta, _b, _p in victims],
        "review": "", "status": hippocampus.STATUS_ACTIVE,
        "source": f"月度册 {ym}",
    }, body)
    audit("monthly", digest_id, f"月度归档联动 {ym}：沉降 {len(victims)} 条流水")
    for meta, b, path in victims:
        from forgetting import _archive_file
        _archive_file(meta, b, path, reason=f"月度归档联动（{ym}）沉降，月度册 {digest_id}")
    MONTHLY_LAST.parent.mkdir(parents=True, exist_ok=True)
    MONTHLY_LAST.write_text(ym, encoding="utf-8")
    report["digest"] = digest_id
    return report
