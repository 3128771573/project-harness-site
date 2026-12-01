// 引力沙盒纯模型：世界坐标 1000×700，固定步长积分，星体两两吸引与合并。
// 不依赖 DOM，可直接在 node 中测试。

export const WORLD_W = 1000
export const WORLD_H = 700
export const CENTER = { x: 500, y: 350 }
export const SOFTENING = 12
export const G_BASE = 22000
export const FIXED_DT = 1 / 120
export const MAX_SUBSTEPS = 8
export const MAX_BODIES = 24
export const MAX_MASS_EDIT = 200
export const MAX_TOTAL_MASS = 4800
export const POS_LIMIT = 100000
export const VEL_LIMIT = 1000
export const TRAIL_INTERVAL = 1 / 30
export const MAX_TRAIL = 96

export const PALETTE = [
  { id: 'ice', hex: '#7dd3fc' },
  { id: 'violet', hex: '#a78bfa' },
  { id: 'rose', hex: '#f472b6' },
  { id: 'amber', hex: '#fbbf24' },
  { id: 'mint', hex: '#34d399' },
  { id: 'sand', hex: '#e2c9a1' },
]
export const PALETTE_IDS = PALETTE.map((item) => item.id)
export const colorOf = (id) => (PALETTE.find((item) => item.id === id) || PALETTE[0]).hex

let idSeq = 1

export function radiusOf(mass) {
  return 3 + 1.5 * Math.sqrt(Math.max(0, mass))
}

export function makeBody({ x, y, vx = 0, vy = 0, mass = 20, palette = 'ice', anchored = false, id = null }) {
  return {
    id: id ?? idSeq++,
    x,
    y,
    vx,
    vy,
    mass,
    palette,
    anchored: Boolean(anchored),
    trail: [],
  }
}

export function totalMass(state) {
  return state.bodies.reduce((sum, body) => sum + body.mass, 0)
}

function circularSpeed(centerMass, r) {
  return Math.sqrt((G_BASE * centerMass) / r)
}

/** 三个可重置预设。 */
export function createPreset(presetId = 'orbit') {
  idSeq = 1
  const state = {
    presetId,
    bodies: [],
    gravity: 1,
    speed: 1,
    trail: 64,
    simTime: 0,
    accumulator: 0,
    nextTrailAt: 0,
    overflow: '',
    dropped: 0,
  }
  if (presetId === 'binary') {
    const m1 = 120
    const m2 = 90
    const total = m1 + m2
    const separation = 220
    const relSpeed = Math.sqrt((G_BASE * total) / separation)
    const v1 = (m2 / total) * relSpeed
    const v2 = (m1 / total) * relSpeed
    state.bodies.push(
      makeBody({ x: CENTER.x - (m2 / total) * separation, y: CENTER.y, vx: 0, vy: v1, mass: m1, palette: 'ice' }),
      makeBody({ x: CENTER.x + (m1 / total) * separation, y: CENTER.y, vx: 0, vy: -v2, mass: m2, palette: 'rose' }),
    )
  } else if (presetId === 'three') {
    const triangle = [
      { angle: -Math.PI / 2, mass: 70, palette: 'violet' },
      { angle: Math.PI / 6, mass: 60, palette: 'mint' },
      { angle: (Math.PI * 5) / 6, mass: 50, palette: 'amber' },
    ]
    const r = 170
    const enclosed = 180
    const speed = circularSpeed(enclosed, r) * 0.95
    for (const item of triangle) {
      const x = CENTER.x + Math.cos(item.angle) * r
      const y = CENTER.y + Math.sin(item.angle) * r
      state.bodies.push(
        makeBody({
          x,
          y,
          vx: -Math.sin(item.angle) * speed,
          vy: Math.cos(item.angle) * speed,
          mass: item.mass,
          palette: item.palette,
        }),
      )
    }
  } else {
    const centerMass = 200
    const specs = [
      { r: 150, mass: 40, palette: 'ice', phase: -Math.PI / 2 },
      { r: 232, mass: 70, palette: 'violet', phase: Math.PI * 0.15 },
      { r: 104, mass: 22, palette: 'rose', phase: Math.PI * 0.85 },
    ]
    state.bodies.push(makeBody({ x: CENTER.x, y: CENTER.y, mass: centerMass, palette: 'sand', anchored: true }))
    for (const spec of specs) {
      const speed = circularSpeed(centerMass, spec.r)
      state.bodies.push(
        makeBody({
          x: CENTER.x + Math.cos(spec.phase) * spec.r,
          y: CENTER.y + Math.sin(spec.phase) * spec.r,
          vx: -Math.sin(spec.phase) * speed,
          vy: Math.cos(spec.phase) * speed,
          mass: spec.mass,
          palette: spec.palette,
        }),
      )
    }
  }
  return state
}

