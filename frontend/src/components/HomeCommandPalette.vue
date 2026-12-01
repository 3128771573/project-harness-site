<template>
  <dialog ref="dialog" class="home-palette" aria-labelledby="home-palette-title" @cancel.prevent="$emit('close')" @close="$emit('close')" @keydown="navigate" @pointerdown="rememberBackdropPress" @click="closeFromBackdrop" @wheel.self.prevent @touchmove.self.prevent>
    <header><h2 id="home-palette-title">快捷菜单</h2><button type="button" aria-label="关闭快捷菜单" @click="$emit('close')"><AppIcon name="close" /></button></header>
    <form @submit.prevent="submit"><div class="palette-search"><AppIcon name="search" /><input ref="input" v-model="query" aria-label="搜索快捷入口" role="combobox" aria-autocomplete="list" aria-expanded="true" aria-controls="home-palette-results" :aria-activedescendant="results[selected] ? 'home-action-'+results[selected].id : undefined" placeholder="搜索页面或操作…" autocomplete="off" autocapitalize="none" enterkeyhint="go" spellcheck="false" @compositionstart="composing=true" @compositionend="composing=false" /><kbd>ESC</kbd></div></form>
    <div id="home-palette-results" ref="resultList" class="palette-results" role="listbox" aria-label="快捷入口"><button v-for="(item,i) in results" :id="'home-action-'+item.id" :key="item.id" type="button" role="option" :aria-selected="selected===i" tabindex="-1" @pointermove="selectWithPointer(i,$event)" @click="choose(item)"><span class="palette-icon"><AppIcon :name="item.icon" /></span><span class="palette-copy"><b>{{ item.label }}</b><small>{{ item.description }}</small></span><AppIcon class="palette-arrow" :name="item.to ? 'arrow' : 'chevron'" /></button><p v-if="!results.length" class="palette-empty" role="status">没有匹配的入口，换个关键词试试。</p></div>
    <footer><span>↑ ↓ 选择 <i>·</i> Enter 打开</span><span>Ctrl / ⌘ K</span></footer>
  </dialog>
