(()=>{
 const d=globalThis.CODE_PACKAGE,$=s=>document.getElementById(s),q=new URLSearchParams(location.search),share=/^[a-f0-9-]{36}$/.test(q.get('share')||'')?q.get('share'):''
 let index=Math.max(0,d.files.findIndex(f=>f.path===d.main_file)),allowed=false,active=true
 try{allowed=localStorage.getItem('harness-page-analytics')==='allowed'}catch{}
 $('title').textContent=d.title;$('summary').textContent=d.summary;document.title=d.title+' · v'+d.version+'｜Harness 代码镜像'
 $('original').href=d.origin+'/code/'+encodeURIComponent(d.slug)+'?'+new URLSearchParams({v:d.version,share,view:q.get('view')==='quick'?'quick':'full'})
 document.body.classList.toggle('quick',q.get('view')==='quick')
 function notice(t){$('notice').textContent=t}
 function event(kind){if(!allowed||!active)return;fetch(d.origin+'/api/v1/code/mirror-events/'+encodeURIComponent(d.slug),{method:'POST',credentials:'omit',headers:{'Content-Type':'text/plain'},body:JSON.stringify({event_id:crypto.randomUUID(),revision:d.version,share,kind}),keepalive:true}).catch(()=>{})}
 function privacy(){$('privacy').textContent='可选交互统计'+(allowed?'已开启':'未开启')+'：记录浏览、复制成功、运行入口及镜像下载点击次数，不记录代码内容和访客身份。';$('analytics').textContent=allowed?'关闭交互统计':'开启交互统计'}
 $('analytics').onclick=()=>{try{localStorage.setItem('harness-page-analytics',allowed?'denied':'allowed');allowed=!allowed;privacy();if(allowed)event('view')}catch{notice('浏览器不允许保存选择')}};privacy()
 function renderCode(){const code=d.files[index].content,find=$('search').value.toLowerCase();$('code').replaceChildren();let found=0;code.split('\n').forEach((line,i)=>{const row=document.createElement('span');row.className='line';if(find&&line.toLowerCase().includes(find)){row.classList.add('matched');found++}const n=document.createElement('a');n.textContent=i+1;n.href='#L'+(i+1);row.id='L'+(i+1);const text=document.createElement('span');text.textContent=line||' ';row.append(n,text);$('code').append(row)});$('matches').textContent=find?found+'行匹配':''}
 d.files.forEach((f,i)=>{const o=document.createElement('option');o.value=i;o.textContent=f.path;$('files').append(o)})
 function choose(){$('files').value=index;$('filename').textContent=d.files[index].path;$('single').href='./'+d.downloads[index].url;$('single').download=d.files[index].path.split('/').pop();$('search').value='';renderCode()}
 $('files').onchange=()=>{index=Number($('files').value);choose()};$('search').oninput=renderCode;$('wrap').onchange=()=>{$('code').classList.toggle('wrap',$('wrap').checked)}
 async function copy(value){try{await navigator.clipboard.writeText(value);notice('已复制');event('copy')}catch{notice('复制失败，请选择文本手动复制')}}
 $('copy').onclick=()=>copy(d.files[index].content);$('single').onclick=() =>event('mirror_download');$('zip').onclick=()=>event('mirror_download');$('mode').onclick=()=>document.body.classList.toggle('quick');$('theme').onclick=()=>document.body.classList.toggle('dark');$('run').onclick=()=>{event('run_click');$('guide').scrollIntoView({behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth'})}
 function paragraphs(host,text){for(const s of (text||'').split('\n\n')){const p=document.createElement('p');p.textContent=s;host.append(p)}}
 paragraphs($('readme'),d.readme||'暂无额外说明');paragraphs($('releaseText'),d.release_note||'暂无更新说明')
 const names={prerequisites:'1 · 准备环境与依赖',windows:'Windows运行',macos:'macOS运行',linux:'Linux运行',expected:'3 · 预期结果',troubleshooting:'常见问题',hardware:'硬件与接线',build:'编译步骤',flash:'烧录与调试'}
 for(const [key,value] of Object.entries(d.guide)){if(!value)continue;const section=document.createElement('section'),h=document.createElement('h3');h.textContent=names[key];section.append(h);if(['windows','macos','linux'].includes(key)){const pre=document.createElement('pre'),button=document.createElement('button');pre.textContent=value;button.textContent='复制运行命令';button.onclick=()=>copy(value);section.append(pre,button)}else paragraphs(section,value);$('steps').append(section)}
 if(!Object.values(d.guide).some(Boolean))paragraphs($('steps'),'作者尚未填写运行指南，请查看项目文件。')
 if((d.images||[]).length||(d.videos||[]).length)$('demos').hidden=false
 for(const image of d.images||[]){const figure=document.createElement('figure'),img=document.createElement('img'),caption=document.createElement('figcaption');img.src=image.url;img.alt=image.alt||'实机演示';img.loading='lazy';caption.textContent=image.alt||'';figure.append(img,caption);$('gallery').append(figure)}
 for(const video of d.videos||[]){try{const url=new URL(video.url);if(url.protocol!=='https:')continue;const a=document.createElement('a');a.href=url.href;a.target='_blank';a.rel='noopener noreferrer';a.textContent=(video.title||'观看演示视频')+' ↗';$('videos').append(a)}catch{}}
 choose();event('view')
 fetch(d.origin+'/api/v1/code/mirror-status/'+encodeURIComponent(d.slug)+'?v='+d.version,{credentials:'omit',cache:'no-store'}).then(r=>{if(!r.ok)throw Error();return r.json()}).then(s=>{if(!s.enabled){active=false;$('content').hidden=true;$('status').textContent='此镜像版本已被撤回或未确认发布，请查看主站。'}else $('status').textContent='已核对：固定版本 v'+d.version+' · 静态镜像'}).catch(()=>{$('status').textContent='未能核对主站状态，当前展示静态副本；请以主站最新发布状态为准。'})
})()
