<template>
  <div class="settings-page">
    <header class="page-head"><div><h1>站点设置</h1><p class="sub">统一维护对外信息。正式资料确认后填写，留空的备案信息不会显示。</p></div><span v-if="dirty" class="draft-badge">有未保存的修改</span></header>
    <p v-if="error" class="error-text" role="alert">{{ error }} <button class="btn" @click="load">重新加载</button></p>
    <div class="site-settings-grid">
      <section class="panel">
        <section v-if="canEdit" class="feature-control" aria-labelledby="feature-control-heading">
          <h2 id="feature-control-heading">公开交互与查询</h2>
          <p>控制公开实验、场景、订单查询及收货确认。停用后现有查询链接将暂时不可用，后台订单数据保留。</p>
          <p v-if="featureError" role="alert">{{ featureError }}</p>
          <p v-else role="status">{{ featureLoaded ? (featureEnabled ? '当前已启用' : '当前已停用') : '正在读取状态…' }}</p>
          <button v-if="featureError" type="button" class="btn" :disabled="featureSaving" @click="loadFeature">重新读取状态</button><button type="button" class="btn" :disabled="!featureLoaded || featureSaving" @click="toggleFeature">{{ featureSaving ? '正在保存…' : featureEnabled ? '停用公开功能' : '启用公开功能' }}</button>
        </section>
        <form class="form-stack" @submit.prevent="save">
          <fieldset :disabled="!canEdit || !loaded || saving">
            <legend>网站信息</legend>
            <label class="field"><span>网站名称</span><input v-model.trim="form.site_name" required maxlength="64" placeholder="正式使用的网站名称" /></label>
            <label class="field"><span>网站用途</span><textarea v-model.trim="form.site_description" required maxlength="300" rows="4" placeholder="如实介绍个人网站的内容与用途"></textarea><small>{{ form.site_description.length }} / 300</small></label>
          </fieldset>
          <fieldset :disabled="!canEdit || !loaded || saving">
            <legend>备案展示</legend>
            <p class="section-note">仅填写已取得的真实号码。填写信息不会代为办理备案或开放公网。</p>
            <label class="field"><span>ICP备案号（取得后填写）</span><input v-model.trim="form.icp_number" maxlength="64" placeholder="暂未取得可留空" /><small>页脚将链接至工信部备案查询系统。</small></label>
            <label class="field"><span>公安联网备案号（取得后填写）</span><input v-model.trim="form.police_record_number" maxlength="48" placeholder="地区简称 + 公网安备 + 14 位数字 + 号" /><small>查询链接由号码自动生成，请核对其对应域名。</small></label>
            <label class="field"><span>公安备案图标路径（可留空）</span><input v-model.trim="form.police_record_icon" maxlength="160" placeholder="/record-icons/police.png" /><small>由运维将平台提供的 PNG 放入网站 record-icons 目录后填写。不要使用仿制图标。</small></label>
          </fieldset>
          <fieldset :disabled="!canEdit || !loaded || saving">
            <legend>运营者与隐私联系</legend>
            <p class="section-note">以下信息将公开展示，请填写真实、适合公开的资料，不要填写身份证件号码。</p>
            <label class="field"><span>运营者名称</span><input v-model.trim="form.operator_name" maxlength="64" placeholder="与实际运营主体相符" /></label>
            <label class="field"><span>公开联系邮箱</span><input v-model.trim="form.contact_email" type="email" maxlength="254" placeholder="用于隐私与账号协助的联系邮箱" /></label>
            <label class="field"><span>GitHub 主页</span><input v-model.trim="form.github_url" type="url" maxlength="200" placeholder="https://github.com/你的用户名" /><small>仅填写个人主页。留空时隐藏 GitHub 入口，保存后首页、网站说明和页脚同步更新。</small></label>
          </fieldset>
          <p v-if="!canEdit" class="permission-note">当前账号可以查看设置，修改需要超级管理员权限。</p>
          <div v-if="canEdit" class="save-bar"><span role="status">{{ saving ? '正在保存…' : dirty ? '修改尚未应用' : '与已保存设置一致' }}</span><button type="button" class="btn" :disabled="!dirty || saving" @click="reset">撤销修改</button><button type="submit" class="btn primary" :disabled="saving || !loaded || !dirty">{{ saving ? '保存中…' : '保存设置' }}</button></div>
        </form>
      </section>
      <aside class="preview-column"><span class="preview-label">公开信息预览</span><div class="site-preview"><span class="preview-logo" aria-hidden="true">H</span><h2>{{ form.site_name || '网站名称' }}</h2><p>{{ form.site_description || '这里将展示你的网站用途。' }}</p><div class="preview-records"><p>© {{ form.operator_name || form.site_name || '运营者' }}</p><p v-if="form.icp_number">{{ form.icp_number }}</p><p v-if="form.police_record_number">{{ form.police_record_number }}</p></div></div><p class="preview-note">预览仅展示输入内容，不表示已经通过审核。保存后同步更新页脚和隐私说明。</p><router-link to="/" class="preview-link">查看网站首页 →</router-link><router-link to="/privacy" class="preview-link">查看隐私说明 →</router-link></aside>
    </div>
  </div>
