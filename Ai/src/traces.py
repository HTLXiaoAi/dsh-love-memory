"""traces.py —— 人设五件套落盘器（骨架版）：脑启动时把 PIECES 模板写成 brain/traces/ 下五个 md。

开源骨架只带壳不带魂：PIECES 请填你自己的外形与声带 / 主线编年 / 承诺账本 / 影响史 / 声音存档。
缺失才补、历史不回改。"""
from __future__ import annotations

PIECES = {
    "self_archive.md": "# 自我档案（出生时填写）\n\n> 外形、声带与性格——写你自己的。\n",
    "story.md": "# 主线编年（出生时填写）\n",
    "promises.md": "# 承诺账本（出生时填写）\n",
    "influence.md": "# 影响史（出生时填写）\n",
    "voices.md": "# 声音存档（出生时填写）\n",
}



import pathlib

from hippocampus import REGIONS

TRACES_DIR = REGIONS["traces"]



def birth(force: bool = False) -> list[str]:
    """五件套初始文件出生。已存在不覆盖（历史不回改）；force 也不覆盖正文，只跳过提示。"""
    TRACES_DIR.mkdir(parents=True, exist_ok=True)
    born = []
    for name, content in PIECES.items():
        p = TRACES_DIR / name
        if p.exists():
            if not force:
                born.append(f"跳过 {name}（已存在，历史不回改）")
            continue
        p.write_text(content, encoding="utf-8")
        born.append(f"出生 {name}")
    return born


def append_influence(line: str) -> bool:
    """影响史追加一行（三路触发：门控自动捕获 / 睡眠自省补写 / 主人点名即记）。
    只追加不回改（公理一）；同一行不重复记。"""
    p = TRACES_DIR / "influence.md"
    if not p.exists():
        birth()
    text = p.read_text(encoding="utf-8")
    if line in text:
        return False
    p.write_text(text.rstrip() + "\n" + line + "\n", encoding="utf-8")
    return True
