<template>
  <div ref="root" class="site-search" :class="{'is-open':open}" data-nosnippet @focusout="focusOut">
    <button ref="trigger" class="search-trigger" type="button" aria-label="打开页面搜索" :aria-expanded="open" :aria-controls="panelId" @click="toggle"><AppIcon name="search"/></button>
    <div :id="panelId" class="search-panel">
      <form class="glow-search" role="search" aria-label="网站页面搜索" @submit.prevent="submit">
        <span class="search-aura" aria-hidden="true"/><span class="search-surface" aria-hidden="true"/>
        <AppIcon class="search-symbol" name="search"/>
        <input ref="input" v-model="query" type="search" role="combobox" aria-label="搜索网站页面" placeholder="搜索页面…" maxlength="80" autocomplete="off" autocapitalize="none" spellcheck="false" aria-autocomplete="list" :aria-expanded="open" :aria-controls="open?listId:undefined" :aria-activedescendant="open&&results.length?`${listId}-${active}`:undefined" @focus="inputFocus" @keydown="onKey" @compositionstart="composing=true" @compositionend="composing=false"/>
        <button v-if="query" class="search-clear" type="button" aria-label="清空页面搜索" @click="clear"><AppIcon name="close"/></button>
        <button class="search-submit" type="submit" aria-label="打开匹配页面"><AppIcon name="arrow"/></button>
      </form>
      <div v-if="open" class="search-results">
        <div class="search-caption"><span>页面搜索</span><button type="button" aria-label="关闭页面搜索" @click="close(true)"><AppIcon name="close"/></button></div>
        <ul :id="listId" role="listbox" aria-label="匹配的页面">
          <li v-for="(item,index) in results" :key="item.to" role="presentation"><router-link :id="`${listId}-${index}`" :to="item.to" role="option" :aria-selected="index===active" @pointermove="active=index" @click="close(false)"><span class="result-icon"><AppIcon :name="item.icon"/></span><span class="result-copy"><strong>{{ item.label }}</strong><small>{{ item.hint }}</small></span><AppIcon class="result-arrow" name="arrow"/></router-link></li>
        </ul>
        <p v-if="!results.length" class="search-empty" role="status">未找到页面，可尝试“作品”或“隐私”。</p>
        <p class="search-footnote">仅匹配网站页面<span>↑ ↓ 选择 · Enter 打开</span></p>
      </div>
    </div>
  </div>
