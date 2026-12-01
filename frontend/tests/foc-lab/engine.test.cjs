const {test}=require('node:test');
const assert=require('node:assert/strict');
require('../../public/foc/engine.js');
const f=globalThis.FOC;
const near=(a,b,tol=1e-9)=>assert.ok(Math.abs(a-b)<=tol,`${a} ≉ ${b}`);
test('Clarke/Park known vector and 720-angle round trip',()=>{
 const ab=f.clarke(1,-.5,-.5),dq=f.park(ab.alpha,ab.beta,Math.PI/2);near(ab.alpha,1);near(ab.beta,0);near(dq.d,0);near(dq.q,-1);
 for(let k=-360;k<360;k++){const a=k*Math.PI/180,x=Math.sin(a)*3,y=Math.cos(3*a)*2,abc=f.inverseClarke(x,y),ab=f.clarke(...abc),dq=f.park(ab.alpha,ab.beta,a),back=f.inversePark(dq.d,dq.q,a);near(back.alpha,x);near(back.beta,y);near(abc.reduce((s,v)=>s+v,0),0);near(abc.reduce((s,v)=>s+v*v,0),1.5*(dq.d*dq.d+dq.q*dq.q));}
});
test('SVPWM known duty, limits, sector and line-voltage reconstruction',()=>{
 const sample=f.svpwm(6,0,24);near(sample.duty[0],.6875);near(sample.duty[1],.3125);near(sample.duty[2],.3125);
 for(const bus of [6,24,48])for(const amp of [0,2,8,20,30])for(let deg=0;deg<360;deg+=5){const a=deg*Math.PI/180,s=f.svpwm(amp*Math.cos(a),amp*Math.sin(a),bus);assert.ok(s.duty.every(d=>d>=0&&d<=1));assert.ok(s.sector>=1&&s.sector<=6);near(bus*(s.duty[0]-s.duty[1]),s.phases[0]-s.phases[1]);assert.ok(Math.hypot(amp*Math.cos(a)*s.scale,amp*Math.sin(a)*s.scale)<=s.limit+1e-9);}
});
test('Encoder wrap and quantization bounded by one count',()=>{
 near(f.encoder(2*Math.PI,4,1024).measured,0);
 for(let k=0;k<3600;k++){const e=f.encoder(k/10*Math.PI/180,4,1024,.1);assert.ok(e.count>=0&&e.count<1024);assert.ok(e.error>=-1e-10&&e.error<e.resolution+1e-10);assert.ok(e.electrical>=0&&e.electrical<2*Math.PI);}
});
const current={target:2,R:.5,L:1,bus:24,kp:2,ki:1000,fs:10};
test('Current PI settles; proportional-only retains an error',()=>{
 const r=f.currentResponse(current),p=f.currentResponse({...current,ki:0});assert.ok(Math.abs(r.error)<.01);assert.ok(r.settling!==null);assert.ok(p.error>.1);assert.ok(r.rows.every(v=>Math.abs(v.v)<=24/Math.sqrt(3)+1e-9));
});
test('Current target beyond available voltage remains infeasible',()=>{
 const r=f.currentResponse({...current,target:5,R:3,bus:6});assert.ok(r.error>3);assert.ok(r.saturation>50);assert.ok(r.rows.every(v=>Number.isFinite(v.i)));
});
const motor={target:600,bus:24,load:.06,J:80,imax:3,speedkp:.06,speedki:.8,currentkp:2,currentki:1000,poskp:8,cpr:4096};
test('Cascaded speed control tracks and raises iq after load',()=>{
 const r=f.motorResponse(motor,'speed');assert.ok(Math.abs(r.error)<1);const before=r.rows.find(v=>v.t>=.55),after=r.rows.find(v=>v.t>=1.1);assert.ok(after.iq>before.iq+.3);assert.ok(r.rows.every(v=>v.voltage<=24/Math.sqrt(3)+1e-8&&Math.abs(v.iqref)<=3+1e-9));
});
test('Overload cannot maintain speed with bounded iq reference',()=>{const r=f.motorResponse({...motor,load:.35,imax:1});assert.ok(r.error>100);assert.ok(r.rows.every(v=>Math.abs(v.iqref)<=1));});
test('Positive, negative and multi-turn position targets stay continuous',()=>{
 for(const target of [90,-90,450]){const r=f.motorResponse({...motor,target,load:0},'position');assert.ok(Math.abs(r.error)<1);assert.ok(r.rows.every(v=>Number.isFinite(v.value)));}
});
test('Parameter extremes remain finite',()=>{
 for(const mode of ['speed','position'])for(const J of [20,400]){const r=f.motorResponse({...motor,target:mode==='speed'?1800:-720,J,bus:6,speedkp:.15,speedki:1,poskp:50,load:.35,cpr:128},mode);assert.ok(r.rows.every(v=>Object.values(v).every(Number.isFinite)));}
});
