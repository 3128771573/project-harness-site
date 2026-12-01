<template>
  <main id="main-content" ref="pageRoot" class="marx-page" :class="{ 'marx-page--home': view === 'home', 'marx-page--working': inRound }"
    :style="dockHeight ? { '--marx-dock-height': dockHeight + 'px' } : null">
    <header class="marx-header" :class="{ 'marx-header--compact': inRound, 'marx-header--collapsed': !inRound && headerCollapsed }">
      <h1>马原刷题</h1>
      <button v-if="inRound" class="marx-back marx-round-back" @click="go('home')"><AppIcon name="chevron" />返回练习首页</button>
      <div v-else class="marx-header-tools">
        <div v-show="!headerCollapsed" id="marx-header-actions" class="marx-header-actions">
          <button v-if="view !== 'home'" class="marx-back" aria-label="返回练习首页" @click="go('home')"><AppIcon name="chevron" />首页</button>
          <button v-else class="marx-icon-button" aria-label="设置昵称" title="设置昵称" @click="openNickname"><AppIcon name="user" /></button>
          <button class="marx-icon-button marx-theme-button" :aria-label="themeToggleLabel" :title="themeToggleLabel" @click="toggleTheme">
            <AppIcon :name="theme.effectiveTheme === 'dark' ? 'sun' : 'moon'" />
          </button>
        </div>
        <button class="marx-icon-button marx-collapse" :aria-label="headerCollapsed ? '展开顶部' : '收起顶部'"
          :title="headerCollapsed ? '展开顶部' : '收起顶部'" :aria-expanded="!headerCollapsed" aria-controls="marx-header-actions" @click="toggleHeader">
          <AppIcon name="chevron" />
        </button>
      </div>
    </header>
    <dialog ref="nicknameDialog" class="marx-profile" aria-labelledby="marx-profile-title" aria-describedby="marx-profile-description">
      <form @submit.prevent="saveNickname(draftNickname)">
        <div class="marx-profile-heading"><AppIcon name="user" /><h2 id="marx-profile-title">设置昵称</h2></div>
        <p id="marx-profile-description">昵称仅保存在此浏览器。</p>
        <label for="marx-nickname">昵称（选填）</label>
        <input id="marx-nickname" v-model="draftNickname" maxlength="16" placeholder="输入昵称" autocomplete="off">
        <div class="marx-profile-actions">
          <button v-if="nickname" type="button" @click="saveNickname('')">清除昵称</button>
          <button type="button" autofocus @click="dismissNickname">取消</button>
          <button type="submit" class="primary">保存</button>
        </div>
      </form>
    </dialog>
    <section v-if="error" class="marx-panel" role="alert"><p>{{ error }}</p><button @click="load">重试</button></section>
    <p v-else-if="!bank" class="marx-panel" role="status">正在加载题库…</p>
    <template v-else>
      <p v-if="storageError || (notice && !inRound)" class="marx-notice" role="status">{{ storageError || notice }}</p>

      <template v-if="view === 'home'">
        <p v-if="nickname" class="marx-greeting">你好，{{ nickname }}</p>
        <section class="marx-hero" aria-label="继续学习">
          <div v-if="resumeSlots.length" class="marx-resume">
            <h2>继续练习</h2>
            <button v-for="slot in resumeSlots" :key="slot" class="marx-resume-button" @click="go(slot)">
              <span>{{ slot === 'exam' ? '未交模拟卷' : slot === 'daily' ? '此前的每日练习' : '章节练习' }}</span>
              <strong>{{ resumeTitle(state[slot]) }}</strong>
              <AppIcon name="chevron" />
            </button>
          </div>
          <div class="marx-daily">
            <h2>今日 10 题</h2>
            <p v-if="dailyBreakdown">复习 {{ dailyBreakdown.review }} · 新题 {{ dailyBreakdown.fresh }}</p>
            <p v-if="dailyIsToday">已完成 {{ Object.keys(state.daily.results).length }}/{{ state.daily.ids.length }} 题</p>
            <p v-else>先复习答错或没把握的题，再做新题。</p>
            <button class="primary" @click="startDaily">{{ dailyAction }}<AppIcon name="arrow" /></button>
          </div>
        </section>
        <nav class="marx-menu" aria-label="学习入口">
          <button @click="openSetup(false)"><AppIcon name="file" />顺序刷题</button>
          <button @click="openSetup(true)"><AppIcon name="refresh" />随机刷题</button>
          <button @click="openReview('memorize')"><AppIcon name="layers" />背题模式</button>
          <button @click="openReview('wrong')"><AppIcon name="activity" />错题本</button>
          <button @click="openReview('review')"><AppIcon name="sparkles" />复习与标记</button>
          <button @click="go('exam-setup')"><AppIcon name="clock" />模拟考试</button>
        </nav>
        <section class="marx-panel">
          <div class="marx-section-head"><h2>题型分布</h2><span>共 {{ bank.questions.length }} 题</span></div>
          <div class="marx-distribution" aria-hidden="true"><span v-for="type in TYPE_KEYS" :key="type" :style="{ flexGrow: distribution[type] }" :class="type" /></div>
          <dl class="marx-type-counts"><div v-for="type in TYPE_KEYS" :key="type"><dt>{{ TYPES[type] }}</dt><dd>{{ distribution[type] }}</dd></div></dl>
        </section>
        <section class="marx-panel">
          <h2>章节进度</h2>
          <ul class="marx-progress-list">
            <li v-for="item in chapterStats" :key="item.id">
              <button @click="practiceTopic(item.id)">{{ item.name }}<AppIcon name="chevron" /></button>
              <progress :value="item.attempted" :max="item.total" :aria-label="`${item.name}已做题数`" />
              <p>已做 {{ item.attempted }}/{{ item.total }} · 首次答对 {{ item.first }} · 待复习 {{ item.review }}</p>
            </li>
          </ul>
        </section>
        <section class="marx-panel marx-files">
          <h2>题库与进度</h2>
          <div class="marx-actions">
            <a href="/practice/marx-bank.docx" download="马原题库（整理版）.docx">下载题库 Word</a>
            <a href="/practice/marx-bank.json" download="马原题库.json">下载题库 JSON</a>
            <button @click="openSetup(false, true)">筛选并导出题目</button><button @click="exportProgress">导出进度</button>
            <button @click="importInput?.click()">导入进度</button>
            <button class="marx-clear-progress" @click="clearProgress">清除本机进度</button>
            <input ref="importInput" type="file" accept="application/json,.json" hidden @change="importProgress">
          </div>
          <p>作答记录保存在此浏览器。换设备可先导出进度，再在新设备导入。</p>
        </section>
      </template>

      <section v-else-if="view === 'setup'" class="marx-setup">
        <div class="marx-setup-head">
          <AppIcon :name="order === 'random' ? 'refresh' : 'file'" />
          <div><h2>{{ order === 'random' ? '随机刷题' : '顺序刷题' }}</h2><p>{{ order === 'random' ? '随机抽题，开始后固定本轮题序。' : '按原题号依次练习。' }}</p></div>
        </div>
        <div class="marx-setup-modes" role="group" aria-label="题目顺序">
          <button :aria-pressed="order === 'ordered'" @click="order = 'ordered'">按顺序</button>
          <button :aria-pressed="order === 'random'" @click="order = 'random'">随机抽题</button>
        </div>
        <section class="marx-panel marx-setup-range" aria-labelledby="marx-range-title">
          <h3 id="marx-range-title">题目范围</h3>
          <MarxFilters v-model="filter" :chapters="bank.chapters" with-type />
          <label v-if="order === 'random'" class="marx-setup-limit">抽题数量<select v-model="limit"><option value="20">20 道</option><option value="50">50 道</option><option value="all">全部</option></select></label>
          <label class="marx-check marx-setup-unseen"><span>只刷未做题</span><input v-model="onlyUnseen" type="checkbox" role="switch"></label>
        </section>
        <div class="marx-setup-launch">
          <p aria-live="polite">符合筛选 {{ selectedPool.length }} 题<span v-if="order === 'random' && limit !== 'all'">，本轮抽 {{ Math.min(Number(limit), selectedPool.length) }} 题</span>。</p>
          <button class="primary" :disabled="!selectedPool.length" @click="startPractice">开始{{ order === 'random' ? '随机' : '顺序' }}练习<AppIcon name="arrow" /></button>
        </div>
        <details class="marx-panel marx-setup-export" :open="exportEntry">
          <summary><AppIcon name="file" />导出题目<AppIcon name="chevron" /></summary>
          <div class="marx-actions">
            <label class="marx-check"><input v-model="includeAnswers" type="checkbox">导出包含答案</label>
            <button :disabled="!selectedPool.length" @click="exportQuestions(selectedPool)">导出筛选题目 TXT</button>
          </div>
        </details>
      </section>

      <template v-else-if="view === 'practice' || view === 'daily'">
        <section v-if="!session" class="marx-panel"><h2>暂无可继续的练习</h2><button @click="openSetup(false)">选择题目</button></section>
        <section v-else-if="session.done" class="marx-panel">
          <h2>{{ session.label }}已完成</h2><p>本轮答对 {{ Object.values(session.results).filter(Boolean).length }} / {{ session.ids.length }} 题。</p>
          <div v-if="pairMode" class="marx-comparison">
            <article v-for="id in session.ids" :key="id"><h3>{{ id }} · {{ answerLabel(questionById[id]) }}</h3><p>{{ questionById[id].explanation }}</p></article>
          </div>
          <div class="marx-actions"><button class="primary" @click="openReview('wrong')">去订正错题</button><button @click="go('home')">返回首页</button></div>
        </section>
        <div v-else class="marx-workspace">
          <div class="marx-round-summary">
            <div class="marx-section-head marx-round"><h2>{{ session.label }}</h2><span><b>{{ session.index + 1 }}</b> / {{ session.ids.length }}</span></div>
            <div class="marx-round-progress" role="progressbar" aria-label="本轮进度" :aria-valuenow="session.index + (answered ? 1 : 0)" :aria-valuemax="session.ids.length">
              <span :style="{ transform: `scaleX(${(session.index + (answered ? 1 : 0)) / session.ids.length})` }" />
            </div>
          </div>
          <MarxQuestion :key="current.id" :question="current" :choices="currentChoices" :revealed="answered"
            :result="answered ? session.results[current.id] : null" :annotate="!pairMode" :daily-kind="dailyQuestionKind" practice @choose="choose">
            <template v-if="answered && session.results[current.id]" #feedback-actions>
              <div class="marx-guess">
                <p v-if="!record(current.id).guess">答对但没把握？标记后加入复习。</p>
                <button type="button" @click="toggleGuess(current.id)">{{ record(current.id).guess ? '已标记为猜对 · 取消' : '这题是猜的' }}</button>
              </div>
            </template>
          </MarxQuestion>
          <div ref="actionBar" class="marx-sticky marx-practice-actions" :class="{ 'marx-practice-actions--idle': !answered && current.type !== 'multiple' }">
            <button class="marx-mark-button" title="标记题目" :aria-pressed="Boolean(record(current.id).marked)" aria-label="标记题目" @click="toggleMark(current.id)"><AppIcon name="bookmark" /></button>
            <button v-if="!answered && current.type === 'multiple'" class="primary" :disabled="!currentChoices.length" @click="grade">提交答案</button>
            <button v-else-if="answered" class="primary" @click="advance">{{ nextLabel }}<AppIcon name="arrow" /></button>
          </div>
        </div>
      </template>

      <section v-else-if="view === 'review' || view === 'wrong' || view === 'memorize'" class="marx-panel marx-review">
        <h2>{{ { review: '复习与标记', wrong: '错题本', memorize: '背题模式' }[view] }}</h2>
        <div v-if="compactLayout" class="marx-review-summary">
          <button type="button" aria-haspopup="dialog" @click="openReviewFilters">
            <span>{{ reviewSummary }}</span><strong><AppIcon name="filter" />筛选</strong>
          </button>
        </div>
        <component :is="compactLayout ? 'dialog' : 'div'" ref="reviewFilterPanel" :class="{ 'marx-review-drawer': compactLayout }"
          :aria-labelledby="compactLayout ? 'marx-review-filter-title' : undefined">
          <form @submit.prevent="applyReviewFilters">
            <h3 v-if="compactLayout" id="marx-review-filter-title">筛选题目</h3>
            <MarxFilters v-model="editingReview.filter" :chapters="bank.chapters" with-type />
            <div class="marx-actions marx-preferences">
              <label v-if="view === 'wrong'">订正状态<select v-model="editingReview.wrong" aria-label="订正状态"><option value="pending">待订正</option><option value="corrected">已订正</option><option value="all">全部错题</option></select></label>
              <label class="marx-check" v-if="view !== 'wrong'"><input type="checkbox" v-model="editingReview.marked">只看标记题</label>
              <label class="marx-check" v-if="view === 'review'"><input type="checkbox" v-model="editingReview.guessed">只看猜对的题</label>
            </div>
            <div v-if="compactLayout" class="marx-review-drawer-actions">
              <button type="button" @click="reviewFilterPanel.close()">取消</button>
              <button class="primary" type="submit">应用筛选</button>
            </div>
          </form>
        </component>
        <div v-if="view === 'wrong' || view === 'review'" class="marx-actions">
          <button :disabled="!reviewPool.length" class="primary" @click="startFromReview">{{ view === 'wrong' ? '重练所选错题' : '练习筛选题目' }}</button>
        </div>
        <details v-if="view === 'review'" class="marx-review-pairs">
          <summary>易混题对照</summary>
          <p>每组两道题，答完后一起看考点区别。</p>
          <div class="marx-actions">
            <button v-for="{ ids, topic } in pairs" :key="ids[0]" @click="startPair(ids)"><strong>{{ topic }}</strong><span>{{ ids.join(' / ') }}</span></button>
          </div>
        </details>
        <p v-if="!compactLayout">共 {{ reviewPool.length }} 题</p>
        <div v-if="reviewPool.length" ref="reviewList" class="marx-review-list">
          <article v-for="q in reviewQuestions" :key="q.id">
            <header><span>题库 #{{ q.id }} · {{ TYPES[q.type] }}题 · {{ bank.chapters[q.chapter] }}</span><span>在 {{ q.homework.length }} 次作业中出现过</span></header>
            <h3>{{ q.stem }}</h3>
            <ul><li v-for="key in Object.keys(q.options)" :key="key" :class="{ 'marx-review-correct': q.answer.includes(key) }">{{ q.type === 'judge' ? '' : `${key}. ` }}{{ optionText(q, key) }}</li></ul>
            <p><strong>参考答案：{{ answerLabel(q) }}</strong><span v-if="record(q.id).wrong"> · 答错 {{ record(q.id).wrong }} 次 · {{ record(q.id).pending ? '待订正' : '已订正' }}</span></p>
            <p>{{ q.explanation || '本题暂无解析。' }}</p><p v-if="q.note">{{ q.note }}</p>
            <div class="marx-actions"><button :aria-pressed="Boolean(record(q.id).marked)" @click="toggleMark(q.id)">{{ record(q.id).marked ? '取消标记' : '标记' }}</button><button v-if="record(q.id).guess" @click="toggleGuess(q.id)">已标记为猜对 · 取消</button></div>
          </article>
        </div>
        <p v-else>这个筛选下暂无题目。</p>
        <nav v-if="reviewPageCount > 1" class="marx-review-pagination" aria-label="复习题分页">
          <button :disabled="reviewPage === 0" @click="changeReviewPage(-1)">上一页</button>
          <span>第 {{ reviewPage + 1 }} / {{ reviewPageCount }} 页</span>
          <button :disabled="reviewPage + 1 === reviewPageCount" @click="changeReviewPage(1)">下一页</button>
        </nav>
      </section>

      <section v-else-if="view === 'exam-setup'" class="marx-panel">
        <div class="marx-section-head"><h2>抽题模拟</h2><button v-if="state.exam" @click="go('exam')">继续未交卷</button></div>
        <div class="marx-actions"><button @click="applyPreset">载入 40 题练习卷</button><span>单选 25 · 多选 10 · 判断 5 · 满分 100</span></div>
        <MarxFilters v-model="examConfig.filter" :chapters="bank.chapters" />
        <div class="marx-exam-grid" v-for="type in TYPE_KEYS" :key="type">
          <strong>{{ TYPES[type] }}<small>可抽 {{ available[type] }} 题</small></strong>
          <label>题量<input v-model.number="examConfig.counts[type]" type="number" inputmode="numeric" min="0" :max="available[type]"></label>
          <label>每题分值<input v-model.number="examConfig.points[type]" type="number" inputmode="numeric" min="1" max="100"></label>
        </div>
        <label class="marx-minutes">考试时间（分钟，0 为不限时）<input v-model.number="examConfig.minutes" type="number" inputmode="numeric" min="0" max="600"></label>
        <p v-if="configError" role="status">{{ configError }}</p><p v-else>{{ examSize }} 题 · 满分 {{ examMaximum }}</p>
        <button class="primary" :disabled="Boolean(configError)" @click="beginExam(examConfig)">开始模拟</button>
        <h3 class="marx-history-title">本机历史 <small>最近 {{ HISTORY_LIMIT }} 份</small></h3>
        <p v-if="!state.history.length">暂无已交卷的记录。</p>
        <ul v-else class="marx-history"><li v-for="(item, index) in state.history" :key="`${item.finishedAt}-${index}`"><button @click="go('result', index)">{{ formatTime(item.finishedAt) }} · {{ item.label }} · {{ examSummary(item, questionById).score }} 分</button></li></ul>
      </section>

      <template v-else-if="view === 'exam'">
        <section v-if="!state.exam" class="marx-panel"><h2>暂无进行中的试卷</h2><button @click="go('exam-setup')">去抽题模拟</button></section>
        <div v-else class="marx-workspace marx-exam-workspace">
          <div class="marx-section-head marx-round"><h2>{{ state.exam.label }} · {{ state.exam.index + 1 }}/{{ state.exam.ids.length }}</h2><strong v-if="state.exam.deadline"><AppIcon name="clock" />剩余 {{ remaining }}</strong><span v-else>不限时</span></div>
          <details ref="examSheet" class="marx-panel marx-answer-sheet"><summary><AppIcon name="grid" />答题卡 · 已答 {{ examAnswered }}/{{ state.exam.ids.length }}<AppIcon name="chevron" /></summary>
            <div class="marx-sheet-grid"><button v-for="(id, index) in state.exam.ids" :key="id" :class="{ 'marx-filled': state.exam.choices[id]?.length, 'marx-current': state.exam.index === index }" :aria-current="state.exam.index === index ? 'true' : undefined" :aria-label="`试卷第 ${index + 1} 题，原题号 ${id}${state.exam.choices[id]?.length ? '，已答' : '，未答'}${state.exam.checks[id] ? '，待检查' : ''}`" @click="jump(index, $event)">{{ index + 1 }}<span v-if="state.exam.checks[id]" aria-hidden="true">*</span></button></div>
          </details>
          <MarxQuestion :key="examQuestion.id" :question="examQuestion" :choices="state.exam.choices[examQuestion.id] || []" @choose="chooseExam" />
          <div class="marx-sticky"><button :disabled="!state.exam.index" @click="jump(state.exam.index - 1, $event)">上一题</button><button :aria-pressed="Boolean(state.exam.checks[examQuestion.id])" @click="toggleCheck">{{ state.exam.checks[examQuestion.id] ? '取消待检查' : '标记待检查' }}</button><button v-if="state.exam.index + 1 < state.exam.ids.length" @click="jump(state.exam.index + 1, $event)">下一题</button><button class="primary" @click="handIn">交卷</button></div>
        </div>
      </template>

      <section v-else-if="view === 'result'" class="marx-panel">
        <template v-if="result">
          <h2>模拟成绩</h2><p class="marx-score">{{ summary.score }} <small>/ {{ summary.maximum }} 分</small></p>
          <ul class="marx-results"><li v-for="(total, type) in summary.types" :key="type">{{ TYPES[type] }} · {{ total.score }}/{{ total.maximum }} 分 · 答对 {{ total.right }}/{{ total.total }}</li></ul>
          <h3>章节正确率</h3><ul class="marx-results"><li v-for="(topic, id) in summary.chapters" :key="id">{{ bank.chapters[id] }} · {{ Math.round(topic.right / topic.total * 100) }}%（{{ topic.right }}/{{ topic.total }}）</li></ul>
          <div class="marx-actions"><button :disabled="!summary.wrong.length" class="primary" @click="startIds(summary.wrong, '本卷错题')">重练本卷错题</button><button @click="beginExam(result.config, result.ids)">重做原卷</button><button @click="beginExam(result.config)">按原规则再抽一套</button></div>
          <h3>本卷错题 · {{ summary.wrong.length }} 题</h3>
          <details v-for="id in summary.wrong" :key="id" class="marx-result-detail"><summary>{{ id }} · {{ questionById[id].stem }}</summary><MarxQuestion :question="questionById[id]" :choices="result.choices[id] || []" :result="false" revealed /></details>
        </template>
        <p v-else>暂无可查看的成绩。</p>
        <button @click="go('exam-setup')">返回抽题模拟</button>
      </section>
    </template>
    <SiteFooter v-if="view === 'home'" minimal />
  </main>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AppIcon from '../components/AppIcon.vue'
