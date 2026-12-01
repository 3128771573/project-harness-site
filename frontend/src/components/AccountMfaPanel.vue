<template>
  <section class="mfa-panel" aria-labelledby="mfa-title">
    <div>
      <h2 id="mfa-title">两步验证</h2>
      <p v-if="state?.enabled">使用密码登录时额外验证。剩余 {{ state.recovery_remaining }} 枚恢复码。</p>
      <p v-else>绑定支持动态码的验证器或密码管理器，为登录多加一步验证。</p>
    </div>
    <button v-if="state" class="space-button" type="button" @click="open">
      {{ state.enabled ? '关闭两步验证' : '开启两步验证' }}
    </button>
    <button v-else-if="loadError" type="button" class="space-button" @click="load">重试</button>
    <p v-if="loadError" role="alert">{{ loadError }}</p>
    <dialog ref="dialog" class="mfa-dialog" aria-labelledby="mfa-dialog-title" @cancel.prevent="close">
      <h2 id="mfa-dialog-title">{{ title }}</h2>
      <form v-if="step !== 'recovery'" @submit.prevent="submit">
        <label v-if="step === 'password' || step === 'disable'">
          当前密码
          <input v-model="password" type="password" autocomplete="current-password" maxlength="128" required :disabled="busy">
        </label>
        <template v-if="step === 'scan'">
          <p>用验证器或支持 TOTP 的密码管理器扫描二维码，再输入当前动态码。设置有效期为 10 分钟。</p>
          <img :src="qr" alt="验证器设置二维码" width="200" height="200">
          <details>
            <summary>手动输入设置密钥</summary>
            <code class="mfa-secret">{{ secret }}</code>
          </details>
        </template>
        <label v-if="step === 'scan' || step === 'disable'">
          {{ step === 'scan' ? '六位动态码' : '验证器动态码或恢复码' }}
          <input v-model.trim="code" :inputmode="step === 'scan' ? 'numeric' : 'text'" autocomplete="one-time-code"
            :maxlength="step === 'scan' ? 6 : 32" :pattern="step === 'scan' ? '[0-9]{6}' : undefined" required :disabled="busy">
        </label>
        <p v-if="error" class="mfa-error" role="alert">{{ error }}</p>
        <div class="mfa-actions">
          <button class="space-button" :disabled="busy" type="button" @click="close">取消</button>
          <button class="space-button primary" :disabled="busy" type="submit">{{ action }}</button>
        </div>
      </form>
      <template v-else>
        <p>每枚恢复码只能用一次。这是唯一一次展示，请保存到密码管理器或安全的离线位置。</p>
        <div class="mfa-codes"><code v-for="item in codes" :key="item">{{ item }}</code></div>
        <div class="mfa-actions">
          <button class="space-button" type="button" @click="download">下载恢复码</button>
          <button class="space-button primary" type="button" @click="close">我已妥善保存</button>
        </div>
      </template>
    </dialog>
  </section>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import api from '../api/client'
import { errorText } from '../stores/toast'
import { orderQr } from '../utils/orderShare'

const path = '/user/security/mfa'
const controller = new AbortController()
const dialog = ref(null), state = ref(null), busy = ref(false)
const password = ref(''), code = ref(''), secret = ref(''), qr = ref(''), codes = ref([])
const step = ref('password'), error = ref(''), loadError = ref('')
const title = computed(() => ({ password: '开启两步验证', scan: '绑定验证器', recovery: '保存恢复码', disable: '关闭两步验证' })[step.value])
const action = computed(() => ({ password: '获取二维码', scan: '验证并开启', disable: '确认关闭' })[step.value])

async function load() {
  loadError.value = ''
  try { state.value = (await api.get(path, { signal: controller.signal })).data }
  catch (e) { if (!controller.signal.aborted) loadError.value = errorText(e, '暂时无法读取两步验证状态') }
}

function resetForm() {
  password.value = code.value = secret.value = qr.value = error.value = ''
  codes.value = []
}

function open() {
  resetForm()
  step.value = state.value.enabled ? 'disable' : 'password'
  dialog.value?.showModal()
}

function close() {
  if (busy.value) return
  dialog.value?.close()
  resetForm()
}

async function submit() {
  if (busy.value) return
  busy.value = true
  error.value = ''
  const options = { signal: controller.signal }
  try {
    if (step.value === 'password') {
      const { data } = await api.post(path + '/setup', { password: password.value }, options)
      password.value = ''
      secret.value = data.secret
      qr.value = (await orderQr(data.uri)).createDataURL(6, 24)
      step.value = 'scan'
    } else if (step.value === 'scan') {
      const { data } = await api.post(path + '/confirm', { code: code.value }, options)
      state.value = { enabled: data.enabled, recovery_remaining: data.recovery_remaining }
      code.value = secret.value = qr.value = ''
      codes.value = data.recovery_codes
      step.value = 'recovery'
    } else {
      state.value = (await api.post(path + '/disable', { password: password.value, code: code.value }, options)).data
      dialog.value?.close()
      resetForm()
    }
  } catch (e) {
    if (!controller.signal.aborted) error.value = errorText(e, '操作失败，请稍后重试')
  } finally { busy.value = false }
}

function download() {
  const url = URL.createObjectURL(new Blob([codes.value.join('\n') + '\n'], { type: 'text/plain;charset=utf-8' }))
  const link = document.createElement('a')
  link.href = url
  link.download = 'PlatformHarness-recovery-codes.txt'
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

onMounted(load)
onBeforeUnmount(() => controller.abort())
</script>

<style scoped>
.mfa-panel { display: flex; gap: 14px; flex-wrap: wrap; justify-content: space-between; align-items: center; border: 1px solid var(--border-color); background: var(--bg-card); padding: 18px; border-radius: 16px; margin-bottom: 18px; }
.mfa-panel h2, .mfa-dialog h2 { font-size: 18px; margin: 0 0 6px; }
.mfa-panel p, .mfa-dialog p { color: var(--text-secondary); font-size: 13px; line-height: 1.65; margin: 0; }
.mfa-dialog { margin: auto; width: min(460px, calc(100% - 24px)); max-height: calc(100% - 24px); overflow: auto; padding: 20px; border: 1px solid var(--border-color); background: var(--bg-card); color: var(--text-primary); border-radius: 16px; }
.mfa-dialog::backdrop { background: #0008; }
.mfa-dialog form, .mfa-dialog label { display: grid; gap: 10px; }
.mfa-dialog input { width: 100%; min-height: 44px; padding: 8px 12px; border: 1px solid var(--border-color); background: var(--bg-primary); color: var(--text-primary); border-radius: 8px; font-size: 16px; }
.mfa-dialog img { max-width: 100%; height: auto; justify-self: center; }
.mfa-actions { display: flex; justify-content: flex-end; flex-wrap: wrap; gap: 8px; margin-top: 12px; }
.space-button { min-height: 44px; padding: 8px 12px; border: 1px solid var(--border-color); border-radius: 8px; color: var(--text-primary); background: var(--bg-card); cursor: pointer; }
.space-button.primary { color: var(--site-accent-ink, white); background: var(--primary-color); border-color: var(--primary-color); }
.space-button:disabled { opacity: .55; cursor: default; }
.mfa-dialog .mfa-error { color: var(--error); }
.mfa-secret { overflow-wrap: anywhere; }
.mfa-codes { display: grid; grid-template-columns: repeat(auto-fit, minmax(155px, 1fr)); gap: 6px; margin: 12px 0; }
.mfa-codes code { padding: 6px; background: var(--bg-primary); font-size: 12px; }
</style>
