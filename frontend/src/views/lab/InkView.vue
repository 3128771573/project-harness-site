<template>
  <LabShell
    ref="shellRef"
    kicker="LAB 02 · INK"
    title="流光画布"
    hint="按住拖动，画出一束流光。笔尖会拨动附近的流场，停手后颜色还会舒展一会儿；你可以换三种底色和质感。"
    stage-label="流光画布舞台：按住并拖动即可作画"
    stage-class="touch-none"
  >
    <template #head-actions>
      <span class="lab-status" :class="{ running: loop.running.value }"><span class="dot" />{{ statusText }}</span>
    </template>

    <template #badges>
      <span class="lab-badge accent">{{ INK_PRESETS[state.preset].label }}</span>
      <span class="lab-badge">{{ state.active }} 笔触粒子 / {{ state.capacity }}</span>
      <span class="lab-badge">{{ paused ? '已暂停' : frozen ? '已静止' : '流动中' }}</span>
    </template>

    <template #overlay-left>
      <button type="button" class="lab-btn small pointer-btn" @click="togglePause">
        {{ paused ? '继续' : '暂停' }}
      </button>
    </template>

    <template #stage>
      <canvas
        ref="canvasRef"
        tabindex="0"
        role="application"
        aria-label="流光画布。按住拖动作画，空格切换暂停。"
        @pointerdown="onPointerDown"
        @pointermove="onPointerMove"
        @pointerup="onPointerUp"
        @pointercancel="onPointerCancel"
        @lostpointercapture="onPointerCancel"
        @keydown="onKeydown"
      />
      <p v-if="frozen" class="lab-stage-hint">余韵已经落定。再拖一笔，颜色会重新流动。</p>
      <p v-else-if="paused" class="lab-stage-hint">已暂停，点击继续让笔迹流动；现在落笔会留下静态笔迹。</p>
      <p v-else-if="!state.strokes" class="lab-stage-hint">按住拖动，画出一束流光。不会画画也没关系，先乱涂一笔看看。</p>
    </template>

    <template #tools>
      <div class="lab-tool-group">
        <div class="lab-seg" role="group" aria-label="预设">
          <button
            v-for="id in PRESET_IDS"
            :key="id"
            type="button"
            :aria-pressed="state.preset === id"
            @click="choosePreset(id)"
          >
            {{ INK_PRESETS[id].label }}
          </button>
        </div>
        <span class="lab-caption">{{ INK_PRESETS[state.preset].hint }}</span>
      </div>
      <div class="lab-tool-group">
        <button type="button" class="lab-btn" @click="clearCanvas">清空</button>
        <button type="button" class="lab-btn" :disabled="exporting" @click="exportPng">
          {{ exporting ? '正在生成…' : '导出 PNG' }}
        </button>
        <button type="button" class="lab-btn" @click="copyParams">复制参数链接</button>
      </div>
    </template>

    <template #more>
      <label class="lab-field">
        <span class="lab-label">画笔大小 <b>{{ Math.round(state.brush) }} px</b></span>
        <input v-model.number="brushModel" type="range" min="8" max="80" step="1" />
      </label>
      <label class="lab-field">
        <span class="lab-label">流动强度 <b>{{ state.strength.toFixed(2) }}</b></span>
        <input v-model.number="strengthModel" type="range" min="0" max="2" step="0.05" />
      </label>
      <label class="lab-field">
        <span class="lab-label">余韵 <b>{{ state.afterglow.toFixed(1) }} 秒</b></span>
        <input v-model.number="afterglowModel" type="range" min="0.5" max="5" step="0.1" />
      </label>
      <div class="lab-field">
        <span class="lab-label">流动控制</span>
        <button
          type="button"
          class="lab-btn small"
          :aria-pressed="continuous"
          @click="toggleContinuous"
        >
          {{ continuous ? '关闭持续流动' : '开启持续流动' }}
        </button>
        <span class="lab-caption">持续流动会一直缓慢游动；关闭后按余韵自然停下。</span>
      </div>
      <div class="lab-field">
        <span class="lab-label">键盘与示例</span>
        <span class="lab-field-row">
          <button type="button" class="lab-btn small" @click="tryStroke">试一笔</button>
          <button type="button" class="lab-btn small" @click="togglePause">{{ paused ? '继续流动' : '暂停流动' }}</button>
        </span>
        <span class="lab-caption">舞台获得焦点后按空格暂停或继续；试一笔会画出一条示例曲线。</span>
      </div>
      <div class="lab-field">
        <span class="lab-label">流场种子</span>
        <span class="lab-field-row">
          <b class="lab-mono">{{ state.seed }}</b>
          <button type="button" class="lab-btn small" @click="reseedFlow">换一个</button>
        </span>
      </div>
      <div class="lab-field">
        <span class="lab-label">恢复</span>
        <button type="button" class="lab-btn small danger" @click="restoreDefaults">恢复默认设置</button>
      </div>
      <div class="lab-field">
        <span class="lab-label">运行信息</span>
        <div class="lab-kv">
          <div><span>暂停原因</span><b>{{ loop.statusText.value }}</b></div>
          <div><span>画布尺寸</span><b>{{ Math.round(size.w) }} × {{ Math.round(size.h) }}</b></div>
          <div><span>DPR</span><b>{{ size.dpr }}</b></div>
          <div><span>笔触沉积</span><b>{{ state.strokes }} 笔</b></div>
        </div>
      </div>
    </template>

    <template #about>
      <section>
        <h2>怎么玩</h2>
        <ul>
          <li>按住拖动即可落笔，速度越快笔触越长；停手后会顺着流场再舒展一会儿。</li>
          <li>极光细长柔亮、熔光厚而卷曲、水墨低饱和叠加，三组预设的底色、色板和流速都不同。</li>
          <li>暂停后落笔留下静态笔迹，不会自己解除暂停；空格切换暂停。</li>
        </ul>
      </section>
      <section>
        <h2>本地处理</h2>
        <p>流场、笔触和导出都在当前浏览器完成，画作不上传服务器，也不写入存储。清空或关闭页面后无法恢复，需要保留请先导出 PNG。</p>
      </section>
      <section>
        <h2>分享范围</h2>
        <p>复制的链接只包含预设、画笔大小、流动强度、余韵和流场种子，不包含你的笔迹。导入后会从一张空白画布开始。</p>
      </section>
      <section>
        <h2>画质</h2>
        <p>活跃笔触粒子桌面最多 1800、窄屏最多 700，到上限会复用最早的笔触；设备吃紧时会降低 DPR，笔迹会略软。</p>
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
import {
  INK_PRESETS,
  PRESET_IDS,
  addVortex,
  clearInk,
  createInkState,
  hasInk,
  inkConfig,
  plantStroke,
  reseed,
  setPreset,
  stepInk,
  validateInkConfig,
} from '../../lab/ink/model'
import { SHARE_INVALID_HINT, buildShareUrl, copyText, decodeFragment } from '../../utils/lab/share'

