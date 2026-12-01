<template><WorkspaceLayout class="admin-workspace" mode="admin"><router-view /></WorkspaceLayout></template>
<script setup>
import WorkspaceLayout from './WorkspaceLayout.vue'
</script>
<style scoped>
.admin-workspace :deep(.table-wrap) { border-radius:16px; box-shadow:0 3px 18px rgba(15,23,42,.025); }
.admin-workspace :deep(.table) { font-size:13px; }
.admin-workspace :deep(.table th) { font-size:11px; font-weight:500; padding-top:15px; padding-bottom:15px; color:var(--text-muted); background:color-mix(in srgb,var(--bg-secondary) 55%,var(--bg-card)); }
.admin-workspace :deep(.table td) { padding-top:20px; padding-bottom:20px; border-color:var(--border-light); }
.admin-workspace :deep(.panel),.admin-workspace :deep(.stat-card) { border-radius:16px; }
.admin-workspace :deep(.action-tag) { font-weight:500; border:1px solid var(--border-color); background:var(--bg-input); }
.admin-workspace :deep(.page-head .sub) { font-size:12px; color:var(--text-muted); }
.admin-workspace :deep(.btn) { border-radius:9px; min-height:38px; }
.admin-workspace :deep(.btn:disabled) { cursor:not-allowed; }
.admin-workspace :deep(.table-wrap .admin-pager-bar) { padding-top:17px; padding-bottom:17px; }
.admin-workspace :deep(.page-head .actions) { flex-wrap:wrap; min-width:0; }
.admin-workspace :deep(.page-head .sub) { line-height:1.8; color:var(--text-secondary); }
.admin-workspace :deep(.table th) { font-size:12px; color:var(--text-secondary); }
.admin-workspace :deep(.table td) { overflow-wrap:anywhere; }
.admin-workspace :deep(.action-tag) { color:var(--text-primary); }
.admin-workspace :deep(.search-box) { min-width:0; max-width:100%; }
.admin-workspace :deep(.search-box input) { min-width:0; flex:1; }
.admin-workspace :deep(.search-box .btn) { min-height:30px; padding:4px 10px; flex-shrink:0; margin-right:-7px; }
.admin-workspace :deep(.admin-pager-bar) { position:sticky; left:0; background:var(--bg-card); }
.admin-workspace :deep(.table-wrap) { container-type:inline-size; }
.admin-workspace :deep(.admin-state) { position:sticky; left:18px; max-width:calc(100cqw - 36px); }
.admin-workspace :deep(:is(button,a,input,select,textarea):focus-visible) { outline:2px solid var(--primary-color); outline-offset:3px; }
@media(max-width:700px) {
  .admin-workspace :deep(.page-head .actions) { width:100%; }
  .admin-workspace :deep(.page-head .search-box) { flex:1 1 200px; }
  .admin-workspace :deep(.page-head .sub .meta) { display:block; margin-left:0; font-size:12px; }
}
@media(max-width:700px) { .admin-workspace :deep(.table td) { padding-top:16px; padding-bottom:16px; } }
</style>
