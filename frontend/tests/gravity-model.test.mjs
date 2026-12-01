// 引力沙盒模型自检（不进入仓库，属于本地验收证据）
import assert from 'node:assert/strict'
import {
  FIXED_DT,
  MAX_BODIES,
  MAX_TOTAL_MASS,
  addBody,
  advance,
  checkLimits,
  createPreset,
  fromConfig,
  resolveCollisions,
  toConfig,
  totalMass,
  validateConfig,
} from '../src/lab/gravity/model.js'

let passed = 0
const results = []
function test(name, fn) {
  try {
    fn()
    passed += 1
    results.push(`PASS ${name}`)
  } catch (error) {
    results.push(`FAIL ${name}: ${error.message}`)
  }
}

function runSeconds(state, seconds, fps) {
  const dt = 1 / fps
  const steps = Math.round(seconds * fps)
  for (let i = 0; i < steps; i += 1) advance(state, dt)
  return state
}

test('G01 零引力匀速直线运动', () => {
  const state = createPreset('orbit')
  state.bodies = []
  state.gravity = 0
  addBody(state, { x: 100, y: 350, vx: 100, vy: 0, mass: 20 })
  const startX = state.bodies[0].x
  runSeconds(state, 1, 60)
  const moved = state.bodies[0].x - startX
  assert.ok(Math.abs(moved - 100) < 0.05, `位移 ${moved}`)
  assert.equal(state.bodies[0].vy, 0)
})

test('G02 合并动量守恒误差 ≤ 1e-6', () => {
  const state = createPreset('orbit')
  state.bodies = []
  state.gravity = 0
  addBody(state, { x: 480, y: 350, vx: 60, vy: 0, mass: 40 })
  addBody(state, { x: 520, y: 350, vx: -40, vy: 0, mass: 60 })
  const before = state.bodies.map((b) => ({ m: b.mass, vx: b.vx }))
  const p0 = before.reduce((sum, b) => sum + b.m * b.vx, 0)
  for (let i = 0; i < 60; i += 1) advance(state, 1 / 60)
  assert.equal(state.bodies.length, 1, '应当合并为一颗')
  const body = state.bodies[0]
  assert.ok(Math.abs(body.mass - 100) < 1e-9)
  assert.ok(Math.abs(body.mass * body.vx - p0) <= 1e-6, `动量 ${body.mass * body.vx} vs ${p0}`)
})

test('G03 锚定重叠合并后不动且无 NaN', () => {
  const state = createPreset('orbit')
  state.bodies = []
  addBody(state, { x: 500, y: 350, mass: 80, anchored: true })
  addBody(state, { x: 500, y: 350, mass: 40, anchored: true })
  const merges = resolveCollisions(state)
  assert.ok(merges >= 1)
  assert.equal(state.bodies.length, 1)
  assert.equal(state.bodies[0].mass, 120)
  assert.deepEqual([state.bodies[0].x, state.bodies[0].y], [500, 350])
  assert.equal(state.bodies[0].vx, 0)
  assert.equal(checkLimits(state), false)
  assert.ok(Number.isFinite(state.bodies[0].x))
})

test('G04 30/60/120Hz 同总时长位置差 ≤ 0.5', () => {
  const sample = (fps) => {
    const state = createPreset('orbit')
    state.trail = 0
    runSeconds(state, 2, fps)
    return state.bodies.map((b) => [b.x, b.y])
  }
  const a = sample(30)
  const b = sample(60)
  const c = sample(120)
  for (let i = 0; i < a.length; i += 1) {
    assert.ok(Math.hypot(a[i][0] - b[i][0], a[i][1] - b[i][1]) <= 0.5, `30 vs 60: ${JSON.stringify([a[i], b[i]])}`)
    assert.ok(Math.hypot(b[i][0] - c[i][0], b[i][1] - c[i][1]) <= 0.5, `60 vs 120: ${JSON.stringify([b[i], c[i]])}`)
  }
})

test('G05 三个预设 30 秒不失控', () => {
  for (const id of ['orbit', 'binary', 'three']) {
    const state = createPreset(id)
    runSeconds(state, 30, 60)
    assert.equal(state.overflow, '', `${id} 溢出`)
    assert.ok(state.bodies.length >= 2, `${id} 星体过少`)
    assert.ok(totalMass(state) <= MAX_TOTAL_MASS)
    for (const body of state.bodies) {
      assert.ok(Number.isFinite(body.x) && Number.isFinite(body.y), `${id} 出现 NaN`)
    }
  }
})

test('G06 数量与总质量上限', () => {
  const state = createPreset('orbit')
  state.bodies = []
  for (let i = 0; i < MAX_BODIES; i += 1) {
    const created = addBody(state, { x: 40 + i * 30, y: 40, mass: 1 })
    assert.ok(created.ok)
  }
  const extra = addBody(state, { x: 900, y: 600, mass: 1 })
  assert.equal(extra.ok, false)
  const heavy = createPreset('orbit')
  heavy.bodies = []
  let rejected = false
  for (let i = 0; i < 30; i += 1) {
    const created = addBody(heavy, { x: 50 + i, y: 60, mass: 199 })
    if (!created.ok) {
      rejected = true
      break
    }
  }
  assert.ok(rejected, '总质量达上限后应拒绝')
  assert.ok(totalMass(heavy) <= MAX_TOTAL_MASS)
})

test('G07 单步恰好推进 1/120 秒', () => {
  const state = createPreset('orbit')
  const before = state.simTime
  advance(state, FIXED_DT)
  assert.ok(Math.abs(state.simTime - before - FIXED_DT) < 1e-12, String(state.simTime - before))
})

test('G08 快照往返一致', () => {
  const state = createPreset('three')
  runSeconds(state, 0.5, 60)
  const config = toConfig(state)
  const checked = validateConfig(config)
  assert.equal(checked.ok, true, checked.message)
  const restored = fromConfig(checked.value)
  assert.deepEqual(toConfig(restored), config)
})

test('G09 非法快照整份拒绝', () => {
  const good = toConfig(createPreset('orbit'))
  assert.equal(validateConfig(good).ok, true)
  assert.equal(validateConfig({ ...good, extra: 1 }).ok, false)
  assert.equal(validateConfig({ ...good, gravity: '2' }).ok, false)
  assert.equal(validateConfig({ ...good, speed: 9 }).ok, false)
  assert.equal(validateConfig({ ...good, trail: 100 }).ok, false)
  assert.equal(validateConfig({ ...good, bodies: good.bodies.map((b) => ({ ...b, color: '#000' })) }).ok, false)
  assert.equal(validateConfig({ ...good, bodies: good.bodies.map((b) => ({ ...b, anchored: true, vx: 3 })) }).ok, false)
  assert.equal(validateConfig({ ...good, bodies: good.bodies.map((b) => ({ ...b, x: 1e6 })) }).ok, false)
  const tooHeavy = { ...good, bodies: Array.from({ length: 4 }, () => ({ x: 500, y: 350, vx: 0, vy: 0, mass: 1500, color: 'ice', anchored: false })) }
  assert.equal(validateConfig(tooHeavy).ok, false)
})

console.log(results.join('\n'))
console.log(`\n${passed}/${results.length} passed`)
process.exit(passed === results.length ? 0 : 1)
