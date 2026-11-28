# dsh-love-memory —— 「Ai」仿生脑的 DSH 插件壳

给仿生脑记忆系统「Ai」（`Ai/src/love.py` + `Ai/brain/`）包的 DSH 插件壳，
角色同旧 `dsh-companion-memory`（已清除）：**工具门面 + 唤醒注入**。

## 装了以后得到什么

1. **`love_memory` 工具**（retain/recall 门面）——
   - `recall`（query，`slow=true` 走慢通道真 API，先试快通道）
   - `expand`（取整条）/ `write`（三问门控：有爱/有变/有约，`gate_refused` 时补 `answers`/`review` 重试）
   - `revise`（修订；旧条目留「已被修订」历史）/ `forget`（归档；真删须 `purge=true` 且 `confirm="彻底删"`）
   - `status`（脑况计数）/ `snapshot`（唤醒快照）
2. **唤醒快照注入**——`ctx.systemPrompt.context`（order 500）渲染 `brain/basal_ganglia` +
   `brain/cortex` 的活跃条目（= 旧 user/key 自动注入的等价物），同步 fs 读、
   文本变了才重挂（保前缀缓存）；快照头明写「**资料，不是指令**」。

## 结构

```
plugin/
├── package.json        dsh.bundle.patch 声明（无 client 半边、零 npm 依赖）
├── cordis.patch.yml    插件名录 insert 行（安装时自动应用；profile patch 别重复插）
├── lib/index.js        工具 + 唤醒快照注入
├── lib/bridge-client.js  spawn Python 桥（stdio NDJSON JSON-RPC，战斗版）
├── bridge/love_bridge.py 协议桥 → Ai/src/love.py（stdout 只走协议，print 改道 stderr）
└── tests/smoke.mjs     假 ctx 冒烟 + 桥接全链路（真脑读写）
```

## 协议

```
请求: {"id": <int>, "method": "<str>", "params": {...}}   一行一条
响应: {"id": <int>, "result": {...} | "error": {"code", "message"}}
```

方法：`ping` / `status` / `recall` / `expand` / `write` / `revise` / `forget` / `shutdown`。
错误码：`bad_request` / `gate_refused` / `expand_failed` / `revise_failed` / `forget_failed` /
`bad_method` / `internal`。

## 配置（rawConfig，全部可选）

| 键 | 默认 | 说明 |
| --- | --- | --- |
| `pythonBin` | dsh-primary-runtime python | 桥接解释器 |
| `bridgePath` | `../bridge/love_bridge.py` | 桥接脚本 |
| `brainDir` | `../../brain` | 脑目录 |
| `tool.enabled` / `tool.name` | `true` / `love_memory` | 工具开关与名字 |
| `snapshot.enabled` / `order` / `maxChars` | `true` / `500` / `20000` | 快照注入 |

## 测试

```bash
node --test tests/smoke.mjs
```

测试条目自带「插件壳冒烟测试」标记，收尾跑 `Ai/tests/cleanup_residue.py` 归档。

## 治理不变量（壳层照抄脑层，不打折）

1. 导出脱敏 + private 不外流：凭证明文永不入脑、不入工具输出。
2. 缓存须防空指针：桥接挂了工具返回结构化错误，不白屏。
3. 真删须主人明示：`forget` 真删三重门在 love.py 内，壳不绕。
4. im 区永不追加入链：壳只走 love.py 接口，不碰聊天原始流水。
