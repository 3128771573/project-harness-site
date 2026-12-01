const SERVICE='https://s.platformharness.ltd'
export async function shortenOrderLink(url,{source='orders-query',signal}={}){
 const target=new URL(url)
 if(!['https:','http:'].includes(target.protocol)||target.username||target.password||url.length>12000)throw Error('原链接无效或过长，请复制原链接。')
 const controller=new AbortController(),abort=()=>controller.abort();signal?.addEventListener('abort',abort,{once:true});if(signal?.aborted)abort()
 const timer=setTimeout(abort,10000)
 try{
  const response=await fetch(SERVICE+'/api/create',{method:'POST',credentials:'omit',signal:controller.signal,headers:{'Content-Type':'application/json'},body:JSON.stringify({url,source,expires_in:'never'})})
  const result=await response.json().catch(()=>({}))
  if(!response.ok){const messages={service_disabled:'短链服务已停用，请使用原链接。',rate_limited:'短链请求过于频繁，请稍后重试或使用原链接。',host_not_allowed:'此查询域名不在短链服务允许范围内，请使用原链接。',invalid_expiry:'服务当前不允许长期短链，请使用原链接。'};throw Error(messages[result.error]||'短链生成失败，请使用原链接。')}
  const short=new URL(result.short)
  if(short.origin!==SERVICE||short.username||short.password||short.search||short.hash||!/^\/[a-z0-9][a-z0-9_-]{0,31}$/i.test(short.pathname))throw Error('短链服务返回的地址无效，请使用原链接。')
  return short.href
 }catch(e){if(e.name==='AbortError')throw Error('请求已取消或超时，短链可能已创建；请核对后重试，原链接仍可用。');if(e instanceof TypeError)throw Error('无法连接短链服务，请使用原链接。');throw e}finally{clearTimeout(timer);signal?.removeEventListener('abort',abort)}
}
export async function orderQr(link){const {default:qrcode}=await import('../vendor/qrcode-generator.js');const qr=qrcode(0,'M');qr.addData(link,'Byte');qr.make();return qr}
export async function orderQrSvg(link){const qr=await orderQr(link),n=qr.getModuleCount(),size=n+8;let d='';for(let y=0;y<n;y++)for(let x=0;x<n;x++)if(qr.isDark(y,x))d+=`M${x+4},${y+4}h1v1h-1z`;return `<svg xmlns="http://www.w3.org/2000/svg" width="264" height="264" viewBox="0 0 ${size} ${size}" shape-rendering="crispEdges"><rect width="${size}" height="${size}" fill="white"/><path d="${d}" fill="black"/></svg>`}
export function downloadOrderBlob(blob,name){const href=URL.createObjectURL(blob),a=document.createElement('a');a.href=href;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(href),10000)}
// Rasterize the printable card locally so Chinese glyphs match the browser and QR matches the displayed link.
export async function shortReceiptPdf(link,number,siteName='Harness'){
 const qr=await orderQr(link),canvas=document.createElement('canvas');canvas.width=596;canvas.height=840;const c=canvas.getContext('2d');c.fillStyle='white';c.fillRect(0,0,596,840)
 c.textAlign='center';c.fillStyle='#192e36';c.font='600 26px system-ui,"Microsoft YaHei",sans-serif';c.fillText(String(siteName).slice(0,24),298,90,500);c.font='600 40px system-ui,"Microsoft YaHei",sans-serif';c.fillText('收货确认',298,170);c.font='20px system-ui,"Microsoft YaHei",sans-serif';c.fillText('收到并核对后，请扫码确认收货',298,215)
 const n=qr.getModuleCount(),cell=Math.floor(440/(n+8)),side=cell*(n+8),left=Math.floor((596-side)/2),top=245;c.fillStyle='#000';for(let y=0;y<n;y++)for(let x=0;x<n;x++)if(qr.isDark(y,x))c.fillRect(left+(x+4)*cell,top+(y+4)*cell,cell,cell)
 c.font='24px system-ui,"Microsoft YaHei",sans-serif';c.fillText('编号 '+String(number),298,725,520);c.font='16px system-ui,"Microsoft YaHei",sans-serif';c.fillStyle='#63757d';c.fillText('需核对手机号后四位及图形验证码',298,775);c.fillText('扫码不会自动提交，请核对后主动确认',298,803)
 let image,filter;if(typeof CompressionStream==='function'){const rgba=c.getImageData(0,0,596,840).data,rgb=new Uint8Array(596*840*3);for(let i=0,j=0;i<rgba.length;i+=4){rgb[j++]=rgba[i];rgb[j++]=rgba[i+1];rgb[j++]=rgba[i+2]}image=new Uint8Array(await new Response(new Blob([rgb]).stream().pipeThrough(new CompressionStream('deflate'))).arrayBuffer());filter='FlateDecode'}else{const jpeg=await new Promise(r=>canvas.toBlob(r,'image/jpeg',1));image=new Uint8Array(await jpeg.arrayBuffer());filter='DCTDecode'}
 const enc=new TextEncoder(),chunks=[],offsets=[0];let offset=0;const add=part=>{const bytes=typeof part==='string'?enc.encode(part):part;chunks.push(bytes);offset+=bytes.length};const obj=(id,body)=>{offsets[id]=offset;add(id+' 0 obj\n');add(body);add('\nendobj\n')}
 add('%PDF-1.4\n');obj(1,'<< /Type /Catalog /Pages 2 0 R >>');obj(2,'<< /Type /Pages /Kids [3 0 R] /Count 1 >>');obj(3,'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 298 420] /Resources << /XObject << /Im0 4 0 R >> >> /Contents 5 0 R >>');offsets[4]=offset;add(`4 0 obj\n<< /Type /XObject /Subtype /Image /Width 596 /Height 840 /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /${filter} /Length ${image.length} >>\nstream\n`);add(image);add('\nendstream\nendobj\n');const commands='q 298 0 0 420 0 0 cm /Im0 Do Q\n';obj(5,`<< /Length ${enc.encode(commands).length} >>\nstream\n${commands}endstream`);const xref=offset;add('xref\n0 6\n0000000000 65535 f \n');for(let i=1;i<=5;i++)add(String(offsets[i]).padStart(10,'0')+' 00000 n \n');add(`trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF`);return new Blob(chunks,{type:'application/pdf'})
}
