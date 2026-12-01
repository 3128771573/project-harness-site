<template>
  <div class="public-page lab-directory">
    <main class="public-section">
      <header class="page-intro lab-directory-intro">
        <div><h1>交互实验室</h1><p>六项浏览器实验：模拟引力、绘画、编曲、查看时钟与随机选择。</p></div>
        <div class="directory-stamp"><span>06</span><b>交互实验</b><small>无需登录 · 浏览器内运行</small></div>
      </header>

      <div class="lab-cards">
        <router-link
          v-for="(card,index) in cards"
          :key="card.to"
          class="lab-card"
          :to="card.to"
        >
          <div class="lab-card-preview" aria-hidden="true"><span class="lab-card-number">{{ String(index+1).padStart(2,'0') }} / 实验</span><div v-html="card.preview" /></div>
          <div class="lab-card-body">
            <div class="lab-card-heading"><h2>{{ card.title }}</h2><span aria-hidden="true">↗</span></div>
            <p>{{ card.summary }}</p>
            <span class="lab-card-open">{{ ['打开引力沙盒','打开画布','打开万花筒','打开编曲器','查看时钟','打开转盘'][index] }} <span>→</span></span>
          </div>
        </router-link>
      </div>

      <div class="guest-heading"><div><h2>场景展示</h2></div><p>悬停卡片预览；手机可点按“动态预览”。</p></div>
      <ShowcaseGuest href="/play/pelican-ride.html" poster="/play/pelican-ride-preview.jpg" title="鹈鹕的漫游日记" kicker="01 / A SLOW SUNDAY" description="系着橘色围巾的鹈鹕，在海岸边骑着绿色自行车" summary="鹈鹕骑行场景，包含海岸、花野等六种风景。支持切换场景与调整速度。" action="打开骑行场景" />
      <ShowcaseGuest href="/play/black-hole.html" poster="/play/black-hole-preview.jpg" title="视界之外" kicker="02 / BEYOND THE HORIZON" description="深空中的黑洞与环绕它的金色吸积盘" summary="黑洞与吸积盘的视觉模拟。拖动旋转视角，滚轮调整距离；需要 WebGL 支持。" action="打开黑洞场景" webgl />

      <p class="demo-note">
        笔迹与旋律在本机处理。你可以主动导出或复制分享，分享前请检查是否包含私人内容。
      </p>

      <details class="lab-more lab-legacy">
        <summary>基础界面示例</summary>
        <div class="lab-legacy-body">
          <div class="feature-grid">
            <section class="feature-card">
              <span class="feature-icon">◐</span>
              <h2>主题切换</h2>
              <p>切换浅色、深色主题，或跟随系统设置。</p>
              <div class="demo-controls"><ThemeSwitcher /></div>
              <div class="theme-preview">
                <span class="sample-dot" />
                <div><b>主题预览</b><span>示例颜色随所选主题更新。</span></div>
              </div>
            </section>
            <section class="feature-card">
              <span class="feature-icon">↗</span>
              <h2>数字动效</h2>
              <p>拖动滑块调整目标数值，点击“重新播放”查看计数动画。</p>
              <div class="counter" aria-live="polite"><CountUp :key="replay" :value="target" :duration="900" /></div>
              <label class="range-label" for="counter-target">目标数值 <span>{{ target }}</span></label>
              <input id="counter-target" v-model.number="target" type="range" min="100" max="3000" step="100" />
              <button class="public-btn outline demo-button" @click="replay++">重新播放</button>
            </section>
            <section class="feature-card">
              <span class="feature-icon">✧</span>
              <h2>按钮状态</h2>
              <p>切换选中状态，查看按钮与图标反馈。刷新页面后重置。</p>
              <div class="interaction-preview" :class="{ selected }">
                <span aria-hidden="true">{{ selected ? '✦' : '✧' }}</span>
                <b role="status">{{ selected ? '已选中' : '未选中' }}</b>
              </div>
              <button class="public-btn outline demo-button" :aria-pressed="selected" @click="selected = !selected">
                {{ selected ? '取消选择' : '选择' }}
              </button>
            </section>
          </div>
        </div>
      </details>

      <div class="back-row">
        <router-link to="/" class="text-link">← 返回首页</router-link>
        <router-link to="/docs" class="text-link">网站说明 →</router-link>
      </div>
    </main>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import ThemeSwitcher from '../components/ThemeSwitcher.vue'
import CountUp from '../components/CountUp.vue'
import ShowcaseGuest from '../components/ShowcaseGuest.vue'

