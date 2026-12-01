<template>
  <LabShell
    ref="shellRef"
    kicker="LAB 04 · SOUND"
    title="声音花园"
    hint="点亮几颗音符，种下一段自己的旋律。声音只有在你按下播放后才会开启。"
  >
    <template #head-actions>
      <span class="lab-status" :class="{ running: playing }"><span class="dot" />{{ statusText }}</span>
    </template>

    <template #badges>
      <span class="lab-badge accent">{{ state.notes.length }} / 16 个音符</span>
      <span class="lab-badge">{{ state.bpm }} BPM</span>
      <span class="lab-badge">{{ timbreLabel }}</span>
      <span class="lab-badge">音量 {{ state.volume }}%</span>
    </template>

    <template #overlay-left>
      <button type="button" class="lab-btn small pointer-btn" @click="stopPlayback('manual')">
        停止
      </button>
    </template>

    <template #stage>
      <div class="sound-stage">
        <div class="sound-grid" :style="{ '--scan': `${scanPercent}%` }">
          <button
            v-for="(cell,index) in cells"
            :key="`${cell.step}-${cell.pitch}`"
            type="button"
            class="sound-cell"
            :class="{ on: cell.on, beat: cell.step % 4 === 0 }"
            :aria-label="`第 ${cell.step + 1} 步，音高 ${cell.label}`"
            :aria-pressed="cell.on"
            :tabindex="index === focusedCell ? 0 : -1"
            :title="`${cell.label} · 第 ${cell.step + 1} 步`"
            @focus="focusedCell = index"
            @keydown="moveFocus($event,index)"
            @click="toggleCell(cell.step, cell.pitch)"
          />
          <div class="sound-scan" aria-hidden="true" />
        </div>
        <div class="sound-axis" aria-hidden="true">
          <span v-for="step in 16" :key="step" :class="{ beat: (step - 1) % 4 === 0 }">{{ step }}</span>
        </div>
      </div>
      <p v-if="!state.notes.length" class="lab-stage-hint">还没有音符。点格子画出旋律，或先选一个预设。</p>
      <p v-else-if="!enabled" class="lab-stage-hint">声音默认关闭。点下方“开启声音并播放”才会发声。</p>
    </template>

    <template #tools>
      <div class="lab-tool-group">
        <button type="button" class="lab-btn primary" @click="togglePlay">
          {{ playLabel }}
        </button>
        <button type="button" class="lab-btn small" @click="audition">试听此音</button>
      </div>
      <div class="lab-tool-group">
        <button
          v-for="preset in PRESETS"
          :key="preset.id"
          type="button"
          class="lab-btn small"
          @click="applyPreset(preset.id)"
        >
          {{ preset.label }}
        </button>
      </div>
      <div class="lab-tool-group">
        <button type="button" class="lab-btn" @click="clearAll">清空</button>
        <button type="button" class="lab-btn" @click="copyParams">复制参数链接</button>
      </div>
    </template>

    <template #more>
      <label class="lab-field">
        <span class="lab-label">节奏 <b>{{ state.bpm }} BPM</b></span>
        <input v-model.number="bpmModel" type="range" min="60" max="160" step="1" />
        <span class="lab-caption">运行中改速会在下一步边界的排程后生效，最多约 100 毫秒延迟。</span>
      </label>
      <label class="lab-field">
        <span class="lab-label">音色</span>
        <select :value="state.timbre" @change="changeTimbre">
          <option v-for="timbre in TIMBRES" :key="timbre.id" :value="timbre.id">{{ timbre.label }}</option>
        </select>
        <span class="lab-caption">{{ timbreHint }}</span>
      </label>
      <label class="lab-field">
        <span class="lab-label">音量 <b>{{ state.volume }}%</b></span>
        <input v-model.number="volumeModel" type="range" min="0" max="100" step="1" />
        <span class="lab-caption">音量 0 时仍然显示扫描进度，不会静默暂停动画。</span>
      </label>
      <div class="lab-field">
        <span class="lab-label">播放状态</span>
        <div class="lab-kv">
          <div><span>声音</span><b>{{ enabled ? '已开启' : '未开启' }}</b></div>
          <div><span>循环长度</span><b>{{ loopSeconds }} 秒</b></div>
          <div><span>当前步</span><b>{{ currentStepLabel }}</b></div>
          <div><span>暂停原因</span><b>{{ loop.statusText.value }}</b></div>
        </div>
      </div>
      <p v-if="hint" class="lab-inline-hint">{{ hint }}</p>
    </template>

    <template #about>
      <section>
        <h2>怎么听</h2>
        <p>声音不会自动播放。第一次需要点“开启声音并播放”，这是浏览器的要求，也避免打开页面就吓人一跳。</p>
        <ul>
          <li>十六步 = 四拍 × 四组十六分音符，循环长度随 BPM 变化。</li>
          <li>点亮或关闭一格。同一步可放不同音高，总共最多 16 个音符；方向键可移动，空格可切换音符。</li>
          <li>音色是真实的三种波形与包络，不是同一声换名字。</li>
        </ul>
      </section>
      <section>
        <h2>生命周期</h2>
        <p>切换标签页、离屏或点停止都会先淡出再关闭本次发声；回来时需要重新点播放。离开页面时音频上下文会被关闭。</p>
      </section>
      <section>
        <h2>分享范围</h2>
        <p>链接只包含音符、BPM、音色和音量，不含录音或音频数据。导入后保持静音，需要你点“开启声音”。</p>
      </section>
      <section>
        <h2>本地处理</h2>
        <p>合成、包络与调度全部在浏览器内完成，不上传旋律，也不会请求麦克风权限。</p>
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
  MAX_VOICES,
  PITCHES,
  PRESETS,
  STEPS,
  TIMBRES,
  clearNotes,
  createSoundState,
  loopDuration,
  midiToFrequency,
  pitchLabel,
  setPreset,
  soundConfig,
  stepDuration,
  toggleNote,
  validateSoundConfig,
} from '../../lab/sound/model'
import { SHARE_INVALID_HINT, buildShareUrl, copyText, decodeFragment } from '../../utils/lab/share'