</template>
<script setup>
import { computed, onMounted, onBeforeUnmount, reactive, ref } from 'vue'
import { onBeforeRouteLeave } from 'vue-router'
import api from '../../api/client'
import { useSiteStore } from '../../stores/site'
import { useAccountStore } from '../../stores/account'
import { toast, errorText } from '../../stores/toast'
import { confirmAction } from '../../stores/confirm'
const site = useSiteStore(), account = useAccountStore()
const keys = ['site_name', 'site_description', 'icp_number', 'police_record_number', 'police_record_icon', 'operator_name', 'contact_email', 'github_url']
const form = reactive(Object.fromEntries(keys.map(key => [key, ''])))
const baseline = ref(''), saving = ref(false), loaded = ref(false), error = ref('')
const dirty = computed(() => loaded.value && JSON.stringify(form) !== baseline.value)
const canEdit = computed(() => account.isSuperAdmin)
const featureEnabled = ref(false), featureLoaded = ref(false), featureSaving = ref(false), featureError = ref('')
async function loadFeature() {
  if (!canEdit.value) return
  try { featureEnabled.value = (await api.get('/admin/features/public-interactions')).data.enabled === true; featureLoaded.value = true; featureError.value = '' }
  catch (e) { featureLoaded.value = false; featureError.value = errorText(e, '公开功能状态加载失败') }
}
async function toggleFeature() {
  if (!featureLoaded.value || featureSaving.value || !canEdit.value) return
  const enabled = !featureEnabled.value
  const ok = await confirmAction({ title: enabled ? '启用公开功能？' : '停用公开功能？', message: enabled ? '实验、查询和收货确认将重新对外提供，请先核对实际服务范围。' : '访客将暂时无法使用实验、查询与收货确认。', label: enabled ? '确认启用' : '确认停用', danger: true })
  if (!ok) return
  featureSaving.value = true
  try { const { data } = await api.put('/admin/features/public-interactions', { enabled }); featureEnabled.value = data.enabled === true; await site.load(); toast(featureEnabled.value ? '公开功能已启用' : '公开功能已停用', 'success') }
  catch (e) { featureError.value = errorText(e, '更新失败，请重新读取状态'); featureLoaded.value = false }
  finally { featureSaving.value = false }
}
function apply(data) { for (const key of keys) form[key] = typeof data[key] === 'string' ? data[key] : ''; baseline.value = JSON.stringify(form) }
function reset() { if (baseline.value) Object.assign(form, JSON.parse(baseline.value)) }
async function load() { error.value = ''; try { apply((await api.get('/admin/settings')).data); loaded.value = true } catch(e) { error.value = errorText(e, '站点设置加载失败，请重试') } }
async function save() {
  if (!canEdit.value || !loaded.value || !dirty.value || saving.value) return
  saving.value = true
  try { const { data } = await api.put('/admin/settings', { ...form }); apply(data); site.update(data); toast('站点信息已更新', 'success') }
  catch(e) { toast(errorText(e, '保存失败'), 'error') }
  finally { saving.value = false }
}
function beforeUnload(event) { if (localStorage.getItem('harness_access') && (dirty.value || saving.value)) { event.preventDefault(); event.returnValue = '' } }
onMounted(() => { load(); loadFeature(); window.addEventListener('beforeunload', beforeUnload) })
onBeforeUnmount(() => window.removeEventListener('beforeunload', beforeUnload))
onBeforeRouteLeave(() => {
  if (!localStorage.getItem('harness_access')) return true
  if (saving.value) { toast('正在保存，请稍候', 'info'); return false }
  return dirty.value ? confirmAction({ title:'放弃未保存的站点设置？', message:'离开后，尚未保存的修改将不会应用到网站。', label:'放弃并离开', danger:true }) : true
})
</script>
<style scoped src="../../assets/admin.css"></style>
<style scoped>
.feature-control { display:flex; flex-direction:column; align-items:flex-start; gap:10px; padding-bottom:24px; margin-bottom:24px; border-bottom:1px solid var(--border-color); }
.feature-control h2 { font-size:15px; margin:0; }.feature-control p { font-size:12px; line-height:1.7; color:var(--text-secondary); margin:0; }
.settings-page { max-width:1180px; margin:auto; }.site-settings-grid { display:grid; grid-template-columns:minmax(0,1fr) 300px; gap:28px; align-items:start; }.form-stack,.form-stack fieldset { display:flex; flex-direction:column; gap:20px; min-width:0; }.form-stack fieldset { border:0; padding:0 0 24px; margin:0; border-bottom:1px solid var(--border-color); }.form-stack legend { padding:0 0 18px; font-size:15px; font-weight:650; }.field { display:flex; flex-direction:column; gap:8px; font-size:12px; font-weight:600; }.field input,.field textarea { padding:11px 13px; border:1px solid var(--border-color); border-radius:9px; color:var(--text-primary); background:var(--bg-input); font:inherit; font-weight:400; line-height:1.8; width:100%; }.field textarea { resize:vertical; }.field small,.section-note,.preview-note,.permission-note { font-size:11px; color:var(--text-secondary); font-weight:400; line-height:1.9; }.section-note { margin:0; }.save-bar { display:flex; flex-wrap:wrap; align-items:center; justify-content:flex-end; gap:10px; }.save-bar > span { margin-right:auto; color:var(--text-secondary); font-size:11px; }.draft-badge { background:var(--bg-active); color:var(--primary-color); padding:5px 10px; border-radius:6px; font-size:10px; }.preview-column { position:sticky; top:24px; }.preview-label { font-size:10px; letter-spacing:.08em; color:var(--text-secondary); }.site-preview { padding:28px 23px; background:var(--bg-card); border:1px solid var(--border-color); border-radius:14px; text-align:center; margin-top:15px; }.preview-logo { display:inline-grid; place-items:center; width:37px; height:37px; border-radius:10px; color:var(--primary-color); background:var(--bg-active); font-weight:700; margin-bottom:16px; }.site-preview h2 { font-size:17px; word-break:break-word; }.site-preview p { font-size:12px; line-height:1.9; color:var(--text-secondary); margin-top:12px; white-space:pre-wrap; overflow-wrap:anywhere; }.preview-records { border-top:1px solid var(--border-color); margin-top:24px; padding-top:8px; }.preview-note { margin-top:16px; }.preview-link { display:block; font-size:11px; margin-top:18px; }@media(max-width:1050px) { .site-settings-grid { grid-template-columns:1fr; }.preview-column { position:static; max-width:400px; } }
</style>
