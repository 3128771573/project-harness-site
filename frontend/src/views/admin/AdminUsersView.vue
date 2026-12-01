<template>
  <div class="accounts-page">
    <header class="page-head account-page-head">
      <div><h1>用户管理</h1><p class="sub">创建账号、调整权限、重置密码与管理启用状态。</p></div>
      <button class="btn primary create-account" @click="openCreate"><span aria-hidden="true">＋</span>新建用户</button>
    </header>
    <section class="account-directory" aria-label="账号列表">
      <div class="directory-heading"><div><span class="directory-icon"><AppIcon name="users" /></span><h2>全部账号</h2><span class="account-count">{{ data ? total : '—' }}</span></div><span class="directory-note"><AppIcon name="lock" />仅管理员可创建</span></div>
      <div class="directory-toolbar"><form class="account-search" role="search" @submit.prevent="search"><AppIcon name="search" /><input v-model.trim="keyword" aria-label="搜索账号" maxlength="64" placeholder="搜索用户名或邮箱…" /><button v-if="keyword" type="button" aria-label="清空搜索" @click="clearSearch"><AppIcon name="close" /></button><button type="submit" class="search-submit" :disabled="refreshing">搜索</button></form><button class="directory-refresh" :disabled="refreshing" aria-label="刷新账号列表" @click="reload"><AppIcon name="refresh" :class="{ spinning: refreshing }" /></button></div>
      <p v-if="data?.keyword" class="search-caption">“{{ data.keyword }}” 的搜索结果 <button :disabled="refreshing" @click="clearSearch">查看全部</button></p>
      <div class="account-table-scroll"><table class="account-table"><thead><tr><th>账号</th><th>访问权限</th><th>状态</th><th>加入时间</th><th><span class="sr-only">操作</span></th></tr></thead><tbody :aria-busy="refreshing">
        <AdminState :loading="loading" :error="error" :empty="!loading && !error && items.length === 0" :colspan="5" :empty-text="appliedKeyword ? '没有匹配的账号，请修改关键词或清空搜索。' : '暂无账号，点击“新建用户”添加。'" @retry="reload" />
        <tr v-for="u in items" :key="u.uid" :class="{ 'current-account-row': u.uid === me?.uid }"><td data-label="账号"><div class="account-identity"><span class="directory-avatar" :class="roleClass(u.role)">{{ initial(u.username) }}</span><div class="identity-copy"><div><b>{{ u.username }}</b><span v-if="u.uid === me?.uid" class="self-tag">你</span></div><small>{{ u.email || '使用用户名登录' }}</small></div></div></td><td data-label="访问权限"><span class="account-role" :class="roleClass(u.role)"><AppIcon :name="u.role === 'user' ? 'user' : 'shield'" />{{ roleLabel(u.role) }}</span></td><td data-label="状态"><span class="account-status" :class="{ inactive:!u.is_active }"><i></i>{{ u.is_active ? '已启用' : '已停用' }}</span></td><td data-label="加入时间" class="account-date">{{ fmtDate(u.created_time) }}</td><td class="account-row-action"><button class="manage-account" :aria-label="`管理账号 ${u.username}`" @click="openManagement(u)">管理<AppIcon name="chevron" /></button></td></tr>
      </tbody></table></div>
      <div class="directory-footer"><span v-if="updatedAt" class="directory-updated">更新于 {{ fmtTimeShort(updatedAt) }}</span><AdminPager :busy="refreshing" :page="data?.page || 1" :total-pages="totalPages" :total="total" :page-size="pageSize" unit="个账号" @change="go" /></div>
    </section>
    <p class="accounts-footnote"><AppIcon name="shield" />停用账号、重置密码和调整权限均需确认；相关操作会记录在审计日志中。</p>

    <dialog ref="managementDialog" class="account-drawer" aria-labelledby="account-management-title" @close="selected = null" @cancel="rowBusy && $event.preventDefault()">
      <template v-if="selectedUser"><header class="drawer-heading"><span>账号详情</span><button class="icon-close" aria-label="关闭账号详情" :disabled="!!rowBusy" @click="managementDialog.close()"><AppIcon name="close" /></button></header><div class="drawer-profile"><span class="directory-avatar large" :class="roleClass(selectedUser.role)">{{ initial(selectedUser.username) }}</span><h2 id="account-management-title">{{ selectedUser.username }}</h2><span class="account-role" :class="roleClass(selectedUser.role)">{{ roleLabel(selectedUser.role) }}</span></div><dl class="account-details"><div><dt>账号状态</dt><dd><span class="account-status" :class="{inactive:!selectedUser.is_active}"><i></i>{{ selectedUser.is_active ? '已启用' : '已停用' }}</span></dd></div><div><dt>加入时间</dt><dd>{{ fmtDateTime(selectedUser.created_time) }}</dd></div><div><dt>邮箱</dt><dd>{{ selectedUser.email || '未设置' }}</dd></div><div><dt>账号 ID</dt><dd class="account-id">{{ selectedUser.uid }}</dd></div></dl>
      <router-link v-if="account.isSuperAdmin && selectedUser.role !== 'super_admin'" class="manage-account" :to="{path:'/admin/maintenance',query:{uid:selectedUser.uid,name:selectedUser.username}}">维护与访问限制 →</router-link><template v-if="canManage(selectedUser)"><section class="drawer-section"><h3>访问权限</h3><p>{{ roleDescription(selectedUser.role) }}</p><label class="field"><span class="sr-only">修改访问权限</span><select aria-label="修改访问权限" :value="selectedUser.role || 'user'" :disabled="!!rowBusy" @change="changeRole(selectedUser,$event)"><option value="user">普通用户</option><option v-if="isSuperAdmin" value="admin">管理员</option><option v-if="isSuperAdmin" value="super_admin">超级管理员</option></select></label></section><section class="drawer-section"><h3>密码与登录</h3><p>设置新密码后，该账号的登录会话和通行密钥将失效。</p><button class="drawer-action" :disabled="!!rowBusy" @click="openReset(selectedUser)"><AppIcon name="lock" />重置密码<AppIcon name="chevron" /></button></section><section class="drawer-section status-section"><h3>{{ selectedUser.is_active ? '停用账号' : '启用账号' }}</h3><p>{{ selectedUser.is_active ? '停用后无法继续访问个人空间，账号资料会保留。' : '重新启用后，可以使用原有账号和密码登录。' }}</p><button class="drawer-action" :class="{ danger:selectedUser.is_active }" :disabled="!!rowBusy" @click="toggleStatus(selectedUser)"><AppIcon name="logout" />{{ selectedUser.is_active ? '停用账号' : '启用账号' }}<AppIcon name="chevron" /></button></section></template>
      <div v-else class="drawer-readonly"><AppIcon name="shield" /><p>{{ selectedUser.uid === me?.uid ? '这是你正在使用的账号。个人资料和密码可以在账号设置中修改。' : '这个账号需要超级管理员管理。' }}</p><router-link v-if="selectedUser.uid === me?.uid" to="/settings" @click="managementDialog.close()">前往账号设置 →</router-link></div></template>
    </dialog>

    <dialog ref="accountDialog" class="account-dialog" aria-labelledby="account-form-title" @close="clearDialog" @cancel="saving && $event.preventDefault()">
      <div class="dialog-head"><span class="dialog-symbol" :class="{ success:result }"><AppIcon :name="result ? 'check' : resetTarget ? 'lock' : 'user'" /></span><button type="button" class="icon-close" aria-label="关闭" :disabled="saving" @click="accountDialog.close()"><AppIcon name="close" /></button></div><h2 id="account-form-title">{{ result ? '操作成功' : (resetTarget ? '重置密码' : '新建账号') }}</h2><p class="dialog-description">{{ result ? '请保存以下登录信息，关闭后无法再次查看密码。' : resetTarget ? `为 ${resetTarget.username} 设置新密码，原有登录会话和通行密钥将失效。` : '填写登录信息并设置账号权限。' }}</p>
      <template v-if="result"><div class="credentials-card"><span class="credential-label">用户名</span><b class="credential-name">{{ result.username }}</b><label class="field"><span>{{ resetTarget ? '新密码' : '初始密码' }}</span><input :value="result.password" readonly autocomplete="off" /></label></div><p class="credential-reminder"><AppIcon name="lock" />本次密码只在这里显示，关闭后无法再次查看。</p><button class="btn primary full-width" @click="copyCredentials"><AppIcon name="copy" />复制账号和密码</button><p v-if="copyMessage" class="copy-message" role="status">{{ copyMessage }}</p></template>
      <form v-else class="account-form" @submit.prevent="submitAccount"><fieldset :disabled="saving" class="account-fieldset"><div v-if="!resetTarget" class="account-form-grid"><label class="field"><span>用户名</span><input aria-label="用户名" v-model.trim="form.username" required minlength="3" maxlength="32" pattern="[a-zA-Z0-9_]+" autocomplete="off" placeholder="例如 alex" /><small>3–32 位字母、数字或下划线</small></label><label class="field"><span>昵称 <em>选填</em></span><input aria-label="昵称（选填）" v-model.trim="form.nickname" maxlength="64" placeholder="选填，用于页面显示" /></label></div><div class="password-field"><label class="field"><span>{{ resetTarget ? '新密码' : '初始密码' }}</span><span class="password-input"><input :aria-label="resetTarget ? '新密码' : '初始密码'" v-model="form.password" :type="showPassword ? 'text' : 'password'" required minlength="8" maxlength="72" autocomplete="new-password" placeholder="至少 8 位，包含 3 类字符" /><button type="button" :aria-label="showPassword ? '隐藏密码' : '显示密码'" :aria-pressed="showPassword" @click="showPassword = !showPassword">{{ showPassword ? '隐藏' : '显示' }}</button></span></label><div class="password-hint"><small>至少 8 位，包含大小写、数字、符号中的 3 类</small><button type="button" @click="form.password = generatePassword()"><AppIcon name="refresh" />随机生成密码</button></div></div><label v-if="!resetTarget" class="field access-field"><span>访问权限</span><select aria-label="访问权限" v-model="form.role"><option value="user">普通用户</option><option v-if="isSuperAdmin" value="admin">管理员</option><option v-if="isSuperAdmin" value="super_admin">超级管理员</option></select><small>{{ roleDescription(form.role) }}</small></label></fieldset><p v-if="formError" class="error-text" role="alert">{{ formError }}</p><div class="account-form-footer"><button type="button" class="btn" :disabled="saving" @click="accountDialog.close()">取消</button><button type="submit" class="btn primary" :disabled="saving">{{ saving ? '保存中…' : (resetTarget ? '重置密码' : '创建账号') }}<AppIcon name="arrow" /></button></div></form>
    </dialog>
  </div>
