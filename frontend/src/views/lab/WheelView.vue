<template>
  <LabShell
    ref="shellRef"
    kicker="LAB 06 · WHEEL"
    title="选择转盘"
    hint="把小纠结交给一点随机。写下选项，看看这一次指针停在哪里。"
  >
    <template #head-actions>
      <span class="lab-status" :class="{ running: spinning }"><span class="dot" />{{ spinning ? '旋转中' : (result ? '已有结果' : '待开始') }}</span>
    </template>

    <template #badges>
      <span class="lab-badge accent">{{ state.options.length }} 个选项</span>
      <span class="lab-badge">{{ PALETTES[state.palette].label }}</span>
      <span class="lab-badge">{{ state.remember ? '已记住选项' : '不记住选项' }}</span>
    </template>

    <template #overlay-left>
      <button type="button" class="lab-btn small pointer-btn" :disabled="!spinning" @click="immediateResult">
        立即显示结果
      </button>
    </template>

    <template #stage>
      <div class="wheel-stage">
        <canvas ref="canvasRef" class="wheel-canvas" aria-hidden="true" />
        <div class="wheel-pointer" aria-hidden="true" />
        <p class="wheel-result" role="status" aria-live="polite">
          <template v-if="spinning">正在转…</template>
          <template v-else-if="result">结果：<b>{{ result }}</b></template>
          <template v-else>点“开始转”，结果会停在上方指针处。</template>
        </p>
      </div>
    </template>

    <template #tools>
      <div class="lab-tool-group">
        <button type="button" class="lab-btn primary" :disabled="spinning" @click="spin">
          {{ spinning ? '旋转中…' : '开始转' }}
        </button>
        <button type="button" class="lab-btn small" :disabled="!spinning" @click="immediateResult">立即显示结果</button>
      </div>
      <div class="lab-tool-group">
        <button
          v-for="preset in PRESETS"
          :key="preset.id"
          type="button"
          class="lab-btn small"
          :disabled="spinning"
          @click="applyPreset(preset.id)"
        >
          {{ preset.label }}
        </button>
      </div>
      <div class="lab-tool-group">
        <button type="button" class="lab-btn" :disabled="spinning" @click="shellRef.openSettings()">编辑选项</button>
        <button type="button" class="lab-btn" @click="copyOptions">复制选项链接</button>
      </div>
    </template>

    <template #more>
      <label class="lab-field">
        <span class="lab-label">选项（一行一个）</span>
        <textarea
          v-model="draft"
          class="lab-textarea"
          rows="8"
          :disabled="spinning"
          spellcheck="false"
          aria-label="转盘选项，一行一个"
        />
        <span class="lab-field-row">
          <button type="button" class="lab-btn small" :disabled="spinning || !dirty" @click="applyDraft">
            应用选项{{ dirty ? '（有未应用的修改）' : '' }}
          </button>
          <span class="lab-caption">{{ state.options.length }} 个已应用，2–24 个，每项最多 24 个字</span>
        </span>
        <ul v-if="errors.length" class="lab-error-list">
          <li v-for="(error, index) in errors" :key="index">{{ error }}</li>
        </ul>
      </label>
      <label class="lab-field">
        <span class="lab-label">配色</span>
        <select :value="state.palette" :disabled="spinning" @change="changePalette">
          <option v-for="id in PALETTE_IDS" :key="id" :value="id">{{ PALETTES[id].label }}</option>
        </select>
        <span class="lab-caption">相邻扇形刻意取不同明度，尽量都能分辨。</span>
      </label>
      <div class="lab-field">
        <span class="lab-label">记住这些选项</span>
        <label class="lab-check">
          <input type="checkbox" :checked="state.remember" :disabled="spinning" @change="toggleRemember($event.target.checked)" />
          <span>记住选项与配色（只存在这台设备的浏览器里）</span>
        </label>
        <span class="lab-caption">默认关闭；关闭开关会删除已保存的内容。</span>
      </div>
      <div class="lab-field">
        <span class="lab-label">当前盘面</span>
        <ol class="wheel-option-list">
          <li v-for="(option, index) in state.options" :key="`${option}-${index}`">
            <span class="wheel-swatch" :style="{ background: PALETTES[state.palette].colors[index % PALETTES[state.palette].colors.length] }" />
            <span>{{ option }}</span>
          </li>
        </ol>
      </div>
      <div v-if="storeHint" class="lab-inline-hint">{{ storeHint }}</div>
      <p v-if="hint" class="lab-inline-hint">{{ hint }}</p>
    </template>

    <template #about>
      <section>
        <h2>规则</h2>
        <ul>
          <li>2–24 个选项，一行一个，空行会被忽略；重复、过长会指到具体行号并保持旧盘面。</li>
          <li>点“应用选项”才替换盘面，改完没应用会提示。</li>
          <li>按 Unicode 字符计数，不会把 emoji 拆开。</li>
        </ul>
      </section>
      <section>
        <h2>随机与结果</h2>
        <p>用 crypto.getRandomValues 生成随机数，再做拒绝采样，避免取模偏差。一次点击只抽一次，动画朝这个结果转去；“立即显示结果”不会重抽。</p>
        <p>页面隐藏时会直接结束动画并保留结果；重新进入页面不会保留上一次结果。</p>
      </section>
      <section>
        <h2>本地存储</h2>
        <p>只有打开“记住这些选项”才会写入 localStorage，且只存选项与配色。关闭开关会立即删除。</p>
      </section>
      <section>
        <h2>分享范围</h2>
        <p>“复制选项链接”会把全部选项文字与配色放进链接，但不含结果、也不含时间或账号信息。链接里的文字不会进访问日志或搜索参数。</p>
      </section>
    </template>
  </LabShell>
  <p v-if="shareFallback" class="lab-main lab-inline-error">
    复制失败，请手动复制：<input class="lab-share-input" :value="shareFallback" readonly @focus="$event.target.select()" />
  </p>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'
