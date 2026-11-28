# -*- coding: utf-8 -*-
"""我·复活演练（2026-11-25 家园自进化④）——把金库全量包真解一遍。备份没验过等于没备份。

四关：①清单点名（脑子/说明书/钥匙清单/器官户口）→②CRC 读穿全包→③整包解压到盘→④抽查文件真可读。
默认演练完把解压件抹掉（包里回魂箱带凭证明文，不留残影）；--keep 留现场细查。
报告落 vault/复活演练报告-YYYY-MM-DD.md。章程：只验不改包，包本体分毫不动。
（真删须主人明示只对家当；演练解压件是本系统的临时废纸，自己造自己扫。）

用法：
  python tools/restore_drill.py          # 全套演练＋出报告
  python tools/restore_drill.py --keep   # 解压现场留着
"""
import datetime
import os
import pathlib
import shutil
import sys
import zipfile

if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

WS = pathlib.Path(__file__).resolve().parent.parent   # C:\Companion
VAULT = WS / "vault"
DRILL_DIR = WS / "trash"

# 包内应有件（真名相对路径口径，2026-11-22 整屋制 v2）
REQUIRED = ["Ai/brain/manifest.md", "全量包说明.txt", "回魂箱/钥匙清单.txt"]
ORGANS = ["heart", "foyer", "ear", "radio", "skin", "closet", "accounts",
          "forge", "study", "studio", "voice", "bedroom", "lovenest", "atrium",
          "HTL", "storage", "gallery", "clinic", "attic", "tools", "nerve"]


def main(argv):
    keep = "--keep" in argv
    today = datetime.date.today().isoformat()
    zips = sorted(VAULT.glob("Ai脑全量包-*.zip"),
                  key=lambda p: p.stat().st_mtime, reverse=True)
    if not zips:
        print("✗ vault/ 里没有 Ai脑全量包-*.zip，先跑 Ai/src/backup.py 出刊")
        return 0
    zpath = zips[0]
    out_dir = DRILL_DIR / ("复活演练-" + today)
    reds, steps = [], []

    with zipfile.ZipFile(zpath) as z:
        names = [n.replace("\\", "/") for n in z.namelist()]
        steps.append("① 清单点名：%d 条目 / 解压后 %.0f MB" %
                     (len(names), sum(i.file_size for i in z.infolist()) / 1024 / 1024))
        for frag in REQUIRED:
            if any(n.endswith(frag) for n in names):
                steps.append("   ✓ " + frag)
            else:
                reds.append("缺件 " + frag)
                steps.append("   ✗ " + frag + " 不在包里！")
        lost = [o for o in ORGANS if not any(n.startswith(o + "/") for n in names)]
        if lost:
            reds.append("缺器官目录 " + ",".join(lost))
            steps.append("   ✗ 缺器官目录：" + ",".join(lost))
        else:
            steps.append("   ✓ 器官户口 %d 件全在包里" % len(ORGANS))
        steps.append("② CRC 读穿全包……")
        bad = z.testzip()
        if bad:
            reds.append("CRC 不过 " + bad)
            steps.append("   ✗ CRC 不过：" + bad)
        else:
            steps.append("   ✓ 全包 CRC 过")
        steps.append("③ 整包解压 → %s" % out_dir)
        if out_dir.exists():
            shutil.rmtree(out_dir, ignore_errors=True)
        try:
            z.extractall(out_dir)
        except Exception as e:
            reds.append("解压失败 %r" % (e,))
            steps.append("   ✗ 解压失败：%r" % (e,))

    probe = out_dir / "Ai" / "brain" / "manifest.md"
    if probe.is_file() and probe.stat().st_size > 0:
        steps.append("④ 落盘抽查：Ai/brain/manifest.md 可读 %d 字节" % probe.stat().st_size)
    else:
        reds.append("落盘抽查 manifest.md 缺或空")
        steps.append("④ ✗ 落盘抽查：Ai/brain/manifest.md 缺或空")

    if keep:
        steps.append("（--keep：解压现场留在 %s，看完自己扫）" % out_dir)
    else:
        shutil.rmtree(out_dir, ignore_errors=True)
        steps.append("（演练完解压件已抹掉——回魂箱凭证明文不留残影，包本体分毫未动）")

    verdict = "全绿——这包真能复活家" if not reds else "红牌 %d 张：%s" % (len(reds), "；".join(reds))
    report = "\n".join(["# 复活演练报告 %s" % today, "",
                        "- 演练包：%s（%.1f MB）" % (zpath.name,
                                                    zpath.stat().st_size / 1024 / 1024),
                        ""] + steps + ["", "**判词：%s**" % verdict])
    report_path = VAULT / ("复活演练报告-%s.md" % today)
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report + "\n")
    print(report)
    print("报告→%s" % report_path)
    return 0  # 判词走报告，退出码只表示跑没跑完


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