const LOOKAHEAD = 0.1
const TIMER_MS = 25
const shellRef = ref(null)
const focusedCell = ref(0)
function moveFocus(event,index) {
  const offsets = {ArrowLeft:-1,ArrowRight:1,ArrowUp:-16,ArrowDown:16}
  if (!(event.key in offsets)) return
  event.preventDefault()
  const next = Math.max(0,Math.min(159,index + offsets[event.key]))
  event.currentTarget.parentElement.querySelectorAll('.sound-cell')[next]?.focus()
}
const stageRef = ref(null)
const state = ref(createSoundState())
const version = ref(0)
const playing = ref(false)
const enabled = ref(false)
const scanning = ref(0)
const shareFallback = ref('')
const hint = ref('')
const audibleStep = ref(-1)

let audioCtx = null
let master = null
let compressor = null
let schedulerTimer = 0
let nextNoteTime = 0
let currentStep = 0
let scheduled = []
let voices = []
let lastPitch = 4
let ctxGeneration = 0

const bump = () => {
  version.value += 1
}
const timbreLabel = computed(() => TIMBRES.find((item) => item.id === state.value.timbre)?.label || '柔弦')
const timbreHint = computed(() => TIMBRES.find((item) => item.id === state.value.timbre)?.description || '')
const loopSeconds = computed(() => loopDuration(state.value.bpm).toFixed(2))
const currentStepLabel = computed(() => (playing.value ? `第 ${Math.min(16, Math.floor(scanning.value * 16) + 1)} 步` : '未播放'))
const statusText = computed(() => {
  if (playing.value) return '播放中'
  return enabled.value ? '已停止' : '声音未开启'
})
const scanPercent = computed(() => (playing.value ? scanning.value : 0) * 100)
const playLabel = computed(() => {
  if (playing.value) return '停止'
  return enabled.value ? '播放' : '开启声音并播放'
})

