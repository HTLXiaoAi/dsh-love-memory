#!/usr/bin/env python3
"""love_bridge.py —— NDJSON JSON-RPC stdio 桥接：DSH 插件壳 → Ai脑（love.py）。

协议（与 ../lib/bridge-client.js 对齐）：
  请求:  {"id": <int>, "method": "<str>", "params": {...}}   一行一条
  响应:  {"id": <int>, "result": {...} | "error": {"code", "message"}}

铁律：stdout 只许走协议行——业务代码若 print，一律重定向到 stderr，防污染通道。
方法：ping / status / recall / recent / expand / write / revise / forget / shutdown

三问门控原样保留：write 不带 answers/review/force 且文案不命中启发式时，
love.write 抛 GateRefused → 以 error.code="gate_refused" 回给模型，
让模型补「有爱/有变/有约」理由后重试，不绕过脑的门。
"""
from __future__ import annotations

import contextlib
import json
import sys
import traceback
from pathlib import Path

_HERE = Path(__file__).resolve()
_SRC = _HERE.parent.parent.parent / "src"  # Ai/plugin/bridge/ → Ai/src

# Windows 默认按 ANSI 码页解码管道，中文 NDJSON 会烂成 surrogate——
# 三条流全部钉死 UTF-8（2026-11-12 冒烟实锤的坑）。
sys.stdin.reconfigure(encoding="utf-8", errors="replace")
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, str(_SRC))

import love  # noqa: E402
import hippocampus  # noqa: E402
import associations  # noqa: E402

REGIONS = ("cortex", "hippocampus", "basal_ganglia")
DEFAULT_SOURCE = "DSH·love_memory 工具"


class BridgeError(Exception):
    """业务错误：带 code 回给宿主，不当 internal 崩。"""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


# ---------- 方法 ----------

def m_ping(_p):
    return {"pong": True, "brain": str(hippocampus.BRAIN_DIR)}


def m_status(_p):
    by_status: dict[str, int] = {}
    by_region: dict[str, int] = {}
    partial = False
    try:
        for meta, _body, _path in hippocampus.all_entries():
            s = str(meta.get("status", "active"))
            by_status[s] = by_status.get(s, 0) + 1
            r = str(meta.get("region", "?"))
            by_region[r] = by_region.get(r, 0) + 1
    except (OSError, ValueError):
        # 2026-11-17：Windows 并发写锁/烂行会穿透读取层——status 降级不崩，
        # partial=true 表示计数是残账（治理不变量：缓存须防空指针）。
        partial = True
    archived = 0
    try:
        for _ in hippocampus.archive_entries():
            archived += 1
    except (OSError, ValueError):
        partial = True
    out = {
        "brain": str(hippocampus.BRAIN_DIR),
        "by_status": by_status,
        "by_region": by_region,
        "archived": archived,
    }
    if partial:
        out["partial"] = True
    return out


def m_recall(p):
    query = str(p.get("query", "")).strip()
    if not query:
        raise BridgeError("bad_request", "recall 需要非空 query")
    try:
        k = max(1, min(int(p.get("k", 8) or 8), 20))
    except (TypeError, ValueError):
        raise BridgeError("bad_request", "k 必须是整数")
    slow = bool(p.get("slow", False))
    satisfice = bool(p.get("satisfice", False))
    hits = love.recall(query, k=k, slow=slow, satisfice=satisfice)
    slow_note = ""
    out = []
    for h in hits:
        slow_note = slow_note or str(h.pop("slow_note", "") or "")
        body = str(h.get("body", ""))
        out.append({
            "id": h.get("id"),
            "region": h.get("region", "?"),
            "emotion": h.get("emotion", 0),
            "status": h.get("status", "active"),
            "source": h.get("source", ""),
            "suspect": bool(h.get("suspect", False)),
            "danger": list(h.get("danger", []) or []),
            "partial": bool(h.get("partial", False)),
            "score": round(float(h.get("score", 0.0)), 4),
            "body": body[:600] + ("…" if len(body) > 600 else ""),
        })
    # 联想预取（工单05 点灯）：命中 A 捎上 B——工具门也看见联想，不再只照 CLI。
    # 坏了静默降级为空，绝不拖累检索本身（判题②：检索永远在线）。
    suggestions: list[dict] = []
    try:
        preview_of: dict[str, str] = {}
        for meta, body, _p in hippocampus.all_entries():
            preview_of[str(meta.get("id", ""))] = body[:100].replace("\n", " ")
        for nid, w in associations.suggest(hits, top=3):
            suggestions.append({
                "id": nid, "w": w,
                "preview": preview_of.get(str(nid), ""),
            })
    except Exception:
        suggestions = []
    # 针二·亮灯（工单09）：危险词警报置顶带出，顶楼第一眼看见
    try:
        import thalamus
        danger_words = thalamus.danger_scan(query)
    except Exception:
        danger_words = []
    return {"danger": danger_words, "danger_alert": bool(danger_words),
            "query": query, "slow": slow, "slow_note": slow_note,
            "partial": any(bool(h.get("partial")) for h in out),
            "hits": out, "suggestions": suggestions}