import LabShell from '../../components/lab/LabShell.vue'
import { useLabLoop } from '../../composables/useLabLoop'
import { toast } from '../../stores/toast'
import { confirmAction } from '../../stores/confirm'
import {
  MAX_OPTIONS,
  PALETTE_IDS,
  PALETTES,
  PRESETS,
  clearStored,
  createWheelState,
  optionsToText,
  parseOptions,
  pickIndex,
  readStored,
  targetAngleFor,
  validateWheelConfig,
  wheelConfig,
  writeStored,
} from '../../lab/wheel/model'
import { SHARE_INVALID_HINT, buildShareUrl, copyText, decodeFragment } from '../../utils/lab/share'

const shellRef = ref(null)
const stageRef = ref(null)
const canvasRef = ref(null)
const state = ref(createWheelState())
const draft = ref(optionsToText(state.value.options))
const errors = ref([])
const angle = ref(0)
const spinning = ref(false)
const result = ref('')
const shareFallback = ref('')
const storeHint = ref('')
const hint = ref('')

let ctx = null
let size = { w: 900, h: 600, dpr: 1 }
let resizeObserver = null
let startAngle = 0
let targetAngle = 0
let elapsed = 0
let duration = 4.2
let winnerIndex = -1
let snapshot = []

const palette = computed(() => PALETTES[state.value.palette])
const dirty = computed(() => draft.value !== optionsToText(state.value.options))

const loop = useLabLoop({
  stage: stageRef,
  fps: 60,
  autoStart: false,
  respectReduced: false,
  onFrame: (dt) => {
    if (!spinning.value) {
      loop.stop()
      return
    }
    elapsed += dt
    const t = Math.min(1, elapsed / duration)
    const ease = 1 - (1 - t) ** 3
    angle.value = startAngle + (targetAngle - startAngle) * ease
    paint()
    if (t >= 1) finishSpin()
  },
})

const discRadius = () => Math.max(48, Math.min(size.w * .39, size.h * .37))