const cells = computed(() => {
  void version.value
  const list = []
  for (let row = PITCHES.length - 1; row >= 0; row -= 1) {
    for (let step = 0; step < STEPS; step += 1) {
      const note = state.value.notes.find(([value,pitch]) => value === step && pitch === row)
      list.push({
        step,
        pitch: row,
        label: pitchLabel(row),
        on: Boolean(note && note[1] === row),
      })
    }
  }
  return list
})

const bpmModel = computed({
  get: () => state.value.bpm,
  set: (value) => {
    const num = Math.round(Number(value))
    if (!Number.isFinite(num)) return
    state.value.bpm = Math.min(160, Math.max(60, num))
    bump()
  },
})
const volumeModel = computed({
  get: () => state.value.volume,
  set: (value) => {
    const num = Math.round(Number(value))
    if (!Number.isFinite(num)) return
    state.value.volume = Math.min(100, Math.max(0, num))
    applyVolume()
    bump()
  },
})

const loop = useLabLoop({
  stage: stageRef,
  fps: 60,
  autoStart: false,
  respectReduced: false,
  onFrame: () => {
    if (!playing.value || !audioCtx) {
      loop.stop()
      return
    }
    const now = audioCtx.currentTime
    while (scheduled.length > 1 && scheduled[1].time <= now) scheduled.shift()
    const ref = scheduled[0]
    if (ref) {
      const duration = stepDuration(state.value.bpm)
      const offset = Math.min(1, Math.max(0, (now - ref.time) / duration))
      const position = (ref.step + offset) / STEPS
      scanning.value = position >= 1 ? 0.999 : Math.max(0, position)
      audibleStep.value = ref.step
    }
    if (!loop.running.value) loop.stop()
  },
})

const applyVolume = () => {
  if (!audioCtx || !master) return
  const target = Math.max(0, Math.min(0.2, (state.value.volume / 100) * 0.2))
  master.gain.setTargetAtTime(target, audioCtx.currentTime, 0.03)
}

const ensureAudio = async () => {
  if (!audioCtx) {
    const Ctor = window.AudioContext || window.webkitAudioContext
    if (!Ctor) throw new Error('当前浏览器不支持 Web Audio')
    audioCtx = new Ctor({ latencyHint: 'interactive' })
    ctxGeneration += 1
    master = audioCtx.createGain()
    master.gain.value = 0
    compressor = audioCtx.createDynamicsCompressor()
    compressor.threshold.value = -18
    compressor.knee.value = 18
    compressor.ratio.value = 4
    master.connect(compressor)
    compressor.connect(audioCtx.destination)
    applyVolume()
  }
  const context = audioCtx
  if (context.state === 'suspended') await context.resume()
  if (disposed || context !== audioCtx || context.state !== 'running') throw new Error('音频未能启动，请重试')
  enabled.value = true
}

const voiceEnvelope = (gain, start, peak, attack, duration) => {
  gain.gain.setValueAtTime(0.0001, start)
  gain.gain.exponentialRampToValueAtTime(Math.max(0.0002, peak), start + Math.max(0.005, attack))
  gain.gain.exponentialRampToValueAtTime(0.0001, start + duration)
}

const stopVoice = (voice, when) => {
  try {
    const time = when ?? audioCtx?.currentTime ?? 0
    for (const node of voice.oscs) {
      try {
        node.stop(time + 0.02)
      } catch {
        /* 已经停止 */
      }
    }
    voice.gain.gain.cancelScheduledValues(time)
    voice.gain.gain.setTargetAtTime(0.0001, time, 0.02)
    setTimeout(() => {
      try {
        voice.gain.disconnect()
      } catch {
        /* ignore */
      }
    }, 80)
  } catch {
    /* ignore */
  }
}

