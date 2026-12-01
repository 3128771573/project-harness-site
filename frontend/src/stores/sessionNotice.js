import { ref } from 'vue'
export const sessionNotice=ref(null)
export function endSession(detail={}){
  if(sessionNotice.value?.kind==='ended')return
  sessionNotice.value={kind:'ended',code:detail.code||'session_ended',message:typeof detail.message==='string'?detail.message:'登录已结束，请重新登录',event:detail.event||null}
  for(const key of ['harness_access','harness_refresh','harness_user'])try{localStorage.removeItem(key)}catch{}
  window.dispatchEvent(new Event('harness-auth-ended'))
}
export function showLoginRisk(risk){if(risk?.reasons?.length)sessionNotice.value={kind:'risk',risk}}
export function isSessionError(error){const detail=error?.response?.data?.detail;return detail&&typeof detail==='object'&&['session_revoked','session_upgrade','session_invalid','session_expired','account_disabled'].includes(detail.code)?detail:null}
