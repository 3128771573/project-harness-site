<template>
  <section v-if="github || email" ref="card" :id="compact ? undefined : 'contact'" class="contact-card" :class="{ compact, lab, 'manual-copy':manualCopy }" aria-label="联系站主">
    <header v-if="!compact" class="contact-heading"><h2 tabindex="-1">联系与反馈</h2><p>查看 GitHub 项目，或通过邮件反馈问题。</p></header>
    <div class="contact-actions">
      <a v-if="github" class="contact-link github-link" :href="github" target="_blank" rel="me noopener noreferrer" referrerpolicy="no-referrer" aria-label="GitHub 主页（在新标签页打开）"><AppIcon name="github" /><span><b>GitHub</b><small v-if="!compact">@{{ github.split('/').at(-1) }}</small></span><span class="external-mark" aria-hidden="true">↗</span></a>
      <div v-if="email" class="email-actions">
        <a class="contact-link email-link" :href="mailto" aria-label="发送邮件给站主"><AppIcon name="mail" /><span><b>发送邮件</b><small ref="emailText" class="contact-email-text">{{ email }}</small></span><AppIcon v-if="!compact" name="arrow" class="email-arrow" /></a>
        <button class="copy-email" type="button" :disabled="copying" aria-label="复制联系邮箱" :title="copied ? '邮箱已复制' : '复制邮箱地址'" @click="copyEmail"><AppIcon :name="copied ? 'check' : 'copy'" /><span>{{ copied ? '已复制' : '复制邮箱' }}</span></button>
      </div>
    </div>
    <p v-if="!compact" class="contact-hint">邮件会打开你的邮件应用；也可以复制邮箱后自行发送。</p>
    <p v-if="message" class="copy-status" role="status" aria-live="polite">{{ message }}</p>
  </section>