const shellRef = ref(null)
const canvasRef = ref(null)
const stageRef = ref(null)
const state = shallowRef(createInkState())
const version = ref(0)
const continuous = ref(false)
const frozen = ref(true)
const exporting = ref(false)
const shareFallback = ref('')
const importHint = ref('')
const reduced = ref(false)

let ctx = null
let buffer = null
let bufferCtx = null
let size = { w: 900, h: 520, dpr: 1 }
let resizeObserver = null
let drawing = false
let activePointer = null
let lastPoint = null
let lastMoveAt = 0
let lastInputAt = 0
let moveCounter = 0
let sampleDrawn = false
let resizeTimer = 0

const bump = () => {
  triggerRef(state)
  version.value += 1
}

const paused = computed(() => loop.manual.value)
const statusText = computed(() => {
  if (paused.value) return '已暂停'
  if (loop.reduced.value) return '减少动态效果'
  if (frozen.value) return '已静止'
  return '流动中'
})
const brushModel = computed({
  get: () => state.value.brush,
  set: (value) => {
    state.value.brush = clampNum(value, 8, 80, 28)
    bump()
  },
})
const strengthModel = computed({
  get: () => state.value.strength,
  set: (value) => {
    state.value.strength = clampNum(value, 0, 2, 1)
    bump()
  },
})
const afterglowModel = computed({
  get: () => state.value.afterglow,
  set: (value) => {
    state.value.afterglow = clampNum(value, 0.5, 5, 2.5)
    bump()
  },
})

function clampNum(value, min, max, fallback) {
  const num = Number(value)
  if (!Number.isFinite(num)) return fallback
  return Math.min(max, Math.max(min, num))
}