import SiteFooter from '../components/SiteFooter.vue'
import MarxFilters from '../components/MarxFilters.vue'
import MarxQuestion from '../components/MarxQuestion.vue'
import { confirmAction } from '../stores/confirm'
import { useThemeStore } from '../stores/theme'
import {
  STORAGE_KEY, TYPES, TYPE_KEYS, EMPTY_FILTER, PRESET, HISTORY_LIMIT, freshState, filterQuestions, shuffle,
  todayKey, dailyGroups, dailyCounts, drawDaily, createSession, createExam, drawExam, getRecord, submitPractice, finishExam, examSummary,
  parseProgress, answerLabel, optionText, questionText,
} from '../utils/marxPractice'

const route = useRoute(), router = useRouter()
const theme = useThemeStore()
const nextTheme = computed(() => theme.effectiveTheme === 'dark' ? 'light' : 'dark')
const themeToggleLabel = computed(() => nextTheme.value === 'light' ? '切换到浅色' : '切换到深色')
const nicknameKey = 'harness.marx-nickname'
const nickname = ref(''), draftNickname = ref(''), nicknameDialog = ref(null)
const headerKey = 'harness.marx-header-collapsed'
const headerCollapsed = ref(false)
const bank = shallowRef(null), state = ref(freshState()), error = ref(''), notice = ref(''), storageError = ref('')
const pageRoot = ref(null), actionBar = ref(null), examSheet = ref(null)
const compactMedia = window.matchMedia('(max-width: 640px), (max-width: 1000px) and (max-height: 500px) and (orientation: landscape)')
const compactLayout = ref(compactMedia.matches), dockHeight = ref(0)
const filter = ref({ ...EMPTY_FILTER }), order = ref('ordered'), limit = ref('20')
const exportEntry = ref(false)
const onlyUnseen = ref(false), includeAnswers = ref(false), importInput = ref(null), clock = ref(Date.now())
const clone = value => JSON.parse(JSON.stringify(value))
const defaultReview = () => ({ filter: { ...EMPTY_FILTER }, marked: false, guessed: false, wrong: 'pending' })
const reviewSettings = ref(defaultReview()), reviewDraft = ref(defaultReview())
const reviewFilterPanel = ref(null), reviewList = ref(null), reviewPage = ref(0)
const editingReview = computed(() => compactLayout.value ? reviewDraft.value : reviewSettings.value)
const examConfig = ref(clone(PRESET)), pages = ['setup', 'practice', 'daily', 'review', 'wrong', 'memorize', 'exam-setup', 'exam', 'result']
const pairs = [
  { ids: ['080', '090'], topic: '联系的普遍性与间接性' },
  { ids: ['002', '055'], topic: '学习理论与联系实际' },
  { ids: ['288', '301'], topic: '剩余价值率的计算' },
]
const view = computed(() => pages.includes(route.query.view) ? route.query.view : 'home')
const questionById = computed(() => Object.fromEntries((bank.value?.questions || []).map(q => [q.id, q])))
const record = id => state.value.records[id] || {}
const dailyIsToday = computed(() => state.value.daily?.day === todayKey(new Date(clock.value)))
const resumeSlots = computed(() => ['practice', 'daily', 'exam'].filter(slot =>
  state.value[slot] && !state.value[slot].done && (slot !== 'daily' || !dailyIsToday.value)))
