<template>
  <div class="projects-admin">
    <header class="page-head">
      <div>
        <span class="eyebrow-mini">CONTENT &amp; WORKS</span>
        <h1>作品管理</h1>
        <p class="sub">管理作品草稿、公开内容与归档记录。发布后可在作品列表查看。</p>
      </div>
      <button class="btn primary" type="button" :disabled="busy" @click="openCreate"><AppIcon name="plus" />新建作品</button>
    </header>

    <div class="toolbar">
      <div class="seg" role="group" aria-label="按状态筛选">
        <button v-for="tab in tabs" :key="tab.value" type="button" :class="{ active: statusFilter === tab.value }" @click="changeStatus(tab.value)">{{ tab.label }}</button>
      </div>
      <label class="search-box">
        <AppIcon name="search" />
        <input v-model="keyword" type="search" placeholder="搜索标题、slug 或摘要" @keyup.enter="refresh(1)" @search="refresh(1)" />
      </label>
    </div>

    <section class="panel">
      <div class="table-wrap">
        <table class="table">
          <thead>
            <tr><th>作品</th><th>状态</th><th>更新时间</th><th class="col-actions">操作</th></tr>
          </thead>
          <tbody>
            <AdminState :loading="loading" :error="error" :empty="!rows.length" :colspan="4" empty-text="当前条件下暂无作品，可调整筛选或点击“新建作品”。" @retry="refresh(list.page)" />
            <tr v-for="row in rows" :key="row.id">
              <td>
                <div class="cell-title">
                  <strong>{{ row.title }}</strong>
                  <span v-if="row.pinned" class="pin">置顶</span>
                </div>
                <p class="cell-sub">/projects/{{ row.slug }} · v{{ row.version }}</p>
                <p class="cell-sub">{{ row.summary }}</p>
              </td>
              <td><span class="status-badge" :class="'st-' + row.status">{{ statusLabel(row.status) }}</span></td>
              <td class="cell-time">{{ fmtDateTime(row.updated_at) }}</td>
              <td class="col-actions">
                <div class="row-actions">
                  <button class="btn tiny" type="button" :disabled="row.status === 'archived'" @click="openEdit(row)">编辑</button>
                  <button v-if="row.status !== 'published'" class="btn tiny primary" type="button" :disabled="row.status === 'archived' || busy" @click="transition(row, 'publish')">发布</button>
                  <button v-else class="btn tiny" type="button" :disabled="busy" @click="transition(row, 'unpublish')">撤回</button>
                  <button v-if="row.status !== 'archived'" class="btn tiny danger" type="button" :disabled="busy" @click="confirmArchive(row)">归档</button>
                  <button v-if="row.status === 'archived'" class="btn tiny" type="button" :disabled="busy" @click="transition(row, 'restore')">恢复为草稿</button>
                  <a v-if="row.status === 'published'" class="btn tiny" :href="`/projects/${row.slug}`" target="_blank" rel="noopener">查看公开页</a>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <AdminPager :page="list.page" :total-pages="totalPages" :total="data?.total || 0" :page-size="list.page_size" unit="篇" @change="refresh" />
    </section>

    <div v-if="formOpen" class="editor-mask" @click.self="closeForm">
      <article ref="editor" class="editor" role="dialog" aria-modal="true" aria-labelledby="editor-title" @keydown="editorKeydown">
        <header class="editor-head">
          <div>
            <h2 id="editor-title">{{ editing ? '编辑作品' : '新建作品草稿' }}</h2>
            <p v-if="editing" class="editor-sub">当前版本 v{{ editing.version }}，保存时会带上版本号，避免覆盖别的窗口的修改。</p>
          </div>
          <button class="btn tiny" type="button" aria-label="关闭" @click="closeForm">✕</button>
        </header>

        <div v-if="previewing" class="editor-body editor-preview"><h3>{{ form.title || '作品标题' }}</h3><p class="preview-summary">{{ form.summary }}</p><p v-for="(paragraph, index) in previewParagraphs" :key="index">{{ paragraph }}</p></div>
        <fieldset v-else class="editor-body" :disabled="saving">
          <label class="field"><span>标题 <em>*</em></span><input data-editor-autofocus v-model="form.title" maxlength="100" placeholder="例如：个人作品集静态站点" /></label>
          <label class="field"><span>链接路径（slug） <em>*</em></span><input v-model="form.slug" maxlength="100" placeholder="my-project" :disabled="Boolean(editing?.published_at)" /><small>小写字母、数字和连字符；首次发布后不可再改，撤回也会保留原路径。</small></label>
          <label class="field"><span>摘要 <em>*</em></span><textarea v-model="form.summary" rows="2" maxlength="400" placeholder="一两句话说明这个作品做了什么" /></label>
          <label class="field"><span>正文 <em>*</em></span><textarea v-model="form.body" rows="10" maxlength="30000" placeholder="支持纯文本，空行分段。" /><small>{{ form.body.length }} / 30000</small></label>
          <label class="field"><span>技术标签</span><input v-model="form.tech_stack" placeholder="Vue, FastAPI, PostgreSQL（逗号分隔，最多 12 个）" /></label>
          <div class="field-row">
            <label class="field"><span>在线预览链接</span><input v-model="form.demo_url" maxlength="1000" placeholder="https://" /></label>
            <label class="field"><span>源码链接</span><input v-model="form.source_url" maxlength="1000" placeholder="https://" /></label>
          </div>
          <div class="field-row">
            <label class="field check"><input v-model="form.pinned" type="checkbox" /><span>置顶展示</span></label>
            <label class="field"><span>排序权重</span><input v-model.number="form.sort_order" type="number" min="0" max="9999" /></label>
          </div>
          <p v-if="formError" class="error-text" role="alert">{{ formError }}</p>
        </fieldset>

        <footer class="editor-foot">
          <button class="btn preview-toggle" type="button" :disabled="saving" @click="previewing = !previewing">{{ previewing ? '继续编辑' : '预览内容' }}</button>
          <button class="btn" type="button" :disabled="saving" @click="closeForm">取消</button>
          <button class="btn primary" type="button" :disabled="saving" @click="save">{{ saving ? '保存中…' : editing ? '保存修改' : '保存草稿' }}</button>
        </footer>
      </article>
    </div>
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, onBeforeUnmount, reactive, ref, watch } from 'vue'
import { onBeforeRouteLeave } from 'vue-router'
import api from '../../api/client'
import AdminPager from '../../components/admin/AdminPager.vue'
import AdminState from '../../components/admin/AdminState.vue'
import AppIcon from '../../components/AppIcon.vue'
import { useRequest } from '../../composables/useRequest'
import { confirmAction } from '../../stores/confirm'
import { toast, errorText } from '../../stores/toast'
import { fmtDateTime } from '../../utils/format'

