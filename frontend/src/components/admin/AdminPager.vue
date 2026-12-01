<template>
  <div class="admin-pager-bar">
    <span class="admin-pager-summary">
      共 {{ total }} {{ unit }}<template v-if="pageSize"> · 每页 {{ pageSize }}</template>
    </span>
    <nav class="admin-pager" aria-label="表格分页" :aria-busy="busy">
      <button class="admin-page-btn" type="button" :disabled="busy || page <= 1" aria-label="上一页" @click="$emit('change', page - 1)">‹</button>
      <span class="admin-page-info" role="status">{{ page }} / {{ totalPages }}</span>
      <button class="admin-page-btn" type="button" :disabled="busy || page >= totalPages" aria-label="下一页" @click="$emit('change', page + 1)">›</button>
    </nav>
  </div>
</template>

<script setup>
defineProps({
  page: { type: Number, default: 1 },
  busy: { type: Boolean, default: false },
  totalPages: { type: Number, default: 1 },
  total: { type: Number, default: 0 },
  pageSize: { type: Number, default: 0 },
  unit: { type: String, default: '条' },
})

defineEmits(['change'])
</script>

<style scoped>
.admin-pager-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  padding: 14px 18px;
  border-top: 1px solid var(--admin-border, #1e293b);
  color: var(--admin-text-muted, #94a3b8);
  font-size: 12.5px;
}

.admin-pager {
  display: flex;
  align-items: center;
  gap: 8px;
}

.admin-page-btn {
  width: 40px;
  height: 40px;
  border-radius: 8px;
  border: 1px solid var(--admin-border, #1e293b);
  background: var(--admin-card, #111827);
  color: var(--admin-text, #e2e8f0);
  font-size: 15px;
  line-height: 1;
  cursor: pointer;
  transition: all 0.15s;
}

.admin-page-btn:hover:not(:disabled) {
  border-color: var(--primary-color);
  color: var(--primary-color);
  background: var(--bg-active);
}

.admin-page-btn:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 3px; }

.admin-page-btn:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.admin-page-info {
  min-width: 54px;
  text-align: center;
  font-variant-numeric: tabular-nums;
}
</style>