</template>

<script setup>
import { computed, reactive, ref } from 'vue'
import api from '../../api/client'
import AdminState from '../../components/admin/AdminState.vue'
import AdminPager from '../../components/admin/AdminPager.vue'
import AppIcon from '../../components/AppIcon.vue'
import { useAccountStore } from '../../stores/account'
import { useRequest } from '../../composables/useRequest'
import { toast, errorText } from '../../stores/toast'
import { confirmAction } from '../../stores/confirm'
import { fmtDate, fmtDateTime, fmtTimeShort, initial, roleClass, roleLabel } from '../../utils/format'

const page = ref(1)
const pageSize = 10
const keyword = ref('')
const appliedKeyword = ref('')
const rowBusy = ref('')

const account = useAccountStore()
const me = computed(() => account.user)
const isSuperAdmin = computed(() => me.value?.role === 'super_admin')

const { data, loading, refreshing, error, updatedAt, run } = useRequest(async () => {
  const requestedPage = page.value, requestedKeyword = appliedKeyword.value
  const { data: payload } = await api.get('/admin/users', {
    params: { page: requestedPage, page_size: pageSize, keyword: requestedKeyword || undefined },
  })
  return { ...payload, page: requestedPage, keyword: requestedKeyword }
})

const items = computed(() => data.value?.items ?? [])
const total = computed(() => data.value?.total ?? 0)
const totalPages = computed(() => Math.max(1, Math.ceil(total.value / pageSize)))

