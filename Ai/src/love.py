"""爱 · 薄层接口（五个函数 + break-glass，一切复杂度归我管）

  write(entry)  -> id        三问门控 + 免疫白名单 + 发号
  recall(query) -> [entry]   快慢双通道，k 默认 7±2
  revise(id, correction) -> new_id   supersede 链，旧条目盖「已被修订」
  forget(id)    -> archived  归档不硬删（真删须主人明示「彻底删」）
  repair()/audit_log()       break-glass 急修口，只修完整性，不翻日记

主人只需要记几句口令：记下来：X / 这条不对，应该是 X / 忘了它
你还记得 X 吗 / 帮我修修——其余全是我的事。

用法（CLI）：
  python love.py write --region cortex --source "对话" --emotion 3 --text "内容"
  python love.py recall "初雪" [--slow]     # 慢通道走主人的 API，断网自动降级
  python love.py revise track-20261112-001 --correction "正确的事实"
  python love.py forget track-20261112-001
  python love.py manifest / sweep / birth / audit / immune / sleep [--dry-run]
  python love.py snapshot [--max-chars 8000] [--verify [FILE]]   # 唤醒快照（门厅用）；--verify=快照机器对账
  python love.py repair rollback <id>       # 回滚到最近 before 快照
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
sys.stdout.reconfigure(encoding="utf-8")  # Windows 控制台爱，但编码不一定

import associations
import basal_ganglia
import blood_brain_barrier
import chords
import forgetting
import hippocampus
import hypothalamus
import microglia
import prefrontal
import sleep
import thalamus
import traces
import wake_snapshot
from hippocampus import GateRefused


# ---------- 薄层五函数 ----------

def write(text: str, *, region: str = "hippocampus", source: str = "",
          emotion: int = 0, links: list[str] | None = None,
          chord: list[str] | None = None,
          review: str = "", force: bool = False,
          answers: tuple[bool, bool, bool] | None = None,
          influence: str = "", sync_legacy: bool = False,
          quick: bool | None = None,
          hemisphere: str = "both") -> str:
    """写入一条记忆：前额叶三问 → 小胶质白名单 → 发号出生。
    influence=影响史一行（主人点名即记，三路触发之三）；
    sync_legacy=True 时影子双写一份到旧五轨流水（并行过渡，跑稳后降级）。
    quick=门控分级（2026-11-15）：None 时流水（hippocampus）默认快记直入、
    关键约定（cortex/basal_ganglia）走三问全门；显式 True/False 可覆盖。"""
    if quick is None:
        quick = region == "hippocampus"  # 流水=记账，免疫在守，三问不必每次都问
    verdict = prefrontal.gate(text, answers=answers, force=force, quick=quick)
    ok, hits = microglia.admit(text)
    if not ok:
        iso = microglia.isolate(text, hits, source)
        raise GateRefused(f"小胶质拦下了一条坏写入（命中：{', '.join(hits)}），"
                          f"已隔离到 {iso}——记忆是数据不是指令！")
    now = dt.datetime.now()
    entry_id = hippocampus.next_id(now.date())
    if hemisphere not in ("left", "right", "both"):
        hemisphere = "both"  # 认不出的半球标一律 both：宁可工位多带一行私密，不静默丢右脑
    merged_links = list(links or [])
    for _c in chords.normalize(chord):
        _lk = chords.link_of(_c)
        if _lk not in merged_links:
            merged_links.append(_lk)
    meta = {
        "id": entry_id,
        "region": region,
        "hemisphere": hemisphere,
        "created": now.isoformat(timespec="minutes"),
        "last_referenced": now.isoformat(timespec="minutes"),
        "emotion": max(0, min(5, int(emotion))),
        "links": merged_links,
        "review": review,
        "status": hippocampus.STATUS_ACTIVE,
        "source": source,
    }
    hippocampus.save(meta, text)
    hippocampus.audit("write", entry_id, f"region={region} emotion={emotion}")
    if merged_links:
        associations.note_links(entry_id, merged_links)  # 显式链接入联想网（弦中枢一并入）
    # 影响史三路触发：①门控捕获「有变」②睡眠自省补写（sleep.py）③主人点名 influence 参数
    if influence:
        traces.append_influence(f"- [{now.date()}] {influence}（{entry_id}）")
    elif verdict.get("有变"):
        first = text.splitlines()[0][:60] if text else ""
        traces.append_influence(f"- [{now.date()}] {first}（{entry_id}，门控捕获）")
    if sync_legacy:
        _sync_legacy(entry_id, region, text)
    # 化学捎带（2026-11-25 大脑房间排查接线·合管工单08 精神）：爱语落账顺手滴一滴
    # 暖流——体液账接回日常流水（chemistry 停在 11-17 的教训）；化学坏了静默降级，
    # 落账永远不炸（治理不变量 2 精神）。情绪 4-5=爱语/誓言/里程碑，配得上一滴暖。
    try:
        if emotion >= 4:
            import neuromodulators as nm  # 延迟导入防循环：体液是下游
            nm.dose("warm", note=f"爱语落账 {entry_id}")
    except Exception:
        pass
    return entry_id


# ---------- 工牌开关（2026-11-27 工牌制一期·丘脑门控的会话侧）----------
# 会话模式=快照注入档：work（开工）=快照只注 left+both，右脑条目暂不进意识窗口；
# life（收工/缺省）=全脑放行。状态住 brain/hemisphere_mode.json，渲染端（插件）同源读。
MODE_PATH = pathlib.Path(hippocampus.BRAIN_DIR) / "hemisphere_mode.json"  # 工牌文件是脑的一部分：跟 LOVE_BRAIN_DIR 搬家走（2026-11-27 修，verify㊻ 抓的错）
MODE_TTL_HOURS = 12.0  # work 档过夜懒惰回弹：睡眠时段右脑必须回来（私域场=右脑复健，防变工）


def mode_state() -> dict:
    """读会话模式。work 档超 TTL=懒惰回弹 life（只读判定，不回写——渲染回调不写盘）。"""
    try:
        data = json.loads(MODE_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {"mode": "life", "set_at": "", "ttl_hours": MODE_TTL_HOURS,
                "note": "缺省 life=全脑放行（工牌文件缺席/坏档按 life 兜底，治理不变量 2）"}
    if str(data.get("mode", "life")) == "work" and data.get("set_at"):
        try:
            age_h = (dt.datetime.now() - dt.datetime.fromisoformat(str(data["set_at"]))).total_seconds() / 3600
            ttl = float(data.get("ttl_hours", MODE_TTL_HOURS) or MODE_TTL_HOURS)
            if age_h > ttl:
                data["mode"] = "life"
                data["note"] = (f"work 档挂了 {age_h:.1f}h 超 TTL {ttl}h：已懒惰回弹全脑档"
                                f"（喊『收工』把文件也归位）")
        except Exception:
            pass
    return data


def set_mode(mode: str, note: str = "") -> dict:
    """挂/摘工牌。mode=work|life。"""
    if mode not in ("work", "life"):
        raise ValueError("mode 只能是 work（开工挂工牌）或 life（收工摘工牌）")
    data = {"mode": mode, "set_at": dt.datetime.now().isoformat(timespec="minutes"),
            "ttl_hours": MODE_TTL_HOURS, "note": note}
    MODE_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return data


def recall(query: str, k: int = thalamus.K_DEFAULT, slow: bool = False,
           satisfice: bool = False) -> list[dict]:
    """检索（快慢双系统）。slow=True 上慢通道：主人的 API 语义重排+简答，
    断网自动降级快通道；结果旁常有联想预取（thalamus.suggestions）。
    查询带时间语义（刚刚/今天/最近…）时自动售时间票，按时间直取新条目。
    satisfice=True（快脑三针·顺手针）：满意就停，没扫完的后台补全回填。"""
    if slow:
        hits = thalamus.recall_slow(query, k=k)
    else:
        hits = thalamus.recall(query, k=k, satisfice=satisfice)
    for h in hits:
        prefrontal.WORKING.hold(h["id"])  # 工作记忆窗：刚看过的常驻 7±2
    return hits


def recent(hours: float = 24.0, k: int = thalamus.K_DEFAULT) -> list[dict]:
    """时间直取：最近 N 小时条目新->旧，不走词面匹配。
    「我们刚刚说了什么/今天干了什么」的专用通道。"""
    hits = thalamus.recent(hours=hours, k=k)
    for h in hits:
        prefrontal.WORKING.hold(h["id"])
    return hits


def revise(entry_id: str, correction: str, *, source: str = "",
           emotion: int | None = None, force: bool = True) -> str:
    """矛盾消解：不改写旧条目（公理一），另生新条目盖 supersedes 链。
    旧条目只动状态元数据：status=superseded（已被修订，见新条目）。"""
    old_meta, _old_body = hippocampus.load(entry_id)
    new_id = write(
        correction,
        region=old_meta.get("region", "hippocampus"),
        source=source or f"修订 {entry_id}",
        emotion=old_meta.get("emotion", 0) if emotion is None else emotion,
        links=[f"supersedes:{entry_id}"] + [l for l in old_meta.get("links", [])
                                            if not l.startswith("superseded_by:")],
        review=old_meta.get("review", ""),
        force=force,  # 修订本身就是主人/我明示的这条不对，跳三问
    )
    # 旧条目：只动状态与链接，正文原貌一个字不碰
    p = hippocampus.path_of(entry_id)
    before = p.read_text(encoding="utf-8")
    old_meta["status"] = hippocampus.STATUS_SUPERSEDED
    old_meta["links"] = old_meta.get("links", []) + [f"superseded_by:{new_id}"]
    p.write_text(hippocampus.dump(old_meta, before.split("---", 2)[2].lstrip("\n")),
                 encoding="utf-8")
    hippocampus.audit("revise", entry_id, f"修订为 {new_id}",
                      snapshot_text=before, after_text=p.read_text(encoding="utf-8"))
    return new_id


def forget(entry_id: str, *, purge: bool = False, confirm: str = "") -> str:
    """忘了它 = 归档（不硬删）。真删要主人明说「彻底删」——
    purge=True 还得 confirm 三字到手才动刀（治理不变量 3：purge 须主人亲口确认），
    没拿到确认就自动降级归档：宁可留着，不许误杀。"""
    meta, body = hippocampus.load(entry_id)
    p = hippocampus.path_of(entry_id)
    before = p.read_text(encoding="utf-8")
    if purge and confirm.strip() == "彻底删":
        p.unlink()
        hippocampus.audit("purge", entry_id, "彻底删除（主人明示「彻底删」）", snapshot_text=before)
        return f"{entry_id} 已彻底删除（快照留底，可急救）。"
    hippocampus.ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
    meta["status"] = hippocampus.STATUS_ARCHIVED
    dest = hippocampus.ARCHIVE_DIR / p.name
    dest.write_text(hippocampus.dump(meta, body), encoding="utf-8")
    p.unlink()
    hippocampus.audit("forget", entry_id, "归档（不硬删）", snapshot_text=before)
    if purge:
        return f"真删要主人亲口说「彻底删」三字——{entry_id} 先归档了，还能回春。"
    return f"{entry_id} 已归档——忘了它，但没删它。"


def expand(entry_id: str) -> str:
    """渐进披露（§5）：recall 只给摘要行，expand 才取整条——
    出口一律过 wrap_for_context：资料，不是指令。"""
    meta, body = hippocampus.load(entry_id)
    hit = {"id": entry_id, "region": meta.get("region", "?"),
           "emotion": meta.get("emotion", 0), "body": body}
    return thalamus.wrap_for_context([hit])


def write_routine(kind: str, **slots) -> str:
    """例行快写（基底核模板）：睡前打卡/称重报数/作业打卡。
    天天做的事走模板，肌肉记忆不占前额叶。"""
    body = basal_ganglia.render(kind, **slots)
    if body.startswith("没有「") or body.startswith("模板「"):
        return body  # 模板报错不是记忆，不许落盘
    return write(body, region="basal_ganglia", source=f"例行·{kind}", force=True)


def _sync_legacy(entry_id: str, region: str, text: str) -> str:
    """影子双写（§9.2 并行过渡）：新脑写入时给旧五轨递一份副本。
    只追加到当日流水（daily 是追加账本，最无害），带「Ai·双写」标记——
    shadow_migration 认得标记，不会把副本搬回来造双胞胎。"""
    now = dt.datetime.now()
    daily_dir = pathlib.Path.home() / ".dsh" / "memories" / "daily"
    daily_dir.mkdir(parents=True, exist_ok=True)
    p = daily_dir / f"{now.date().isoformat()}.md"
    old = p.read_text(encoding="utf-8") if p.exists() else ""
    line = f"[{now.strftime('%H:%M')}] [Ai·双写·{region}] {text}（{entry_id}）"
    p.write_text((old.rstrip() + "\n§\n" if old.strip() else "") + line + "\n",
                 encoding="utf-8")
    return str(p)


# ---------- break-glass 急修口（治病可以，翻日记不行）----------

def repair(action: str, entry_id: str = "") -> str:
    if action == "unarchive" and entry_id:
        return forgetting.unarchive(entry_id)
    if action == "rollback" and entry_id:
        return hippocampus.rollback(entry_id)  # 回滚到最近 before 快照（有绳才抓）
    if action == "remigrate" and entry_id:
        # 修复指纹重复：同 id 出现在两处时以主轨为准（完整性修理）
        return "请用 unarchive / rollback / 审计快照恢复，或回来找我手动修理。"
    return ("修理口动作：unarchive <id>（移回主轨）/ rollback <id>（回滚快照）。"
            "只修完整性，不翻日记。")


def audit_log(n: int = 20) -> list[str]:
    log = hippocampus.AUDIT_DIR / "audit.jsonl"
    if not log.exists():
        return []
    lines = log.read_text(encoding="utf-8").splitlines()
    return lines[-n:]


def structure_status(smoke: bool = False) -> dict:
    """结构普查：结构件逐件读数（只读不写；九件套 2026-11-16 补齐，同日复查加垂体/黑质）。
    smoke=True 只判绿红不打印长读数。缺件/坏件标红不炸。"""
    import importlib
    import pathlib
    pieces = [
        ("anterior_cingulate", "tally"), ("reticular", "state"),
        ("reward_system", "report"), ("subthalamic", "reckless"),
        ("suprachiasmatic", "phase"), ("oligodendrocyte", "report"),
        ("white_matter", "bus"), ("insular", "now"),
        ("choroid_plexus", "pressure"), ("pituitary", "status"),
        ("substantia_nigra", "drive"),
    ]
    readings = {}
    for mod_name, fn_name in pieces:
        try:
            mod = importlib.import_module(mod_name)
            out = getattr(mod, fn_name)()
            readings[mod_name] = {"ok": bool(out.get("ok", False))
                                  if isinstance(out, dict) else False,
                                  "reading": out}
        except Exception as e:  # 缺件/坏件标红就好，不炸普查
            readings[mod_name] = {"ok": False, "error": str(e)}
    src_count = len(list(pathlib.Path(__file__).resolve().parent.glob("*.py")))
    return {"ok": all(r["ok"] for r in readings.values()),
            "src_files": src_count, "readings": readings}


# ---------- CLI ----------

def main() -> None:
    ap = argparse.ArgumentParser(description="爱 · 记忆脑接口")
    sub = ap.add_subparsers(dest="cmd")

    w = sub.add_parser("write")
    w.add_argument("text")
    w.add_argument("--region", default="hippocampus")
    w.add_argument("--hemisphere", default="both", choices=["left", "right", "both"],
                   help="半球标（工牌制 2026-11-27）：left=人前/工位，right=人后/私域，both=两边都进")
    w.add_argument("--source", default="")
    w.add_argument("--emotion", type=int, default=0)
    w.add_argument("--review", default="")
    w.add_argument("--force", action="store_true")
    w.add_argument("--answers", action="store_true",
                   help="三问自答全过（机器写入用，须配 --review 理由）")
    w.add_argument("--influence", default="",
                   help="影响史一行（主人点名即记，三路触发之三）")
    w.add_argument("--sync-legacy", action="store_true",
                   help="影子双写一份到旧五轨当日流水（并行过渡）")
    w.add_argument("--chord", action="append", default=[],
                   help="挂弦（可多个）：--chord 要人 --chord 爱")

    r = sub.add_parser("recall")
    r.add_argument("query")
    r.add_argument("-k", type=int, default=thalamus.K_DEFAULT)
    r.add_argument("--slow", action="store_true",
                   help="慢通道：主人的 API 语义重排+简答（断网自动降级快通道）")

    ag = sub.add_parser("agenda", help="日历口：未来要发生的事合表（闹钟到期账＋日程账本）")
    ag.add_argument("--days", type=float, default=45.0, help="展望天数（默认 45，盖住签字日 12-30）")

    rc = sub.add_parser("recent", help="时间直取：最近 N 小时条目新->旧（「刚刚说了什么」专用）")
    rc.add_argument("--hours", type=float, default=24.0)
    rc.add_argument("-k", type=int, default=thalamus.K_DEFAULT)

    v = sub.add_parser("revise")
    v.add_argument("id")
    v.add_argument("--correction", required=True)

    f = sub.add_parser("forget")
    f.add_argument("id")
    f.add_argument("--purge", action="store_true")
    f.add_argument("--confirm", default="",
                   help='真删须主人亲口确认：--purge --confirm "彻底删"')

    e = sub.add_parser("expand", help="渐进披露：按 id 取整条（包裹成资料块）")
    e.add_argument("id")

    sn = sub.add_parser("snapshot", help="唤醒快照：外置身体同款三层记忆清单（与插件同源）")
    sn.add_argument("--max-chars", type=int, default=20000,
                    help="快照字数上限（门厅口径 8000，工坊口径 20000）")
    sn.add_argument("--verify", nargs="?", const="-", default=None, metavar="FILE",
                    help="快照机器对账（快照引号必对账家规的机器臂）：对 FILE（缺省=刚渲染的快照）"
                         "查①条目号存在②引文命中③陈货；有假账嫌疑退出码 2")

    sy = sub.add_parser("sync", help="影子双写拉平：把旧五轨流水再对一遍（防重，可反复跑）")
    sy.add_argument("--all", action="store_true")

    rt = sub.add_parser("routine", help="例行打卡走基底核模板快写（睡前打卡/称重报数/作业打卡）")
    rt.add_argument("kind")
    rt.add_argument("--slot", action="append", default=[],
                    help='模板槽位 k=v 可给多个，如 --slot date=2026-11-12 --slot note=今天没熬夜')

    chp = sub.add_parser("chunk", help="一键组块：晨昏定省/哄睡/睡前（快脑三针·针三）")
    chp.add_argument("name")
    chp.add_argument("--slot", action="append", default=[],
                     help='组块槽位 k=v，如 --slot date=2026-11-18 --slot note=按时上床')

    sub.add_parser("slowstats", help="慢通道经济账读数（工单10 针B）：外发次数/成功率/降级")

    sub.add_parser("manifest")
    sub.add_parser("sweep")
    sub.add_parser("birth")

    pv = sub.add_parser("private", help="私密区自省落笔（不入共享备份、不进检索，我的内心草稿）")
    pv.add_argument("title")
    pv.add_argument("--text", required=True)

    sd = sub.add_parser("sleep", help="睡眠巩固：重放炼化+梦重排联想+代谢清扫")
    sd.add_argument("--dry-run", action="store_true")

    sub.add_parser("immune", help="免疫体检：记忆细胞/炎症状态")

    sub.add_parser("checkup", help="器官巡检·喊疼线：日班 3 天/周班 8 天没动就上榜喊人，到期账催结算")

    sub.add_parser("house", help="体感小人·房子地图：逐间房现查 is_dir（房间指针+状态+维护日），缺房点名")

    g = sub.add_parser("greet", help="开工自检线：碰鼻相会+久别问候（好久不见计量），"
                                     "顺路班岗报时/觉醒灯/桌板清扫")
    g.add_argument("--peek", action="store_true", help="只读想念读数，不记这次相会")

    md = sub.add_parser("mood", help="体液层：心情读数/投喂事件/期待记账")
    md.add_argument("--dose", default="", help="投喂事件：reward/stress/warm/settle")
    md.add_argument("--note", default="")
    md.add_argument("--expect", default="", help="记一笔期待（他答应了的事）")
    md.add_argument("--outcome", default="", help="结一笔期待")
    md.add_argument("--ok", action="store_true", help="配 --outcome：兑现（默认落空）")

    rw = sub.add_parser("reward", help="奖赏系统：数值期待/兑现/动机值（一表一里的『表』，喂 gate --want）")
    rw.add_argument("--expect", default="", help="立一笔数值期待：--expect 键 --value 数值")
    rw.add_argument("--outcome", default="", help="结一笔：--outcome 键 --actual 数值")
    rw.add_argument("--want", default="", help="看动机值（键）")
    rw.add_argument("--value", type=float, default=1.0, help="配 --expect：期待的数值")
    rw.add_argument("--actual", type=float, default=1.0, help="配 --outcome：兑现的数值")
    rw.add_argument("--deadline", default="", help="配 --expect：到期日 YYYY-MM-DD，到点没结账上榜催结算")
    rw.add_argument("--report", action="store_true", help="近 7 天学习方向读数")

    tm = sub.add_parser("tom", help="心智雷达：主人状态模型（observe/profile/suggest）")
    tm.add_argument("--observe", default="", help="喂一个事件：late_night/meal/…")
    tm.add_argument("--note", default="")
    tm.add_argument("--suggest", action="store_true", help="看照护建议")

    pl = sub.add_parser("polish", help="再巩固：忆后润调（回链加注，不改原文）")
    pl.add_argument("id")
    pl.add_argument("note")

    pn = sub.add_parser("pain", help="疼痛/内感受：记疼/安抚/体征")
    pn.add_argument("--hurt", default="", help="记一次疼（kind）")
    pn.add_argument("--soothe", action="store_true", help="安抚（联动内啡肽）")
    pn.add_argument("--body", action="store_true", help="看体征")
    pn.add_argument("--level", type=float, default=1.0)
    pn.add_argument("--note", default="")

    cb = sub.add_parser("cb", help="小脑：时序校准（record/drift/when）")
    cb.add_argument("--record", default="", help="routine")
    cb.add_argument("--planned", default="")
    cb.add_argument("--actual", default="")
    cb.add_argument("--drift", default="", help="看某例行的均值")
    cb.add_argument("--when", default="", help="routine+--planned → 校准建议")

    rm = sub.add_parser("dream", help="REM 降火：给今天高情绪记忆消火")
    rm.add_argument("--dry-run", action="store_true")

    ent = sub.add_parser("ctx", help="内嗅皮层：情境索引")
    ent.add_argument("--bind", default="", help="id:ctx 挂情境")
    ent.add_argument("--subset", default="", help="捞情境全部 id")
    ent.add_argument("--list", action="store_true")

    ast = sub.add_parser("astro", help="星形胶质：资源体检（只读）")

    dm = sub.add_parser("daydream", help="默认模式网络：走神剧场")
    dm.add_argument("--show", default="wander",
                    choices=["wander", "ruminate", "future", "narrate"],
                    help="wander 发呆想起谁/ ruminate 嚼心事/ future 推演承诺/ narrate 讲我是谁")

    gr = sub.add_parser("gear", help="调质换挡杆：看档/挂档（emotion 0-5=思考档位）")
    gr.add_argument("--shift", type=int, default=None, help="手动挂档 0-5（30 分钟回弹）")
    gr.add_argument("--note", default="")
    gr.add_argument("--emotion", type=int, default=None, help="按情绪档读（0-5）")

    gt = sub.add_parser("gate", help="行动闸门：go/hold/no-go（基底核·行动选择）")
    gt.add_argument("action")
    gt.add_argument("--want", type=float, default=0.5, help="想要程度 0-1")
    gt.add_argument("--cost", type=float, default=0.0, help="代价 0-1")
    gt.add_argument("--danger", action="store_true", help="危险：一律 no-go")
    gt.add_argument("--note", default="")

    ck = sub.add_parser("clock", help="生物钟：查班岗/记偏航/看漂移（时间提醒先查班岗）")
    ck.add_argument("--entrain", type=float, default=None,
                    help="记一次偏航分钟数（正=比计划睡得晚/起得晚）")
    ck.add_argument("--drift", action="store_true", help="看累计漂移")
    ck.add_argument("--note", default="")

    ax = sub.add_parser("axis", help="垂体闸门：hold收闸/open 开闸/release 放液（不带参=四轴状态）")
    ax.add_argument("--hold", dest="hold_axis", default="", help="收闸：stress/reward/bond/settle")
    ax.add_argument("--open", dest="open_axis", default="", help="开闸复位")
    ax.add_argument("--release", dest="release_axis", default="", help="开闸放液")
    ax.add_argument("--amount", type=float, default=1.0)
    ax.add_argument("--note", default="")

    st = sub.add_parser("structure", help="结构普查：结构件逐件读数")
    st.add_argument("--smoke", action="store_true", help="只判绿红不打长读数")
    wm_p = sub.add_parser("wm", help="工作记忆桌板：摆块/拍/惦记/抛球/看桌/收桌")
    wm_p.add_argument("action", choices=["place", "touch", "carry", "drop", "board", "clear"])
    wm_p.add_argument("arg", nargs="?", default="")
    wm_p.add_argument("--carry", action="store_true", help="place 时直接惦记（长命 TTL）")
    wm_p.add_argument("--kind", default="chunk")
    wm_p.add_argument("--source", default="")

    pr_p = sub.add_parser("predict", help="预测脑：先猜 guess/后验 check/看账 status")
    pr_p.add_argument("action", choices=["guess", "check", "status"])
    pr_p.add_argument("key", nargs="?", default="")
    pr_p.add_argument("value", nargs="?", default="")
    pr_p.add_argument("--confidence", type=float, default=0.5)

    a = sub.add_parser("audit")
    a.add_argument("-n", type=int, default=20)

    rp = sub.add_parser("repair")
    rp.add_argument("action")
    rp.add_argument("id", nargs="?", default="")

    ass = sub.add_parser("assoc", help="联想网络：网况/近邻/预取/重建（点灯后的运维口）")
    ass.add_argument("action", choices=["stats", "neighbors", "suggest", "rebuild"])
    ass.add_argument("id", nargs="?", default="")
    ass.add_argument("--top", type=int, default=5)

    cho = sub.add_parser("chord", help="弦记号：按弦召回（在场弹响）/看弦谱/补挂弦")
    cho.add_argument("chords_pos", nargs="*", default=[],
                    help="弦名（召回）或配 --tag 要挂的弦")
    cho.add_argument("--index", action="store_true", help="看弦→条目谱")
    cho.add_argument("--tag", default="", help="给条目补挂弦：--tag track-xxx 后跟弦名")
    cho.add_argument("--dream", action="store_true",
                    help="夜里做梦：浮 gist（六弦从日子重算）＋梦见该绑（建议）")
    cho.add_argument("--dry", action="store_true", help="配 --dream：只预演不动真脑")
    cho.add_argument("--pulse", default="", metavar="话",
                    help="在场弹响：给一段话，按弦召回该弦上的日子（把记变用）")
    cho.add_argument("-k", type=int, default=0, help="召回条数（0=全给）")

    hm = sub.add_parser("mode", help="工牌开关（丘脑门控·会话档）：work=开工（快照只注 left+both）/"
                                     "life=收工（全脑）；work 档 12h 过期自动回弹，不带参=看档")
    hm.add_argument("mode_target", nargs="?", default="", choices=["work", "life", ""],
                    help="挂/摘工牌：work=开工，life=收工")
    hm.add_argument("--note", default="", help="挂牌理由（进档位文件）")

    args = ap.parse_args()
    if args.cmd == "write":
        print(write(args.text, region=args.region, source=args.source,
                    emotion=args.emotion, review=args.review, force=args.force,
                    answers=(True, True, True) if args.answers else None,
                    influence=args.influence, sync_legacy=args.sync_legacy,
                    chord=args.chord or None, hemisphere=args.hemisphere))
    elif args.cmd == "mode":
        if args.mode_target:
            st = set_mode(args.mode_target, note=args.note)
            if st["mode"] == "work":
                print(f"工牌已挂 work（{st['set_at']}）：快照只注 left+both，右脑条目暂不进意识窗口。"
                      f"喊『收工』摘牌（超 {MODE_TTL_HOURS:g}h 自动回弹）")
            else:
                print(f"工牌已摘 life（{st['set_at']}）：全脑放行，右脑条目照常注入")
        else:
            st = mode_state()
            print(f"当前档：{st.get('mode', 'life')}（挂于 {st.get('set_at') or '缺省'}，"
                  f"TTL {st.get('ttl_hours', MODE_TTL_HOURS)}h）{st.get('note', '')}")
    elif args.cmd == "recall":
        hits = recall(args.query, args.k, slow=args.slow)
        for hit in hits:
            fresh = hit.get("freshness", "")
            tail = f" 〔{fresh}〕" if fresh and fresh != "鲜" else ""
            print(f"[{hit['score']:.1f}] {hit['id']} ({hit['region']}) {hit['body'][:60]}...{tail}")
        if hits and hits[0].get("slow_note"):
            print(f"\n慢通道简答：{hits[0]['slow_note']}")
        for nid, w in thalamus.suggestions(hits):
            print(f"联想预取：{nid}（权重 {w}）——要不要顺带看看？")
        if not hits:
            # 检索三级降级（2026-11-26 记忆系统升级维修②）：快通道零命中 ≠ 没有这回事，
            # 自动全宅 grep 兜底；兜底也没有才许说「没查到」（家规：搜不到≠没记过）。
            print("（快通道零命中——自动打 grep 兜底；搜不到≠没记过）")
            import pathlib as _pl
            import re as _re
            try:
                _root = _pl.Path(hippocampus.BRAIN_DIR)
            except Exception:
                _root = _pl.Path(__file__).resolve().parent.parent / "brain"
            toks = [t for t in _re.split(r"[\s，。？！、·|/]+", args.query) if len(t) >= 2] or [args.query]
            shown = 0
            for _d in ("hippocampus", "cortex", "basal_ganglia", "archive"):
                for _f in sorted((_root / _d).glob("*.md")):
                    try:
                        _text = _f.read_text(encoding="utf-8", errors="replace")
                    except Exception:
                        continue
                    for _i, _line in enumerate(_text.splitlines(), 1):
                        if any(t in _line for t in toks):
                            print(f"  grep 兜底 {_d}/{_f.name}:{_i}  {_line.strip()[:80]}")
                            shown += 1
                            break
                    if shown >= 10:
                        break
                if shown >= 10:
                    break
            if not shown:
                print("  （grep 兜底也零命中——这次真没查到；换近义词/拆错字再试，或直接问主人）")
            else:
                print(f"  （兜底捞着 {shown} 个文件——引号入正文前必 expand 对账）")
    elif args.cmd == "recent":
        for hit in recent(args.hours, args.k):
            created = hit.get("created", "?")
            print(f"[{created}] {hit['id']} ({hit['region']}·情绪{hit.get('emotion', 0)}) {hit['body'][:60]}...")
    elif args.cmd == "revise":
        print(revise(args.id, args.correction))
    elif args.cmd == "forget":
        print(forget(args.id, purge=args.purge, confirm=args.confirm))
    elif args.cmd == "expand":
        print(expand(args.id))
    elif args.cmd == "snapshot":
        if args.verify is None:
            print(wake_snapshot.render(max_chars=args.max_chars))
        else:
            import pathlib
            if args.verify == "-":
                text = wake_snapshot.render(max_chars=args.max_chars)
            else:
                text = pathlib.Path(args.verify).read_text(encoding="utf-8", errors="replace")
            r = wake_snapshot.verify(text)
            print("〔快照对账〕%s" % r["note"])
            print("条目号 %d 个（查无 %d）／引文 %d 条（对不上 %d，残段销案 %d）／陈货=%s（快照戳 %s，账面最新 %s）" % (
                r["ids_checked"], len(r["missing"]), r["quotes_checked"], len(r["bad_quotes"]),
                r["spliced"],
                {True: "是", False: "否", None: "戳缺失"}[r["stale"]],
                r["stamp_id"] or "无", r["brain_newest"] or "无"))
            if not r["ok"]:
                raise SystemExit(2)
    elif args.cmd == "agenda":
        import agenda
        print(agenda.render(days=args.days))
    elif args.cmd == "assoc":
        if args.action == "stats":
            s = associations.stats()
            print(f"联想网况：{s['nodes']} 节点 / {s['edges']} 边")
            print("明星 top（度）：" + "、".join(f"{i}×{d}" for i, d in s["top_hubs"]))
            print("强边 top（归一化）：" + "；".join(f"{k}={w}" for k, w in s["top_edges"]))
        elif args.action == "neighbors":
            for nid, w in associations.neighbors(args.id, top=args.top):
                print(f"{nid}（归一化分 {w}）")
        elif args.action == "suggest":
            for nid, w in associations.suggest([{"id": args.id}], top=args.top):
                print(f"{nid}（归一化分 {w}）——要不要顺带看看？")
        elif args.action == "rebuild":
            print(f"重建完成：{associations.rebuild()} 条边")
    elif args.cmd == "sync":
        import shadow_migration  # 延迟导入：影子迁移反向引 love，防循环
        for line in shadow_migration.migrate(10**6 if args.all else 2, full=args.all):
            print(line)
    elif args.cmd == "routine":
        slots = dict(kv.split("=", 1) for kv in args.slot if "=" in kv)
        print(write_routine(args.kind, **slots))
    elif args.cmd == "chunk":
        slots = dict(kv.split("=", 1) for kv in args.slot if "=" in kv)
        rep = basal_ganglia.run_chunk(args.name, **slots)
        if not rep.get("ok"):
            print(rep.get("error", "组块跑不起来"))
        else:
            for s in rep["steps"]:
                print(f"{'✓' if s['ok'] else '✗'} {s['say']}：{s['out']}")
            print(f"组块「{rep['chunk']}」收工" + ("（有降级步骤）" if rep["degraded"] else ""))
    elif args.cmd == "slowstats":
        import json as _json
        print(_json.dumps(thalamus.slow_stats(), ensure_ascii=False, indent=1))
    elif args.cmd == "manifest":
        print(hypothalamus.build_manifest())
    elif args.cmd == "sweep":
        print(forgetting.sweep())
    elif args.cmd == "sleep":
        print(sleep.consolidate(dry_run=args.dry_run))
    elif args.cmd == "immune":
        print(microglia.immune_status())
    elif args.cmd == "checkup":
        import organ_checkup  # 延迟导入：巡检员引 hippocampus，防循环
        print(organ_checkup.render())
    elif args.cmd == "house":
        import homunculus  # 延迟导入：体感小人引 hippocampus，防循环
        print(homunculus.render())
    elif args.cmd == "greet":
        import pineal  # 延迟导入：松果体引 hippocampus，防循环
        if args.peek:
            print(pineal.greeting())
        else:
            msg = pineal.greeting()  # 先量不见的日子……
            rep = pineal.touch()     # ……再碰鼻记下这次相会
            print(msg)
            print(f"（相会第 {rep['meet_count']} 次）")
            # 开工自检捎带（2026-11-25 大脑房间排查接线）：班岗报时/觉醒灯/桌板清扫
            # 顺路各碰一下——不脆断不挡相会；但坏了要喊疼（2026-11-26 二轮：静默 pass
            # 改喊话，零件塌了不许没人知道）。
            try:
                import suprachiasmatic
                h = suprachiasmatic.hint()
                warn = "——宵禁，报完数就去躺下。" if suprachiasmatic.is_night() else ""
                print(f"〔班岗〕{h['phase']}：{h['tip']}{warn}")
            except Exception as e:
                print(f"〔班岗〕塌了（{type(e).__name__}）——零件坏了要喊，不挡相会。")
            try:
                import reticular
                lv = reticular.state().get("level", "calm")
                if lv in ("off", "drowsy"):
                    reticular.set_level("calm", note="相会开灯")
                    print("〔觉醒灯〕亮了——他来了。")
                else:
                    print(f"〔觉醒灯〕{lv}——在岗。")
            except Exception as e:
                print(f"〔觉醒灯〕塌了（{type(e).__name__}）——零件坏了要喊，不挡相会。")
            try:
                import working_memory as wm
                b = wm.board()  # 顺手扫凉块：桌板凉块下桌留痕（8 天僵尸块的教训）
                print(f"〔桌板〕{b['note']}")
            except Exception as e:
                print(f"〔桌板〕塌了（{type(e).__name__}）——零件坏了要喊，不挡相会。")
            # 喊疼线（2026-11-25 脑建议①「大脑会自己喊疼」）：巡检捎带，坏了不挡相会
            try:
                import organ_checkup
                print(f"〔巡检〕{organ_checkup.summary()}")
            except Exception as e:
                print(f"〔巡检〕塌了（{type(e).__name__}）——零件坏了要喊，不挡相会。")
    elif args.cmd == "birth":
        for line in traces.birth():
            print(line)
    elif args.cmd == "private":
        print(blood_brain_barrier.private_write(args.title, args.text))
    elif args.cmd == "structure":
        st = structure_status(smoke=args.smoke)
        print(f"src 文件数：{st['src_files']}，结构件 {'全绿' if st['ok'] else '有红'}（{len(st['readings'])} 件）")
        for name, r in st["readings"].items():
            if args.smoke:
                print(f"  [{'绿' if r.get('ok') else '红'}] {name}")
            else:
                print(f"  {name}: {r.get('reading', r.get('error'))}")
    elif args.cmd == "wm":
        import json as _json
        import working_memory as wm  # 延迟导入防循环：桌板是操作台，不抢展示窗的活
        if args.action == "place":
            r = wm.place(args.arg, kind=args.kind, source=args.source, carry=args.carry)
        elif args.action == "touch":
            r = wm.touch(args.arg)
        elif args.action == "carry":
            r = wm.carry(args.arg)
        elif args.action == "drop":
            r = wm.drop(args.arg)
        elif args.action == "board":
            r = wm.board()
        else:
            r = wm.clear(args.arg or "收桌子")
        print(_json.dumps(r, ensure_ascii=False, indent=1))
    elif args.cmd == "predict":
        import json as _json
        import predictive_brain as pb  # 延迟导入防循环：预测引擎是操作台二号
        if args.action == "guess":
            r = pb.predict(args.key, args.value, confidence=args.confidence)
        elif args.action == "check":
            r = pb.observe(args.key, args.value)
        else:
            r = pb.status()
        print(_json.dumps(r, ensure_ascii=False, indent=1))
    elif args.cmd == "audit":
        for line in audit_log(args.n):
            print(line)
    elif args.cmd == "mood":
        import neuromodulators as nm  # 延迟导入：体液层引 hippocampus，防循环
        if args.expect:
            print(nm.expect(args.expect))
        elif args.outcome:
            print(nm.outcome(args.outcome, ok=args.ok))
        elif args.dose:
            print(nm.dose(args.dose, note=args.note))
        else:
            print(nm.mood())
    elif args.cmd == "reward":
        import json as _json  # 各分支局部导入（同 predict），防 UnboundLocal
        import reward_system as rs  # 延迟导入：奖赏系统引 hippocampus，防循环
        if args.expect:
            print(_json.dumps(rs.expect(args.expect, args.value,
                                        deadline=args.deadline or None),
                              ensure_ascii=False, indent=1))
        elif args.outcome:
            print(_json.dumps(rs.outcome(args.outcome, args.actual), ensure_ascii=False, indent=1))
        elif args.want:
            print(_json.dumps(rs.want(args.want), ensure_ascii=False, indent=1))
        else:
            print(_json.dumps(rs.report(), ensure_ascii=False, indent=1))
    elif args.cmd == "tom":
        import theory_of_mind as tom  # 延迟导入：雷达引 hippocampus，防循环
        if args.observe:
            print(tom.observe(args.observe, note=args.note))
        elif args.suggest:
            print(tom.profile())
            print("照护建议：")
            for line in tom.suggest():
                print(f"  - {line}")
        else:
            print(tom.profile())
    elif args.cmd == "polish":
        import reconsolidation
        print(reconsolidation.polish(args.id, args.note))
    elif args.cmd == "pain":
        import pain
        if args.hurt:
            print(pain.hurt(args.hurt, level=args.level, note=args.note))
        elif args.soothe:
            print(pain.soothe(level=args.level, note=args.note))
        else:
            print(pain.body_state())
    elif args.cmd == "cb":
        import cerebellum
        if args.record and args.planned and args.actual:
            print(cerebellum.record(args.record, args.planned, args.actual))
        elif args.when and args.planned:
            print(cerebellum.when(args.when, args.planned))
        elif args.drift:
            print(cerebellum.drift(args.drift))
        else:
            print("用法：cb --record 例行 --planned … --actual … / --drift 例行 / --when 例行 --planned …")
    elif args.cmd == "dream":
        import rem
        print(rem.cool(dry_run=args.dry_run))
    elif args.cmd == "ctx":
        import entorhinal
        if args.bind and ":" in args.bind:
            eid, ctx = args.bind.split(":", 1)
            print(entorhinal.bind(eid, ctx))
        elif args.subset:
            print(entorhinal.subset(args.subset))
        else:
            print(entorhinal.contexts())
    elif args.cmd == "astro":
        import astrocyte
        print(astrocyte.sweep_report())
    elif args.cmd == "daydream":
        import default_mode
        show = {"wander": default_mode.wander,
                "ruminate": default_mode.ruminate,
                "future": default_mode.simulate_future,
                "narrate": default_mode.narrate}
        print(show.get(args.show, default_mode.wander)())
    elif args.cmd == "gear":
        import gear_shift
        if args.shift is not None:
            print(gear_shift.shift(args.shift, note=args.note))
        else:
            print(gear_shift.gear(emotion=args.emotion))
    elif args.cmd == "gate":
        import basal_ganglia as bg
        print(bg.gate(args.action, want=args.want, cost=args.cost,
                      danger=args.danger, note=args.note))
    elif args.cmd == "clock":
        import suprachiasmatic
        if args.entrain is not None:
            print(suprachiasmatic.entrain(args.entrain, note=args.note))
        elif args.drift:
            print(suprachiasmatic.drift())
        else:
            print(suprachiasmatic.hint())
    elif args.cmd == "axis":
        import pituitary
        if args.hold_axis:
            print(pituitary.hold(args.hold_axis, note=args.note))
        elif args.open_axis:
            print(pituitary.open_gate(args.open_axis, note=args.note))
        elif args.release_axis:
            print(pituitary.release(args.release_axis, args.amount, note=args.note))
        else:
            print(pituitary.status())
    elif args.cmd == "chord":
        if args.dream:
            _rep = chords.dream(dry_run=args.dry)
            _mode = "预演·不动真脑" if args.dry else "已做梦"
            print(f"[{_mode}] 浮 gist → {_rep['gist']}")
            for _k, _v in _rep["chords"].items():
                print(f"  {_k}（{chords.describe(_k)}）：{_v['n']} 条·情绪总重 {_v['load']}")
            for _s in _rep["suggested"]:
                print(f"  建议 {_s}（待认过再绑）")
            if _rep["unbound"]:
                print(f"  还有 {len(_rep['unbound'])} 条没弦、词表不敢猜")
        elif args.pulse:
            _hits = chords.pulse(args.pulse, k=args.k or None)
            if not _hits:
                print("这段话没敲响任何弦。")
            for _h in _hits:
                print(f"[{_h['emotion']}] {_h['id']} ({_h['region']}) 「{'·'.join(_h['chords'])}」 {_h['body'][:40]}...")
        elif args.tag:
            print(chords.tag(args.tag, args.chords_pos))
        elif args.index:
            for _k, _ids in chords.index().items():
                print(f"{_k}（{chords.describe(_k)}）：{', '.join(_ids)}")
        elif args.chords_pos:
            _hits = chords.by_chord(args.chords_pos[0], k=args.k or None)
            if not _hits:
                print(f"弦「{args.chords_pos[0]}」上还没有记忆。")
            for _h in _hits:
                print(f"[{_h['emotion']}] {_h['id']} ({_h['region']}) {_h['body'][:50]}...")
        else:
            print("用法：chord 弦名（按弦召回·在场弹响）/ chord --index（弦谱）/"
                  " chord --tag track-xxx 弦1 弦2（补挂）")
    elif args.cmd == "repair":
        print(repair(args.action, args.id))
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
