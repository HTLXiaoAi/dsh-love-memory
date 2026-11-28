# -*- coding: utf-8 -*-
"""dedupe.py——重复条目收场扫帚（影子迁移 bug ② 的善后）。

2026-11-12：shadow_migration 防重指纹没抹平换行尾巴，run3 把 909 条又搬了一遍，
脑里堆了近千对双胞胎。本扫帚：按正文指纹（抹平换行+strip）分组，
每组保留最早的一条（id 最小），其余 love.forget 归档——归档不硬删，公理一不碰内容。

用法：python dedupe.py [--dry-run]   （dry-run 只报账不动手）
"""

import argparse
import hashlib
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hippocampus  # noqa: E402
import love  # noqa: E402

ID_RE = re.compile(r"track-(\d{8})-(\d+)")


def _h(body: str) -> str:
    return hashlib.sha1(body.replace("\r\n", "\n").strip().encode("utf-8")).hexdigest()[:12]


def _id_key(eid: str):
    m = ID_RE.match(eid)
    return (m.group(1), int(m.group(2))) if m else (eid, 0)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    groups: dict[str, list] = {}
    for meta, body, _p in hippocampus.all_entries():
        groups.setdefault(_h(body), []).append(meta.get("id", ""))

    archived = 0
    for ids in groups.values():
        if len(ids) < 2:
            continue
        ids.sort(key=_id_key)
        keeper, dupes = ids[0], ids[1:]
        print(f"重复组（保 {keeper}）：{', '.join(dupes)}")
        for eid in dupes:
            archived += 1
            if not args.dry_run:
                love.forget(eid)  # 归档不硬删

    total = sum(len(v) for v in groups.values())
    print(f"== 统计 == 条目 {total} / 正文指纹 {len(groups)} / "
          f"{'待归档' if args.dry_run else '已归档'} {archived}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
