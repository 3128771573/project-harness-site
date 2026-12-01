<template>
  <LabShell
    ref="shellRef"
    kicker="LAB 05 · CLOCK"
    title="奇怪时钟"
    hint="三种表盘都在报同一个时间，但表达方式各不相同。数字每秒刷新，动画可以暂停。"
  >
    <template #head-actions>
      <span class="lab-status" :class="{ running: !paused }"><span class="dot" />{{ paused ? '动效已暂停' : '动效运行中' }}</span>
    </template>

    <template #badges>
      <span class="lab-badge accent">{{ modeLabel }}</span>
      <span class="lab-badge">{{ PALETTES[state.palette].label }}</span>
      <span class="lab-badge">{{ timezoneShort }}</span>
    </template>

    <template #overlay-left>
      <button type="button" class="lab-btn small pointer-btn" @click="togglePaused">
        {{ paused ? '恢复动效' : '暂停动效' }}
      </button>
    </template>

    <template #stage>
      <div class="clock-stage" :style="{ '--clock-bg': background, '--clock-text': palette.text, '--clock-muted': palette.muted }">
        <canvas
          v-show="state.mode !== 'flip'"
          ref="canvasRef"
          class="clock-canvas"
          aria-hidden="true"
        />

        <div v-if="state.mode === 'flip'" class="flip-clock" aria-hidden="true">
          <div class="flip-unit">
            <div v-for="(digit, index) in state.seconds ? clock.hourText.split('') : clock.hourText.split('')" :key="`h${index}`" class="flip-card" :class="{ switching: switching[`h${index}`] }">
              <span>{{ digit }}</span>
            </div>
            <span class="flip-colon">:</span>
            <div v-for="(digit, index) in clock.minuteText.split('')" :key="`m${index}`" class="flip-card" :class="{ switching: switching[`m${index}`] }">
              <span>{{ digit }}</span>
            </div>
            <template v-if="state.seconds">
              <span class="flip-colon">:</span>
              <div v-for="(digit, index) in clock.secondText.split('')" :key="`s${index}`" class="flip-card" :class="{ switching: switching[`s${index}`] }">
                <span>{{ digit }}</span>
              </div>
            </template>
          </div>
          <p class="clock-note">只有变化的位会翻页，约 250 毫秒。</p>
        </div>

        <div class="clock-readout">
          <time :datetime="clock.iso" class="clock-time">{{ state.seconds ? clock.timeText : `${clock.hourText}:${clock.minuteText}` }}</time>
          <p class="clock-date">{{ clock.dateText }}</p>
          <p class="clock-meta">
            <span>{{ timezoneLabel }}</span>
            <span>·</span>
            <span>使用设备时间</span>
          </p>
          <p v-if="state.mode === 'dial'" class="clock-progress">今天已过 {{ clock.dayPercentText }}</p>
        </div>
      </div>
    </template>

    <template #tools>
      <div class="lab-tool-group">
        <div class="lab-seg" role="group" aria-label="表盘">
          <button
            v-for="mode in MODES"
            :key="mode.id"
            type="button"
            :aria-pressed="state.mode === mode.id"
            @click="setMode(mode.id)"
          >
            {{ mode.label }}
          </button>
        </div>
      </div>
      <div class="lab-tool-group">
        <button type="button" class="lab-btn" @click="togglePaused">{{ paused ? '恢复动效' : '暂停动效' }}</button>
        <button type="button" class="lab-btn" @click="copyParams">复制参数链接</button>
      </div>
    </template>

    <template #more>
      <label class="lab-field">
        <span class="lab-label">时区</span>
        <select :value="state.timezone" @change="setTimezone">
          <option v-for="zone in TIMEZONES" :key="zone.id" :value="zone.id">{{ zone.label }}</option>
        </select>
        <span class="lab-caption">时间来自设备，按所选时区换算；没有历史时间，也不加固定偏移。</span>
      </label>
      <label class="lab-field">
        <span class="lab-label">配色</span>
        <select :value="state.palette" @change="setPalette">
          <option v-for="id in PALETTE_IDS" :key="id" :value="id">{{ PALETTES[id].label }}</option>
        </select>
      </label>
      <div class="lab-field">
        <span class="lab-label">显示</span>
        <label class="lab-check">
          <input type="checkbox" :checked="state.seconds" @change="setSeconds($event.target.checked)" />
          <span>显示秒</span>
        </label>
        <span class="lab-caption">暂停动效后数字仍会刷新，只是不再有动画。</span>
      </div>
      <div class="lab-field">
        <span class="lab-label">时间状态</span>
        <div class="lab-kv">
          <div><span>下一次刷新</span><b>{{ nextTickLabel }}</b></div>
          <div><span>一天进度</span><b>{{ clock.dayPercentText }}</b></div>
          <div><span>更新时间</span><b>{{ updatedLabel }}</b></div>
          <div><span>动效</span><b>{{ paused ? '已暂停' : '运行中' }}</b></div>
        </div>
      </div>
    </template>

    <template #about>
      <section>
        <h2>三种表盘</h2>
        <ul>
          <li>轨道钟：三层轨道的外圈容量分别代表时针、分针、秒针，圆心的数字是精确时间。</li>
          <li>翻页钟：时分秒各自翻转，只有变化的位动。</li>
          <li>沙漏日晷：盘面填满的比例就是这一天已经过去的比例，午夜归零。</li>
        </ul>
      </section>
      <section>
        <h2>时间从哪里来</h2>
        <p>每次都直接读设备时间，再用目标时区在浏览器里换算。不会“上一秒加一”，系统时间跳变后的下一次刷新就会更正。</p>
        <p>页面隐藏或离屏时停止计时，回来时立刻读一次真实时间，不会补帧也不会突然跳一长串。</p>
      </section>
      <section>
        <h2>分享范围</h2>
        <p>链接只包含表盘、配色、时区和是否显示秒，不含任何时间戳或历史时间。打开时会显示当前时间。</p>
      </section>
      <section>
        <h2>本地处理</h2>
        <p>计时与绘制都在浏览器里，不请求网络，也不申请唤醒锁。</p>
      </section>
    </template>
  </LabShell>
  <p v-if="shareFallback" class="lab-main lab-inline-error">
    复制失败，请手动复制：<input class="lab-share-input" :value="shareFallback" readonly @focus="$event.target.select()" />
  </p>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, shallowRef } from 'vue'