const loop = useLabLoop({
  stage: stageRef,
  fps: 60,
  autoStart: false,
  respectReduced: false,
  onFrame: (dt) => {
    const now = performance.now()
    if (!ctx) return
    if (dt > 0 && !paused.value) {
      if (continuous.value) {
        // 持续流动：画一层缓慢移动的雾，保持画面在动
        paintHaze(dt)
      }
      const alive = stepInk(state.value, dt, drawSegment)
      if (alive) {
        frozen.value = false
        lastMoveAt = now
      } else if (!continuous.value && now - Math.max(lastInputAt, lastMoveAt) > state.value.afterglow * 1000) {
        frozen.value = true
        loop.stop()
      }
    }
    paint()
    bumpCounts()
  },
})

let lastCountAt = 0
const bumpCounts = () => {
  const now = performance.now()
  if (now - lastCountAt < 120) return
  lastCountAt = now
  bump()
}

const paintHaze = (dt) => {
  const preset = INK_PRESETS[state.value.preset]
  if (!preset.additive) return
  const rect = { w: size.w, h: size.h }
  const t = performance.now() / 8000
  ctx.save()
  ctx.globalCompositeOperation = 'lighter'
  ctx.globalAlpha = 0.05
  for (let i = 0; i < 3; i += 1) {
    const cx = rect.w * (0.3 + 0.2 * i) + Math.sin(t + i) * rect.w * 0.12
    const cy = rect.h * (0.4 + 0.15 * i) + Math.cos(t * 1.3 + i) * rect.h * 0.1
    const radius = Math.max(rect.w, rect.h) * 0.35
    const gradient = ctx.createRadialGradient(cx, cy, 0, cx, cy, radius)
    gradient.addColorStop(0, preset.colors[i % preset.colors.length])
    gradient.addColorStop(1, 'rgba(0,0,0,0)')
    ctx.fillStyle = gradient
    ctx.beginPath()
    ctx.arc(cx, cy, radius, 0, Math.PI * 2)
    ctx.fill()
  }
  ctx.restore()
}

const drawBackground = (target, w, h, preset) => {
  const gradient = target.createLinearGradient(0, 0, w, h)
  gradient.addColorStop(0, preset.bg[0])
  gradient.addColorStop(0.55, preset.bg[1])
  gradient.addColorStop(1, preset.bg[2])
  target.fillStyle = gradient
  target.fillRect(0, 0, w, h)
  if (!preset.additive) {
    target.save()
    target.globalAlpha = 0.06
    target.fillStyle = '#1f2937'
    for (let i = 0; i < 70; i += 1) {
      const x = ((i * 97) % w) + ((i * 13) % 7)
      const y = ((i * 61) % h) + ((i * 29) % 11)
      target.fillRect(x, y, 1, 1)
    }
    target.restore()
  }
}

const paint = () => {
  if (!ctx) return
  const preset = INK_PRESETS[state.value.preset]
  ctx.setTransform(size.dpr, 0, 0, size.dpr, 0, 0)
  drawBackground(ctx, size.w, size.h, preset)
  if (buffer) ctx.drawImage(buffer, 0, 0, size.w, size.h)
  if (continuous.value && preset.additive) paintHaze(0)
}

const drawSegment = (seg) => {
  if (!bufferCtx) return
  bufferCtx.globalAlpha = Math.min(1, Math.max(0.01, seg.alpha))
  bufferCtx.strokeStyle = seg.color
  bufferCtx.lineWidth = Math.max(0.6, seg.width)
  bufferCtx.lineCap = 'round'
  bufferCtx.beginPath()
  bufferCtx.moveTo(seg.x0, seg.y0)
  bufferCtx.lineTo(seg.x1, seg.y1)
  bufferCtx.stroke()
  bufferCtx.globalAlpha = 1
}

const ensureBuffer = (w, h) => {
  const next = document.createElement('canvas')
  next.width = Math.max(1, Math.round(w))
  next.height = Math.max(1, Math.round(h))
  const nextCtx = next.getContext('2d')
  if (buffer && buffer.width > 1 && buffer.height > 1) {
    nextCtx.drawImage(buffer, 0, 0, next.width, next.height)
    const sx = next.width / buffer.width
    const sy = next.height / buffer.height
    for (const particle of state.value.particles) {
      if (!particle) continue
      particle.x *= sx
      particle.y *= sy
      particle.px *= sx
      particle.py *= sy
    }
    for (const vortex of state.value.vortices) {
      vortex.x *= sx
      vortex.y *= sy
    }
  }
  buffer = next
  bufferCtx = nextCtx
}

