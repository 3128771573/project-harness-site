<template>
  <LabShell
    ref="shellRef"
    kicker="LAB 01 · GRAVITY"
    title="引力沙盒"
    hint="放下一颗星，让引力替你画出轨道。选择星体可拖动位置，切到“添加”后拖出初速度。"
    stage-label="引力沙盒舞台：点击选择星体，拖动移动，添加模式拖出速度"
    stage-class="touch-none"
  >
    <template #head-actions>
      <span class="lab-status" :class="{ running: loop.running.value && !state.overflow }">
        <span class="dot" />{{ statusText }}
      </span>
    </template>

    <template #badges>
      <span class="lab-badge accent">{{ bodies.length }} / 24 颗</span>
      <span class="lab-badge">总质量 {{ Math.round(totalMassValue) }}</span>
      <span class="lab-badge lab-perf-data" :data-lab-perf="perfBadge" hidden aria-hidden="true"></span>
    </template>

    <template #overlay-left>
      <button type="button" class="lab-btn small pointer-btn" @click="toggleRun">
        {{ canRun ? '暂停' : '开始' }}
      </button>
    </template>

    <template #stage>
      <canvas
        ref="canvasRef"
        tabindex="0"
        role="application"
        :aria-label="stageAria"
        aria-describedby="gravity-help"
        @pointerdown="onPointerDown"
        @pointermove="onPointerMove"
        @pointerup="onPointerUp"
        @pointercancel="onPointerCancel"
        @lostpointercapture="onPointerCancel"
        @keydown="onStageKeydown"
        @blur="cancelDrag"
      />
      <p v-if="!bodies.length" class="lab-stage-hint">
        <template v-if="state.overflow">场景已超出安全范围，已暂停。点下方"恢复默认场景"继续。</template>
        <template v-else>空空如也。切到"添加"模式，在舞台按下并拖动来放置一颗星体。</template>
      </p>
      <p v-else-if="state.overflow" class="lab-stage-hint">
        坐标或速度超出硬限，模拟已暂停。点"恢复默认场景"重置，或删除出问题的星体。
      </p>
      <p v-else-if="showStageHint" class="lab-stage-hint">{{ stageHint }}</p>
    </template>

    <template #tools>
      <div class="lab-tool-group">
        <button type="button" class="lab-btn primary" @click="toggleRun">
          {{ canRun ? '暂停' : '开始' }}
        </button>
        <div class="lab-seg" role="group" aria-label="指针模式">
          <button type="button" :aria-pressed="mode === 'select'" @click="setMode('select')">选择</button>
          <button
            type="button"
            :aria-pressed="mode === 'add'"
            :disabled="bodies.length >= MAX_BODIES"
            :title="bodies.length >= MAX_BODIES ? '最多 24 颗星体，先删除一颗再添加' : ''"
            @click="setMode('add')"
          >
            添加
          </button>
        </div>
      </div>
      <div class="lab-tool-group">
        <button type="button" class="lab-btn" @click="resetPreset">重置预设</button>
        <button type="button" class="lab-btn" @click="copySnapshot">复制快照链接</button>
      </div>
    </template>

    <template #panel>
      <section v-if="selected" class="lab-panel" aria-label="星体详情">
        <header class="lab-panel-head">
          <div class="lab-chip-row" aria-label="星体列表">
            <button
              v-for="body in bodies"
              :key="body.id"
              type="button"
              class="lab-chip"
              :class="{ active: body.id === selected.id, anchored: body.anchored }"
              :style="{ '--chip': colorOf(body.palette) }"
              :aria-pressed="body.id === selected.id"
              @click="selectedId = body.id"
            >
              <span class="dot" />{{ Math.round(body.mass) }}
            </button>
          </div>
          <button type="button" class="lab-btn small ghost" @click="selectedId = null">收起</button>
        </header>
        <div class="lab-panel-grid">
          <label class="lab-field">
            <span class="lab-label">质量 <b>{{ round(selected.mass) }}</b></span>
            <input type="range" min="1" max="200" step="1" :value="selected.mass" @input="onMassInput" />
          </label>
          <label class="lab-field">
            <span class="lab-label">位置 x / y</span>
            <span class="lab-field-row">
              <input type="number" step="1" :value="round(selected.x)" @change="onPositionChange($event, 'x')" />
              <input type="number" step="1" :value="round(selected.y)" @change="onPositionChange($event, 'y')" />
            </span>
          </label>
          <label class="lab-field">
            <span class="lab-label">速度 vx / vy</span>
            <span class="lab-field-row">
              <input type="number" step="1" :value="round(selected.vx)" @change="onVelocityChange($event, 'vx')" />
              <input type="number" step="1" :value="round(selected.vy)" @change="onVelocityChange($event, 'vy')" />
            </span>
          </label>
          <div class="lab-field">
            <span class="lab-label">状态</span>
            <label class="lab-check">
              <input type="checkbox" :checked="selected.anchored" @change="toggleAnchored" />
              锚定（位置不动，只吸收合并）
            </label>
            <span class="lab-caption">合并后质量可能超过 200，这里显示真实值。</span>
          </div>
          <div class="lab-field">
            <span class="lab-label">操作</span>
            <span class="lab-field-row">
              <button type="button" class="lab-btn small" @click="addToCenter">添加到中心</button>
              <button type="button" class="lab-btn small danger" @click="deleteSelected">删除</button>
            </span>
          </div>
        </div>
      </section>
    </template>

    <template #more>
      <label class="lab-field">
        <span class="lab-label">预设</span>
        <select :value="state.presetId" @change="onPresetChange">
          <option value="orbit">环绕（1 锚定 + 3 自由）</option>
          <option value="binary">双星</option>
          <option value="three">三体</option>
          <option v-if="state.presetId === 'custom'" value="custom">自定义快照</option>
        </select>
      </label>
      <label class="lab-field">
        <span class="lab-label">引力倍率 <b>{{ state.gravity.toFixed(2) }}</b></span>
        <input v-model.number="gravityModel" type="range" min="0" max="2" step="0.05" />
      </label>
      <label class="lab-field">
        <span class="lab-label">时间倍率 <b>{{ state.speed.toFixed(2) }}×</b></span>
        <input v-model.number="speedModel" type="range" min="0.25" max="2" step="0.05" />
      </label>
      <label class="lab-field">
        <span class="lab-label">轨迹长度 <b>{{ Math.round(state.trail) }}</b></span>
        <input v-model.number="trailModel" type="range" min="0" max="96" step="4" />
      </label>
      <div class="lab-field">
        <span class="lab-label">单步调试</span>
        <span class="lab-field-row">
          <button type="button" class="lab-btn small" :disabled="canRun" @click="stepOnce">单步 1/120 秒</button>
          <span class="lab-caption">只在暂停时可用</span>
        </span>
      </div>
      <div class="lab-field">
        <span class="lab-label">运行信息</span>
        <div class="lab-kv">
          <div><span>暂停原因</span><b>{{ pauseReason }}</b></div>
          <div><span>丢弃的积压</span><b>{{ droppedLabel }}</b></div>
          <div><span>画质</span><b>{{ degraded ? '已降低（DPR 1）' : '标准（DPR ≤ 1.5）' }}</b></div>
        </div>
      </div>
    </template>

    <template #about>
      <section>
        <h2>怎么玩</h2>
        <ul>
          <li>选择模式：点一颗星体查看详情，拖动改变位置，松手后速度归零。</li>
          <li>添加模式：在舞台按下作为出生点，拖动拉出初速度，松手才创建；短按即静止。</li>
          <li>两颗自由星体相撞会合并成一颗，质量相加、速度按动量平均。</li>
          <li>键盘：舞台获得焦点后按空格开始或暂停，Esc 取消选择。</li>
        </ul>
      </section>
      <section>
        <h2>本地处理</h2>
        <p>全部计算发生在当前浏览器，星体与轨迹不上传服务器，也不写入存储。分享链接只包含场景参数。</p>
      </section>
      <section>
        <h2>分享范围</h2>
        <p>链接里只有引力、时间倍率、轨迹长度，以及每颗星体的位置、速度、质量、颜色和锚定状态，数值保留 4 位小数。不包含选择状态、运行进度和个人信息。</p>
      </section>
      <section>
        <h2>边界</h2>
        <p>坐标超过 ±100000 或速度超过 ±1000 会暂停模拟，避免数值发散；最多 24 颗星体、总质量 4800。</p>
      </section>
    </template>
  </LabShell>
  <p v-if="shareFallback" class="lab-main lab-inline-error">
    复制失败，请手动复制：<input class="lab-share-input" :value="shareFallback" readonly @focus="$event.target.select()" />
  </p>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, shallowRef, triggerRef } from 'vue'