function go(p) {
  if (refreshing.value) return
  page.value = Math.min(Math.max(1, p), totalPages.value)
  run().catch(() => {})
}

function reload() {
  return run().catch(() => {})
}
function search() { if (refreshing.value) return; appliedKeyword.value = keyword.value; page.value = 1; return reload() }
function clearSearch() { if (refreshing.value) return; keyword.value = ''; return search() }

const managementDialog = ref(null), selected = ref(null)
const selectedUser = computed(() => items.value.find(u => u.uid === selected.value?.uid) || selected.value)
function openManagement(user) { selected.value = user; managementDialog.value.showModal() }
function roleDescription(role) { return { user:'使用自己的个人空间，管理个人资料和登录设备。',admin:'管理普通账号，查看网站运行状态和记录。',super_admin:'管理全部账号、管理员权限和站点设置。' }[role] || '未设置访问权限。' }

function canManage(user) {
  return user.uid !== me.value?.uid && (isSuperAdmin.value || user.role === 'user')
}

/* ---------- 新建 / 重置密码弹窗 ---------- */
const accountDialog = ref(null)
const resetTarget = ref(null)
const form = reactive({ username: '', nickname: '', password: '', role: 'user' })
const formError = ref('')
const result = ref(null)
const copyMessage = ref('')
const saving = ref(false)
const showPassword = ref(false)

