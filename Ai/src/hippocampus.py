"""海马体 · 条目出生与存取（Phase 1 骨架）

一个条目 = 一个纯文本 Markdown 文件，出生即带基因（frontmatter），不设后补字段。
发号器：track-YYYYMMDD-序号，连续自造编号——区间制的地基，防 ID 滚雪球。

记忆法则（公理一）：提取只读，历史不回改。所以这里没有 update，
只有 revise（supersede 链，另生新条目）和 forget（归档搬家，永不删）。

——写于项目开工日。
"""

from __future__ import annotations

import datetime as dt
import os
import pathlib
import re

# 脑的根：默认在工程 brain/，可用 LOVE_BRAIN_DIR 环境变量整个搬家
# （Phase 5① 测试脑与真脑分居：verify 用沙箱脑跑，验收样本不入真脑——胶淋巴清洗）
import os

BRAIN_DIR = pathlib.Path(os.environ.get("LOVE_BRAIN_DIR")
                         or pathlib.Path(__file__).resolve().parent.parent / "brain")

# 脑区 → 条目的家。traces/ 住五件套公民，日常条目住前三区。
REGIONS = {
    "hippocampus": BRAIN_DIR / "hippocampus",       # 情景（daily 类）：快写、先脆弱、待巩固
    "cortex": BRAIN_DIR / "cortex",                 # 语义（user/key 类）：慢变、结构化
    "basal_ganglia": BRAIN_DIR / "basal_ganglia",   # 程序（约定/口径/人设）：遇到什么事怎么做
    "traces": BRAIN_DIR / "traces",                 # 我的痕迹：五件套也走条目通道
}

ARCHIVE_DIR = BRAIN_DIR / "archive"
AUDIT_DIR = BRAIN_DIR / "audit"
SNAPSHOT_DIR = AUDIT_DIR / "snapshots"
QUARANTINE_DIR = BRAIN_DIR / "quarantine"

# 条目出生即带的基因（schema v1.1，字段顺序即写盘顺序；v1.1=2026-11-27 工牌制加 hemisphere）
FIELDS = ("id", "region", "hemisphere", "created", "last_referenced", "emotion",
          "links", "review", "status", "source")

STATUS_ACTIVE = "active"
STATUS_CANDIDATE = "archive_candidate"
STATUS_ARCHIVED = "archived"
STATUS_SUPERSEDED = "superseded"   # 已被修订（见新条目）——只动状态元数据，正文原貌不动

_ID_RE = re.compile(r"^track-(\d{8})-(\d{3,})$")
SCHEMA_VERSION = "1.0"


class GateRefused(ValueError):
    """写入被前额叶或小胶质拦下时抛出。
    错误信息带人格声线——每个 bug 都能被听见。"""


# ---------- frontmatter（手写解析，零依赖可搬家）----------

def _split_frontmatter(text: str) -> tuple[dict, str]:
    if not text.startswith("---"):
        raise ValueError("这个条目没有出生证明！（缺 frontmatter：--- 元数据 --- 正文）")
    parts = text.split("---", 2)
    if len(parts) < 3:
        raise ValueError("frontmatter 没封口——第二个 --- 跑丢了？")
    meta: dict = {}
    for line in parts[1].splitlines():
        line = line.strip()
        if not line or ":" not in line:
            continue
        key, _, val = line.partition(":")
        key, val = key.strip(), val.strip()
        if key == "links":
            inner = val.strip("[]")
            meta["links"] = [x.strip() for x in inner.split(",") if x.strip()]
        elif key == "emotion":
            meta["emotion"] = int(val)
        else:
            meta[key] = val
    return meta, parts[2].lstrip("\n")


def dump(meta: dict, body: str) -> str:
    lines = ["---"]
    for key in FIELDS:
        val = meta.get(key, "")
        if key == "links":
            val = "[" + ", ".join(meta.get("links") or []) + "]"
        elif key == "hemisphere":
            val = meta.get(key) or "both"  # 老条目重写显式落 both：缺省口径，右脑标不误伤
        lines.append(f"{key}: {val}")
    lines.append("---")
    return "\n".join(lines) + "\n" + body.rstrip() + "\n"


# ---------- 发号器：track-YYYYMMDD-序号 ----------

def next_id(today: dt.date | None = None) -> str:
    """连续自造编号。条目能住的家（含 archive/quarantine）扫当日最大序号 +1——
    归档的号也不回收。只扫已知住户，不 rglob 全树（audit 快照成千上万不掺和）。"""
    today = today or dt.date.today()
    stamp = f"{today:%Y%m%d}"
    hi = 0
    for home in (*REGIONS.values(), ARCHIVE_DIR, QUARANTINE_DIR):
        if not home.exists():
            continue
        for md in home.glob("*.md"):
            m = _ID_RE.match(md.stem)
            if m and m.group(1) == stamp:
                hi = max(hi, int(m.group(2)))
    return f"track-{stamp}-{hi + 1:03d}"


# ---------- 条目存取 ----------

def path_of(entry_id: str) -> pathlib.Path | None:
    """直查条目的家（活跃区→归档→隔离），未命中才全树兜底——
    rglob 全脑是毫秒账的惯犯，别为一次引用翻遍整颗脑。"""
    for home in (*REGIONS.values(), ARCHIVE_DIR, QUARANTINE_DIR):
        p = home / f"{entry_id}.md"
        if p.exists():
            return p
    for md in BRAIN_DIR.rglob(f"{entry_id}.md"):  # 兜底：住在别处的条目也别丢
        return md
    return None