import LabShell from '../../components/lab/LabShell.vue'
import { useLabLoop } from '../../composables/useLabLoop'
import { toast } from '../../stores/toast'
import { confirmAction } from '../../stores/confirm'
import { createMapper, drawScene } from '../../lab/gravity/render'
import {
  CENTER,
  FIXED_DT,
  MAX_BODIES,
  VEL_LIMIT,
  WORLD_H,
  WORLD_W,
  addBody,
  advance,
  checkLimits,
  colorOf,
  createPreset,
  fromConfig,
  removeBody,
  resolveCollisions,
  setMass,
  toConfig,
  totalMass,
  validateConfig,
} from '../../lab/gravity/model'
import { SHARE_INVALID_HINT, buildShareUrl, copyText, decodeFragment } from '../../utils/lab/share'

const shellRef = ref(null)
const canvasRef = ref(null)
const stageRef = ref(null)
const state = shallowRef(createPreset('orbit'))
const version = ref(0)
const selectedId = ref(null)
const mode = ref('select')
const importHint = ref('')
const shareFallback = ref('')
const degraded = ref(false)
const drag = ref({ active: false, x: 0, y: 0, vx: 0, vy: 0 })

let dragInfo = null
let ctx = null
let size = { w: 800, h: 520, dpr: 1 }
let resizeObserver = null

