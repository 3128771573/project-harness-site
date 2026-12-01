/** 奇怪时钟的纯数据模型：表盘模式、时区读取与配色。 */
export const MODES = [
  { id: 'orbit', label: '轨道钟', description: '三层轨道交叠，角度本身在报时' },
  { id: 'flip', label: '翻页钟', description: '时分秒各自翻页，只有变化的位会动' },
  { id: 'dial', label: '沙漏日晷', description: '一天走过去多少，盘面就亮起多少' },
]
export const MODE_IDS = MODES.map((item) => item.id)

export const PALETTES = {
  ink: { label: '墨夜', bg: ['#0b1020', '#131a2e', '#0a0f1c'], text: '#e7ecf7', muted: '#8b96b3', accent: '#8ab4ff', warm: '#ffcf8a', track: 'rgba(255,255,255,0.08)' },
  mist: { label: '晨雾', bg: ['#eef2f7', '#e3eaf3', '#f7f9fc'], text: '#1c2433', muted: '#6b7788', accent: '#3f6fd8', warm: '#e0913f', track: 'rgba(28,36,51,0.08)' },
  deep: { label: '深海', bg: ['#04121c', '#082433', '#020a12'], text: '#dff3f6', muted: '#7c9aa6', accent: '#57d7c9', warm: '#ffb27a', track: 'rgba(255,255,255,0.07)' },
}
export const PALETTE_IDS = Object.keys(PALETTES)

export const TIMEZONES = [
  { id: 'Asia/Shanghai', label: 'Asia/Shanghai（中国标准时间）', short: 'Asia/Shanghai' },
  { id: 'UTC', label: 'UTC（协调世界时）', short: 'UTC' },
]
export const TIMEZONE_IDS = TIMEZONES.map((item) => item.id)

export const DEFAULT_CLOCK = {
  mode: 'orbit',
  palette: 'ink',
  timezone: 'Asia/Shanghai',
  seconds: true,
}

export function createClockState(overrides = {}) {
  return {
    mode: MODE_IDS.includes(overrides.mode) ? overrides.mode : DEFAULT_CLOCK.mode,
    palette: PALETTE_IDS.includes(overrides.palette) ? overrides.palette : DEFAULT_CLOCK.palette,
    timezone: TIMEZONE_IDS.includes(overrides.timezone) ? overrides.timezone : DEFAULT_CLOCK.timezone,
    seconds: typeof overrides.seconds === 'boolean' ? overrides.seconds : DEFAULT_CLOCK.seconds,
  }
}

const two = (value) => String(value).padStart(2, '0')

/**
 * 每次都从真实时间读取：用 Date.now() + Intl.DateTimeFormat.formatToParts，
 * 不做“上次 + 1 秒”的推算，也不用固定偏移量加减时区。
 */
export function readClock(timeZone = 'Asia/Shanghai', now = new Date()) {
  const zone = TIMEZONE_IDS.includes(timeZone) ? timeZone : DEFAULT_CLOCK.timezone
  const parts = new Intl.DateTimeFormat('en-GB', {
    timeZone: zone,
    hourCycle: 'h23',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  }).formatToParts(now)
  const map = {}
  for (const part of parts) if (part.type !== 'literal') map[part.type] = part.value
  let hour = Number(map.hour)
  if (hour === 24) hour = 0
  const minute = Number(map.minute)
  const second = Number(map.second)
  const year = Number(map.year)
  const month = Number(map.month)
  const day = Number(map.day)
  const weekday = new Intl.DateTimeFormat('zh-CN', { timeZone: zone, weekday: 'long' }).format(now)
  const dayProgress = (hour * 3600 + minute * 60 + second) / 86400
  return {
    year,
    month,
    day,
    hour,
    minute,
    second,
    weekday,
    timezone: zone,
    timeText: `${two(hour)}:${two(minute)}:${two(second)}`,
    hourText: two(hour),
    minuteText: two(minute),
    secondText: two(second),
    dateText: `${year}年${two(month)}月${two(day)}日 ${weekday}`,
    iso: `${year}-${two(month)}-${two(day)}T${two(hour)}:${two(minute)}:${two(second)}${zone === 'UTC' ? 'Z' : '+08:00'}`,
    dayProgress,
    dayPercentText: `${(dayProgress * 100).toFixed(1)}%`,
  }
}

/** 毫秒到下一个整秒的等待，用于对齐秒边界。 */
export function msUntilNextSecond(nowMs = Date.now()) {
  const remainder = nowMs % 1000
  return 1000 - remainder + 4
}

/** 轨道角度：0 度在正上方，顺时针。 */
export function orbitAngles(clock) {
  const hourAngle = (((clock.hour % 12) + clock.minute / 60 + clock.second / 3600) / 12) * 360
  const minuteAngle = ((clock.minute + clock.second / 60) / 60) * 360
  const secondAngle = (clock.second / 60) * 360
  return { hourAngle, minuteAngle, secondAngle }
}

export function clockConfig(state) {
  return { mode: state.mode, palette: state.palette, timezone: state.timezone, seconds: state.seconds }
}

const CONFIG_KEYS = ['mode', 'palette', 'timezone', 'seconds']

export function validateClockConfig(config) {
  const bad = (message) => ({ ok: false, message })
  if (!config || typeof config !== 'object' || Array.isArray(config)) return bad('配置不是对象')
  for (const key of Object.keys(config)) if (!CONFIG_KEYS.includes(key)) return bad(`未知字段 ${key}`)
  if (!MODE_IDS.includes(config.mode)) return bad('表盘模式不在可选范围内')
  if (!PALETTE_IDS.includes(config.palette)) return bad('配色不在可选范围内')
  if (!TIMEZONE_IDS.includes(config.timezone)) return bad('时区不在可选范围内')
  if (typeof config.seconds !== 'boolean') return bad('seconds 必须是布尔值')
  return { ok: true, value: config }
}

export function clockToMinuteOfDay(clock) {
  return clock.hour * 60 + clock.minute + clock.second / 60
}
