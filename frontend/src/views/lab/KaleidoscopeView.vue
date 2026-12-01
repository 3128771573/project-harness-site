<template>
  <LabShell
    ref="shellRef"
    kicker="LAB 03 · KALEIDOSCOPE"
    title="镜面万花筒"
    hint="在圆盘里画一笔，它会沿镜面重复成对称纹样。六面、八面、十二面是三张不同的画布。"
    stage-label="镜面万花筒圆盘：在圆内按住拖动绘画"
    stage-class="touch-none"
  >
    <template #head-actions>
      <span class="lab-status" :class="{ running: loop.running.value }"><span class="dot" />{{ statusText }}</span>
    </template>

    <template #badges>
      <span class="lab-badge accent">{{ state.sectors }} 面</span>
      <span class="lab-badge">可撤销 {{ state.strokes.length }} 笔</span>
      <span class="lab-badge">{{ PALETTES[state.palette].label }}</span>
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
        aria-label="镜面万花筒画布。按住拖动绘画，Ctrl 加 Z 撤销，Ctrl 加 Shift 加 Z 重做。"
        @pointerdown="onPointerDown"
        @pointermove="onPointerMove"
        @pointerup="onPointerUp"
        @pointercancel="onPointerCancel"
        @lostpointercapture="onPointerCancel"
      />
      <p v-if="!state.strokes.length && !deposited" class="lab-stage-hint">
        在圆内画一笔，看它变成对称纹样。下面还有“试画纹样”可以看示例。
      </p>
      <p v-else-if="paused" class="lab-stage-hint">已暂停旋转。仍然可以在圆内落笔。</p>
    </template>

    <template #tools>
      <div class="lab-tool-group">
        <div class="lab-seg" role="group" aria-label="镜面数">
          <button
            v-for="count in SECTORS"
            :key="count"
            type="button"
            :aria-pressed="state.sectors === count"
            @click="changeSectors(count)"
          >
            {{ count }} 面
          </button>
        </div>
      </div>
      <div class="lab-tool-group">
        <button type="button" class="lab-btn small" :disabled="!state.strokes.length" @click="undo" title="撤销上一步">
          撤销
        </button>
        <button type="button" class="lab-btn small" :disabled="!state.redo.length" @click="redo" title="重做">
          重做
        </button>
        <button type="button" class="lab-btn" @click="clearCanvas">清空</button>
        <button type="button" class="lab-btn" :disabled="exporting" @click="exportPng">
          {{ exporting ? '正在生成…' : '导出 PNG' }}
        </button>
        <button type="button" class="lab-btn" @click="copyParams">复制参数链接</button>
      </div>
    </template>

    <template #more>
      <label class="lab-field">
        <span class="lab-label">画笔 <b>{{ Math.round(state.brush) }} px</b></span>
        <input v-model.number="brushModel" type="range" min="2" max="24" step="1" />
      </label>
      <label class="lab-field">
        <span class="lab-label">配色</span>
        <select :value="state.palette" @change="changePalette">
          <option v-for="id in PALETTE_IDS" :key="id" :value="id">{{ PALETTES[id].label }}</option>
        </select>
        <span class="lab-caption">切换配色会新建画布，已有纹样不会悄悄换色。</span>
      </label>
      <div class="lab-field">
        <span class="lab-label">自动旋转</span>
        <button type="button" class="lab-btn small" :aria-pressed="rotationOn" @click="toggleRotation">
          {{ rotationOn ? '关闭旋转' : '开启旋转' }}
        </button>
        <input
          v-model.number="rotationSpeedModel"
          type="range"
          min="0"
          max="12"
          step="0.5"
          aria-label="旋转速度（度每秒）"
        />
        <span class="lab-caption">{{ state.rotationSpeed.toFixed(1) }}°/秒，默认关闭；落笔时会暂停视图旋转。</span>
      </div>
      <div class="lab-field">
        <span class="lab-label">示例与暂停</span>
        <span class="lab-field-row">
          <button type="button" class="lab-btn small" @click="tryPattern">试画纹样</button>
          <button type="button" class="lab-btn small" @click="togglePause">{{ paused ? '继续旋转' : '暂停旋转' }}</button>
        </span>
        <span class="lab-caption">画布有焦点时 Ctrl/⌘+Z 撤销、Ctrl/⌘+Shift+Z 重做。</span>
      </div>
      <div class="lab-field">
        <span class="lab-label">历史边界</span>
        <div class="lab-kv">
          <div><span>可撤销</span><b>最近 {{ MAX_EDITABLE_STROKES }} 笔</b></div>
          <div><span>已沉积旧笔</span><b>{{ deposited }} 笔</b></div>
          <div><span>向量点</span><b>{{ pointsLabel }}</b></div>
          <div><span>暂停原因</span><b>{{ loop.statusText.value }}</b></div>
        </div>
      </div>
      <label class="lab-field">
        <span class="lab-label">恢复</span>
        <button type="button" class="lab-btn small danger" @click="clearCanvas">清空并重置历史</button>
      </label>
    </template>

    <template #about>
      <section>
        <h2>对称规则</h2>
        <ul>
          <li>镜面数指整圆被分成的扇区数，相邻扇区交替反射，不是简单同向旋转。</li>
          <li>画笔固定在落笔时的颜色与宽度，圆外不落笔，边缘按圆裁剪。</li>
          <li>撤销以“笔”为单位，最多回退最近 20 笔；更早的笔会沉积为底色，仍然看得见。</li>
        </ul>
      </section>
      <section>
        <h2>本地处理</h2>
        <p>对称合成、撤销历史与导出都在浏览器内完成，不上传任何笔迹。刷新或离开页面后作品不会保留，需要请导出 PNG。</p>
      </section>
      <section>
        <h2>分享范围</h2>
        <p>链接只包含镜面数、画笔、配色和旋转速度，不含笔迹或缓存图像。导入后旋转保持关闭，需要你自己开启。</p>
      </section>
      <section>
        <h2>画质</h2>
        <p>作品在独立 1024×1024 缓冲区合成，显示按容器等比缩放；切换手机尺寸不会清空，旋转只旋转合成结果。</p>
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
  ART_SIZE,
  DEFAULT_SECTORS,
  MAX_EDITABLE_STROKES,
  PALETTES,
  PALETTE_IDS,
  SECTORS,
  appendSample,
  clearState,
  commitStroke,
  createKaleidoState,
  kaleidoConfig,
  makeStroke,
  mirrorPolyline,
  normalizePoint,
  redoStroke,
  totalPoints,
  transformPoint,
  undoStroke,
  validateKaleidoConfig,
} from '../../lab/kaleidoscope/model'
import { SHARE_INVALID_HINT, buildShareUrl, copyText, decodeFragment } from '../../utils/lab/share'

