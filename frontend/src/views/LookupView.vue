<template><div class="order-public"><header class="order-public-nav"><router-link to="/" class="order-wordmark">Harness<span>/ 信息查询</span></router-link><ThemeSwitcher/></header><main>
  <template v-if="!order"><div class="order-query-layout"><section class="order-query-intro"><h1>信息查询</h1><p>输入编号、手机号后四位和验证码，查看对应的授权记录。</p><p class="order-query-scope">仅显示获准查看的内容，管理备注与原始材料不对外展示。</p></section><section class="order-query-card"><h2>查询信息</h2><div v-if="linkedToken" class="order-link-notice" role="status"><strong>{{ submitting ? "正在打开记录…" : "专用链接查询" }}</strong><p>有效期内可重复使用。任何持有此链接的人均可查看对应记录的授权内容，请勿转发给无关人员。</p><button v-if="!submitting" type="button" class="order-text-button" @click="openLink">重新打开链接</button></div><form @submit.prevent="query"><fieldset :disabled="submitting"><label>编号<input v-model.trim="number" name="record-number" inputmode="numeric" required maxlength="64" autocomplete="off" autocapitalize="characters" spellcheck="false" placeholder="10 位数字编号" /></label><label>手机号后四位<input v-model="suffix" name="phone-suffix" required type="password" inputmode="numeric" pattern="[0-9]{4}" maxlength="4" autocomplete="off" placeholder="仅输入最后四位数字"/></label><label>图形验证码<div class="order-captcha"><input v-model.trim="captcha" name="captcha-answer" required maxlength="5" autocomplete="off" autocapitalize="characters" spellcheck="false" placeholder="图片中的字符"/><button type="button" :disabled="captchaLoading" aria-label="更换图形验证码" @click="loadCaptcha"><img v-if="challenge?.image" :src="challenge.image" alt="图形验证码，点击更换"/><span v-else>{{ captchaLoading?'正在生成…':'点击重试' }}</span></button></div><small>点击图片可更换。验证码 2 分钟内有效，仅限使用一次。</small></label></fieldset><p v-if="error" class="order-error" role="alert">{{ error }}</p><button type="submit" class="order-button primary order-query-submit" :disabled="submitting||!challenge">{{ submitting?'正在核对…':'查看记录进度' }} <span>→</span></button></form><details class="order-query-privacy"><summary>查询与隐私说明</summary><p>后四位用于记录核对，不代表完整身份验证。请勿向无关人员提供查询信息，使用公共设备后请退出查询。原始证明材料和内部备注仅管理员可见。</p></details></section></div></template>
  <template v-else><div class="order-public-result-head"><span class="order-result-label">记录详情</span><button class="order-text-button" @click="leave">退出查询</button></div><header class="order-result-title"><div><span class="order-number">{{ order.number }}</span><h1>{{ order.title }}</h1><p>登记于 {{ orderTime(order.created_at) }}</p></div></header><div class="order-live-status" :class="{stale}"><i/><span>{{ stale?'连接暂不可用，当前为上次确认的记录':polling?'正在检查更新':'记录已更新' }}</span><small>上次检查 {{ checkedTime }}</small><button @click="refreshNow">刷新 ↻</button></div><section class="order-customer-summary"><span class="order-customer-state-icon">{{ order.stage==='completed'||order.stage==='received'?'✓':'→' }}</span><div><span>当前状态</span><h2>{{ publicStageLabel(order) }}</h2><p>{{ stageMessage(order) }}</p><small>最新记录 · {{ order.events[0]?.payload.title }} · {{ orderTime(order.events[0]?.recorded_at) }}</small></div></section><OrderStageTrack :order="order"/><div class="order-public-result-grid"><section class="order-surface"><header class="order-section-head"><div><h2>进度记录</h2></div><span>{{ order.events.length }} 条记录</span></header><details class="order-history-details"><summary>展开完整记录</summary><OrderTimeline :events="order.events" :token="token"/></details></section><aside><details class="order-surface order-amount-details"><summary>金额记录（人民币） <span>{{ money(order.total_cents) }} · 手工登记</span></summary><dl class="order-money-facts"><div><dt>总金额</dt><dd>{{ money(order.total_cents) }}</dd></div><div><dt>已登记收款</dt><dd>{{ money(order.received_cents) }}</dd></div><div v-if="order.refunded_cents"><dt>已登记退款</dt><dd>{{ money(order.refunded_cents) }}</dd></div><div class="order-balance"><dt>尚未登记收款</dt><dd>{{ money(Math.max(0,order.total_cents-order.net_cents)) }}</dd></div></dl><p class="order-small-note">{{ order.payment_notice }}</p><div v-for="(payment,index) in order.payments" :key="index" class="order-public-payment"><span>{{ payment.direction==='refund'?'退款登记':'收款登记' }}<small>{{ orderTime(payment.occurred_at) }}</small></span><b>{{ money(payment.amount_cents) }}</b></div></details><section class="order-result-help"><OrderContactDialog :number="number"/><p>内容由管理人员手工登记。如需核对，请通过原沟通渠道联系；物流动态以承运方查询结果为准。</p><small>本次查询授权约 {{ minutesRemaining }} 分钟后到期，{{ linkedToken ? "有效链接将自动续期查询授权。" : "届时需重新核对查询信息。" }}</small></section></aside></div></template>
  </main><footer class="order-public-footer"><span>Harness · 记录进度查询</span><nav><router-link to="/privacy">隐私说明</router-link><router-link to="/status">运行状态</router-link><OrderContactDialog :number="number"/></nav></footer></div></template>