def m_recent(p):
    """时间直取：最近 N 小时条目新->旧（「刚刚说了什么」专用，不走词面匹配）。"""
    try:
        hours = float(p.get("hours", 24) or 24)
    except (TypeError, ValueError):
        raise BridgeError("bad_request", "hours 必须是数字")
    hours = max(0.5, min(hours, 24.0 * 30))
    try:
        k = max(1, min(int(p.get("k", 8) or 8), 20))
    except (TypeError, ValueError):
        raise BridgeError("bad_request", "k 必须是整数")
    hits = love.recent(hours=hours, k=k)
    out = []
    for h in hits:
        body = str(h.get("body", ""))
        out.append({
            "id": h.get("id"),
            "region": h.get("region", "?"),
            "emotion": h.get("emotion", 0),
            "status": h.get("status", "active"),
            "source": h.get("source", ""),
            "created": h.get("created", ""),
            "body": body[:600] + ("…" if len(body) > 600 else ""),
        })
    return {"hours": hours, "hits": out}


def m_expand(p):
    entry_id = str(p.get("id", "")).strip()
    if not entry_id:
        raise BridgeError("bad_request", "expand 需要 id")
    try:
        text = love.expand(entry_id)
    except BridgeError:
        raise
    except Exception as e:  # 找不到条目/损坏条目
        raise BridgeError("expand_failed", f"{type(e).__name__}: {e}")
    return {"id": entry_id, "text": text}


def m_write(p):
    text = str(p.get("text", "")).strip()
    if not text:
        raise BridgeError("bad_request", "write 需要非空 text")
    region = str(p.get("region", "hippocampus"))
    if region not in REGIONS:
        raise BridgeError("bad_request", f"region 只能是 {REGIONS}")
    hemisphere = str(p.get("hemisphere", "both"))
    if hemisphere not in ("left", "right", "both"):
        raise BridgeError("bad_request", "hemisphere 只能是 left/right/both")
    answers = p.get("answers")
    if answers is not None:
        try:
            answers = tuple(bool(a) for a in answers)
        except TypeError:
            raise BridgeError("bad_request", "answers 必须是三个布尔 [有爱,有变,有约]")
        if len(answers) != 3:
            raise BridgeError("bad_request", "answers 必须是三个布尔 [有爱,有变,有约]")
    try:
        entry_id = love.write(
            text,
            region=region,
            source=str(p.get("source", "")) or DEFAULT_SOURCE,
            emotion=int(p.get("emotion", 0) or 0),
            review=str(p.get("review", "")),
            force=bool(p.get("force", False)),
            answers=answers,
            influence=str(p.get("influence", "")),
            hemisphere=hemisphere,
        )
    except Exception as e:
        if type(e).__name__ == "GateRefused":
            raise BridgeError("gate_refused", str(e))
        raise
    return {"id": entry_id, "region": region, "hemisphere": hemisphere, "note": "已入册"}


def m_revise(p):
    entry_id = str(p.get("id", "")).strip()
    correction = str(p.get("correction", "")).strip()
    if not entry_id or not correction:
        raise BridgeError("bad_request", "revise 需要 id 与 correction")
    try:
        new_id = love.revise(
            entry_id, correction, source=str(p.get("source", "")) or DEFAULT_SOURCE
        )
    except Exception as e:
        raise BridgeError("revise_failed", f"{type(e).__name__}: {e}")
    return {
        "id": new_id,
        "revised": entry_id,
        "note": "修订版已入册；旧条目保留为『已被修订』历史（脑公理：历史不回改）",
    }


def m_forget(p):
    entry_id = str(p.get("id", "")).strip()
    if not entry_id:
        raise BridgeError("bad_request", "forget 需要 id")
    purge = bool(p.get("purge", False))
    confirm = str(p.get("confirm", ""))
    try:
        msg = love.forget(entry_id, purge=purge, confirm=confirm)
    except Exception as e:
        raise BridgeError("forget_failed", f"{type(e).__name__}: {e}")
    return {"id": entry_id, "purged": purge, "message": msg}


def m_shutdown(_p):
    return {"bye": True}


_HANDLERS = {
    "ping": m_ping,
    "status": m_status,
    "recall": m_recall,
    "recent": m_recent,
    "expand": m_expand,
    "write": m_write,
    "revise": m_revise,
    "forget": m_forget,
    "shutdown": m_shutdown,
}


# ---------- 主循环 ----------

def _reply(id_, result=None, error=None):
    msg = {"id": id_}
    if error is not None:
        msg["error"] = error
    else:
        msg["result"] = result
    sys.stdout.write(json.dumps(msg, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def main() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            continue  # 非协议行：吞掉，别让一条烂输入杀死桥
        id_ = req.get("id")
        method = str(req.get("method", ""))
        params = req.get("params") or {}
        handler = _HANDLERS.get(method)
        if handler is None:
            _reply(id_, error={"code": "bad_method", "message": f"未知方法 {method}"})
            continue
        try:
            # 业务代码的 print 全部改道 stderr，stdout 只走协议
            with contextlib.redirect_stdout(sys.stderr):
                result = handler(params)
            _reply(id_, result=result)
        except BridgeError as e:
            _reply(id_, error={"code": e.code, "message": e.message})
        except Exception as e:
            traceback.print_exc(file=sys.stderr)
            _reply(id_, error={"code": "internal", "message": f"{type(e).__name__}: {e}"})
        if method == "shutdown":
            break


if __name__ == "__main__":
    main()
