<template>
  <div class="spark" :style="{ height: height + 'px' }">
    <svg :viewBox="`0 0 ${W} ${height}`" preserveAspectRatio="none" aria-hidden="true">
      <defs>
        <linearGradient :id="gid" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" :stop-color="color" stop-opacity="0.35" />
          <stop offset="100%" :stop-color="color" stop-opacity="0" />
        </linearGradient>
      </defs>
      <line v-if="showZero" :x1="0" :y1="height - 1" :x2="W" :y2="height - 1" class="base" />
      <path v-if="areaPath" :d="areaPath" :fill="`url(#${gid})`" stroke="none" />
      <polyline v-if="linePoints" :points="linePoints" fill="none" :stroke="color" stroke-width="1.6"
        stroke-linecap="round" stroke-linejoin="round" vector-effect="non-scaling-stroke" />
      <circle v-if="lastPoint" :cx="lastPoint[0]" :cy="lastPoint[1]" r="2.2" :fill="color" />
    </svg>
    <span v-if="empty" class="empty">等待采样…</span>
  </div>
</template>

<script setup>
import { computed } from 'vue'

let seq = 0

const W = 240

const props = defineProps({
  values: { type: Array, default: () => [] },
  height: { type: Number, default: 48 },
  color: { type: String, default: '#6366f1' },
  max: { type: Number, default: 0 },
  showZero: { type: Boolean, default: false },
})

const gid = `spark-grad-${++seq}`

const empty = computed(() => props.values.length < 2)

const peak = computed(() => {
  if (props.max > 0) return props.max
  return Math.max(1, ...props.values)
})

const points = computed(() => {
  const vs = props.values
  if (vs.length < 2) return []
  const pad = 2
  const usable = props.height - pad * 2
  return vs.map((v, i) => {
    const x = (W * i) / (vs.length - 1)
    const ratio = Math.min(1, Math.max(0, v / peak.value))
    return [Number(x.toFixed(1)), Number((props.height - pad - usable * ratio).toFixed(1))]
  })
})

const linePoints = computed(() => points.value.map(([x, y]) => `${x},${y}`).join(' '))
const lastPoint = computed(() => (points.value.length ? points.value[points.value.length - 1] : null))

const areaPath = computed(() => {
  if (!points.value.length) return ''
  const first = points.value[0]
  const last = points.value[points.value.length - 1]
  const line = points.value.map(([x, y]) => `L${x},${y}`).join(' ')
  return `M${first[0]},${props.height} ${line} L${last[0]},${props.height} Z`
})
</script>

<style scoped>
.spark {
  position: relative;
  width: 100%;
}

svg {
  display: block;
  width: 100%;
  height: 100%;
  overflow: visible;
}

.base {
  stroke: var(--admin-border);
  stroke-width: 1;
  stroke-dasharray: 3 4;
  opacity: 0.6;
}

.empty {
  position: absolute;
  inset: 0;
  display: grid;
  place-items: center;
  font-size: 11.5px;
  color: var(--admin-text-muted);
  opacity: 0.7;
}
</style>