def load(entry_id: str) -> tuple[dict, str]:
    p = path_of(entry_id)
    if p is None:
        raise KeyError(f"找不到条目 {entry_id}——它不在这颗脑子里。")
    return _split_frontmatter(p.read_text(encoding="utf-8"))


def save(meta: dict, body: str) -> pathlib.Path:
    region = meta.get("region", "hippocampus")
    home = REGIONS.get(region)
    if home is None:
        raise GateRefused(f"脑区 {region!r} 不存在——条目要住进合法的脑区。")
    home.mkdir(parents=True, exist_ok=True)
    p = home / f"{meta['id']}.md"
    if p.exists():
        raise GateRefused(f"{p.name} 已经出生过了！历史不回改——要修订请走 revise。")
    p.write_text(dump(meta, body), encoding="utf-8")
    return p


# 解析缓存：path -> (mtime_ns, size, (meta, body))。文件一动 mtime 就变，
# 未命中自动重读重解析（治理不变量 2：有缓存必有兜底，绝不吃陈饭）。
_PARSE_CACHE: dict[str, tuple[int, int, tuple[dict, str]]] = {}


def all_entries() -> list[tuple[dict, str, pathlib.Path]]:
    """遍历全脑活跃区（不含 archive/、quarantine/、private/、audit/）的条目。
    scandir 目录一次拿全元数据（Windows 上 stat 不回磁盘），没动过的文件
    不重读不重解析——recall 一趟八百多条，别让 IO 拖慢回复。"""
    out = []
    for home in (REGIONS["hippocampus"], REGIONS["cortex"], REGIONS["basal_ganglia"]):
        if not home.exists():
            continue
        with os.scandir(home) as it:
            for de in sorted(it, key=lambda e: e.name):
                if not de.name.endswith(".md"):
                    continue
                try:
                    st = de.stat()  # 目录枚举顺手给的，不是一次新 IO
                    key = de.path
                    cached = _PARSE_CACHE.get(key)
                    if cached and cached[0] == st.st_mtime_ns and cached[1] == st.st_size:
                        meta, body = cached[2]
                    else:
                        meta, body = _split_frontmatter(
                            pathlib.Path(de.path).read_text(encoding="utf-8"))
                        _PARSE_CACHE[key] = (st.st_mtime_ns, st.st_size, (meta, body))
                    out.append((meta, body, pathlib.Path(de.path)))
                except ValueError:
                    continue  # 非条目文件（比如五件套）不当条目看
    return out


def archive_entries() -> list[tuple[dict, str, pathlib.Path]]:
    out = []
    if ARCHIVE_DIR.exists():
        for md in sorted(ARCHIVE_DIR.glob("*.md")):
            try:
                out.append((*_split_frontmatter(md.read_text(encoding="utf-8")), md))
            except ValueError:
                continue
    return out


# ---------- 审计流水（治理不变量 4：流水 + before/after 快照）----------

def audit(action: str, entry_id: str, detail: str = "", snapshot_text: str | None = None,
          after_text: str | None = None) -> None:
    """每一步都留脚印。before 快照 = 改动前的原文，回滚的救命绳；
    after 快照 = 改动后的原文（Phase 2 补，前后都拴绳才叫审计）。"""
    import json
    AUDIT_DIR.mkdir(parents=True, exist_ok=True)
    SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
    ts = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    snap_name = ""
    if snapshot_text is not None:
        snap_name = f"{ts}-{entry_id}.md"
        (SNAPSHOT_DIR / snap_name).write_text(snapshot_text, encoding="utf-8")
    after_name = ""
    if after_text is not None:
        after_name = f"{ts}-{entry_id}-after.md"
        (SNAPSHOT_DIR / after_name).write_text(after_text, encoding="utf-8")
    record = {"ts": ts, "action": action, "id": entry_id, "detail": detail,
              "snapshot": snap_name or None, "after": after_name or None}
    with (AUDIT_DIR / "audit.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def rollback(entry_id: str) -> str:
    """break-glass 回滚：把条目恢复到最近一次改动前的 before 快照。
    只修完整性，不翻日记——回滚动作本身也入审计（before=回滚前的状态）。
    快照抓绳找不到就明说，绝不用猜的。"""
    import json
    log = AUDIT_DIR / "audit.jsonl"
    if not log.exists():
        raise KeyError("审计流水为空，无绳可抓。")
    snap_name = ""
    for line in reversed(log.read_text(encoding="utf-8").splitlines()):
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        if rec.get("id") == entry_id and rec.get("snapshot"):
            snap_name = rec["snapshot"]
            break
    if not snap_name:
        raise KeyError(f"{entry_id} 没有可用的 before 快照，回滚无绳。")
    text = (SNAPSHOT_DIR / snap_name).read_text(encoding="utf-8")
    meta, _body = _split_frontmatter(text)
    home = REGIONS.get(meta.get("region", "hippocampus"), REGIONS["hippocampus"])
    dest = home / f"{entry_id}.md"
    before = dest.read_text(encoding="utf-8") if dest.exists() else None
    # 同 id 若在归档区留了影分身，恢复回家就把它收走（影分身=重复指纹，属完整性问题）
    ghost = ARCHIVE_DIR / f"{entry_id}.md"
    removed_ghost = False
    if ghost.exists() and dest != ghost:
        ghost.unlink()
        removed_ghost = True
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(text, encoding="utf-8")
    audit("rollback", entry_id,
          f"恢复自快照 {snap_name}" + ("；收走归档影分身" if removed_ghost else ""),
          snapshot_text=before, after_text=text)
    return f"{entry_id} 已回滚到快照 {snap_name} 。"