<script setup>
import {computed,onMounted,onBeforeUnmount,ref,watch} from 'vue'
import {useRoute,useRouter} from 'vue-router'
import ThemeSwitcher from '../components/ThemeSwitcher.vue'
import OrderStageTrack from '../components/RecordStageTrack.vue'
import OrderContactDialog from '../components/RecordContactDialog.vue'
import OrderTimeline from '../components/RecordTimeline.vue'
import {useSiteStore} from '../stores/site'
import {money,orderTime,publicStageLabel,publicStageMessage as stageMessage} from '../utils/records'
const site=useSiteStore(),number=ref(''),suffix=ref(''),captcha=ref(''),challenge=ref(null),error=ref(''),submitting=ref(false),captchaLoading=ref(false),order=ref(null),token=ref(''),expires=ref(0),clock=ref(Date.now()),checked=ref(0),stale=ref(false),polling=ref(false),linkedToken=ref('')
const route=useRoute(),router=useRouter()
let captchaController,queryController,pollController,timer,tick,disposed=false,requestTurn=0,offset=0
const minutesRemaining=computed(()=>Math.max(0,Math.min(15,Math.ceil((expires.value-clock.value-offset)/60000)))),checkedTime=computed(()=>checked.value?new Intl.DateTimeFormat('zh-CN',{timeZone:'Asia/Shanghai',hour:'2-digit',minute:'2-digit',second:'2-digit',hour12:false}).format(checked.value):'—')
async function publicRequest(path,options={}){
  const request=new AbortController(),external=options.signal
  let timedOut=false
  const abort=()=>request.abort(),timeout=setTimeout(()=>{timedOut=true;request.abort()},30000)
  if(external?.aborted)abort();else external?.addEventListener('abort',abort,{once:true})
  try{
    const response=await fetch('/api/v1/lookup/public'+path,{credentials:'omit',cache:'no-store',referrerPolicy:'no-referrer',...options,signal:request.signal})
    let data
    try{data=await response.json()}catch(e){if(e.name==='AbortError')throw e;throw new Error('服务暂时无法连接，请稍后重试')}
    if(!response.ok){const failure=new Error(typeof data.detail==='string'?data.detail:data.detail?.message||'查询暂时不可用');failure.status=response.status;throw failure}
    return data
  }catch(e){if(timedOut)throw new Error('连接超时，请检查网络后重试');throw e}
  finally{clearTimeout(timeout);external?.removeEventListener('abort',abort)}
}
async function loadCaptcha(){
  captchaController?.abort();const current=captchaController=new AbortController()
  captchaLoading.value=true;captcha.value='';challenge.value=null
  try{const value=await publicRequest('/challenge',{signal:current.signal});if(!disposed&&current===captchaController)challenge.value=value}
  catch(e){if(!disposed&&current===captchaController&&e.name!=='AbortError')error.value=e.message}
  finally{if(current===captchaController)captchaLoading.value=false}
}
async function query(){
  if(submitting.value||!challenge.value)return
  error.value='';submitting.value=true;queryController?.abort();queryController=new AbortController();const turn=++requestTurn
  try{const data=await publicRequest('/query',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({number:number.value,suffix:suffix.value,challenge_id:challenge.value.id,captcha:captcha.value}),signal:queryController.signal});if(disposed||turn!==requestTurn)return;linkedToken.value='';accept(data);router.replace({path:'/lookup',hash:'#ref='+encodeURIComponent(data.order.number)})}
  catch(e){if(!disposed&&turn===requestTurn&&e.name!=='AbortError'){error.value=e.message;suffix.value='';await loadCaptcha()}}
  finally{if(turn===requestTurn)submitting.value=false}
}
function accept(data){token.value=data.token;order.value=data.order;number.value=data.order.number;expires.value=Date.parse(data.expires_at);offset=Date.parse(data.server_time)-Date.now();checked.value=Date.now();stale.value=false;suffix.value='';captcha.value='';challenge.value=null;startPoll()}
async function openLink(){if(submitting.value||!linkedToken.value)return;submitting.value=true;error.value='';pollController?.abort();clearTimeout(timer);queryController?.abort();queryController=new AbortController();const turn=++requestTurn;try{const data=await publicRequest('/access',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({token:linkedToken.value}),signal:queryController.signal});if(disposed||turn!==requestTurn)return;accept(data)}catch(e){if(!disposed&&turn===requestTurn&&e.name!=='AbortError'){token.value='';order.value=null;error.value=e.message;await loadCaptcha()}}finally{if(turn===requestTurn)submitting.value=false}}
function startPoll(){clearTimeout(timer);pollController?.abort();if(!token.value||document.hidden||disposed)return;pollController=new AbortController();const current=pollController;polling.value=true;publicRequest(`/view?version=${order.value.version}&wait=20`,{headers:{'X-Query-Token':token.value},signal:current.signal}).then(data=>{if(current.signal.aborted||disposed)return;if(data.changed)order.value=data.order;offset=Date.parse(data.server_time)-Date.now();checked.value=Date.now();stale.value=false}).catch(e=>{if(e.name==='AbortError')return;if(e.status===401){if(linkedToken.value)openLink();else{leave();error.value=e.message}}else stale.value=true}).finally(()=>{if(current.signal.aborted||disposed)return;polling.value=false;if(token.value)timer=setTimeout(startPoll,stale.value?5000:700)})}
function refreshNow(){startPoll()}
function clearResult(){requestTurn++;queryController?.abort();pollController?.abort();captchaController?.abort();clearTimeout(timer);token.value='';order.value=null;polling.value=false;submitting.value=false;error.value='';suffix.value='';challenge.value=null}
function fragmentChanged(initial=false){
  const params=new URLSearchParams(route.hash.slice(1)),access=params.get('access'),prefill=params.get('ref')
  if(params.has('access')){
    if(access&&/^ot_[A-Za-z0-9_-]{43}$/.test(access)){
      if(access!==linkedToken.value){clearResult();linkedToken.value=access;openLink()}
    }else{clearResult();linkedToken.value='';loadCaptcha();error.value='链接格式不正确。请向记录管理人获取有效链接，或使用下方表单查询。'}
    return
  }
  const nextNumber=prefill&&prefill.length<=64?prefill:''
  if(initial||linkedToken.value||nextNumber!==number.value){clearResult();linkedToken.value='';number.value=nextNumber;loadCaptcha()}
}
function leave(){clearResult();linkedToken.value='';router.replace({path:'/lookup',hash:number.value?'#ref='+encodeURIComponent(number.value):''});loadCaptcha()}
function checkExpiry(){if(token.value&&!submitting.value&&!document.hidden&&Date.now()+offset>=expires.value){if(linkedToken.value)openLink();else{leave();error.value='本次查询授权已到期，请重新输入查询信息。'}return true}return false}
function visible(){if(document.hidden){pollController?.abort();clearTimeout(timer);polling.value=false}else if(!checkExpiry()&&token.value)startPoll()}
watch(()=>route.hash,()=>fragmentChanged())
onMounted(()=>{fragmentChanged(true);tick=setInterval(()=>{clock.value=Date.now();checkExpiry()},1000);document.addEventListener('visibilitychange',visible);window.addEventListener('online',visible)})
onBeforeUnmount(()=>{disposed=true;requestTurn++;captchaController?.abort();queryController?.abort();pollController?.abort();clearTimeout(timer);clearInterval(tick);token.value='';linkedToken.value='';suffix.value='';document.removeEventListener('visibilitychange',visible);window.removeEventListener('online',visible)})
</script>
<style src="../assets/records.css"></style>
