# -*- coding: utf-8 -*-
"""测试残渣收场：source=verify-* 或正文带样本标记的活跃条目，love.forget 归档出主脑。
归档不硬删（公理一），--dry-run 只报账。"""
import argparse
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))
sys.stdout.reconfigure(encoding="utf-8")

import hippocampus
import love

ap = argparse.ArgumentParser()
ap.add_argument("--dry-run", action="store_true")
args = ap.parse_args()

MARKS = ("稳态样本", "回滚样本", "渐进披露样本", "隔离样本", "睡眠样本", "联想样本")
# 「」引号里的标记名是记述不是样本（2026-11-16 误伤教训：073/074 记账矿渣时
# 提到「睡眠样本A」一词就被误归档，已回滚接回）——真渣是行首裸标记「睡眠样本A：」。
MARK_RE = re.compile("|".join(f"(?<!「){re.escape(k)}" for k in MARKS))
residue = [m["id"] for m, b, _p in hippocampus.all_entries()
           if (m.get("source") or "").startswith(("verify-", "probe-"))
           or MARK_RE.search(b)]
print(f"残渣 {len(residue)} 条")
for eid in residue:
    if args.dry_run:
        print(f"  [dry] {eid}")
    else:
        print(f"  归档 {eid} -> {love.forget(eid)}")
print("收场完成（归档可移回，没删任何东西）" if not args.dry_run else "（dry-run 未动手）")