const ART_R = (ART_SIZE / 2) * 0.94
const shellRef = ref(null)
const canvasRef = ref(null)
const stageRef = ref(null)
const state = shallowRef(createKaleidoState())
const version = ref(0)
const angle = ref(0)
const rotationOn = ref(false)
const paused = ref(false)
const exporting = ref(false)
const deposited = ref(0)
const shareFallback = ref('')
const importHint = ref('')

let ctx = null
let size = { w: 900, h: 620, dpr: 1 }
let base = null
let baseCtx = null
let compose = null
let composeCtx = null
let sample = null
let sampleCtx = null
let live = null
let liveCtx = null
let resizeObserver = null
let resizeTimer = 0
let drawing = false
let activePointer = null
let strokePoints = []
let strokeWidthNorm = 0
let strokeColor = ''
let lastNorm = null

const bump = () => {
  triggerRef(state)
  version.value += 1
}
const pointsLabel = computed(() => {
  void version.value
  return `${totalPoints(state.value.strokes)} / 20000`
})
const statusText = computed(() => {
  if (paused.value) return '旋转已暂停'
  if (rotationOn.value) return '旋转中'
  return '静止'
})
const brushModel = computed({
  get: () => state.value.brush,
  set: (value) => {
    state.value.brush = clampNum(value, 2, 24, 4)
    bump()
  },
})
const rotationSpeedModel = computed({
  get: () => state.value.rotationSpeed,
  set: (value) => {
    state.value.rotationSpeed = clampNum(value, 0, 12, 4)
    bump()
  },
})