const applyCapacity = () => {
  const narrow = size.w < 720
  reduced.value = window.matchMedia('(prefers-reduced-motion: reduce)').matches
  const target = reduced.value || narrow ? 700 : 1800
  if (state.value.capacity !== target) {
    const pool = state.value.particles
    state.value.capacity = target
    const next = new Array(target)
    for (let i = 0; i < Math.min(target, pool.length); i += 1) next[i] = pool[i]
    state.value.particles = next
  }
}

const resize = () => {
  const canvas = canvasRef.value
  if (!canvas) return
  const rect = canvas.getBoundingClientRect()
  const dpr = Math.min(window.devicePixelRatio || 1, 1.5)
  const first = !buffer
  if (!first && Math.abs(rect.width - size.w) < 1 && Math.abs(rect.height - size.h) < 1 && dpr === size.dpr) return
  size = { w: Math.max(1, rect.width), h: Math.max(1, rect.height), dpr }
  canvas.width = Math.max(1, Math.round(rect.width * dpr))
  canvas.height = Math.max(1, Math.round(rect.height * dpr))
  if (!ctx) ctx = canvas.getContext('2d')
  ensureBuffer(size.w, size.h)
  applyCapacity()
  if (first && !sampleDrawn) {
    sampleDrawn = true
    drawSample()
  }
  if (!frozen.value) loop.start()
  loop.requestDraw()
}

const drawSample = () => {
  const w = size.w
  const h = size.h
  const preset = INK_PRESETS[state.value.preset]
  bufferCtx.clearRect(0, 0, buffer.width, buffer.height)
  const points = []
  for (let i = 0; i <= 60; i += 1) {
    const t = i / 60
    points.push({ x: w * (0.18 + t * 0.64), y: h * (0.58 - Math.sin(t * Math.PI * 1.6) * 0.18) })
  }
  bufferCtx.lineCap = 'round'
  for (let i = 1; i < points.length; i += 1) {
    drawSegment({
      x0: points[i - 1].x,
      y0: points[i - 1].y,
      x1: points[i].x,
      y1: points[i].y,
      width: state.value.brush * preset.widthScale * 0.6,
      color: preset.colors[i % preset.colors.length],
      alpha: preset.alpha * 0.8,
    })
  }
  loop.requestDraw()
}

const wake = () => {
  frozen.value = false
  lastInputAt = performance.now()
  lastMoveAt = lastInputAt
  if (!paused.value) {
    loop.setPaused(false)
    loop.start()
  }
}

const toLocal = (event) => {
  const rect = canvasRef.value.getBoundingClientRect()
  return { x: event.clientX - rect.left, y: event.clientY - rect.top }
}

const drawStatic = (from, to) => {
  const preset = INK_PRESETS[state.value.preset]
  drawSegment({
    x0: from.x,
    y0: from.y,
    x1: to.x,
    y1: to.y,
    width: state.value.brush * preset.widthScale,
    color: preset.colors[state.value.strokes % preset.colors.length],
    alpha: preset.alpha * 2.4,
  })
  loop.requestDraw()
}

const onPointerDown = (event) => {
  if (event.pointerType === 'mouse' && event.button !== 0) return
  if (activePointer !== null && event.pointerId !== activePointer) return
  event.preventDefault()
  activePointer = event.pointerId
  try { canvasRef.value.setPointerCapture?.(event.pointerId) } catch { /* 合成或已失效的指针，忽略 */ }
  canvasRef.value.focus({ preventScroll: true })
  if (importHint.value) importHint.value = ''
  const local = toLocal(event)
  if (state.value.strokes === 0 && sampleDrawn) {
    bufferCtx.clearRect(0, 0, buffer.width, buffer.height)
    sampleDrawn = false
  }
  drawing = true
  lastPoint = local
  lastInputAt = performance.now()
  if (paused.value || reduced.value) {
    state.value.strokes += 1
    bump()
    loop.requestDraw()
    return
  }
  plantStroke(state.value, local.x, local.y, local.x, local.y)
  wake()
  bump()
}

