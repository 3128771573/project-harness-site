// 引力沙盒绘制：只负责把模型画到 2D 画布上，不持有动画循环。

import { CENTER, WORLD_H, WORLD_W, colorOf, radiusOf } from './model'

export function createMapper(width, height) {
  const scale = Math.min(width / WORLD_W, height / WORLD_H)
  const offsetX = (width - WORLD_W * scale) / 2
  const offsetY = (height - WORLD_H * scale) / 2
  return {
    scale,
    offsetX,
    offsetY,
    toScreen: (x, y) => ({ x: offsetX + x * scale, y: offsetY + y * scale }),
    toWorld: (px, py) => ({ x: (px - offsetX) / scale, y: (py - offsetY) / scale }),
  }
}

function drawArrow(ctx, from, to, color, width = 2) {
  const angle = Math.atan2(to.y - from.y, to.x - from.x)
  ctx.save()
  ctx.strokeStyle = color
  ctx.lineWidth = width
  ctx.beginPath()
  ctx.moveTo(from.x, from.y)
  ctx.lineTo(to.x, to.y)
  ctx.stroke()
  const head = 9
  ctx.beginPath()
  ctx.moveTo(to.x, to.y)
  ctx.lineTo(to.x - Math.cos(angle - 0.42) * head, to.y - Math.sin(angle - 0.42) * head)
  ctx.lineTo(to.x - Math.cos(angle + 0.42) * head, to.y - Math.sin(angle + 0.42) * head)
  ctx.closePath()
  ctx.fillStyle = color
  ctx.fill()
  ctx.restore()
}

/**
 * @param {CanvasRenderingContext2D} ctx
 * @param {object} state 模型状态
 * @param {object} view {width,height,theme:{bgA,bgB,grid,border,text,muted}, selectedId, drag, addMode, speed, showTrails}
 */
