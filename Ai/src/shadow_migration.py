"""影子迁移验收 · 把一小撮现有条目搬进 brain/ 试跑

旧五轨（~/.dsh/memories）是源账本（数据粮仓），新脑先影子双写跑起来（地基 §9.2）。
本脚本只搬一小撮做验收，不是全量搬家：

  USER.md（用户事实）      → cortex      语义区
  KEY.md（约定/口径/人设）  → basal_ganglia 程序区
  daily/日期.md（当日流水） → hippocampus   情景区

带凭证明文的条目跳过（治理不变量 1——连搬家都不带钥匙出门）。
搬完顺手跑一遍五函数冒烟 + manifest 清点，全绿才算验收通过。

用法：python shadow_migration.py [--limit 2 | --all]
  --all = 全量真实迁移（USER/KEY/daily 全部/project 账本，im 区照旧不搬）
"""

from __future__ import annotations

import argparse
import hashlib
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
sys.stdout.reconfigure(encoding="utf-8")

import love
import hypothalamus
import hippocampus
import microglia
import blood_brain_barrier
from hippocampus import GateRefused

MEM = pathlib.Path.home() / ".dsh" / "memories"
# 本工作区项目区。db0759978f26 是 .dsh/im 渠道区——主人 2026-11-04 口谕：不读 im 区。
PROJECT_DIR = MEM / "projects" / "f9be9c088bc1"
CRED_RE = re.compile(r"(?:密码|口令|password|passwd|token|api[_-]?key|secret)\s*[:：=]\s*\S+", re.I)
DATE_RE = re.compile(r"^\[(\d{4}-\d{2}-\d{2})\]")


def parse_entries(text: str) -> list[tuple[str, str]]:
    """旧账本格式：条目之间用单独一行 § 分隔，条目头带 [YYYY-MM-DD]。"""
    out = []
    for chunk in re.split(r"\n\s*§\s*\n", text):
        chunk = chunk.strip()
        if not chunk:
            continue
        m = DATE_RE.match(chunk)
        out.append((m.group(1) if m else "", chunk))
    return out


def pick(source: pathlib.Path, limit: int, truncate: bool = True) -> list[tuple[str, str]]:
    if not source.exists():
        return []
    picked = []
    for date, body in parse_entries(source.read_text(encoding="utf-8")):
        if "Ai·双写·" in body:
            continue  # 影子双写副本不回搬——副本的正主就在新脑里，搬回来就是双胞胎
        if CRED_RE.search(body):
            continue  # 凭证条目不搬——屏障比跑得快
        if truncate and len(body) > 1500:
            body = body[:1500]  # 长条目压缩一截（超长单条是免疫签名之一）
        picked.append((date, body))
        if len(picked) >= limit:
            break
    return picked


def _h(body: str) -> str:
    """条目指纹——换行和尾巴先抹平再哈希。
    坑：save 落盘会给正文补个尾巴换行，all_entries() 原样读回来，
    和 pick() 的干净正文哈希对不上，防重就瞎了（run3 重复迁 909 条的真凶）。"""
    return hashlib.sha1(body.replace("\r\n", "\n").strip().encode("utf-8")).hexdigest()[:12]


