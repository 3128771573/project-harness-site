/* FOC Lab educational numerical model. SI units internally. No device I/O. */
(function (root) {
  'use strict';
  const TAU = 2 * Math.PI, clamp = (x,a,b) => Math.max(a,Math.min(b,x));
  const wrap = x => ((x % TAU) + TAU) % TAU;
  function clarke(a,b,c) { return {alpha:(2*a-b-c)/3,beta:(b-c)/Math.sqrt(3),zero:(a+b+c)/3}; }
  function park(alpha,beta,theta) { return {d:alpha*Math.cos(theta)+beta*Math.sin(theta),q:-alpha*Math.sin(theta)+beta*Math.cos(theta)}; }
  function inversePark(d,q,theta) { return {alpha:d*Math.cos(theta)-q*Math.sin(theta),beta:d*Math.sin(theta)+q*Math.cos(theta)}; }
  function inverseClarke(alpha,beta) { return [alpha,-alpha/2+Math.sqrt(3)*beta/2,-alpha/2-Math.sqrt(3)*beta/2]; }
  function svpwm(alpha,beta,bus) {
    const mag=Math.hypot(alpha,beta),limit=bus/Math.sqrt(3),scale=mag>limit?limit/mag:1;
    const phases=inverseClarke(alpha*scale,beta*scale),offset=-(Math.max(...phases)+Math.min(...phases))/2;
    return {duty:phases.map(v=>clamp(.5+(v+offset)/bus,0,1)),phases,offset,scale,limit,sector:Math.floor(wrap(Math.atan2(beta,alpha))/(Math.PI/3))+1};
  }
  function encoder(angle,p,cpr,offset=0) {
    const count=Math.floor(wrap(angle)/TAU*cpr),measured=count/cpr*TAU;
    return {count,measured,electrical:wrap(p*measured+offset),resolution:360/cpr,error:(wrap(angle)-measured)*180/Math.PI};
  }
  function currentResponse(p) {
    const dt=1/(p.fs*1000),R=p.R,L=p.L/1000,limit=p.bus/Math.sqrt(3);
    let i=0,integral=0,saturated=0;const rows=[];const N=Math.ceil(.08/dt);
    for(let k=0;k<=N;k++) {
      const t=k*dt,ref=t>=.005?p.target:0,error=ref-i;
      const raw=p.kp*error+integral,v=clamp(raw,-limit,limit);
      if(Math.abs(raw-v)<1e-10||error*(raw-v)<0) integral+=p.ki*error*dt;
      // Exact zero-order-hold RL update avoids an artificial Euler instability.
      i=i*Math.exp(-R*dt/L)+v/R*(1-Math.exp(-R*dt/L));
      if(Math.abs(raw)>limit) saturated++;
      rows.push({t:t*1000,ref,i,v});
    }
    const max=Math.max(...rows.map(r=>r.i));
    const tail=rows.slice(-Math.max(1,Math.floor(.005/dt))),mean=tail.reduce((a,r)=>a+r.i,0)/tail.length;
    let lastOutside=-1;rows.forEach((r,k)=>{if(r.t>=5&&Math.abs(r.i-p.target)>Math.max(.02*Math.abs(p.target),.01)) lastOutside=k;});
    const settling=lastOutside<0?0:lastOutside>=rows.length-1?null:rows[lastOutside+1].t-5;
    return {rows,error:p.target-mean,overshoot:p.target>0?Math.max(0,(max-p.target)/p.target*100):0,settling,saturation:saturated/rows.length*100};
  }
  function motorResponse(p,mode='speed') {
    const dt=.00005,N=24000,R=.5,L=.001,psi=.015,poles=4,J=p.J/1000000,B=.0001;
    const vmax=p.bus/Math.sqrt(3),imax=p.imax||3;
    let id=0,iq=0,omega=0,theta=0,intd=0,intq=0,intw=0,iqref=0,wref=0,saturation=0;const rows=[];
    for(let k=0;k<=N;k++) {
      const t=k*dt,positionTarget=t>=.05?p.target*Math.PI/180:0;
      const speedTarget=t>=.05?p.target*TAU/60:0;
      if(k%20===0) {
        const sensed=mode==='position'?Math.round(theta/TAU*p.cpr)/p.cpr*TAU:theta;
        wref=mode==='position'?clamp(p.poskp*(positionTarget-sensed),-30,30):speedTarget;
        const err=wref-omega,raw=p.speedkp*err+intw;
        iqref=clamp(raw,-imax,imax);
        if(Math.abs(raw-iqref)<1e-9||err*(raw-iqref)<0) intw+=p.speedki*err*.001;
      }
      const we=poles*omega,ed=-id,eq=iqref-iq;
      const vd=p.currentkp*ed+intd-we*L*iq,vq=p.currentkp*eq+intq+we*(L*id+psi);
      const scale=Math.min(1,vmax/(Math.hypot(vd,vq)||1)),ud=vd*scale,uq=vq*scale;
      if(scale<1) saturation++;
      if(scale===1||ed*(vd-ud)<0) intd+=p.currentki*ed*dt;
      if(scale===1||eq*(vq-uq)<0) intq+=p.currentki*eq*dt;
      const did=(ud-R*id+we*L*iq)/L,diq=(uq-R*iq-we*(L*id+psi))/L;
      id+=did*dt;iq+=diq*dt;
      const load=t>=.6?p.load:0,torque=1.5*poles*psi*iq;
      omega+=(torque-load-B*omega)/J*dt;theta+=omega*dt;
      if(k%40===0) rows.push({t,ref:mode==='position'?positionTarget*180/Math.PI:speedTarget*60/TAU,value:mode==='position'?theta*180/Math.PI:omega*60/TAU,iq,iqref,id,rpm:omega*60/TAU,theta:theta*180/Math.PI,voltage:Math.hypot(ud,uq)});
    }
    const final=rows[rows.length-1],error=final.ref-final.value;
    return {rows,error,final,saturation:saturation/(N+1)*100,peak:Math.max(...rows.map(r=>r.value)),steady:Math.abs(error)<(mode==='position'?1:5)};
  }
  root.FOC={TAU,clamp,wrap,clarke,park,inversePark,inverseClarke,svpwm,encoder,currentResponse,motorResponse};
})(globalThis);
