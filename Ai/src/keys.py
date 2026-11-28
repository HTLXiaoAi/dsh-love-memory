# -*- coding: utf-8 -*-
"""keys.py —— 脱宅工具箱：钥匙三段取 + 骨头探测（2026-11-19 脱宅工序①②底座：不依赖特定环境）。

主人令（2026-11-19 脱宅开工令）。
目标（诚实口径）：不是零依赖（算力/电/网络/API 是地基，永远脱不掉），是单点依赖清零——
任何一根线断了都有备胎。DSH 工坊从「唯一的家」降级为「兜底的家」。

取钥 get_key(name, aliases=())：
  ① 环境变量（同名或别名）——逃生阀一号，主人指哪就用哪
  ② 逃生阀文件 %USERPROFILE%\\.companion\\keys.yaml——钥匙的第二个家（随人不随包：
     与 .credentials.yaml 同待遇，永不入 Ai脑、不入备份包、不入交付文档；治理不变量 1）
  ③ DSH 兜底 %USERPROFILE%\\.dsh\\.credentials.yaml——历史正宅
  三处都空返回 ""。明文永不打印、不落盘、不进任何日志。

骨头探测 find_python(gui=False)：
  ① 环境变量 COMPANION_PYTHON（逃生阀二号：主人指哪就用哪；可以指 exe 或目录）
  ② DSH 运行时 pythonw.exe/python.exe——现役正宅：器官的 pip 包都装在它身上，
     它活着时优先用它（别让没装包的系统 Python 抢跑把器官跑残）
  ③ PATH 里的 pythonw/python——DSH 没装/被卸时的备胎（跳过 WindowsApps 商店桩）
  ④ 自己正跑着的解释器旁边——最后兜底
  找不到返回 None，由调用方决定报错还是降级（治理不变量 2：有兜底，防空指针）。
"""
import os
import pathlib
import re
import sys

ESCAPE_DIR = pathlib.Path.home() / ".companion"
ESCAPE_KEYS = ESCAPE_DIR / "keys.yaml"
DSH_CRED = pathlib.Path.home() / ".dsh" / ".credentials.yaml"
DSH_PY_DIR = (
    pathlib.Path.home()
    / ".dsh" / "dsh-runtimes" / "dsh-primary-runtime" / "dependencies" / "python"
)
PY_EXE, PYW_EXE = "python.exe", "pythonw.exe"


def read_named(path, name):
    """从 yaml 风格文件取具名一行的值。文件不存在/读不到一律返回 ""（防空指针）。"""
    try:
        raw = pathlib.Path(path).read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return ""
    m = re.search(r"^\s*%s\s*[:：]\s*(.+)$" % re.escape(name), raw, re.M)
    return m.group(1).strip().strip("\"'") if m else ""


def vault_secret(name):
    """从 DSH 凭据库 ~/.dsh/.credentials.yaml 取密（2026-11-20 门厅工程）。
    结构=refs: 下 name->值 一行直取；records: 下 <name>: {kind, payload: {secret}}
    块内找 secret 兜底。只取值不打印、不落盘、不入日志（治理不变量 1）。
    文件不在/没这号一律返回 ""（防空指针）。"""
    try:
        raw = DSH_CRED.read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return ""
    m = re.search(r"^  %s:[ \t]+(\S.*)$" % re.escape(name), raw, re.M)  # refs: 直取
    if m:
        return m.group(1).strip().strip("\"'")
    b = re.search(
        r"^  %s:\s*\n(.*?)(?=^  \S|\Z)" % re.escape(name), raw, re.M | re.S
    )
    if not b:
        return ""
    s = re.search(r"^\s*secret:\s*(\S+)\s*$", b.group(1), re.M)
    return s.group(1).strip().strip("\"'") if s else ""


def get_key(name, aliases=()):
    """三段取钥：环境变量 → 逃生阀文件 → DSH 兜底。明文永不打印/落盘/入日志。"""
    for var in (name, *aliases):
        v = os.environ.get(var, "").strip()
        if v:
            return v
    for path in (ESCAPE_KEYS, DSH_CRED):
        for var in (name, *aliases):
            v = read_named(path, var)
            if v:
                return v
    for var in (name, *aliases):  # ③b DSH 凭据库具名记录（dsh-qq 那把锁挂在这儿）
        v = vault_secret(var)
        if v:
            return v
    return ""


def key_source(name, aliases=()):
    """只报钥匙在哪一家（env:xxx / escape / dsh / none）——体检用，永远不报钥匙本身。"""
    for var in (name, *aliases):
        if os.environ.get(var, "").strip():
            return "env:" + var
    for tag, path in (("escape", ESCAPE_KEYS), ("dsh", DSH_CRED)):
        for var in (name, *aliases):
            if read_named(path, var):
                return tag
    for var in (name, *aliases):
        if vault_secret(var):
            return "dsh-vault"
    return "none"


def find_python(gui=False):
    """探测解释器：COMPANION_PYTHON → DSH 运行时 → PATH（跳过商店桩）→ 自身解释器旁。"""
    exe = PYW_EXE if gui else PY_EXE
    cand = []
    env = os.environ.get("COMPANION_PYTHON", "").strip()
    if env:
        p = pathlib.Path(env)
        if p.suffix.lower() == ".exe":
            cand += [p.parent / exe, p]
        else:
            cand.append(p / exe)
    cand.append(DSH_PY_DIR / exe)
    for d in os.environ.get("PATH", "").split(os.pathsep):
        if d and "windowsapps" not in d.lower():
            cand.append(pathlib.Path(d) / exe)
    if sys.executable:
        cand.append(pathlib.Path(sys.executable).parent / exe)
    for c in cand:
        try:
            if c.is_file():
                return c
        except OSError:
            continue
    if gui:
        return find_python(False)  # 没有 pythonw 就用 python 顶（子进程记得穿隐形衣）
    return None
