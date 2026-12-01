<template>
  <AuthLayout :title="site.site_name" subtitle="账号登录">
    <form @submit.prevent="onSubmit" class="form">
      <template v-if="!factor">
      <div v-if="passkeysAvailable" class="passkey-login">
        <button type="button" class="passkey-button" :disabled="loading || passkeyBusy" @click="loginWithPasskey">
          {{ passkeyBusy ? '正在等待通行密钥…' : '使用通行密钥登录' }}
        </button>
        <p v-if="passkeyReady" role="status">已准备好。再次点击按钮，打开系统验证。</p>
        <p v-if="passkeyMessage" class="error" role="alert">{{ passkeyMessage }}</p>
        <span class="login-divider">或使用密码</span>
      </div>
      <label class="field">
        <span>账号</span>
        <input v-model.trim="form.account" placeholder="用户名" maxlength="255" required autocomplete="username" autocapitalize="none" :disabled="loading" />
      </label>
      <label class="field">
        <span>密码</span>
        <input v-model="form.password" type="password" maxlength="128" placeholder="请输入密码" required autocomplete="current-password" :disabled="loading" />
      </label>
      <label class="field">
        <span>图形验证码</span>
        <input v-model.trim="form.captcha" placeholder="输入图片中的字符" maxlength="12" required autocomplete="off"
          autocapitalize="characters" spellcheck="false" :disabled="loading || !challenge" />
      </label>
      <div class="login-captcha">
        <img v-if="challenge" :src="challenge.image" alt="登录验证码" width="150" height="50" />
        <span v-else role="status">{{ challengeLoading ? '正在加载验证码…' : '验证码待加载' }}</span>
        <button type="button" class="captcha-refresh" :disabled="loading || challengeLoading" @click="loadChallenge">换一张</button>
      </div>
      </template>
      <template v-else>
        <label class="field">
          <span>验证器动态码或恢复码</span>
          <input ref="factorInput" v-model.trim="factorCode" maxlength="32" required autocomplete="one-time-code" spellcheck="false"
            autocapitalize="characters" :disabled="loading" />
        </label>
        <p class="account-note">输入验证器显示的六位动态码，也可以使用一枚恢复码。</p>
      </template>
      <p v-if="error" class="error" role="alert">{{ error }}</p>
      <button type="submit" class="btn" :disabled="loading || passkeyBusy || (!factor && !challenge)">{{ loading ? '登录中…' : factor ? '验证并登录' : '登录' }}</button>
      <button v-if="factor" type="button" class="captcha-refresh" :disabled="loading" @click="backToPassword">返回密码登录</button>
      <p class="account-note">账号由管理员创建。如需重置密码，请联系管理员。</p>
      <router-link to="/" class="home-link">← 返回网站首页</router-link>
    </form>
  </AuthLayout>
