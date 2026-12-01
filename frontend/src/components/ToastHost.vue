<template>
  <Teleport to="body">
    <div class="toast-host" aria-live="polite" aria-atomic="true">
      <transition-group name="toast-item">
        <div v-for="t in toasts" :key="t.id" :class="['toast', t.type]" role="status">
          <span class="toast-symbol"><AppIcon :name="t.type === 'success' ? 'check' : t.type === 'error' ? 'close' : t.type === 'warning' ? 'shield' : 'activity'" /></span>
          <span class="toast-text">{{ t.message }}</span>
          <button class="toast-close" type="button" aria-label="关闭提示" @click="dismiss(t.id)">×</button>
        </div>
      </transition-group>
    </div>
  </Teleport>
</template>

<script setup>
import { useToast } from '../stores/toast'
import AppIcon from './AppIcon.vue'

const { toasts, dismiss } = useToast()
</script>

<style scoped>
.toast-host {
  position: fixed;
  right: 18px;
  bottom: var(--home-welcome-offset, 18px);
  z-index: 3000;
  display: flex;
  flex-direction: column;
  gap: 10px;
  pointer-events: none;
}

.toast {
  pointer-events: auto;
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 250px;
  max-width: min(80vw, 380px);
  padding: 12px 14px;
  border-radius: 12px;
  border: 1px solid var(--border-color, #e2e8f0);
  background: var(--bg-card, #fff);
  color: var(--text-primary, #0f172a);
  box-shadow: 0 4px 8px rgba(15,23,42,.035), 0 12px 32px rgba(15,23,42,.09);
  font-size: 12px;
  line-height: 1.5;
}

.toast-text {
  flex: 1;
}

.toast-close {
  border: 0;
  background: transparent;
  color: inherit;
  opacity: 0.55;
  font-size: 16px;
  line-height: 1;
  cursor: pointer;
  padding: 0 2px;
}

.toast-close:hover {
  opacity: 1;
}

.toast-symbol { display:grid; place-items:center; width:25px; height:25px; border-radius:8px; background:var(--bg-active); color:var(--primary-color); flex-shrink:0; }
.toast-symbol svg { width:14px; height:14px; }.success .toast-symbol { color:#169576; background:rgba(27,168,132,.09); }.error .toast-symbol { color:var(--error); background:rgba(239,68,68,.09); }.warning .toast-symbol { color:#a6752a; background:rgba(186,139,57,.09); }

.toast-item-enter-active,
.toast-item-leave-active {
  transition: all 0.22s ease;
}

.toast-item-enter-from,
.toast-item-leave-to {
  opacity: 0;
  transform: translateY(8px);
}
</style>