const bump = () => {
  triggerRef(state)
  version.value += 1
}

const bodies = computed(() => {
  void version.value
  return state.value.bodies
})
const totalMassValue = computed(() => {
  void version.value
  return totalMass(state.value)
})
const selected = computed(() => {
  void version.value
  return bodies.value.find((body) => body.id === selectedId.value) || null
})
const canRun = computed(() => !loop.manual.value && !state.value.overflow)
const pauseReason = computed(() => (state.value.overflow ? '数值超出安全范围' : loop.statusText.value))
const droppedLabel = computed(() => `${(state.value.dropped * 1000).toFixed(0)} 毫秒`)
const perfBadge = computed(() => {
  const perf = loop.perf.value
  const payload = {
    fps: perf.fps,
    p50: perf.p50,
    p95: perf.p95,
    bodies: bodies.value.length,
    dpr: size.dpr,
    degraded: degraded.value,
  }
  return JSON.stringify(payload)
})
const statusText = computed(() => {
  if (state.value.overflow) return '超出安全范围 · 已暂停'
  return loop.statusText.value
})
const stageHint = computed(() => importHint.value)
const showStageHint = computed(() => Boolean(importHint.value) && !loop.running.value)
const stageAria = computed(() => {
  const list = bodies.value
    .map((body, index) => `第 ${index + 1} 颗，质量 ${Math.round(body.mass)}，位置 ${Math.round(body.x)} 与 ${Math.round(body.y)}${body.anchored ? '，锚定' : ''}`)
    .join('；')
  return `引力沙盒舞台，当前 ${bodies.value.length} 颗星体${list ? `：${list}` : '，暂无星体'}。按空格开始或暂停。`
})

const round = (value) => Math.round(value * 10) / 10
const clamp = (value, min, max) => Math.min(max, Math.max(min, value))

const mapNow = () => createMapper(size.w, size.h)

const resize = () => {
  const canvas = canvasRef.value
  if (!canvas) return
  const rect = canvas.getBoundingClientRect()
  const dpr = Math.min(window.devicePixelRatio || 1, degraded.value ? 1 : 1.5)
  size = { w: Math.max(1, rect.width), h: Math.max(1, rect.height), dpr }
  canvas.width = Math.max(1, Math.round(rect.width * dpr))
  canvas.height = Math.max(1, Math.round(rect.height * dpr))
  if (!ctx) ctx = canvas.getContext('2d')
  loop.requestDraw()
}

const paint = () => {
  const canvas = canvasRef.value
  if (!canvas || !ctx) return
  ctx.setTransform(size.dpr, 0, 0, size.dpr, 0, 0)
  drawScene(ctx, state.value, {
    width: size.w,
    height: size.h,
    selectedId: selectedId.value,
    drag: drag.value,
    showTrails: state.value.trail > 0,
    theme: {
      bgA: '#0b0f11',
      bgB: '#121a1f',
      grid: 'rgba(148,163,184,0.12)',
      border: 'rgba(148,163,184,0.3)',
      accent: '#a5b4fc',
      muted: '#94a3b8',
    },
  })
}