/** 两个星体之间的加速度系数（不含质量项）。 */
export function pairFactor(dx, dy) {
  const d2 = dx * dx + dy * dy + SOFTENING * SOFTENING
  return 1 / (d2 * Math.sqrt(d2))
}

function integrate(state, h) {
  const bodies = state.bodies
  const gravity = Math.max(0, state.gravity)
  const G = G_BASE * gravity
  const accelX = new Float64Array(bodies.length)
  const accelY = new Float64Array(bodies.length)
  for (let i = 0; i < bodies.length; i += 1) {
    for (let j = i + 1; j < bodies.length; j += 1) {
      const a = bodies[i]
      const b = bodies[j]
      const dx = b.x - a.x
      const dy = b.y - a.y
      const factor = G * pairFactor(dx, dy)
      if (!Number.isFinite(factor)) continue
      accelX[i] += factor * b.mass * dx
      accelY[i] += factor * b.mass * dy
      accelX[j] -= factor * a.mass * dx
      accelY[j] -= factor * a.mass * dy
    }
  }
  for (let i = 0; i < bodies.length; i += 1) {
    const body = bodies[i]
    if (body.anchored || body.hold) {
      body.vx = 0
      body.vy = 0
      continue
    }
    body.vx += accelX[i] * h
    body.vy += accelY[i] * h
  }
  for (const body of bodies) {
    if (!body.anchored && !body.hold) {
      body.x += body.vx * h
      body.y += body.vy * h
    }
  }
}

/** 检查坐标/速度硬限；超限时标记并停止推进（返回 true 表示已超限）。 */
export function checkLimits(state) {
  for (const body of state.bodies) {
    if (!Number.isFinite(body.x) || !Number.isFinite(body.y)) {
      state.overflow = 'invalid'
      return true
    }
    if (Math.abs(body.x) > POS_LIMIT || Math.abs(body.y) > POS_LIMIT) {
      state.overflow = 'position'
      return true
    }
    if (Math.abs(body.vx) > VEL_LIMIT || Math.abs(body.vy) > VEL_LIMIT) {
      state.overflow = 'velocity'
      return true
    }
  }
  return false
}

function mergePair(a, b) {
  const mass = a.mass + b.mass
  const keep = a.anchored ? a : b.anchored ? b : a.mass >= b.mass ? a : b
  const other = keep === a ? b : a
  const body = {
    id: keep.id,
    mass,
    palette: keep.mass >= other.mass ? keep.palette : other.palette,
    anchored: Boolean(a.anchored || b.anchored),
    x: 0,
    y: 0,
    vx: 0,
    vy: 0,
    trail: keep.trail,
  }
  if (body.anchored) {
    const anchor = a.anchored ? a : b
    body.x = anchor.x
    body.y = anchor.y
    body.vx = 0
    body.vy = 0
    body.palette = anchor.palette
  } else {
    body.x = (a.x * a.mass + b.x * b.mass) / mass
    body.y = (a.y * a.mass + b.y * b.mass) / mass
    body.vx = (a.vx * a.mass + b.vx * b.mass) / mass
    body.vy = (a.vy * a.mass + b.vy * b.mass) / mass
  }
  return body
}

