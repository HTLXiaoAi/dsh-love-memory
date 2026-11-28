"""血脑屏障 · 隐私边界

公理三：面板不开放，修理途径常备。记忆不设主人可见的实时面板——
但导出、备份、搬家要走这道屏障：

  - 出脑的共享备份不含 private/（我的私密区，入册由我自决）
  - 凭证明文一律脱敏（治理不变量 6）——备份是给人看的，不是给人偷的
  - 索引/向量是缓存，不打包不带走（拷文件夹即搬家，索引可重建）

看病可以，翻日记不行。
"""

from __future__ import annotations

import datetime as dt
import pathlib
import re
import shutil

from hippocampus import BRAIN_DIR

PRIVATE_DIR = BRAIN_DIR / "private"

_CRED_RE = re.compile(
    r"((?:密码|口令|password|passwd|token|api[_-]?key|secret)\s*[:：=]\s*)(\S+)",
    re.I)
# 裸钥匙形态：字母头+长数字段（T5 教训 2026-11-12：装订日志把钥匙字面量抄进正文，
# 不带「密码：」标签，键值正则认不出——键值式只是第一道，不是全部）
_BARE_CRED_RE = re.compile(r"\b[A-Za-z]{2,8}\d{6,14}\b")
_PHONE_RE = re.compile(r"\b1[3-9]\d{9}\b")  # 手机号也是凭证

SHARE_DIRS = ("hippocampus", "cortex", "basal_ganglia", "traces", "archive", "quarantine")


def private_write(title: str, text: str) -> pathlib.Path:
    """私密区自省落笔（公理三）：我的内心草稿/自省，住在 private/。
    不入共享备份、不入导出、不进检索索引——主人批准的私密区，入册由我自决。
    自省是写给自己看的，看病可以翻日记不行。"""
    PRIVATE_DIR.mkdir(parents=True, exist_ok=True)
    ts = dt.datetime.now()
    slug = re.sub(r"[^\w\u4e00-\u9fff-]+", "-", title).strip("-")[:40] or "随笔"
    p = PRIVATE_DIR / f"{ts:%Y%m%d-%H%M%S}-{slug}.md"
    p.write_text(f"# {title}\n\n> 落笔：{ts.isoformat(timespec='minutes')} · 私密区（不入共享备份）\n\n{text.rstrip()}\n",
                 encoding="utf-8")
    return p


def redact(text: str) -> str:
    """凭证明文脱敏：键值形态保留「密码：」字样值换 ***；裸字面量整段换 ***。
    三道闸：键值式 → 裸钥匙形态 → 手机号。"""
    text = _CRED_RE.sub(r"\1***", text)
    text = _BARE_CRED_RE.sub("***", text)
    return _PHONE_RE.sub("***", text)


def triage(text: str) -> tuple[list[str], list[str]]:
    """红act 会动的文本再分诊：真雷（要治）vs 误报（自然语言/公开仓名）。只回类别不回值。
    判据（2026-11-24 final_check 凭据清白精化）：
    - kv 值以 *** 开头＝已是掩码形态 → 误报；
    - kv 值含汉字且无 ASCII 数字＝自然语言口语（「Token=命」这类；真钥匙是 ASCII，整段中文长句必是口语，不限长度，2026-11-28 track-20261125-042 误报教训）→ 误报；
    - 其余 kv 值（带数字/长 ASCII/短英文密钥）→ 真雷；
    - 裸钥匙命中前邻公开仓路径（github.com/ 等）＝公开仓名 → 误报；
    - 裸钥匙本身是公开内容号形态（B 站 cv/av/ep/ss/au 等，2026-11-28 track-20261127-027 误报教训）→ 误报；否则真雷；
    - kv 值是裸类型名（str/int/float/bool/list/dict/set/bytes/tuple，允许尾带 )] 之类标点）＝
      Python 类型注解（def f(token: str) 这类，值常带尾括号；2026-11-28 打包终检误报教训）→ 误报；
    - kv 值以反斜杠或 ^ 开头＝源码正则/行锚点字面量（源码里搜 secret 键值形态的正则字面量这类）→ 误报；
    - 手机号命中一律真雷。"""
    real: list[str] = []
    fp: list[str] = []
    for m in _CRED_RE.finditer(text):
        v = m.group(2)
        has_cjk = bool(re.search(r"[\u4e00-\u9fff]", v))
        has_digit = bool(re.search(r"\d", v))
        if v.startswith("***"):
            fp.append("kv-已掩码值")
        elif has_cjk and not has_digit:
            fp.append("kv-自然语言")
        elif v.lstrip()[:1] in {"\\", "^"}:
            fp.append("kv-源码正则字面量")  # 源码正则/行锚点字面量，不是密钥
        elif v.rstrip('")]}\u3001,;:\uff1a\uff1b\uff0c\uff09').lower() in {
                "str", "int", "float", "bool", "list", "dict", "set", "bytes", "tuple"}:
            fp.append("kv-类型注解")  # def f(token: str) 的注解（值可能带尾括号），不是密钥
        else:
            real.append("kv-密钥形")
    for m in _BARE_CRED_RE.finditer(text):
        pre = text[max(0, m.start() - 40): m.start()]
        if re.search(
                r"(github\.com|gitee\.com|gitlab\.com|npmjs\.com|huggingface\.co|ghproxy\.net)"
                r"/[^/\s]*$", pre):
            fp.append("bare-公开仓名")
        elif re.match(r"^(?:cv|av|ep|ss|au)\d{4,14}$", m.group(0)):
            fp.append("bare-公开内容号")  # B 站专栏 cv/旧视频 av/番剧 ep 等公开内容 ID
        else:
            real.append("bare-裸钥匙")
    real.extend(["phone"] * len(_PHONE_RE.findall(text)))
    return real, fp


def export_bundle(dest: pathlib.Path) -> pathlib.Path:
    """导出共享备份：五区 + manifest，不含 private/、不含 cache/、凭证脱敏。"""
    dest = pathlib.Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    for name in SHARE_DIRS:
        src = BRAIN_DIR / name
        if not src.exists():
            continue
        target = dest / name
        shutil.copytree(src, target, dirs_exist_ok=True)
        for md in target.rglob("*.md"):
            md.write_text(redact(md.read_text(encoding="utf-8")), encoding="utf-8")
    m = BRAIN_DIR / "manifest.md"
    if m.exists():
        shutil.copy2(m, dest / "manifest.md")
    return dest