function generatePassword() {
  const groups = ['ABCDEFGHJKLMNPQRSTUVWXYZ', 'abcdefghijkmnopqrstuvwxyz', '23456789', '!@#$%&*?']
  const pick = (chars) => chars[crypto.getRandomValues(new Uint32Array(1))[0] % chars.length]
  const chars = groups.map(pick)
  while (chars.length < 18) chars.push(pick(groups.join('')))
  for (let i = chars.length - 1; i > 0; i--) {
    const j = crypto.getRandomValues(new Uint32Array(1))[0] % (i + 1)
    ;[chars[i], chars[j]] = [chars[j], chars[i]]
  }
  return chars.join('')
}

function clearDialog() {
  Object.assign(form, { username: '', nickname: '', password: '', role: 'user' })
  formError.value = ''
  result.value = null
  resetTarget.value = null
  copyMessage.value = ''
  showPassword.value = false
}

function openCreate() {
  clearDialog()
  accountDialog.value.showModal()
}

function openReset(user) {
  clearDialog()
  resetTarget.value = user
  managementDialog.value.close()
  accountDialog.value.showModal()
}

async function submitAccount() {
  if(saving.value) return
  saving.value = true
  formError.value = ''
  const submitted = { ...form }
  try {
    let username = submitted.username
    if (resetTarget.value) {
      username = resetTarget.value.username
      await api.post(`/admin/users/${resetTarget.value.uid}/reset-password`, { new_password: submitted.password })
    } else {
      const response = await api.post('/admin/users', { ...submitted, nickname: submitted.nickname || null })
      username = response.data.username
    }
    result.value = { username, password: submitted.password }
    toast(resetTarget.value ? '密码已重置' : '账号已创建', 'success')
    form.password = ''
    page.value = 1
    await reload()
  } catch (e) {
    formError.value = errorText(e, '保存失败，请重试')
  } finally {
    saving.value = false
  }
}

async function copyCredentials() {
  try {
    await navigator.clipboard.writeText(`用户名：${result.value.username}\n密码：${result.value.password}`)
    copyMessage.value = '已复制'
  } catch {
    copyMessage.value = '无法自动复制，请手动保存'
  }
}

/* ---------- 行内操作 ---------- */
async function toggleStatus(u) {
  if(rowBusy.value) return
  const next = !u.is_active
  if(!await confirmAction({title:next ? '启用这个账号？' : '停用这个账号？',message:next ? `${u.username} 将可以重新登录。` : `${u.username} 将无法继续访问个人空间。你可以随时重新启用。`,label:next ? '启用账号' : '停用账号',danger:!next})) return
  rowBusy.value = u.uid
  try { const {data:payload} = await api.patch(`/admin/users/${u.uid}/status`,{is_active:next}); Object.assign(u,payload); toast(next ? '账号已启用' : '账号已停用','success') }
  catch(e) { toast(errorText(e,'操作失败'),'error') }
  finally { rowBusy.value = '' }
}
async function changeRole(u,event) {
  const role = event.target.value
  event.target.value = u.role
  if(role === u.role || rowBusy.value) return
  const labels = {user:'普通用户',admin:'管理员',super_admin:'超级管理员'}
  if(!await confirmAction({title:'修改账号权限？',message:`将 ${u.username} 从${labels[u.role]}调整为${labels[role]}。这会改变该账号可访问的功能。`,label:'确认修改',danger:role !== 'user'})) return
  rowBusy.value = u.uid
  try { const {data:payload} = await api.patch(`/admin/users/${u.uid}/role`,{role}); Object.assign(u,payload); toast('账号权限已更新','success') }
  catch(e) { toast(errorText(e,'权限修改失败'),'error') }
  finally { rowBusy.value = '' }
}

</script>

<style scoped src="../../assets/admin.css"></style>

<style scoped src="../../assets/accounts.css"></style>
