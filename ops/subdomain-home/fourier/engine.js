export const LIMIT=1000;
export function resample(points,n=512){
 if(!Array.isArray(points)||points.length<3)throw Error('请先画出至少三个点。');
 const ps=points.filter(p=>p.every(Number.isFinite));let dist=[0];
 for(let i=1;i<=ps.length;i++){const a=ps[i-1],b=ps[i%ps.length];dist.push(dist.at(-1)+Math.hypot(a[0]-b[0],a[1]-b[1]));}
 if(dist.at(-1)<2)throw Error('图案太小，请画大一些。');
 let out=[],j=1;for(let i=0;i<n;i++){const d=i*dist.at(-1)/n;while(j<dist.length-1&&dist[j]<d)j++;const a=ps[j-1],b=ps[j%ps.length],t=(d-dist[j-1])/(dist[j]-dist[j-1]||1);out.push([a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t]);}
 const xs=out.map(p=>p[0]),ys=out.map(p=>p[1]),cx=(Math.min(...xs)+Math.max(...xs))/2,cy=(Math.min(...ys)+Math.max(...ys))/2,s=360/Math.max(Math.max(...xs)-Math.min(...xs),Math.max(...ys)-Math.min(...ys));
 return out.map(([x,y])=>[(x-cx)*s,(y-cy)*s]);
}
export function dft(ps){const n=ps.length,out=[];for(let k=0;k<n;k++){let re=0,im=0;for(let j=0;j<n;j++){const a=2*Math.PI*k*j/n,c=Math.cos(a),s=Math.sin(a);re+=ps[j][0]*c+ps[j][1]*s;im+=ps[j][1]*c-ps[j][0]*s;}out.push([k<=n/2?k:k-n,re/n,im/n]);}return out.sort((a,b)=>Math.hypot(b[1],b[2])-Math.hypot(a[1],a[2]));}
export function endpoint(cs,t,n=cs.length){let x=0,y=0;for(let i=0;i<Math.min(n,cs.length);i++){let [f,re,im]=cs[i],a=t*f,c=Math.cos(a),s=Math.sin(a);x+=re*c-im*s;y+=re*s+im*c;}return [x,y];}
export function parseCode(text){if(typeof text!=='string'||text.length>80000)throw Error('代码过长，最多 80 KB。');let j;try{j=JSON.parse(text);}catch{throw Error('JSON 格式无效，请粘贴完整代码。');}if(j?.v!==1||!Number.isInteger(j.n)||j.n<1||j.n>LIMIT||!Array.isArray(j.c)||j.c.length!==j.n)throw Error('需要 v:1、n 和对应的系数数组，最多 1000 项。');const seen=new Set();let total=0;for(const c of j.c){if(!Array.isArray(c)||c.length!==3||!c.every(Number.isFinite)||!Number.isInteger(c[0])||Math.abs(c[0])>1000||seen.has(c[0])||Math.hypot(c[1],c[2])>1000)throw Error('系数或频率超出允许范围。');seen.add(c[0]);total+=Math.hypot(c[1],c[2]);}if(total>10000)throw Error('振幅总和过大。');return j.c.map(c=>c.slice()).sort((a,b)=>Math.hypot(b[1],b[2])-Math.hypot(a[1],a[2]));}
export function codeFor(cs,n){const c=cs.slice(0,n).map(c=>[c[0],+c[1].toFixed(2),+c[2].toFixed(2)]);return JSON.stringify({v:1,n:c.length,c});}
export function contour(rgba,w,h){const gray=new Float32Array(w*h),edge=new Uint8Array(w*h);for(let i=0;i<gray.length;i++){const a=rgba[i*4+3]/255;gray[i]=(.2126*rgba[i*4]+.7152*rgba[i*4+1]+.0722*rgba[i*4+2])*a+255*(1-a);}
 let max=0;const mag=new Float32Array(w*h);for(let y=1;y<h-1;y++)for(let x=1;x<w-1;x++){const i=y*w+x,gx=-gray[i-w-1]+gray[i-w+1]-2*gray[i-1]+2*gray[i+1]-gray[i+w-1]+gray[i+w+1],gy=-gray[i-w-1]-2*gray[i-w]-gray[i-w+1]+gray[i+w-1]+2*gray[i+w]+gray[i+w+1];mag[i]=Math.hypot(gx,gy);max=Math.max(max,mag[i]);}if(max<15)throw Error('没有检测到清晰轮廓，请换一张高对比图片。');
 for(let y=2;y<h-2;y++)for(let x=2;x<w-2;x++)if(mag[y*w+x]>Math.max(45,max*.22))for(let dy=-1;dy<=1;dy++)for(let dx=-1;dx<=1;dx++)edge[(y+dy)*w+x+dx]=1;
 const seen=new Uint8Array(w*h),dirs=[[1,0],[1,1],[0,1],[-1,1],[-1,0],[-1,-1],[0,-1],[1,-1]];let largest=[];
 for(let i=0;i<edge.length;i++)if(edge[i]&&!seen[i]){let q=[i];seen[i]=1;for(let j=0;j<q.length;j++){const z=q[j],x=z%w,y=Math.floor(z/w);for(const [dx,dy] of dirs){const xx=x+dx,yy=y+dy,k=yy*w+xx;if(xx>=0&&xx<w&&yy>=0&&yy<h&&edge[k]&&!seen[k]){seen[k]=1;q.push(k);}}}if(q.length>largest.length)largest=q;}
 if(largest.length<12)throw Error('主要轮廓过小，请先裁剪或使用更清晰的图片。');const mask=new Uint8Array(w*h);largest.forEach(i=>mask[i]=1);let start=Math.min(...largest.slice(0,50000));for(const i of largest)if(i<start)start=i;let x=start%w,y=Math.floor(start/w),back=4,points=[],states=new Set();for(let step=0;step<Math.min(largest.length*8,300000);step++){let state=(y*w+x)*8+back;if(states.has(state))break;states.add(state);points.push([x,y]);let found=false;for(let z=1;z<=8;z++){let d=(back+z)%8,[dx,dy]=dirs[d],xx=x+dx,yy=y+dy;if(xx>=0&&xx<w&&yy>=0&&yy<h&&mask[yy*w+xx]){const prev=dirs[(d+7)%8];back=dirs.findIndex(([a,b])=>a===prev[0]-dx&&b===prev[1]-dy);if(back<0)back=(d+4)%8;x=xx;y=yy;found=true;break;}}if(!found)break;}return points;
}