function clampNum(value, min, max, fallback) {
  const num = Number(value)
  if (!Number.isFinite(num)) return fallback
  return Math.min(max, Math.max(min, num))
}

const discRadius = () => Math.max(40, Math.min(size.w, size.h) / 2 - 12)

const loop = useLabLoop({
  stage: stageRef,
  fps: 60,
  autoStart: false,
  respectReduced: false,
  onFrame: (dt) => {
    if (dt > 0 && rotationOn.value && !paused.value && !drawing) {
      angle.value = (angle.value + ((state.value.rotationSpeed * Math.PI) / 180) * dt) % (Math.PI * 2)
    }
    paint()
    if (!rotationOn.value || paused.value) loop.stop()
  },
})

const artPoint = (point) => ({ x: ART_SIZE / 2 + point.x * ART_R, y: ART_SIZE / 2 + point.y * ART_R })

const drawBackground = (target, w, h, palette) => {
  const gradient = target.createLinearGradient(0, 0, w, h)
  gradient.addColorStop(0, palette.bg[0])
  gradient.addColorStop(0.6, palette.bg[1])
  gradient.addColorStop(1, palette.bg[2])
  target.fillStyle = gradient
  target.fillRect(0, 0, w, h)
}

const drawStrokeArt = (target, stroke) => {
  const palette = PALETTES[state.value.palette]
  const widthArt = stroke.width * (ART_R / discRadiusBase)
  target.save()
  target.beginPath()
  target.arc(ART_SIZE / 2, ART_SIZE / 2, ART_R, 0, Math.PI * 2)
  target.clip()
  target.lineCap = 'round'
  target.lineJoin = 'round'
  target.strokeStyle = stroke.color
  target.lineWidth = Math.max(0.8, widthArt)
  if (palette.glow) {
    target.shadowBlur = widthArt * 1.6
    target.shadowColor = stroke.color
  }
  for (const sector of mirrorPolyline(stroke.points, state.value.sectors)) {
    target.beginPath()
    for (let i = 0; i < sector.length; i += 1) {
      const point = artPoint(sector[i])
      if (i === 0) target.moveTo(point.x, point.y)
      else target.lineTo(point.x, point.y)
    }
    target.stroke()
  }
  target.restore()
}

/** 画笔宽度以提交时的显示半径为基准，导出与呈现一致。 */
let discRadiusBase = 300

const recompose = () => {
  if (!composeCtx) return
  composeCtx.clearRect(0, 0, ART_SIZE, ART_SIZE)
  if (base) composeCtx.drawImage(base, 0, 0)
  if (state.value.sampleVisible && state.value.strokes.length === 0 && sample) {
    composeCtx.drawImage(sample, 0, 0)
  }
  for (const stroke of state.value.strokes) drawStrokeArt(composeCtx, stroke)
  loop.requestDraw()
}

const paint = () => {
  if (!ctx) return
  const palette = PALETTES[state.value.palette]
  ctx.setTransform(size.dpr, 0, 0, size.dpr, 0, 0)
  drawBackground(ctx, size.w, size.h, palette)
  const radius = discRadius()
  const cx = size.w / 2
  const cy = size.h / 2
  ctx.save()
  ctx.beginPath()
  ctx.arc(cx, cy, radius, 0, Math.PI * 2)
  ctx.clip()
  ctx.translate(cx, cy)
  ctx.rotate(angle.value)
  if (compose) ctx.drawImage(compose, -radius, -radius, radius * 2, radius * 2)
  if (live) ctx.drawImage(live, -radius, -radius, radius * 2, radius * 2)
  ctx.restore()
  ctx.save()
  ctx.strokeStyle = palette.glow ? 'rgba(148,163,184,0.35)' : 'rgba(31,41,55,0.35)'
  ctx.lineWidth = 1
  ctx.beginPath()
  ctx.arc(cx, cy, radius, 0, Math.PI * 2)
  ctx.stroke()
  ctx.restore()
}

