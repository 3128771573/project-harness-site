import {parseCode,codeFor,endpoint} from './engine.js';
const $=id=>document.getElementById(id),input=$('input'),ictx=input.getContext('2d'),output=$('output'),ctx=output.getContext('2d');
let coeffs=[],points=[],imageMode=false,tool='free',crop=null,drag=null,snapshot=null,worker=null,job=0,playing=!matchMedia('(prefers-reduced-motion: reduce)').matches,t=0,last=0,growElapsed=0,trace=[],traceN=0,traceCount=720,lastGrow=0,uploadId=0;
const reducedMotion=matchMedia('(prefers-reduced-motion: reduce)').matches;
let dirty=true,mainVisible=true,cameraX=0,cameraY=0,outputExpanded=false,inspected=-1,traceExtent=210,tracePath=null,traceVersion=0,traceRequest=0,requestedN=-1,polar=[];
const traceWorker=new Worker(new URL('./trace-worker.js?v=3',import.meta.url),{type:'module'});
traceWorker.onmessage=({data:d})=>{if(d.model!==traceVersion||d.id!==traceRequest)return;trace=[];tracePath=new Path2D();for(let i=0;i<d.points.length;i+=2){const p=[d.points[i],d.points[i+1]];trace.push(p);i?tracePath.lineTo(...p):tracePath.moveTo(...p);}traceN=d.n;traceExtent=d.extent;dirty=true;};
traceWorker.onerror=()=>{status('轨迹线程异常，请刷新后重试。');};
const status=message=>{$('status').textContent=message;};
let sourcePreset=false,undoStack=[],redoStack=[],autoTimer=0,expanded=false,scrubbing=false,seekTarget=null,preview=!playing;
const colors=()=>({bg:$('bgColor').value,circle:$('circleColor').value,vector:$('vectorColor').value,trace:$('traceColor').value,grid:$('gridColor').value,pen:$('penColor').value});
function saveState(){return {points:points.slice(),imageMode,crop:crop?{...crop}:null,snapshot: snapshot||ictx.getImageData(0,0,640,400),sourcePreset};}
function remember(){undoStack.push(saveState());if(undoStack.length>16)undoStack.shift();redoStack=[];syncHistory();}
function syncHistory(){$('undo').disabled=!undoStack.length;$('redo').disabled=!redoStack.length;}
function applyState(st){points=st.points;imageMode=st.imageMode;crop=st.crop;snapshot=st.snapshot;sourcePreset=st.sourcePreset;ictx.putImageData(snapshot,0,0);showCrop();$('sourceInfo').textContent='已恢复画板';autoCompute();syncHistory();}
function autoCompute(){clearTimeout(autoTimer);if(!$('autoCompute').checked)return;autoTimer=setTimeout(()=>{if(imageMode||points.length>=3)compute();},260);}
function paintInput(){
 ictx.fillStyle='#0b1219';ictx.fillRect(0,0,640,400);ictx.strokeStyle=colors().pen;ictx.lineWidth=2.6;ictx.lineJoin='round';ictx.lineCap='round';ictx.beginPath();
 // Preview the same polyline sent to the DFT worker. Curve-fitting here rounds
 // rectangle/letter corners and makes the preview disagree with reconstruction.
 if(points.length){ictx.moveTo(...points[0]);for(let i=1;i<points.length;i++)ictx.lineTo(...points[i]);}ictx.stroke();
}
function showCrop(){if(!crop)return;ictx.fillStyle='#79dfc51c';ictx.fillRect(crop.x,crop.y,crop.w,crop.h);ictx.strokeStyle='#f1cb80';ictx.setLineDash([6,5]);ictx.strokeRect(crop.x,crop.y,crop.w,crop.h);ictx.setLineDash([]);}
function pointer(e){const r=input.getBoundingClientRect();return [Math.max(0,Math.min(639,(e.clientX-r.left)*640/r.width)),Math.max(0,Math.min(399,(e.clientY-r.top)*400/r.height))];}
input.addEventListener('pointerdown',e=>{if(e.button!==0)return;clearTimeout(autoTimer);remember();if(crop){crop=null;ictx.putImageData(snapshot,0,0);}if(tool!=='crop'&&(imageMode||sourcePreset||!$('append').checked)){imageMode=false;sourcePreset=false;points=[];paintInput();}drag={start:pointer(e),base:points.slice(),path:[],saved:ictx.getImageData(0,0,640,400)};input.setPointerCapture(e.pointerId);if(tool==='free')drag.path.push(drag.start);});
function drawMove(e){if(!drag)return;const p=pointer(e),[x,y]=drag.start;if(tool==='crop'){ictx.putImageData(drag.saved,0,0);crop={x:Math.round(Math.min(x,p[0])),y:Math.round(Math.min(y,p[1])),w:Math.round(Math.abs(x-p[0])),h:Math.round(Math.abs(y-p[1]))};showCrop();return;}
 if(tool==='free'){const coalesced=e.getCoalescedEvents?.(),events=coalesced?.length?coalesced:[e];for(const ev of events){const q=pointer(ev);if(!drag.path.length||Math.hypot(q[0]-drag.path.at(-1)[0],q[1]-drag.path.at(-1)[1])>1)drag.path.push(q);}points=drag.base.concat(drag.path);}else if(tool==='line')points=drag.base.concat([drag.start,[(x+p[0])/2,(y+p[1])/2],p]);else if(tool==='rect')points=drag.base.concat([[x,y],[p[0],y],p,[x,p[1]],[x,y]]);else {const r=Math.min(Math.hypot(p[0]-x,p[1]-y),x,640-x,y,400-y);points=drag.base.concat(Array.from({length:201},(_,i)=>[x+r*Math.cos(i*Math.PI/100),y+r*Math.sin(i*Math.PI/100)]));}if(points.length>20000)points=points.filter((_,i)=>i%2===0);paintInput();}