import LabShell from '../../components/lab/LabShell.vue'
import { toast } from '../../stores/toast'
import {
  MODES,
  PALETTE_IDS,
  PALETTES,
  TIMEZONES,
  TIMEZONE_IDS,
  clockConfig,
  createClockState,
  msUntilNextSecond,
  orbitAngles,
  readClock,
  validateClockConfig,
} from '../../lab/clock/model'
import { SHARE_INVALID_HINT, buildShareUrl, copyText, decodeFragment } from '../../utils/lab/share'

const shellRef = ref(null)
const stageRef = ref(null)
const canvasRef = ref(null)
const state = ref(createClockState())
const clock = shallowRef(readClock('Asia/Shanghai'))
const paused = ref(false)
const switching = ref({})
const shareFallback = ref('')
const nextTickAt = ref(0)
const updatedAt = ref('')

let ctx = null
let size = { w: 900, h: 560, dpr: 1 }
let timer = 0
let resizeObserver = null
let flipTimer = 0
let lastRenderedMinute = -1
let mounted = false

const palette = computed(() => PALETTES[state.value.palette])
const background = computed(() => `radial-gradient(circle at 50% 42%, ${palette.value.bg[1]}, ${palette.value.bg[0]} 62%, ${palette.value.bg[2]})`)
const modeLabel = computed(() => MODES.find((item) => item.id === state.value.mode)?.label || '轨道钟')
const timezoneLabel = computed(() => TIMEZONES.find((item) => item.id === state.value.timezone)?.label || 'Asia/Shanghai')
const timezoneShort = computed(() => TIMEZONES.find((item) => item.id === state.value.timezone)?.short || 'Asia/Shanghai')
const nextTickLabel = computed(() => {
  if (!nextTickAt.value) return '已停止'
  const seconds = Math.max(0, Math.round((nextTickAt.value - Date.now()) / 1000))
  return `约 ${seconds} 秒`
})
const updatedLabel = computed(() => updatedAt.value || '—')