const target = ref(1200)
const replay = ref(0)
const selected = ref(false)

const cards = [
  {
    to: '/demo/gravity',
    title: '引力沙盒',
    summary: '放置星体，观察轨道、碰撞与合并。支持复制场景快照链接。',
    preview:
      '<svg viewBox="0 0 240 132" role="presentation"><rect width="240" height="132" fill="#0b0f11"/><g fill="none" stroke="rgba(148,163,184,.28)"><circle cx="120" cy="66" r="18"/><circle cx="120" cy="66" r="34"/><circle cx="120" cy="66" r="52"/></g><circle cx="120" cy="66" r="9" fill="#e2c9a1"/><circle cx="154" cy="66" r="4" fill="#7dd3fc"/><circle cx="86" cy="66" r="5" fill="#a78bfa"/><circle cx="120" cy="32" r="3" fill="#f472b6"/></svg>',
  },
  {
    to: '/demo/ink',
    title: '流光画布',
    summary: '拖动绘制流动笔迹，选择配色、调整笔刷与流动强度，并导出画面。',
    preview:
      '<svg viewBox="0 0 240 132" role="presentation"><defs><linearGradient id="lab-ink-g" x1="0" x2="1"><stop offset="0" stop-color="#22d3ee"/><stop offset=".6" stop-color="#6366f1"/><stop offset="1" stop-color="#c084fc"/></linearGradient></defs><rect width="240" height="132" fill="#0b0f11"/><g fill="none" stroke="url(#lab-ink-g)" stroke-linecap="round"><path d="M22 96c28-52 52 8 78-30s44-6 60 22 34 8 52-18" stroke-width="7" opacity=".85"/><path d="M18 110c34-40 56 4 84-24s40-2 56 18 36 12 58-8" stroke-width="3" opacity=".55"/><path d="M40 60c22-30 38 10 60-12s34 2 46 26" stroke-width="1.6" opacity=".4"/></g></svg>',
  },
  {
    to: '/demo/kaleidoscope',
    title: '镜面万花筒',
    summary: '绘制对称纹样，切换六、八或十二面镜像，并调整旋转。',
    preview:
      '<svg viewBox="0 0 240 132" role="presentation"><rect width="240" height="132" fill="#0b0f11"/><g transform="translate(120 66)" fill="none" stroke-linecap="round"><g opacity=".85"><path d="M0-52 C18-34 22-12 0 0" stroke="#7dd3fc" stroke-width="3"/><path d="M0-52 C18-34 22-12 0 0" stroke="#7dd3fc" stroke-width="3" transform="rotate(45)"/><path d="M0-52 C18-34 22-12 0 0" stroke="#7dd3fc" stroke-width="3" transform="rotate(90)"/><path d="M0-52 C18-34 22-12 0 0" stroke="#f472b6" stroke-width="3" transform="rotate(135)"/><path d="M0-52 C18-34 22-12 0 0" stroke="#f472b6" stroke-width="3" transform="rotate(180)"/><path d="M0-52 C18-34 22-12 0 0" stroke="#f472b6" stroke-width="3" transform="rotate(225)"/><path d="M0-52 C18-34 22-12 0 0" stroke="#a78bfa" stroke-width="3" transform="rotate(270)"/><path d="M0-52 C18-34 22-12 0 0" stroke="#a78bfa" stroke-width="3" transform="rotate(315)"/></g><circle r="56" stroke="rgba(148,163,184,.24)"/></g></svg>',
  },
  {
    to: '/demo/sound',
    title: '声音花园',
    summary: '在十六步音序器中编排旋律，切换三种音色。点击播放后发声，离开页面即停止。',
    preview:
      '<svg viewBox="0 0 240 132" role="presentation"><rect width="240" height="132" fill="#0b0f11"/><g fill="#7dd3fc" opacity=".85"><rect x="26" y="82" width="10" height="24" rx="3"/><rect x="44" y="66" width="10" height="40" rx="3"/><rect x="62" y="46" width="10" height="60" rx="3"/><rect x="80" y="74" width="10" height="32" rx="3"/><rect x="98" y="58" width="10" height="48" rx="3"/></g><g fill="#a78bfa" opacity=".75"><rect x="120" y="70" width="10" height="36" rx="3"/><rect x="138" y="52" width="10" height="54" rx="3"/><rect x="156" y="38" width="10" height="68" rx="3"/><rect x="174" y="62" width="10" height="44" rx="3"/><rect x="192" y="78" width="10" height="28" rx="3"/></g><path d="M16 92h208" stroke="rgba(148,163,184,.28)"/></svg>',
  },
  {
    to: '/demo/clock',
    title: '奇怪时钟',
    summary: '以轨道、翻页或日进度显示时间，支持切换时区与配色。',
    preview:
      '<svg viewBox="0 0 240 132" role="presentation"><rect width="240" height="132" fill="#0b0f11"/><g transform="translate(120 66)" fill="none"><circle r="50" stroke="rgba(148,163,184,.3)"/><circle r="38" stroke="rgba(148,163,184,.2)"/><path d="M0-50A50 50 0 0 1 43 25" stroke="#7dd3fc" stroke-width="2.4" stroke-linecap="round"/><path d="M0-38A38 38 0 0 0-30 22" stroke="#a78bfa" stroke-width="2.4" stroke-linecap="round"/><path d="M0 0V-30" stroke="#e2e8f0" stroke-width="3" stroke-linecap="round"/><path d="M0 0L16 10" stroke="#94a3b8" stroke-width="2.4" stroke-linecap="round"/><circle r="3" fill="#e2e8f0"/></g><text x="120" y="112" text-anchor="middle" fill="#94a3b8" font-size="9" font-family="ui-monospace, monospace">21:08:36</text></svg>',
  },
  {
    to: '/demo/wheel',
    title: '选择转盘',
    summary: '输入候选项，转动转盘随机选择。支持编辑选项与复制参数链接。',
    preview:
      '<svg viewBox="0 0 240 132" role="presentation"><rect width="240" height="132" fill="#0b0f11"/><g transform="translate(120 66)"><g stroke="rgba(11,15,17,.6)" stroke-width="1"><path d="M0 0L0-54A54 54 0 0 1 46.8-27Z" fill="#6366f1"/><path d="M0 0L46.8-27A54 54 0 0 1 46.8 27Z" fill="#22d3ee"/><path d="M0 0L46.8 27A54 54 0 0 1 0 54Z" fill="#f472b6"/><path d="M0 0L0 54A54 54 0 0 1-46.8 27Z" fill="#fbbf24"/><path d="M0 0L-46.8 27A54 54 0 0 1-46.8-27Z" fill="#34d399"/><path d="M0 0L-46.8-27A54 54 0 0 1 0-54Z" fill="#a78bfa"/></g><circle r="54" fill="none" stroke="rgba(226,232,240,.35)"/><path d="M0-58l-6 12h12Z" fill="#e2e8f0"/><circle r="5" fill="#e2e8f0"/></g></svg>',
  },
]
</script>

