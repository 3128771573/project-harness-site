<template>
  <section class="passkeys-panel" aria-labelledby="passkeys-title">
    <header>
      <div>
        <h2 id="passkeys-title">通行密钥</h2>
        <p>绑定后可以使用 Face ID、指纹或设备解锁方式直接登录。</p>
      </div>
      <button v-if="state && supported" type="button" class="key-button primary"
        :disabled="state.items.length >= state.max_keys" @click="open()">添加通行密钥</button>
    </header>

    <p v-if="message" role="status">{{ message }}</p>
    <div v-if="loadError" class="key-status">
      <p class="key-error" role="alert">{{ loadError }}</p>
      <button type="button" class="key-button" @click="load">重试</button>
    </div>
    <template v-else-if="state">
      <p v-if="!supported">请使用 Safari 或其他支持通行密钥的系统浏览器添加。</p>
      <ul v-if="state.items.length" class="key-list">
        <li v-for="key in state.items" :key="key.id">
          <div>
            <strong>{{ key.label }}</strong>
            <p>添加于 {{ date(key.created_at) }} · {{ key.last_used_at ? '上次使用 ' + date(key.last_used_at) : '尚未使用' }}</p>
          </div>
          <button type="button" class="key-button" :aria-label="'移除' + key.label" @click="open(key)">移除</button>
        </li>
      </ul>
      <p v-if="state.items.length >= state.max_keys">已添加 {{ state.max_keys }} 个通行密钥。移除一个后可继续添加。</p>
    </template>

    <dialog ref="dialog" class="key-dialog" aria-labelledby="key-dialog-title" @cancel.prevent="close">
      <h2 id="key-dialog-title">{{ target ? '移除通行密钥' : '添加通行密钥' }}</h2>
      <form @submit.prevent="submit">
        <p v-if="target">「{{ target.label }}」移除后将无法再用于登录。</p>
        <template v-if="!options">
          <label v-if="!target">名称（选填）
            <input v-model.trim="label" maxlength="60" placeholder="例如我的 iPhone" :disabled="busy">
          </label>
          <label>当前密码
            <input v-model="password" type="password" maxlength="128" autocomplete="current-password"
              required :disabled="busy">
          </label>
          <label v-if="state?.requires_code">验证器动态码或恢复码
            <input v-model.trim="code" maxlength="32" autocomplete="one-time-code" autocapitalize="characters"
              required :disabled="busy">
          </label>
        </template>
        <p v-else>点击下方按钮，在系统弹窗中确认并保存通行密钥。</p>
        <p v-if="error" class="key-error" role="alert">{{ error }}</p>
        <div class="key-actions">
          <button type="button" class="key-button" :disabled="busy" @click="close">取消</button>
          <button type="submit" class="key-button primary" :disabled="busy">
            {{ busy ? '处理中…' : target ? '确认移除' : options ? '在设备上创建' : '验证并继续' }}
          </button>
        </div>
      </form>
    </dialog>
  </section>
</template>

<script setup>
import { onBeforeUnmount, onMounted, ref } from 'vue'
import api from '../api/client'
import { errorText } from '../stores/toast'
import { createPasskey, passkeyError, supportsPasskeys } from '../utils/passkeys'

const path = '/user/security/passkeys'
const supported = supportsPasskeys()
const controller = new AbortController()
const request = { signal: controller.signal }
const dialog = ref(null), state = ref(null), target = ref(null), options = ref(null)
const busy = ref(false), label = ref(''), password = ref(''), code = ref('')
const error = ref(''), loadError = ref(''), message = ref('')
const dateFormat = new Intl.DateTimeFormat('zh-CN', { timeZone: 'Asia/Shanghai', dateStyle: 'medium' })
const date = value => dateFormat.format(new Date(value))

async function load() {
  loadError.value = ''
  try {
    state.value = (await api.get(path, request)).data
  } catch (e) {
    if (!controller.signal.aborted) loadError.value = errorText(e, '无法读取通行密钥列表')
  }
}

async function open(key = null) {
  target.value = key
  message.value = ''
  dialog.value.showModal()
  await load()
}

function close() {
  if (busy.value) return
  dialog.value.close()
  options.value = target.value = null
  label.value = password.value = code.value = error.value = ''
}

async function submit() {
  if (busy.value) return
  error.value = ''
  busy.value = true
  let finished = false
  try {
    if (target.value) {
      await api.post(`${path}/${target.value.id}/remove`, { password: password.value, code: code.value }, request)
      message.value = '已移除通行密钥'
      finished = true
    } else if (options.value) {
      if (options.value.until <= Date.now()) {
        options.value = null
        error.value = '验证已过期，请重新输入密码'
        return
      }
      const credential = await createPasskey(options.value.public_key, controller.signal)
      const challenge = options.value.challenge
      options.value = null
      await api.post(path + '/register', { challenge, credential, label: label.value }, request)
      message.value = '通行密钥已添加，下次可以直接使用它登录'
      finished = true
    } else {
      const { data } = await api.post(path + '/options', { password: password.value, code: code.value }, request)
      password.value = code.value = ''
      options.value = { ...data, until: Date.now() + 150000 }
    }
  } catch (e) {
    if (!controller.signal.aborted) {
      error.value = passkeyError(e, '系统验证已取消，可以再试一次。') || errorText(e, '操作失败，请稍后重试')
    }
  } finally {
    busy.value = false
    if (finished) {
      close()
      await load()
    }
  }
}

onMounted(load)
onBeforeUnmount(() => controller.abort())
</script>

<style scoped>
.passkeys-panel { display: grid; gap: 12px; margin-bottom: 18px; padding: 18px; border: 1px solid var(--border-color); border-radius: 16px; background: var(--bg-card); }
.passkeys-panel header, .key-list li, .key-status { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.passkeys-panel header { flex-wrap: wrap; }
h2 { margin: 0 0 6px; font-size: 18px; }
p { margin: 0; font-size: 13px; line-height: 1.65; color: var(--text-secondary); }
.key-list { margin: 0; padding: 0; list-style: none; }
.key-list li { padding: 10px 0; border-top: 1px solid var(--border-color); }
.key-list li div { min-width: 0; overflow-wrap: anywhere; }
.key-list strong { color: var(--text-primary); font-size: 14px; }
.key-button { flex: none; min-height: 44px; padding: 8px 12px; border: 1px solid var(--border-color); border-radius: 8px; color: var(--text-primary); background: var(--bg-card); cursor: pointer; }
.key-button.primary { border-color: var(--primary-color); background: var(--primary-color); color: var(--site-accent-ink, white); }
.key-button:disabled { opacity: .55; cursor: default; }
.key-dialog { margin: auto; width: min(460px, calc(100% - 24px)); max-height: calc(100% - 24px); overflow: auto; padding: 20px; border: 1px solid var(--border-color); background: var(--bg-card); color: var(--text-primary); border-radius: 16px; }
.key-dialog::backdrop { background: #0008; }
.key-dialog form, .key-dialog label { display: grid; gap: 10px; }
.key-dialog input { width: 100%; min-height: 44px; padding: 8px 12px; border: 1px solid var(--border-color); background: var(--bg-primary); color: var(--text-primary); border-radius: 8px; font-size: 16px; }
.key-actions { display: flex; flex-wrap: wrap; justify-content: flex-end; gap: 8px; margin-top: 8px; }
.key-error { color: var(--error); }
</style>