const tabs = [
  { value: '', label: '全部' },
  { value: 'draft', label: '草稿' },
  { value: 'published', label: '已发布' },
  { value: 'archived', label: '已归档' },
]
const statusFilter = ref('')
const keyword = ref('')
const list = reactive({ page: 1, page_size: 10, total: 0, page_size_server: 10 })

const { data, loading, error, run } = useRequest(async () => {
  const params = { page: list.page, page_size: list.page_size }
  if (statusFilter.value) params.status = statusFilter.value
  if (keyword.value.trim()) params.keyword = keyword.value.trim()
  const response = await api.get('/admin/projects', { params })
  return response.data
}, { immediate: false })

const rows = computed(() => data.value?.items || [])
const totalPages = computed(() => Math.max(1, Math.ceil((data.value?.total || 0) / (data.value?.page_size || list.page_size))))

const formOpen = ref(false)
const editing = ref(null)
const saving = ref(false)
const busy = ref(false)
const formError = ref('')
const form = reactive({ title: '', slug: '', summary: '', body: '', tech_stack: '', source_url: '', demo_url: '', pinned: false, sort_order: 0 })
const editor = ref(null), baseline = ref(''), previewing = ref(false)
const dirty = computed(() => formOpen.value && JSON.stringify(form) !== baseline.value)
const previewParagraphs = computed(() => form.body.split(/\n{2,}/).map(value => value.trim()).filter(Boolean))
let previousFocus = null, bodyOverflow = '', closing = false
watch(formOpen, async (open) => {
  if (open) {
    previousFocus = document.activeElement
    bodyOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    await nextTick()
    editor.value?.querySelector('[data-editor-autofocus]')?.focus()
  } else {
    document.body.style.overflow = bodyOverflow
    await nextTick()
    if (previousFocus?.isConnected) previousFocus.focus()
  }
})
function editorKeydown(event) {
  if (event.key === 'Escape') { event.preventDefault(); event.stopPropagation(); closeForm(); return }
  if (event.key !== 'Tab') return
  const controls = [...editor.value.querySelectorAll('button, input, textarea, a[href]')].filter(el => !el.matches(':disabled') && el.getClientRects().length)
  const first = controls[0], last = controls.at(-1)
  if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last?.focus() }
  else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first?.focus() }
}

