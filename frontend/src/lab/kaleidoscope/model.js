// 镜面万花筒几何模型：相邻扇区交替反射。
// 坐标使用圆盘归一化坐标（圆心 0,0，半径 1），纯函数便于自检。

export const SECTORS = [6, 8, 12]
export const DEFAULT_SECTORS = 8
export const DEFAULT_BRUSH = 4
export const MAX_EDITABLE_STROKES = 20
export const MAX_STROKE_POINTS = 1024
export const MAX_TOTAL_POINTS = 20000
export const ART_SIZE = 1024

export const PALETTES = {
  aurora: {
    id: 'aurora',
    label: '极光',
    bg: ['#0a1015', '#0d1722', '#0a0f16'],
    colors: ['#67e8f9', '#a5b4fc', '#c084fc', '#7dd3fc'],
    glow: true,
  },
  coral: {
    id: 'coral',
    label: '珊瑚',
    bg: ['#211218', '#2a151b', '#1b0f14'],
    colors: ['#fb7185', '#fdba74', '#f472b6', '#fda4af'],
    glow: true,
  },
  ink: {
    id: 'ink',
    label: '墨线',
    bg: ['#f2efe6', '#eae5d8', '#f6f3ec'],
    colors: ['#111827', '#374151', '#1f2937', '#4b5563'],
    glow: false,
  },
}
export const PALETTE_IDS = Object.keys(PALETTES)

const TAU = Math.PI * 2

export function sectorAngle(sectors) {
  return TAU / sectors
}

export function normalizePoint(screenX, screenY, centerX, centerY, radius) {
  return { x: (screenX - centerX) / radius, y: (screenY - centerY) / radius }
}

export function radiusOf(point) {
  return Math.hypot(point.x, point.y)
}

/**
 * 扇区 i 的几何变换：偶数 rotate(iθ)；奇数 rotate((i+1)θ)·reflect(y)。
 * 返回归一化坐标。
 */
export function transformPoint(point, sectors, index) {
  const theta = sectorAngle(sectors)
  const odd = index % 2 === 1
  const angle = odd ? (index + 1) * theta : index * theta
  const sx = point.x
  const sy = odd ? -point.y : point.y
  const cos = Math.cos(angle)
  const sin = Math.sin(angle)
  return { x: sx * cos - sy * sin, y: sx * sin + sy * cos }
}

/** 把一条归一化折线镜像成 sectors 条。 */
export function mirrorPolyline(points, sectors) {
  const out = []
  for (let i = 0; i < sectors; i += 1) {
    out.push(points.map((point) => transformPoint(point, sectors, i)))
  }
  return out
}

/** 采样：按距离插值，超过上限时等距重采样，避免突然截断。 */
export function appendSample(points, point, minDistance) {
  const last = points[points.length - 1]
  if (last && Math.hypot(point.x - last.x, point.y - last.y) < minDistance) return false
  if (points.length >= MAX_STROKE_POINTS) {
    const reduced = decimate(points, Math.ceil(points.length / 2))
    points.length = 0
    points.push(...reduced)
  }
  points.push(point)
  return true
}

export function decimate(points, targetLength) {
  if (points.length <= targetLength) return points.slice()
  const step = (points.length - 1) / (targetLength - 1)
  const out = []
  for (let i = 0; i < targetLength; i += 1) out.push(points[Math.round(i * step)])
  return out
}

export function totalPoints(strokes) {
  return strokes.reduce((sum, stroke) => sum + stroke.points.length, 0)
}

export function createKaleidoState(options = {}) {
  const sectors = SECTORS.includes(options.sectors) ? options.sectors : DEFAULT_SECTORS
  const palette = PALETTE_IDS.includes(options.palette) ? options.palette : 'aurora'
  return {
    sectors,
    palette,
    brush: clampNum(options.brush, 2, 24, DEFAULT_BRUSH),
    rotationSpeed: clampNum(options.rotationSpeed, 0, 12, 4),
    strokes: [],
    redo: [],
    sampleVisible: true,
    strokeSeq: 0,
  }
}

function clampNum(value, min, max, fallback) {
  const num = Number(value)
  if (!Number.isFinite(num)) return fallback
  return Math.min(max, Math.max(min, num))
}

export function makeStroke(points, palette, brush, seq) {
  const colors = PALETTES[palette].colors
  return {
    id: seq,
    points,
    color: colors[seq % colors.length],
    width: brush,
  }
}

export function kaleidoConfig(state) {
  return {
    sectors: state.sectors,
    brush: state.brush,
    palette: state.palette,
    rotationSpeed: state.rotationSpeed,
  }
}

const isNum = (value) => typeof value === 'number' && Number.isFinite(value)

export function validateKaleidoConfig(config) {
  if (!config || typeof config !== 'object' || Array.isArray(config)) return { ok: false, message: '配置结构不合法' }
  const allowed = new Set(['sectors', 'brush', 'palette', 'rotationSpeed'])
  for (const key of Object.keys(config)) if (!allowed.has(key)) return { ok: false, message: '包含未知字段' }
  const { sectors, brush, palette, rotationSpeed } = config
  if (![6, 8, 12].includes(sectors)) return { ok: false, message: '镜面数不在允许范围' }
  if (!isNum(brush) || brush < 2 || brush > 24) return { ok: false, message: '画笔大小超出范围' }
  if (typeof palette !== 'string' || !PALETTE_IDS.includes(palette)) return { ok: false, message: '配色不在允许范围' }
  if (!isNum(rotationSpeed) || rotationSpeed < 0 || rotationSpeed > 12) return { ok: false, message: '旋转速度超出范围' }
  return { ok: true, value: { sectors, brush, palette, rotationSpeed } }
}

/** 撤销一次：返回被移除的笔（进入重做栈）；沉积回调由视图负责。 */
export function undoStroke(state) {
  const stroke = state.strokes.pop()
  if (!stroke) return null
  state.redo.push(stroke)
  return stroke
}

export function redoStroke(state) {
  const stroke = state.redo.pop()
  if (!stroke) return null
  state.strokes.push(stroke)
  return stroke
}

/** 提交一笔：清空重做栈；超过 20 笔或 2 万点时把最旧的交给 deposit 回调沉积。 */
export function commitStroke(state, stroke, deposit) {
  state.strokes.push(stroke)
  state.redo = []
  state.sampleVisible = false
  const deposited = []
  while (state.strokes.length > MAX_EDITABLE_STROKES) {
    const oldest = state.strokes.shift()
    deposited.push(oldest)
    deposit?.(oldest)
  }
  while (totalPoints(state.strokes) > MAX_TOTAL_POINTS && state.strokes.length > 1) {
    const oldest = state.strokes.shift()
    deposited.push(oldest)
    deposit?.(oldest)
  }
  return deposited
}

export function clearState(state) {
  state.strokes = []
  state.redo = []
  state.sampleVisible = true
}

/** 用于几何自检：某点的 N 个镜像到圆心距离应一致。 */
export function mirrorRadii(point, sectors) {
  return Array.from({ length: sectors }, (_, i) => radiusOf(transformPoint(point, sectors, i)))
}
