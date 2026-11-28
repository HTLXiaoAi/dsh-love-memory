/**
 * BridgeClient —— spawn Python 桥接进程并通过 stdio NDJSON JSON-RPC 调用。
 * （原样沿用 dsh-companion-memory 的战斗版，只改指向 bridge/love_bridge.py。）
 *
 * 协议（与 bridge/love_bridge.py 对齐）：
 *   请求:  {"id": <int>, "method": "<str>", "params": {...}}  一行一条
 *   响应:  {"id": <int>, "result": {...} | "error": {"code", "message"}}
 *
 * 设计：
 *   - stdout=协议通道（逐行 JSON），stderr=日志（缓冲最后一段供排障）；
 *   - 请求按 id 配对 promise，bridge 串行处理也允许多个 in-flight 排队；
 *   - 进程意外退出时 reject 所有 pending；下次 call 懒重启（可关）；
 *   - env 传函数惰性求值（2026-11-09 事故：构造期快照拿不到后写配置）。
 */
import { spawn } from 'node:child_process'

export class BridgeClient {
  /**
   * @param {object} opts
   * @param {string} opts.pythonBin  Python 解释器路径。
   * @param {string} opts.bridgePath bridge/love_bridge.py 路径。
   * @param {object|Function} [opts.env] 附加环境变量，也可传函数（每次 spawn 时求值）。
   * @param {boolean} [opts.restart] 进程死亡后下次调用自动重启（默认 true）。
   */
  constructor(opts) {
    this.pythonBin = opts.pythonBin
    this.bridgePath = opts.bridgePath
    this.env = opts.env || {}
    this.restart = opts.restart !== false
    this.proc = null
    this.generation = 0 // 每次 spawn +1；调用方据此感知重启
    this._nextId = 0
    this._pending = new Map() // id -> {resolve, reject, timer}
    this._stdoutBuf = ''
    this._stderrTail = []
    this._spawnError = null
  }

  _spawn() {
    const extraEnv = typeof this.env === 'function' ? this.env() : this.env
    const proc = spawn(this.pythonBin, [this.bridgePath], {
      env: { ...process.env, ...extraEnv },
      stdio: ['pipe', 'pipe', 'pipe'],
      windowsHide: true,
    })
    this.proc = proc
    this.generation += 1
    this._stdoutBuf = ''
    proc.stdout.setEncoding('utf8')
    proc.stderr.setEncoding('utf8')
    proc.stdout.on('data', (chunk) => this._onStdout(chunk))
    proc.stderr.on('data', (chunk) => {
      this._stderrTail.push(chunk)
      if (this._stderrTail.length > 200) this._stderrTail.shift()
    })
    proc.on('error', (err) => {
      this._spawnError = err
      const e = new Error(`bridge spawn failed: ${err.message}`)
      e.code = 'bridge_spawn_failed'
      this._failAll(e)
    })
    proc.on('exit', (code, signal) => {
      this.proc = null
      const e = new Error(`bridge exited (code=${code}, signal=${signal}); stderr tail:\n${this.stderrTail()}`)
      e.code = 'bridge_exited'
      this._failAll(e)
    })
  }

  stderrTail() {
    return this._stderrTail.join('').slice(-2000)
  }

  _onStdout(chunk) {
    this._stdoutBuf += chunk
    let idx
    while ((idx = this._stdoutBuf.indexOf('\n')) >= 0) {
      const line = this._stdoutBuf.slice(0, idx).trim()
      this._stdoutBuf = this._stdoutBuf.slice(idx + 1)
      if (!line) continue
      let msg
      try {
        msg = JSON.parse(line)
      } catch {
        continue // 非协议行（防御：理论上 stdout 只有协议）
      }
      const entry = this._pending.get(msg.id)
      if (!entry) continue // 迟到的响应（已超时）——丢弃
      clearTimeout(entry.timer)
      this._pending.delete(msg.id)
      if (msg.error) {
        const e = new Error(`${msg.error.code}: ${msg.error.message}`)
        e.code = msg.error.code
        entry.reject(e)
      } else {
        entry.resolve(msg.result)
      }
    }
  }

  _failAll(err) {
    for (const [, entry] of this._pending) {
      clearTimeout(entry.timer)
      entry.reject(err)
    }
    this._pending.clear()
  }

  /**
   * 调用一个 bridge 方法。
   * @param {string} method
   * @param {object} [params]
   * @param {number} [timeoutMs] 默认 60s；慢通道 recall 建议 120s。
   * @returns {Promise<object>} result
   */
  call(method, params = {}, timeoutMs = 60000) {
    if (!this.proc) {
      if (!this.restart && this._spawnError) return Promise.reject(this._spawnError)
      this._spawn()
    }
    const id = ++this._nextId
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => {
        this._pending.delete(id)
        const e = new Error(`bridge call ${method} timed out after ${timeoutMs}ms; stderr tail:\n${this.stderrTail()}`)
        e.code = 'bridge_timeout'
        reject(e)
      }, timeoutMs)
      this._pending.set(id, { resolve, reject, timer })
      this.proc.stdin.write(JSON.stringify({ id, method, params }) + '\n', (err) => {
        if (err) {
          clearTimeout(timer)
          this._pending.delete(id)
          const e = new Error(`bridge stdin write failed: ${err.message}`)
          e.code = 'bridge_stdin_write_failed'
          reject(e)
        }
      })
    })
  }

  /** 优雅关闭：发 shutdown 等回包，然后收尸；失败则 kill。 */
  async close() {
    if (!this.proc) return
    try {
      await this.call('shutdown', {}, 15000)
    } catch {
      // shutdown 失败也继续收尸
    }
    const proc = this.proc
    if (!proc) return
    await new Promise((resolve) => {
      const t = setTimeout(() => {
        try { proc.kill() } catch { /* already dead */ }
        resolve()
      }, 3000)
      proc.once('exit', () => {
        clearTimeout(t)
        resolve()
      })
    })
    this.proc = null
  }
}
