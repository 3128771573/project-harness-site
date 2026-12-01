// Presentation only: native MathML, with the original lesson text as annotation.
// No network, numerical calculations, progress changes or external libraries.
(() => {
 const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
 const upright=new Set(['sin','cos','clamp','wrap','max','min','rpm','rad','s','CPR','count'])
 const expr=s=>String(s).match(/\d+(?:\.\d+)?|[A-Za-zα-ωΑ-Ω]+(?:_[A-Za-zα-ωΑ-Ω0-9]+)?\*?|\s+|./gu).map(t=>{
  if(/^\s+$/.test(t))return '<mspace width=".16em"/>'
  if(/^\d/.test(t))return `<mn>${esc(t)}</mn>`
  if(/^[A-Za-zα-ωΑ-Ω]/.test(t)){
   const star=t.endsWith('*');if(star)t=t.slice(0,-1)
   const [base,index]=t.split('_')
   let v=`<mi${upright.has(base)?' mathvariant="normal"':''}>${esc(base)}</mi>`
   if(index)v=`<msub>${v}<mi${index.length>1&&!/[α-ωΑ-Ω]/u.test(index)?' mathvariant="normal"':''}>${esc(index)}</mi></msub>`
   return star?`<msup>${v}<mo>∗</mo></msup>`:v
  }
  return `<mo>${esc(t)}</mo>`
 }).join('')
 const e=expr,f=(a,b)=>`<mfrac><mrow>${a}</mrow><mrow>${b}</mrow></mfrac>`,root=s=>`<msqrt>${e(s)}</msqrt>`,text=s=>`<mtext>${esc(s)}</mtext>`
 const formulae=[
  [[text('误差 ')+e('e = ')+text('目标值')+e(' − ')+text('反馈值')],null,null],
  [[e('v = R i + L · ')+f(e('di'),e('dt')),e('τ = ')+f(e('L'),e('R'))],[e('θ_e = p θ_m + θ_0'),e('ω_e = p ω_m')],[e('T = 1.5 p ψ i_q'),e('ω [rad/s] = rpm × ')+f(e('2π'),e('60'))]],
  [[e('i_α = ')+f(e('2'),e('3'))+e('(')+e('i_a − ')+f(e('i_b'),e('2'))+e(' − ')+f(e('i_c'),e('2'))+e(')'),e('i_β = ')+f(e('i_b − i_c'),root('3'))],[e('i_d = i_α cos θ_e + i_β sin θ_e'),e('i_q = −i_α sin θ_e + i_β cos θ_e')],[e('v_α = v_d cos θ_e − v_q sin θ_e'),e('v_β = v_d sin θ_e + v_q cos θ_e')]],
  [[e('e[k] = i*[k] − i[k]'),e('v_raw[k] = K_p · e[k] + x_I[k]'),e('x_I[k+1] = x_I[k] + K_i · T_s · e[k]')],[e('K_p = L ω_c'),e('K_i = R ω_c'),e('ω_c = 2π f_c')],[e('v = clamp(v_raw, −V_max, V_max)'),text('仅当未饱和，或 ')+e('e · (v_raw − v) < 0'),text('时更新积分')]],
  [[e('V* · T_s = V_1 · T_1 + V_2 · T_2 + V_0 · T_0'),e('T_0 = T_s − T_1 − T_2')],[e('v_a = v_α'),e('v_b = −')+f(e('v_α'),e('2'))+e(' + ')+f(root('3')+e('v_β'),e('2')),e('v_c = −')+f(e('v_α'),e('2'))+e(' − ')+f(root('3')+e('v_β'),e('2')),e('v_0 = −')+f(e('max(v_a,v_b,v_c) + min(v_a,v_b,v_c)'),e('2')),e('d_x = 0.5 + ')+f(e('v_x + v_0'),e('V_dc'))],[e('|V*| ≤ ')+f(e('V_dc'),root('3')),e('0 ≤ d_a, d_b, d_c ≤ 1')]],
  [[e('θ_m = ')+f(e('2π · count'),e('CPR')),text('分辨率 ')+e('= ')+f(e('360°'),e('CPR'))],[e('θ_e = wrap(p θ_m + θ_0, 0, 2π)')],[e('Δθ = wrap(θ[k] − θ[k−1] + π, 0, 2π) − π'),e('ω ≈ ')+f(e('Δθ'),e('T_s'))]],
  [[e('i_q* = clamp(K_pω · (ω* − ω) + x_Iω, −I_max, I_max)')],[text('稳态 ')+e('i_q ≈ ')+f(e('T_load + B ω'),e('K_t'))],[e('v_q = R i_q + L · ')+f(e('d i_q'),e('dt'))+e(' + ω_e (L i_d + ψ)')]],
  [[e('e_θ = θ* − θ'),e('ω* = clamp(K_pθ · e_θ, −30, 30)')],[text('多圈： ')+e('e_θ = θ* − θ'),text('单圈最短路径：'),e('e_θ = wrap(θ* − θ + π) − π')],[e('Δθ_encoder = ')+f(e('360°'),e('CPR'))]],
  [null,null,null],
 ]
 // The mechanical equation uses descriptive Chinese subscripts.
 formulae[0][2]=[e('J · ')+f(e('dω'),e('dt'))+e(' = ')+`<msub>${e('T')}${text('电磁')}</msub>`+e(' − ')+`<msub>${e('T')}${text('负载')}</msub>`+e(' − B ω')]
 globalThis.FOCMath={inline(value){
  return esc(value).replace(/(?<![A-Za-z])(θe|θm|θ0|ωe|ωm|iq|id|iα|iβ|ia|ib|ic|vd|vq|vα|vβ|va|vb|vc|Vdc|Vmax|Imax|Kp|Ki|Kt|Ts|Ld|Lq|Tload|xI)(\*)?(?![A-Za-z])/gu,(_all,token,star)=>`<span class="math-inline"><i>${token[0]}</i><sub>${token.slice(1)}</sub>${star?'<sup>∗</sup>':''}</span>`)
 },formula(module,step,original){
  const rows=formulae[module]?.[step]
  if(!rows)return `<div class="formula-flow">${String(original).split(' → ').map(part=>`<span>${esc(part)}</span>`).join('<b aria-hidden="true">→</b>')}</div>`
  return `<div class="formula-label">核心关系</div><div class="formula-lines">${rows.map(row=>`<math xmlns="http://www.w3.org/1998/Math/MathML" display="block"><semantics><mrow>${row}</mrow><annotation encoding="text/plain">${esc(original)}</annotation></semantics></math>`).join('')}</div>`
 }}
})()
