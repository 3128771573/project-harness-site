<template>
  <div class="theme-switcher" role="radiogroup" aria-label="主题切换">
    <button
      v-for="opt in options"
      :key="opt.value"
      type="button"
      class="ts-option"
      :class="{ active: themeStore.theme === opt.value }"
      :aria-checked="themeStore.theme === opt.value"
      role="radio"
      :title="opt.label"
      :aria-label="opt.label"
      @click="themeStore.setTheme(opt.value)"
    >
      <AppIcon class="ts-icon" :name="opt.icon" />
      <span class="ts-label">{{ opt.label }}</span>
    </button>
  </div>
</template>

<script setup>
import { useThemeStore } from '../stores/theme'
import AppIcon from './AppIcon.vue'

const themeStore = useThemeStore()

const options = [
  { value: 'light', icon: 'sun', label: '浅色' },
  { value: 'dark', icon: 'moon', label: '深色' },
  { value: 'system', icon: 'monitor', label: '跟随系统' },
]
</script>

<style scoped>
.theme-switcher {
  display: inline-flex;
  align-items: center;
  background: var(--bg-secondary);
  border: 1px solid var(--border-color);
  border-radius: 999px;
  padding: 3px;
  gap: 2px;
}

.ts-option {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 7px 14px;
  border: none;
  border-radius: 999px;
  background: transparent;
  color: var(--text-muted);
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  font-family: inherit;
  transition: background-color .18s ease, color .18s ease, box-shadow .18s ease;
}

.ts-option:hover {
  color: var(--text-primary);
}

.ts-option.active {
  background: var(--bg-card);
  color: var(--text-primary);
  box-shadow: var(--shadow-sm);
}

.ts-icon {
  width: 14px;
  height: 14px;
}

.ts-option:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }
@media (pointer: coarse) { .ts-option { min-width: 44px; min-height: 44px; justify-content: center; } }
@media (prefers-reduced-motion: reduce) { .ts-option { transition: none; } }
</style>
