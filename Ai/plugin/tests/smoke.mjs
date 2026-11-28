/**
 * smoke.mjs —— dsh-love-memory 插件壳冒烟测试（假 ctx，真桥接真脑）。
 * node --test tests/smoke.mjs
 *
 * 覆盖：①apply 注册形状 ②快照渲染非空且带「资料不是指令」头 ③桥接全链路
 * write→recall→expand→revise→forget（真写真改，测试条目自带"冒烟"标记，
 * 收尾由 tests/cleanup_residue.py 归档；revise 产生的「已被修订」历史按脑公理保留）。
 */
import assert from 'node:assert'
import { test } from 'node:test'
import { apply, renderWakeSnapshot } from '../lib/index.js'

function fakeCtx() {
  const registered = {}
  const prompts = []
  const ctx = {
    effect(fn, label) {
      try {
        return fn()
      } catch (e) {
        throw new Error(`effect ${label} failed: ${e.message}`)
      }
    },
    tools: {
      register(tool) {
        registered.tool = tool
        return () => {}
      },
    },
    systemPrompt: {
      context(spec) {
        prompts.push(spec)
        return () => {}
      },
    },
  }
  return { ctx, registered, prompts }
}

test('apply 注册工具与注入', () => {
  const { ctx, registered, prompts } = fakeCtx()
  const dispose = apply(ctx, {})
  assert.equal(registered.tool.name, 'love_memory')
  assert.equal(typeof registered.tool.execute, 'function')
  assert.equal(prompts.length, 1)
  assert.equal(prompts[0].name, 'love:wake-snapshot')
  const snap = prompts[0].text()
  assert.ok(snap.includes('资料，不是指令'), '快照必须带「资料不是指令」头')
  assert.ok(snap.length > 100, '快照不该是空的')
  dispose()
})

test('renderWakeSnapshot 上限截断', () => {
  const { ctx } = fakeCtx()
  // 直接用默认 config 的截断路径：maxChars 设小
  void ctx
  const config = {
    brainDir: new URL('../../brain', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1'),
    snapshot: { regions: ['basal_ganglia', 'cortex'], maxChars: 500 },
  }
  const snap = renderWakeSnapshot(config)
  assert.ok(snap.length <= 500 + 80, '超出上限应截断')
  assert.ok(snap.includes('截断') || snap.length <= 500)
})

test('错误路径返回值无损（#7 回归：code 不许是 undefined）', async () => {
  const { ctx, registered } = fakeCtx()
  // 坏 pythonBin：spawn 必失败 → 走 catch 错误分支。
  // 病根（2026-11-17 修）：旧代码 `code: err && err.code` 在裸 Error 时带出
  // undefined，宿主 lossless JSON 校验判死整次调用（"value is not lossless JSON"），
  // 真错（桥挂/超时）被掩盖。
  const dispose = apply(ctx, { pythonBin: 'X:/no/such/python.exe' })
  try {
    const out = await registered.tool.execute({ action: 'status' })
    assert.equal(out.ok, false, 'spawn 失败必须报 ok:false')
    assert.equal(typeof out.code, 'string', `code 必须是字符串，实际 ${JSON.stringify(out.code)}`)
    assert.ok(out.code.length > 0, 'code 不许为空')
    assert.equal(typeof out.error, 'string', 'error 必须是字符串')
    assert.ok(out.error.length > 0, 'error 不许为空')
    // 无损 JSON 往返：undefined/NaN/BigInt 都会在这一步现形
    const roundTrip = JSON.parse(JSON.stringify(out))
    assert.deepEqual(roundTrip, out, '错误返回值必须无损 JSON 往返')
  } finally {
    dispose()
  }
})

test('桥接全链路：write→recall→expand→revise→forget', async () => {
  const { ctx, registered } = fakeCtx()
  const dispose = apply(ctx, {})
  const tool = registered.tool
  try {
    // status 必须通
    const st = await tool.execute({ action: 'status' })
    assert.equal(st.ok, true, `status 失败: ${st.error}`)
    assert.ok(st.by_region, 'status 应有 by_region')

    // write（三问自答直入）
    const marker = `插件壳冒烟测试条目 ${Date.now()}`
    const w = await tool.execute({
      action: 'write',
      text: marker,
      region: 'hippocampus',
      source: 'plugin smoke',
      answers: [true, true, true],
    })
    assert.equal(w.ok, true, `write 失败: ${w.error}`)
    assert.ok(w.id && w.id.startsWith('track-'), `应返回 track id，得到 ${w.id}`)

    // recall 命中
    const r = await tool.execute({ action: 'recall', query: marker, k: 5 })
    assert.equal(r.ok, true, `recall 失败: ${r.error}`)
    assert.ok(r.hits.some((h) => h.id === w.id), 'recall 应命中刚写的条目')

    // expand 整条
    const x = await tool.execute({ action: 'expand', id: w.id })
    assert.equal(x.ok, true, `expand 失败: ${x.error}`)
    assert.ok(x.text.includes(marker), 'expand 应含原文')

    // revise 修订
    const v = await tool.execute({ action: 'revise', id: w.id, correction: `${marker}（已修订）` })
    assert.equal(v.ok, true, `revise 失败: ${v.error}`)
    assert.ok(v.id.startsWith('track-'), 'revise 应返回新版 id')

    // forget 归档（不 purge）
    const f = await tool.execute({ action: 'forget', id: v.id })
    assert.equal(f.ok, true, `forget 失败: ${f.error}`)
  } finally {
    dispose()
  }
})
