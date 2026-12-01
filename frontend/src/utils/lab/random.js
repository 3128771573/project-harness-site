// 随机与种子：视觉种子（流场/示例排列）与转盘抽取分开。
// 转盘抽取使用 crypto 拒绝采样，避免 %N 取模偏差。

/** mulberry32：确定性 32 位种子 PRNG，返回 [0,1)。 */
export function mulberry32(seed) {
  let state = seed >>> 0
  return function next() {
    state = (state + 0x6d2b79f5) >>> 0
    let t = state
    t = Math.imul(t ^ (t >>> 15), t | 1)
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61)
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

/** 把任意字符串散列成 32 位种子。 */
export function hashSeed(text) {
  let hash = 2166136261
  for (let i = 0; i < text.length; i += 1) {
    hash ^= text.charCodeAt(i)
    hash = Math.imul(hash, 16777619)
  }
  return hash >>> 0
}

/** 读取一个无符号 32 位随机值；不可用时返回 null，绝不悄悄换成固定值。 */
export function cryptoUint32() {
  try {
    const buffer = new Uint32Array(1)
    crypto.getRandomValues(buffer)
    return buffer[0]
  } catch {
    return null
  }
}

/** 生成新的视觉种子（0..2^32-1）。 */
export function randomSeed() {
  const value = cryptoUint32()
  if (value !== null) return value
  return Math.floor(Math.random() * 4294967296) >>> 0
}

/**
 * 等概率抽取下标，拒绝采样消除取模偏差。
 * @param {number} count 选项数量 (>0)
 * @param {() => number|null} draw 返回 [0, 2^32) 的无符号整数，失败返回 null
 * @param {number} maxAttempts 最多重取次数（默认 16）
 * @returns {{ok:true,index:number}|{ok:false,message:string}}
 */
export function uniformIndex(count, draw = cryptoUint32, maxAttempts = 16) {
  if (!Number.isInteger(count) || count <= 0) return { ok: false, message: '选项数量不合法' }
  const limit = Math.floor(4294967296 / count) * count
  for (let attempt = 0; attempt < maxAttempts; attempt += 1) {
    const value = draw()
    if (value === null || value === undefined) return { ok: false, message: '浏览器随机源不可用' }
    if (!Number.isInteger(value) || value < 0 || value > 4294967295) {
      return { ok: false, message: '浏览器随机源不可用' }
    }
    if (value < limit) return { ok: true, index: value % count }
  }
  return { ok: false, message: '随机源多次异常，请稍后重试' }
}