function statusLabel(value) {
  return { draft: '草稿', published: '已发布', archived: '已归档' }[value] || value
}

function refresh(page = list.page) {
  list.page = Math.max(1, page)
  run().catch(() => {})
}

function changeStatus(value) {
  statusFilter.value = value
  refresh(1)
}

function resetForm() {
  Object.assign(form, { title: '', slug: '', summary: '', body: '', tech_stack: '', source_url: '', demo_url: '', pinned: false, sort_order: 0 })
}

function openCreate() {
  editing.value = null
  resetForm()
  formError.value = ''
  previewing.value = false
  baseline.value = JSON.stringify(form)
  formOpen.value = true
}

function openEdit(row) {
  editing.value = row
  Object.assign(form, {
    title: row.title,
    slug: row.slug,
    summary: row.summary,
    body: row.body,
    tech_stack: (row.tech_stack || []).join(', '),
    source_url: row.source_url || '',
    demo_url: row.demo_url || '',
    pinned: Boolean(row.pinned),
    sort_order: row.sort_order || 0,
  })
  formError.value = ''
  previewing.value = false
  baseline.value = JSON.stringify(form)
  formOpen.value = true
}

async function closeForm() {
  if (saving.value || closing) return
  closing = true
  try {
    if (dirty.value && !await discardChanges()) return
    formOpen.value = false
    editing.value = null
  } finally { closing = false }
}
function discardChanges() { return confirmAction({ title:'放弃未保存的作品？', message:'尚未保存的内容会丢失，可以返回继续编辑。', label:'放弃修改', danger:true }) }

function payload() {
  return {
    title: form.title.trim(),
    slug: form.slug.trim().toLowerCase(),
    summary: form.summary.trim(),
    body: form.body.trim(),
    tech_stack: form.tech_stack.split(/[,，]/).map((item) => item.trim()).filter(Boolean),
    source_url: form.source_url.trim() || null,
    demo_url: form.demo_url.trim() || null,
    pinned: Boolean(form.pinned),
    sort_order: Number(form.sort_order) || 0,
  }
}

async function save() {
  if (saving.value) return
  if (!form.title.trim() || !form.summary.trim() || !form.body.trim()) { previewing.value = false; formError.value = '请填写标题、摘要和正文'; return }
  const wasEditing = Boolean(editing.value)
  saving.value = true
  formError.value = ''
  try {
    if (editing.value) {
      await api.put(`/admin/projects/${editing.value.id}`, { ...payload(), version: editing.value.version })
      toast('已保存修改', 'success')
    } else {
      await api.post('/admin/projects', payload())
      toast('草稿已创建，确认内容后点发布', 'success')
    }
    formOpen.value = false
    editing.value = null
    refresh(wasEditing ? list.page : 1)
  } catch (err) {
    // 409 时保留弹窗与本地输入，提示刷新，不丢内容。
    formError.value = errorText(err, '保存失败，请重试')
  } finally {
    saving.value = false
  }
}

async function transition(row, action) {
  if (busy.value) return
  busy.value = true
  try {
    await api.post(`/admin/projects/${row.id}/${action}`, null, { params: { version: row.version } })
    toast({ publish:'已发布', unpublish:'已撤回为草稿', archive:'已归档', restore:'已恢复为草稿，尚未公开' }[action], 'success')
    refresh()
  } catch (err) {
    toast(errorText(err, '操作失败'), 'error')
    refresh()
  } finally {
    busy.value = false
  }
}

async function confirmArchive(row) {
  const ok = await confirmAction({ title: '归档这篇作品？', message: `「${row.title}」归档后将停止公开，可在归档列表恢复为草稿。`, label: '归档', danger:true })
  if (!ok) return
  await transition(row, 'archive')
}

