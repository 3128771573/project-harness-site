<template>
  <tr v-if="loading || error || empty" class="admin-state-row">
    <td :colspan="colspan">
      <div v-if="loading" class="admin-state" role="status">
        <span class="admin-spinner" />
        <span>{{ loadingText }}</span>
      </div>
      <div v-else-if="error" class="admin-state admin-state-error" role="alert">
        <span class="admin-state-msg">{{ error }}</span>
        <button class="btn" type="button" @click="$emit('retry')">重试</button>
      </div>
      <div v-else-if="empty" class="admin-state" role="status">
        <span>{{ emptyText }}</span>
      </div>
    </td>
  </tr>
</template>

<script setup>
defineProps({
  loading: { type: Boolean, default: false },
  error: { type: String, default: '' },
  empty: { type: Boolean, default: false },
  colspan: { type: Number, default: 6 },
  loadingText: { type: String, default: '加载中…' },
  emptyText: { type: String, default: '暂无数据' },
})

defineEmits(['retry'])
</script>

<style scoped>
.admin-state-row td {
  padding: 40px 16px !important;
  background: transparent;
}

.admin-state {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  color: var(--admin-text-muted, #94a3b8);
  font-size: 13px;
}

.admin-state-error {
  color: #f87171;
  flex-wrap: wrap;
}

.admin-state-msg {
  overflow-wrap: anywhere;
  max-width: 420px;
  text-align: center;
  line-height: 1.5;
}

.admin-spinner {
  width: 14px;
  height: 14px;
  border-radius: 50%;
  border: 2px solid rgba(148, 163, 184, 0.35);
  border-top-color: #818cf8;
  animation: admin-spin 0.8s linear infinite;
}

@keyframes admin-spin {
  to {
    transform: rotate(360deg);
  }
}
@media (prefers-reduced-motion: reduce) { .admin-spinner { animation: none; } }
</style>