const trimVoices = () => {
  while (voices.length >= MAX_VOICES) {
    const oldest = voices.shift()
    if (oldest) stopVoice(oldest, audioCtx.currentTime)
  }
}

const playPitch = (pitch, when, duration = 0.3) => {
  if (!audioCtx) return
  const start = Math.max(when ?? audioCtx.currentTime, audioCtx.currentTime)
  trimVoices()
  const freq = midiToFrequency(PITCHES[pitch] ?? PITCHES[0])
  const gain = audioCtx.createGain()
  gain.connect(master)
  const oscs = []
  const extraNodes = []
  const timbre = state.value.timbre
  if (timbre === 'bell') {
    const a = audioCtx.createOscillator()
    a.type = 'sine'
    a.frequency.value = freq
    const b = audioCtx.createOscillator()
    b.type = 'sine'
    b.frequency.value = freq * 2.01
    const bGain = audioCtx.createGain()
    extraNodes.push(bGain)
    bGain.gain.value = 0.35
    a.connect(gain)
    b.connect(bGain)
    bGain.connect(gain)
    voiceEnvelope(gain, start, 0.22, 0.005, duration)
    a.start(start)
    b.start(start)
    oscs.push(a, b)
  } else if (timbre === 'round') {
    const osc = audioCtx.createOscillator()
    osc.type = 'sine'
    osc.frequency.value = freq
    osc.connect(gain)
    voiceEnvelope(gain, start, 0.26, 0.01, duration)
    osc.start(start)
    oscs.push(osc)
  } else {
    const osc = audioCtx.createOscillator()
    osc.type = 'sawtooth'
    osc.frequency.value = freq
    const filter = audioCtx.createBiquadFilter()
    extraNodes.push(filter)
    filter.type = 'lowpass'
    filter.frequency.value = 1300
    filter.Q.value = 0.7
    osc.connect(filter)
    filter.connect(gain)
    voiceEnvelope(gain, start, 0.2, 0.012, duration)
    osc.start(start)
    oscs.push(osc)
  }
  const voice = { oscs, gain, extraNodes }
  for (const osc of oscs) osc.stop(start + duration + .08)
  voices.push(voice)
  const last = oscs[0]
  if (last) {
    last.onended = () => {
      voices = voices.filter((item) => item !== voice)
      for (const node of [...oscs, ...extraNodes, gain]) { try { node.disconnect() } catch { /* already disconnected */ } }
    }
  }
}

const scheduleStep = (step, time) => {
  for (const pair of state.value.notes.filter(([value]) => value === step)) {
    playPitch(pair[1], time, Math.min(0.34, stepDuration(state.value.bpm) * 2.4))
  }
}

let disposed = false
let playbackEpoch = 0
const tick = () => {
  if (!playing.value || !audioCtx) return
  const horizon = audioCtx.currentTime + LOOKAHEAD
  while (nextNoteTime < horizon) {
    const step = currentStep
    scheduled.push({ step, time: nextNoteTime })
    scheduleStep(step, nextNoteTime)
    currentStep = (currentStep + 1) % STEPS
    nextNoteTime += stepDuration(state.value.bpm)
  }
  if (scheduled.length > 64) scheduled = scheduled.slice(-32)
  schedulerTimer = window.setTimeout(tick, TIMER_MS)
}

const startPlayback = async () => {
  const epoch = ++playbackEpoch
  try {
    await ensureAudio()
  } catch (error) {
    if (!disposed) toast(`无法开启声音：${error.message || '浏览器拒绝音频'}`, 'error')
    return
  }
  if (disposed || epoch !== playbackEpoch || !audioCtx || document.hidden || loop.offscreen.value) return
  if (playing.value) return
  applyVolume()
  playing.value = true
  hint.value = ''
  currentStep = 0
  scheduled = []
  nextNoteTime = audioCtx.currentTime + 0.08
  scanning.value = 0
  tick()
  loop.start()
}