/** 处理碰撞合并，返回合并次数。 */
export function resolveCollisions(state) {
  let merges = 0
  let changed = true
  while (changed) {
    changed = false
    const bodies = state.bodies
    for (let i = 0; i < bodies.length && !changed; i += 1) {
      for (let j = i + 1; j < bodies.length; j += 1) {
        const a = bodies[i]
        const b = bodies[j]
        const dx = b.x - a.x
        const dy = b.y - a.y
        const reach = radiusOf(a.mass) + radiusOf(b.mass)
        if (dx * dx + dy * dy <= reach * reach) {
          const merged = mergePair(a, b)
          const removeIndex = a === bodies[i] ? j : i
          const keepIndex = a === bodies[i] ? i : j
          bodies[keepIndex] = merged
          bodies.splice(removeIndex, 1)
          merges += 1
          changed = true
          break
        }
      }
    }
  }
  return merges
}

/**
 * 推进模拟时间。
 * @param {object} state createPreset 返回值
 * @param {number} dtSeconds 真实帧间隔（会按 0.05s 截断）
 * @returns {{stepped:number, dropped:number, overflow:boolean, merges:number}}
 */
export function advance(state, dtSeconds, { collisions = true, recordTrails = true } = {}) {
  const dt = Math.max(0, Math.min(dtSeconds, 0.05))
  state.accumulator += dt * state.speed
  let steps = Math.floor(state.accumulator / FIXED_DT)
  if (steps > MAX_SUBSTEPS) {
    const dropped = (steps - MAX_SUBSTEPS) * FIXED_DT
    state.dropped += dropped
    state.accumulator -= dropped
    steps = MAX_SUBSTEPS
  }
  let merges = 0
  for (let i = 0; i < steps; i += 1) {
    integrate(state, FIXED_DT)
    state.simTime += FIXED_DT
    state.accumulator -= FIXED_DT
    if (collisions) merges += resolveCollisions(state)
    if (checkLimits(state)) {
      state.accumulator = 0
      break
    }
    if (recordTrails && state.trail > 0 && state.simTime >= state.nextTrailAt) {
      state.nextTrailAt = state.simTime + TRAIL_INTERVAL
      for (const body of state.bodies) {
        body.trail.push(body.x, body.y)
        const maxPoints = Math.max(1, Math.min(MAX_TRAIL, Math.round(state.trail)))
        while (body.trail.length > maxPoints * 2) body.trail.splice(0, 2)
      }
    }
  }
  return { stepped: steps, dropped: state.dropped, overflow: Boolean(state.overflow), merges }
}

export function addBody(state, spec) {
  if (state.bodies.length >= MAX_BODIES) return { ok: false, message: '最多 24 颗星体，先删除一颗再添加' }
  const mass = Math.min(MAX_MASS_EDIT, Math.max(1, spec.mass ?? 20))
  if (totalMass(state) + mass > MAX_TOTAL_MASS) {
    return { ok: false, message: '场景总质量已达上限 4800，请减小质量或删除星体' }
  }
  const body = makeBody({ ...spec, mass })
  state.bodies.push(body)
  return { ok: true, body }
}

export function removeBody(state, id) {
  const index = state.bodies.findIndex((body) => body.id === id)
  if (index >= 0) state.bodies.splice(index, 1)
  return index >= 0
}

export function setMass(state, id, mass) {
  const body = state.bodies.find((item) => item.id === id)
  if (!body) return { ok: false, message: '星体不存在' }
  const value = Math.min(MAX_MASS_EDIT, Math.max(1, mass))
  const delta = value - body.mass
  if (delta > 0 && totalMass(state) + delta > MAX_TOTAL_MASS) {
    return { ok: false, message: '总质量不能超过 4800' }
  }
  body.mass = value
  return { ok: true, value }
}

/** 四舍五入到 4 位小数，控制分享体积。 */
function round4(value) {
  return Math.round(value * 10000) / 10000
}