export function drawScene(ctx, state, view) {
  const { width, height } = view
  const theme = view.theme || {}
  const map = createMapper(width, height)

  ctx.save()
  ctx.clearRect(0, 0, width, height)

  const background = ctx.createLinearGradient(0, 0, width, height)
  background.addColorStop(0, theme.bgA || '#0d1112')
  background.addColorStop(1, theme.bgB || '#131b20')
  ctx.fillStyle = background
  ctx.fillRect(0, 0, width, height)

  const left = map.offsetX
  const top = map.offsetY
  const w = WORLD_W * map.scale
  const h = WORLD_H * map.scale

  ctx.save()
  ctx.beginPath()
  ctx.rect(left, top, w, h)
  ctx.clip()

  // 网格：每 100 世界单位一条
  ctx.strokeStyle = theme.grid || 'rgba(148,163,184,0.12)'
  ctx.lineWidth = 1
  ctx.beginPath()
  for (let x = 0; x <= WORLD_W; x += 100) {
    const sx = Math.round(left + x * map.scale) + 0.5
    ctx.moveTo(sx, top)
    ctx.lineTo(sx, top + h)
  }
  for (let y = 0; y <= WORLD_H; y += 100) {
    const sy = Math.round(top + y * map.scale) + 0.5
    ctx.moveTo(left, sy)
    ctx.lineTo(left + w, sy)
  }
  ctx.stroke()

  // 中心十字
  const center = map.toScreen(CENTER.x, CENTER.y)
  ctx.strokeStyle = theme.grid || 'rgba(148,163,184,0.18)'
  ctx.beginPath()
  ctx.moveTo(center.x - 6, center.y)
  ctx.lineTo(center.x + 6, center.y)
  ctx.moveTo(center.x, center.y - 6)
  ctx.lineTo(center.x, center.y + 6)
  ctx.stroke()

  // 轨迹
  if (view.showTrails !== false) {
    for (const body of state.bodies) {
      const trail = body.trail
      if (!trail || trail.length < 4) continue
      const hex = colorOf(body.palette)
      const points = trail.length / 2
      for (let i = 1; i < points; i += 1) {
        const alpha = (i / points) * 0.55
        const a = map.toScreen(trail[i * 2 - 2], trail[i * 2 - 1])
        const b = map.toScreen(trail[i * 2], trail[i * 2 + 1])
        ctx.strokeStyle = hexToRgba(hex, alpha)
        ctx.lineWidth = 1.4
        ctx.beginPath()
        ctx.moveTo(a.x, a.y)
        ctx.lineTo(b.x, b.y)
        ctx.stroke()
      }
    }
  }

  // 星体
  for (const body of state.bodies) {
    const point = map.toScreen(body.x, body.y)
    const radius = Math.max(2.5, radiusOf(body.mass) * map.scale)
    const hex = colorOf(body.palette)
    if (point.x < -radius * 4 || point.x > width + radius * 4 || point.y < -radius * 4 || point.y > height + radius * 4) {
      continue
    }

    const glow = ctx.createRadialGradient(point.x, point.y, radius * 0.2, point.x, point.y, radius * 3.2)
    glow.addColorStop(0, hexToRgba(hex, 0.5))
    glow.addColorStop(0.45, hexToRgba(hex, 0.14))
    glow.addColorStop(1, hexToRgba(hex, 0))
    ctx.fillStyle = glow
    ctx.beginPath()
    ctx.arc(point.x, point.y, radius * 3.2, 0, Math.PI * 2)
    ctx.fill()

    const core = ctx.createRadialGradient(point.x - radius * 0.35, point.y - radius * 0.35, radius * 0.15, point.x, point.y, radius)
    core.addColorStop(0, '#ffffff')
    core.addColorStop(0.35, hex)
    core.addColorStop(1, hexToRgba(hex, 0.65))
    ctx.fillStyle = core
    ctx.beginPath()
    ctx.arc(point.x, point.y, radius, 0, Math.PI * 2)
    ctx.fill()

    if (body.anchored) {
      ctx.strokeStyle = hexToRgba(hex, 0.9)
      ctx.lineWidth = 1.4
      ctx.setLineDash([3, 4])
      ctx.beginPath()
      ctx.arc(point.x, point.y, radius + 7, 0, Math.PI * 2)
      ctx.stroke()
      ctx.setLineDash([])
      ctx.fillStyle = hexToRgba(hex, 0.95)
      for (let i = 0; i < 4; i += 1) {
        const angle = (Math.PI / 2) * i
        ctx.beginPath()
        ctx.arc(point.x + Math.cos(angle) * (radius + 7), point.y + Math.sin(angle) * (radius + 7), 1.6, 0, Math.PI * 2)
        ctx.fill()
      }
    }

    if (body.id === view.selectedId) {
      ctx.strokeStyle = theme.accent || '#a5b4fc'
      ctx.lineWidth = 1.6
      ctx.setLineDash([6, 5])
      ctx.beginPath()
      ctx.arc(point.x, point.y, radius + 11, 0, Math.PI * 2)
      ctx.stroke()
      ctx.setLineDash([])
    }
  }

  // 添加模式的出生点与拖拽箭头
  if (view.drag && view.drag.active) {
    const from = map.toScreen(view.drag.x, view.drag.y)
    const to = map.toScreen(view.drag.x + view.drag.vx * 0.6, view.drag.y + view.drag.vy * 0.6)
    ctx.strokeStyle = 'rgba(226,232,240,0.55)'
    ctx.lineWidth = 1
    ctx.beginPath()
    ctx.arc(from.x, from.y, 4, 0, Math.PI * 2)
    ctx.stroke()
    drawArrow(ctx, from, to, theme.accent || '#a5b4fc', 1.8)
    ctx.font = '11px ui-sans-serif, system-ui'
    ctx.fillStyle = theme.muted || '#94a3b8'
    ctx.fillText(`v ${Math.round(Math.hypot(view.drag.vx, view.drag.vy))}`, to.x + 8, to.y - 6)
  }

  ctx.restore()

  // 世界边框
  ctx.strokeStyle = theme.border || 'rgba(148,163,184,0.28)'
  ctx.lineWidth = 1
  ctx.strokeRect(left + 0.5, top + 0.5, w - 1, h - 1)
  ctx.restore()
}

export function hexToRgba(hex, alpha) {
  const value = hex.replace('#', '')
  const full = value.length === 3 ? value.split('').map((c) => c + c).join('') : value
  const num = Number.parseInt(full, 16)
  const r = (num >> 16) & 255
  const g = (num >> 8) & 255
  const b = num & 255
  return `rgba(${r}, ${g}, ${b}, ${alpha})`
}
