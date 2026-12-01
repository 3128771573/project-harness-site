<template>
  <article class="announcement-card" :class="`announcement-${announcement.kind || 'notice'}`">
    <span class="announcement-symbol" aria-hidden="true">{{ announcement.kind === 'maintenance' ? '◷' : announcement.kind === 'update' ? '↗' : 'i' }}</span>
    <div class="announcement-copy"><div class="announcement-meta"><span>{{ labels[announcement.kind] || '网站公告' }}</span><span v-if="announcement.pinned">置顶</span><span v-if="preview">预览 · 尚未发布</span></div><h2>{{ announcement.title || '公告标题' }}</h2><p>{{ announcement.body || '在这里写下要告诉访客的事。' }}</p>
      <template v-if="safeLink && announcement.link_label"><span v-if="preview" class="announcement-link">{{ announcement.link_label }} ↗</span><router-link v-else-if="safeLink.startsWith('/')" class="announcement-link" :to="safeLink">{{ announcement.link_label }} →</router-link><a v-else class="announcement-link" :href="safeLink" target="_blank" rel="noopener noreferrer">{{ announcement.link_label }} ↗<span class="sr-only">（新标签页）</span></a></template>
    </div>
    <button v-if="dismissible" type="button" class="announcement-close" :aria-label="`本次浏览隐藏公告：${announcement.title}`" @click="$emit('dismiss')">×</button>
  </article>
</template>
<script setup>
import { computed } from 'vue'
const props=defineProps({announcement:{type:Object,required:true},preview:Boolean,dismissible:Boolean})
defineEmits(['dismiss'])
const labels={notice:'网站公告',update:'更新动态',maintenance:'维护通知'}
const safeLink=computed(()=>{
 const value=props.announcement.link_url || ''
 if(/[\s\\]/.test(value)||/%(?:0a|0d|5c)/i.test(value))return ''
 if(value.startsWith('/')&&!value.startsWith('//'))return value
 try{const url=new URL(value);if(url.protocol==='https:'&&!url.username&&!url.password&&(!url.port||url.port==='443'))return value}catch{}
 return ''
})
</script>
<style scoped>
.announcement-card{display:flex;gap:18px;align-items:start;padding:23px 25px;border:1px solid color-mix(in srgb,#629a82 35%,var(--border-color));border-radius:15px;background:color-mix(in srgb,#5e9e7d 6%,var(--bg-card));color:var(--text-primary);text-align:left;min-width:0}
.announcement-symbol{display:grid;place-items:center;border:1px solid currentColor;border-radius:50%;width:25px;height:25px;flex-shrink:0;color:#669b80;font-size:13px;margin-top:3px}.announcement-maintenance{border-color:color-mix(in srgb,#bd9560 40%,var(--border-color));background:color-mix(in srgb,#b89460 6%,var(--bg-card))}.announcement-maintenance .announcement-symbol{color:#b18c56}.announcement-copy{min-width:0;flex:1}.announcement-meta{display:flex;gap:12px;color:var(--text-muted);font-size:10px;margin-bottom:8px;letter-spacing:.05em}.announcement-copy h2{font-size:17px;font-weight:550;line-height:1.5;margin:0 0 8px;overflow-wrap:anywhere}.announcement-copy p{font-size:13px;line-height:1.95;white-space:pre-wrap;overflow-wrap:anywhere;color:var(--text-secondary);margin:0}.announcement-link{display:inline-block;font-size:12px;font-weight:500;margin-top:13px;color:var(--primary-color)}.announcement-close{border:0;background:transparent;color:var(--text-muted);font-size:24px;width:32px;height:32px;margin:-7px -12px 0 0;cursor:pointer;flex-shrink:0}.announcement-close:hover{color:var(--text-primary)}.announcement-card :is(a,button):focus-visible{outline:3px solid var(--primary-color);outline-offset:4px}.sr-only{position:absolute;clip-path:inset(50%);width:1px;height:1px;overflow:hidden}
@media(max-width:600px){.announcement-card{padding:18px;gap:12px}.announcement-copy h2{font-size:16px}.announcement-symbol{width:21px;height:21px}.announcement-copy p{font-size:12px}}
</style>
