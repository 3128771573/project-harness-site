/** 声音花园的纯数据模型：旋律网格、节奏、音色与参数校验。 */
export const STEPS = 16
export const PITCHES = [60, 62, 64, 67, 69, 72, 74, 76, 79, 81]
export const MAX_NOTES = 16
export const DEFAULT_BPM = 120
export const MIN_BPM = 60
export const MAX_BPM = 160
export const DEFAULT_VOLUME = 40
export const MAX_VOICES = 8

export const TIMBRES = [
  { id: 'soft', label: '柔弦', description: '低通锯齿，柔和的弦垫感' },
  { id: 'round', label: '圆音', description: '正弦，干净饱满' },
  { id: 'bell', label: '轻铃', description: '双正弦泛音，快速衰减的铃音' },
]
export const TIMBRE_IDS = TIMBRES.map((item) => item.id)

export const PRESETS = [
  {
    id: 'morning',
    label: '晨光',
    notes: [
      [0, 4],
      [3, 6],
      [4, 7],
      [6, 6],
      [8, 4],
      [11, 2],
      [12, 4],
      [14, 1],
    ],
  },
  {
    id: 'rain',
    label: '雨滴',
    notes: [
      [1, 8],
      [2, 4],
      [5, 6],
      [7, 3],
      [9, 7],
      [10, 5],
      [13, 8],
      [15, 6],
    ],
  },
  {
    id: 'night',
    label: '夜行',
    notes: [
      [0, 0],
      [2, 3],
      [4, 5],
      [6, 3],
      [8, 7],
      [10, 5],
      [12, 3],
      [14, 1],
    ],
  },
]

export function stepDuration(bpm) {
  return 60 / Math.max(MIN_BPM, Math.min(MAX_BPM, bpm)) / 4
}

export function loopDuration(bpm) {
  return STEPS * stepDuration(bpm)
}

export function createSoundState(overrides = {}) {
  const base = {
    bpm: DEFAULT_BPM,
    timbre: 'soft',
    volume: DEFAULT_VOLUME,
    notes: PRESETS[0].notes.map(([step, pitch]) => [step, pitch]),
  }
  const merged = { ...base, ...overrides }
  return normalizeState(merged)
}

export function normalizeState(state) {
  const notes = Array.isArray(state.notes)
    ? state.notes
        .filter((pair) => Array.isArray(pair) && pair.length === 2)
        .map(([step, pitch]) => [clampInt(step, 0, STEPS - 1, 0), clampInt(pitch, 0, PITCHES.length - 1, 0)])
    : []
  const seen = new Set()
  const unique = []
  for (const pair of notes) {
    const key = `${pair[0]}:${pair[1]}`
    if (seen.has(key)) continue
    seen.add(key)
    unique.push(pair)
  }
  unique.sort((a, b) => a[0] - b[0])
  return {
    bpm: clampInt(state.bpm, MIN_BPM, MAX_BPM, DEFAULT_BPM),
    timbre: TIMBRE_IDS.includes(state.timbre) ? state.timbre : 'soft',
    volume: clampInt(state.volume, 0, 100, DEFAULT_VOLUME),
    notes: unique.slice(0, MAX_NOTES),
  }
}

function clampInt(value, min, max, fallback) {
  const num = Math.round(Number(value))
  if (!Number.isFinite(num)) return fallback
  return Math.min(max, Math.max(min, num))
}

export function noteAt(state, step) {
  const pair = state.notes.find(([value]) => value === step)
  return pair ? pair[1] : null
}

/** 同一步可放不同音高，点击同一格则删除；总量最多 16 个。 */
export function toggleNote(state, step, pitch) {
  if (!Number.isInteger(step) || step < 0 || step >= STEPS) return
  if (!Number.isInteger(pitch) || pitch < 0 || pitch >= PITCHES.length) return
  const index = state.notes.findIndex(([value, note]) => value === step && note === pitch)
  if (index >= 0) {
    state.notes.splice(index, 1)
  } else if (state.notes.length < MAX_NOTES) {
    state.notes.push([step, pitch])
  }
  state.notes.sort((a, b) => a[0] - b[0])
}

export function clearNotes(state) {
  state.notes = []
}

export function setPreset(state, presetId) {
  const preset = PRESETS.find((item) => item.id === presetId)
  if (!preset) return false
  state.notes = preset.notes.map(([step, pitch]) => [step, pitch])
  return true
}

export function soundConfig(state) {
  return {
    bpm: state.bpm,
    timbre: state.timbre,
    volume: state.volume,
    notes: state.notes.map(([step, pitch]) => [step, pitch]),
  }
}

const CONFIG_KEYS = ['bpm', 'timbre', 'volume', 'notes']

export function validateSoundConfig(config) {
  const bad = (message) => ({ ok: false, message })
  if (!config || typeof config !== 'object' || Array.isArray(config)) return bad('配置不是对象')
  const keys = Object.keys(config)
  for (const key of keys) if (!CONFIG_KEYS.includes(key)) return bad(`未知字段 ${key}`)
  if (!Number.isInteger(config.bpm) || config.bpm < MIN_BPM || config.bpm > MAX_BPM) return bad('bpm 必须是 60–160 的整数')
  if (!TIMBRE_IDS.includes(config.timbre)) return bad('音色不在可选范围内')
  if (!Number.isInteger(config.volume) || config.volume < 0 || config.volume > 100) return bad('音量必须是 0–100 的整数')
  if (!Array.isArray(config.notes)) return bad('notes 必须是数组')
  if (config.notes.length > MAX_NOTES) return bad('最多 16 个音符')
  const seen = new Set()
  for (const pair of config.notes) {
    if (!Array.isArray(pair) || pair.length !== 2) return bad('音符必须是 [step, pitch] 数组')
    const [step, pitch] = pair
    if (!Number.isInteger(step) || step < 0 || step >= STEPS) return bad('step 必须是 0–15 的整数')
    if (!Number.isInteger(pitch) || pitch < 0 || pitch >= PITCHES.length) return bad('pitch 必须是 0–9 的整数')
    const key = `${step}:${pitch}`
    if (seen.has(key)) return bad('同一个位置出现了重复音符')
    seen.add(key)
  }
  return { ok: true, value: config }
}

export function midiToFrequency(midi) {
  return 440 * 2 ** ((midi - 69) / 12)
}

export function pitchLabel(pitch) {
  const midi = PITCHES[pitch] ?? PITCHES[0]
  const names = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']
  return `${names[midi % 12]}${Math.floor(midi / 12) - 1}`
}