const loop = useLabLoop({
  stage: stageRef,
  fps: 60,
  autoStart: true,
  respectReduced: false,
  onFrame: (dt) => {
    if (dt > 0 && !state.value.overflow) {
      const result = advance(state.value, dt)
      if (result.merges) bump()
      if (result.overflow) {
        loop.setPaused(true)
        bump()
      }
    }
    paint()
    const p50 = loop.perf.value.p50
    if (!degraded.value && p50 > 26 && loop.perf.value.frames > 40) {
      degraded.value = true
      resize()
    }
  },
})

const toggleRun = () => {
  if (state.value.overflow) {
    toast('模拟已因数值超出安全范围暂停，请先恢复默认场景', 'warning')
    return
  }
  if (loop.manual.value) loop.setPaused(false)
  else loop.setPaused(true)
  importHint.value = ''
  loop.start()
  loop.requestDraw()
}

const setMode = (next) => {
  mode.value = next
  dragInfo = null
  drag.value = { active: false, x: 0, y: 0, vx: 0, vy: 0 }
  importHint.value = ''
  loop.requestDraw()
}

const pointerPosition = (event) => {
  const rect = canvasRef.value.getBoundingClientRect()
  return { x: event.clientX - rect.left, y: event.clientY - rect.top }
}

const pickBody = (world) => {
  const map = mapNow()
  const hitRadius = 22 / Math.max(0.0001, map.scale)
  let best = null
  let bestDist = Infinity
  for (const body of state.value.bodies) {
    const dist = Math.hypot(body.x - world.x, body.y - world.y)
    if (dist <= Math.max(hitRadius, 4) && dist < bestDist) {
      best = body
      bestDist = dist
    }
  }
  return best
}

const onPointerDown = (event) => {
  if (event.button !== undefined && event.button !== 0) return
  event.preventDefault()
  try { canvasRef.value.setPointerCapture?.(event.pointerId) } catch { /* 合成或已失效的指针，忽略 */ }
  canvasRef.value.focus({ preventScroll: true })
  const local = pointerPosition(event)
  const world = mapNow().toWorld(local.x, local.y)
  importHint.value = ''

  if (mode.value === 'select') {
    const hit = pickBody(world)
    if (!hit) {
      selectedId.value = null
      bump()
      loop.requestDraw()
      return
    }
    selectedId.value = hit.id
    hit.hold = true
    dragInfo = {
      type: 'body',
      id: hit.id,
      dx: hit.x - world.x,
      dy: hit.y - world.y,
      start: { x: hit.x, y: hit.y, vx: hit.vx, vy: hit.vy },
      moved: false,
    }
    loop.requestDraw()
    return
  }

  if (state.value.bodies.length >= MAX_BODIES) {
    toast('最多 24 颗星体，先删除一颗再添加', 'warning')
    return
  }
  const spawn = {
    x: clamp(world.x, 0, WORLD_W),
    y: clamp(world.y, 0, WORLD_H),
  }
  drag.value = { active: true, x: spawn.x, y: spawn.y, vx: 0, vy: 0 }
  dragInfo = { type: 'add', spawn }
  loop.requestDraw()
}

const onPointerMove = (event) => {
  if (!dragInfo) return
  const local = pointerPosition(event)
  const world = mapNow().toWorld(local.x, local.y)

  if (dragInfo.type === 'body') {
    const body = state.value.bodies.find((item) => item.id === dragInfo.id)
    if (!body) return
    const nx = clamp(world.x + dragInfo.dx, 0, WORLD_W)
    const ny = clamp(world.y + dragInfo.dy, 0, WORLD_H)
    if (Math.hypot(nx - dragInfo.start.x, ny - dragInfo.start.y) > 0.5) dragInfo.moved = true
    body.x = nx
    body.y = ny
    body.vx = 0
    body.vy = 0
    bump()
    loop.requestDraw()
    return
  }

  drag.value = {
    active: true,
    x: dragInfo.spawn.x,
    y: dragInfo.spawn.y,
    vx: clamp((world.x - dragInfo.spawn.x) * 2, -400, 400),
    vy: clamp((world.y - dragInfo.spawn.y) * 2, -400, 400),
  }
  loop.requestDraw()
}

const finishBodyDrag = (commit) => {
  const body = state.value.bodies.find((item) => item.id === dragInfo.id)
  if (!body) return
  body.hold = false
  if (commit) {
    body.vx = 0
    body.vy = 0
  } else {
    body.x = dragInfo.start.x
    body.y = dragInfo.start.y
    body.vx = dragInfo.start.vx
    body.vy = dragInfo.start.vy
  }
  bump()
}

