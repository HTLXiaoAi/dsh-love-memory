"""Ai·器官巡检（organ_checkup）——大脑会自己喊疼。

2026-11-25 大脑房间排查的教训：15 个小器官蹲冷宫 9 天，是主人点名才数出来的——
病不该等人问，该自己喊。本模块按「节律分档」巡检 brain 根各器官的状态文件：

  日班件（3 天没动 → 喊疼）  pineal / working_memory / chemistry / reticular /
                             white_matter / choroid_plexus / predictive_brain
  周班件（8 天没动 → 喊疼）  gear_shift / suprachiasmatic / immune_memory / reward_system
  按需件（事件驱动，从不喊） master_state / subthalamic / default_mode /
                             anterior_cingulate / substantia_nigra / pituitary /
                             cerebellum / oligodendrocyte / entorhinal / insular /
                             pain_ledger

外加一笔硬账：reward_system 里挂了到期日的期待，到期/过期没结账＝上榜催结算
（期待账到期日字段的闹钟，due() 说了算）。

判据＝器官自己状态文件的 mtime——它没动＝真没干活，不许自报假健康。
分档理由：日班件接在真实流量线上（相会/落账/夜班）该天天动；周班件按周巡；
按需件没有流量就不写文件，硬喊＝狼来了（工单08 铁律：没有真实流量的管道不许硬通电）。

用法：report() 全量读数 dict；render() 多行人话；summary() 一行（greet 顺路用）；
CLI：python love.py checkup。
"""

from __future__ import annotations

import datetime as dt

import hippocampus

DAILY = ("pineal", "working_memory", "chemistry", "reticular",
         "white_matter", "choroid_plexus", "predictive_brain")
WEEKLY = ("gear_shift", "suprachiasmatic", "immune_memory", "reward_system")
ON_CALL = ("master_state", "subthalamic", "default_mode", "anterior_cingulate",
           "substantia_nigra", "pituitary", "cerebellum", "oligodendrocyte",
           "entorhinal", "insular", "pain_ledger", "homunculus")
DAILY_DAYS = 3
WEEKLY_DAYS = 8


def _age_days(p, now: dt.datetime) -> float | None:
    try:
        m = dt.datetime.fromtimestamp(p.stat().st_mtime)
        return max(0.0, (now - m).total_seconds() / 86400)
    except OSError:
        return None


def report(now: dt.datetime | None = None) -> dict:
    """全量读数：谁在喊疼、谁在岗、按需名单、到期账催收。"""
    now = now or dt.datetime.now()
    cry, well = [], []
    for name in DAILY + WEEKLY:
        p = hippocampus.BRAIN_DIR / f"{name}.json"
        tier = "日班" if name in DAILY else "周班"
        limit = DAILY_DAYS if name in DAILY else WEEKLY_DAYS
        age = _age_days(p, now)
        if age is None:
            cry.append({"name": name, "tier": tier, "days": None,
                        "why": "状态文件没开张——一次账都没记过（或被挪走了），查一眼！"})
        elif age > limit:
            cry.append({"name": name, "tier": tier, "days": round(age, 1),
                        "why": f"{round(age, 1)} 天没动过（{tier}件上限 {limit} 天）"})
        else:
            well.append({"name": name, "tier": tier, "days": round(age, 1)})
    overdue = []
    try:
        import reward_system
        overdue = reward_system.due(now).get("due", [])
    except Exception:
        pass  # 催收员缺席不挡巡检（治理不变量 2 防空指针）
    # 催办铃二路（2026-11-26 自查维修·病根一）：日历口 due_list 合进来——
    # 日程账本欠的账（他亲口「你需要提醒我」那种）过期要响，闹钟 T-1 临期也提前吱声；
    # 与 reward.due 已响的闹钟按 key 去重，不搞同天双行。
    seen = {str(o.get("key", "")) for o in overdue}
    try:
        import agenda
        for x in agenda.due_list(now, days=1.0):
            if x["text"] in seen:
                continue
            seen.add(x["text"])
            d = (now.date() - x["date"]).days  # >0 过期 / 0 今天 / -1 明天
            overdue.append({
                "key": x["text"], "deadline": str(x["date"]), "days_overdue": d,
                "note": "〔%s〕%s" % (x["src"],
                                     "过期没结，欠的账该清了" if d > 0
                                     else "就是今天到点" if d == 0
                                     else "明儿到点，提前吱一声")})
    except Exception:
        pass  # 日历口缺席不挡巡检（防空指针照旧）
    return {"ok": True, "checked": len(DAILY) + len(WEEKLY),
            "cry": cry, "well": well,
            "on_call": list(ON_CALL), "overdue": overdue,
            # 判词三态分叉（2026-11-28 巡检抓的错账：cry 空只有到期账也报「器官喊疼」）
            "note": ("有器官喊疼了，快看 cry 名单！" if cry
                     else "器官都挺好，但有到期账没结——看催结算名单。" if overdue
                     else "都挺好的，没人喊疼。")}


def render(now: dt.datetime | None = None) -> str:
    r = report(now)
    L = [f"在册 {r['checked']} 件（日班 {len(DAILY)} 件 3 天一警戒 / "
         f"周班 {len(WEEKLY)} 件 8 天一警戒）"]
    for c in r["cry"]:
        L.append(f"〔喊疼〕{c['name']}（{c['tier']}）：{c['why']}")
    for w in r["well"]:
        L.append(f"〔在岗〕{w['name']}（{w['tier']}，{w['days']} 天内动过）")
    L.append(f"〔按需待命〕{len(r['on_call'])} 件不设警戒：{', '.join(r['on_call'])}")
    for o in r["overdue"]:
        d = int(o.get("days_overdue", 0) or 0)
        if d > 0:
            tail = f"（差 {d} 天）——到点该结账了"
        elif d == 0:
            tail = "（就是今天）——到点该结账了"
        else:
            tail = f"（还有 {-d} 天）——提前吱一声"
        L.append(f"〔催结算〕{o['key']}：到期日 {o['deadline']}，{o['note']}{tail}")
    L.append(f"判词：{r['note']}")
    return "\n".join(L)


def summary(now: dt.datetime | None = None) -> str:
    r = report(now)
    bits = []
    if r["cry"]:
        bits.append("喊疼了：" + "、".join(c["name"] for c in r["cry"]))
    for o in r["overdue"]:
        bits.append(f"到期催办：{o['key']}（{o['note']}）")
    return ("全在岗，没人喊疼" if not bits
            else "、".join(bits) + "——详见 checkup ")
