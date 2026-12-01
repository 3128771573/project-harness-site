export const STORAGE_KEY = 'harness.marx-practice.v1'
export const TYPES = { single: '单选', multiple: '多选', judge: '判断' }
export const TYPE_KEYS = Object.keys(TYPES)
export const EMPTY_FILTER = { chapter: '', homework: '', type: '' }
export const PRESET = { counts: { single: 25, multiple: 10, judge: 5 }, points: { single: 2, multiple: 4, judge: 2 }, filter: { ...EMPTY_FILTER }, minutes: 0 }
export const HISTORY_LIMIT = 100
const DAILY_LIMIT = 10
const judgeLabels = { 对: '正确', 错: '错误' }
const dayFormat = new Intl.DateTimeFormat('sv-SE', { timeZone: 'Asia/Shanghai', year: 'numeric', month: '2-digit', day: '2-digit' })

export function freshState() {
  return { schema: 1, records: {}, practice: null, daily: null, exam: null, history: [] }
}

export function filterQuestions(questions, { chapter, homework, type }, predicate = () => true) {
  return questions.filter(q => (chapter === '' || q.chapter === Number(chapter)) &&
    (!homework || q.homework.includes(Number(homework))) && (!type || q.type === type) && predicate(q))
}

export function shuffle(list, random = Math.random) {
  const result = [...list]
  for (let i = result.length - 1; i > 0; i--) {
    const j = Math.floor(random() * (i + 1))
    ;[result[i], result[j]] = [result[j], result[i]]
  }
  return result
}

export function todayKey(now = new Date()) {
  const parts = dayFormat.formatToParts(now)
  return ['year', 'month', 'day'].map(key => parts.find(p => p.type === key).value).join('-')
}

export function dailyGroups(bank, records) {
  const groups = { priority: [], fresh: [], seen: [] }
  for (const { id } of bank) {
    const record = records[id]
    const group = record?.pending || record?.guess ? 'priority' : record?.attempts ? 'seen' : 'fresh'
    groups[group].push(id)
  }
  return groups
}

export function dailyCounts({ priority, fresh, seen }) {
  const prioritized = Math.min(DAILY_LIMIT, priority.length)
  const newCount = Math.min(DAILY_LIMIT - prioritized, fresh.length)
  return { review: prioritized + Math.min(DAILY_LIMIT - prioritized - newCount, seen.length), fresh: newCount }
}

export function drawDaily({ priority, fresh, seen }, random) {
  const ids = [...shuffle(priority, random), ...shuffle(fresh, random), ...shuffle(seen, random)].slice(0, DAILY_LIMIT)
  const newIds = new Set(fresh)
  return { ids, reviewIds: ids.filter(id => !newIds.has(id)) }
}

export function createSession(ids, label, now = Date.now()) {
  return { ids: [...ids], label, startedAt: now, index: 0, choices: {}, results: {}, done: false }
}

export function drawExam(pool, counts, random) {
  return TYPE_KEYS.flatMap(key => shuffle(pool.filter(q => q.type === key), random).slice(0, counts[key]).map(q => q.id))
}

function matches(choices, answer) {
  return choices.length === answer.length && choices.every(option => answer.includes(option))
}

export function getRecord(state, id) {
  if (!state.records[id]) state.records[id] = { attempts: 0, wrong: 0, first: null, pending: false, guess: false, marked: false }
  return state.records[id]
}

function recordResult(state, id, correct) {
  const record = getRecord(state, id)
  if (!record.attempts) record.first = correct
  record.attempts++
  if (!correct) record.wrong++
  record.pending = !correct
  if (correct) record.guess = false
}

export function submitPractice(state, session, question) {
  const id = question.id
  const choices = session.choices[id] || []
  if (!choices.length || Object.hasOwn(session.results, id) || session.done) return false
  const correct = matches(choices, question.answer)
  session.results[id] = correct
  recordResult(state, id, correct)
  return true
}

export function createExam(ids, config, label, now = Date.now()) {
  return {
    ...createSession(ids, label, now),
    config: { counts: { ...config.counts }, points: { ...config.points }, filter: { ...config.filter }, minutes: config.minutes },
    checks: {}, deadline: config.minutes ? now + config.minutes * 60_000 : null,
  }
}

export function finishExam(state, bank, now = Date.now()) {
  const exam = state.exam
  if (!exam || exam.done) return null
  for (const id of exam.ids) {
    const question = bank[id]
    const correct = matches(exam.choices[id] || [], question.answer)
    exam.results[id] = correct
    recordResult(state, id, correct)
  }
  exam.done = true
  exam.finishedAt = now
  // Copy the result before the active slot is released.
  const result = JSON.parse(JSON.stringify(exam))
  state.history.unshift(result)
  state.history.length = Math.min(state.history.length, HISTORY_LIMIT)
  state.exam = null
  return result
}

export function examSummary(exam, bank) {
  const types = Object.fromEntries(TYPE_KEYS.map(key => [key, { right: 0, total: 0, score: 0, maximum: 0 }]))
  const chapters = {}
  const wrong = []
  for (const id of exam.ids) {
    const { type, chapter } = bank[id]
    const bucket = types[type]
    const topic = chapters[chapter] ||= { right: 0, total: 0 }
    bucket.total++
    bucket.maximum += exam.config.points[type]
    topic.total++
    if (exam.results[id]) {
      bucket.right++
      topic.right++
      bucket.score += exam.config.points[type]
    } else wrong.push(id)
  }
  return { types, chapters, wrong,
    score: Object.values(types).reduce((sum, t) => sum + t.score, 0),
    maximum: Object.values(types).reduce((sum, t) => sum + t.maximum, 0) }
}

