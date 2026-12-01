<template>
  <div v-if="loading" class="navigation-progress" role="status" aria-label="正在打开页面"><i aria-hidden="true" /></div>
  <aside v-if="failedPath" class="navigation-error" role="alert">
    <div><strong>页面加载失败</strong><p>请检查网络后重新加载。</p></div>
    <button type="button" @click="retry">重新加载</button><button type="button" class="dismiss" aria-label="关闭加载提示" @click="dismiss">×</button>
  </aside>
</template>
<script setup>
import { useNavigationFeedback } from '../composables/useNavigationFeedback'
const { loading, failedPath, retry, dismiss } = useNavigationFeedback()
</script>
<style scoped>
.navigation-progress{position:fixed;inset:0 0 auto;height:3px;z-index:1000;overflow:hidden;background:color-mix(in srgb,var(--primary-color) 15%,transparent);pointer-events:none}
.navigation-progress i{display:block;width:35%;height:100%;background:var(--primary-color);animation:navigation-travel 1.1s cubic-bezier(.4,0,.2,1) infinite}
@keyframes navigation-travel{from{transform:translateX(-105%)}to{transform:translateX(390%)}}
.navigation-error{position:fixed;z-index:1000;left:50%;bottom:max(24px,env(safe-area-inset-bottom));transform:translateX(-50%);width:min(580px,calc(100% - 32px));display:flex;align-items:center;gap:18px;padding:18px 20px;background:var(--bg-card);color:var(--text-primary);border:1px solid var(--border-color);border-radius:14px;box-shadow:var(--shadow-lg)}
.navigation-error strong{font-size:13px;font-weight:600}.navigation-error p{font-size:11px;line-height:1.8;color:var(--text-secondary);margin-top:5px}.navigation-error button{flex-shrink:0;min-height:44px;border:1px solid var(--border-color);border-radius:8px;padding:8px 12px;background:var(--bg-secondary);color:var(--text-primary);font:inherit;font-size:12px;cursor:pointer}.navigation-error .dismiss{border:0;background:none;font-size:20px;padding:8px;min-width:36px}.navigation-error button:focus-visible{outline:2px solid var(--primary-color);outline-offset:3px}
@media(max-width:600px){.navigation-error{gap:10px;padding:15px}.navigation-error p{font-size:11px}.navigation-error button{padding:8px;font-size:11px}}
@media(prefers-reduced-motion:reduce){.navigation-progress i{animation:none;width:100%;opacity:.7}}
</style>
