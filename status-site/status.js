'use strict';
const $ = id => document.getElementById(id);
const definitions = {api:['应用进程','应用内部进程自检'],database:['数据服务','连接与基本查询'],storage:['附件存储','目录可用性与空间余量'],ip_database:['登录地区查询','本地 IPv4 / IPv6 数据文件']};
const names = {operational:'正常',degraded:'需要留意',unavailable:'异常',unknown:'尚未确认',disabled:'已停用'};
let data=null, connected=false, received=0, shortStatus='unknown',shortReceived=0, controller, timer, generation=0;
function node(tag,text,cls){const e=document.createElement(tag);if(text)e.textContent=text;if(cls)e.className=cls;return e}
function format(value){return value?new Intl.DateTimeFormat('zh-CN',{timeZone:'Asia/Shanghai',dateStyle:'medium',timeStyle:'short',hour12:false}).format(new Date(value)):'等待首个样本'}
function render(){
 const fresh=connected&&data&&!data.stale&&Date.now()-received+Date.parse(data.server_time)-Date.parse(data.checked_at)<180000;
 const components=Object.entries(definitions).map(([key,[name,note]])=>({key,name,note,status:fresh?(data.components.find(c=>c.key===key)?.status||'unknown'):'unknown'}));
 components.push({key:'shortlink',name:'短链服务',note:'独立查询短链服务运行开关；不执行创建或跳转',status:Date.now()-shortReceived<180000?shortStatus:'unknown'});
 const overall=!fresh?'unknown':data.maintenance?'maintenance':components.some(c=>c.status==='unknown')?'unknown':components.some(c=>c.status!=='operational')?'degraded':'operational';
 $('summary').className='summary '+overall;
 $('headline').textContent={unknown:'暂时无法确认服务状态',maintenance:'网站正在维护',degraded:'部分服务需要留意',operational:'当前检查的服务运行正常'}[overall];
 $('description').textContent=fresh?'结果来自最近一次内部检查；未采样时段不作正常推定。':'连接失败或样本已过期。主站或短链状态尚未确认；旧样本仅供参考，请稍后刷新。';
 $('components').replaceChildren(...components.map(c=>{const e=node('article',null,'component'),copy=node('div');copy.append(node('h3',c.name),node('p',c.note));e.append(copy,node('span',names[c.status]||names.unknown,Object.hasOwn(names,c.status)?c.status:'unknown'));return e}));
 $('checked').textContent=format(data?.checked_at);
 $('short-note').textContent='短链最近查询：'+(shortReceived?new Intl.DateTimeFormat('zh-CN',{timeZone:'Asia/Shanghai',dateStyle:'medium',timeStyle:'medium',hour12:false}).format(shortReceived):'尚未成功取得')+'（北京时间）。主站历史记录保持原有数据来源。';
 if(fresh){const seconds=data.process_uptime_seconds+Math.floor((Date.now()-received)/1000);$('uptime').textContent=`${Math.floor(seconds/86400)}天 ${Math.floor(seconds%86400/3600)}时 ${Math.floor(seconds%3600/60)}分`}else $('uptime').textContent='—';
 $('maintenance').hidden=!data?.maintenance;
 if(data?.maintenance){$('maintenance-title').textContent=data.maintenance.title;$('maintenance-reason').textContent=data.maintenance.reason;$('maintenance-end').textContent=data.maintenance.ends_at?'预计结束 '+format(data.maintenance.ends_at):'恢复时间以实际验证结果为准'}
 $('days').replaceChildren(...(data?.history||[]).map(d=>{const e=node('article',null,'day'+(!d.samples?' empty':d.issues?' issue':''));e.append(node('span',d.date.slice(5)),node('i'),node('strong',d.samples?d.passed+' 正常':'暂无样本'),node('small',d.issues?d.issues+' 异常样本':d.samples?'已收到的检查样本':'未采样时段未知'));return e}));
}
async function load(){
 clearTimeout(timer);controller?.abort();controller=new AbortController();const current=controller,turn=++generation;$('refresh').disabled=true;const timeout=setTimeout(()=>current.abort(),8000);
 const main=async()=>{try{const r=await fetch('/api/v1/system/status',{cache:'no-store',signal:current.signal});if(!r.ok)throw Error('Unavailable');const result=await r.json();if(!Array.isArray(result.components)||!Array.isArray(result.history))throw Error('Invalid response');if(turn!==generation)return;data=result;connected=true;received=Date.now();render();}catch{if(turn===generation){connected=false;render();}}};
 const short=async()=>{try{const r=await fetch('/api/shortlink/status',{cache:'no-store',signal:current.signal});const result=await r.json();let state;if(result.error==='service_disabled'||(result.service==='shortlink'&&result.enabled===false&&result.status==='disabled'))state='disabled';else if(r.ok&&result.service==='shortlink'&&result.enabled===true&&result.status==='running')state='operational';else throw Error('Invalid shortlink response');if(turn===generation){shortStatus=state;shortReceived=Date.now();render();}}catch{if(turn===generation){shortStatus='unknown';render();}}};
 try{await Promise.allSettled([main(),short()]);}finally{clearTimeout(timeout);if(turn===generation){$('refresh').disabled=false;render();timer=setTimeout(()=>{if(!document.hidden)load()},60000);}}
}

function clock(){const now=Date.now();$('clock').textContent=new Intl.DateTimeFormat('zh-CN',{timeZone:'Asia/Shanghai',hour:'2-digit',minute:'2-digit',second:'2-digit',hour12:false}).format(now);$('date').textContent=new Intl.DateTimeFormat('zh-CN',{timeZone:'Asia/Shanghai',dateStyle:'full'}).format(now);if(data)render()}
$('refresh').addEventListener('click',load);document.addEventListener('visibilitychange',()=>{if(!document.hidden)load()});window.addEventListener('online',load);clock();setInterval(clock,1000);load();