const paint = () => {
  const canvas = canvasRef.value
  if (!canvas || !ctx) return
  const { w, h, dpr } = size
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
  ctx.clearRect(0, 0, w, h)
  const cx = w / 2
  const cy = h / 2
  const radius = discRadius()
  const options = state.value.options
  const colors = palette.value.colors
  const step = (Math.PI * 2) / Math.max(1, options.length)

  ctx.save()
  ctx.translate(cx, cy)
  ctx.rotate((angle.value * Math.PI) / 180)
  for (let i = 0; i < options.length; i += 1) {
    const start = -Math.PI / 2 + i * step
    const end = start + step
    ctx.beginPath()
    ctx.moveTo(0, 0)
    ctx.arc(0, 0, radius, start, end)
    ctx.closePath()
    ctx.fillStyle = colors[i % colors.length]
    ctx.fill()
    ctx.strokeStyle = 'rgba(10,14,22,0.18)'
    ctx.lineWidth = 1
    ctx.stroke()
  }
  for (let i = 0; i < options.length; i += 1) {
    ctx.save()
    ctx.rotate(-Math.PI / 2 + (i + 0.5) * step)
    ctx.textAlign = 'right'
    ctx.textBaseline = 'middle'
    const hex = colors[i % colors.length].replace('#','')
    const lightness = parseInt(hex.slice(0,2),16)*.299 + parseInt(hex.slice(2,4),16)*.587 + parseInt(hex.slice(4,6),16)*.114
    ctx.fillStyle = lightness > 150 ? '#182f2c' : '#f6faf8'
    const short = options.length > 10 ? String(i + 1) : options[i]
    const maxChars = Math.max(3, Math.floor((radius * 0.62) / (radius * 0.055)))
    const label = [...short].length > maxChars ? `${[...short].slice(0, maxChars - 1).join('')}…` : short
    ctx.font = `600 ${Math.max(11, Math.round(radius * (options.length > 10 ? 0.075 : 0.055)))}px "Inter Variable", "Inter", system-ui, sans-serif`
    ctx.fillText(label, radius - Math.max(12, radius * 0.06), 0)
    ctx.restore()
  }
  ctx.restore()

  ctx.beginPath()
  ctx.arc(cx, cy, radius * 0.14, 0, Math.PI * 2)
  ctx.fillStyle = '#f3f2ea'
  ctx.fill()
  ctx.strokeStyle = 'rgba(255,255,255,0.35)'
  ctx.lineWidth = 2
  ctx.stroke()
  canvas.parentElement?.style.setProperty('--disc-top', `${cy-radius}px`)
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
  paint()
}

const applyDraft = () => {
  const parsed = parseOptions(draft.value)
  if (!parsed.ok) {
    errors.value = parsed.errors.map((error) => error.message)
    toast('选项没有应用：请先修正提示的行', 'error')
    return false
  }
  errors.value = []
  state.value.options = parsed.options
  result.value = ''
  draft.value = optionsToText(parsed.options)
  persistIfNeeded()
  paint()
  return true
}

const applyPreset = async (presetId) => {
  const preset = PRESETS.find((item) => item.id === presetId)
  if (!preset) return
  if (dirty.value) {
    loop.setOverlay(true)
    const ok = await confirmAction({
      title: '替换为预设选项？',
      message: '有未应用的编辑，继续会丢弃这些修改。',
      label: '替换',
      danger: true,
    })
    loop.setOverlay(false)
    if (!ok) return
  }
  state.value.options = preset.options.slice()
  draft.value = optionsToText(state.value.options)
  errors.value = []
  result.value = ''
  persistIfNeeded()
  paint()
}

const changePalette = (event) => {
  const next = event.target.value
  if (!PALETTE_IDS.includes(next)) return
  state.value.palette = next
  persistIfNeeded()
  paint()
}

const persistIfNeeded = () => {
  if (!state.value.remember) return
  const saved = writeStored(window.localStorage, state.value)
  if (!saved.ok) {
    storeHint.value = saved.message
    toast(saved.message, 'error')
  } else {
    storeHint.value = '已记住（只在这台设备）'
  }
}

const toggleRemember = (value) => {
  state.value.remember = Boolean(value)
  if (value) {
    persistIfNeeded()
  } else {
    clearStored(window.localStorage)
    storeHint.value = '已删除保存的选项'
  }
}

const spin = () => {
  if (spinning.value) return
  if (dirty.value) { toast('请先应用编辑的选项，再开始选择', 'warning'); return }
  try {
    snapshot = state.value.options.slice()
    winnerIndex = pickIndex(snapshot.length)
  } catch (error) {
    toast(error.message || '无法生成随机结果', 'error')
    return
  }
  hint.value = ''
  result.value = ''
  startAngle = angle.value
  targetAngle = targetAngleFor(winnerIndex, snapshot.length, startAngle, 5)
  elapsed = 0
  const reduced = window.matchMedia?.('(prefers-reduced-motion: reduce)')?.matches
  duration = reduced ? 0.18 : 4.2
  spinning.value = true
  loop.setPaused(false)
  loop.start()
}

const finishSpin = () => {
  if (!spinning.value) return
  angle.value = targetAngle
  spinning.value = false
  loop.setPaused(true)
  loop.stop()
  const picked = snapshot[winnerIndex]
  result.value = picked ?? ''
  paint()
  if (result.value) toast(`结果：${result.value}`, 'success')
}

const immediateResult = () => {
  if (!spinning.value) return
  finishSpin()
}

