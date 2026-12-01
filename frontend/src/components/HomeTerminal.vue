<template>
  <section ref="terminalRoot" class="home-terminal" aria-label="互动终端" data-nosnippet>
    <header class="terminal-bar"><span class="terminal-dots" aria-hidden="true"><i></i><i></i><i></i></span><span>visitor@harness : ~</span><button class="terminal-menu-toggle" type="button" :aria-expanded="menuOpen" aria-controls="terminal-quick-menu" aria-label="切换终端菜单" @click="menuOpen=!menuOpen"><AppIcon name="menu" />菜单<AppIcon name="chevron" :class="{ expanded:menuOpen }" /></button></header>
    <div v-if="menuOpen" id="terminal-quick-menu" class="terminal-quick-menu" role="group" aria-label="终端快捷操作"><button v-for="item in menuItems" :key="item.command" type="button" :aria-pressed="item.command==='particles' ? particlesEnabled : undefined" @click="execute(item.command)"><AppIcon :name="item.icon" /><span>{{ item.command==='particles' ? (particlesEnabled ? '光点已开启' : '光点已暂停') : item.label }}</span><small v-if="item.command==='menu'">⌘ K</small></button></div>
    <div ref="output" class="terminal-output" tabindex="0" aria-label="终端输出">
      <div v-if="bootVisible" class="terminal-boot"><p class="terminal-sr-only">{{ bootText }}</p><pre aria-hidden="true">{{ typedText }}<span v-if="!finished" class="typing-cursor">▌</span></pre></div>
      <div class="terminal-history" aria-live="polite" aria-relevant="additions"><div v-for="entry in history" :key="entry.id" class="terminal-entry"><p class="terminal-echo"><span>❯</span> {{ entry.command }}</p><div v-for="(line,i) in entry.lines" :key="i" class="terminal-line" :class="{ 'terminal-error':line.error }"><router-link v-if="line.to" :to="line.to">{{ line.text }} <span aria-hidden="true">↗</span></router-link><span v-else>{{ line.text }}</span></div></div></div>
    </div>
    <div class="terminal-completions" role="group" aria-label="命令建议"><button v-for="item in completions" :key="item.command" type="button" @click="complete(item.command)"><code>{{ item.command }}</code><span>{{ item.label }}</span></button><kbd v-if="completions.length">Tab 补全</kbd></div>
    <form class="terminal-prompt" @submit.prevent="submit"><span aria-hidden="true">❯</span><label for="home-command" class="terminal-sr-only">终端命令</label><input id="home-command" ref="commandInput" v-model="command" placeholder="输入 help 查看命令" maxlength="120" autocomplete="off" autocapitalize="none" enterkeyhint="send" spellcheck="false" aria-describedby="terminal-hint terminal-completion-hint" @compositionstart="composing=true" @compositionend="composing=false" @keydown="onKeyDown" /><button type="submit" aria-label="执行命令">↵</button></form>
    <p id="terminal-completion-hint" class="terminal-sr-only">输入命令前几个字母后按 Tab 补全，上下方向键查看历史。</p>
    <footer id="terminal-hint" class="terminal-hint"><span>↑ ↓ 历史 · Tab 补全</span></footer>
  </section>