const onPointerMove = (event) => {
  if (!drawing || event.pointerId !== activePointer) return
  event.preventDefault()
  const local = toLocal(event)
  if (!lastPoint) {
    lastPoint = local
    return
  }
  const distance = Math.hypot(local.x - lastPoint.x, local.y - lastPoint.y)
  if (distance < 0.4) return
  if (paused.value || reduced.value) {
    drawStatic(lastPoint, local)
  } else {
    plantStroke(state.value, lastPoint.x, lastPoint.y, local.x, local.y)
    moveCounter += 1
    if (moveCounter % 14 === 0) addVortex(state.value, local.x, local.y)
    wake()
  }
  lastPoint = local
  lastInputAt = performance.now()
  bump()
}

const endDraw = (event) => {
  if (activePointer !== null && event?.pointerId !== undefined && event.pointerId !== activePointer) return
  if (drawing) {
    drawing = false
    lastPoint = null
    lastInputAt = performance.now()
  }
  if (activePointer !== null) {
    try { canvasRef.value?.releasePointerCapture?.(activePointer) } catch { /* 已释放的指针，忽略 */ }
    activePointer = null
  }
}

const onPointerUp = (event) => endDraw(event)
const onPointerCancel = (event) => endDraw(event)

const onWindowBlur = () => {
  if (drawing) {
    drawing = false
    lastPoint = null
    activePointer = null
  }
}

const onKeydown = (event) => {
  if (event.key === ' ') {
    event.preventDefault()
    togglePause()
  }
}

const togglePause = () => {
  const next = !paused.value
  loop.setPaused(next)
  if (next) {
    loop.stop()
  } else {
    wake()
  }
  bump()
}

const toggleContinuous = () => {
  continuous.value = !continuous.value
  if (continuous.value) {
    wake()
    toast('持续流动已开启；离开页面或隐藏时仍会停止', 'info')
  } else {
    toast('持续流动已关闭，笔迹会按余韵自然停下', 'info')
  }
  bump()
}

const choosePreset = (presetId) => {
  if (presetId === state.value.preset) return
  const switching = presetId
  setPreset(state.value, switching)
  if (state.value.strokes === 0) {
    drawSample()
  }
  toast('预设已切换：新笔迹使用新配色，已有笔迹保持原色', 'info')
  bump()
}

const clearCanvas = async () => {
  if (hasInk(state.value)) {
    loop.setOverlay(true)
    const ok = await confirmAction({
      title: '清空画布？',
      message: '已经画下的笔迹会被清除，参数设置保留。清空后无法恢复。',
      label: '清空',
      danger: true,
    })
    loop.setOverlay(false)
    if (!ok) return
  }
  clearInk(state.value)
  bufferCtx.clearRect(0, 0, buffer.width, buffer.height)
  sampleDrawn = false
  frozen.value = true
  loop.stop()
  loop.requestDraw()
  bump()
}

const restoreDefaults = async () => {
  if (hasInk(state.value)) {
    loop.setOverlay(true)
    const ok = await confirmAction({
      title: '恢复默认设置？',
      message: '会清空画布并把预设、画笔、强度、余韵全部恢复默认。',
      label: '恢复并清空',
      danger: true,
    })
    loop.setOverlay(false)
    if (!ok) return
  }
  state.value = createInkState({ narrow: size.w < 720 })
  continuous.value = false
  frozen.value = true
  sampleDrawn = false
  ensureBuffer(size.w, size.h)
  bufferCtx.clearRect(0, 0, buffer.width, buffer.height)
  sampleDrawn = true
  drawSample()
  loop.stop()
  loop.requestDraw()
  bump()
}

const reseedFlow = () => {
  const seed = reseed(state.value)
  toast(`流场种子已换成 ${seed}`, 'success')
  bump()
  if (state.value.strokes === 0) drawSample()
}

const sampleCurve = () => {
  const w = size.w
  const h = size.h
  const points = []
  for (let i = 0; i <= 48; i += 1) {
    const t = i / 48
    points.push({ x: w * (0.22 + t * 0.56), y: h * (0.66 - Math.sin(t * Math.PI * 2) * 0.14) })
  }
  return points
}