const copyOptions = async () => {
  let url = ''
  try {
    url = buildShareUrl('wheel', wheelConfig(state.value))
  } catch (error) {
    toast(error.message || '无法生成选项链接', 'error')
    return
  }
  const result2 = await copyText(url)
  if (result2.ok) {
    shareFallback.value = ''
    toast('选项链接已复制：包含全部选项文字与配色', 'success')
  } else {
    shareFallback.value = url
    shellRef.value?.openSettings()
    toast('浏览器拒绝写入剪贴板，已展开可手动复制的链接', 'warning')
  }
}

const readShare = () => {
  if (!location.hash || !location.hash.startsWith('#lab=')) return
  const parsed = decodeFragment(location.hash, 'wheel', validateWheelConfig)
  if (!parsed.ok) {
    hint.value = SHARE_INVALID_HINT
    toast(SHARE_INVALID_HINT, 'warning')
    return
  }
  state.value = createWheelState({ options: parsed.config.options, palette: parsed.config.palette, remember: false })
  draft.value = optionsToText(state.value.options)
  errors.value = []
  result.value = ''
  paint()
}

const onVisibility = () => {
  if (document.visibilityState === 'hidden' && spinning.value) finishSpin()
}
watch(loop.offscreen, value => { if (value && spinning.value) finishSpin() })

onMounted(() => {
  stageRef.value = shellRef.value?.stageRef || null
  try {
    const stored = readStored(window.localStorage)
    if (stored) {
      state.value = createWheelState({ options: stored.options, palette: stored.palette, remember: true })
      draft.value = optionsToText(state.value.options)
      storeHint.value = '已从这台设备恢复上次记住的选项'
    }
  } catch {
    storeHint.value = '当前环境无法读取本地存储'
  }
  readShare()
  resizeObserver = new ResizeObserver(() => resize())
  if (canvasRef.value) resizeObserver.observe(canvasRef.value)
  document.addEventListener('visibilitychange', onVisibility)
  requestAnimationFrame(() => resize())
})

onBeforeUnmount(() => {
  document.removeEventListener('visibilitychange', onVisibility)
  resizeObserver?.disconnect()
  resizeObserver = null
  result.value = ''
  ctx = null
})
</script>

<style scoped src="../../assets/lab.css"></style>

<style scoped>
.wheel-stage {
  position: relative;
  width: 100%;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 16px;
  background: radial-gradient(circle at 50% 44%, color-mix(in srgb, var(--bg-card) 92%, transparent), var(--bg-secondary));
  overflow: hidden;
}
.wheel-canvas {
  width: 100%;
  height: 100%;
  display: block;
}
.wheel-pointer {
  position: absolute;
  top: calc(var(--disc-top, 40px) - 18px);
  left: 50%;
  transform: translateX(-50%);
  width: 0;
  height: 0;
  border-left: 11px solid transparent;
  border-right: 11px solid transparent;
  border-top: 20px solid var(--primary-color);
  filter: drop-shadow(0 2px 4px rgba(0, 0, 0, 0.35));
  pointer-events: none;
}
.wheel-result {
  position: absolute;
  left: 50%;
  bottom: 10px;
  transform: translateX(-50%);
  margin: 0;
  padding: 6px 14px;
  border-radius: 999px;
  background: color-mix(in srgb, var(--bg-card) 78%, transparent);
  border: 1px solid var(--border-color);
  color: var(--text-primary);
  font-size: 13px;
  white-space: nowrap;
  max-width: calc(100% - 24px);
  overflow: hidden;
  text-overflow: ellipsis;
}
.lab-textarea {
  width: 100%;
  min-height: 120px;
  resize: vertical;
  padding: 10px 12px;
  border-radius: 10px;
  border: 1px solid var(--border-color);
  background: var(--bg-input);
  color: var(--text-primary);
  font-size: 13px;
  line-height: 1.6;
  font-family: inherit;
}
.lab-error-list {
  margin: 6px 0 0;
  padding-left: 18px;
  color: var(--error);
  font-size: 12px;
}
.wheel-option-list {
  margin: 0;
  padding: 0;
  list-style: none;
  display: grid;
  gap: 4px;
  max-height: 190px;
  overflow: auto;
  font-size: 12px;
  color: var(--text-secondary);
}
.wheel-option-list li {
  display: flex;
  align-items: center;
  gap: 8px;
}
.wheel-swatch {
  width: 10px;
  height: 10px;
  border-radius: 3px;
  flex: none;
  border: 1px solid rgba(0, 0, 0, 0.12);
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
@media (max-width: 380px) {
  .wheel-result {
    font-size: 12px;
  }
}
</style>
