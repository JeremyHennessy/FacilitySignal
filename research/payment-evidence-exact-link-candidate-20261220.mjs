export function patchPaymentEvidenceLinks(text){
 const lo=text.indexOf("function paymentExport("),hi=text.indexOf("/* Current PCHQR",lo);
 if(lo<0||hi<0)throw Error("Missing payment scope");
 let s=text.slice(lo,hi);
 const once=(a,b)=>{if(s.split(a).length!==2)throw Error("Unexpected source: "+a);s=s.replace(a,()=>b)};
 once('function paymentExport(k,rows){const s=paymentSpecs[k];csv("facilitysignal-"+k+".csv",[["Source edition","Dataset ID","Source SHA-256","Source ordinal","Association status",...s.fields],...rows.map(([o,v,g])=>["2026-11-12",s.id,s.sha,o,paymentStatus(g),...v])])}',`function paymentExactHref(k,row){
 const [ordinal,,group]=row,s=paymentSpecs[k],state=paymentProvider(k)?group.slice(-2):"";
 return route("hospital-payment",{kind:k,state,group,ordinal,edition:"2026-11-12",sha:s.sha});
}
function paymentExactRequest(k,state,p){
 const exactKeys=["group","ordinal","edition","sha"];
 if(!exactKeys.some(key=>Object.hasOwn(p,key)))return null;
 const s=paymentSpecs[k],group=p.group,ordinal=Number(p.ordinal);
 const groupOK=paymentProvider(k)?!!state&&(group==="matched-"+state||group==="unmatched-"+state):!state&&group===(k==="payment-mspb-precision"?"ccn-only":"all");
 need(p.kind===k&&groupOK&&/^[1-9][0-9]{0,5}$/.test(p.ordinal||"")&&ordinal<=s.rows&&p.edition==="2026-11-12"&&p.sha===s.sha,"Invalid exact payment source link");
 return {group,ordinal};
}
function paymentExport(k,rows){
 const s=paymentSpecs[k],base=location.origin+location.pathname;
 csv("facilitysignal-"+k+".csv",[["Source edition","Dataset ID","Source SHA-256","Source ordinal","Association status",...s.fields,"Exact payment evidence URL"],...rows.map(row=>{
   const [o,v,g]=row;return ["2026-11-12",s.id,s.sha,o,paymentStatus(g),...v,new URL(paymentExactHref(k,row),base).href];
 })]);
}`);
 once('function paymentDetails(m,k,row,refs){','function paymentDetails(m,k,row,refs,{portable=true}={}){');
 once('for(const [bk,rows] of refs.benchmarks)',`if(portable)sec.append(link("Open exact payment evidence",paymentExactHref(k,row),"button secondary"));
 sec.append(button("Export this payment source record",()=>paymentExport(k,[row]),"secondary"));
 for(const [bk,rows] of refs.benchmarks)`);
 once(' const k=p.kind||"payment-mspb-hospital",state=p.state||"",q=p.q||"";need(Object.hasOwn(paymentSpecs,k)&&(!state||baseline.manifest.jurisdictions.includes(state))&&q.length<=100,"Invalid payment research scope");',` const k=p.kind||"payment-mspb-hospital",state=p.state||"",q=p.q||"";need(Object.hasOwn(paymentSpecs,k)&&(!state||baseline.manifest.jurisdictions.includes(state))&&q.length<=100,"Invalid payment research scope");
 const selected=paymentExactRequest(k,state,p);`);
 once(' const dirs=paymentProvider(k)?await directory("hospital",signal):[],by=new Map(dirs.map(x=>[x.state+":"+x.ccn,x])),groups=paymentProvider(k)?["matched-"+state,"unmatched-"+state]:paymentGroups(m,k);',` if(selected)need(Object.hasOwn(m.shards,k+"-"+selected.group),"Exact payment shard is not published");
 const dirs=paymentProvider(k)?await directory("hospital",signal):[],by=new Map(dirs.map(x=>[x.state+":"+x.ccn,x])),groups=selected?[selected.group]:paymentProvider(k)?["matched-"+state,"unmatched-"+state]:paymentGroups(m,k);`);
 once(' const all=sets.flat().sort((a,b)=>a[0]-b[0]),rows=',` const all=sets.flat().sort((a,b)=>a[0]-b[0]);
 if(selected){
  const found=all.filter(row=>row[0]===selected.ordinal&&row[2]===selected.group);
  need(found.length===1,"Exact payment source row not found in the pinned shard");
  const row=found[0],r=row[2].startsWith("matched-")?by.get(paymentKey(k,row[1])):null;
  sec.append(link("Return to payment dataset",route("hospital-payment",{kind:k,state}),"button secondary"));
  if(r)sec.append(node("p","small","Exact CCN and reported jurisdiction candidate:"),providerLink(r));
  sec.append(paymentDetails(m,k,row,refs,{portable:false}));return;
 }
 const rows=`);
 return text.slice(0,lo)+s+text.slice(hi);
}
