<template>
  <WorkspaceLayout>
    <header class="space-heading"><div><h1>账号设置</h1><p>管理个人资料、账号安全和外观偏好。</p></div></header>
    <nav class="settings-tabs" role="tablist" aria-label="账号设置分区"><button v-for="(item, index) in tabs" :id="`tab-${item.id}`" :key="item.id" role="tab" :aria-selected="tab === item.id" :aria-controls="`panel-${item.id}`" :tabindex="tab === item.id ? 0 : -1" :class="{ active:tab === item.id }" @click="selectTab(item.id)" @keydown.right.prevent="focusTab(index + 1)" @keydown.left.prevent="focusTab(index - 1)">{{ item.label }}</button></nav>
    <p v-if="loadError" class="space-notice error" role="alert">{{ loadError }}<button @click="loadProfile">重新加载</button></p>
    <section v-if="tab === 'profile'" id="panel-profile" role="tabpanel" aria-labelledby="tab-profile" class="settings-grid">
      <div class="space-card"><div class="section-top"><div><h2>个人资料</h2><p class="section-description">在个人空间中展示的名字和介绍。</p></div><span v-if="dirty" class="space-badge">有未保存的修改</span></div>
        <div class="avatar-editor"><img v-if="account.user?.avatar" :src="account.user.avatar" @error="useAvatarFallback" class="profile-avatar" alt="当前头像" /><span v-else class="profile-avatar placeholder">{{ initial(account.name) }}</span><div><input ref="fileInput" class="visually-hidden" type="file" accept="image/jpeg,image/png,image/webp,image/gif" aria-label="选择头像图片" @change="uploadAvatar" /><button class="space-button" :disabled="uploading || loading || saving" @click="fileInput.click()">{{ uploading ? '正在上传…' : '更换头像' }}</button><button v-if="account.user?.avatar" class="avatar-remove" :disabled="uploading || loading || saving" @click="removeAvatar">移除</button><p class="field-hint">JPG、PNG、WebP 或 GIF，最大 2 MB。</p></div></div>
        <form class="form-stack" @submit.prevent="saveProfile"><label class="form-field">用户名<input :value="account.user?.username || ''" disabled /><span class="field-hint">用户名由管理员分配。</span></label><label class="form-field">显示名称<input v-model="profile.nickname" maxlength="64" :disabled="loading" placeholder="输入显示名称" autocomplete="nickname" /></label><label class="form-field">个人介绍<textarea v-model="profile.bio" maxlength="2000" :disabled="loading" placeholder="输入个人介绍（选填）"></textarea><span class="field-hint bio-count">{{ profile.bio.length }} / 2000</span></label><div class="form-actions"><span v-if="savedAt">上次保存 {{ fmtTimeShort(savedAt) }}</span><button type="button" class="space-button" :disabled="!dirty || saving" @click="hydrate">撤销修改</button><button type="submit" class="space-button primary" :disabled="saving || uploading || loading || !dirty">{{ saving ? '保存中…' : '保存资料' }}</button></div></form>
      </div><aside class="settings-copy"><h2>资料说明</h2><p>显示名称和个人介绍只用于账号空间。修改这些信息不会改变你的登录用户名。</p><p class="aside-detail">加入于 {{ fmtDate(account.user?.created_time) }}<br />{{ account.roleLabel }}</p></aside>
    </section>
    <section v-else-if="tab === 'security'" id="panel-security" role="tabpanel" aria-labelledby="tab-security" class="settings-grid"><div class="space-card"><div class="section-top"><div><h2>修改密码</h2><p class="section-description">使用一个未在其他网站使用的密码。</p></div><AppIcon class="section-icon" name="shield" /></div><form class="form-stack" @submit.prevent="changePassword"><label class="form-field">当前密码<input v-model="password.old" :type="showPassword ? 'text' : 'password'" required autocomplete="current-password" /></label><label class="form-field">新密码<input v-model="password.next" :type="showPassword ? 'text' : 'password'" required autocomplete="new-password" maxlength="128" /></label><ul class="password-rules"><li :class="{ passed:password.next.length >= 8 }">至少 8 位字符</li><li :class="{ passed:passwordClasses >= 3 }">大小写字母、数字、符号中至少三类</li><li :class="{ passed:password.next && passwordBytes <= 72 }">长度不超过 72 个字节</li></ul><label class="form-field">确认新密码<input v-model="password.confirm" :type="showPassword ? 'text' : 'password'" required autocomplete="new-password" maxlength="128" /></label><label class="checkbox-field"><input v-model="showPassword" type="checkbox" />显示密码</label><p v-if="passwordError" class="space-notice error" role="alert">{{ passwordError }}</p><div class="form-actions"><span>修改成功后需要重新登录。</span><button type="submit" class="space-button primary" :disabled="passwordSaving">{{ passwordSaving ? '正在修改…' : '更新密码' }}</button></div></form></div><aside class="settings-copy"><h2>密码更新须知</h2><p>密码更新后，当前设备和其他设备的旧登录凭证都会失效。请确认已妥善保存新密码。</p><router-link to="/settings?tab=devices" class="space-text-link aside-detail">查看登录设备 →</router-link></aside></section>
    <section v-else-if="tab === 'devices'" id="panel-devices" role="tabpanel" aria-labelledby="tab-devices"><AccountSessionsPanel /></section>
    <section v-else id="panel-appearance" role="tabpanel" aria-labelledby="tab-appearance" class="settings-grid"><div class="space-card"><div class="section-top"><div><h2>外观偏好</h2><p class="section-description">选择网站主题。</p></div></div><div class="appearance-options"><button v-for="option in themes" :key="option.id" class="appearance-option" :class="{ chosen:theme.theme === option.id }" :aria-pressed="theme.theme === option.id" @click="theme.setTheme(option.id)"><span class="appearance-preview" :class="option.id"><i></i><span><b></b><b></b><b></b></span></span><span class="appearance-label">{{ option.label }}<AppIcon v-if="theme.theme === option.id" name="check" /></span></button></div><p class="field-hint">偏好会保存在当前浏览器，并应用到整个网站。</p></div><aside class="settings-copy"><h2>跟随系统</h2><p>选择“跟随系统”后，网站会随设备的浅色、深色设置自动切换。</p></aside></section>
  </WorkspaceLayout>