<style scoped src="../assets/public.css"></style>
<style scoped src="../assets/lab.css"></style>
<style scoped>
.lab-legacy { margin-top: 28px; }
.lab-directory-intro h1{margin:0 0 14px}.lab-directory-intro p{max-width:49ch}.guest-heading h2{margin-top:0}.directory-stamp b{letter-spacing:0}.lab-card-body p{line-height:1.8}.lab-card-open{font-size:12px}
.lab-legacy-body { padding: 14px; }
.lab-legacy .feature-grid { margin: 0; }
.lab-legacy .feature-card { min-width: 0; }
.lab-legacy .feature-card { display:flex; flex-direction:column; gap:12px; }
.lab-legacy .feature-card h2 { margin:0; font-size:18px; }
.lab-legacy .feature-card p { margin:0; min-height:3.8em; }
.lab-legacy .feature-icon { display:grid; place-items:center; width:40px; height:40px; border-radius:12px; background:var(--bg-secondary); color:var(--primary-color); font-size:20px; }
.demo-controls { margin-top:4px; max-width:100%; overflow-x:auto; }
.theme-preview,.interaction-preview { display:flex; align-items:center; gap:12px; min-height:78px; padding:15px; border:1px solid var(--border-color); border-radius:12px; background:var(--bg-secondary); }
.theme-preview > div { display:flex; flex-direction:column; gap:4px; min-width:0; }
.theme-preview b,.interaction-preview b { font-size:13px; }
.theme-preview div span { color:var(--text-secondary); font-size:12px; line-height:1.5; }
.sample-dot { flex:none; width:28px; height:28px; border-radius:50%; background:var(--primary-color); }
.counter { font-size:36px; font-weight:700; line-height:1.2; font-variant-numeric:tabular-nums; color:var(--primary-color); }
.range-label { display:flex; justify-content:space-between; gap:12px; color:var(--text-secondary); font-size:12px; }
.range-label span { color:var(--text-primary); font-variant-numeric:tabular-nums; }
#counter-target { width:100%; min-height:32px; margin:0; accent-color:var(--primary-color); }
.interaction-preview > span { color:var(--text-muted); font-size:26px; }
.interaction-preview.selected > span { color:var(--primary-color); }
.demo-button { align-self:flex-start; margin-top:auto; min-height:44px; }
@media(max-width:760px) { .lab-legacy .feature-card p { min-height:0; } }
.demo-note { margin-top: 22px; text-align: center; color: var(--text-secondary); font-size: 12px; }
.back-row { display: flex; justify-content: space-between; gap: 20px; margin-top: 44px; }
.guest-heading { display:flex; align-items:end; justify-content:space-between; gap:20px; margin:56px 0 20px; }
.guest-heading .eyebrow { font:10px var(--font-mono); letter-spacing:.14em; color:#578c74; }
.guest-heading h2 { font-size:26px; font-weight:500; margin-top:12px; letter-spacing:-.04em; }
.guest-heading p { font-size:12px; color:var(--text-muted); }
.lab-cards .lab-card:focus-visible { outline:3px solid var(--primary-color); outline-offset:4px; }
/* Only animate the focused/hovered preview. SVG children keep their own transforms. */
.lab-cards .lab-card :deep(svg circle),.lab-cards .lab-card :deep(svg path),.lab-cards .lab-card :deep(svg rect) { animation-play-state:paused; }
@media (hover:hover) and (prefers-reduced-motion:no-preference) {
  .lab-cards .lab-card:hover :deep(svg circle),.lab-cards .lab-card:hover :deep(svg path),.lab-cards .lab-card:hover :deep(svg rect) { animation-play-state:running; }
}
@media (prefers-reduced-motion:no-preference) {
  .lab-cards .lab-card:focus-visible :deep(svg circle),.lab-cards .lab-card:focus-visible :deep(svg path),.lab-cards .lab-card:focus-visible :deep(svg rect) { animation-play-state:running; }
  .lab-card:nth-child(1) :deep(svg>circle:not([cx="120"])),.lab-card:nth-child(1) :deep(svg>circle:last-child) { transform-origin:120px 66px; animation:preview-orbit 6s linear infinite paused; }
  .lab-card:nth-child(1) :deep(svg>circle:nth-last-child(2)) { animation-duration:9s; animation-direction:reverse; }
  .lab-card:nth-child(2) :deep(svg path) { stroke-dasharray:270; animation:preview-ink 3s ease-in-out infinite alternate paused; }
  .lab-card:nth-child(3) :deep(svg>g>g) { transform-origin:0 0; animation:preview-orbit 14s linear infinite paused; }
  .lab-card:nth-child(3):hover :deep(svg>g>g),.lab-card:nth-child(3):focus-visible :deep(svg>g>g) { animation-play-state:running; }
  .lab-card:nth-child(4) :deep(svg g rect) { transform-box:fill-box; transform-origin:bottom; animation:preview-sound .9s ease-in-out infinite alternate paused; }
  .lab-card:nth-child(4) :deep(svg rect:nth-child(2n)) { animation-delay:-.55s; }
  .lab-card:nth-child(4) :deep(svg rect:nth-child(3n)) { animation-delay:-.2s; animation-duration:.65s; }
  .lab-card:nth-child(5) :deep(svg path) { transform-origin:0 0; animation:preview-orbit 12s linear infinite paused; }
  .lab-card:nth-child(5) :deep(svg path:nth-last-child(2)) { animation-duration:30s; }
  .lab-card:nth-child(6) :deep(svg>g>g) { animation:preview-orbit 9s cubic-bezier(.4,0,.2,1) infinite paused; }
  .lab-card:nth-child(6):hover :deep(svg>g>g),.lab-card:nth-child(6):focus-visible :deep(svg>g>g) { animation-play-state:running; }
}
.lab-cards .lab-card :deep(svg *) { animation-play-state:paused !important; }
@media (hover:hover) and (prefers-reduced-motion:no-preference) {
  .lab-cards .lab-card:hover :deep(svg *) { animation-play-state:running !important; }
}
@media (prefers-reduced-motion:no-preference) {
  .lab-cards .lab-card:focus-visible :deep(svg *) { animation-play-state:running !important; }
}
@keyframes preview-orbit { to { rotate:360deg; } }
@keyframes preview-ink { from { stroke-dashoffset:240; opacity:.3; } to { stroke-dashoffset:0; opacity:1; } }
@keyframes preview-sound { from { scale:1 .35; } to { scale:1 1; } }
@media(max-width:760px) { .guest-heading{align-items:start;flex-direction:column;gap:10px;margin-top:38px;} }
</style>