const dailyPool = computed(() => dailyGroups(bank.value.questions, state.value.records))
const dailyBreakdown = computed(() => {
  if (!dailyIsToday.value) return dailyCounts(dailyPool.value)
  const { ids, reviewIds } = state.value.daily
  return reviewIds ? { review: reviewIds.length, fresh: ids.length - reviewIds.length } : null
})
const dailyAction = computed(() => {
  if (!dailyIsToday.value) return '开始今日练习'
  const { done, index, ids, results } = state.value.daily
  if (done) return '查看今日结果'
  return typeof results[ids[index]] === 'boolean' ? `查看第 ${index + 1} 题反馈` : `继续第 ${index + 1} 题`
})
const session = computed(() => ['practice', 'daily'].includes(view.value) ? state.value[view.value] : null)
const inRound = computed(() => view.value === 'exam' ? Boolean(state.value.exam) : Boolean(session.value && !session.value.done))
const current = computed(() => questionById.value[session.value?.ids[session.value.index]])
const dailyQuestionKind = computed(() => {
  if (view.value !== 'daily' || !session.value?.reviewIds || !current.value) return ''
  return session.value.reviewIds.includes(current.value.id) ? '复习题' : '新题'
})
const currentChoices = computed(() => session.value?.choices[current.value?.id] || [])
const answered = computed(() => current.value && typeof session.value.results[current.value.id] === 'boolean')
const nextLabel = computed(() => session.value.index + 1 < session.value.ids.length ? '下一题' : '完成本轮')
const pairMode = computed(() => session.value?.label.startsWith('易混对照'))
const selectedPool = computed(() => filterQuestions(bank.value.questions, filter.value, q => !onlyUnseen.value || !record(q.id).attempts))
const reviewPool = computed(() => filterQuestions(bank.value?.questions ?? [], reviewSettings.value.filter, q => {
  const { wrong, marked, guessed } = reviewSettings.value
  const r = record(q.id)
  if (view.value === 'wrong') return r.wrong && (wrong === 'all' || Boolean(r.pending) === (wrong === 'pending'))
  return (!marked || r.marked) && (view.value !== 'review' || !guessed || r.guess)
}))
const reviewSummary = computed(() => {
  const { filter, wrong, marked, guessed } = reviewSettings.value
  const scope = filter.chapter === '' ? '全库' : bank.value.chapters[Number(filter.chapter)]
  const filters = [scope, TYPES[filter.type] || '全部题型']
  if (filter.homework) filters.push(`作业 ${filter.homework}`)
  if (view.value === 'wrong') filters.push({ pending: '待订正', corrected: '已订正', all: '全部错题' }[wrong])
  if (marked) filters.push('已标记')
  if (guessed) filters.push('猜对的')
  return `当前：${filters.join(' / ')} / 共 ${reviewPool.value.length} 题`
})
const reviewPageSize = computed(() => compactLayout.value ? 10 : 25)
const reviewPageCount = computed(() => Math.ceil(reviewPool.value.length / reviewPageSize.value))
const reviewQuestions = computed(() => {
  const size = reviewPageSize.value, start = reviewPage.value * size
  return reviewPool.value.slice(start, start + size)
})
watch([reviewSettings, view, reviewPageSize], () => { reviewPage.value = 0 }, { deep: true })
watch(reviewPageCount, count => { reviewPage.value = Math.min(reviewPage.value, Math.max(0, count - 1)) })
const distribution = computed(() => Object.fromEntries(TYPE_KEYS.map(type => [type, bank.value.questions.filter(q => q.type === type).length])))
const chapterStats = computed(() => bank.value.chapters.map((name, id) => {
  const questions = bank.value.questions.filter(q => q.chapter === id)
  const records = questions.map(q => record(q.id))
  return { id, name, total: questions.length, attempted: records.filter(x => x.attempts).length,
    first: records.filter(x => x.first).length, review: records.filter(x => x.pending || x.guess).length }
}))
const available = computed(() => {
  const pool = filterQuestions(bank.value.questions, examConfig.value.filter)
  return Object.fromEntries(TYPE_KEYS.map(type => [type, pool.filter(q => q.type === type).length]))
})
const examSize = computed(() => TYPE_KEYS.reduce((sum, type) => sum + Number(examConfig.value.counts[type] || 0), 0))
const examMaximum = computed(() => TYPE_KEYS.reduce((sum, type) => sum + examConfig.value.counts[type] * examConfig.value.points[type], 0))
const configError = computed(() => validateConfig(examConfig.value))
const examQuestion = computed(() => questionById.value[state.value.exam?.ids[state.value.exam.index]])
const examAnswered = computed(() => Object.values(state.value.exam?.choices || {}).filter(choices => choices.length).length)
const remaining = computed(() => {
  const seconds = Math.max(0, Math.ceil((state.value.exam.deadline - clock.value) / 1000))
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`
})
const result = computed(() => state.value.history[Number(route.query.paper) || 0])
const summary = computed(() => result.value && examSummary(result.value, questionById.value))
const dateFormat = new Intl.DateTimeFormat('zh-CN', { timeZone: 'Asia/Shanghai', dateStyle: 'short', timeStyle: 'short' })
const formatTime = value => dateFormat.format(value)
let controller, timer

watch(actionBar, (bar, previous, onCleanup) => {
  measureDock()
  if (!bar || typeof ResizeObserver === 'undefined') return
  const observer = new ResizeObserver(measureDock)
  observer.observe(bar)
  onCleanup(() => observer.disconnect())
}, { flush: 'post' })
watch(compactLayout, measureDock, { flush: 'post' })

function toggleTheme() { theme.setTheme(nextTheme.value) }

function toggleHeader() {
  headerCollapsed.value = !headerCollapsed.value
  try { sessionStorage.setItem(headerKey, String(headerCollapsed.value)) }
  catch { /* Keep the current tab state. */ }
}

function openNickname() {
  draftNickname.value = nickname.value
  if (!nicknameDialog.value.open) nicknameDialog.value.showModal()
}

function restoreNickname() {
  try {
    const saved = localStorage.getItem(nicknameKey)
    nickname.value = saved?.trim().slice(0, 16) || ''
  } catch { /* Keep the page available without browser storage. */ }
}

function saveNickname(value) {
  nickname.value = value.trim().slice(0, 16)
  dismissNickname()
  try { localStorage.setItem(nicknameKey, nickname.value) }
  catch { notice.value = '此浏览器无法保存昵称，本次仍可使用。' }
}

function dismissNickname() { nicknameDialog.value?.close() }

function resumeTitle(slot) {
  const q = questionById.value[slot.ids[slot.index]]
  return `${bank.value.chapters[q.chapter]} · 第 ${slot.index + 1} / ${slot.ids.length} 题`
}

async function load() {
  controller?.abort()
  const request = controller = new AbortController()
  error.value = ''
  try {
    const response = await fetch('/practice/marx-bank.json', { signal: request.signal, cache: 'no-cache' })
    if (!response.ok) throw new Error('题库暂时无法加载。')
    const data = await response.json()
    if (request.signal.aborted) return
    if (data.schema !== 1 || !data.questions?.length || !data.chapters?.length) throw new Error('题库格式不正确。')
    bank.value = data
    restore()
    tick()
  } catch (failure) { if (!request.signal.aborted) error.value = failure.message || '题库暂时不可用。' }
}

function restore() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (raw) state.value = parseProgress(raw, questionById.value, bank.value.chapters.length)
  } catch { storageError.value = '无法恢复本机进度。你仍可练习，请定期导出进度。' }
}

function save() {
  try { localStorage.setItem(STORAGE_KEY, JSON.stringify(state.value)) }
  catch { storageError.value = '本机进度未能保存，请先导出进度再离开。' }
}

function syncStorage(event) {
  if (event.key !== STORAGE_KEY || !bank.value || !event.newValue) return
  try { state.value = parseProgress(event.newValue, questionById.value, bank.value.chapters.length); tick() }
  catch { /* Ignore corrupted state from another tab. */ }
}

async function go(page, paper = 0) {
  const query = page === 'home' ? {} : { view: page, ...(paper ? { paper: String(paper) } : {}) }
  await router.replace({ query })
  await nextTick()
  window.scrollTo({ top: 0, behavior: 'instant' })
}

function openSetup(random, expandExport = false) {
  order.value = random ? 'random' : 'ordered'
  exportEntry.value = expandExport
  go('setup')
}
function practiceTopic(id) { filter.value = { ...EMPTY_FILTER, chapter: String(id) }; openSetup(false) }
function openReview(page) { reviewSettings.value = defaultReview(); go(page) }

function openReviewFilters() {
  reviewDraft.value = clone(reviewSettings.value)
  reviewFilterPanel.value.showModal()
}

function applyReviewFilters() {
  if (!compactLayout.value) return
  reviewSettings.value = reviewDraft.value
  reviewFilterPanel.value.close()
  window.scrollTo({ top: 0, behavior: 'instant' })
}

function changeReviewPage(step) {
  reviewPage.value += step
  nextTick(() => reviewList.value?.scrollIntoView({ block: 'start', behavior: 'instant' }))
}

async function canReplace(slot) {
  if (!state.value[slot] || state.value[slot].done) return true
  return confirmAction({ title: slot === 'exam' ? '有一份试卷尚未交卷' : '还有一轮没有完成',
    message: '开始新一轮会替换当前这一轮。已记入的长期练习记录会保留。', label: '开始新一轮' })
}

async function startIds(ids, label) {
  if (!ids.length || !await canReplace('practice')) return
  state.value.practice = createSession(ids, label)
  save()
  go('practice')
}

function startPractice() {
  let ids = selectedPool.value.map(q => q.id)
  if (order.value === 'random') ids = shuffle(ids).slice(0, limit.value === 'all' ? ids.length : Number(limit.value))
  const label = filter.value.chapter === '' ? '全库' : bank.value.chapters[Number(filter.value.chapter)]
  return startIds(ids, `${label} · ${order.value === 'random' ? '随机练习' : '顺序练习'}`)
}

function startFromReview() { return startIds(reviewPool.value.map(q => q.id), view.value === 'wrong' ? '错题订正' : '复习练习') }
function startPair(ids) { return startIds(ids, `易混对照 · ${ids.join(' / ')}`) }

async function startDaily() {
  tick()
  if (dailyIsToday.value) return go('daily')
  if (!await canReplace('daily')) return
  const { ids, reviewIds } = drawDaily(dailyPool.value)
  state.value.daily = { ...createSession(ids, '每日 10 题'), day: todayKey(), reviewIds }
  save()
  go('daily')
}

function choose(key) {
  if (answered.value) return
  const choices = currentChoices.value, id = current.value.id
  if (current.value.type === 'multiple') {
    session.value.choices[id] = choices.includes(key) ? choices.filter(x => x !== key) : [...choices, key]
    save()
    return
  }
  session.value.choices[id] = [key]
  grade()
}

function grade() {
  if (!submitPractice(state.value, session.value, current.value)) return
  save()
  if (compactLayout.value) nextTick(revealFeedback)
}

function measureDock() {
  dockHeight.value = compactLayout.value && actionBar.value ? Math.ceil(actionBar.value.getBoundingClientRect().height) : 0
}

async function revealFeedback() {
  measureDock()
  await nextTick()
  const feedback = pageRoot.value?.querySelector('.marx-workspace .marx-answer')
  if (!feedback || !actionBar.value) return
  const bottom = feedback.getBoundingClientRect().bottom
  const clearance = Math.ceil(bottom + 16 - actionBar.value.getBoundingClientRect().top)
  if (clearance <= 0) return
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches
  window.scrollBy({ top: clearance, behavior: reducedMotion ? 'instant' : 'smooth' })
}

function positionQuestion(event) {
  window.scrollTo({ top: 0, behavior: 'instant' })
  if (event?.detail === 0) {
    nextTick(() => pageRoot.value?.querySelector('.marx-workspace .marx-question h2')?.focus({ preventScroll: true }))
  }
}

function advance(event) {
  if (!answered.value) return
  if (session.value.index + 1 < session.value.ids.length) session.value.index++
  else session.value.done = true
  save()
  positionQuestion(event)
}

function toggleMark(id) { const r = getRecord(state.value, id); r.marked = !r.marked; save() }
function toggleGuess(id) { const r = getRecord(state.value, id); r.guess = !r.guess; save() }
function applyPreset() { examConfig.value = clone(PRESET); notice.value = '已载入 40 题练习卷。可调整范围、分值和时间。' }

function validateConfig(config) {
  const pool = filterQuestions(bank.value.questions, config.filter)
  for (const type of TYPE_KEYS) {
    const count = config.counts[type], points = config.points[type]
    if (!Number.isInteger(count) || count < 0) return `${TYPES[type]}题量须为非负整数。`
    const size = pool.filter(q => q.type === type).length
    if (count > size) return `${TYPES[type]}题量不足，当前范围最多 ${size} 题。`
    if (!Number.isInteger(points) || points < 1 || points > 100) return `${TYPES[type]}每题分值须为 1–100 的整数。`
  }
  if (TYPE_KEYS.every(type => config.counts[type] === 0)) return '至少设置 1 道题。'
  if (!Number.isInteger(config.minutes) || config.minutes < 0 || config.minutes > 600) return '考试时间须为 0–600 分钟的整数。'
  return ''
}

async function beginExam(config, ids = null) {
  const message = ids ? '' : validateConfig(config)
  if (message) { notice.value = message; return }
  if (!await canReplace('exam')) return
  const questions = ids || drawExam(filterQuestions(bank.value.questions, config.filter), config.counts)
  state.value.exam = createExam(questions, config, ids ? '原卷重做' : '模拟练习卷')
  clock.value = Date.now()
  notice.value = ''
  save()
  go('exam')
}

function chooseExam(key) {
  tick()
  const exam = state.value.exam
  if (!exam) return
  const q = examQuestion.value, choices = exam.choices[q.id] || []
  exam.choices[q.id] = q.type === 'multiple'
    ? (choices.includes(key) ? choices.filter(x => x !== key) : [...choices, key])
    : (choices.includes(key) ? [] : [key])
  save()
}

function jump(index, event) {
  tick()
  if (!state.value.exam) return
  state.value.exam.index = index
  if (examSheet.value) examSheet.value.open = false
  save()
  positionQuestion(event)
}

function toggleCheck() {
  tick()
  if (!state.value.exam) return
  const checks = state.value.exam.checks, id = examQuestion.value.id
  checks[id] = !checks[id]
  save()
}

function submitExam(expired = false) {
  if (!finishExam(state.value, questionById.value)) return
  save()
  if (expired) notice.value = '模拟时间已到，已按保存的作答自动交卷。'
  if (view.value === 'exam') go('result')
}

async function handIn() {
  tick()
  const original = state.value.exam
  if (!original) return
  const blank = original.ids.length - examAnswered.value
  if (await confirmAction({ title: '提交试卷', message: blank ? `还有 ${blank} 道题未答。交卷后统一判分。` : '交卷后统一判分。', label: '确认交卷' })) {
    tick()
    if (state.value.exam === original) submitExam()
  }
}

function tick() {
  clock.value = Date.now()
  if (bank.value && state.value.exam?.deadline && clock.value >= state.value.exam.deadline) submitExam(true)
}

function downloadFile(filename, type, text) {
  const url = URL.createObjectURL(new Blob([text], { type }))
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

function exportQuestions(pool) { downloadFile('马原筛选题单.txt', 'text/plain;charset=utf-8', `\uFEFF${questionText(pool, includeAnswers.value)}`) }
function exportProgress() { downloadFile(`马原进度-${todayKey()}.json`, 'application/json', JSON.stringify(state.value)) }

async function clearProgress() {
  if (!await confirmAction({
    title: '清除本机进度？',
    message: '将清除本浏览器的全部答题进度、错题、标记和模拟考试记录。此操作无法撤销，可先导出进度备份。',
    label: '确认清除',
    danger: true,
  })) return

  const emptyProgress = freshState()
  try { localStorage.setItem(STORAGE_KEY, JSON.stringify(emptyProgress)) }
  catch {
    storageError.value = '无法清除本机进度，请重试。'
    await go('home')
    return
  }
  state.value = emptyProgress
  storageError.value = ''
  notice.value = '本机进度已清除，可以重新开始。'
  await go('home')
}

async function importProgress(event) {
  const input = event.target, file = input.files[0]
  if (!file) return
  input.value = ''
  try {
    if (file.size > 4_000_000) throw new Error('进度文件超过 4 MB。')
    const replacement = parseProgress(await file.text(), questionById.value, bank.value.chapters.length)
    if (!await confirmAction({ title: '导入本机进度', message: '导入会替换这台设备的练习、试卷和长期记录。可以先导出当前进度。', label: '导入并替换' })) return
    state.value = replacement
    save()
    notice.value = '进度已导入。'
    tick()
  } catch { notice.value = '无法导入此进度文件，请选择从马原刷题导出的有效 JSON。' }
}

function syncCompactLayout(event) { compactLayout.value = event.matches }

onMounted(() => {
  restoreNickname()
  try { headerCollapsed.value = sessionStorage.getItem(headerKey) === 'true' }
  catch { /* Use the default header. */ }
  load()
  timer = setInterval(tick, 1000)
  compactMedia.addEventListener('change', syncCompactLayout)
  document.addEventListener('visibilitychange', tick)
  window.addEventListener('storage', syncStorage)
})
onBeforeUnmount(() => {
  controller?.abort()
  clearInterval(timer)
  compactMedia.removeEventListener('change', syncCompactLayout)
  document.removeEventListener('visibilitychange', tick)
  window.removeEventListener('storage', syncStorage)
})
</script>

<style src="../assets/marx-practice.css"></style>