const makeLayer = () => {
  const layer = document.createElement('canvas')
  layer.width = ART_SIZE
  layer.height = ART_SIZE
  return layer
}

const drawSample = () => {
  sampleCtx.clearRect(0, 0, ART_SIZE, ART_SIZE)
  const palette = PALETTES[state.value.palette]
  sampleCtx.save()
  sampleCtx.beginPath()
  sampleCtx.arc(ART_SIZE / 2, ART_SIZE / 2, ART_R, 0, Math.PI * 2)
  sampleCtx.clip()
  sampleCtx.globalAlpha = 0.5
  sampleCtx.lineCap = 'round'
  const points = []
  for (let i = 0; i <= 40; i += 1) {
    const t = i / 40
    const r = 0.18 + Math.sin(t * Math.PI * 2) * 0.1 + t * 0.22
    const a = t * Math.PI * 2
    points.push({ x: Math.cos(a) * r, y: Math.sin(a) * r })
  }
  sampleCtx.strokeStyle = palette.colors[0]
  sampleCtx.lineWidth = 5
  for (const sector of mirrorPolyline(points, state.value.sectors)) {
    sampleCtx.beginPath()
    sector.forEach((point, index) => {
      const p = artPoint(point)
      if (index === 0) sampleCtx.moveTo(p.x, p.y)
      else sampleCtx.lineTo(p.x, p.y)
    })
    sampleCtx.stroke()
  }
  sampleCtx.restore()
}

const resize = () => {
  const canvas = canvasRef.value
  if (!canvas) return
  const rect = canvas.getBoundingClientRect()
  const dpr = Math.min(window.devicePixelRatio || 1, 1.5)
  if (Math.abs(rect.width - size.w) < 1 && Math.abs(rect.height - size.h) < 1 && dpr === size.dpr) return
  size = { w: Math.max(1, rect.width), h: Math.max(1, rect.height), dpr }
  canvas.width = Math.max(1, Math.round(rect.width * dpr))
  canvas.height = Math.max(1, Math.round(rect.height * dpr))
  if (!ctx) ctx = canvas.getContext('2d')
  discRadiusBase = discRadius()
  paint()
}

const resetCanvases = () => {
  base = makeLayer()
  baseCtx = base.getContext('2d')
  compose = makeLayer()
  composeCtx = compose.getContext('2d')
  sample = makeLayer()
  sampleCtx = sample.getContext('2d')
  live = makeLayer()
  liveCtx = live.getContext('2d')
  deposited.value = 0
  drawSample()
  recompose()
}

const depositStroke = (stroke) => {
  if (!baseCtx) return
  const palette = PALETTES[state.value.palette]
  baseCtx.save()
  baseCtx.beginPath()
  baseCtx.arc(ART_SIZE / 2, ART_SIZE / 2, ART_R, 0, Math.PI * 2)
  baseCtx.clip()
  baseCtx.lineCap = 'round'
  baseCtx.lineJoin = 'round'
  baseCtx.strokeStyle = stroke.color
  const widthArt = stroke.width * (ART_R / discRadiusBase)
  baseCtx.lineWidth = Math.max(0.8, widthArt)
  if (palette.glow) {
    baseCtx.shadowBlur = widthArt * 1.6
    baseCtx.shadowColor = stroke.color
  }
  for (const sector of mirrorPolyline(stroke.points, state.value.sectors)) {
    baseCtx.beginPath()
    sector.forEach((point, index) => {
      const p = artPoint(point)
      if (index === 0) baseCtx.moveTo(p.x, p.y)
      else baseCtx.lineTo(p.x, p.y)
    })
    baseCtx.stroke()
  }
  baseCtx.restore()
  deposited.value += 1
}