const onPointerUp = (event) => {
  if (!dragInfo) return
  if (dragInfo.type === 'body') {
    finishBodyDrag(true)
  } else {
    const created = addBody(state.value, {
      x: dragInfo.spawn.x,
      y: dragInfo.spawn.y,
      vx: drag.value.vx,
      vy: drag.value.vy,
      mass: 20,
      palette: 'ice',
    })
    if (!created.ok) toast(created.message, 'warning')
    drag.value = { active: false, x: 0, y: 0, vx: 0, vy: 0 }
    bump()
  }
  dragInfo = null
  try { canvasRef.value?.releasePointerCapture?.(event.pointerId) } catch { /* 已释放的指针，忽略 */ }
  loop.requestDraw()
}

const cancelDrag = () => {
  if (!dragInfo) return
  if (dragInfo.type === 'body') finishBodyDrag(false)
  else drag.value = { active: false, x: 0, y: 0, vx: 0, vy: 0 }
  dragInfo = null
  loop.requestDraw()
}

const onPointerCancel = () => {
  cancelDrag()
}

const onStageKeydown = (event) => {
  if (event.key === ' ') {
    event.preventDefault()
    toggleRun()
    return
  }
  if (event.key === 'Escape') {
    cancelDrag()
    selectedId.value = null
    bump()
    loop.requestDraw()
  }
}

const onMassInput = (event) => {
  if (!selected.value) return
  const result = setMass(state.value, selected.value.id, Number(event.target.value))
  if (!result.ok) {
    toast(result.message, 'warning')
    event.target.value = String(selected.value.mass)
    return
  }
  bump()
  loop.requestDraw()
}

const onPositionChange = (event, axis) => {
  if (!selected.value) return
  const value = Number(event.target.value)
  if (!Number.isFinite(value)) {
    event.target.value = String(round(selected.value[axis]))
    return
  }
  selected.value[axis] = clamp(value, 0, axis === 'x' ? WORLD_W : WORLD_H)
  bump()
  loop.requestDraw()
}

const onVelocityChange = (event, axis) => {
  if (!selected.value) return
  const value = Number(event.target.value)
  if (!Number.isFinite(value)) {
    event.target.value = String(round(selected.value[axis]))
    return
  }
  selected.value[axis] = clamp(value, -VEL_LIMIT, VEL_LIMIT)
  bump()
  loop.requestDraw()
}

const toggleAnchored = (event) => {
  if (!selected.value) return
  selected.value.anchored = event.target.checked
  if (selected.value.anchored) {
    selected.value.vx = 0
    selected.value.vy = 0
  }
  bump()
  loop.requestDraw()
}

const deleteSelected = () => {
  if (!selected.value) return
  removeBody(state.value, selected.value.id)
  selectedId.value = null
  bump()
  loop.requestDraw()
}

const addToCenter = () => {
  const created = addBody(state.value, {
    x: CENTER.x,
    y: CENTER.y,
    vx: 0,
    vy: 0,
    mass: 20,
    palette: 'mint',
  })
  if (!created.ok) {
    toast(created.message, 'warning')
    return
  }
  selectedId.value = created.body.id
  bump()
  loop.requestDraw()
}

const modified = () => {
  const current = JSON.stringify(toConfig(state.value))
  const pristine = createPreset(state.value.presetId === 'custom' ? 'orbit' : state.value.presetId)
  return current !== JSON.stringify(toConfig(pristine))
}

const setPreset = (presetId) => {
  state.value = createPreset(presetId)
  selectedId.value = null
  dragInfo = null
  drag.value = { active: false, x: 0, y: 0, vx: 0, vy: 0 }
  importHint.value = ''
  bump()
  loop.requestDraw()
}

const confirmDiscard = async (message) => {
  loop.setOverlay(true)
  const ok = await confirmAction({ title: '丢弃当前改动？', message, label: '继续切换', danger: true })
  loop.setOverlay(false)
  return ok
}

const onPresetChange = async (event) => {
  const next = event.target.value
  if (next === state.value.presetId) return
  if (next === 'custom') return
  if (bodies.value.length && modified() && !(await confirmDiscard('切换预设会把当前场景换成预设里的星体配置。'))) {
    event.target.value = state.value.presetId
    return
  }
  setPreset(next)
}

const resetPreset = async () => {
  const presetId = state.value.presetId === 'custom' ? 'orbit' : state.value.presetId
  if (bodies.value.length && modified() && !(await confirmDiscard('重置会把星体恢复到预设位置和速度。'))) return
  setPreset(presetId)
  toast('已恢复预设场景', 'success')
}