input.addEventListener('pointermove',drawMove);
function finish(e){if(!drag)return;drawMove(e);snapshot=tool==='crop'?drag.saved:ictx.getImageData(0,0,640,400);drag=null;$('sourceInfo').textContent=crop?`裁剪 ${crop.w} × ${crop.h}`:`手绘 ${points.length} 点`;autoCompute();}
input.addEventListener('pointerup',finish);input.addEventListener('pointercancel',()=>{if(drag){drag=null;const st=undoStack.pop();if(st)applyState(st);}});
document.querySelectorAll('[data-tool]').forEach(b=>b.onclick=()=>{tool=b.dataset.tool;document.querySelectorAll('[data-tool]').forEach(x=>x.setAttribute('aria-pressed',String(x===b)));$('drawHint').textContent={free:'拖动自由绘制，松手后自动计算',line:'按住起点，拖向终点',circle:'从圆心向外拖动确定半径',rect:'拖动对角线绘制矩形',crop:'拖动选择需要提取的区域'}[tool];});
$('undo').onclick=()=>{if(!undoStack.length)return;clearTimeout(autoTimer);redoStack.push(saveState());applyState(undoStack.pop());};
$('redo').onclick=()=>{if(!redoStack.length)return;clearTimeout(autoTimer);undoStack.push(saveState());applyState(redoStack.pop());};
$('uncrop').onclick=()=>{if(crop&&snapshot){remember();ictx.putImageData(snapshot,0,0);}crop=null;$('sourceInfo').textContent='已取消裁剪';autoCompute();};
$('clear').onclick=()=>{remember();clearTimeout(autoTimer);uploadId++;job++;worker?.terminate();$('compute').disabled=false;imageMode=false;sourcePreset=false;crop=null;points=[];paintInput();snapshot=ictx.getImageData(0,0,640,400);$('sourceInfo').textContent='空白画板';status('画板已清空。撤销可恢复上一张图案。');};
function expandDrawing(){expanded=!expanded;$('sourcePanel').classList.toggle('expanded',expanded);document.body.classList.toggle('drawing-expanded',expanded);$('expandDraw').setAttribute('aria-expanded',String(expanded));$('expandDraw').textContent=expanded?'× 收起画板':'⛶ 展开画板';}
$('expandDraw').onclick=expandDrawing;
document.addEventListener('keydown',e=>{if(expanded&&e.key==='Tab'){const els=[...$('sourcePanel').querySelectorAll('button:not(:disabled),input:not(:disabled),select')].filter(el=>el.getClientRects().length);const first=els[0],end=els.at(-1);if(e.shiftKey&&document.activeElement===first){e.preventDefault();end.focus();}else if(!e.shiftKey&&document.activeElement===end){e.preventDefault();first.focus();}}if(e.key==='Escape'&&outputExpanded){expandOutput();$('expandOutput').focus();return;}if(e.key==='Escape'&&expanded){expandDrawing();$('expandDraw').focus();return;}if(/INPUT|TEXTAREA|SELECT/.test(document.activeElement?.tagName))return;if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='z'){e.preventDefault();(e.shiftKey?$('redo'):$('undo')).click();}if(e.code==='Space'){e.preventDefault();$('play').click();}});
$('upload').onchange=async e=>{const file=e.target.files[0];e.target.value='';if(!file)return;const id=++uploadId;if(!['image/png','image/jpeg'].includes(file.type)||file.size>12*1024*1024){status('请选择不超过 12 MB 的 JPG 或 PNG 图片。');return;}try{const bitmap=await createImageBitmap(file,{resizeWidth:640,resizeQuality:'high'});if(id!==uploadId){bitmap.close();return;}if(bitmap.height>6000){bitmap.close();throw Error('图片比例过于极端，请先裁剪。');}remember();sourcePreset=false;const scale=Math.min(640/bitmap.width,400/bitmap.height);ictx.fillStyle='#fff';ictx.fillRect(0,0,640,400);ictx.drawImage(bitmap,(640-bitmap.width*scale)/2,(400-bitmap.height*scale)/2,bitmap.width*scale,bitmap.height*scale);bitmap.close();imageMode=true;points=[];crop=null;snapshot=ictx.getImageData(0,0,640,400);$('sourceInfo').textContent='图片就绪 · 可框选裁剪';status('图片已在本地载入。');autoCompute();}catch(err){status('图片读取失败：'+err.message);}};
function preset(name){clearTimeout(autoTimer);remember();sourcePreset=true;uploadId++;crop=null;imageMode=false;points=[];if(name==='hello'){// Single continuous outlined H: a compact letterform preset.
 points=[[200,80],[250,80],[250,170],[390,170],[390,80],[440,80],[440,320],[390,320],[390,220],[250,220],[250,320],[200,320],[200,80]];
 }else for(let i=0;i<=600;i++){const a=i*Math.PI*2/600;if(name==='heart')points.push([320+9*16*Math.sin(a)**3,210-9*(13*Math.cos(a)-5*Math.cos(2*a)-2*Math.cos(3*a)-Math.cos(4*a))]);else {const j=i/60,k=Math.floor(j)%10,u=j-Math.floor(j),a1=k*Math.PI/5-Math.PI/2,a2=(k+1)*Math.PI/5-Math.PI/2,r1=k%2?65:150,r2=k%2?150:65;points.push([320+(1-u)*r1*Math.cos(a1)+u*r2*Math.cos(a2),200+(1-u)*r1*Math.sin(a1)+u*r2*Math.sin(a2)]);}}
 paintInput();snapshot=ictx.getImageData(0,0,640,400);$('sourceInfo').textContent=name==='hello'?'H 字母线稿':name==='heart'?'爱心预设':'星形预设';compute();}