</template>
<script setup>
import {computed,nextTick,onBeforeUnmount,onMounted,ref,useId,watch} from 'vue'
import {useRoute,useRouter} from 'vue-router'
import {useSiteStore} from '../stores/site'
import AppIcon from './AppIcon.vue'
const site=useSiteStore(),route=useRoute(),router=useRouter(),id=useId(),panelId=`site-search-${id}`,listId=`site-results-${id}`
const root=ref(null),input=ref(null),trigger=ref(null),query=ref(''),open=ref(false),active=ref(0),composing=ref(false)
let restoring=false
const pages=computed(()=>[
  {to:'/',label:'首页',hint:'返回网站首页',keys:'home index',icon:'home'},
  {to:'/projects',label:'作品',hint:'浏览个人创作与开发作品',keys:'projects portfolio 开发 项目',icon:'layers'},
  {to:'/code',label:'代码库',hint:'源码、分享下载与本地运行指南',keys:'code 代码 c语言 编程 源码 下载',icon:'file'},
  {to:'/practice/marx',label:'马原刷题',hint:'题库、错题复习和模拟考试',keys:'practice marx 马原 学习 课程 抽题 模拟',icon:'file'},
  {to:'/docs',label:'网站说明',hint:'浏览方式、账号使用与联系渠道',keys:'about docs 帮助 关于 邮箱 github 联系',icon:'file'},
  {to:'/privacy',label:'隐私说明',hint:'数据处理与隐私设置',keys:'privacy 数据 cookie 统计',icon:'shield'},
  {to:'/status',label:'运行状态',hint:'服务状态与维护信息',keys:'status 运行 维护',icon:'activity'},
  ...(site.public_interactions_enabled?[
    {to:'/demo',label:'交互展示',hint:'浏览器交互实验',keys:'demo lab 展示 实验',icon:'sparkles'},
    {to:'/lookup',label:'信息查询',hint:'查询已授权的信息记录',keys:'lookup 查询',icon:'search'},
  ]:[]),
])
const results=computed(()=>{const tokens=query.value.trim().toLocaleLowerCase().split(/\s+/).filter(Boolean);return pages.value.filter(item=>tokens.every(word=>(item.label+' '+item.hint+' '+item.keys).toLocaleLowerCase().includes(word)))})
watch(results,()=>{active.value=0})
watch(()=>route.fullPath,()=>{close(false);query.value=''})
async function toggle(){if(open.value){close(true);return}open.value=true;await nextTick();input.value?.focus({preventScroll:true})}
function inputFocus(){if(!restoring)open.value=true}
function close(restore=false){open.value=false;if(restore&&trigger.value&&getComputedStyle(trigger.value).display!=='none')trigger.value.focus({preventScroll:true});else if(restore){restoring=true;input.value?.focus({preventScroll:true});restoring=false}}
function clear(){query.value='';open.value=true;input.value?.focus({preventScroll:true})}
function submit(){if(composing.value)return;if(!open.value){open.value=true;input.value?.focus();return}const match=results.value[active.value];if(match){close(false);router.push(match.to)}}
async function onKey(event){
  if(event.isComposing||composing.value)return
  if(event.key==='Escape'){event.preventDefault();event.stopPropagation();close(true);return}
  if(event.key==='Enter'){event.preventDefault();submit();return}
  if(event.key!=='ArrowDown'&&event.key!=='ArrowUp')return
  event.preventDefault();open.value=true
  const count=results.value.length;if(count)active.value=(active.value+(event.key==='ArrowDown'?1:-1)+count)%count
  await nextTick();const option=document.getElementById(`${listId}-${active.value}`),list=document.getElementById(listId)
  if(option&&list){const item=option.getBoundingClientRect(),bounds=list.getBoundingClientRect();if(item.top<bounds.top)list.scrollTop-=bounds.top-item.top;else if(item.bottom>bounds.bottom)list.scrollTop+=item.bottom-bounds.bottom}
}
function outside(event){if(!root.value?.contains(event.target))close(false)}
function focusOut(event){if(!root.value?.contains(event.relatedTarget))close(false)}
onMounted(()=>document.addEventListener('pointerdown',outside))
onBeforeUnmount(()=>document.removeEventListener('pointerdown',outside))
</script>
<style scoped>
@property --site-search-angle{syntax:'<angle>';inherits:false;initial-value:0deg}
.site-search{position:relative;width:clamp(160px,18vw,226px);min-width:0;--search-accent:var(--nav-accent,var(--primary-color))}.search-trigger{display:none}.glow-search{position:relative;isolation:isolate;display:flex;align-items:center;gap:8px;min-height:40px;padding:3px 5px 3px 11px;border-radius:11px}.search-aura{position:absolute;inset:-2px;z-index:-2;pointer-events:none;border-radius:13px;background:conic-gradient(from var(--site-search-angle),#7aa2ff,#5eead4,#c084fc,#ffd479,#7aa2ff);opacity:0;filter:blur(7px);transition:opacity .3s ease}.search-surface{position:absolute;inset:0;z-index:-1;pointer-events:none;border:1px solid var(--border-color);border-radius:11px;background:var(--bg-secondary);transition:border-color .2s ease,background-color .2s ease}.glow-search:focus-within .search-aura{opacity:.65;animation:site-search-flow 6s linear infinite}.glow-search:focus-within .search-surface{background:var(--bg-card);border-color:color-mix(in srgb,var(--search-accent) 50%,var(--border-color))}.search-symbol{width:15px;height:15px;flex-shrink:0;color:var(--text-muted)}input{width:100%;min-width:0;border:0;outline:0;padding:4px 0;background:transparent;color:var(--text-primary);font:inherit;font-size:12px;line-height:1.5}input::-webkit-search-cancel-button{appearance:none}input::placeholder{color:var(--text-muted)}.search-submit,.search-clear{display:grid;place-items:center;flex-shrink:0;width:30px;height:30px;border:0;border-radius:7px;background:transparent;color:var(--text-muted);cursor:pointer}.search-submit{background:var(--bg-card);color:var(--text-primary)}.search-submit svg,.search-clear svg{width:14px;height:14px}.search-clear{width:22px}.search-results{position:absolute;top:calc(100% + 12px);right:0;width:340px;padding:8px;border:1px solid var(--border-color);border-radius:15px;background:var(--bg-card);color:var(--text-primary);box-shadow:var(--shadow-lg);z-index:50}.search-caption{display:flex;align-items:center;justify-content:space-between;padding:2px 4px 6px 9px;font-size:11px;color:var(--text-secondary)}.search-caption button{width:30px;height:30px;display:grid;place-items:center;border:0;border-radius:7px;background:transparent;color:var(--text-muted);cursor:pointer}.search-caption svg{width:13px;height:13px}ul{padding:0;margin:0;list-style:none;max-height:min(340px,50dvh);overflow:auto;overscroll-behavior:contain}li{margin:0}li a{display:flex;align-items:center;gap:11px;min-height:57px;padding:9px;border-radius:9px;color:inherit;text-decoration:none}li a:hover,li a[aria-selected=true]{background:var(--bg-secondary)}.result-icon{display:grid;place-items:center;width:31px;height:31px;border:1px solid var(--border-color);border-radius:8px;color:var(--search-accent);flex-shrink:0}.result-icon svg{width:15px;height:15px}.result-copy{min-width:0;flex:1}.result-copy strong{display:block;font-size:12px;font-weight:600}.result-copy small{display:block;font-size:10px;color:var(--text-secondary);margin-top:4px;line-height:1.6}.result-arrow{width:13px;height:13px;color:var(--text-muted)}.search-empty{font-size:12px;color:var(--text-secondary);line-height:1.8;text-align:center;padding:22px 10px}.search-footnote{display:flex;justify-content:space-between;gap:8px;border-top:1px solid var(--border-color);padding:10px 9px 3px;margin:6px 0 0;font-size:9px;color:var(--text-muted)}.site-search :is(button,a):focus-visible{outline:2px solid var(--search-accent);outline-offset:2px}.site-search input:focus-visible{outline:0}
@keyframes site-search-flow{to{--site-search-angle:360deg}}
@media(max-width:600px){.site-search{position:static;width:auto}.search-trigger{display:grid;place-items:center;width:40px;height:40px;border:0;border-radius:9px;background:transparent;color:var(--text-secondary);cursor:pointer}.search-trigger svg{width:18px;height:18px}.search-panel{display:none;position:absolute;top:calc(100% + 8px);left:0;right:0;padding:12px;border:1px solid var(--border-color);border-radius:15px;background:var(--bg-card);box-shadow:var(--shadow-lg);z-index:50}.is-open .search-panel{display:block}.glow-search{min-height:48px}.glow-search input{font-size:16px}.search-submit,.search-clear{min-width:40px;min-height:40px}.search-results{position:static;width:auto;box-shadow:none;border:0;padding:8px 0 0;border-radius:0}.search-caption button{min-width:40px;min-height:40px}ul{max-height:min(340px,calc(100dvh - 280px))}.search-footnote>span{display:none}}
@media(pointer:coarse){.search-trigger{min-width:44px;min-height:44px}.search-submit,.search-clear{min-width:40px;min-height:40px}.glow-search{min-height:44px}}
@media(prefers-reduced-motion:reduce){.search-aura,.search-surface{transition:none}.glow-search:focus-within .search-aura{animation:none;opacity:.4}}
</style>
