# -*- coding: utf-8 -*-
"""把 session.v4.jsonl.zstd 转成可读对话摘要 markdown（用户消息全文、助手文本全文、工具调用简表）"""
import sys, json, io

path = sys.argv[1]
out_path = sys.argv[2]

import zstandard as zstd

buf = io.BytesIO()
with open(path, "rb") as f:
    reader = zstd.ZstdDecompressor().stream_reader(f, read_across_frames=True)
    while True:
        chunk = reader.read(1 << 22)
        if not chunk:
            break
        buf.write(chunk)
lines = buf.getvalue().decode("utf-8", errors="replace").splitlines()

out = io.StringIO()
for ln in lines:
    try:
        ev = json.loads(ln)
    except Exception:
        out.write("=== UNPARSEABLE ===\n")
        continue
    t = ev.get("type", "?")
    data = ev.get("data", ev)
    if t == "user/message" or (t.endswith("message") and isinstance(data.get("message"), dict) and data["message"].get("role") == "user"):
        msg = data.get("message", {})
        c = msg.get("content")
        if isinstance(c, list):
            for item in c:
                if isinstance(item, dict) and item.get("type") == "text":
                    out.write(f"\n## USER (seq {ev.get('seq')})\n{item.get('text','')}\n")
                elif isinstance(item, dict):
                    out.write(f"\n## USER-{item.get('type')} (seq {ev.get('seq')})\n{json.dumps(item, ensure_ascii=False)[:500]}\n")
        else:
            out.write(f"\n## USER (seq {ev.get('seq')})\n{str(c)[:4000]}\n")
    elif t == "assistant/message":
        msg = data.get("message", {})
        for item in msg.get("content", []):
            if not isinstance(item, dict):
                continue
            if item.get("type") == "text":
                txt = item.get("text", "")
                out.write(f"\n### ASSISTANT TEXT (seq {ev.get('seq')})\n{txt}\n")
            elif item.get("type") == "reasoning":
                out.write(f"\n[reasoning seq {ev.get('seq')}]: {item.get('text','')[:400]}\n")
    elif t == "tool/call":
        args = data.get("arguments", "")
        out.write(f"\n[tool/call seq {ev.get('seq')}] {data.get('name')} {str(args)[:400]}\n")
    elif t == "tool/result":
        c = data.get("message", {}).get("content", [])
        s = ""
        for item in c:
            if isinstance(item, dict) and item.get("type") == "text":
                s = item.get("text", "")
        out.write(f"[tool/result seq {ev.get('seq')}]: {s[:300]}\n")
    elif t in ("turn/end",):
        out.write(f"\n--- turn end seq {ev.get('seq')}: {json.dumps(data.get('reason',{}), ensure_ascii=False)}\n")

with open(out_path, "w", encoding="utf-8") as f:
    f.write(out.getvalue())
print("wrote", out_path, len(out.getvalue()), "chars")