</template>
<script setup>
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import AppIcon from './AppIcon.vue'
import { useSiteStore } from '../stores/site'
import { emailHref, githubProfile, publicEmail } from '../utils/contact'
const props = defineProps({ compact:Boolean, lab:Boolean })
const site = useSiteStore()
const route = useRoute(), card = ref(null)
const github = computed(() => githubProfile(site.github_url))
const email = computed(() => publicEmail(site.contact_email))
const mailto = computed(() => emailHref(email.value))
const copying = ref(false), copied = ref(false), message = ref(''), emailText = ref(null)
const manualCopy = ref(false)
let resetTimer, disposed = false
async function copyEmail() {
  if (copying.value || !email.value) return
  copying.value = true
  copied.value = false
  clearTimeout(resetTimer)
  const value = email.value
  try {
    if (!navigator.clipboard?.writeText) throw new Error('Clipboard unavailable')
    await navigator.clipboard.writeText(value)
    if (disposed || email.value !== value) return
    copied.value = true
    manualCopy.value = false
    message.value = '邮箱地址已复制'
  } catch {
    if (disposed) return
    manualCopy.value = true
    await nextTick()
    if (emailText.value) {
      const range = document.createRange()
      range.selectNodeContents(emailText.value)
      const selection = window.getSelection()
      selection?.removeAllRanges()
      selection?.addRange(range)
    }
    message.value = '暂时无法自动复制，请选中邮箱后手动复制。'
  } finally {
    copying.value = false
    if (!disposed) resetTimer = setTimeout(() => { copied.value = false; message.value = '' }, 4000)
  }
}
watch(email, () => { clearTimeout(resetTimer); copied.value = false; message.value = ''; manualCopy.value = false })
watch([github, email, () => route.hash], async () => {
  if (props.compact || route.hash !== '#contact' || (!github.value && !email.value)) return
  await nextTick()
  card.value?.scrollIntoView({ block:'start', behavior:'instant' })
  card.value?.querySelector('h2')?.focus({ preventScroll:true })
}, { immediate:true })
onBeforeUnmount(() => { disposed = true; clearTimeout(resetTimer) })
</script>
<style scoped>
.contact-card { --contact-border:var(--border-color); --contact-bg:var(--bg-card); --contact-text:var(--text-primary); --contact-muted:var(--text-secondary); color:var(--contact-text); border:1px solid var(--contact-border); background:var(--contact-bg); border-radius:18px; padding:32px; scroll-margin-top:100px; }
.contact-card.lab { --contact-border:var(--lab-border); --contact-bg:var(--lab-card); --contact-text:var(--lab-text); --contact-muted:var(--lab-muted); margin-top:34px; }
.contact-heading > span { font-size:10px; letter-spacing:.15em; color:var(--contact-muted); }.contact-heading h2 { margin:12px 0; font-size:clamp(23px,3vw,30px); font-weight:600; letter-spacing:-.025em; }.contact-heading p,.contact-hint { font-size:12px; line-height:1.8; color:var(--contact-muted); }
.contact-actions { display:flex; flex-wrap:wrap; gap:12px; margin-top:24px; }.contact-link { display:flex; align-items:center; gap:13px; min-width:0; color:inherit; text-decoration:none; border:1px solid var(--contact-border); border-radius:12px; padding:16px 18px; transition:border-color .15s,background .15s; }.contact-link:hover { border-color:var(--primary-color); background:color-mix(in srgb,var(--contact-text) 3%,transparent); }.contact-link > svg { width:21px; height:21px; flex-shrink:0; }.contact-link span { min-width:0; }.contact-link b { display:block; font-size:13px; font-weight:550; }.contact-link small { display:block; margin-top:5px; font-size:11px; color:var(--contact-muted); overflow-wrap:anywhere; }.contact-link .external-mark { margin-left:24px; color:var(--contact-muted); }.contact-email-text { user-select:text; }.email-actions { display:flex; gap:8px; min-width:0; }.email-link .email-arrow { width:16px; height:16px; margin-left:20px; }.copy-email { display:flex; align-items:center; justify-content:center; gap:6px; flex-shrink:0; padding:10px 12px; border:1px solid var(--contact-border); border-radius:12px; background:transparent; color:var(--contact-muted); font:inherit; font-size:11px; cursor:pointer; }.copy-email:hover { color:var(--contact-text); border-color:var(--primary-color); }.copy-email svg { width:15px; height:15px; }.contact-hint { margin-top:16px; }.copy-status { font-size:11px; color:var(--contact-muted); margin-top:12px; line-height:1.8; }
.contact-card.compact { padding:0; border:0; background:transparent; border-radius:0; margin:0 0 18px; }.compact .contact-actions { justify-content:center; margin:0; gap:8px; }.compact .contact-link { border:0; padding:7px 10px; border-radius:8px; gap:8px; }.compact .contact-link > svg { width:16px; height:16px; }.compact .contact-link b { font-size:11px; }.compact .contact-link small { font-size:10px; margin-top:3px; }.compact .external-mark { margin-left:0; }.compact .email-actions { gap:0; }.compact .copy-email { border:0; padding:7px 9px; }.compact .copy-email span { display:none; }
.contact-link:focus-visible,.copy-email:focus-visible { outline:2px solid var(--primary-color); outline-offset:4px; }
@media(max-width:600px) { .contact-card { padding:24px 20px; }.contact-actions { flex-direction:column; }.github-link { justify-content:flex-start; }.external-mark { margin-left:auto!important; }.email-actions { width:100%; }.email-link { flex:1; padding:14px; }.email-link .email-arrow { display:none; }.copy-email { padding:10px; }.copy-email span { display:none; }.compact .contact-actions { flex-direction:row; }.compact .email-actions { width:auto; }.compact .email-link { flex:initial; }.compact .contact-link small { display:none; } }
@media(prefers-reduced-motion:reduce) { .contact-link { transition:none; } }
.compact.manual-copy .contact-link small { display:block; }
.contact-heading h2 { width:fit-content; max-width:100%; margin-top:0; }.contact-heading h2:focus-visible { outline:2px solid var(--primary-color); outline-offset:5px; border-radius:3px; }.lab .contact-heading h2:focus-visible { outline-color:#2cbd9d; }
</style>
