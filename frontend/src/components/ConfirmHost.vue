<template>
  <dialog ref="dialog" class="confirm-dialog" aria-labelledby="confirm-title" @cancel.prevent="respond(false)" @close="respond(false)">
    <div class="confirm-icon" :class="{ danger: confirmation.danger }"><AppIcon :name="confirmation.danger ? 'shield' : 'settings'" /></div>
    <h2 id="confirm-title">{{ confirmation.title }}</h2><p>{{ confirmation.message }}</p>
    <div class="confirm-actions"><button autofocus type="button" @click="respond(false)">取消</button><button type="button" class="confirm-submit" :class="{ danger: confirmation.danger }" @click="respond(true)">{{ confirmation.label }}</button></div>
  </dialog>
</template>
<script setup>
import { ref, watch, nextTick } from 'vue'
import AppIcon from './AppIcon.vue'
import { confirmation, respond } from '../stores/confirm'
const dialog = ref(null)
watch(() => confirmation.open, async open => { await nextTick(); if (open && !dialog.value.open) dialog.value.showModal(); else if (!open && dialog.value.open) dialog.value.close() })
</script>
<style scoped>
.confirm-dialog { margin:auto; padding:28px; width:min(440px,calc(100vw - 32px)); background:var(--bg-card); color:var(--text-primary); border:1px solid var(--border-color); border-radius:18px; box-shadow:var(--shadow-lg); }.confirm-dialog::backdrop { background:rgba(8,12,23,.5); backdrop-filter:blur(3px); }.confirm-icon { width:44px; height:44px; display:grid; place-items:center; color:var(--primary-color); background:var(--bg-active); border-radius:13px; margin-bottom:20px; }.confirm-icon svg { width:23px; height:23px; }.confirm-icon.danger { background:rgba(239,68,68,.1); color:var(--error); }h2 { font-size:20px; margin-bottom:10px; }p { color:var(--text-secondary); font-size:14px; line-height:1.9; }.confirm-actions { display:flex; justify-content:flex-end; gap:10px; margin-top:28px; }button { border:1px solid var(--border-color); padding:10px 18px; border-radius:9px; background:var(--bg-card); color:var(--text-primary); font-weight:600; cursor:pointer; }.confirm-submit { color:#fff; background:var(--primary-color); border-color:transparent; }.confirm-submit.danger { background:#dc3545; }
</style>