</template>
<script setup>
import { nextTick, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import api from '../api/client'
import { showLoginRisk,sessionNotice } from '../stores/sessionNotice'
import AuthLayout from '../layouts/AuthLayout.vue'
import { useSiteStore } from '../stores/site'
import { useAccountStore } from '../stores/account'
import { errorText } from '../stores/toast'
import { getPasskey, passkeyError, supportsPasskeys } from '../utils/passkeys'
const site = useSiteStore()
const account = useAccountStore()
const router = useRouter()
const route = useRoute()
const form = reactive({ account: '', password: '', captcha: '' })
const error = ref('')
const loading = ref(false)
const challenge = ref(null)
const challengeLoading = ref(false)
const factor = ref('')
const factorCode = ref('')
const factorInput = ref(null)
const controller = new AbortController()
const passkeysAvailable = supportsPasskeys()
const passkeyBusy = ref(false)
const passkeyReady = ref(null)
const passkeyMessage = ref('')

async function loadChallenge() {
  challengeLoading.value = true
  challenge.value = null
  form.captcha = ''
  try {
    const { data } = await api.post('/auth/challenge', null, { signal: controller.signal })
    challenge.value = data
  } catch (e) {
    if (!controller.signal.aborted) error.value = errorText(e, '验证码加载失败，请再试一次')
  } finally { challengeLoading.value = false }
}

onMounted(loadChallenge)
onBeforeUnmount(() => controller.abort())

function backToPassword() {
  factor.value = ''
  factorCode.value = ''
  error.value = ''
  loadChallenge()
}

async function finishLogin(data) {
  localStorage.setItem('harness_access', data.access_token)
  localStorage.setItem('harness_refresh', data.refresh_token)
  account.update(data.user)
  sessionNotice.value = null
  window.dispatchEvent(new Event('harness-auth-change'))
  const destination = typeof route.query.redirect === 'string' && /^\/(dashboard|settings|admin|account|records)([/?#]|$)/.test(route.query.redirect) ? route.query.redirect : '/dashboard'
  await router.push(destination)
  showLoginRisk(data.security_notice)
}

async function loginWithPasskey() {
  if (loading.value || passkeyBusy.value) return
  passkeyBusy.value = true
  passkeyMessage.value = ''
  try {
    if (!passkeyReady.value || passkeyReady.value.until < Date.now()) {
      const { data } = await api.post('/auth/passkeys/options', null, { signal: controller.signal })
      passkeyReady.value = { ...data, until: Date.now() + 120000 }
      if (navigator.userActivation?.isActive === false) return
    }
    const { challenge, public_key: options } = passkeyReady.value
    passkeyReady.value = null
    const credential = await getPasskey(options, controller.signal)
    if (controller.signal.aborted) return
    const { data } = await api.post('/auth/passkeys/verify', { challenge, credential }, { signal: controller.signal })
    await finishLogin(data)
  } catch (e) {
    if (!controller.signal.aborted) {
      passkeyMessage.value = passkeyError(e, '验证已取消或找不到可用的通行密钥。你可以重试或使用密码登录。') ||
        errorText(e, '通行密钥登录失败，请重试')
    }
  } finally {
    passkeyBusy.value = false
  }
}

async function onSubmit() {
  if (loading.value || passkeyBusy.value || (!factor.value && !challenge.value)) return
  error.value = ''
  loading.value = true
  try {
    const { data } = factor.value
      ? await api.post('/auth/login/second-factor', { challenge: factor.value, code: factorCode.value }, { signal: controller.signal })
      : await api.post('/auth/login', { ...form, challenge_id: challenge.value.id }, { signal: controller.signal })
    await finishLogin(data)
  } catch (e) {
    if (controller.signal.aborted) return
    const detail = e.response?.data?.detail
    if (detail?.code === 'mfa_required') {
      factor.value = detail.challenge
      challenge.value = null
      form.password = ''
      form.captcha = ''
      nextTick(() => factorInput.value?.focus())
      return
    }
    if (detail?.code === 'mfa_expired') backToPassword()
    error.value = errorText(e, '登录失败，请稍后重试')
    const retryAfter = Number(e.response?.headers?.['retry-after'])
    if (retryAfter > 0) error.value += `（约 ${retryAfter} 秒后可重试）`
    if (!factor.value && detail?.code !== 'mfa_expired') loadChallenge()
  } finally { loading.value = false }
}
</script>
<style scoped src="../assets/auth.css"></style>
<style scoped>
.account-note { color: var(--text-secondary); font-size: 12px; line-height: 1.8; text-align: center; }
.home-link { text-align: center; font-size: 13px; padding-top: 4px; }
.login-captcha { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; min-height: 50px; color: var(--text-secondary); font-size: 13px; }
.login-captcha img { display: block; border-radius: 6px; }
.captcha-refresh { min-height: 42px; padding: 4px 10px; color: var(--text-primary); background: var(--bg-card); border: 1px solid var(--border-color); border-radius: 8px; cursor: pointer; }
.passkey-login { display: grid; gap: 10px; }
.passkey-button { min-height: 46px; color: var(--primary); background: var(--bg-input); border: 1px solid var(--border-color); border-radius: var(--radius); font-weight: 650; cursor: pointer; }
.passkey-button:hover:not(:disabled), .passkey-button:focus-visible { border-color: var(--primary); }
.passkey-button:disabled { opacity: .65; cursor: wait; }
.passkey-login p, .login-divider { font-size: 12px; text-align: center; }
.login-divider { display: flex; align-items: center; gap: 10px; color: var(--text-secondary); }
.login-divider::before, .login-divider::after { content: ''; flex: 1; height: 1px; background: var(--border-color); }
</style>
