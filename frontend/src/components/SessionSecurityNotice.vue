<template>
  <dialog ref="dialog" class="session-notice" aria-labelledby="session-notice-title" @cancel.prevent>
    <span class="session-notice-icon" aria-hidden="true">{{ ended ? '◈' : '↗' }}</span>
    <h2 id="session-notice-title">{{ ended ? '此登录会话已结束' : '登录环境发生变化' }}</h2>
    <p>{{ ended ? reasonText : '检测到与上次登录不同的网络或浏览器。若这是你的操作，可以继续使用；如有疑问，请检查会话并修改密码。' }}</p>
    <SecurityRegionMap v-if="login?.location" :location="login.location" />
    <p v-if="login && ended" class="notice-context-label">{{ notice.event?.login ? '触发下线的新登录' : '已结束的会话信息' }}</p>
    <dl v-if="login" class="notice-login-facts"><div><dt>登录时间</dt><dd>{{ time(login.time) }}</dd></div><div><dt>IP 地址</dt><dd>{{ login.ip || '未知' }}</dd></div><div><dt>设备 / 浏览器</dt><dd>{{ login.device || '未知' }}</dd></div><div><dt>大致地区</dt><dd>{{ login.location?.label || '无法识别' }}</dd></div></dl>
    <p v-else-if="notice.event?.at" class="notice-operation-time">处理时间：{{ time(notice.event.at) }}</p>
    <p class="notice-help">{{ ended ? '重新登录需要输入账号密码。若不是你的操作，建议通过可信设备修改密码并联系管理员。' : '设备类型来自浏览器信息，地区来自离线 IP 库，变化本身不等于账号被盗。' }}</p>
    <div class="notice-session-actions"><button @click="secondary">{{ ended ? '回到首页' : '这是我本人' }}</button><button class="primary" @click="primary">{{ ended ? '重新登录' : '检查登录会话' }}</button></div>
  </dialog>
</template>
<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import SecurityRegionMap from './SecurityRegionMap.vue'
import { sessionNotice } from '../stores/sessionNotice'
const router=useRouter(),dialog=ref(null),notice=computed(()=>sessionNotice.value||{}),ended=computed(()=>notice.value.kind==='ended')
const login=computed(()=>notice.value.event?.login||notice.value.event?.session||notice.value.risk?.login)
const reasonText=computed(()=>({single_session:'你的账号开启了单会话保护，新的登录已结束此处的会话。',single_session_enabled:'账号已开启只允许一个会话，此设备的旧会话已结束。',admin_revoke:'管理员已结束此会话。',admin_ip_revoke:'管理员已结束此来源 IP 的现有会话。',self_revoke:'此会话已在你的账号安全设置中退出。',account_security:'账号密码或安全状态发生变化，需要重新登录。',logout:'此会话已退出登录。'}[notice.value.event?.reason]||notice.value.message||'登录已结束，请重新登录。'))
function time(value){return value?new Intl.DateTimeFormat('zh-CN',{timeZone:'Asia/Shanghai',dateStyle:'medium',timeStyle:'medium',hour12:false}).format(new Date(value)):'未知'}
function close(){dialog.value?.close();sessionNotice.value=null}
async function secondary(){const isEnded=ended.value;close();if(isEnded)await router.push('/')}
async function primary(){const isEnded=ended.value;close();await router.push(isEnded?'/login':'/account/security')}
onMounted(()=>dialog.value?.showModal())
</script>
<style scoped>
.session-notice{width:min(490px,calc(100vw - 28px));max-height:calc(100dvh - 32px);overflow:auto;margin:auto;padding:28px;border:1px solid var(--border-color);border-radius:24px;background:var(--bg-card);color:var(--text-primary);box-shadow:var(--shadow-lg)}.session-notice::backdrop{background:#07101a80;backdrop-filter:blur(9px)}.session-notice-icon{width:48px;height:48px;border-radius:15px;background:var(--bg-active);color:var(--primary-color);display:grid;place-items:center;font-size:26px;margin-bottom:20px}.session-notice-kicker{font:9px var(--font-mono);letter-spacing:.13em;color:var(--text-muted)}.session-notice h2{font-size:25px;font-weight:550;letter-spacing:-.04em;margin:12px 0}.session-notice p{font-size:12px;line-height:1.95;color:var(--text-secondary);margin-bottom:20px}.notice-login-facts{margin:18px 0}.notice-login-facts>div{display:flex;justify-content:space-between;gap:22px;font-size:11px;padding:10px 0;border-bottom:1px solid var(--border-color)}.notice-login-facts dt{color:var(--text-muted);flex-shrink:0}.notice-login-facts dd{text-align:right;overflow-wrap:anywhere;margin:0}.session-notice .notice-help{font-size:10px;margin:18px 0;line-height:1.9}.notice-session-actions{display:flex;gap:12px;justify-content:flex-end}.notice-session-actions button{padding:11px 15px;min-height:42px;border:1px solid var(--border-color);border-radius:10px;background:var(--bg-card);color:var(--text-primary);cursor:pointer;font-size:12px}.notice-session-actions .primary{background:var(--text-primary);color:var(--text-inverse)}.notice-session-actions button:focus-visible{outline:3px solid var(--primary-color);outline-offset:4px}@media(max-width:420px){.session-notice{padding:22px}.notice-session-actions button{flex:1;padding:11px 8px}}
</style>