export function toConfig(state) {
  return {
    gravity: round4(state.gravity),
    speed: round4(state.speed),
    trail: Math.round(state.trail),
    bodies: state.bodies.map((body) => ({
      x: round4(body.x),
      y: round4(body.y),
      vx: round4(body.vx),
      vy: round4(body.vy),
      mass: round4(body.mass),
      color: body.palette,
      anchored: Boolean(body.anchored),
    })),
  }
}

const isNum = (value) => typeof value === 'number' && Number.isFinite(value)

/** v1 配置校验：缺字段/类型错误/未知字段整份拒绝。 */
export function validateConfig(config) {
  if (!config || typeof config !== 'object' || Array.isArray(config)) return { ok: false, message: '配置结构不合法' }
  const allowed = new Set(['gravity', 'speed', 'trail', 'bodies'])
  for (const key of Object.keys(config)) if (!allowed.has(key)) return { ok: false, message: '包含未知字段' }
  const { gravity, speed, trail, bodies } = config
  if (!isNum(gravity) || gravity < 0 || gravity > 2) return { ok: false, message: '引力倍率超出范围' }
  if (!isNum(speed) || speed < 0.25 || speed > 2) return { ok: false, message: '时间倍率超出范围' }
  if (!Number.isInteger(trail) || trail < 0 || trail > 96) return { ok: false, message: '轨迹长度超出范围' }
  if (!Array.isArray(bodies) || bodies.length > MAX_BODIES) return { ok: false, message: '星体数量超出范围' }
  let total = 0
  const list = []
  for (const raw of bodies) {
    if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return { ok: false, message: '星体结构不合法' }
    const bodyKeys = new Set(['x', 'y', 'vx', 'vy', 'mass', 'color', 'anchored'])
    for (const key of Object.keys(raw)) if (!bodyKeys.has(key)) return { ok: false, message: '星体包含未知字段' }
    const { x, y, vx, vy, mass, color, anchored } = raw
    if (!isNum(x) || Math.abs(x) > POS_LIMIT) return { ok: false, message: '坐标超出范围' }
    if (!isNum(y) || Math.abs(y) > POS_LIMIT) return { ok: false, message: '坐标超出范围' }
    if (!isNum(vx) || Math.abs(vx) > VEL_LIMIT) return { ok: false, message: '速度超出范围' }
    if (!isNum(vy) || Math.abs(vy) > VEL_LIMIT) return { ok: false, message: '速度超出范围' }
    if (!isNum(mass) || mass < 1 || mass > MAX_TOTAL_MASS) return { ok: false, message: '质量超出范围' }
    if (typeof color !== 'string' || !PALETTE_IDS.includes(color)) return { ok: false, message: '颜色不在允许范围' }
    if (typeof anchored !== 'boolean') return { ok: false, message: '锚定字段不合法' }
    if (anchored && (vx !== 0 || vy !== 0)) return { ok: false, message: '锚定星体速度必须为零' }
    total += mass
    if (total > MAX_TOTAL_MASS) return { ok: false, message: '总质量超出范围' }
    list.push({ x, y, vx, vy, mass, color, anchored })
  }
  return {
    ok: true,
    value: { gravity, speed, trail, bodies: list },
  }
}

/** 从校验后的配置还原场景（导入后暂停由视图决定）。 */
export function fromConfig(config) {
  idSeq = 1
  const state = {
    presetId: 'custom',
    bodies: [],
    gravity: config.gravity,
    speed: config.speed,
    trail: config.trail,
    simTime: 0,
    accumulator: 0,
    nextTrailAt: 0,
    overflow: '',
    dropped: 0,
  }
  for (const body of config.bodies) {
    state.bodies.push(
      makeBody({
        x: body.x,
        y: body.y,
        vx: body.vx,
        vy: body.vy,
        mass: body.mass,
        palette: body.color,
        anchored: body.anchored,
      }),
    )
  }
  return state
}

/** 是否与预设一致（用于重置确认）。 */
export function isPristine(state) {
  if (state.presetId === 'custom') return false
  const preset = createPreset(state.presetId)
  return JSON.stringify(toConfig(preset)) === JSON.stringify(toConfig(state))
}