const toNorm = (event) => {
  const rect = canvasRef.value.getBoundingClientRect()
  const cx = rect.width / 2
  const cy = rect.height / 2
  const radius = Math.max(40, Math.min(rect.width, rect.height) / 2 - 12)
  const local = normalizePoint(event.clientX - rect.left, event.clientY - rect.top, cx, cy, radius)
  if (state.value.strokes.length === 0 && !drawing) {
    // 静止角度为 0 时无需逆变换；旋转中落笔先冻结角度
  }
  const cos = Math.cos(-angle.value)
  const sin = Math.sin(-angle.value)
  return { x: local.x * cos - local.y * sin, y: local.x * sin + local.y * cos }
}

const drawLiveSegment = (from, to) => {
  if (!liveCtx) return
  const widthArt = strokeWidthNorm * ART_R
  liveCtx.save()
  liveCtx.beginPath()
  liveCtx.arc(ART_SIZE / 2, ART_SIZE / 2, ART_R, 0, Math.PI * 2)
  liveCtx.clip()
  liveCtx.lineCap = 'round'
  liveCtx.lineJoin = 'round'
  liveCtx.strokeStyle = strokeColor
  liveCtx.lineWidth = Math.max(0.8, widthArt)
  if (PALETTES[state.value.palette].glow) {
    liveCtx.shadowBlur = widthArt * 1.6
    liveCtx.shadowColor = strokeColor
  }
  for (let i = 0; i < state.value.sectors; i += 1) {
    const a = artPoint(transformPoint(from, state.value.sectors, i))
    const b = artPoint(transformPoint(to, state.value.sectors, i))
    liveCtx.beginPath()
    liveCtx.moveTo(a.x, a.y)
    liveCtx.lineTo(b.x, b.y)
    liveCtx.stroke()
  }
  liveCtx.restore()
}

const onPointerDown = (event) => {
  if (event.pointerType === 'mouse' && event.button !== 0) return
  if (activePointer !== null && event.pointerId !== activePointer) return
  const norm = toNorm(event)
  if (Math.hypot(norm.x, norm.y) > 1.004) return
  event.preventDefault()
  canvasRef.value.focus({ preventScroll: true })
  try { canvasRef.value.setPointerCapture?.(event.pointerId) } catch { /* 合成或已失效的指针，忽略 */ }
  activePointer = event.pointerId
  const palette = PALETTES[state.value.palette]
  strokeColor = palette.colors[state.value.strokeSeq % palette.colors.length]
  strokeWidthNorm = state.value.brush / Math.max(40, discRadius())
  strokePoints = [{ x: norm.x, y: norm.y }]
  lastNorm = norm
  drawing = true
  liveCtx.clearRect(0, 0, ART_SIZE, ART_SIZE)
  if (state.value.sampleVisible) {
    state.value.sampleVisible = false
    recompose()
  }
  loop.requestDraw()
}

const onPointerMove = (event) => {
  if (!drawing || event.pointerId !== activePointer) return
  event.preventDefault()
  const norm = toNorm(event)
  if (Math.hypot(norm.x, norm.y) > 1.02) {
    lastNorm = null
    return
  }
  if (lastNorm) {
    const minDistance = Math.max(0.0025, strokeWidthNorm * 0.18)
    const segmentStart = lastNorm
    if (appendSample(strokePoints, norm, minDistance)) {
      drawLiveSegment(segmentStart, norm)
      lastNorm = norm
      loop.requestDraw()
    }
  } else {
    lastNorm = norm
  }
}

const commitCurrent = () => {
  if (!drawing || strokePoints.length === 0) {
    drawing = false
    return
  }
  const stroke = makeStroke(strokePoints, state.value.palette, state.value.brush, state.value.strokeSeq)
  state.value.strokeSeq += 1
  const kept = strokePoints.slice()
  stroke.points = kept
  commitStroke(state.value, stroke, depositStroke)
  strokePoints = []
  lastNorm = null
  drawing = false
  liveCtx.clearRect(0, 0, ART_SIZE, ART_SIZE)
  recompose()
  bump()
}

