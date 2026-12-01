/** 选择转盘的纯数据模型：选项校验、随机抽取、终角映射与本地存储。 */
export const STORAGE_KEY = 'harness-lab-wheel-v1'
export const MIN_OPTIONS = 2
export const MAX_OPTIONS = 24
export const MAX_OPTION_CODE_POINTS = 24
export const MAX_TEXT_UNITS = 2000

export const PALETTES = {
  coral: {
    label: '珊瑚',
    colors: ['#d59c85', '#e3c69d', '#e6dcb9', '#93b5a3', '#6f9c98', '#a1aaa0', '#c6a6a2', '#c9b48a'],
    text: '#1b2230',
    pointer: '#1b2230',
  },
  ocean: {
    label: '海洋',
    colors: ['#2f6f9f', '#3f8fb5', '#4fa8b8', '#6fc3b6', '#8fd0c8', '#b7dbe0', '#7f9fd0', '#5f7fb0'],
    text: '#f4fbff',
    pointer: '#dff3ff',
  },
  forest: {
    label: '森林',
    colors: ['#3f6b4a', '#5f8a5a', '#7f9f68', '#a3b87a', '#c3c98c', '#8a9f6a', '#6b8f7a', '#9fae8a'],
    text: '#f6fbf2',
    pointer: '#f6fbf2',
  },
}
export const PALETTE_IDS = Object.keys(PALETTES)

export const PRESETS = [
  { id: 'lunch', label: '午饭', options: ['牛肉面', '轻食沙拉', '日式咖喱', '番茄意面', '麻辣烫', '砂锅粥'] },
  { id: 'weekend', label: '周末', options: ['去公园散步', '看一场电影', '整理书架', '做一顿大餐', '骑车出门', '睡到自然醒', '逛旧书店', '和朋友吃饭'] },
]

export function createWheelState(overrides = {}) {
  return {
    options: Array.isArray(overrides.options) && overrides.options.length >= MIN_OPTIONS ? overrides.options.slice(0, MAX_OPTIONS) : PRESETS[0].options.slice(),
    palette: PALETTE_IDS.includes(overrides.palette) ? overrides.palette : 'coral',
    remember: Boolean(overrides.remember),
  }
}

/** 文本 → 选项。严格校验行号、码点数、重复项与总量。 */
export function parseOptions(text) {
  const errors = []
  if (typeof text !== 'string') return { ok: false, errors: [{ line: 0, message: '内容不是文本' }] }
  if (text.length > MAX_TEXT_UNITS) {
    return { ok: false, errors: [{ line: 0, message: `总输入不能超过 ${MAX_TEXT_UNITS} 个字符` }] }
  }
  const lines = text.split(/\r?\n/)
  const options = []
  const seen = new Map()
  lines.forEach((raw, index) => {
    const value = raw.trim()
    if (!value) return
    const codePoints = [...value].length
    if (codePoints > MAX_OPTION_CODE_POINTS) {
      errors.push({ line: index + 1, message: `第 ${index + 1} 行超过 ${MAX_OPTION_CODE_POINTS} 个字（按字符计）` })
      return
    }
    if (seen.has(value)) {
      errors.push({ line: index + 1, message: `第 ${index + 1} 行与第 ${seen.get(value)} 行重复：${value}` })
      return
    }
    seen.set(value, index + 1)
    options.push(value)
  })
  if (errors.length) return { ok: false, errors }
  if (options.length < MIN_OPTIONS) return { ok: false, errors: [{ line: 0, message: `至少需要 ${MIN_OPTIONS} 个选项` }] }
  if (options.length > MAX_OPTIONS) return { ok: false, errors: [{ line: 0, message: `最多 ${MAX_OPTIONS} 个选项` }] }
  return { ok: true, options }
}

export function optionsToText(options) {
  return options.join('\n')
}