const redraw = () => {
  const canvas = canvasRef.value
  if (!canvas || !ctx) return
  const { w, h, dpr } = size
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
  ctx.clearRect(0, 0, w, h)
  if (state.value.mode === 'orbit') drawOrbit()
  else if (state.value.mode === 'dial') drawDial()
}

const withAngle = (angle, radius, callback) => {
  const cx = size.w / 2
  const cy = size.h / 2
  const rad = ((angle - 90) * Math.PI) / 180
  callback(cx + Math.cos(rad) * radius, cy + Math.sin(rad) * radius, rad)
}

const drawRing = (radius, angle, color, width, progress) => {
  const cx = size.w / 2
  const cy = size.h / 2
  ctx.lineWidth = width
  ctx.lineCap = 'round'
  ctx.strokeStyle = palette.value.track
  ctx.beginPath()
  ctx.arc(cx, cy, radius, 0, Math.PI * 2)
  ctx.stroke()
  if (progress > 0) {
    ctx.strokeStyle = color
    ctx.beginPath()
    ctx.arc(cx, cy, radius, -Math.PI / 2, -Math.PI / 2 + (Math.PI * 2 * progress))
    ctx.stroke()
  }
  withAngle(angle, radius, (x, y) => {
    ctx.fillStyle = color
    ctx.beginPath()
    ctx.arc(x, y, Math.max(3, width * 0.85), 0, Math.PI * 2)
    ctx.fill()
  })
}

const drawOrbit = () => {
  const { w, h } = size
  const base = Math.min(w, h)
  const cx = w / 2
  const cy = h / 2
  const outer = base * 0.44
  const inner = base * 0.1

  ctx.save()
  ctx.strokeStyle = palette.value.track
  ctx.lineWidth = 1
  for (let i = 0; i < 60; i += 1) {
    const angle = (i / 60) * 360
    const major = i % 5 === 0
    withAngle(angle, outer, () => {})
    const rad = ((angle - 90) * Math.PI) / 180
    const r1 = outer
    const r2 = outer + (major ? 12 : 5)
    ctx.globalAlpha = major ? 0.75 : 0.35
    ctx.beginPath()
    ctx.moveTo(cx + Math.cos(rad) * r1, cy + Math.sin(rad) * r1)
    ctx.lineTo(cx + Math.cos(rad) * r2, cy + Math.sin(rad) * r2)
    ctx.stroke()
  }
  ctx.globalAlpha = 1
  ctx.restore()

  const angles = orbitAngles(clock.value)
  const hourRadius = outer * 0.58
  const minuteRadius = outer * 0.78
  const secondRadius = outer * 0.97
  const hourProgress = (((clock.value.hour % 12) + clock.value.minute / 60) / 12)
  const minuteProgress = (clock.value.minute + clock.value.second / 60) / 60
  const secondProgress = clock.value.second / 60

  drawRing(hourRadius, angles.hourAngle, palette.value.warm, base * 0.028, hourProgress)
  drawRing(minuteRadius, angles.minuteAngle, palette.value.accent, base * 0.018, minuteProgress)
  if (state.value.seconds) {
    drawRing(secondRadius, angles.secondAngle, palette.value.text, base * 0.006, secondProgress)
  }

  ctx.save()
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  ctx.fillStyle = palette.value.text
  ctx.font = `600 ${Math.max(22, Math.round(base * 0.1))}px "Inter Variable", "Inter", system-ui, sans-serif`
  const label = state.value.seconds ? clock.value.timeText : `${clock.value.hourText}:${clock.value.minuteText}`
  ctx.fillText(label, cx, cy - base * 0.02)
  ctx.font = `500 ${Math.max(11, Math.round(base * 0.026))}px "Inter Variable", "Inter", system-ui, sans-serif`
  ctx.fillStyle = palette.value.muted
  ctx.fillText(timezoneShort.value, cx, cy + base * 0.07)
  ctx.restore()
}

