// 流光画布模型：种子向量场 + 笔尖旋涡 + 可复用的笔触粒子。
// 纯数据与数学，不依赖 DOM，便于自检。

export const INK_PRESETS = {
  aurora: {
    id: 'aurora',
    label: '极光',
    hint: '墨色底上的青、紫、蓝，细长柔亮',
    bg: ['#070d13', '#0a1420', '#081019'],
    colors: ['#67e8f9', '#818cf8', '#60a5fa', '#c084fc'],
    speed: 132,
    curl: 1.15,
    widthScale: 0.72,
    alpha: 0.42,
    additive: true,
  },
  lava: {
    id: 'lava',
    label: '熔光',
    hint: '暖黑底上的橙、金、暗红，较厚较慢',
    bg: ['#140b07', '#1e1009', '#120805'],
    colors: ['#fb923c', '#f59e0b', '#b91c1c', '#fbbf24'],
    speed: 74,
    curl: 1.95,
    widthScale: 1.35,
    alpha: 0.34,
    additive: true,
  },
  ink: {
    id: 'ink',
    label: '水墨',
    hint: '米白底上的灰黑，低饱和、叠加浓淡',
    bg: ['#efece3', '#e6e0d2', '#f4f1e9'],
    colors: ['#1f2937', '#374151', '#4b5563', '#0f172a'],
    speed: 96,
    curl: 0.85,
    widthScale: 0.92,
    alpha: 0.16,
    additive: false,
  },
}
export const PRESET_IDS = Object.keys(INK_PRESETS)

export const MAX_PARTICLES_DESKTOP = 1800
export const MAX_PARTICLES_NARROW = 700
export const MAX_VORTICES = 8
export const SEED_MAX = 4294967295