const onPointerUp = (event) => {
  if (event.pointerId !== activePointer) return
  commitCurrent()
  try { canvasRef.value?.releasePointerCapture?.(event.pointerId) } catch { /* 已释放的指针，忽略 */ }
  activePointer = null
  if (rotationOn.value && !paused.value) loop.start()
}

const onPointerCancel = (event) => {
  if (activePointer !== null && event?.pointerId !== undefined && event.pointerId !== activePointer) return
  commitCurrent()
  activePointer = null
}

const undo = () => {
  if (!state.value.strokes.length) return
  undoStroke(state.value)
  recompose()
  bump()
}

const redo = () => {
  if (!state.value.redo.length) return
  redoStroke(state.value)
  recompose()
  bump()
}

const clearCanvas = async () => {
  const hasArt = state.value.strokes.length > 0 || deposited.value > 0
  if (hasArt) {
    loop.setOverlay(true)
    const ok = await confirmAction({
      title: '清空画布？',
      message: '会连同已沉积的旧笔一起清除，撤销历史也会重置。此操作无法恢复。',
      label: '清空',
      danger: true,
    })
    loop.setOverlay(false)
    if (!ok) return
  }
  clearState(state.value)
  resetCanvases()
  bump()
}

const newCanvasForSectors = async (next) => {
  const hasArt = state.value.strokes.length > 0 || deposited.value > 0
  if (hasArt) {
    loop.setOverlay(true)
    const ok = await confirmAction({
      title: `切换到 ${next} 面？`,
      message: '切换镜面数将新建画布：当前纹样与撤销历史会被清空。',
      label: '新建画布',
      danger: true,
    })
    loop.setOverlay(false)
    if (!ok) return false
  }
  state.value.sectors = next
  clearState(state.value)
  resetCanvases()
  bump()
  return true
}

const changeSectors = async (next) => {
  if (next === state.value.sectors) return
  await newCanvasForSectors(next)
}

const changePalette = async (event) => {
  const next = event.target.value
  if (!PALETTE_IDS.includes(next) || next === state.value.palette) return
  const hasArt = state.value.strokes.length > 0 || deposited.value > 0
  if (hasArt) {
    loop.setOverlay(true)
    const ok = await confirmAction({
      title: '切换配色？',
      message: '切换配色会新建画布：当前纹样与撤销历史会被清空，避免旧纹样在新底色上失去对比。',
      label: '新建画布',
      danger: true,
    })
    loop.setOverlay(false)
    if (!ok) {
      event.target.value = state.value.palette
      return
    }
  }
  state.value.palette = next
  clearState(state.value)
  resetCanvases()
  bump()
}

const toggleRotation = () => {
  rotationOn.value = !rotationOn.value
  if (rotationOn.value) {
    paused.value = false
    loop.setPaused(false)
    loop.start()
  } else {
    loop.stop()
  }
  bump()
}

const togglePause = () => {
  paused.value = !paused.value
  loop.setPaused(paused.value)
  if (!paused.value && rotationOn.value) loop.start()
  bump()
}

const tryPattern = () => {
  const points = []
  const petals = 30
  for (let i = 0; i <= petals; i += 1) {
    const t = i / petals
    const r = 0.12 + Math.sin(t * Math.PI * 3) * 0.16 + t * 0.3
    const a = t * Math.PI * 1.7
    points.push({ x: Math.cos(a) * r, y: Math.sin(a) * r })
  }
  const stroke = makeStroke(points, state.value.palette, state.value.brush, state.value.strokeSeq)
  state.value.strokeSeq += 1
  state.value.sampleVisible = false
  commitStroke(state.value, stroke, depositStroke)
  recompose()
  bump()
  toast('已画出一条可撤销的示例纹样', 'info')
}