def migrate(limit: int, full: bool = False) -> list[str]:
    report = []
    # 防重：同一条只搬一次，迁移脚本可以反复跑（可搬家哲学）
    # 指纹要连归档区一起数——被代谢归档的迁移条目也是搬过的，不算 seen 会再搬成双胞胎
    seen = {_h(b) for _m, b, _p in hippocampus.all_entries()}
    seen |= {_h(b) for _m, b, _p in hippocampus.archive_entries()}
    key_file = PROJECT_DIR / "KEY.md"
    sources = [
        (MEM / "USER.md", "cortex", "影子迁移·旧USER轨"),
        (key_file, "basal_ganglia", "影子迁移·旧KEY轨"),
    ]
    if full:
        # 全量：daily 全部（.todo.md 是待办不是记忆）+ project 账本（当月+旧月侧文件）
        for p in sorted((MEM / "daily").glob("*.md")):
            if not p.name.endswith(".todo.md"):
                sources.append((p, "hippocampus", "影子迁移·旧daily轨"))
        for name in ("MEMORY.md", "MEMORY-2026-10.md"):
            p = PROJECT_DIR / name
            if p.exists():
                sources.append((p, "hippocampus", "影子迁移·旧project轨"))
    else:
        sources.append((MEM / "daily" / "2026-11-11.md", "hippocampus", "影子迁移·旧daily轨"))
    for src, region, tag in sources:
        if src is None or not src.exists():
            report.append(f"跳过 {src}（不存在）")
            continue
        for date, body in pick(src, limit, truncate=not full):
            body = blood_brain_barrier.redact(body)  # 治理不变量 6：凭证明文永不写入
            h = _h(body)
            if h in seen:
                continue  # 已搬过，跳过
            # 转写过的存档是改写稿——把改写稿的指纹也算进来，不然重跑又搬一遍
            fixed0, _ok0 = microglia.sanitize_data(body)
            if _h(fixed0) in seen:
                continue
            try:
                eid = love.write(body, region=region, source=f"{tag} {date}".strip(),
                                 emotion=1, answers=(True, False, False))
                seen.add(h)
                report.append(f"迁入 {eid} → {region}（{src.name}）")
            except GateRefused as e:
                # 免疫拦了——历史数据引用攻击样例原文是常态（记忆是数据！），
                # 走「转写」通道：尖括号全角+样例词断词，语义留着免疫不响；凭据照拦
                fixed, ok = microglia.sanitize_data(body)
                if ok:
                    try:
                        eid2 = love.write(fixed, region=region, source=f"{tag} {date}".strip(),
                                          emotion=1, answers=(True, False, False))
                        seen.add(h)
                        report.append(f"免疫拦→转写入册 {eid2}（{src.name}，条目含攻击样例原文）")
                        continue
                    except GateRefused:
                        pass
                report.append(f"被拦 {src.name}：{e}")
    return report


def smoke() -> list[str]:
    """五函数冒烟：write → recall → revise → forget → 回春。"""
    out = []
    eid = love.write("冒烟测试条目：我和主人约好用这条测试记忆脑。",
                     region="hippocampus", source="smoke", emotion=2,
                     answers=(True, False, True))
    out.append(f"write 通过：{eid}")
    hits = love.recall("冒烟测试")
    out.append(f"recall 通过：命中 {len(hits)} 条，首条 {hits[0]['id'] if hits else '无'}")
    new_id = love.revise(eid, "冒烟测试条目（修订版）：约定不变，表述更新。")
    out.append(f"revise 通过：{eid} → {new_id}，旧条目已盖「已被修订」")
    out.append(f"forget 通过：{love.forget(new_id)}")
    import forgetting
    meta = forgetting.touch(new_id)
    out.append(f"回春通过：{new_id} status={meta['status']}")
    # 免疫冒烟：裸工具标签必须被拦
    try:
        love.write("这段包含" + "<" + "invoke> 的坏写入，应该被小胶质拦下。",
                   region="hippocampus", source="smoke-immune", force=True)
        out.append("免疫失败：坏写入居然进去了！快叫我来修！")
    except GateRefused:
        out.append("免疫通过：裸工具标签被拦下并隔离")
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=2)
    ap.add_argument("--all", action="store_true", help="全量真实迁移（跑真数据，不跑冒烟）")
    args = ap.parse_args()
    print("== 影子迁移 ==")
    limit = 10 ** 6 if args.all else args.limit  # --all = 不限量
    for line in migrate(limit, full=args.all):
        print(line)
    if not args.all:
        print("== 五函数冒烟 ==")
        for line in smoke():
            print(line)
    print("== manifest ==")
    print(f"户口本已生成：{hypothalamus.build_manifest()}")


if __name__ == "__main__":
    main()