const tryStroke = () => {
  const points = sampleCurve()
  if (paused.value || reduced.value) {
    for (let i = 1; i < points.length; i += 1) drawStatic(points[i - 1], points[i])
    state.value.strokes += 1
    bump()
    toast('已画出一条静态示例曲线', 'info')
    return
  }
  if (state.value.strokes === 0 && sampleDrawn) {
    bufferCtx.clearRect(0, 0, buffer.width, buffer.height)
    sampleDrawn = false
  }
  for (let i = 1; i < points.length; i += 1) {
    plantStroke(state.value, points[i - 1].x, points[i - 1].y, points[i].x, points[i].y)
  }
  wake()
  bump()
}

const exportPng = async () => {
  if (exporting.value) return
  if (!buffer) return
  exporting.value = true
  try {
    const maxEdge = 2048
    const maxPixels = 4_000_000
    const scale = Math.min(1, maxEdge / Math.max(buffer.width, buffer.height), Math.sqrt(maxPixels / (buffer.width * buffer.height)))
    const out = document.createElement('canvas')
    out.width = Math.max(1, Math.round(buffer.width * scale))
    out.height = Math.max(1, Math.round(buffer.height * scale))
    const outCtx = out.getContext('2d')
    if (!outCtx) throw new Error('当前浏览器不支持导出')
    drawBackground(outCtx, out.width, out.height, INK_PRESETS[state.value.preset])
    outCtx.drawImage(buffer, 0, 0, out.width, out.height)
    const blob = await new Promise((resolve) => out.toBlob(resolve, 'image/png'))
    if (!blob || blob.size === 0) throw new Error('生成图片失败，请重试')
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `harness-ink-${state.value.preset}-${Date.now()}.png`
    document.body.appendChild(link)
    link.click()
    link.remove()
    setTimeout(() => URL.revokeObjectURL(url), 5000)
    toast('已导出 PNG，包含当前底色和笔迹', 'success')
  } catch (error) {
    toast(`导出失败：${error.message || '未知原因'}`, 'error')
  } finally {
    exporting.value = false
  }
}

const copyParams = async () => {
  let url = ''
  try {
    url = buildShareUrl('ink', inkConfig(state.value))
  } catch (error) {
    toast(error.message || '无法生成参数链接', 'error')
    return
  }
  const result = await copyText(url)
  if (result.ok) {
    shareFallback.value = ''
    toast('参数链接已复制：只包含配色和流动设置，不包含笔迹', 'success')
  } else {
    shareFallback.value = url
    shellRef.value?.openSettings()
    toast('浏览器拒绝写入剪贴板，已展开可手动复制的链接', 'warning')
  }
}

const readShare = () => {
  if (!location.hash || !location.hash.startsWith('#lab=')) return
  const result = decodeFragment(location.hash, 'ink', validateInkConfig)
  if (!result.ok) {
    importHint.value = SHARE_INVALID_HINT
    toast(SHARE_INVALID_HINT, 'warning')
    return
  }
  state.value = createInkState({ ...result.config, narrow: size.w < 720 })
  ensureBuffer(size.w, size.h)
  bufferCtx.clearRect(0, 0, buffer.width, buffer.height)
  sampleDrawn = true
  drawSample()
  importHint.value = '配色和流动设置已载入，现在可以画一笔'
  frozen.value = true
  loop.setPaused(true)
  bump()
}

onMounted(() => {
  stageRef.value = shellRef.value?.stageRef || null
  reduced.value = window.matchMedia('(prefers-reduced-motion: reduce)').matches
  resize()
  resizeObserver = new ResizeObserver(() => {
    window.clearTimeout(resizeTimer)
    resizeTimer = window.setTimeout(() => resize(), 120)
  })
  if (canvasRef.value) resizeObserver.observe(canvasRef.value)
  window.addEventListener('blur', onWindowBlur)
  readShare()
  loop.requestDraw()
})

onBeforeUnmount(() => {
  window.clearTimeout(resizeTimer)
  window.removeEventListener('blur', onWindowBlur)
  resizeObserver?.disconnect()
  resizeObserver = null
  buffer = null
  bufferCtx = null
  ctx = null
})
</script>

<style scoped src="../../assets/lab.css"></style>

<style scoped>
.lab-mono {
  font-variant-numeric: tabular-nums;
  color: var(--text-primary);
  font-weight: 600;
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