</template>
<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import AppIcon from './AppIcon.vue'
import { useSiteStore } from '../stores/site'
import { githubProfile, publicEmail } from '../utils/contact'
const site = useSiteStore()
const props=defineProps({particlesEnabled:Boolean,isAdmin:Boolean})
const emit=defineEmits(['close','action'])
const dialog=ref(null),input=ref(null),query=ref(''),selected=ref(0),resultList=ref(null),composing=ref(false)
const entries=computed(()=>[
  {id:'projects',label:'浏览作品',description:'已发布的项目与技术说明',to:'/projects',icon:'layers',keywords:'projects works 作品 项目 案例'},
  {id:'demo',label:'浏览交互展示',description:'引力、绘画、编曲与时钟',to:'/demo',icon:'activity',keywords:'demo playground 展示 实验'},
  {id:'docs',label:'网站说明',description:'浏览方式、账号使用与联系渠道',to:'/docs',icon:'file',keywords:'docs about 关于'},
  ...(githubProfile(site.github_url) || publicEmail(site.contact_email) ? [{id:'contact',label:'联系站主',description:'GitHub 主页与公开联系邮箱',to:'/docs#contact',icon:'mail',keywords:'contact github email mail 联系 邮箱 邮件'}] : []),
  {id:'space',label:'个人空间',description:'个人资料与登录概览，需登录',to:'/dashboard',icon:'user',keywords:'dashboard login 登录 个人'},
  ...(props.isAdmin?[{id:'admin',label:'管理后台',description:'账号、站点与运行记录',to:'/admin/website',icon:'shield',keywords:'admin 管理 后台'}]:[]),
  {id:'terminal',label:'回到互动终端',description:'输入命令导航，支持 Tab 补全',icon:'terminal',keywords:'terminal 终端 命令'},
  {id:'theme',label:'切换明暗主题',description:'在浅色与深色主题间切换',icon:'moon',keywords:'theme light dark 主题 明暗'},
  {id:'particles',label:props.particlesEnabled?'暂停粒子光点':'开启粒子光点',description:'偏好保存在当前浏览器',icon:'sparkles',keywords:'particles dots 粒子 光点 动效'},
  {id:'explore',label:'浏览首页内容',description:'跳到首页的内容卡片',icon:'grid',keywords:'explore bento 探索 卡片'},
])
const results=computed(()=>{
  const value=query.value.trim().toLowerCase()
  if(!value) return entries.value
  return entries.value.map(item=>{const label=item.label.toLowerCase();const score=label===value?0:label.startsWith(value)?1:label.includes(value)?2:item.keywords.toLowerCase().includes(value)?3:item.description.toLowerCase().includes(value)?4:Infinity;return {item,score}}).filter(result=>Number.isFinite(result.score)).sort((a,b)=>a.score-b.score).map(result=>result.item)
})
let restoreFocus, backdropPressed = false, pointerX, pointerY, previousOverflow, previousGutter
watch(query,()=>{selected.value=0})
watch(results,items=>{selected.value=Math.min(selected.value,Math.max(0,items.length-1))})
function choose(item) { if(!item) return; emit('action',item); emit('close') }
function submit() { if(!composing.value) choose(results.value[selected.value]) }
function selectWithPointer(index,event) {
  // Touch scrolling and a stationary mouse must not override a keyboard selection.
  if(event.pointerType!=='mouse' || (event.clientX===pointerX && event.clientY===pointerY)) return
  pointerX=event.clientX; pointerY=event.clientY; selected.value=index
}
function isBackdrop(event) {
  if(event.target!==dialog.value) return false
  const bounds=dialog.value.getBoundingClientRect()
  return event.clientX<bounds.left || event.clientX>bounds.right || event.clientY<bounds.top || event.clientY>bounds.bottom
}
function rememberBackdropPress(event) { backdropPressed=isBackdrop(event) }
function closeFromBackdrop(event) { if(backdropPressed && isBackdrop(event)) emit('close'); backdropPressed=false }
async function navigate(event) {
  if(event.isComposing||composing.value||event.keyCode===229||!['ArrowDown','ArrowUp'].includes(event.key)||!results.value.length) return
  event.preventDefault(); selected.value=(selected.value+(event.key==='ArrowDown'?1:-1)+results.value.length)%results.value.length
  await nextTick()
  const item=document.getElementById('home-action-'+results.value[selected.value]?.id),list=resultList.value
  if(!item || !list) return
  const itemBounds=item.getBoundingClientRect(),listBounds=list.getBoundingClientRect()
  if(itemBounds.top<listBounds.top) list.scrollTop-=listBounds.top-itemBounds.top
  else if(itemBounds.bottom>listBounds.bottom) list.scrollTop+=itemBounds.bottom-listBounds.bottom
}
onMounted(()=>{
  restoreFocus=document.activeElement
  const root=document.documentElement
  previousOverflow=root.style.overflow; previousGutter=root.style.scrollbarGutter
  root.style.scrollbarGutter='stable'; root.style.overflow='hidden'
  dialog.value.showModal();input.value.focus({preventScroll:true})
})
onBeforeUnmount(()=>{
  dialog.value?.close()
  document.documentElement.style.overflow=previousOverflow
  document.documentElement.style.scrollbarGutter=previousGutter
  if(restoreFocus?.isConnected) restoreFocus.focus({preventScroll:true})
})
</script>
<style scoped>
.home-palette { width:min(520px,calc(100vw - 32px)); max-height:calc(100dvh - 48px); margin:min(18dvh,160px) auto auto; padding:0; border:1px solid var(--lab-border); border-radius:17px; background:var(--lab-card); color:var(--lab-text); box-shadow:var(--shadow-lg); overflow:auto; }.home-palette::backdrop { background:rgba(5,12,11,.5); backdrop-filter:blur(7px); }header { display:flex; align-items:center; justify-content:space-between; padding:22px 22px 16px; }h2 { font-size:15px; font-weight:550; letter-spacing:-.02em; }header button { display:grid; place-items:center; border:0; border-radius:6px; background:none; color:var(--lab-muted); padding:4px; cursor:pointer; }header button svg { width:16px; height:16px; }.palette-search { display:flex; align-items:center; gap:11px; margin:0 20px 14px; padding:12px; background:var(--lab-bg); border:1px solid var(--lab-border); border-radius:9px; }.palette-search > svg { width:16px; height:16px; color:var(--lab-muted); }.palette-search input { flex:1; min-width:0; width:100%; outline:0; border:0; background:none; color:var(--lab-text); font:inherit; font-size:12px; }.palette-search:focus-within { border-color:#229d81; box-shadow:0 0 0 2px #00c79510; }kbd { font-family:inherit; font-size:8px; border:1px solid var(--lab-border); border-radius:4px; color:var(--lab-muted); padding:2px 4px; }.palette-results { max-height:370px; overflow:auto; padding:0 10px 10px; scrollbar-width:thin; }.palette-results > button { display:flex; align-items:center; gap:12px; width:100%; border:1px solid transparent; border-radius:9px; padding:12px; background:none; color:var(--lab-text); text-align:left; cursor:pointer; }.palette-results > button[aria-selected=true] { background:color-mix(in srgb,var(--lab-accent) 8%,var(--lab-card)); border-color:var(--lab-border); }.palette-icon { display:grid; place-items:center; width:33px; height:33px; flex-shrink:0; border:1px solid var(--lab-border); border-radius:9px; background:var(--lab-card); color:var(--lab-muted); }.palette-icon svg { width:16px; height:16px; }.palette-copy { flex:1; min-width:0; }.palette-copy b { display:block; font-size:12px; font-weight:550; }.palette-copy small { display:block; color:var(--lab-muted); font-size:10px; margin-top:4px; line-height:1.6; }.palette-arrow { width:13px; height:13px; color:var(--lab-muted); }.palette-empty { padding:28px 12px; text-align:center; font-size:12px; color:var(--lab-muted); }footer { display:flex; justify-content:space-between; gap:15px; border-top:1px solid var(--lab-border); padding:13px 22px; font-size:9px; color:var(--lab-muted); }footer i { font-style:normal; margin:0 6px; }button:focus-visible { outline:2px solid #229d81; outline-offset:2px; }
@media(max-width:600px) { .home-palette { margin:10dvh auto auto; }.palette-results { max-height:49dvh; }header { padding:21px 18px 16px; }.palette-search { margin-left:16px; margin-right:16px; }h2 { font-size:14px; } }
</style>
<style scoped>
.palette-search input:focus-visible { outline:0; }.palette-results,.home-palette { overscroll-behavior:contain; }
.home-palette { --palette-top:min(18dvh,160px); max-height:calc(100dvh - var(--palette-top) - 24px); margin:var(--palette-top) auto auto; overflow:hidden; }
.home-palette[open] { display:flex; flex-direction:column; animation:palette-appear .16s ease-out; }
.home-palette > header,.home-palette > form,.home-palette > footer { flex-shrink:0; }
.palette-results { min-height:0; }
.palette-results > button,header button { touch-action:manipulation; }
.palette-results > button { transition:background-color .12s ease,border-color .12s ease; }
header button { min-width:36px; min-height:36px; }
@keyframes palette-appear { from { opacity:0; transform:translateY(-6px); } to { opacity:1; transform:translateY(0); } }
@media(max-width:600px) { .home-palette { --palette-top:10dvh; }.palette-search input { font-size:16px; }.palette-search { min-height:48px; }header button { min-width:44px; min-height:44px; } }
@media(prefers-reduced-motion:reduce) { .home-palette[open] { animation:none; }.palette-results > button { transition:none; } }
</style>
