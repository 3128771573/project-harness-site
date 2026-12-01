<template>
  <div class="gauge" :title="`${label} ${rounded}${unit}`">
    <svg :width="size" :height="size" :viewBox="`0 0 ${size} ${size}`" aria-hidden="true">
      <defs>
        <linearGradient :id="gid" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" :stop-color="palette[0]" />
          <stop offset="100%" :stop-color="palette[1]" />
        </linearGradient>
      </defs>
      <circle class="track" :cx="half" :cy="half" :r="radius" fill="none" :stroke-width="stroke" />
      <circle
        class="bar"
        :cx="half"
        :cy="half"
        :r="radius"
        fill="none"
        :stroke-width="stroke"
        stroke-linecap="round"
        :stroke="`url(#${gid})`"
        :stroke-dasharray="`${dash} ${circumference}`"
        :transform="`rotate(-90 ${half} ${half})`"
      />
    </svg>
    <div class="center">
      <span class="num">{{ rounded }}<i class="unit">{{ unit }}</i></span>
      <span class="label">{{ label }}</span>
      <span v-if="hint" class="hint">{{ hint }}</span>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

let seq = 0

const props = defineProps({
  value: { type: Number, default: 0 },
  label: { type: String, default: '' },
  hint: { type: String, default: '' },
  unit: { type: String, default: '%' },
  size: { type: Number, default: 128 },
  stroke: { type: Number, default: 10 },
  tone: { type: String, default: 'auto' }, // auto | ok | warn | bad | accent
})

const gid = `gauge-grad-${++seq}`

const half = computed(() => props.size / 2)
const radius = computed(() => props.size / 2 - props.stroke)
const circumference = computed(() => 2 * Math.PI * radius.value)
const rounded = computed(() => Math.round(props.value ?? 0))
const dash = computed(() => (circumference.value * Math.min(100, Math.max(0, props.value ?? 0))) / 100)

const tone = computed(() => {
  if (props.tone !== 'auto') return props.tone
  if (props.value >= 85) return 'bad'
  if (props.value >= 60) return 'warn'
  return 'ok'
})

const palette = computed(() => {
  switch (tone.value) {
    case 'bad':
      return ['#f87171', '#dc2626']
    case 'warn':
      return ['#fbbf24', '#d97706']
    case 'accent':
      return ['#818cf8', '#6366f1']
    default:
      return ['#34d399', '#059669']
  }
})
</script>

<style scoped>
.gauge {
  position: relative;
  display: inline-grid;
  place-items: center;
}

.track {
  stroke: var(--admin-border);
  opacity: 0.55;
}

.bar {
  transition: stroke-dasharray 0.7s cubic-bezier(0.4, 0, 0.2, 1);
  filter: drop-shadow(0 0 6px rgba(99, 102, 241, 0.18));
}

.center {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 1px;
  pointer-events: none;
}

.num {
  font-size: 26px;
  font-weight: 700;
  letter-spacing: -0.02em;
  color: var(--admin-text);
  line-height: 1;
  font-variant-numeric: tabular-nums;
}

.unit {
  font-style: normal;
  font-size: 12px;
  font-weight: 600;
  margin-left: 1px;
  color: var(--admin-text-muted);
}

.label {
  font-size: 11.5px;
  color: var(--admin-text-muted);
  letter-spacing: 0.04em;
  margin-top: 2px;
}

.hint {
  font-size: 10.5px;
  color: var(--admin-text-muted);
  opacity: 0.75;
  margin-top: 1px;
}
</style>
