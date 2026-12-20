export function patchPaymentResearchHistory(text){
 const lo=text.indexOf('function paymentTable('),hi=text.indexOf('/* Current PCHQR',lo);
 if(lo<0||hi<0)throw Error('Missing payment scope');
 let s=text.slice(lo,hi);
 const once=(a,b)=>{if(s.split(a).length!==2)throw Error('Unexpected payment history scope: '+a);s=s.replace(a,()=>b)};
 once('function paymentTable(sec,m,k,rows,options={}){',`function paymentResearchCriteria(k,p={}){
  const spec=paymentSpecs[k], sort=p.sort||"ordinal", fieldIndex=Number(sort.slice(6));
  const mode=/^field:(0|[1-9][0-9]*)$/.test(sort)&&Number.isSafeInteger(fieldIndex)&&fieldIndex<spec.fields.length?sort:"ordinal";
  const association=Object.hasOwn(spec.association,p.association)?p.association:"all";
  return {q:String(p.q||"").trim().slice(0,100),sort:mode,association,page:/^[1-9][0-9]{0,5}$/.test(p.page||"")?Number(p.page):1};
 }
 function paymentResearchHash(k,state,criteria){
  const {q,sort,association,page}=criteria;
  return route("hospital-payment",{kind:k,state,q,sort:sort==="ordinal"?"":sort,association:association==="all"?"":association,page:page>1?page:""});
 }
 function paymentTable(sec,m,k,rows,options={}){`);
 once(' const s=paymentSpecs[k],search=field("Search payment records and original values","payment_q",options.query||""),sort=field("Sort by original field (literal order)","payment_sort","ordinal",[["ordinal","Publisher row order"],...s.fields.map((f,i)=>["field:"+i,f])]),filter=field("Association status","payment_association","all",[["all","All source rows"],...Object.keys(s.association).map(st=>[st,paymentStatusLabel[st]])]),form=add(node("form","filterbar"),search,sort,...(options.dossier?[]:[filter]),node("button",null,"Apply payment filters")),result=node("div","panel"),details=node("div","panel payment-row-details");result.id=options.dossier?"payment-dossier-results":"payment-research-results";let page=1;',` const initial=paymentResearchCriteria(k,options.criteria||{q:options.query}),s=paymentSpecs[k],search=field("Search payment records and original values","payment_q",initial.q),sort=field("Sort by original field (literal order)","payment_sort",initial.sort,[["ordinal","Publisher row order"],...s.fields.map((f,i)=>["field:"+i,f])]),filter=field("Association status","payment_association",initial.association,[["all","All source rows"],...Object.keys(s.association).map(st=>[st,paymentStatusLabel[st]])]),form=add(node("form","filterbar"),search,sort,...(options.dossier?[]:[filter]),node("button",null,"Apply payment filters")),result=node("div","panel"),details=node("div","panel payment-row-details");result.id=options.dossier?"payment-dossier-results":"payment-research-results";let criteria=initial,page=initial.page;`);
 once(' function draw(){\n  const q=search.querySelector("input").value.trim().toLowerCase(),mode=sort.querySelector("select").value,st=options.dossier?"one_exact_ccn_state_candidate":filter.querySelector("select").value;',` function draw(sync=false){
  const q=criteria.q.toLowerCase(),mode=criteria.sort,st=options.dossier?"one_exact_ccn_state_candidate":criteria.association;`);
 once('page=Math.min(page,pages);const out=button','page=Math.min(page,pages);if(sync&&options.research){const href=paymentResearchHash(k,options.state, {...criteria,page});if(location.hash!==href)history.replaceState(history.state,"",href)}const out=button');
 once('page--;draw()}','page--;draw(true)}');once('page++;draw()}','page++;draw(true)}');
 once('form.addEventListener("submit",e=>{e.preventDefault();page=1;draw()});sec.append(form,result);draw()','form.addEventListener("submit",e=>{e.preventDefault();criteria=paymentResearchCriteria(k,{q:search.querySelector("input").value,sort:sort.querySelector("select").value,association:options.dossier?"":filter.querySelector("select").value});page=1;draw(true)});sec.append(form,result);draw(!!options.research)');
 once('paymentTable(sec,m,k,rows,{query:q,by,refs})','paymentTable(sec,m,k,rows,{criteria:p,state,research:true,by,refs})');
 return text.slice(0,lo)+s+text.slice(hi);
}
