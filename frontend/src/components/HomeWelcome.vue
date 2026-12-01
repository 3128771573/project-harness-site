<template>
  <Transition name="welcome-card"><aside v-if="open" ref="card" class="home-welcome" :class="{paused}" aria-label="访客问候" @pointerenter="pointerIn" @pointerleave="setPause('pointer',false)" @focusin="setPause('focus',true)" @focusout="focusOut">
    <span class="welcome-wave" aria-hidden="true">👋</span><div class="welcome-copy"><p class="welcome-hello">你好，来自<span class="welcome-location">{{ location?.welcomePlace || location?.place || '远方' }}</span>的朋友</p><div class="welcome-sub"><span>欢迎来到 {{ site.site_name }} 的个人网站</span><router-link class="welcome-privacy" to="/privacy#visitor-welcome" title="地区基于网络出口 IP 估算，代理与运营商可能导致偏差">IP 估算</router-link></div></div>
    <button class="welcome-close" type="button" aria-label="关闭问候" @click="close"><AppIcon name="close"/></button>
    <span class="welcome-progress" :style="{animationPlayState:paused?'paused':'running'}" aria-hidden="true"/>
  </aside></Transition>
</template>
<script>
let seenInPage=false
</script>
<script setup>
import {computed,nextTick,onBeforeUnmount,onMounted,ref} from 'vue'
import AppIcon from './AppIcon.vue'
import {useSiteStore} from '../stores/site'
defineProps({location:{type:Object,default:null}})
const site=useSiteStore(),open=ref(false),card=ref(null),reasons=ref(new Set())
const paused=computed(()=>reasons.value.size>0),key='harness-visitor-welcomed'
let timer,delay,remaining=13000,started=0,resize,disposed=false,originFocus,previousOffset=''
function setPause(reason,value){const next=new Set(reasons.value);value?next.add(reason):next.delete(reason);reasons.value=next;if(paused.value){if(timer){remaining=Math.max(0,remaining-(performance.now()-started));clearTimeout(timer);timer=null}}else countdown()}
function countdown(){if(!open.value||paused.value||timer||disposed)return;started=performance.now();timer=setTimeout(close,remaining)}
function pointerIn(event){if(event.pointerType==='mouse')setPause('pointer',true)}
function focusOut(event){if(!card.value?.contains(event.relatedTarget))setPause('focus',false)}
function visible(){setPause('hidden',document.hidden)}
function onKey(event){if(event.key==='Escape'&&open.value){event.preventDefault();close()}}
function resetOffset(){document.documentElement.style.setProperty('--home-welcome-offset',previousOffset)}
function close(){if(!open.value)return;const owned=card.value?.contains(document.activeElement);open.value=false;clearTimeout(timer);timer=null;resize?.disconnect();resetOffset();if(owned&&originFocus?.isConnected)originFocus.focus({preventScroll:true})}
async function show(){
  if(disposed||open.value)return
  clearTimeout(delay);seenInPage=true;try{sessionStorage.setItem(key,'1')}catch{}
  originFocus=document.activeElement;remaining=13000;reasons.value=new Set(document.hidden?['hidden']:[]);open.value=true
  await nextTick();if(disposed||!open.value)return
  const offset=()=>{if(card.value)document.documentElement.style.setProperty('--home-welcome-offset',(card.value.getBoundingClientRect().height+36)+'px')}
  offset();if('ResizeObserver' in window){resize=new ResizeObserver(offset);resize.observe(card.value)}
  countdown()
}
onMounted(()=>{previousOffset=document.documentElement.style.getPropertyValue('--home-welcome-offset');let seen=seenInPage;try{seen=seen||sessionStorage.getItem(key)==='1'}catch{};if(!seen)delay=setTimeout(show,700);document.addEventListener('visibilitychange',visible);document.addEventListener('keydown',onKey)})
onBeforeUnmount(()=>{disposed=true;clearTimeout(delay);clearTimeout(timer);resize?.disconnect();resetOffset();document.removeEventListener('visibilitychange',visible);document.removeEventListener('keydown',onKey)})
defineExpose({show})
</script>
<style scoped>
.home-welcome{position:fixed;right:20px;bottom:calc(20px + env(safe-area-inset-bottom));z-index:90;width:min(540px,calc(100vw - 32px));display:flex;align-items:flex-start;gap:14px;padding:20px 48px 21px 20px;border:1px solid var(--lab-border);border-radius:16px;background:var(--lab-card-raised);color:var(--lab-text);box-shadow:0 16px 48px -25px #0005;overflow:hidden;text-align:left}.welcome-wave{font-size:29px;line-height:1.4;flex-shrink:0}.welcome-copy{min-width:0}.welcome-hello{margin:0;font-size:15px;font-weight:650;line-height:1.7;overflow-wrap:anywhere}.welcome-location{font-weight:750}.welcome-sub{display:flex;flex-wrap:wrap;align-items:center;gap:5px 12px;margin-top:5px;font-size:12px;line-height:1.7;color:var(--lab-muted)}.welcome-sub>span{font-style:italic}.welcome-privacy{color:var(--lab-muted);font-size:10px;text-decoration:none;border-bottom:1px dotted var(--lab-muted)}.welcome-close{position:absolute;right:4px;top:4px;width:40px;height:40px;display:grid;place-items:center;border:0;border-radius:9px;background:transparent;color:var(--lab-muted);cursor:pointer}.welcome-close svg{width:15px;height:15px}.welcome-close:hover{background:var(--lab-bg);color:var(--lab-text)}.welcome-close:focus-visible,.welcome-privacy:focus-visible{outline:2px solid var(--lab-accent);outline-offset:2px}.welcome-progress{position:absolute;left:0;bottom:0;height:2px;width:100%;transform-origin:left;background:color-mix(in srgb,var(--lab-accent) 55%,transparent);animation:welcome-life 13s linear forwards}.paused .welcome-progress{opacity:.4}
@keyframes welcome-life{to{transform:scaleX(0)}}.welcome-card-enter-active,.welcome-card-leave-active{transition:opacity .25s ease,transform .3s ease}.welcome-card-enter-from,.welcome-card-leave-to{opacity:0;transform:translateY(10px)}
@media(max-width:520px){.home-welcome{right:12px;bottom:calc(12px + env(safe-area-inset-bottom));width:calc(100vw - 24px);gap:10px;padding:18px 43px 18px 16px;border-radius:14px}.welcome-hello{font-size:13px}.welcome-wave{font-size:25px}.welcome-close{width:44px;height:44px;top:0;right:0}.welcome-sub{font-size:11px;gap:3px 10px}}
@media(prefers-reduced-motion:reduce){.welcome-card-enter-active,.welcome-card-leave-active{transition:none}.welcome-card-enter-from,.welcome-card-leave-to{transform:none}.welcome-progress{display:none;animation:none}}
</style>
