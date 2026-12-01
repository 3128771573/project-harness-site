<template>
  <div class="landing-page" :class="{ 'is-light': theme.effectiveTheme === 'light', 'static-home': !site.public_interactions_enabled }">
    <div v-if="site.home_background && !backgroundFailed" class="home-background" aria-hidden="true"><img :src="site.home_background" alt="" decoding="async" @error="backgroundFailed=true"/></div>
    <main id="main-content">
      <HomeAnnouncements />

      <section ref="hero" class="landing-hero" aria-labelledby="landing-title">
        <div class="hero-grid" aria-hidden="true"></div><div class="hero-spotlight" aria-hidden="true"></div>
        <HomeParticles v-if="site.public_interactions_enabled" :enabled="particlesEnabled" :dark="theme.effectiveTheme==='dark'" :paused="paletteOpen" />
        <div class="hero-content" :class="{'no-terminal': !site.public_interactions_enabled}"><div class="hero-copy"><span class="lab-kicker"><i></i> {{ site.site_name }}</span><h1 id="landing-title" class="story-title"><span>把<span class="story-accent">好奇</span>，</span><span>写进日常<span class="story-mark" aria-hidden="true">_</span></span></h1><HomeTypedLine /><a class="home-update" href="#recent-projects">最近更新 <b aria-hidden="true">↓</b></a><div class="hero-actions"><div v-if="site.public_interactions_enabled" class="home-quick-tools"><button class="nav-palette-shortcut" aria-label="打开快捷菜单" title="Ctrl / Cmd K" @click="paletteOpen=true"><AppIcon name="search"/><span>快捷菜单</span></button><button class="console-shortcut" aria-label="前往互动终端" @click="focusTerminal"><AppIcon name="terminal"/></button></div><button class="lab-button primary" @click="explore">浏览内容<AppIcon name="arrow" /></button><router-link v-if="site.public_interactions_enabled" class="hero-secondary" to="/demo">交互展示<AppIcon name="arrow" /></router-link></div></div>
          <div v-if="site.public_interactions_enabled" ref="terminalAnchor" class="hero-terminal"><div class="terminal-caption"><span>终端导航</span></div><HomeTerminal ref="terminal" :particles-enabled="particlesEnabled" @explore="explore" @particles="setParticles" @menu="paletteOpen=true" /></div></div>
        <div class="hero-bottom" data-nosnippet><span>{{ site.site_name }} / 个人自用</span><button @click="explore">浏览内容<span aria-hidden="true">↓</span></button><div class="hero-ambient"><button v-if="site.public_interactions_enabled" class="particle-control" :aria-pressed="particlesEnabled" aria-label="切换粒子光点" @click="setParticles(!particlesEnabled)"><AppIcon name="sparkles" />光点{{ particlesEnabled ? '已开启' : '已关闭' }}</button><button class="welcome-preview" type="button" @click="welcome?.show()"><AppIcon name="user"/>访客问候</button><span class="hero-domain">{{ siteHost }}</span></div></div>
      </section>
      <HomeLatestProjects />
      <section class="home-practice" aria-label="学习工具">
        <RouterLink to="/practice/marx"><strong>马原刷题</strong><span>章节练习、错题复习和模拟考试 <b aria-hidden="true">↗</b></span></RouterLink>
      </section>
      <section class="foc-feature" aria-labelledby="foc-feature-title">
        <a class="foc-feature-card" href="/foc/">
          <div class="foc-feature-copy"><div class="foc-feature-meta"><span>电机控制 · 交互学习</span></div><h2 id="foc-feature-title">让电机控制，<br>看得见、调得动。</h2><p>从第一次闭环，到 Clarke / Park、SVPWM 与 STM32。<br>拖动参数、观察波形，边做边理解 FOC。</p><div class="foc-feature-bottom"><strong>打开 FOC Lab <span aria-hidden="true">↗</span></strong><small>9 个学习模块 · 18 道练习 · 无需硬件</small></div></div>
          <div class="foc-feature-art" aria-hidden="true"><svg viewBox="0 0 300 220" fill="none"><defs><pattern id="foc-grid" width="20" height="20" patternUnits="userSpaceOnUse"><path d="M20 0H0V20" stroke="currentColor" stroke-opacity=".09"/></pattern></defs><rect width="300" height="220" fill="url(#foc-grid)"/><circle cx="150" cy="110" r="76" stroke="currentColor" stroke-opacity=".18"/><circle cx="150" cy="110" r="48" stroke="currentColor" stroke-opacity=".4" stroke-dasharray="4 6"/><path d="M48 110H250M150 20V200" stroke="currentColor" stroke-opacity=".23"/><path d="M150 110L206 55M196 57L206 55L204 65" stroke="currentColor" stroke-width="3" stroke-linecap="round"/><path d="M150 110L93 77M97 87L93 77L104 78" stroke="currentColor" stroke-width="2" opacity=".5"/><circle cx="150" cy="110" r="7" fill="currentColor"/><path d="M28 178C58 135 79 135 108 178S158 221 187 178S237 135 272 178" stroke="currentColor" stroke-width="2" opacity=".65"/><text x="216" y="55" fill="currentColor" stroke="none" font-size="14">q</text><text x="75" y="72" fill="currentColor" stroke="none" font-size="14">d</text></svg><span>αβ → dq → PWM</span></div>
        </a>
      </section>
      <section v-if="site.public_interactions_enabled" class="home-lookup-section" aria-label="信息查询"><router-link to="/lookup" class="home-lookup-card"><div class="home-lookup-visual" aria-hidden="true"><div class="home-lookup-document"><span>H</span></div><div class="home-lookup-mini-status"><i/>查看更新记录</div></div><div class="home-lookup-copy"><span>查询工具</span><h2>信息查询</h2><p>按编号查看已授权的信息与更新记录。</p><strong>打开查询 <b>↗</b></strong><small>编号 · 核对信息 · 图形验证码</small></div></router-link></section>


      <section id="explore" ref="exploration" class="landing-explore" aria-labelledby="explore-heading"><header class="explore-heading"><h2 id="explore-heading" tabindex="-1">内容导航</h2></header>
        <div class="bento-grid">
          <router-link to="/docs" class="bento-card about-card"><div class="card-top"><span>01</span><span class="card-corner"><AppIcon name="arrow" /></span></div><div v-if="site.public_interactions_enabled" class="about-mark" aria-hidden="true"><span class="mark-orbit orbit-one"></span><span class="mark-orbit orbit-two"></span><span class="mark-core">H<span>_</span></span><i class="mark-satellite"></i></div><div class="about-copy"><h2>网站说明</h2><p>浏览方式、账号使用、隐私设置与联系渠道。</p><span class="card-link">查看说明<AppIcon name="arrow" /></span></div></router-link>
          <router-link v-if="site.public_interactions_enabled" to="/demo" class="bento-card lab-card"><div class="card-top"><span>02</span><span class="card-corner"><AppIcon name="arrow" /></span></div><div class="lab-card-content"><div><h2>交互展示</h2><p>引力模拟、绘画、旋律与时钟。<br />无需登录即可使用。</p><span class="card-link">打开实验室<AppIcon name="arrow" /></span></div><div class="interface-study" aria-hidden="true"><div class="study-orbit"></div><div class="study-window back"><span></span><i></i><i></i><i></i></div><div class="study-window front"><div class="study-bar"><i></i><i></i><i></i></div><div class="study-chart"><span></span><span></span><span></span><span></span><span></span></div><div class="study-caption"><span>INTERACTIVE</span><b>↗</b></div></div><span class="study-chip"><AppIcon name="activity" />浏览器交互</span></div></div></router-link>
          <section class="bento-card stack-card" aria-label="网站技术栈"><div class="card-top"><span>03</span><AppIcon name="layers" /></div><h2>开发与运行</h2><p>网站使用的主要框架与服务。</p><div class="stack-list"><span v-for="item in stack" :key="item.name"><b :class="item.class">{{ item.mark }}</b>{{ item.name }}</span></div></section>
          <router-link to="/dashboard" class="bento-card private-card"><div class="card-top"><span>04</span><span class="card-corner"><AppIcon name="arrow" /></span></div><span class="private-icon"><AppIcon name="lock" /></span><h2>个人空间</h2><p>管理个人资料、密码<br />与登录设备。</p><span class="private-link">{{ signedIn ? '进入个人空间' : '账号登录' }}<AppIcon name="arrow" /></span><small>账号由管理员分配</small></router-link>
        </div>
        <a class="test-site-entry" href="https://test.platformharness.ltd/" target="_blank" rel="noopener noreferrer" aria-label="打开测试子站（新标签页）">
          <span class="test-site-art" aria-hidden="true"><svg viewBox="0 0 80 80" fill="none"><circle cx="33" cy="40" r="23"/><circle cx="56" cy="40" r="11"/><path d="M10 40h23l23-11 11 11M33 17v23"/><circle class="test-site-tip" cx="67" cy="40" r="3"/></svg></span>
          <div class="test-site-copy"><h2>测试子站</h2><p>傅里叶画图、视觉实验与浏览器小工具。</p><small>test.platformharness.ltd</small></div>
          <span class="test-site-action">打开子站 <span aria-hidden="true">↗</span></span>
        </a>
        <ContactLinks lab />
        <div class="home-weather-section"><DeferredHomeWeather :location="visitorPlace" :location-loading="locatingVisitor" @retry-location="loadVisitorLocation(true)" /></div>
        
      </section>
    </main>
    <div data-nosnippet><HomeWelcome ref="welcome" :location="visitorPlace" /></div>
    <HomeCommandPalette v-if="site.public_interactions_enabled && paletteOpen" :particles-enabled="particlesEnabled" :is-admin="isAdmin" @close="paletteOpen=false" @action="runPaletteAction" />
  </div>