function beforeUnload(event) { if (localStorage.getItem('harness_access') && (dirty.value || saving.value)) { event.preventDefault(); event.returnValue = '' } }
onMounted(() => { refresh(1); window.addEventListener('beforeunload', beforeUnload) })
onBeforeUnmount(() => { window.removeEventListener('beforeunload', beforeUnload); if (formOpen.value) document.body.style.overflow = bodyOverflow })
onBeforeRouteLeave(() => !localStorage.getItem('harness_access') ? true : saving.value ? false : dirty.value ? discardChanges() : true)
</script>

<style scoped src="../../assets/admin.css"></style>
<style scoped>
.projects-admin { max-width: 1240px; margin: auto; }
.eyebrow-mini { display: block; font-size: 9px; letter-spacing: .16em; font-weight: 650; color: var(--primary-color); margin-bottom: 10px; }
.page-head .sub { font-size: 12px; color: var(--text-muted); margin-top: 8px; }
.toolbar { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px; margin: 22px 0 14px; }
.seg { display: inline-flex; padding: 3px; gap: 2px; border: 1px solid var(--border-color); border-radius: 10px; background: var(--bg-input); }
.seg button { border: 0; background: transparent; color: var(--text-muted); font-size: 12px; padding: 6px 13px; border-radius: 8px; cursor: pointer; }
.seg button.active { background: var(--bg-card); color: var(--text-primary); box-shadow: 0 1px 2px rgba(0, 0, 0, .18); }
.cell-title { display: flex; align-items: center; gap: 8px; }
.cell-sub { margin: 4px 0 0; font-size: 11.5px; color: var(--text-muted); max-width: 460px; overflow: hidden; text-overflow: ellipsis; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; }
.cell-time { font-size: 12px; color: var(--text-secondary); white-space: nowrap; }
.pin { font-size: 10px; padding: 1px 7px; border-radius: 999px; background: color-mix(in srgb, var(--primary-color) 16%, transparent); color: var(--primary-color); }
.st-draft { color: #fbbf24; border-color: rgba(251, 191, 36, .35); }
.st-published { color: #34d399; border-color: rgba(52, 211, 153, .35); }
.st-archived { color: var(--text-muted); }
.row-actions { display: flex; flex-wrap: wrap; gap: 6px; justify-content: flex-end; }
.btn.tiny { padding: 5px 10px; font-size: 11.5px; border-radius: 7px; }
.btn.danger { color: #f87171; border-color: rgba(248, 113, 113, .35); }
.editor-mask { position: fixed; inset: 0; z-index: 60; display: grid; place-items: center; padding: 24px; background: rgba(2, 6, 23, .68); backdrop-filter: blur(3px); }
.editor { width: min(760px, 100%); max-height: calc(100vh - 48px); display: flex; flex-direction: column; border-radius: 16px; border: 1px solid var(--border-color); background: var(--bg-card); box-shadow: 0 30px 80px -30px rgba(0, 0, 0, .7); }
.editor-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 16px; padding: 20px 22px 14px; border-bottom: 1px solid var(--border-color); }
.editor-head h2 { margin: 0; font-size: 17px; }
.editor-sub { margin: 6px 0 0; font-size: 11.5px; color: var(--text-muted); }
.editor-body { padding: 18px 22px; overflow: auto; display: flex; flex-direction: column; gap: 14px; border:0; margin:0; min-width:0; }
.editor-preview p { white-space:pre-wrap; overflow-wrap:anywhere; font-size:14px; line-height:1.9; }.preview-summary { color:var(--text-secondary); }.preview-toggle { margin-right:auto; }
.field { display: flex; flex-direction: column; gap: 6px; font-size: 12px; color: var(--text-secondary); }
.field > span em { color: #f87171; font-style: normal; }
.field input, .field textarea { width: 100%; padding: 9px 11px; border-radius: 9px; border: 1px solid var(--border-color); background: var(--bg-input); color: var(--text-primary); font-size: 13px; font-family: inherit; }
.field textarea { resize: vertical; line-height: 1.7; }
.field small { color: var(--text-muted); font-size: 11px; }
.field.check { flex-direction: row; align-items: center; gap: 8px; }
.field.check input { width: auto; }
.field-row { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }
.editor-foot { display: flex; justify-content: flex-end; gap: 10px; padding: 14px 22px 18px; border-top: 1px solid var(--border-color); }
@media (max-width: 760px) { .field-row { grid-template-columns: 1fr; } .editor-mask { padding: 12px; } .cell-sub { max-width: 220px; } }
</style>
