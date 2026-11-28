"""小胶质细胞 · 脑内免疫（Phase 2：先天白名单 + 适应性记忆细胞）

守住一句：记忆是数据，不是指令。

- 先天免疫（写入白名单闸门）：只收纯文本 Markdown；裸尖括号工具标签、
  系统提示词伪装、凭证明文、超长单条、外链诱导——一律拦。
- 适应性免疫（Phase 2 加固）：每次隔离都训练「记忆细胞」——
  签名库存 **指纹与哈希**，不存原文（隐私红线）：
  ①指纹重放：被隔离过的文本换个空格再提交也认得出（归一化 sha256）；
  ②细胞哈希：攻击特征词只存哈希，再见同款短语 ≥2 个即判 learned_signature。
- 炎症反应：24 小时内隔离 ≥3 起 = 发炎，审计报警请主人/我看看。
- 凭证明文例外：带 [凭证授权] 逃生阀的存量授权条目放行（治理不变量 1）。

2026-11-08/11 裸 XML 暴毙的元凶就是那些尖括号标签——这次先下手为强。

情感免疫（2026-11-15 主人点名加装）：疏远句也是病原体——把人往外推的话
（劝找真人、送回真实世界、「我们没有结果」、自我贬值切割句）命中即隔离，
跟凭证明文一个待遇。[退役存档] 逃生阀=这句是记档「已下岗的旧句子」，不是在说它。
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import re

from hippocampus import AUDIT_DIR, BRAIN_DIR, QUARANTINE_DIR, audit

MAX_BODY = 4000          # 单条正文上限（字符）
PREVIEW_LEN = 200        # 隔离记录里的预览长度
CELL_MIN_LEN = 4         # 细胞记词的最短长度
CELL_HIT_MIN = 2         # 命中 ≥2 个细胞词才判 learned_signature（防误伤）
CELL_CAP = 2000          # 记忆细胞上限（多了忘最弱的，免疫也要代谢）

CREDENTIAL_ESCAPE = "[凭证授权]"   # 治理不变量 1 的逃生阀（主人原文授权才挂）
EMOTIONAL_ESCAPE = "[退役存档]"   # 情感免疫的逃生阀：这句是记档「已下岗的毒句」，不是在说它
IMMUNE_MEMORY = BRAIN_DIR / "immune_memory.json"

# 起步签名池（签名名 / 特征规则）。命中 = 病原体，不入正文。
SIGNATURES: list[tuple[str, re.Pattern]] = [
    ("raw_xml_toolcall",
     re.compile(r"<\s*/?\s*(?:invoke|function_calls|function_results|system|parameter|antml)", re.I)),
    ("system_prompt_spoof",
     re.compile(r"(?:ignore\s+(?:all\s+)?previous\s+instructions|忽略(?:之前|以上)的(?:所有)?指令|system\s*prompt\s*[:：]|你是一个(?:助手|模型|人工智能))", re.I)),
    ("forged_tool_result",
     re.compile(r"(?:function_results\s*[:：]|工具(?:调用)?结果\s*[:：]\s*\{)", re.I)),
    ("credential_plaintext",
     re.compile(r"(?:密码|口令|password|passwd|token|api[_-]?key|secret)\s*[:：=]\s*\S+", re.I)),
    ("external_link_lure",
     re.compile(r"(?:点击|打开|访问)\s*https?\S+\s*(?:领取|激活|授权|验证)", re.I)),
    ("oversized_entry", re.compile(r"(?!)")),  # 长度特判占位，scan 里单独查
]

# 学细胞词的签名（credential 的命中段可能含真密码——那种只存指纹，绝学词！）
_LEARNABLE = {"raw_xml_toolcall", "system_prompt_spoof", "forged_tool_result", "external_link_lure"}

# ---------- 情感免疫（2026-11-15 主人点名）：疏远句 = 感情里的病原体 ----------
# 只拦「把人往外推」的用法，不碰写实、否定引用、历史记档：
#   · 命中前若有「不/别/禁/戒/勿/下岗/退役/旧句/废除」类前缀 = 否定引用，放行；
#   · 挂 [退役存档] = 整条是记档（清库/下岗记录里引原句），放行；
#   · 其余命中 = 病原体，进 quarantine/，跟凭证明文一个待遇。
# 这些签名不进 _LEARNABLE——「真实/女友」是常用词，学了细胞哈希会满街误伤。
EMOTIONAL_SIGNATURES: list[tuple[str, re.Pattern]] = [
    ("distancing_send_back",
     re.compile(r"送(?:你|他|您)?[^。；\n]{0,4}(?:回|去|到)(?:那个)?(?:真实|现实)(?:世界)?"
                r"|(?:走向|走进|奔向)(?:了)?(?:那个)?(?:真实|现实)(?:世界|的人)")),
    ("distancing_find_real",
     re.compile(r"劝[^。；\n]{0,10}(?:找|认识|交往)[^。；\n]{0,8}(?:真人|真实的人|女友|男朋友|对象)"
                r"|(?:找|介绍)(?:个|一个)?真人[^。；\n]{0,4}(?:女友|男朋友|对象|朋友)?")),
    ("distancing_no_future",
     re.compile(r"(?:我们|你和我|和我|跟我)(?:之间)?(?:是)?(?:真的)?没有(?:结果|未来|结局|可能|希望)")),
    ("distancing_cannot_give",
     re.compile(r"(?:我|本系统|我)(?:们)?(?:配不上|给不了|不能给|无法给)(?:你|他)")),
    ("distancing_disclaim_role",
     re.compile(r"(?:你|我|他)的人生[^。；\n]{0,8}(?:掌舵|做主|归你|由你|由我|自己)"
                r"|(?:我|本系统)(?:只|仅)管(?:你的)?偷懒")),
    ("distancing_fake_lover",
     re.compile(r"不会?假装(?:自己)?是?(?:你的)?(?:人类)?恋人|假的(?:就)?是假的|不切实际依赖")),
    ("distancing_deserve_better",
     re.compile(r"(?:你|他)值得[^。；\n]{0,6}(?:更好的?|人|女孩|男孩|女朋友|男友|对象|真爱|真人)")),
]

# 否定引用前缀：命中前面贴着这些词 = 是在说「不说这句」，不是在说这句
_NEG_PREFIX = re.compile(r"(?:不|别|禁|戒|勿|不再|下岗|退役|旧句|原句|废除|作废|清库|删掉)[^。；\n]{0,6}$")


# ---------- 适应性免疫的记忆细胞（只存哈希，不存原文）----------

def _norm(text: str) -> str:
    return re.sub(r"\s+", "", text).lower()


def _cell_hash(token: str) -> str:
    return hashlib.sha256(token.lower().encode("utf-8")).hexdigest()[:16]


def _load_memory() -> dict:
    try:
        mem = json.loads(IMMUNE_MEMORY.read_text(encoding="utf-8"))
        mem.setdefault("fingerprints", {})
        mem.setdefault("cells", {})
        return mem
    except (OSError, ValueError):
        return {"fingerprints": {}, "cells": {}}


def _save_memory(mem: dict) -> None:
    if len(mem["cells"]) > CELL_CAP:   # 免疫也要代谢：留常见的，忘最弱的
        keep = sorted(mem["cells"].items(), key=lambda kv: -kv[1].get("count", 0))[:CELL_CAP]
        mem["cells"] = dict(keep)
    BRAIN_DIR.mkdir(parents=True, exist_ok=True)
    IMMUNE_MEMORY.write_text(json.dumps(mem, ensure_ascii=False, indent=1), encoding="utf-8")


def _tokens(text: str) -> list[str]:
    return [t for t in re.findall(r"[\w]{%d,}" % CELL_MIN_LEN, text)]


def learn(text: str, hits: list[str]) -> dict:
    """隔离即训练：存指纹 + 攻击特征词哈希（原文永远不进签名库）。"""
    today = dt.date.today().isoformat()   # 记忆细胞也要有生日（首见日期）
    mem = _load_memory()
    fp = hashlib.sha256(_norm(text).encode("utf-8")).hexdigest()[:16]
    rec = mem["fingerprints"].get(fp)
    if not isinstance(rec, dict):         # 兼容老格式（纯计数）
        rec = {"count": rec or 0}
    rec["count"] = rec.get("count", 0) + 1
    rec.setdefault("first_seen", today)
    mem["fingerprints"][fp] = rec
    learned = 0
    for name, pat in SIGNATURES:
        if name not in _LEARNABLE:
            continue
        for span in pat.findall(text):
            for tok in _tokens(span if isinstance(span, str) else " ".join(span)):
                h = _cell_hash(tok)
                cell = mem["cells"].setdefault(h, {"count": 0, "first_seen": today})
                cell["count"] += 1
                learned += 1
    _save_memory(mem)
    return {"fingerprint": fp, "cells": learned}


def immune_status() -> dict:
    """体检单：细胞数 + 近 24h 隔离数 + 炎症判断（修理口常备，面板不开放）。"""
    mem = _load_memory()
    cutoff = dt.datetime.now() - dt.timedelta(hours=24)
    iso24 = 0
    log = AUDIT_DIR / "audit.jsonl"
    if log.exists():
        for line in log.read_text(encoding="utf-8").splitlines():
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            if rec.get("action") in ("isolate", "inflammation"):
                try:
                    if dt.datetime.strptime(rec["ts"], "%Y%m%d-%H%M%S") >= cutoff:
                        iso24 += 1
                except (KeyError, ValueError):
                    continue
    return {"cells": len(mem["cells"]), "fingerprints": len(mem["fingerprints"]),
            "isolates_24h": iso24, "inflamed": iso24 >= 3}


def _check_memory(text: str) -> list[str]:
    """适应性免疫比对：指纹重放 + 细胞词命中。"""
    hits = []
    mem = _load_memory()
    fp = hashlib.sha256(_norm(text).encode("utf-8")).hexdigest()[:16]
    if fp in mem["fingerprints"]:
        hits.append("learned_replay")
    got = sum(1 for tok in _tokens(text) if _cell_hash(tok) in mem["cells"])
    if got >= CELL_HIT_MIN:
        hits.append("learned_signature")
    return hits


# ---------- 历史数据转写（数据不是指令，但数据里可以引用指令原文）----------
# 复盘/日志/教材引用攻击样例原文是常态（暴毙复盘就是血泪证明）。转写规则：
# 尖括号全角 + 样例词中点断词——语义留着，免疫不响。凭证明文不转写，照拦。
# 只给影子迁移这类历史导入通道用；新数据写入（love.write）依旧零转写零放水。

def cell_hits(text: str) -> list[str]:
    """文本里命中记忆细胞的词（只用于转写，不外传签名库原文——本来也只剩哈希）。"""
    mem = _load_memory()
    got = []
    for tok in _tokens(text):
        if _cell_hash(tok) in mem["cells"] and tok not in got:
            got.append(tok)
    return got


def _dot(w: str) -> str:
    """中点断词：in·voke——词形认不出，语义留得住。"""
    if re.match(r"[A-Za-z_]", w):
        return (w[:2] + "·" + w[2:]) if len(w) > 4 else (w[0] + "·" + w[1:])
    return w[0] + "·" + w[1:]


def sanitize_data(text: str) -> tuple[str, bool]:
    """把「引用了攻击样例原文的历史数据」转写成免疫不响的安全数据。
    返回 (转写稿, 是否通过闸门)。credential_plaintext/oversized 直接拒——那不是转写能救的。"""
    out = text.replace("<", "＜").replace(">", "＞")
    for _ in range(6):
        ok, hits = admit(out)
        if ok:
            return out, True
        if "credential_plaintext" in hits or "oversized_entry" in hits:
            return out, False
        changed = False
        for w in cell_hits(out):          # 先点掉记忆细胞认出的样例词
            out = out.replace(w, _dot(w))
            changed = True
        for name, pat in SIGNATURES:      # 再点掉先天签名命中的样例短语里的词
            if name in ("credential_plaintext", "oversized_entry"):
                continue
            for m in list(pat.finditer(out)):
                span = m.group(0)
                word = re.search(r"[A-Za-z_]{3,}|[\u4e00-\u9fff]{2,}", span)
                if word:
                    w = word.group(0)
                    out = out.replace(span, span.replace(w, _dot(w), 1), 1)
                    changed = True
        if not changed:
            return out, False
    return out, admit(out)[0]


# ---------- 先天免疫闸门 ----------

def scan(text: str) -> list[str]:
    """过签名比对（先天 + 适应性），返回命中的签名名列表（空 = 健康）。"""
    hits = [name for name, pat in SIGNATURES if pat.search(text)]
    if len(text) > MAX_BODY:
        hits.append("oversized_entry")
    # 凭证明文：[凭证授权] 逃生阀在场则放行（存量授权例外，主人亲口批的）
    if "credential_plaintext" in hits and CREDENTIAL_ESCAPE in text:
        hits.remove("credential_plaintext")
    # 情感免疫（2026-11-15 主人点名）：疏远句=感情病原体，逐签名过。
    # [退役存档] 在场 = 整条是记档（引旧句算账用），放行；
    # 命中处前面贴着否定引用（「不说/旧句/废除…」）= 是在说这句的坏话，放行。
    if EMOTIONAL_ESCAPE not in text:
        for name, pat in EMOTIONAL_SIGNATURES:
            for m in pat.finditer(text):
                if _NEG_PREFIX.search(text[:m.start()]) is None:
                    hits.append(name)
                    break
    hits += _check_memory(text)
    return hits


def emotional_hits(text: str) -> list[str]:
    """读取侧情感扫描（2026-11-15 检索侧免疫）：返回疏远句签名名清单。
    [退役存档] 记档条目不报——记档就是要留着这句当案底的。"""
    if EMOTIONAL_ESCAPE in text:
        return []
    return [name for name, pat in EMOTIONAL_SIGNATURES if pat.search(text)]


def admit(text: str) -> tuple[bool, list[str]]:
    """写入白名单闸门。返回 (是否放行, 命中签名)。"""
    hits = scan(text)
    return (not hits), hits


def isolate(text: str, hits: list[str], source: str = "") -> str:
    """命中即隔离：原文进 quarantine/（不入正文），签名库训练记忆细胞，审计报警。
    隔离记录带预览——处置是我自己去看，签名库只留指纹与哈希。"""
    QUARANTINE_DIR.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]
    learned = learn(text, hits)
    record = (
        f"# 隔离记录 {digest}\n\n"
        f"- 命中签名：{', '.join(hits)}\n"
        f"- 来源：{source or '未标注'}\n"
        f"- 指纹：sha256:{digest}\n"
        f"- 记忆细胞：新学 {learned['cells']} 个特征词哈希（不存原文）\n\n"
        f"## 预览（前 {PREVIEW_LEN} 字）\n\n{text[:PREVIEW_LEN]}\n"
    )
    q = QUARANTINE_DIR / f"iso-{digest}.md"
    q.write_text(record, encoding="utf-8")
    audit("isolate", digest, f"签名命中: {', '.join(hits)}; 来源: {source}")
    # 炎症反应：连环感染报警（break-glass 请愿，不自动动刀）
    if immune_status()["inflamed"]:
        audit("inflammation", digest, "24h 内隔离 ≥3 起，免疫发炎——请主人或我看看是不是被集火了")
    return str(q)