</template>
<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import ContactLinks from '../components/ContactLinks.vue'
import HomeWelcome from '../components/HomeWelcome.vue'
import DeferredHomeWeather from '../components/DeferredHomeWeather.vue'
import {visitorLocation} from '../utils/visitorWeather'
import HomeTypedLine from '../components/HomeTypedLine.vue'
import HomeTerminal from '../components/HomeTerminal.vue'
import HomeLatestProjects from '../components/HomeLatestProjects.vue'
import HomeAnnouncements from '../components/HomeAnnouncements.vue'
import HomeParticles from '../components/HomeParticles.vue'
import HomeCommandPalette from '../components/HomeCommandPalette.vue'
import AppIcon from '../components/AppIcon.vue'
import { useSiteStore } from '../stores/site'
import { useThemeStore } from '../stores/theme'
const site = useSiteStore(), theme = useThemeStore()
const backgroundFailed=ref(false)
watch(()=>site.home_background,()=>backgroundFailed.value=false)
const visitorPlace=ref(null),locatingVisitor=ref(false)
let visitorController
async function loadVisitorLocation(force=false){
  visitorController?.abort();const current=visitorController=new AbortController();locatingVisitor.value=true
  try{const value=await visitorLocation(current.signal,force);if(!current.signal.aborted)visitorPlace.value=value}catch{/* Keep the greeting usable without external location. */}
  finally{if(visitorController===current)locatingVisitor.value=false}
}
onMounted(()=>loadVisitorLocation())
onBeforeUnmount(()=>visitorController?.abort())
const router=useRouter(),paletteOpen=ref(false),particlesEnabled=ref(true)
let signedIn = false,isAdmin=false
try { signedIn = Boolean(localStorage.getItem('harness_access')); isAdmin=signedIn&&['admin','super_admin'].includes(JSON.parse(localStorage.getItem('harness_user')||'null')?.role) } catch { /* Read-only visitor. */ }
try { particlesEnabled.value=localStorage.getItem('harness-particles')!=='off' } catch { /* Keep default effect. */ }
// Give new visitors the requested dark homepage; keep any saved appearance choice.
try { if(!localStorage.getItem('harness-theme')) theme.setTheme('dark') } catch { /* Browser preferences unavailable. */ }
const welcome = ref(null)
const hero = ref(null), terminal = ref(null), terminalAnchor = ref(null), exploration = ref(null)
// 光效入口关闭，避免在公开功能停用时处理指针。
const stack = [{name:'Vue 3',mark:'V',class:'vue'},{name:'FastAPI',mark:'ϟ',class:'api'},{name:'PostgreSQL',mark:'P',class:'postgres'},{name:'Docker',mark:'D',class:'docker'},{name:'Nginx',mark:'N',class:'nginx'}]
const siteHost = computed(() => (typeof window === 'undefined' ? '' : window.location.host.replace(/^www\./, '')))
function scrollTo(element) { element?.scrollIntoView({behavior:window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth',block:'start'}) }
function explore() { scrollTo(exploration.value); document.getElementById('explore-heading')?.focus({preventScroll:true}) }
function focusTerminal() { scrollTo(terminalAnchor.value); terminal.value?.focus() }
function setParticles(value) { particlesEnabled.value=value;try{localStorage.setItem('harness-particles',value?'on':'off')}catch{ /* Current page still reflects the choice. */ } }
function shortcut(event) { if(site.public_interactions_enabled && (event.ctrlKey||event.metaKey)&&event.key.toLowerCase()==='k'&&!event.repeat&&!event.isComposing) {event.preventDefault();paletteOpen.value=!paletteOpen.value} }
async function runPaletteAction(item) { paletteOpen.value=false;await nextTick();if(item.to) {router.push(item.to);return}if(item.id==='terminal') focusTerminal();else if(item.id==='theme') theme.setTheme(theme.effectiveTheme==='dark'?'light':'dark');else if(item.id==='particles') setParticles(!particlesEnabled.value);else if(item.id==='explore') explore() }
onMounted(()=>document.addEventListener('keydown',shortcut))
onBeforeUnmount(()=>document.removeEventListener('keydown',shortcut))
</script>
<style scoped src="../assets/landing.css"></style>

<style scoped>
.hero-content.no-terminal { grid-template-columns:1fr; }
.static-home .hero-copy { animation:none; }
.static-home .bento-grid { grid-template-columns:repeat(3,minmax(0,1fr)); }
.static-home .bento-card { grid-column:auto; grid-row:auto; min-height:0; }
.static-home .about-copy { margin-top:24px; }
@media(max-width:760px) { .static-home .bento-grid { grid-template-columns:1fr; } }
.home-lookup-section{max-width:1200px;margin:0 auto;padding:10px 28px 65px}.home-lookup-card{display:grid;grid-template-columns:280px minmax(0,1fr);gap:42px;max-width:880px;margin:auto;padding:34px;border:1px solid var(--lab-border);border-radius:20px;background:var(--lab-card);color:var(--lab-text);transition:transform .2s,border-color .2s;overflow:hidden}.home-lookup-card:hover{transform:translateY(-3px);border-color:var(--lab-accent)}.home-lookup-visual{display:flex;flex-direction:column;justify-content:center;align-items:center;gap:25px;border:1px solid var(--lab-border);border-radius:14px;background:color-mix(in srgb,var(--lab-accent) 6%,var(--lab-bg));padding:26px}.home-lookup-document{position:relative;width:100px;height:86px;display:grid;place-items:center;background:color-mix(in srgb,var(--lab-accent) 18%,var(--lab-card));border:1px solid color-mix(in srgb,var(--lab-accent) 50%,var(--lab-border));border-radius:9px;transform:rotate(-7deg);transition:transform .25s}.home-lookup-document:before{content:'';position:absolute;top:0;bottom:0;left:43%;width:14%;background:color-mix(in srgb,var(--lab-accent) 20%,transparent);border-left:1px solid var(--lab-border);border-right:1px solid var(--lab-border)}.home-lookup-document span{position:relative;font-size:22px;font-weight:650;color:var(--lab-accent);padding:8px 13px;border:1px solid var(--lab-border);border-radius:7px;background:var(--lab-card)}.home-lookup-card:hover .home-lookup-document{transform:rotate(0) translateY(-3px)}.home-lookup-mini-status{display:flex;align-items:center;gap:7px;font-size:10px;color:var(--lab-muted);background:var(--lab-card);border:1px solid var(--lab-border);padding:8px 12px;border-radius:20px}.home-lookup-mini-status i{width:5px;height:5px;background:var(--lab-accent);border-radius:50%}.home-lookup-copy>span{font:9px var(--font-mono);letter-spacing:.15em;color:var(--lab-accent)}.home-lookup-copy h2{font-size:28px;line-height:1.5;font-weight:550;margin:15px 0}.home-lookup-copy p{font-size:12px;color:var(--lab-muted);line-height:1.9;margin:0 0 23px}.home-lookup-copy strong{display:flex;align-items:center;gap:35px;color:var(--lab-accent);font-size:13px;font-weight:550}.home-lookup-copy strong b{font-size:19px;font-weight:400}.home-lookup-copy small{display:block;font-size:10px;color:var(--lab-muted);margin-top:14px;line-height:1.9}.home-lookup-card:focus-visible{outline:2px solid var(--lab-accent);outline-offset:5px}
@media(max-width:650px){.home-lookup-section{padding:12px 20px 45px}.home-lookup-card{grid-template-columns:85px minmax(0,1fr);gap:20px;padding:23px 20px}.home-lookup-visual{padding:15px 9px;border:0;background:transparent}.home-lookup-document{width:70px;height:64px;flex-shrink:0}.home-lookup-document span{font-size:17px;padding:5px 9px}.home-lookup-mini-status{display:none}.home-lookup-copy h2{font-size:21px;margin:10px 0}.home-lookup-copy h2 br{display:none}.home-lookup-copy p{font-size:11px;margin-bottom:15px}.home-lookup-copy small{font-size:9px}.home-lookup-copy>span{font-size:8px}.home-lookup-copy strong{font-size:12px;gap:20px}}
@media(max-width:360px){.home-lookup-card{grid-template-columns:60px minmax(0,1fr);gap:15px;padding:22px 17px}.home-lookup-document{width:54px;height:51px}.home-lookup-copy h2{font-size:19px}.home-lookup-copy small{font-size:9px}}
@media(prefers-reduced-motion:reduce){.home-lookup-card,.home-lookup-document{transition:none}.home-lookup-card:hover,.home-lookup-card:hover .home-lookup-document{transform:none}}

.home-lookup-card{transition:transform .28s var(--ease-out),border-color .18s ease}
.landing-explore{padding-top:48px;padding-bottom:52px}.explore-heading h2{margin-top:0}.home-lookup-section{padding-bottom:30px}.card-top,.private-card .card-top,.private-card .card-top>span:first-child{font-size:10px}.bento-card p{font-size:12px;line-height:1.9}.bento-card h2{letter-spacing:-.02em}.home-lookup-copy>span{font:11px var(--font-sans);letter-spacing:0}.home-lookup-copy h2{line-height:1.35;letter-spacing:-.02em}.home-lookup-copy small{font-size:11px}.terminal-caption{font-size:10px;letter-spacing:.03em}
@media(min-width:851px){.hero-content{padding-top:64px;padding-bottom:56px}.lab-card{min-height:250px}.about-card{min-height:465px}.about-mark{min-height:160px}}
@media(max-width:600px){.landing-explore{padding-top:35px;padding-bottom:36px}.bento-card p{font-size:12px}.home-lookup-copy small{font-size:10px;line-height:1.8}.home-lookup-copy>span{font-size:10px}.about-card{min-height:350px}.about-mark{min-height:135px;margin:12px 0 17px}.mark-orbit{width:125px;height:125px}.mark-satellite{left:calc(50% + 64px)}.about-copy p{max-width:none}.lab-card p br{display:none}.hero-bottom>button{font-size:10px;letter-spacing:0}.hero-bottom .particle-control{font-size:10px}.terminal-caption{font-size:9px}}
@media(max-width:600px){.lab-card-content{grid-template-columns:minmax(0,1fr) 120px;gap:12px}.interface-study{min-width:0;margin:0;transform:scale(.68);transform-origin:center right}}
@media(max-width:360px){.lab-card-content{grid-template-columns:1fr}.interface-study{display:none}}
.home-lookup-document{transition:transform .4s var(--ease-out)}
.home-lookup-copy strong b{transition:transform .25s var(--ease-out)}
@media(hover:hover) and (pointer:fine){.home-lookup-card:hover .home-lookup-copy strong b{transform:translate(3px,-2px)}.home-lookup-card:active{transform:translateY(0);transition-duration:.1s}}
@media(hover:none){.home-lookup-card:hover,.home-lookup-card:hover .home-lookup-document{transform:none}}
@media(prefers-reduced-motion:reduce){.home-lookup-card,.home-lookup-document,.home-lookup-copy strong b{transition:none}.home-lookup-copy strong b{transform:none!important}}

.home-lookup-document:before{top:25%;bottom:auto;left:12%;width:28%;height:3px;border:0;background:var(--lab-accent);box-shadow:0 11px 0 color-mix(in srgb,var(--lab-accent) 55%,transparent),0 22px 0 color-mix(in srgb,var(--lab-accent) 35%,transparent)}
.home-lookup-document span{position:absolute;right:12%;top:50%;transform:translateY(-50%);padding:0;border:0;background:transparent;font-size:22px}
</style>

<style scoped>
.hero-content.no-terminal{max-width:1320px;min-height:540px;padding:105px 28px 90px;text-align:center}
.no-terminal .hero-copy{min-width:0}.no-terminal .lab-kicker,.no-terminal .hero-actions{justify-content:center}
.hero-copy .story-title{margin:25px 0 0;font-size:clamp(42px,6.8vw,94px);font-weight:750;line-height:1.35;letter-spacing:-.045em;text-wrap:balance}
.hero-copy .story-title>span{color:var(--lab-text);display:inline-block}.story-accent{color:var(--lab-accent)}.story-mark{color:var(--lab-accent);font-family:var(--font-mono);font-size:.8em;margin-left:.08em;letter-spacing:0}
.hero-copy .hero-actions{margin-top:8px}.hero-content:not(.no-terminal) .story-title{font-size:clamp(40px,4.5vw,64px)}
@media(max-width:600px){.hero-content.no-terminal{min-height:470px;padding:70px 20px 58px}.hero-copy .story-title{font-size:clamp(40px,10.8vw,62px);line-height:1.5;margin-top:20px}.hero-copy .story-title>span{display:block}.no-terminal .lab-kicker{font-size:11px;letter-spacing:.1em}.hero-copy .hero-actions{margin-top:4px}}
</style>

<style scoped>
.hero-bottom .welcome-preview{display:flex;align-items:center;gap:7px;padding:7px 9px;min-height:36px;font-size:11px;letter-spacing:0;border:1px solid var(--lab-border);border-radius:7px;background:var(--lab-card)}.welcome-preview svg{width:13px;height:13px;color:var(--lab-accent)}@media(pointer:coarse){.hero-bottom .welcome-preview{min-height:44px}}
</style>

<style scoped>
.home-weather-section{margin:44px auto 6px;max-width:100%}@media(max-width:600px){.home-weather-section{margin-top:32px}}
</style>

<style scoped>
.test-site-entry{display:grid;grid-template-columns:80px minmax(0,1fr) auto;align-items:center;gap:26px;margin:22px 0 30px;padding:26px 30px;border:1px solid var(--lab-border);border-radius:18px;background:linear-gradient(115deg,color-mix(in srgb,var(--lab-accent) 7%,var(--lab-card)),var(--lab-card) 65%);color:var(--lab-text);text-decoration:none;transition:border-color .2s,transform .2s}.test-site-art{display:block;width:80px;height:80px;color:var(--lab-accent)}.test-site-art svg{width:100%;height:100%;stroke:currentColor;stroke-width:1.2}.test-site-art circle{opacity:.6}.test-site-art .test-site-tip{fill:currentColor;opacity:1;stroke:none}.test-site-copy{min-width:0}.test-site-copy h2{margin:0 0 8px;font-size:22px;font-weight:600;letter-spacing:-.02em}.test-site-copy p{margin:0;color:var(--lab-muted);font-size:13px;line-height:1.8}.test-site-copy small{display:block;margin-top:8px;font:11px var(--font-mono);color:var(--lab-muted);overflow-wrap:anywhere}.test-site-action{display:flex;align-items:center;gap:20px;font-size:13px;font-weight:550;color:var(--lab-accent);white-space:nowrap}.test-site-action>span{font-size:20px}.test-site-entry:focus-visible{outline:2px solid var(--lab-accent);outline-offset:4px}
@media(hover:hover){.test-site-entry:hover{transform:translateY(-2px);border-color:var(--lab-accent)}}
@media(max-width:600px){.test-site-entry{grid-template-columns:52px minmax(0,1fr);gap:14px 18px;margin:18px 0 24px;padding:23px 20px}.test-site-art{width:52px;height:52px;align-self:start}.test-site-copy h2{font-size:20px}.test-site-copy p{font-size:12px}.test-site-copy small{font-size:10px}.test-site-action{grid-column:2;font-size:12px;gap:14px}}
@media(prefers-reduced-motion:reduce){.test-site-entry{transition:none}.test-site-entry:hover{transform:none}}
</style>

<style scoped>
.home-quick-tools{display:flex;align-items:center;gap:8px;order:3}.home-quick-tools .nav-palette-shortcut{display:flex;min-height:40px;font-size:11px}.home-quick-tools .console-shortcut{min-width:40px;min-height:40px}.hero-actions{row-gap:14px}@media(pointer:coarse){.home-quick-tools button{min-height:44px;min-width:44px}}
</style>

<style scoped src="../assets/foc-entry.css"></style>
<style scoped>
.home-practice{max-width:1200px;margin:0 auto;padding:0 28px}.home-practice a{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;padding:14px 20px;border:1px solid var(--lab-border);border-radius:12px;background:var(--lab-card);color:var(--lab-text);text-decoration:none}.home-practice a:hover{border-color:var(--lab-accent)}.home-practice span{color:var(--lab-muted);font-size:13px}.home-practice b{color:var(--lab-accent);margin-left:8px}@media(max-width:600px){.home-practice{padding:0 20px}}
</style>