const drawDial = () => {
  const { w, h } = size
  const base = Math.min(w, h)
  const cx = w / 2
  const cy = h / 2
  const radius = base * 0.4
  const progress = clock.value.dayProgress

  ctx.save()
  ctx.lineWidth = base * 0.05
  ctx.strokeStyle = palette.value.track
  ctx.beginPath()
  ctx.arc(cx, cy, radius, 0, Math.PI * 2)
  ctx.stroke()

  ctx.lineWidth = base * 0.05
  ctx.strokeStyle = palette.value.accent
  ctx.lineCap = 'round'
  ctx.beginPath()
  ctx.arc(cx, cy, radius, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * Math.max(0.0001, progress))
  ctx.stroke()

  ctx.lineWidth = 1
  ctx.strokeStyle = palette.value.track
  for (let i = 0; i < 24; i += 1) {
    const rad = ((i / 24) * Math.PI * 2) - Math.PI / 2
    const r1 = radius + base * 0.035
    const r2 = radius + base * 0.055
    ctx.beginPath()
    ctx.moveTo(cx + Math.cos(rad) * r1, cy + Math.sin(rad) * r1)
    ctx.lineTo(cx + Math.cos(rad) * r2, cy + Math.sin(rad) * r2)
    ctx.stroke()
  }

  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  ctx.fillStyle = palette.value.text
  ctx.font = `600 ${Math.max(22, Math.round(base * 0.095))}px "Inter Variable", "Inter", system-ui, sans-serif`
  ctx.fillText(state.value.seconds ? clock.value.timeText : `${clock.value.hourText}:${clock.value.minuteText}`, cx, cy - base * 0.02)
  ctx.font = `500 ${Math.max(11, Math.round(base * 0.026))}px "Inter Variable", "Inter", system-ui, sans-serif`
  ctx.fillStyle = palette.value.muted
  ctx.fillText(`今天已过 ${clock.value.dayPercentText}`, cx, cy + base * 0.07)
  ctx.restore()
}

const flipIfChanged = (next, prev) => {
  const map = {}
  const pairs = [
    ['h0', prev.hourText[0], next.hourText[0]],
    ['h1', prev.hourText[1], next.hourText[1]],
    ['m0', prev.minuteText[0], next.minuteText[0]],
    ['m1', prev.minuteText[1], next.minuteText[1]],
    ['s0', prev.secondText[0], next.secondText[0]],
    ['s1', prev.secondText[1], next.secondText[1]],
  ]
  for (const [key, before, after] of pairs) if (before !== after) map[key] = true
  switching.value = map
  if (Object.keys(map).length) {
    window.clearTimeout(flipTimer)
    flipTimer = window.setTimeout(() => {
      switching.value = {}
    }, 260)
  }
}

const refresh = (force = false) => {
  const next = readClock(state.value.timezone)
  const prev = clock.value
  clock.value = next
  updatedAt.value = `${next.hourText}:${next.minuteText}:${next.secondText}`
  if (state.value.mode === 'flip') flipIfChanged(next, prev)
  const minuteChanged = next.hour !== prev.hour || next.minute !== prev.minute || next.second === 0
  if (force || !paused.value || minuteChanged || state.value.mode === 'flip') {
    redraw()
  } else if (state.value.mode !== 'flip') {
    redraw()
  }
}

const schedule = () => {
  window.clearTimeout(timer)
  timer = 0
  if (!mounted) return
  if (document.visibilityState === 'hidden') return
  const delay = msUntilNextSecond()
  nextTickAt.value = Date.now() + delay
  timer = window.setTimeout(() => {
    nextTickAt.value = 0
    refresh(false)
    schedule()
  }, delay)
}

const startClock = () => {
  refresh(true)
  schedule()
}

const stopClock = () => {
  window.clearTimeout(timer)
  timer = 0
  nextTickAt.value = 0
}

const setMode = (mode) => {
  if (state.value.mode === mode) return
  state.value.mode = mode
  lastRenderedMinute = -1
  refresh(true)
  if (state.value.mode !== 'flip') requestAnimationFrame(() => redraw())
}

const setTimezone = (event) => {
  const next = event.target.value
  if (!TIMEZONE_IDS.includes(next)) return
  state.value.timezone = next
  refresh(true)
}

const setPalette = (event) => {
  const next = event.target.value
  if (!PALETTE_IDS.includes(next)) return
  state.value.palette = next
  redraw()
}

const setSeconds = (value) => {
  state.value.seconds = Boolean(value)
  redraw()
}

const togglePaused = () => {
  paused.value = !paused.value
  if (!paused.value) refresh(true)
  else redraw()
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
  redraw()
}