document.querySelectorAll('[data-preset]').forEach(b=>b.onclick=()=>preset(b.dataset.preset));
function compute(){if(!window.Worker){status('当前浏览器不支持 Web Worker，请使用较新的浏览器。');return;}if(crop&&(crop.w<8||crop.h<8)){status('裁剪区域太小，请重新框选。');return;}worker?.terminate();const id=++job;$('compute').disabled=true;status('正在本地提取轮廓与计算 DFT…');worker=new Worker(new URL('./worker.js',import.meta.url),{type:'module'});worker.onmessage=({data})=>{if(data.id!==job)return;$('compute').disabled=false;if(data.error){status(data.error);worker.terminate();return;}coeffs=data.coeffs;$('sampleInfo').textContent=data.points.length+' 点';ready();status('计算完成。所有图像与系数均留在浏览器内。');worker.terminate();};worker.onerror=()=>{$('compute').disabled=false;status('计算线程未能启动，请刷新或换用新版浏览器。');worker.terminate();};let payload={id,samples:+$('samples').value};if(imageMode){if(crop)ictx.putImageData(snapshot,0,0);const r=crop||{x:0,y:0,w:640,h:400},img=ictx.getImageData(r.x,r.y,r.w,r.h);showCrop();payload={...payload,image:img.data,w:img.width,h:img.height};worker.postMessage(payload,[img.data.buffer]);}else {payload.points=crop?points.filter(([x,y])=>x>=crop.x&&x<=crop.x+crop.w&&y>=crop.y&&y<=crop.y+crop.h):points;worker.postMessage(payload);}}
$('compute').onclick=compute;
function selected(){return Math.min(+$('terms').value,coeffs.length);}
function restart(){dirty=true;t=0;growElapsed=0;traceN=0;last=0;lastGrow=0;seekTarget=null;preview=!playing;}
function ready(){traceVersion++;traceRequest++;requestedN=-1;trace=[];tracePath=null;polar=coeffs.map(([f,re,im])=>[f,Math.hypot(re,im),Math.atan2(im,re),re,im]);traceWorker.postMessage({model:traceVersion,coeffs});window.fourierModel={coeffs:coeffs.map(c=>c.slice()),n:selected()};document.dispatchEvent(new CustomEvent('fourier-model',{detail:window.fourierModel}));const n=Math.min(+$('terms').value||80,coeffs.length);$('terms').max=coeffs.length;$('nValue').max=coeffs.length;$('terms').value=n;$('nValue').value=n;$('shareLink').value='';$('qr').hidden=true;restart();}
function setTerms(v){dirty=true;const n=Math.round(Math.max(1,Math.min(coeffs.length||512,Number(v)||1)));$('terms').value=n;$('nValue').value=n;traceN=0;growElapsed=6;preview=false;document.dispatchEvent(new CustomEvent('fourier-terms',{detail:n}));}
$('terms').oninput=()=>setTerms($('terms').value);$('nValue').onchange=()=>setTerms($('nValue').value);$('nValue').onkeydown=e=>{if(e.key==='Enter'){$('nValue').blur();}};
function setSpeed(v){const speed=Math.max(.5,Math.min(5,Number(v)||1));$('speed').value=speed;$('speedValue').value=speed;}
$('speed').oninput=()=>setSpeed($('speed').value);$('speedValue').onchange=()=>setSpeed($('speedValue').value);$('grow').onchange=restart;$('speedValue').onkeydown=e=>{if(e.key==='Enter')$('speedValue').blur();};$('aspect').onchange=()=>{const ratio={wide:1.6,square:1,portrait:.8}[$('aspect').value];output.style.height=Math.min(800,output.clientWidth/ratio)+'px';};
$('zoom').oninput=()=>{$('zoomValue').textContent=$('zoom').value;};$('lineWidth').oninput=()=>{$('widthValue').textContent=$('lineWidth').value;};
$('play').onclick=()=>{playing=!playing;preview=false;$('play').textContent=playing?'Ⅱ 暂停':'▶ 继续';last=0;};$('reset').onclick=restart;
$('progress').onclick=()=>{const open=$('progress').getAttribute('aria-expanded')!=='true';$('progress').setAttribute('aria-expanded',String(open));$('timeline').classList.toggle('open',open);$('seek').disabled=!open;};$('seek').disabled=true;
$('seek').addEventListener('pointerdown',()=>{scrubbing=true;preview=false;});
$('seek').oninput=()=>{dirty=true;preview=false;seekTarget=+$('seek').value/1000*Math.PI*2;growElapsed=6;};
$('seek').onchange=()=>{dirty=true;if(seekTarget!==null)t=seekTarget;seekTarget=null;scrubbing=false;last=0;};
window.addEventListener('pointerup',()=>{if(scrubbing){scrubbing=false;last=0;}});window.addEventListener('pointercancel',()=>{scrubbing=false;});
const palettes={mint:['#0b1219','#4a9fb5','#f1cb80','#ff7f91','#263641','#79dfc5'],neon:['#100c22','#9670ef','#63eadc','#f977dd','#30234b','#d69afa'],paper:['#f4f1e8','#7c9ab7','#bd8632','#bb4b53','#d8d3c7','#79dfc5']};
document.querySelectorAll('[data-palette]').forEach(b=>b.onclick=()=>{['bgColor','circleColor','vectorColor','traceColor','gridColor','penColor'].forEach((id,i)=>$(id).value=palettes[b.dataset.palette][i]);if(!imageMode){paintInput();snapshot=ictx.getImageData(0,0,640,400);showCrop();}});
$('penColor').oninput=()=>{if(!imageMode){paintInput();snapshot=ictx.getImageData(0,0,640,400);showCrop();}};
$('savePNG').onclick=()=>{const a=document.createElement('a');a.download='fourier-canvas.png';a.href=output.toDataURL('image/png');a.click();status('画布 PNG 已生成。');};
const view={};
function refreshView(){Object.assign(view,colors(),{circles:$('showCircles').checked,vectors:$('showVectors').checked,showGrid:$('showGrid').checked,ghost:$('showGhost').checked,zoom:+$('zoom').value/100,lineWidth:+$('lineWidth').value,follow:$('followPen').checked});dirty=true;}
refreshView();document.addEventListener('input',refreshView);document.addEventListener('change',refreshView);document.addEventListener('click',()=>{refreshView();});
new IntersectionObserver(entries=>{mainVisible=entries[0].isIntersecting;last=0;dirty=true;},{rootMargin:'100px'}).observe(output);
new ResizeObserver(()=>{dirty=true;}).observe(output);
document.addEventListener('fourier-select',e=>{inspected=e.detail;dirty=true;});
function expandOutput(){outputExpanded=!outputExpanded;output.closest('.stage').classList.toggle('output-expanded',outputExpanded);document.body.classList.toggle('output-expanded-body',outputExpanded);$('expandOutput').textContent=outputExpanded?'× 收起画布':'⛶ 放大画布';$('expandOutput').setAttribute('aria-expanded',String(outputExpanded));dirty=true;last=0;}
$('expandOutput').onclick=expandOutput;
$('followPen').onchange=()=>{if($('followPen').checked&&+$('zoom').value<200){$('zoom').value=250;$('zoomValue').textContent='250';}refreshView();};
function makeTrace(n){if(n===requestedN)return;requestedN=n;traceWorker.postMessage({model:traceVersion,id:++traceRequest,n});}
function textIf(id,value){const el=$(id);if(el.textContent!==value)el.textContent=value;}
let cameraAnimating=false;
let uiLast=0,lastPercent='',frameCount=0,frameSample=performance.now();
function render(now){requestAnimationFrame(render);if(document.hidden||!mainVisible){last=0;return;}const dt=last?Math.min((now-last)/1000,.05):0;last=now;const n=selected();if(!n)return;
 const movingCamera=dirty||cameraAnimating;
 if(!playing&&seekTarget===null&&!dirty&&!movingCamera)return;dirty=false;
 const duration=10/(+$('speed').value);
 if(seekTarget!==null){t+=(seekTarget-t)*(1-Math.exp(-Math.max(dt,.016)/.04));if(Math.abs(t-seekTarget)<.0002){t=seekTarget;seekTarget=null;}}else if(playing&&!scrubbing){if($('grow').checked&&growElapsed<6)growElapsed+=dt;else t+=dt*2*Math.PI/duration;if(t>2*Math.PI)t=0;}
 const growing=$('grow').checked&&growElapsed<6,active=growing?Math.max(1,Math.round(n*growElapsed/6)):n;
 if(active!==requestedN&&(!growing||now-lastGrow>85)){makeTrace(active);lastGrow=now;}
 const dpr=Math.min(devicePixelRatio||1,2),w=output.clientWidth,h=output.clientHeight;if(output.width!==Math.round(w*dpr)||output.height!==Math.round(h*dpr)){output.width=Math.round(w*dpr);output.height=Math.round(h*dpr);}ctx.setTransform(dpr,0,0,dpr,0,0);ctx.fillStyle=view.bg;ctx.fillRect(0,0,w,h);
 const circles=new Path2D(),vectors=new Path2D();let x=0,y=0,highlight=null;
 for(let i=0;i<active;i++){const [f,r,phase,re,im]=polar[i],a=t*f,cs=Math.cos(a),sn=Math.sin(a),xx=x+re*cs-im*sn,yy=y+re*sn+im*cs;if(view.circles){circles.moveTo(x+r,y);circles.arc(x,y,r,0,Math.PI*2);}if(view.vectors){vectors.moveTo(x,y);vectors.lineTo(xx,yy);}if(i===inspected)highlight={x,y,xx,yy,r};x=xx;y=yy;}
 const end=[x,y],targetX=view.follow?x:0,targetY=view.follow?y:0,ease=reducedMotion?1:1-Math.exp(-Math.max(dt,.016)/.065);
 cameraX+=(targetX-cameraX)*ease;cameraY+=(targetY-cameraY)*ease;if(Math.abs(targetX-cameraX)<.001)cameraX=targetX;if(Math.abs(targetY-cameraY)<.001)cameraY=targetY;cameraAnimating=Math.abs(targetX-cameraX)>.001||Math.abs(targetY-cameraY)>.001;
 const scale=Math.min(w,h)/(traceExtent*2+60)*view.zoom;
 output.dataset.follow=view.follow?'true':'false';output.dataset.cameraX=cameraX.toFixed(3);output.dataset.cameraY=cameraY.toFixed(3);
 if(view.showGrid){const gx=w/2-cameraX*scale,gy=h/2-cameraY*scale;ctx.strokeStyle=view.grid;ctx.lineWidth=.7;ctx.beginPath();for(let xx=((gx%40)+40)%40;xx<w;xx+=40){ctx.moveTo(xx,0);ctx.lineTo(xx,h);}for(let yy=((gy%40)+40)%40;yy<h;yy+=40){ctx.moveTo(0,yy);ctx.lineTo(w,yy);}ctx.stroke();}
 ctx.save();ctx.translate(w/2-cameraX*scale,h/2-cameraY*scale);ctx.scale(scale,scale);ctx.lineWidth=1/scale;
 if(view.circles){ctx.strokeStyle=view.circle;ctx.globalAlpha=.48;ctx.stroke(circles);}if(view.vectors){ctx.strokeStyle=view.vector;ctx.globalAlpha=.85;ctx.stroke(vectors);}ctx.globalAlpha=1;
 if(highlight){ctx.lineWidth=2/scale;ctx.strokeStyle=view.vector;ctx.beginPath();ctx.arc(highlight.x,highlight.y,highlight.r,0,Math.PI*2);ctx.moveTo(highlight.x,highlight.y);ctx.lineTo(highlight.xx,highlight.yy);ctx.stroke();}
 if(view.ghost&&tracePath){ctx.strokeStyle=view.trace;ctx.globalAlpha=.16;ctx.stroke(tracePath);ctx.globalAlpha=1;}
 ctx.strokeStyle=view.trace;ctx.lineWidth=view.lineWidth/scale;ctx.lineJoin='round';ctx.lineCap='round';ctx.beginPath();const count=(growing||preview)?trace.length:Math.min(trace.length,Math.floor(t/(Math.PI*2)*traceCount)+1);for(let i=0;i<count;i++)i?ctx.lineTo(...trace[i]):ctx.moveTo(...trace[i]);if(count>1&&!preview&&!growing)ctx.lineTo(...end);ctx.stroke();ctx.fillStyle=view.vector;ctx.beginPath();ctx.arc(...end,3/scale,0,Math.PI*2);ctx.fill();ctx.restore();
 if(now-uiLast>70||!playing){textIf('activeTerms',active+' / '+n);textIf('renderInfo',growing?'频率逐项叠加':active+' 项 · 圆与向量由你控制');const percent=(growing?'叠加 '+Math.round(growElapsed/6*100):Math.round(t/(2*Math.PI)*100))+'% ';if(percent!==lastPercent){$('progress').firstChild.nodeValue=percent;lastPercent=percent;}if(!scrubbing&&seekTarget===null)$('seek').value=Math.round(t/(2*Math.PI)*1000);uiLast=now;}
 frameCount++;if(now-frameSample>1000){output.dataset.fps=Math.round(frameCount*1000/(now-frameSample));frameCount=0;frameSample=now;}
}
requestAnimationFrame(render);$('play').textContent=playing?'Ⅱ 暂停':'▶ 继续';syncHistory();document.addEventListener('visibilitychange',()=>{last=0;dirty=true;});
async function copy(text){if(!text){status('请先生成内容。');return;}try{await navigator.clipboard.writeText(text);status('已复制到剪贴板。');}catch{status('浏览器未允许自动复制，请选中输入框内的内容手动复制。');}}
$('export').onclick=()=>{if(!coeffs.length)return;const code=codeFor(coeffs,selected());$('code').value=code;status('已生成 '+selected()+' 项 JSON 系数。');};$('copyCode').onclick=()=>copy($('code').value);
function restore(code){const parsed=parseCode(code);job++;worker?.terminate();$('compute').disabled=false;coeffs=parsed;$('terms').max=parsed.length;$('terms').value=parsed.length;$('sampleInfo').textContent='导入系数';ready();status('已还原 '+coeffs.length+' 项系数；输入画板保留原内容。');}
$('import').onclick=()=>{try{restore($('code').value);}catch(e){status(e.message);}};
function makeLink(maxLength,maxTerms){if(!coeffs.length)throw Error('请先计算图案。');let n=Math.min(selected(),maxTerms);let link;do{const code=codeFor(coeffs,n);link=new URL(location.pathname,location.origin).href+'#c='+btoa(code);if(link.length<=maxLength)break;n--;}while(n>0);if(!n)throw Error('链接仍然过长，请减少项数。');return {link,n};}
const SHORT_API='https://s.platformharness.ltd/api/create';
let shareBusy=false,shortCache=new Map();
function currentCode(){if(!coeffs.length)throw Error('请先计算图案。');return codeFor(coeffs,selected());}
function setShareBusy(busy){shareBusy=busy;for(const id of ['share','qrButton','localLink','shortExpiry'])$(id).disabled=busy;$('share').textContent=busy?'正在生成…':'生成短链';$('share').setAttribute('aria-busy',String(busy));}
function validShort(value){const u=new URL(value);if(u.origin!=='https://s.platformharness.ltd'||u.username||u.password||u.search||u.hash||!/^\/[a-z0-9][a-z0-9_-]{0,31}$/i.test(u.pathname))throw Error('短链服务返回了无效地址。');return u.href;}
async function shortFor(code,expiry){
 if(code.length>6000)throw Error(`当前系数 JSON 为 ${code.length} 字符，超过短链服务的 6000 字符上限。请减少项数，或复制完整 JSON 分享；不会自动删减系数。`);
 const key=expiry+'|'+code,old=shortCache.get(key);if(old&&Date.now()<old.cacheUntil)return old;
 const ctrl=new AbortController(),timer=setTimeout(()=>ctrl.abort(),10000);
 try{const response=await fetch(SHORT_API,{method:'POST',credentials:'omit',headers:{'Content-Type':'application/json'},body:JSON.stringify({base:'https://test.platformharness.ltd/fourier/',data:JSON.parse(code),encoding:'base64',source:'fourier-page',expires_in:expiry}),signal:ctrl.signal});
 const result=await response.json().catch(()=>({}));if(!response.ok){const known={service_disabled:'短链服务已暂停，请使用本地长链接。',rate_limited:'生成过于频繁，请稍后重试或使用本地长链接。',data_too_long:'系数超出服务长度限制，请减少项数或复制 JSON。',target_too_long:'分享目标过长，请减少项数。',host_not_allowed:'短链服务暂不允许此页面地址。',origin_not_allowed:'当前页面来源未获短链服务允许，请使用正式 test 页面。',invalid_expiry:'有效期不符合服务策略，请选择较短时间。'};throw Error(known[result.error]||result.message||'短链生成失败（HTTP '+response.status+'），请使用本地长链接。');}
 if(typeof result.short!=='string')throw Error('短链响应不完整，请稍后重试。');const short=validShort(result.short),expires=result.expires_at?Date.parse(result.expires_at):null;
 const item={short,expires_at:result.expires_at||null,cacheUntil:Math.min(Date.now()+300000,Number.isFinite(expires)?expires:Infinity)};shortCache.set(key,item);if(shortCache.size>8)shortCache.delete(shortCache.keys().next().value);return item;
 }catch(e){if(e.name==='AbortError')throw Error('短链请求超时，可能已创建。请稍后重试或使用本地长链接。');if(e instanceof TypeError)throw Error('无法连接短链服务，请检查网络或使用本地长链接。');throw e;}finally{clearTimeout(timer);}
}
async function createShort(withQR){if(shareBusy)return;let code,expiry;try{code=currentCode();expiry=$('shortExpiry').value;if(withQR&&typeof QRCode!=='function')throw Error('二维码库未加载，请使用生成短链。');}catch(e){status(e.message);return;}
 setShareBusy(true);$('qr').hidden=true;status('正在保存分享系数并生成短链…');try{const result=await shortFor(code,expiry);if(code!==currentCode()||expiry!==$('shortExpiry').value){status('图案或项数已变化，请为当前图案重新生成短链。');return;}
 $('shareLink').value=result.short;let expiryText=result.expires_at?'到期时间：'+new Date(result.expires_at).toLocaleString('zh-CN',{timeZone:'Asia/Shanghai',hour12:false})+'（北京时间）':'无固定到期时间，仍受服务策略与启停影响';
 $('shareNote').textContent=`已保存 ${JSON.parse(code).n} 项系数，未删减。${expiryText}。`;
 if(withQR){$('qr').replaceChildren();$('qr').hidden=false;try{new QRCode($('qr'),{text:result.short,width:240,height:240,correctLevel:QRCode.CorrectLevel.M});}catch{ $('qr').hidden=true;throw Error('短链已生成，但二维码渲染失败；可以直接复制短链。');}}
 status(withQR?'短链二维码已生成，系数项数保持不变。':'短链已生成，点击复制链接即可分享。');
 }catch(e){status(e.message);}finally{setShareBusy(false);}}
$('share').onclick=()=>createShort(false);$('qrButton').onclick=()=>createShort(true);
$('localLink').onclick=()=>{try{const {link,n}=makeLink(11000,1000);$('shareLink').value=link;$('qr').hidden=true;$('shareNote').textContent=`本地长链接含 ${n} 项（当前 ${selected()} 项），${link.length} 字符；未调用短链服务。`+(n<selected()?'为适应链接长度已精简，请用 JSON 保留完整数据。':'');status('本地长链接已生成，未向短链服务发送系数。');}catch(e){status(e.message);}};
$('copyLink').onclick=()=>copy($('shareLink').value);
try{const hash=location.hash.startsWith('#c=')?location.hash.slice(3):new URLSearchParams(location.search).get('c');if(hash){if(hash.length>11000)throw Error('分享参数过长。');restore(atob(hash));}else preset('heart');}catch(e){status('分享数据无效：'+e.message+'；可选择预设重新开始。');}