const exportPng = async () => {
  if (exporting.value) return
  exporting.value = true
  try {
    const side = Math.min(2000, ART_SIZE)
    const out = document.createElement('canvas')
    out.width = side
    out.height = side
    const outCtx = out.getContext('2d')
    if (!outCtx) throw new Error('当前浏览器不支持导出')
    const palette = PALETTES[state.value.palette]
    drawBackground(outCtx, side, side, palette)
    outCtx.save()
    const radius = (side / 2) * 0.94
    outCtx.beginPath()
    outCtx.arc(side / 2, side / 2, radius, 0, Math.PI * 2)
    outCtx.clip()
    outCtx.translate(side / 2, side / 2)
    outCtx.rotate(angle.value)
    if (compose) outCtx.drawImage(compose, -radius, -radius, radius * 2, radius * 2)
    outCtx.restore()
    const blob = await new Promise((resolve) => out.toBlob(resolve, 'image/png'))
    if (!blob || blob.size === 0) throw new Error('生成图片失败，请重试')
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `harness-kaleidoscope-${state.value.sectors}-${Date.now()}.png`
    document.body.appendChild(link)
    link.click()
    link.remove()
    setTimeout(() => URL.revokeObjectURL(url), 5000)
    toast('已导出当前角度的对称圆盘 PNG', 'success')
  } catch (error) {
    toast(`导出失败：${error.message || '未知原因'}`, 'error')
  } finally {
    exporting.value = false
  }
}

const copyParams = async () => {
  let url = ''
  try {
    url = buildShareUrl('kaleidoscope', kaleidoConfig(state.value))
  } catch (error) {
    toast(error.message || '无法生成参数链接', 'error')
    return
  }
  const result = await copyText(url)
  if (result.ok) {
    shareFallback.value = ''
    toast('参数链接已复制：只含镜面与画笔设置，不含笔迹', 'success')
  } else {
    shareFallback.value = url
    shellRef.value?.openSettings()
    toast('浏览器拒绝写入剪贴板，已展开可手动复制的链接', 'warning')
  }
}

const readShare = () => {
  if (!location.hash || !location.hash.startsWith('#lab=')) return
  const result = decodeFragment(location.hash, 'kaleidoscope', validateKaleidoConfig)
  if (!result.ok) {
    importHint.value = SHARE_INVALID_HINT
    toast(SHARE_INVALID_HINT, 'warning')
    return
  }
  state.value = createKaleidoState(result.config)
  rotationOn.value = false
  angle.value = 0
  resetCanvases()
  importHint.value = '镜面与画笔设置已载入，画布是空的，自动旋转保持关闭'
  bump()
}

const onWindowKeydown = (event) => {
  if (!(event.ctrlKey || event.metaKey)) return
  const el = document.activeElement
  if (el && el.closest('input, textarea, select')) return
  const inStage = stageRef.value?.contains(el) || el === canvasRef.value || (el && el.closest('.lab-tools'))
  if (!inStage) return
  if (event.key.toLowerCase() !== 'z') return
  event.preventDefault()
  if (event.shiftKey) redo()
  else undo()
}

onMounted(() => {
  stageRef.value = shellRef.value?.stageRef || null
  resetCanvases()
  resize()
  resizeObserver = new ResizeObserver(() => {
    window.clearTimeout(resizeTimer)
    resizeTimer = window.setTimeout(() => resize(), 120)
  })
  if (canvasRef.value) resizeObserver.observe(canvasRef.value)
  window.addEventListener('keydown', onWindowKeydown)
  readShare()
  paint()
})

onBeforeUnmount(() => {
  window.clearTimeout(resizeTimer)
  window.removeEventListener('keydown', onWindowKeydown)
  resizeObserver?.disconnect()
  resizeObserver = null
  base = null
  compose = null
  sample = null
  live = null
  ctx = null
})
</script>

<style scoped src="../../assets/lab.css"></style>

<style scoped>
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