export function mulberry32(seed) {
  let a = seed >>> 0
  return () => {
    a += 0x6d2b79f5
    let t = a
    t = Math.imul(t ^ (t >>> 15), t | 1)
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61)
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

/** 由种子生成连续向量场（相位固定，时间只做缓慢摆动）。 */
export function makeField(seed) {
  const rng = mulberry32(seed >>> 0)
  const phase = Array.from({ length: 6 }, () => rng() * Math.PI * 2)
  const freq = Array.from({ length: 4 }, () => 0.0016 + rng() * 0.0032)
  return (x, y, t) => {
    const a = Math.sin(x * freq[0] + t * 0.34 + phase[0]) + Math.cos(y * freq[1] - t * 0.27 + phase[1])
    const b = Math.sin((x + y) * freq[2] + t * 0.21 + phase[2]) + Math.cos((x - y) * freq[3] - t * 0.3 + phase[3])
    return a * 0.55 + b * 0.45 + phase[4] * 0.08
  }
}

export function createInkState(options = {}) {
  const presetId = PRESET_IDS.includes(options.preset) ? options.preset : 'aurora'
  const seed = Number.isInteger(options.seed) && options.seed >= 0 && options.seed <= SEED_MAX ? options.seed : 20261020
  const state = {
    preset: presetId,
    brush: clampNum(options.brush, 8, 80, 28),
    strength: clampNum(options.strength, 0, 2, 1),
    afterglow: clampNum(options.afterglow, 0.5, 5, 2.5),
    seed,
    narrow: Boolean(options.narrow),
    field: makeField(seed),
    particles: [],
    vortices: [],
    cursor: 0,
    active: 0,
    inkTime: 0,
    strokes: 0,
    capacity: options.narrow ? MAX_PARTICLES_NARROW : MAX_PARTICLES_DESKTOP,
  }
  state.particles = new Array(state.capacity)
  return state
}

function clampNum(value, min, max, fallback) {
  const num = Number(value)
  if (!Number.isFinite(num)) return fallback
  return Math.min(max, Math.max(min, num))
}

export function inkConfig(state) {
  return {
    preset: state.preset,
    brush: state.brush,
    strength: state.strength,
    afterglow: state.afterglow,
    seed: state.seed,
  }
}

export function isInkConfig(config) {
  return Boolean(config && typeof config === 'object' && !Array.isArray(config))
}

const isNum = (value) => typeof value === 'number' && Number.isFinite(value)

/** 严格校验分享配置（缺字段/多字段直接拒绝）。 */
export function validateInkConfig(config) {
  if (!isInkConfig(config)) return { ok: false, message: '配置结构不合法' }
  const allowed = new Set(['preset', 'brush', 'strength', 'afterglow', 'seed'])
  for (const key of Object.keys(config)) if (!allowed.has(key)) return { ok: false, message: '包含未知字段' }
  const { preset, brush, strength, afterglow, seed } = config
  if (typeof preset !== 'string' || !PRESET_IDS.includes(preset)) return { ok: false, message: '预设不在允许范围' }
  if (!isNum(brush) || brush < 8 || brush > 80) return { ok: false, message: '画笔大小超出范围' }
  if (!isNum(strength) || strength < 0 || strength > 2) return { ok: false, message: '流动强度超出范围' }
  if (!isNum(afterglow) || afterglow < 0.5 || afterglow > 5) return { ok: false, message: '余韵超出范围' }
  if (!Number.isInteger(seed) || seed < 0 || seed > SEED_MAX) return { ok: false, message: '种子不合法' }
  return { ok: true, value: { preset, brush, strength, afterglow, seed } }
}

export function setPreset(state, presetId) {
  if (!PRESET_IDS.includes(presetId)) return
  state.preset = presetId
}

export function reseed(state, seed = Math.floor(Math.random() * (SEED_MAX + 1))) {
  state.seed = seed
  state.field = makeField(seed)
  return seed
}

function activeCount(state) {
  let count = 0
  for (const particle of state.particles) if (particle && particle.life > 0) count += 1
  return count
}

/** 种一笔：按移动距离插值，密度有上限；对象池轮转，复用最旧的对象。 */
export function plantStroke(state, x0, y0, x1, y1) {
  const preset = INK_PRESETS[state.preset]
  const dx = x1 - x0
  const dy = y1 - y0
  const distance = Math.hypot(dx, dy)
  const spacing = Math.max(2.2, state.brush * 0.22)
  if (distance > 400) return 0
  const count = Math.min(48, Math.max(1, Math.ceil(distance / spacing)))
  const rng = mulberry32((state.seed ^ (state.strokes * 2654435761)) >>> 0)
  let planted = 0
  for (let i = 0; i < count; i += 1) {
    const t = count === 1 ? 1 : i / count
    const slot = state.cursor % state.capacity
    state.cursor += 1
    const particle = state.particles[slot] || {}
    particle.x = x0 + dx * t
    particle.y = y0 + dy * t
    particle.px = particle.x
    particle.py = particle.y
    particle.life = state.afterglow * (0.55 + rng() * 0.75)
    particle.age = 0
    particle.width = state.brush * preset.widthScale * (0.55 + rng() * 0.7)
    particle.color = preset.colors[Math.floor(rng() * preset.colors.length)]
    particle.alpha = preset.alpha * (0.7 + rng() * 0.6)
    particle.wobble = rng() * Math.PI * 2
    state.particles[slot] = particle
    planted += 1
  }
  state.strokes += 1
  state.active = activeCount(state)
  return planted
}

/** 记录一个笔尖旋涡，超过 8 个时替换最旧的。 */
export function addVortex(state, x, y) {
  const vortex = { x, y, life: 1.4, age: 0, strength: 0.9, spin: Math.random() < 0.5 ? -1 : 1 }
  if (state.vortices.length >= MAX_VORTICES) state.vortices.shift()
  state.vortices.push(vortex)
}

/**
 * 推进一帧；返回是否还有活跃笔触（false 表示可以冻结并停止循环）。
 * @param {number} dt 秒
 * @param {(segment:object)=>void} onSegment 需要新画一段时回调
 */
export function stepInk(state, dt, onSegment) {
  const preset = INK_PRESETS[state.preset]
  const step = Math.min(0.05, Math.max(0, dt))
  state.inkTime += step
  const speed = preset.speed * (0.35 + state.strength * 0.75)
  let alive = 0

  for (const vortex of state.vortices) {
    vortex.age += step
  }
  state.vortices = state.vortices.filter((vortex) => vortex.age < vortex.life)

  for (const particle of state.particles) {
    if (!particle || particle.life <= 0) continue
    particle.age += step
    if (particle.age >= particle.life) {
      particle.life = 0
      continue
    }
    alive += 1
    const angle = state.field(particle.x, particle.y, state.inkTime) * Math.PI * preset.curl
    let vx = Math.cos(angle) * speed
    let vy = Math.sin(angle) * speed * 0.75

    for (const vortex of state.vortices) {
      const dx = particle.x - vortex.x
      const dy = particle.y - vortex.y
      const dist = Math.hypot(dx, dy) + 1
      if (dist > 220) continue
      const falloff = (1 - dist / 220) * (1 - vortex.age / vortex.life)
      const swirl = vortex.strength * falloff * vortex.spin
      vx += (-dy / dist) * swirl * 190
      vy += (dx / dist) * swirl * 190
    }

    particle.px = particle.x
    particle.py = particle.y
    particle.x += vx * step
    particle.y += vy * step
    const fade = 1 - particle.age / particle.life
    if (onSegment) {
      onSegment({
        x0: particle.px,
        y0: particle.py,
        x1: particle.x,
        y1: particle.y,
        width: particle.width * (0.5 + fade * 0.6),
        color: particle.color,
        alpha: particle.alpha * (0.35 + fade * 0.65),
      })
    }
  }
  state.active = alive
  return alive > 0
}

export function hasInk(state) {
  return state.strokes > 0 || state.active > 0
}

/** 清空笔触但保留参数。 */
export function clearInk(state) {
  state.particles = new Array(state.capacity)
  state.vortices = []
  state.cursor = 0
  state.active = 0
  state.strokes = 0
}

export function activeInkCount(state) {
  return activeCount(state)
}