/** 拒绝采样：limit = floor(2^32/N) × N，保证等概率。 */
export function pickIndex(count, cryptoObj = globalThis.crypto) {
  if (!Number.isInteger(count) || count < MIN_OPTIONS || count > MAX_OPTIONS) {
    throw new Error('选项数量不合法')
  }
  if (!cryptoObj || typeof cryptoObj.getRandomValues !== 'function') {
    throw new Error('当前浏览器不支持安全随机数')
  }
  const limit = Math.floor(0x100000000 / count) * count
  const buffer = new Uint32Array(1)
  for (let attempt = 0; attempt < 16; attempt += 1) {
    cryptoObj.getRandomValues(buffer)
    const value = buffer[0]
    if (value < limit) return value % count
  }
  throw new Error('随机数生成失败，请重试')
}

export function normalizeAngle(angle) {
  const value = angle % 360
  return value < 0 ? value + 360 : value
}

/**
 * 指针固定在正上方。扇区 i 占据 [i·step, (i+1)·step)，顺时针。
 * 让扇区中心停在指针下所需的最终角度（相对当前角向前至少 spins 圈）。
 */
export function targetAngleFor(index, count, currentAngle = 0, spins = 5) {
  const step = 360 / count
  const center = (index + 0.5) * step
  const targetMod = normalizeAngle(-center)
  const currentMod = normalizeAngle(currentAngle)
  let delta = targetMod - currentMod
  const minimum = Math.max(4, Math.min(6, spins)) * 360
  while (delta < minimum) delta += 360
  return currentAngle + delta
}

export function sectorMidAngle(index, count) {
  return ((index + 0.5) * 360) / count
}

export function wheelConfig(state) {
  return { options: state.options.slice(), palette: state.palette }
}

const CONFIG_KEYS = ['options', 'palette']

export function validateWheelConfig(config) {
  const bad = (message) => ({ ok: false, message })
  if (!config || typeof config !== 'object' || Array.isArray(config)) return bad('配置不是对象')
  for (const key of Object.keys(config)) if (!CONFIG_KEYS.includes(key)) return bad(`未知字段 ${key}`)
  if (!Array.isArray(config.options)) return bad('options 必须是数组')
  if (config.options.length < MIN_OPTIONS) return bad(`至少需要 ${MIN_OPTIONS} 个选项`)
  if (config.options.length > MAX_OPTIONS) return bad(`最多 ${MAX_OPTIONS} 个选项`)
  const seen = new Set()
  let units = 0
  for (const option of config.options) {
    if (typeof option !== 'string') return bad('选项必须是字符串')
    const trimmed = option.trim()
    if (!trimmed) return bad('选项不能为空')
    if (trimmed !== option) return bad('选项不能带首尾空白')
    const codePoints = [...option].length
    if (codePoints > MAX_OPTION_CODE_POINTS) return bad(`单个选项不能超过 ${MAX_OPTION_CODE_POINTS} 个字`)
    units += option.length
    if (seen.has(option)) return bad('选项不能重复')
    seen.add(option)
  }
  if (units > MAX_TEXT_UNITS) return bad(`选项总长度不能超过 ${MAX_TEXT_UNITS} 个字符`)
  if (!PALETTE_IDS.includes(config.palette)) return bad('配色不在可选范围内')
  return { ok: true, value: { options: config.options.slice(), palette: config.palette } }
}

/** 存储读取：只接受通过校验的 v1 结构，损坏时返回 null。 */
export function readStored(storage) {
  try {
    const raw = storage?.getItem(STORAGE_KEY)
    if (!raw) return null
    const parsed = JSON.parse(raw)
    if (!parsed || parsed.v !== 1) return null
    const config = { options: parsed.options, palette: parsed.palette }
    const checked = validateWheelConfig(config)
    if (!checked.ok) {
      storage.removeItem(STORAGE_KEY)
      return null
    }
    return config
  } catch {
    try {
      storage?.removeItem(STORAGE_KEY)
    } catch {
      /* ignore */
    }
    return null
  }
}

export function writeStored(storage, state) {
  if (!storage) return { ok: false, message: '当前环境不支持本地存储' }
  try {
    storage.setItem(STORAGE_KEY, JSON.stringify({ v: 1, options: state.options, palette: state.palette }))
    return { ok: true }
  } catch {
    return { ok: false, message: '浏览器拒绝写入本地存储（可能是隐私模式或空间已满）' }
  }
}

export function clearStored(storage) {
  try {
    storage?.removeItem(STORAGE_KEY)
  } catch {
    /* ignore */
  }
}