</template>
<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import { useSiteStore } from '../stores/site'
import { useThemeStore } from '../stores/theme'
import AppIcon from './AppIcon.vue'
import { HOME_COMMANDS } from '../utils/homeCommands'
import { githubProfile, publicEmail } from '../utils/contact'
const props=defineProps({particlesEnabled:{type:Boolean,default:true}})
const emit = defineEmits(['explore','particles','menu'])
const site = useSiteStore(), theme = useThemeStore()
const bootText = '> 欢迎使用终端。输入 help 查看命令。'
const count = ref(0), bootVisible = ref(true), command = ref(''), history = ref([]), commandInput = ref(null), output = ref(null), terminalRoot = ref(null)
const composing = ref(false)
const typedText = computed(() => bootText.slice(0,count.value)), finished = computed(() => count.value >= bootText.length)
const menuOpen=ref(true)
const menuItems=HOME_COMMANDS.filter(item=>['help','ls','about','theme','particles','menu'].includes(item.command))
const completions=computed(()=>{const value=command.value.trim().toLowerCase();return value ? [...HOME_COMMANDS,{command:'theme light',label:'浅色主题'},{command:'theme dark',label:'深色主题'},{command:'particles on',label:'开启光点'},{command:'particles off',label:'暂停光点'}].filter(item=>item.command.startsWith(value)&&item.command!==value).slice(0,3) : []})
const reduced = window.matchMedia('(prefers-reduced-motion: reduce)')
let frame = 0, started = 0, sequence = 0, previous = [], historyIndex = 0, draft = '', inView = false, observer
function stopTyping() { cancelAnimationFrame(frame); frame = 0 }
function finishTyping() { stopTyping(); count.value = bootText.length }
function tick(now) { frame = 0; count.value = Math.min(bootText.length,Math.floor((now-started)/15)); if(!finished.value) frame = requestAnimationFrame(tick) }
function startTyping() { if(frame || finished.value || document.hidden || !inView) return; started = performance.now()-count.value*15; frame = requestAnimationFrame(tick) }
function syncMotion() { if(reduced.matches) finishTyping() }
function visibility() { if(document.hidden) stopTyping(); else startTyping() }
function focus() { commandInput.value?.focus({preventScroll:true}) }
async function execute(value) {
  finishTyping()
  const raw = value.trim(), normalized = raw.toLowerCase().replace(/\s+/g,' ')
  if(raw) { previous.push(raw); previous = previous.slice(-30) }
  historyIndex = previous.length; draft = ''; command.value = ''
  if(normalized === 'clear') { history.value = []; bootVisible.value = false; focus(); return }
  let lines
  if(!normalized || normalized === 'enter') { lines = [{text:'已定位到首页内容。'}]; emit('explore') }
  else if(normalized === 'help') lines = [{text:'可用命令：'},...HOME_COMMANDS.map(item=>({text:item.command.padEnd(11,' ')+item.description})),{text:'Tab 补全 · ↑ ↓ 历史 · Ctrl / ⌘ K 快捷菜单'}]
  else if(normalized === 'ls') lines = [{text:'个人作品 /projects',to:'/projects'},{text:'展示与实验 /demo',to:'/demo'},{text:'网站说明 /docs',to:'/docs'},{text:'个人空间 /dashboard · 需要登录',to:'/dashboard'}]
  else if(normalized === 'about') lines = [{text:site.site_name+' / 个人自用网站'},{text:site.site_description}]
  else if(normalized === 'contact') lines = githubProfile(site.github_url) || publicEmail(site.contact_email) ? [{text:'GitHub 与邮件联系入口',to:'/docs#contact'}] : [{text:'站主尚未设置公开联系方式。'}]
  else if(['theme','theme light','theme dark'].includes(normalized)) { const next = normalized === 'theme light' ? 'light' : normalized === 'theme dark' ? 'dark' : theme.effectiveTheme === 'dark' ? 'light' : 'dark'; theme.setTheme(next); lines = [{text:next === 'dark' ? '已切换至深色。' : '已切换至浅色。'}] }
  else if(['particles','particles on','particles off'].includes(normalized)) { const next=normalized==='particles on' ? true : normalized==='particles off' ? false : !props.particlesEnabled; emit('particles',next); lines=[{text:next ? '光点已开启。减少动态效果时会显示静态光点。' : '光点已暂停。偏好会保存在当前浏览器。'}] }
  else if(normalized==='menu') { emit('menu'); lines=[{text:'快捷菜单已打开。可以搜索页面或操作。'}] }
  else lines = [{text:'没有这个命令。输入 help 查看可用命令。',error:true}]
  history.value = [...history.value,{id:++sequence,command:raw || 'enter',lines}].slice(-6)
  await nextTick()
  if(output.value) output.value.scrollTop = output.value.scrollHeight
}
function submit() { if(!composing.value) execute(command.value) }
function complete(value) { command.value=value;finishTyping();focus() }
function onKeyDown(event) {
  if(event.isComposing || composing.value || event.keyCode === 229) return
  if(event.key==='Tab'&&!event.shiftKey&&completions.value.length) { event.preventDefault();complete(completions.value[0].command);return }
  if((event.ctrlKey||event.metaKey)&&event.key.toLowerCase()==='l') {event.preventDefault();execute('clear');return}
  if(event.key==='Escape') {command.value='';return}
  if(!['ArrowUp','ArrowDown'].includes(event.key)) return
  event.preventDefault(); finishTyping()
  if(historyIndex === previous.length) draft = command.value
  historyIndex = Math.max(0,Math.min(previous.length,historyIndex+(event.key === 'ArrowUp' ? -1 : 1)))
  command.value = historyIndex === previous.length ? draft : previous[historyIndex]
}
onMounted(() => {
  if(reduced.matches) finishTyping()
  if('IntersectionObserver' in window) {
    observer = new IntersectionObserver(([entry]) => { inView = entry.isIntersecting; if(inView) startTyping(); else stopTyping() })
    observer.observe(terminalRoot.value)
  } else { inView = true; startTyping() }
  if(reduced.addEventListener) reduced.addEventListener('change',syncMotion)
  else reduced.addListener(syncMotion)
  document.addEventListener('visibilitychange',visibility)
})
onBeforeUnmount(() => {
  stopTyping(); observer?.disconnect()
  if(reduced.removeEventListener) reduced.removeEventListener('change',syncMotion)
  else reduced.removeListener(syncMotion)
  document.removeEventListener('visibilitychange',visibility)
})
defineExpose({ focus })
</script>
<style scoped>
.home-terminal { background:#101617; color:#acb9b7; border:1px solid #293331; border-radius:15px; box-shadow:0 24px 80px #0004,0 0 80px #00ffcc06; min-width:0; font-family:'Cascadia Code','SFMono-Regular',Consolas,monospace; text-align:left; }.terminal-bar { display:flex; gap:16px; align-items:center; height:48px; padding:0 18px; background:#161d1d; border-bottom:1px solid #26302e; border-radius:15px 15px 0 0; font-size:10px; color:#92a19e; }.terminal-dots { display:flex; gap:6px; flex-shrink:0; }.terminal-dots i { width:8px; height:8px; border-radius:50%; background:#ee6b60; }.terminal-dots i:nth-child(2) { background:#e8be50; }.terminal-dots i:nth-child(3) { background:#62c485; }.terminal-local { margin-left:auto; color:#687875; font-size:8px; }.terminal-output { height:230px; overflow:auto; padding:24px 23px 12px; scrollbar-width:thin; scrollbar-color:#3b514b transparent; outline-offset:-3px; }.terminal-boot { min-height:26px; }.terminal-boot pre { white-space:pre-wrap; overflow-wrap:anywhere; font:inherit; font-size:11px; line-height:2.15; color:#c5d5d0; margin:0; }.typing-cursor { color:#00ffcc; animation:cursor-blink 1s steps(2) infinite; }.terminal-entry { margin:12px 0; font-size:11px; line-height:1.9; }.terminal-echo { margin-bottom:5px; color:#e1eee9; overflow-wrap:anywhere; }.terminal-echo > span { color:#00ffcc; }.terminal-line { white-space:pre-wrap; overflow-wrap:anywhere; padding-left:15px; font-size:10px; color:#97aaa3; }.terminal-line a { color:#73dbc0; text-decoration:underline; text-underline-offset:3px; }.terminal-line.terminal-error { color:#eeb5a2; }.terminal-prompt { display:flex; align-items:center; gap:12px; padding:11px 23px 21px; color:#00ffcc; }.terminal-prompt input { border:0; outline:none; background:none; color:#dcf0e7; font:inherit; font-size:11px; flex:1; width:100%; min-width:0; padding:5px 0; border-bottom:1px solid transparent; border-radius:0; }.terminal-prompt input::placeholder { color:#768a82; font-size:10px; }.terminal-prompt input:focus { border-color:#00ffcc60; }.terminal-prompt button { border:1px solid #30463c; background:#17271f; color:#8bb6a7; width:27px; height:25px; border-radius:5px; cursor:pointer; }.terminal-hint { display:flex; justify-content:space-between; align-items:center; gap:8px; border-top:1px solid #26302e; padding:12px 19px; color:#6e857a; font-size:9px; }.terminal-hint > span { display:flex; align-items:center; gap:7px; }.terminal-hint i { width:4px; height:4px; border-radius:50%; background:#00e8b9; }.terminal-hint button { border:0; background:none; color:#86b9a6; font:inherit; font-size:10px; cursor:pointer; }.terminal-sr-only { position:absolute; width:1px; height:1px; margin:-1px; padding:0; border:0; clip:rect(0,0,0,0); white-space:nowrap; overflow:hidden; }button:focus-visible { outline:2px solid #00ffcc; outline-offset:4px; }@keyframes cursor-blink { to { opacity:0; } }@media(max-width:600px) { .terminal-local { display:none; }.terminal-bar { font-size:9px; }.terminal-output { height:205px; padding:22px 18px 10px; }.terminal-boot pre { font-size:10px; }.terminal-prompt { padding:12px 18px 18px; gap:9px; }.terminal-hint { font-size:8px; padding:11px 16px; }.terminal-prompt input::placeholder { font-size:9px; } }@media(prefers-reduced-motion:reduce) { .typing-cursor { animation:none; } }
</style>
<style scoped>
.terminal-menu-toggle { display:flex; align-items:center; gap:6px; margin-left:auto; border:1px solid #34443e; border-radius:5px; padding:5px 7px; background:#192420; color:#a1b9ae; font:inherit; font-size:9px; cursor:pointer; }.terminal-menu-toggle svg { width:11px; height:11px; }.terminal-menu-toggle svg:last-child { width:9px; height:9px; transform:rotate(90deg); }.terminal-menu-toggle svg.expanded { transform:rotate(-90deg); }.terminal-quick-menu { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:6px; padding:12px 16px; border-bottom:1px solid #26302e; background:#111a17; }.terminal-quick-menu button { display:flex; align-items:center; gap:7px; padding:8px 9px; border:1px solid #293c32; border-radius:6px; background:#14201b; color:#a7beb3; font:inherit; font-size:9px; cursor:pointer; min-width:0; }.terminal-quick-menu button:hover { background:#1b3026; color:#bff8df; border-color:#3f6c54; }.terminal-quick-menu svg { width:12px; height:12px; flex-shrink:0; color:#77ab93; }.terminal-quick-menu small { font-size:7px; margin-left:auto; color:#729880; }.terminal-quick-menu button[aria-pressed=true] svg { color:#00efbe; }.terminal-output { height:150px; }.terminal-completions { display:flex; align-items:center; gap:6px; flex-wrap:wrap; padding:10px 18px; border-top:1px solid #26382f; }.terminal-completions button { display:flex; align-items:center; gap:5px; padding:4px 7px; border:1px solid #324b3b; border-radius:5px; background:#15261c; color:#9fc6af; cursor:pointer; }.terminal-completions code { font-size:10px; color:#8ef4c8; }.terminal-completions button > span { font-size:8px; color:#8ba797; }.terminal-completions kbd { margin-left:auto; font:inherit; font-size:8px; color:#819c8c; }.terminal-hint .hint-divider { background:none; width:auto; height:auto; font-style:normal; color:#658270; }
@media(max-width:600px) { .terminal-quick-menu { padding:10px 12px; gap:5px; }.terminal-quick-menu button { font-size:8px; padding:8px 7px; gap:5px; min-height:32px; }.terminal-quick-menu small { display:none; }.terminal-output { height:140px; }.terminal-completions { padding:8px 12px; }.terminal-completions button > span { display:none; } }
.terminal-output { overscroll-behavior:contain; }
.terminal-completions { height:48px; flex-wrap:nowrap; overflow-x:auto; scrollbar-width:thin; }
.terminal-completions > button,.terminal-completions > kbd { flex-shrink:0; }
.terminal-completion-placeholder { color:#768f81; font-size:9px; white-space:nowrap; }
.terminal-completions button,.terminal-quick-menu button,.terminal-menu-toggle,.terminal-prompt button,.terminal-hint button { touch-action:manipulation; }
.terminal-prompt button { width:36px; height:32px; flex-shrink:0; transition:background .15s ease,border-color .15s ease; }
.terminal-prompt button:hover { background:#203a2e; border-color:#4a7963; }
@media(max-width:600px) { .terminal-prompt input { font-size:16px; min-height:44px; }.terminal-prompt button { width:44px; height:44px; }.terminal-menu-toggle { min-height:36px; }.terminal-quick-menu button { min-height:44px; }.terminal-hint button { min-height:32px; }.terminal-completions { height:44px; }.terminal-completions kbd { display:none; } }
@media(prefers-reduced-motion:reduce) { .terminal-prompt button { transition:none; } }
</style>