const stepOnce = () => {
  if (canRun.value) return
  if (state.value.overflow) {
    toast('请先恢复默认场景', 'warning')
    return
  }
  const dt = FIXED_DT / Math.max(0.05, state.value.speed)
  advance(state.value, dt, { recordTrails: true })
  resolveCollisions(state.value)
  checkLimits(state.value)
  bump()
  loop.requestDraw()
}

const gravityModel = computed({
  get: () => state.value.gravity,
  set: (value) => {
    state.value.gravity = value
    bump()
    loop.requestDraw()
  },
})
const speedModel = computed({
  get: () => state.value.speed,
  set: (value) => {
    state.value.speed = value
    bump()
    loop.requestDraw()
  },
})
const trailModel = computed({
  get: () => state.value.trail,
  set: (value) => {
    state.value.trail = value
    for (const body of state.value.bodies) {
      while (body.trail.length > value * 2) body.trail.splice(0, 2)
    }
    bump()
    loop.requestDraw()
  },
})

const copySnapshot = async () => {
  loop.setPaused(true)
  loop.requestDraw()
  let url = ''
  try {
    if (state.value.overflow) throw new Error('场景超出安全范围，先恢复再分享')
    url = buildShareUrl('gravity', toConfig(state.value))
  } catch (error) {
    toast(error.message || '无法生成快照链接', 'error')
    return
  }
  const result = await copyText(url)
  if (result.ok) {
    shareFallback.value = ''
    toast('快照链接已复制，打开后会载入同一场景并保持暂停', 'success')
  } else {
    shareFallback.value = url
    shellRef.value?.openSettings()
    toast('浏览器拒绝写入剪贴板，已展开可手动复制的链接', 'warning')
  }
}

const readShare = () => {
  if (!location.hash || !location.hash.startsWith('#lab=')) return
  const result = decodeFragment(location.hash, 'gravity', validateConfig)
  if (!result.ok) {
    importHint.value = SHARE_INVALID_HINT
    toast(SHARE_INVALID_HINT, 'warning')
    return
  }
  state.value = fromConfig(result.config)
  loop.setPaused(true)
  selectedId.value = null
  importHint.value = '快照已载入，点击开始运行'
  bump()
  loop.requestDraw()
}

onMounted(() => {
  stageRef.value = shellRef.value?.stageRef || null
  resize()
  resizeObserver = new ResizeObserver(() => resize())
  if (canvasRef.value) resizeObserver.observe(canvasRef.value)
  readShare()
  if (loop.reduced.value) loop.setPaused(true)
  if (!state.value.overflow) loop.start()
  loop.requestDraw()
})

onBeforeUnmount(() => {
  resizeObserver?.disconnect()
  resizeObserver = null
  dragInfo = null
})
</script>

<style scoped src="../../assets/lab.css"></style>

<style scoped>
.lab-panel {
  margin-top: 14px;
  padding: 14px 16px 16px;
  border: 1px solid var(--border-color);
  border-radius: 12px;
  background: var(--bg-card);
}
.lab-panel-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 12px;
}
.lab-chip-row {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.lab-chip {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  min-height: 30px;
  padding: 3px 9px;
  border-radius: 8px;
  border: 1px solid var(--border-color);
  background: var(--bg-secondary);
  color: var(--text-secondary);
  font-family: inherit;
  font-size: 12px;
  font-variant-numeric: tabular-nums;
  cursor: pointer;
}
.lab-chip .dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--chip, var(--primary-color));
}
.lab-chip.active {
  border-color: var(--primary-color);
  color: var(--text-primary);
  background: var(--bg-active);
}
.lab-chip.anchored {
  border-style: dashed;
}
.lab-panel-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
  gap: 14px 18px;
}
.lab-field-row {
  display: flex;
  gap: 8px;
  align-items: center;
}
.lab-field-row input[type='number'] {
  width: 100%;
  min-width: 0;
}
.lab-check {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-size: 12.5px;
  color: var(--text-secondary);
  min-height: 40px;
}
.lab-caption {
  color: var(--text-muted);
  font-size: 11.5px;
  line-height: 1.6;
}
.lab-share-input {
  width: 100%;
  margin-top: 6px;
  padding: 8px 10px;
  border-radius: 8px;
  border: 1px solid var(--border-color);
  background: var(--bg-input);
  color: var(--text-primary);
  font-size: 12px;
}
</style>
