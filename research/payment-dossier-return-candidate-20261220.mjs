export function patchPaymentDossierReturn(text){
 const once=(before,after)=>{if(text.split(before).length!==2)throw Error("Unexpected dossier scope: "+before);text=text.replace(before,()=>after)};
 // Applied only after the exact public payment candidate. Do not alter CSV identities.
 once('async function appendHospitalPayment(r,signal,epoch){',`function paymentDossierHref(k,row,r){
  need(paymentProvider(k)&&row[2]==="matched-"+r.state&&r.source==="hospital"&&paymentKey(k,row[1])===r.state+":"+r.ccn,"Payment dossier association mismatch");
  return route("facility",{source:r.source,state:r.state,ccn:r.ccn,payment_kind:k,payment_focus:"1",return:paymentExactHref(k,row)});
 }
 function paymentDossierKind(p){return Object.hasOwn(paymentSpecs,p.payment_kind)&&paymentProvider(p.payment_kind)?p.payment_kind:""}
 async function appendHospitalPayment(r,signal,epoch,p={}){`);
 once('choice=field("Payment program or measure","payment_category","payment-mspb-hospital",kinds.map(k=>[k,paymentLabels[k]]))','choice=field("Payment program or measure","payment_category",paymentDossierKind(p)||"payment-mspb-hospital",kinds.map(k=>[k,paymentLabels[k]]))');
 once('if(r)sec.append(node("p","small","Exact CCN and reported jurisdiction candidate:"),providerLink(r));','if(r)sec.append(node("p","small","Exact CCN and reported jurisdiction candidate:"),link("Open matched hospital payment dossier",paymentDossierHref(k,row,r),"button secondary"));');
 once('await appendHospitalPayment(r,signal,epoch);','await appendHospitalPayment(r,signal,epoch,p);');
 const end='if(epoch===serial&&!signal.aborted&&p.timeline_focus==="1")document.getElementById("hospital-observation-timeline")?.scrollIntoView();';
 once(end,end+'\n if(epoch===serial&&!signal.aborted&&r.source==="hospital"&&p.payment_focus==="1"&&paymentDossierKind(p))document.getElementById("hospital-payment")?.scrollIntoView();');
 return text;
}