const copyParams = async () => {
  let url = ''
  try {
    url = buildShareUrl('clock', clockConfig(state.value))
  } catch (error) {
    toast(error.message || '无法生成参数链接', 'error')
    return
  }
  const result = await copyText(url)
  if (result.ok) {
    shareFallback.value = ''
    toast('参数链接已复制：只含表盘设置，不含时间', 'success')
  } else {
    shareFallback.value = url
    shellRef.value?.openSettings()
    toast('浏览器拒绝写入剪贴板，已展开可手动复制的链接', 'warning')
  }
}

const readShare = () => {
  if (!location.hash || !location.hash.startsWith('#lab=')) return
  const result = decodeFragment(location.hash, 'clock', validateClockConfig)
  if (!result.ok) {
    toast(SHARE_INVALID_HINT, 'warning')
    return
  }
  state.value = createClockState(result.config)
  refresh(true)
}

const onVisibility = () => {
  if (document.visibilityState === 'hidden') stopClock()
  else {
    refresh(true)
    schedule()
  }
}

onMounted(() => {
  mounted = true
  stageRef.value = shellRef.value?.stageRef || null
  resizeObserver = new ResizeObserver(() => resize())
  if (canvasRef.value) resizeObserver.observe(canvasRef.value)
  document.addEventListener('visibilitychange', onVisibility)
  const reduced = window.matchMedia?.('(prefers-reduced-motion: reduce)')
  if (reduced?.matches) paused.value = true
  readShare()
  startClock()
  requestAnimationFrame(() => resize())
})

onBeforeUnmount(() => {
  mounted = false
  stopClock()
  window.clearTimeout(flipTimer)
  document.removeEventListener('visibilitychange', onVisibility)
  resizeObserver?.disconnect()
  resizeObserver = null
  ctx = null
})
</script>

<style scoped src="../../assets/lab.css"></style>

<style scoped>
.clock-stage {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  height: 100%;
  border-radius: 16px;
  background: var(--clock-bg);
  overflow: hidden;
}
.clock-canvas {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  display: block;
}
.flip-clock {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 14px;
  z-index: 1;
}
.flip-unit {
  display: flex;
  align-items: center;
  gap: 6px;
  color: var(--clock-text);
  font-variant-numeric: tabular-nums;
}
.flip-card {
  position: relative;
  display: grid;
  place-items: center;
  width: clamp(30px, 7vw, 58px);
  height: clamp(46px, 10vw, 84px);
  border-radius: 10px;
  background: color-mix(in srgb, var(--clock-text) 12%, transparent);
  border: 1px solid color-mix(in srgb, var(--clock-text) 18%, transparent);
  font-size: clamp(26px, 6vw, 50px);
  font-weight: 600;
  overflow: hidden;
}
.flip-card::after {
  content: '';
  position: absolute;
  left: 0;
  right: 0;
  top: 50%;
  height: 1px;
  background: color-mix(in srgb, var(--clock-text) 22%, transparent);
}
.flip-card.switching {
  animation: flip-card 250ms ease;
}
@keyframes flip-card {
  0% { transform: rotateX(0deg); }
  45% { transform: rotateX(-80deg); }
  55% { transform: rotateX(-80deg); }
  100% { transform: rotateX(0deg); }
}
.flip-colon {
  font-size: clamp(22px, 5vw, 42px);
  opacity: 0.55;
}
.clock-note {
  margin: 0;
  color: var(--clock-muted);
  font-size: 12px;
}
.clock-readout {
  position: absolute;
  left: 0;
  right: 0;
  bottom: 10px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  z-index: 2;
  text-align: center;
  pointer-events: none;
}
.clock-time {
  position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap;
}
.clock-date {
  margin: 0;
  color: var(--clock-text);
  font-size: 13px;
  font-weight: 500;
}
.clock-meta {
  margin: 0;
  color: var(--clock-muted);
  font-size: 11px;
  display: flex;
  gap: 5px;
}
.clock-progress {
  margin: 2px 0 0;
  color: var(--clock-muted);
  font-size: 11px;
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
@media (max-width: 640px) {
  .flip-card {
    width: 26px;
    height: 42px;
    border-radius: 7px;
  }
}
</style>