const stopPlayback = (reason = 'manual') => {
  playbackEpoch += 1
  const wasPlaying = playing.value
  playing.value = false
  window.clearTimeout(schedulerTimer)
  schedulerTimer = 0
  scheduled = []
  currentStep = 0
  scanning.value = 0
  audibleStep.value = -1
  if (audioCtx) {
    if (master) {
      master.gain.cancelScheduledValues(audioCtx.currentTime)
      master.gain.setTargetAtTime(0.0001, audioCtx.currentTime, 0.02)
    }
    for (const voice of voices) stopVoice(voice, audioCtx.currentTime)
    voices = []
  }
  loop.stop()
  if (reason === 'hidden') hint.value = '页面切到后台，声音已停止；回来需要重新播放。'
  if (wasPlaying) applyVolume()
}

const togglePlay = () => {
  if (playing.value) stopPlayback('manual')
  else startPlayback().then(() => {
    if (playing.value) loop.setPaused(false)
  })
}

const audition = async () => {
  try {
    await ensureAudio()
  } catch (error) {
    toast(`无法开启声音：${error.message || '浏览器拒绝音频'}`, 'error')
    return
  }
  if (disposed) return
  applyVolume()
  if (playing.value) {
    toast('播放中已经在发声，可以先点停止', 'info')
    return
  }
  try {
    playPitch(lastPitch, audioCtx.currentTime, 0.4)
    toast(`试听 ${pitchLabel(lastPitch)}`, 'info')
  } catch (error) {
    toast(`播放失败：${error.message || '未知原因'}`, 'error')
  }
}

const toggleCell = (step, pitch) => {
  if (!state.value.notes.some(([s,p]) => s===step && p===pitch) && state.value.notes.length >= 16) {
    toast('最多 16 个音符，请先移除一个', 'warning'); return
  }
  toggleNote(state.value, step, pitch)
  lastPitch = pitch
  const pair = state.value.notes.find(([value,note]) => value === step && note === pitch)
  if (enabled.value && pair && pair[1] === pitch && !playing.value) {
    try {
      playPitch(pitch, audioCtx?.currentTime, 0.25)
    } catch {
      /* 试听失败不阻塞编辑 */
    }
  }
  bump()
}

const applyPreset = async (presetId) => {
  if (playing.value) stopPlayback('manual')
  if (state.value.notes.length) {
    loop.setOverlay(true)
    const ok = await confirmAction({
      title: '替换成预设旋律？',
      message: '当前音符会被预设覆盖，这一步不会自动播放声音。',
      label: '替换',
      danger: true,
    })
    loop.setOverlay(false)
    if (!ok) return
  }
  setPreset(state.value, presetId)
  bump()
}

const clearAll = async () => {
  if (playing.value) stopPlayback('manual')
  if (state.value.notes.length) {
    loop.setOverlay(true)
    const ok = await confirmAction({ title: '清空音符？', message: '会移除全部音符，可重新画或选预设。', label: '清空', danger: true })
    loop.setOverlay(false)
    if (!ok) return
  }
  clearNotes(state.value)
  bump()
}

const changeTimbre = async (event) => {
  const next = event.target.value
  if (next === state.value.timbre || !TIMBRES.some(timbre=>timbre.id===next)) return
  state.value.timbre = next
  bump()
}

const copyParams = async () => {
  let url = ''
  try {
    url = buildShareUrl('sound', soundConfig(state.value))
  } catch (error) {
    toast(error.message || '无法生成参数链接', 'error')
    return
  }
  const result = await copyText(url)
  if (result.ok) {
    shareFallback.value = ''
    toast('参数链接已复制：只含旋律与音色，不含音频', 'success')
  } else {
    shareFallback.value = url
    shellRef.value?.openSettings()
    toast('浏览器拒绝写入剪贴板，已展开可手动复制的链接', 'warning')
  }
}