</template>
<script setup>
import { useAvatarFallback } from '../utils/avatarFallback'
import { computed, onMounted, reactive, ref, watch, nextTick } from 'vue'
import { onBeforeRouteLeave, useRoute, useRouter } from 'vue-router'
import WorkspaceLayout from '../layouts/WorkspaceLayout.vue'
import AppIcon from '../components/AppIcon.vue'
import { useAccountStore } from '../stores/account'
import { useThemeStore } from '../stores/theme'
import { confirmAction } from '../stores/confirm'
import { toast, errorText } from '../stores/toast'
import { fmtDate, fmtTimeShort, initial } from '../utils/format'
import { logoutSession } from '../utils/session'
import api from '../api/client'
import AccountSessionsPanel from '../components/AccountSessionsPanel.vue'
const account = useAccountStore(), theme = useThemeStore(), route = useRoute(), router = useRouter()
const tabs = [{id:'profile',label:'个人资料'},{id:'security',label:'密码安全'},{id:'devices',label:'设备与记录'},{id:'appearance',label:'外观偏好'}]
const themes = [{id:'light',label:'浅色'},{id:'dark',label:'深色'},{id:'system',label:'跟随系统'}]
const tab = computed(() => tabs.some(t => t.id === route.query.tab) ? route.query.tab : 'profile')
const profile = reactive({nickname:'',bio:''}), baseline = ref(''), saving = ref(false), loading = ref(true), loadError = ref(''), savedAt = ref(null), uploading = ref(false), fileInput = ref(null)
const dirty = computed(() => baseline.value && JSON.stringify(profile) !== baseline.value)
function hydrate() { profile.nickname = account.user?.nickname || ''; profile.bio = account.user?.bio || ''; baseline.value = JSON.stringify(profile) }
async function loadProfile() { loading.value = true; loadError.value = ''; try { await account.load(); hydrate() } catch(e) { loadError.value = errorText(e,'资料加载失败，请重试') } finally { loading.value = false } }
function selectTab(id) { return router.replace({ path:'/settings', query:{tab:id} }) }
async function focusTab(index) { const next = tabs[(index+tabs.length)%tabs.length].id; await selectTab(next); await nextTick(); document.getElementById(`tab-${next}`)?.focus() }
async function saveProfile() {
  if (saving.value || uploading.value || loading.value || !dirty.value) return
  const submitted = JSON.stringify(profile)
  const payload = { nickname:profile.nickname.trim() || null, bio:profile.bio.trim() || null }
  saving.value = true
  try {
    const { data } = await api.put('/user/profile', payload)
    account.update(data)
    // A slow save must not replace edits made after the submit button was pressed.
    if (JSON.stringify(profile) === submitted) hydrate()
    else baseline.value = JSON.stringify({ nickname:data.nickname || '', bio:data.bio || '' })
    savedAt.value = new Date()
    toast(dirty.value ? '已保存提交的资料，新增修改仍待保存' : '个人资料已保存', 'success')
  } catch (e) { toast(errorText(e, '保存失败，请重试'), 'error') }
  finally { saving.value = false }
}
async function uploadAvatar(event) { const file = event.target.files?.[0]; event.target.value = ''; if(!file || uploading.value || saving.value || loading.value) return; if(!['image/jpeg','image/png','image/webp','image/gif'].includes(file.type) || file.size > 2*1024*1024) { toast('请选择 2 MB 以内的 JPG、PNG、WebP 或 GIF 图片','error'); return } uploading.value = true; try { const body = new FormData(); body.append('file',file); account.update((await api.post('/user/avatar',body)).data); toast('头像已更新','success') } catch(e) { toast(errorText(e,'头像上传失败'),'error') } finally { uploading.value = false } }
async function removeAvatar() { if(uploading.value || saving.value || loading.value) return; uploading.value = true; try { account.update((await api.put('/user/profile',{avatar:null})).data); toast('头像已移除','success') } catch(e) { toast(errorText(e),'error') } finally { uploading.value = false } }
const password = reactive({old:'',next:'',confirm:''}), passwordSaving = ref(false), passwordError = ref(''), showPassword = ref(false)
const passwordClasses = computed(() => [/[a-z]/,/[A-Z]/,/\d/,/[^a-zA-Z0-9]/].filter(rule => rule.test(password.next)).length)
const passwordBytes = computed(() => new TextEncoder().encode(password.next).length)
async function changePassword() {
  if(passwordSaving.value) return
  passwordError.value = ''
  if(password.next !== password.confirm) { passwordError.value = '两次输入的新密码不一致'; return }
  if(password.next.length < 8 || passwordClasses.value < 3 || passwordBytes.value > 72) { passwordError.value = '请按上方要求设置新密码'; return }
  if(!await confirmAction({title:'更新登录密码？',message:'更新后当前设备与其他设备都需要使用新密码重新登录。',label:'确认更新'})) return
  passwordSaving.value = true
  try { await api.put('/user/password',{old_password:password.old,new_password:password.next}); Object.assign(password,{old:'',next:'',confirm:''}); toast('密码已更新，请重新登录','success'); await logoutSession(); account.clear(); router.push('/login') } catch(e) { passwordError.value = errorText(e,'密码修改失败') } finally { passwordSaving.value = false }
}
onMounted(loadProfile)
onBeforeRouteLeave(async () => { if(!localStorage.getItem('harness_access')) return true; if(dirty.value && !passwordSaving.value) return confirmAction({title:'放弃未保存的修改？',message:'个人资料有尚未保存的修改。选择离开会放弃这些修改。',label:'放弃并离开',danger:true}) })
</script>
<style scoped src="../assets/space.css"></style>
<style scoped>
.avatar-editor { display:flex; align-items:center; gap:20px; margin:5px 0 30px; }.avatar-editor .field-hint { margin-top:9px; }.avatar-remove { background:none; color:var(--text-secondary); font-size:11px; border:0; padding:8px 12px; cursor:pointer; }.visually-hidden { position:absolute; width:1px; height:1px; opacity:0; overflow:hidden; }.bio-count { text-align:right; }.aside-detail { margin-top:25px; font-size:11px; line-height:2.2; }.section-icon { width:23px; height:23px; color:var(--primary-color); }.password-rules { list-style:none; font-size:11px; color:var(--text-muted); display:flex; flex-direction:column; gap:7px; margin-top:-5px; }.password-rules li::before { content:'○'; margin-right:8px; }.password-rules li.passed { color:#128565; }.password-rules li.passed::before { content:'✓'; }.checkbox-field { font-size:11px; display:flex; align-items:center; gap:8px; color:var(--text-secondary); }.checkbox-field input { accent-color:var(--primary-color); }.logs-card { margin-top:22px; }.devices-footer { display:flex; align-items:center; justify-content:space-between; gap:16px; padding-top:20px; border-top:1px solid var(--border-color); margin-top:5px; }.count-pill { display:inline-block; font-size:10px; background:var(--bg-secondary); border-radius:5px; padding:2px 7px; margin-left:7px; color:var(--text-secondary); }.appearance-options { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:15px; margin-bottom:24px; }.appearance-option { padding:0; background:none; border:0; color:var(--text-primary); cursor:pointer; text-align:left; }.appearance-preview { height:100px; display:flex; gap:10px; border:2px solid var(--border-color); border-radius:11px; background:#f4f5f8; padding:11px; }.chosen .appearance-preview { border-color:var(--primary-color); }.appearance-preview > i { display:block; width:22%; border-radius:4px; background:#e3e5ed; }.appearance-preview > span { flex:1; padding-top:5px; }.appearance-preview b { display:block; height:8px; margin-bottom:10px; border-radius:3px; background:#d5d9e3; }.appearance-preview b:nth-child(2) { width:60%; }.appearance-preview b:nth-child(3) { height:28px; background:#fff; }.appearance-preview.dark { background:#171c28; }.appearance-preview.dark > i { background:#2b3142; }.appearance-preview.dark b { background:#454d63; }.appearance-preview.dark b:nth-child(3) { background:#282f41; }.appearance-preview.system { background:linear-gradient(90deg,#f4f5f8 50%,#171c28 50%); }.appearance-label { display:flex; align-items:center; justify-content:space-between; padding:11px 2px; font-size:11px; }.appearance-label svg { width:14px; height:14px; color:var(--primary-color); }
@media(max-width:600px) { .devices-footer { align-items:start; flex-direction:column; }.appearance-options { gap:8px; }.appearance-preview { height:80px; padding:8px; }.avatar-editor { gap:12px; } }
</style>