const validObject = value => value && typeof value === 'object' && !Array.isArray(value)
const integer = (value, min, max) => Number.isInteger(value) && value >= min && value <= max

// Protect both restored local state and incoming progress files from malformed data.
export function parseProgress(raw, bank, chapterCount) {
  if (typeof raw !== 'string' || raw.length > 4_000_000) throw new Error('进度文件过大或为空。')
  const s = JSON.parse(raw)
  const fail = () => { throw new Error('进度格式不正确，现有记录未变更。') }
  const count = Object.keys(bank).length
  const validTime = value => integer(value, 1, 8_640_000_000_000_000)
  if (s?.schema !== 1 || !validObject(s.records) || !Array.isArray(s.history) || s.history.length > HISTORY_LIMIT) fail()
  for (const [id, r] of Object.entries(s.records)) {
    if (!Object.hasOwn(bank, id) || !validObject(r) || !integer(r.attempts, 0, 1_000_000) ||
      !integer(r.wrong, 0, r.attempts) || (r.attempts ? typeof r.first !== 'boolean' : r.first !== null) ||
      !['pending', 'guess', 'marked'].every(key => typeof r[key] === 'boolean')) fail()
  }
  function check(session, exam = false, finished = false) {
    if (!validObject(session) || !Array.isArray(session.ids) || !session.ids.length || session.ids.length > count ||
      new Set(session.ids).size !== session.ids.length || !session.ids.every(id => typeof id === 'string' && Object.hasOwn(bank, id)) ||
      !integer(session.index, 0, session.ids.length - 1) || typeof session.label !== 'string' || session.label.length > 120 ||
      !validTime(session.startedAt) || !validObject(session.choices) || !validObject(session.results) || typeof session.done !== 'boolean') fail()
    const ids = new Set(session.ids)
    for (const [id, choices] of Object.entries(session.choices)) {
      if (!ids.has(id) || !Array.isArray(choices) || new Set(choices).size !== choices.length ||
        choices.length > (bank[id].type === 'multiple' ? 4 : 1) || !choices.every(key => typeof key === 'string' && Object.hasOwn(bank[id].options, key))) fail()
    }
    for (const [id, result] of Object.entries(session.results)) {
      if (!ids.has(id) || typeof result !== 'boolean' || !s.records[id]?.attempts || (!exam && !session.choices[id]?.length)) fail()
    }
    if (session.done && Object.keys(session.results).length !== ids.size) fail()
    if (!exam) return
    const { config } = session
    if (!validObject(config) || !validObject(config.counts) || !validObject(config.points) || !validObject(config.filter) ||
      !integer(config.minutes, 0, 600) || session.done !== finished ||
      (config.minutes ? session.deadline !== session.startedAt + config.minutes * 60_000 : session.deadline !== null) ||
      (!finished && Object.keys(session.results).length) || (finished && !validTime(session.finishedAt))) fail()
    if (!['chapter', 'homework', 'type'].every(key => typeof config.filter[key] === 'string') ||
      (config.filter.chapter !== '' && !Array.from({ length: chapterCount }, (_, i) => String(i)).includes(config.filter.chapter)) ||
      (config.filter.homework !== '' && !Array.from({ length: 12 }, (_, i) => String(i + 1)).includes(config.filter.homework)) || config.filter.type !== '') fail()
    if (!TYPE_KEYS.every(key => integer(config.points[key], 1, 100) &&
      config.counts[key] === session.ids.filter(id => bank[id].type === key).length)) fail()
    if (!validObject(session.checks) || !Object.entries(session.checks).every(([id, value]) => ids.has(id) && typeof value === 'boolean')) fail()
  }
  if (s.practice !== null) check(s.practice)
  if (s.daily !== null) {
    check(s.daily)
    const { ids, day, reviewIds } = s.daily
    if (ids.length > DAILY_LIMIT || typeof day !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(day)) fail()
    if (reviewIds !== undefined && (!Array.isArray(reviewIds) || reviewIds.length > ids.length ||
      new Set(reviewIds).size !== reviewIds.length || !reviewIds.every(id => ids.includes(id)))) fail()
  }
  if (s.exam !== null) check(s.exam, true)
  for (const exam of s.history) check(exam, true, true)
  return s
}

export function answerLabel(question) {
  return question.type === 'judge' ? optionText(question, question.answer[0]) : question.answer.join('、')
}

export function optionText(question, key) {
  const text = question.options[key]
  return question.type === 'judge' ? judgeLabels[text] || text : text
}

export function questionText(questions, withAnswers) {
  return questions.map(q => [
    `${q.id} ${TYPES[q.type]}  ${q.stem}`,
    ...Object.entries(q.options).map(([key, value]) => `${key}. ${value}`),
    ...(withAnswers ? [`参考答案：${answerLabel(q)}`, ...(q.explanation ? [q.explanation] : [])] : []),
  ].join('\n')).join('\n\n')
}