const readShare = () => {
  if (!location.hash || !location.hash.startsWith('#lab=')) return
  const result = decodeFragment(location.hash, 'sound', validateSoundConfig)
  if (!result.ok) {
    hint.value = SHARE_INVALID_HINT
    toast(SHARE_INVALID_HINT, 'warning')
    return
  }
  state.value = createSoundState(result.config)
  playing.value = false
  hint.value = '旋律已载入，点击开启声音'
  bump()
}

const onVisibility = () => {
  if (document.visibilityState === 'hidden') {
    stopPlayback('hidden')
    if (audioCtx && audioCtx.state === 'running') audioCtx.suspend().catch(() => {})
  }
}

const onBlur = () => {
  if (playing.value && document.visibilityState === 'visible') {
    /* 窗口失焦不强制停声，交给标签页可见性 */
  }
}
watch(loop.offscreen, value => {
  if (value) {
    stopPlayback('hidden')
    if (audioCtx?.state === 'running') audioCtx.suspend().catch(() => {})
  }
})

onMounted(() => {
  stageRef.value = shellRef.value?.stageRef || null
  document.addEventListener('visibilitychange', onVisibility)
  window.addEventListener('blur', onBlur)
  readShare()
})

onBeforeUnmount(() => {
  disposed = true
  const generation = ctxGeneration
  document.removeEventListener('visibilitychange', onVisibility)
  window.removeEventListener('blur', onBlur)
  stopPlayback('manual')
  if (audioCtx) {
    const closing = audioCtx
    audioCtx = null
    master = null
    compressor = null
    window.setTimeout(() => {
      if (generation !== ctxGeneration && generation !== 0) return
      if (closing.state !== 'closed') closing.close().catch(() => {})
    }, 0)
  }
})
</script>

<style scoped src="../../assets/lab.css"></style>

<style scoped>
.sound-stage {
  display: flex;
  flex-direction: column;
  gap: 8px;
  width: 100%;
  height: 100%;
  padding: 10px 20px 42px;
}
.sound-grid {
  position: relative;
  display: grid;
  grid-template-columns: repeat(16, minmax(0, 1fr));
  grid-template-rows: repeat(10, minmax(0, 1fr));
  gap: 4px;
  flex: 1;
  min-height: 0;
  border-radius: 12px;
  overflow: hidden;
  padding: 6px;
  background: #11251d;
}
.sound-cell {
  border: 1px solid #294338;
  border-radius: 6px;
  background: #193227;
  min-width: 0;
  min-height: 18px;
  padding: 0;
  cursor: pointer;
  transition: background 120ms ease, border-color 120ms ease, transform 120ms ease;
}
.sound-cell.beat {
  background: #1f3a2e;
}
.sound-cell:hover {
  border-color: var(--primary-color);
}
.sound-cell.on {
  background: #8fc5a6;
  border-color: #b5ddc5;
  box-shadow: 0 0 0 1px color-mix(in srgb, var(--primary-color) 40%, transparent);
}
.sound-cell:focus-visible {
  outline: 2px solid var(--primary-color);
  outline-offset: 1px;
}
.sound-scan {
  position: absolute;
  top: 6px;
  bottom: 6px;
  left: calc(var(--scan) - 1px);
  width: 2px;
  border-radius: 2px;
  background: color-mix(in srgb, var(--accent-color) 80%, white);
  opacity: 0.85;
  pointer-events: none;
  transition: none;
}
.sound-axis {
  display: grid;
  grid-template-columns: repeat(16, minmax(0, 1fr));
  gap: 4px;
  padding: 0 6px;
  color: #91ab9c;
  font-size: 10px;
  text-align: center;
}
.sound-axis .beat {
  color: #d7e9dc;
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
@media (max-width: 640px) {
  .sound-stage { padding: 6px 7px 44px; }
  .sound-grid {
    gap: 3px;
    padding: 4px;
  }
  .sound-cell {
    border-radius: 4px;
  }
}
</style>
