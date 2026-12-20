export function patchCahExactObservation(text){
 const lo=text.indexOf('const cahPin='),hi=text.indexOf('async function appendCah(',lo);
 if(lo<0||hi<0)throw Error('Missing CAH observation scope');
 let s=text.slice(lo,hi);
 const once=(a,b)=>{if(s.split(a).length!==2)throw Error('Unexpected CAH prefix: '+a);s=s.replace(a,()=>b)};
 once('function cahResults(detail,m,rows,p,dossier=false,exactSurvey=false){',`const cahObservationKeys=["shard","row","edition","sha"];
 function cahObservationRef(params){
  if(!["shard","row","sha"].some(k=>params.has(k)))return undefined;
  if(params.size!==cahObservationKeys.length||cahObservationKeys.some(k=>params.getAll(k).length!==1))return null;
  const p=Object.fromEntries(params),row=Number(p.row);
  return /^[A-Z]{2}$/.test(p.shard)&&/^[1-9][0-9]{0,4}$/.test(p.row)&&row>=2&&row<=56227&&p.edition==="FS-023"&&p.sha===cahSource?{shard:p.shard,row}:null;
 }
 function cahObservationHref(x){
  return route("cah-regulatory",{shard:x[4],row:x[0],edition:"FS-023",sha:cahSource});
 }
 function cahObservationUrl(x){
  return new URL(cahObservationHref(x),location.origin+location.pathname).href;
 }
 function cahExportObservations(m,rows){
  return csv("facilitysignal-cah-surveys.csv",[["source_id","source_sha256","source_capture","prior_reduced_source_sha256",...cahFields,"exact_observation_url"],...rows.map(x=>["FS-023",cahSource,m.source.source_capture,m.source.prior_reduced_source_sha256,...x,cahObservationUrl(x)])])
 }
 function cahObservationDetail(sec,m,x){
  const group=cahSurveyRowRef(x),matched=x[12]==="one_exact_ccn_state_candidate"&&x[13]===x[4];
  const values=cahFields.map((f,i)=>[f,x[i]===null?"Not retained":String(x[i])]);
  sec.replaceChildren(node("h2",null,"Exact CAH observation "+x[0]),cahLimit(),node("p","small","One retained publisher ordinal; not an inspection count, correction status or current compliance determination."),
   facts([["Retained source","FS-023"],["Source capture",m.source.source_capture],["Edition SHA-256",cahSource]]),
   table(["Retained field","Published or qualified value"],values),
   add(controls(),button("Export this CAH observation",()=>cahExportObservations(m,[x]),"secondary"),
    link("Search CAH observations",route("cah-regulatory",{state:x[4]}),"button secondary"),
    ...(group?[link("Open containing CAH survey group",route("cah-regulatory",group),"button secondary")]:[]),
    ...(matched?[link("Open historical hospital candidate",route("facility",{source:"hospital",state:x[4],ccn:x[1],return:cahObservationHref(x)}),"button secondary")]:[node("p","small","No historical directory candidate is established for this observation.")])),
   provenance("CMS CAH 2567 structured workbook",m.source.source_url));
  sec.dataset.ready="true"
 }
 function cahResults(detail,m,rows,p,dossier=false,exactSurvey=false){`);
 once('()=>csv("facilitysignal-cah-surveys.csv",[["source_id","source_sha256","source_capture","prior_reduced_source_sha256",...cahFields],...matches.map(x=>["FS-023",cahSource,m.source.source_capture,m.source.prior_reduced_source_sha256,...x])])','()=>cahExportObservations(m,matches)');
 once('return [x[0],!dossier&&x[12]',`const observation=link(String(x[0]),cahObservationHref(x));
   observation.setAttribute("aria-label","Open exact CAH observation "+x[0]);
   return [observation,!dossier&&x[12]`);
 once('["source_id","source_sha256","source_capture","anchor_event","anchor_reported_date",...cahFields],','["source_id","source_sha256","source_capture","anchor_event","anchor_reported_date",...cahFields,"exact_observation_url"],');
 once('...rows.map(x=>[m.source.source_id,m.source.source_sha256,m.source.source_capture,anchor.event,anchor.date,...x])','...rows.map(x=>[m.source.source_id,m.source.source_sha256,m.source.source_capture,anchor.event,anchor.date,...x,cahObservationUrl(x)])');
 once('const params=new URLSearchParams(location.hash.split("?").slice(1).join("?")),key=cahSurveyRef(params);',`const params=new URLSearchParams(location.hash.split("?").slice(1).join("?")),observation=cahObservationRef(params),key=observation===undefined?cahSurveyRef(params):undefined;
 const invalidObservation=()=>{sec.replaceChildren(node("h2",null,cahTitle),node("p","notice","This link does not identify one exact retained CAH observation. No broader result was substituted."),link("Search CAH observations",route("cah-regulatory"),"button secondary"));sec.dataset.ready="invalid"};
 if(observation===null){invalidObservation();return}`);
 once('const m=await cahManifest(signal);if(epoch!==serial||signal.aborted)return;\n if(key){',`const m=await cahManifest(signal);if(epoch!==serial||signal.aborted)return;
 if(observation){
  if(!Object.hasOwn(m.shards,observation.shard)){invalidObservation();return}
  const rows=await cahLoadRows(m,[observation.shard],signal);
  if(epoch!==serial||signal.aborted)return;
  const found=rows.filter(x=>x[0]===observation.row);
  if(found.length!==1){invalidObservation();return}
  cahObservationDetail(sec,m,found[0]);return
 }
 if(key){`);
 return text.slice(0,lo)+s+text.slice(hi);
}
