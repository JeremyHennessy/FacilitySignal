"use strict";
// New product shell. No legacy UI scripts or styles imported. Only already-public pinned data.
const ROOT="../web/",fmt=new Intl.NumberFormat("en-US");
const sourcePins={
 hospital:["Hospitals","2026-11-12",5435,"222096b1bf7cfbfcb37c4c6375d6ba686c6e3ccdd7af47c542bfb91ad34d621a","xubh-q36u",null],
 nursing:["Nursing homes","2026-10-28",14686,"36363899e56c97433686ce8617a7d4b557b272a155e8a8eba1822c6f7a36e3ce","4pq5-n9py","Certified beds"],
 dialysis:["Dialysis facilities","2026-10-28",7471,"e8343f678ec1780ac49047f162754657f60eaa3f61b1d4f48ea4b55d39d4008a","23ew-n7w9","Dialysis stations"],
 "home-health":["Home health agencies","2026-10-21",12409,"3b244338ff11e39258aa0620a4b3a6f1813c6b8569f0290380f06493e0344d3d","6jpm-sxkc",null],
 hospice:["Hospice providers","2026-11-20",6470,"3e1cf8b371d40e78ad387a76da5487115c455279087b7672a21bfdc3847b1bb4","yc9t-dgbk",null],
 rehabilitation:["Inpatient rehabilitation","2026-09-23",1222,"65bbd35e32ff5a1379c30c53c316ebcdee5d1712ee3192df01f9b210aef4f28d","7t8x-u3ir",null],
 "long-term-hospital":["Long-term care hospitals","2026-09-23",311,"e062c2a3c57be0e47f473c48be2c0c8aa1f77d456091c5a041fe1bf2569894d9","azum-44iv","Reported total beds"]
};
const pins={
 "public-directory/manifest.json":"fa392edb9108636fd4c2293147c7832fc5734759a6524bc2cdb321c8958c343b",
 "market-summary.json":"801eefa759e4cab2312f8f56db1a9f0fcae07da2112cff03fff6da127919d1e6",
 "market-boundaries.json":"01533584ce868932a14909b678080f31ede1f75ff1cd760759139f1739d62090",
 "nursing-chain-evidence.json":"93c9c581f78511e79a22255524c14f2b34a62545598a8633eea6bb6efab22322",
 "public-intelligence.json":"56b30bfb9625edbdf49ed5205fe8fc2356b4cd0d8f372fc00fe59fcc0046db0f",
 "institutional-evidence.json":"7e5c5afa86a535c1acf753b39a5f1ad97dc3ecb925cded12e64a4dd703dd567d"
};
const institution={
 hospital:["ff2a82a7149975fb86348e7f901aa3bcd9f3701e8b0ecd0ab34702df193ff559",["emergency_services"],[4501]],
 nursing:["ab70309ae6f0ee86b19fe9acb61a6d2953f970d3b09e80bb9b090e4b19ce35a2",["ownership_change_12_months"],[60]],
 dialysis:["9b0232d73b8aa9628b51bc76b7246b8590daa0393ec9dfd3126171ce571469ed",["chain_owned_or_managed","late_shift","in_center_hemodialysis","peritoneal_dialysis","home_hemodialysis_training"],[6734,1136,6959,4067,2411]]
};
const fieldLabels={emergency_services:"Emergency services",ownership_change_12_months:"Ownership change in preceding 12 months",chain_owned_or_managed:"Chain owned or managed",late_shift:"Shift starting at 5 p.m. or later",in_center_hemodialysis:"In-center hemodialysis",peritoneal_dialysis:"Peritoneal dialysis",home_hemodialysis_training:"Home hemodialysis training"};
const keys=Object.keys(sourcePins),app=document.getElementById("content"),cache=new Map(),storeKey="facilitysignal.public.portfolio.v1";
let baseline,serial=0,controller;
function need(ok,message){if(!ok)throw new Error(message)}
function node(tag,cls,txt){const n=document.createElement(tag);if(cls)n.className=cls;if(txt!==undefined)n.textContent=String(txt);return n}
function add(n,...children){n.append(...children.flat().filter(x=>x!==undefined&&x!==null));return n}
function link(label,href,cls){need(typeof href==="string"&&href.startsWith("#"),"Research navigation must remain in FacilitySignal");const a=node("a",cls,label);a.href=href;return a}
// Source identification remains auditable, but never navigates away from the app.
function provenance(label,href){const u=new URL(href);need(u.protocol==="https:","Unqualified source provenance");const cms=u.hostname==="cms.gov"||u.hostname.endsWith(".cms.gov"),id=u.pathname.match(/\/dataset\/([a-z0-9-]+)(?:\/|$)/i)?.[1];const span=node("span","small","Source: "+(cms?"CMS":u.hostname)+(id?" · "+id:""));span.title=label+" — "+u.href;return span}
function route(view,p={}){const s=new URLSearchParams();for(const [k,v] of Object.entries(p))if(v!==""&&v!==undefined&&v!==null)s.set(k,String(v));return "#"+view+(s.size?"?"+s:"")}
function parse(){const [view,...q]=location.hash.slice(1).split("?");return {view:view||"home",p:Object.fromEntries(new URLSearchParams(q.join("?")))}}
function set(view,p){location.hash=route(view,p)}
function button(label,handler,cls){const b=node("button",cls,label);b.type="button";b.addEventListener("click",handler);return b}
function field(label,name,value="",opts=null){const l=node("label",null,label),c=node(opts?"select":"input");c.name=name;if(opts){for(const [v,t] of opts){const o=node("option",null,t);o.value=v;c.append(o)}}else{c.type="search";c.maxLength=100}c.value=value;return add(l,c)}
const n=v=>fmt.format(v),sourceLabel=k=>sourcePins[k]?.[0]||k,official=k=>"https://data.cms.gov/provider-data/dataset/"+sourcePins[k][4],key=r=>[r.source,r.state,r.ccn].join(":");
const cap=r=>/^\d+$/.test(String(r.capacity??"").trim())&&Number.isSafeInteger(Number(r.capacity))?Number(r.capacity):null;
const display=x=>x===null||x===undefined||x===""?"Not reported":String(x);
function pagehead(k,title,subtitle){return add(node("div","pagehead"),node("p","eyebrow",k),node("h1",null,title),node("p",null,subtitle))}
function panel(title,...children){return add(node("section","panel"),node("h2",null,title),...children)}
function facts(rows){return add(node("dl","facts"),rows.map(([a,b])=>add(node("div"),node("dt",null,a),node("dd",null,display(b)))))}
function table(headers,rows){const t=node("table"),head=node("thead"),body=node("tbody");head.append(add(node("tr"),headers.map(h=>node("th",null,h))));for(const r of rows)body.append(add(node("tr"),r.map(c=>add(node("td"),c instanceof Node?c:document.createTextNode(display(c))))));return add(node("div","table-scroll"),add(t,head,body))}
const namedTable=(id,label,headers,rows)=>{const t=table(headers,rows);t.id=id;t.setAttribute("role","region");t.setAttribute("aria-label",label);t.tabIndex=0;return t};
function controls(){return node("div","toolbar")}
function srcOpts(){return [["","All categories"],...keys.map(k=>[k,sourceLabel(k)])]}
function stateOpts(){return [["","All jurisdictions"],...baseline.manifest.jurisdictions.map(s=>[s,s])]}
async function exact(path,hash,signal,maxBytes=20_000_000,reload=false){need(/^[a-f0-9]{64}$/.test(hash),"Unpinned source");const id=path+hash;if(cache.has(id))return cache.get(id);const url=ROOT+path+"?v="+hash.slice(0,16);const narrowlyRecoverable=["cms-hospital-catalog/shards/catalog-ipf-facility-matched-OH.json","cms-qcor-hospice/shards/VI.json","dialysis-service-evidence.json","cms-held-factual-asc/shards/catalog-asc-quality-facility-unmatched-MD.json","cms-hospital-remaining-vha/shards/remaining-vha-behavioral-vha-unlinked-OK.json","cms-hospital-remaining-vha/shards/remaining-vha-behavioral-vha-unlinked-OR.json","cms-hospital-remaining-vha/shards/remaining-vha-behavioral-vha-unlinked-KS.json"].includes(path),policy=narrowlyRecoverable?{redirect:"error"}:{};let r=await fetch(url,reload?{signal,cache:"reload",...policy}:{signal,...policy});if(r.status===503&&(narrowlyRecoverable?!r.redirected:/^(?:cms-hospital-remaining-structured\/shards\/remaining-(?:spending-claim|psi-precision)-(?:matched|unmatched)-[A-Z]{2}|cms-hospital-remaining-vha\/shards\/remaining-vha-timely-vha-unlinked-[A-Z]{2}|cms-qcor-extension\/shards\/FS-032-(?:[0-2][0-9]|3[01])|cms-hospital-general\/shards\/MO)\.json$/.test(path))&&!signal.aborted){await new Promise(resolve=>setTimeout(resolve,250));signal.throwIfAborted();r=await fetch(url,{signal,cache:"reload",...policy})}if(!r.ok)throw Object.assign(new Error("Source unavailable"),{status:r.status,sourcePath:path});const bytes=await r.arrayBuffer();need(bytes.byteLength<maxBytes,"Source too large");const actual=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",bytes)),b=>b.toString(16).padStart(2,"0")).join("");need(actual===hash,"Source edition changed; requalification required");const doc=JSON.parse(new TextDecoder().decode(bytes));cache.set(id,doc);return doc}
async function start(signal){const [manifest,market,boundaries]=await Promise.all(["public-directory/manifest.json","market-summary.json","market-boundaries.json"].map(p=>exact(p,pins[p],signal)));need(manifest.provider_rows===48004&&market.provider_rows===manifest.provider_rows&&manifest.citation_source_rows===619069&&manifest.jurisdictions.length===56&&market.public_manifest_sha256===pins["public-directory/manifest.json"],"National source scope mismatch");for(const k of keys){const p=sourcePins[k],m=market.sources[k];need(m.release===p[1]&&m.rows===p[2]&&m.sha256===p[3]&&manifest.sources[k].published_records===p[2]&&Object.values(market.regions).reduce((a,r)=>a+r[k],0)===p[2],"Category source scope mismatch")}need(Object.keys(market.regions).length===56&&boundaries.regions.length===56,"Geographic scope mismatch");return {manifest,market,boundaries}}
async function directory(k,signal){need(Object.hasOwn(sourcePins,k),"Unknown provider category");const p=sourcePins[k],d=await exact("public-directory/"+k+".json",p[3],signal);need(d.source===k&&d.release===p[1]&&d.row_count===p[2]&&d.records.length===p[2],"Directory edition mismatch");const result=d.records.map(r=>{need(/^[A-Z0-9]{6}$/.test(r.ccn)&&baseline.manifest.jurisdictions.includes(r.state)&&typeof r.name==="string","Invalid source identity");return {...r,source:k,release:p[1]}});need(new Set(result.map(key)).size===result.length,"Duplicate exact source keys");return result}
function validSaved(r){return r&&Object.keys(r).sort().join("|")==="ccn|name|release|source|state"&&Object.hasOwn(sourcePins,r.source)&&baseline.manifest.jurisdictions.includes(r.state)&&/^[A-Z0-9]{6}$/.test(r.ccn)&&typeof r.name==="string"&&r.name.length>0&&r.name.length<=300&&/^\d{4}-\d{2}-\d{2}$/.test(r.release)}
function saved(){const raw=localStorage.getItem(storeKey);if(raw===null)return [];const a=JSON.parse(raw);need(Array.isArray(a)&&a.length<=100&&a.every(validSaved)&&new Set(a.map(key)).size===a.length,"Invalid saved portfolio; storage unchanged");return a}
function saveRows(rows){const current=saved(),seen=new Set(current.map(key)),picked=rows.map(({source,state,ccn,name,release})=>({source,state,ccn,name,release}));need(picked.every(validSaved)&&new Set(picked.map(key)).size===picked.length,"Invalid selection");const fresh=picked.filter(r=>!seen.has(key(r)));need(current.length+fresh.length<=100,"Portfolio limit reached; no records saved");if(fresh.length)localStorage.setItem(storeKey,JSON.stringify([...current,...fresh]));return fresh.length}
function csv(name,rows){const safe=v=>{if((Number.isSafeInteger(v)||typeof v==="number"&&Number.isSafeInteger(v*2))&&v<0)return '"'+String(v)+'"';let s=String(v??"");if(/^[\s]*[=+@-]/.test(s))s="'"+s;return '"'+s.replaceAll('"','""')+'"'};const blob=new Blob([rows.map(r=>r.map(safe).join(",")).join("\r\n")+"\r\n"],{type:"text/csv;charset=utf-8"}),url=URL.createObjectURL(blob),a=node("a");a.href=url;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000)}
function exportRows(rows){csv("facilitysignal-provider-records.csv",[["source","release","ccn","state","name","city","zip","reported_capacity","capacity_unit"],...rows.map(r=>[r.source,r.release,r.ccn,r.state,r.name,r.city,r.zip,cap(r),sourcePins[r.source][5]||"not applicable"] )])}
// Rich directory export is separate from the established selected-record CSV.
function exportDirectoryEvidence(rows,context,scope){
 const {args,flags,fire,health,hospiceZip}=context;
 const headers=["source","release","ccn","state","name","address","city","zip","capacity_source_literal","reported_capacity","capacity_unit","capacity_evidence","dataset_id","directory_sha256","institutional_filter_field","institutional_filter_value","institutional_evidence","institutional_source_sha256","historical_fire_rows","fire_source_release","fire_payload_sha256","historical_health_rows","health_source_release","health_payload_sha256"];
 if(hospiceZip)headers.push("hospice_historical_distinct_zip_count","hospice_zip_source_release","hospice_zip_dataset_id","hospice_zip_payload_sha256","hospice_zip_source_sha256");
 const values=rows.map(r=>{
  const pin=sourcePins[r.source],unit=pin[5],c=unit?cap(r):null,flag=args.institutionalField||"",flagValue=flag?flags?.get(evidenceKey(r))?.[flag]:"";
  if(flag)need(flagValue===args.institutionalValue,"Exact institutional export evidence mismatch");
  return [r.source,r.release,r.ccn,r.state,r.name,r.address,r.city,r.zip,unit?r.capacity:"",c,unit||"",!unit?"not_applicable":c===null?"missing_or_nonnumeric":"reported_numeric",pin[4],pin[3],flag,flagValue,flag?"qualified_filter_evidence":institution[r.source]?"not_evaluated":"not_applicable",flag?institution[r.source][0]:"",fire?fire.get(evidenceKey(r)):"",fire?firePin.release:"",fire?firePin.payload:"",health?health.get(evidenceKey(r)):"",health?healthPin.release:"",health?healthPin.payload:"",...(hospiceZip?[hospiceZip.counts.get(r.ccn),hospiceZip.release,communityZipPins.hospice.catalog,communityZipPins.hospice.hash,communityZipPins.hospice.source]:[])];
 });
 csv("facilitysignal-directory-"+scope+"-evidence.csv",[headers,...values]);
}
function providerLink(r,origin=location.hash){return add(node("div"),link(r.name,route("facility",{source:r.source,state:r.state,ccn:r.ccn,return:origin})),node("small",null,r.ccn+" · "+sourceLabel(r.source)))}
function countRegion(st,src){const data=baseline.market.regions;return st?src?data[st][src]:keys.reduce((a,k)=>a+data[st][k],0):src?sourcePins[src][2]:baseline.manifest.provider_rows}
async function landscape(p,signal,epoch){const st=baseline.manifest.jurisdictions.includes(p.state)?p.state:"",src=keys.includes(p.source)?p.source:"",M=baseline.manifest;
 const form=node("form","quick-find");form.append(field("Find a provider, CCN, city or ZIP","q"),node("button",null,"Explore records"));form.addEventListener("submit",e=>{e.preventDefault();set("directory",{q:new FormData(form).get("q")})});
 app.append(add(node("section","landscape-lead"),pagehead("United States / healthcare intelligence","U.S. healthcare landscape","Explore the national provider landscape, then investigate the facilities, organizations and historical evidence that matter to your research."),form));
 const metric=(label,value,scope)=>add(node("div","metric"),node("span",null,label),node("strong",null,n(value)),node("small",null,scope));
 app.append(add(node("section","metrics"),metric("Published provider records",M.provider_rows,"Seven CMS provider categories"),metric("Reported jurisdictions",M.jurisdictions.length,"States and territories"),metric("Provider categories",keys.length,"Separate CMS provider record types")));
 const map=add(node("section","map-panel"),node("p","eyebrow","Geographic distribution"),node("h2",null,"National market atlas"),node("p",null,"Select a jurisdiction to investigate its reported provider records."));
 const sourceField=field("Provider category","source",src,srcOpts()),stateField=field("Jurisdiction","state",st,stateOpts());
 for(const control of [sourceField,stateField])control.querySelector("select").addEventListener("change",()=>set("landscape",{state:stateField.querySelector("select").value,source:sourceField.querySelector("select").value}));
 map.append(add(node("div","map-controls"),sourceField,stateField));const svg=document.createElementNS("http://www.w3.org/2000/svg","svg");svg.setAttribute("viewBox",baseline.boundaries.view_box);svg.setAttribute("class","map");svg.setAttribute("role","group");svg.setAttribute("aria-label","Provider counts by jurisdiction");
 const colors=["#25463b","#4d7760","#86a876","#c9df9c","#f3e5a5"],peak=Math.max(...M.jurisdictions.map(s=>countRegion(s,src)));
 for(const r of baseline.boundaries.regions){need(M.jurisdictions.includes(r.state),"Invalid map region");const v=countRegion(r.state,src),idx=v===0?0:Math.max(1,Math.min(4,Math.ceil(Math.sqrt(v/peak)*4))),path=document.createElementNS(svg.namespaceURI,"path");path.setAttribute("d",r.path);path.setAttribute("fill",colors[idx]);path.setAttribute("tabindex","0");path.setAttribute("role","button");path.setAttribute("aria-pressed",String(st===r.state));path.setAttribute("aria-label",r.name+": "+n(v)+" provider records");const t=document.createElementNS(svg.namespaceURI,"title");t.textContent=r.name+" · "+n(v);path.append(t);const choose=()=>set("landscape",{state:r.state,source:src});path.addEventListener("click",choose);path.addEventListener("keydown",e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();choose()}});svg.append(path)}
 map.append(svg,add(node("div","legend"),node("small",null,"Fewer records"),...colors.map((_,i)=>node("span","l"+i)),node("small",null,"More records")),node("small",null,"Census 2025 display boundaries; provider geography is reported, not verified site coordinates."));
 const side=add(node("section","map-side"),node("p","eyebrow",st?"Selected jurisdiction":"National coverage"),node("h2",null,st?baseline.boundaries.regions.find(r=>r.state===st).name:"United States"),node("strong","count",n(countRegion(st,src))),node("p","muted",src?sourceLabel(src):"Published provider source records"));
 const counts=keys.map(k=>[k,countRegion(st,k)]).sort((a,b)=>b[1]-a[1]);const max=Math.max(1,...counts.map(x=>x[1]));side.append(add(node("ul","distribution"),counts.map(([k,v])=>{const meter=node("meter");meter.min=0;meter.max=max;meter.value=v;meter.setAttribute("aria-label",sourceLabel(k)+" count");return add(node("li"),add(node("div","barline"),link(sourceLabel(k),route("directory",{state:st,source:k})),node("strong",null,n(v))),meter)})),link("Investigate "+(st||"all markets"),route("directory",{state:st,source:src}),"button"),node("small",null,"Counts are source records from pinned editions, not distinct buildings."));
 app.append(add(node("div","market-layout"),map,side));
 const coverage=await researchCoverage(signal);if(epoch!==serial||signal.aborted)return;app.append(coverage);
 app.append(add(node("section","workflow-strip"),...[
 ["Organizations","Trace reported nursing chains","Explore source-defined group membership and regional footprints.",route("organizations")],
 ["Portfolio","Build a research universe","Save exact source records for comparison and evidence review.",route("portfolio")],
 ["Evidence","Understand the underlying data","Review qualified regulatory, service, environmental and financial research.",route("evidence")]
 ].map(([k,h,d,u])=>add(link("",u),node("span",null,k),node("h3",null,h),node("p",null,d)))));
}
const firePin={payload:"60365b05b5241c289049eaea04c39cecce53ee6aebbfb719b5577a315bdba0f0",release:"2026-10-28",rows:200387,groups:13909};
const healthPin={payload:"34d86813b4abc6bc6453dbb1cbacec847a0d1d330e0a5de1e622b39f7f4e2707",release:"2026-10-28",rows:418682,groups:14624};
const historicalPins={hospital:{form:"hospital",payload:"48691c4574b372eed3dd50b17b75b04cbeb48b4c1e03f4789d57c4ce8554e3d5",rows:3561,providers:3508,fields:["available_beds_at_period_end"],official:"https://data.cms.gov/provider-compliance/cost-reports/hospital-provider-cost-report"},nursing:{form:"snf",payload:"fb710c1ad8d8bdc94f0d42717c91b2a5ad7285bcb1cb6e2de9055faf5de3035f",rows:13408,providers:12894,fields:["available_beds_at_period_end","available_bed_days"],official:"https://data.cms.gov/provider-compliance/cost-reports/skilled-nursing-facility-cost-report"}};
const evidenceKey=r=>r.state+":"+r.ccn;
async function citationGroups(kind,signal){
 need(kind==="fire"||kind==="health","Unsupported citation source");
 const pin=kind==="fire"?firePin:healthPin,source="nursing-"+kind;
 const [pack,rows]=await Promise.all([exact("public-directory/"+source+".json",pin.payload,signal),directory("nursing",signal)]);
 need(pack.source===source&&pack.release===pin.release&&pack.row_count===pin.rows&&pack.records.length===pin.groups&&baseline.manifest.sources[source].source_rows===pin.rows&&baseline.manifest.sources[source].published_records===pin.groups,"Citation evidence scope mismatch");
 const allowed=new Set(rows.map(evidenceKey)),by=new Map();let total=0;
 for(const r of pack.records){const id=evidenceKey(r);need(allowed.has(id)&&!by.has(id)&&Number.isSafeInteger(r.citation_rows)&&r.citation_rows>0&&r.citation_rows<=pin.rows,"Invalid citation evidence group");by.set(id,r.citation_rows);total+=r.citation_rows}
 need(total===pin.rows,"Citation evidence count mismatch");return by
}
const fireGroups=signal=>citationGroups("fire",signal),healthGroups=signal=>citationGroups("health",signal);
function fiscalDate(v){if(typeof v!=="string"||!/^\d{4}-\d{2}-\d{2}$/.test(v))return false;const d=new Date(v+"T00:00:00Z");return Number.isFinite(d.valueOf())&&d.toISOString().slice(0,10)===v}
async function historicalReports(source,signal){
 const pin=historicalPins[source];need(pin,"Unsupported cost report form");
 const [pack,rows]=await Promise.all([exact("hcris-capacity/"+pin.form+".json",pin.payload,signal),directory(source,signal)]);
 need(pack.version===1&&pack.scope==="FY2024 selected CMS PUF historical report capacity; exact matched candidate cohort, not current certified capacity"&&pack.form===pin.form&&pack.records.length===pin.rows,"Historical report scope mismatch");
 const directoryKeys=new Map(rows.map(r=>[r.ccn,r]));need(directoryKeys.size===rows.length,"Historical directory identifier collision");
 const reports=new Map(),seen=new Set();for(const r of pack.records){
 need(Object.keys(r).sort().join("|")==="ccn|measures|period_begin|period_end|report_key|state"&&typeof r.report_key==="string"&&/^\d{1,20}$/.test(r.report_key)&&!seen.has(r.report_key)&&directoryKeys.get(r.ccn)?.state===r.state&&fiscalDate(r.period_begin)&&fiscalDate(r.period_end)&&r.period_begin>="2023-10-01"&&r.period_begin<="2024-09-30"&&r.period_end>=r.period_begin&&Object.keys(r.measures).sort().join("|")===pin.fields.slice().sort().join("|")&&Object.values(r.measures).every(v=>v===null||(Number.isSafeInteger(v)&&v>=0)),"Invalid historical report row");
 seen.add(r.report_key);const id=evidenceKey(r);if(!reports.has(id))reports.set(id,[]);reports.get(id).push(r)}
 need(reports.size===pin.providers,"Historical provider count mismatch");return reports
}
// The Pages build admits only the pinned six-field CMS PUF. Never resolve a private path there.
function snfPublic(){
 return typeof location!=="undefined"&&/^\/FacilitySignal\/product\/(?:index\.html)?$/.test(location.pathname)&&
  (location.origin==="https://jeremyhennessy.github.io"||["127.0.0.1","localhost","[::1]"].includes(location.hostname));
}
const snfFinancialPin={path:"hcris-financial/snf-contract-labor.json",sha:"ce2d72f7e76a7a5d6543deeed4c440816d90d898b4b835a31691c1c851b49016",scope:"Historical CMS-2540-10 adjusted specified contract personnel expense, USD; not maintenance spending or current purchasing intent",label:"Adjusted specified contract personnel expense",limit:"CMS FY2024 public use file · CMS-2540-10 S3-Part2-Line-14-Column-3. Historical adjusted expense for contracted direct care and specified management roles. Not total outsourcing, maintenance, profit, current spending or purchasing intent. A blank is unknown. Compare only identical fiscal periods."};
const snfFinancialActive=()=>snfPublic()||typeof location!=="undefined"&&["127.0.0.1","localhost","[::1]"].includes(location.hostname)&&new URLSearchParams(location.search).get("snf-financial-candidate")===snfFinancialPin.sha;
async function snfFinancialReports(signal){
 if(!snfFinancialActive())return undefined;
 const [pack,capacity]=await Promise.all([exact(snfPublic()?"cms-snf-fy2024/contract-personnel.json":snfFinancialPin.path,snfFinancialPin.sha,signal,1804657),historicalReports("nursing",signal)]);
 need(Object.keys(pack).sort().join("|")==="form|records|scope|version"&&pack.version===1&&pack.form==="snf"&&pack.scope===snfFinancialPin.scope&&Array.isArray(pack.records)&&pack.records.length===13408,"Financial projection scope mismatch");
 const allowed=new Map();for(const rows of capacity.values())for(const x of rows){need(!allowed.has(x.report_key),"Financial capacity report collision");allowed.set(x.report_key,x)}
 need(allowed.size===13408,"Financial capacity cohort mismatch");
 const out=new Map();let positive=0,blank=0;
 for(const x of pack.records){const c=allowed.get(x.report_key),v=x.contract_labor_usd;
  need(Object.keys(x).sort().join("|")==="ccn|contract_labor_usd|period_begin|period_end|report_key|state"&&c&&!out.has(x.report_key)&&["ccn","state","period_begin","period_end","report_key"].every(k=>c[k]===x[k])&&(v===null||(Number.isSafeInteger(v)&&v>0)),"Financial report identity or value mismatch");
  if(v===null)blank++;else positive++;out.set(x.report_key,x);
 }
 need(out.size===13408&&positive===10003&&blank===3405,"Financial value-state counts mismatch");return out;
}
function snfFinancialRow(financial,r,x){
 const row=financial?.get(x.report_key);
 need(row&&r.source==="nursing"&&row.ccn===r.ccn&&row.state===r.state&&["report_key","period_begin","period_end"].every(k=>row[k]===x[k]),"No exact financial report match");
 return row;
}
function snfFinancialPanel(r,reports,financial){
 const sec=panel("Historical contract personnel expense (USD)",node("p","small",snfFinancialPin.limit));sec.id="snf-financial-evidence";
 if(!financial||reports===undefined){sec.append(node("p","notice","Qualified financial evidence unavailable. No value inferred."));return sec}
 if(!reports.length){sec.append(node("p","notice","No exact historical report in the qualified cohort. Missing is not zero."));return sec}
 const rows=reports.map(x=>snfFinancialRow(financial,r,x));
 sec.append(namedTable("snf-financial-reports","Historical contract personnel expense",["Report key","Fiscal period","Reported USD","Evidence status"],rows.map((x,i)=>[reportLink(r,reports[i]),x.period_begin+" to "+x.period_end,x.contract_labor_usd===null?"Not reported":n(x.contract_labor_usd),x.contract_labor_usd===null?"Not reported — not zero":"Reported positive"])),
 provenance("CMS skilled nursing cost report",historicalPins.nursing.official),
 button("Export exact financial evidence CSV",()=>csv("facilitysignal-snf-financial-evidence.csv",[["report_key","ccn","state","period_begin","period_end","contract_labor_usd","evidence_status","unit","source_form","source_coordinate","projection_sha256"],...rows.map(x=>[x.report_key,x.ccn,x.state,x.period_begin,x.period_end,x.contract_labor_usd,x.contract_labor_usd===null?"not_reported":"reported_positive","USD","CMS-2540-10","S3-Part2-Line-14-Column-3",snfFinancialPin.sha])]),"secondary"));
 return sec;
}
// A bad financial response leaves capacity usable. A requested expense filter must never silently widen.
async function publicExpense(source,signal,section){
 if(source!=="nursing"||!snfPublic())return;
 try{
  const data=await snfFinancialReports(signal);
  signal.throwIfAborted();
  section.append(node("p","small",snfFinancialPin.limit));
  return data;
 }catch(e){signal.throwIfAborted();section.append(node("p","notice","Contract personnel expense could not be verified. Capacity evidence remains separate."))}
}
const expenseHeading=data=>data?["Contract personnel (USD)"]:[];
function expenseCells(data,provider,report){
 if(!data)return [];
 const v=snfFinancialRow(data,provider,report).contract_labor_usd;
 return [v===null?"Not reported":n(v)];
}
const expenseExportHeaders=data=>data?["contract_labor_usd","contract_labor_evidence","contract_labor_source","contract_labor_projection_sha256"]:[];
function expenseExport(data,provider,report){
 if(!data)return [];
 const amount=report?snfFinancialRow(data,provider,report).contract_labor_usd:null;
 return [amount,report?historicalStatus(amount):"not_applicable_no_report","CMS FY2024 PUF · CMS-2540-10 S3-Part2-Line-14-Column-3",snfFinancialPin.sha];
}
function reportRows(reports,r){
 const rows=(reports.get(evidenceKey(r))||[]).slice().sort((a,b)=>b.period_begin.localeCompare(a.period_begin)||b.period_end.localeCompare(a.period_end)||a.report_key.localeCompare(b.report_key));
 need(!rows.some((x,i)=>i>0&&rows[i-1].period_begin<=x.period_end),"Ambiguous or overlapping historical reporting periods; no substitute report shown");return rows
}
function parameters(p){
 const field=p.field||"any",reported=p.reported||"all",sort=p.sort||"name";
 need(!p.source||keys.includes(p.source),"Invalid provider category");need(!p.state||baseline.manifest.jurisdictions.includes(p.state),"Invalid jurisdiction");
 need(["any","name","id","city","zip","address"].includes(field)&&["all","known","unknown"].includes(reported)&&["name","capacity_desc","capacity_asc"].includes(sort),"Invalid search option");
 need(!p.q||p.q.length<=100,"Search too long");let min=null,max=null,fire=null,health=null,hospiceZip=null;
 for(const k of ["min","max"]){if(!p[k]&&p[k]!=="0")continue;need(/^\d{1,7}$/.test(p[k])&&Number(p[k])<=1000000,"Capacity bounds must be integers from 0 to 1,000,000");if(k==="min")min=Number(p[k]);else max=Number(p[k])}
 const capacityFilter=reported!=="all"||min!==null||max!==null||sort!=="name";
 need(!capacityFilter||sourcePins[p.source]?.[5],"Choose one capacity-qualified category before filtering or sorting capacity.");
 need(min===null||max===null||min<=max,"Minimum capacity exceeds maximum");need(reported!=="unknown"||min===null&&max===null,"Missing capacity cannot be combined with bounds");
 if(p.fire){need(p.source==="nursing"&&/^[1-9]\d{0,5}$/.test(p.fire)&&Number(p.fire)<=firePin.rows,"Fire history requires nursing and a positive source-row minimum");fire=Number(p.fire)}
 if(p.health){need(p.source==="nursing"&&/^[1-9]\d{0,5}$/.test(p.health)&&Number(p.health)<=healthPin.rows,"Health history requires nursing and a positive source-row minimum");health=Number(p.health)}
 if(p.min_hospice_zip_count){need(p.source==="hospice"&&/^[1-9]\d{0,5}$/.test(p.min_hospice_zip_count)&&Number(p.min_hospice_zip_count)<=communityZipPins.hospice.observations,"Historical hospice ZIP filtering requires hospice and a positive source-count minimum");hospiceZip=Number(p.min_hospice_zip_count)}
 const institutionalField=p.institutional_field||"",institutionalValue=p.institutional_value||"";
 need(!institutionalField&&!institutionalValue||institution[p.source]?.[1].includes(institutionalField)&&["reported_yes","reported_no"].includes(institutionalValue),"Choose an applicable institutional characteristic and reported yes/no value");
 return {...p,field,reported,sort,min,max,fire,health,hospiceZip,institutionalField,institutionalValue}
}
function filteredRows(rows,p,flags=null,fire=null,health=null,hospiceZip=null){
 const q=String(p.q||"").trim().toLowerCase(),alpha=(a,b)=>a.name.localeCompare(b.name)||key(a).localeCompare(key(b));
 const selected=rows.filter(r=>{if(p.state&&r.state!==p.state)return false;const value=k=>String(r[k]||"").toLowerCase();
 if(q){const found=p.field==="any"?["name","ccn","city","zip","address"].some(k=>value(k).includes(q)):["id","city","zip"].includes(p.field)?value(p.field==="id"?"ccn":p.field)===q:value(p.field).includes(q);if(!found)return false}
 const c=cap(r);if(p.reported==="known"&&c===null||p.reported==="unknown"&&c!==null||p.min!==null&&(c===null||c<p.min)||p.max!==null&&(c===null||c>p.max))return false;
 if(flags&&flags.get(evidenceKey(r))?.[p.institutionalField]!==p.institutionalValue)return false;
 if(fire&&(!fire.has(evidenceKey(r))||fire.get(evidenceKey(r))<p.fire))return false;
 if(health&&(!health.has(evidenceKey(r))||health.get(evidenceKey(r))<p.health))return false;
 if(hospiceZip&&(!hospiceZip.counts.has(r.ccn)||hospiceZip.counts.get(r.ccn)<p.hospiceZip))return false;
 return true});
 return selected.sort((a,b)=>{if(p.sort==="name")return alpha(a,b);const x=cap(a),y=cap(b);if(x===null||y===null)return x===y?alpha(a,b):x===null?1:-1;return (p.sort==="capacity_desc"?y-x:x-y)||alpha(a,b)})
}
function advancedControls(form,p){
 const details=node("details","advanced-options");details.open=Boolean(p.field!=="any"||p.reported!=="all"||p.min!==null||p.max!==null||p.fire!==null||p.health!==null||p.hospiceZip!==null||p.institutionalField||p.sort!=="name");
 const grid=node("div","advanced-grid");const fieldSelect=field("Search field","field",p.field,[["any","All public identity fields"],["name","Provider name contains"],["id","Exact CCN"],["city","Exact city"],["zip","Exact ZIP"],["address","Address contains"]]);
 const reported=field("Capacity evidence","reported",p.reported,[["all","Any evidence"],["known","Numeric value reported"],["unknown","Missing / nonnumeric"]]);
 const min=field("Minimum capacity","min",p.min??""),max=field("Maximum capacity","max",p.max??""),fire=field("Minimum historical fire citation rows","fire",p.fire??""),health=field("Minimum historical health citation rows","health",p.health??"");
 for(const wrap of [min,max,fire,health]){const input=wrap.querySelector("input");input.type="number";input.min=wrap===fire||wrap===health?"1":"0";input.max=wrap===fire?String(firePin.rows):wrap===health?String(healthPin.rows):"1000000";input.step="1"}
 const hospiceZip=field("Minimum historical hospice ZIP count","min_hospice_zip_count",p.hospiceZip??""),hospiceZipInput=hospiceZip.querySelector("input");hospiceZipInput.type="number";hospiceZipInput.min="1";hospiceZipInput.max=String(communityZipPins.hospice.observations);hospiceZipInput.step="1";
 const sort=field("Sort records","sort",p.sort,[["name","Name A–Z"],["capacity_desc","Capacity high to low"],["capacity_asc","Capacity low to high"]]);
 const flag=field("Institutional characteristic","institutional_field",p.institutionalField,[["","Any characteristic"],...(institution[p.source]?.[1]||[]).map(f=>[f,fieldLabels[f]])]);
 const flagValue=field("Reported value","institutional_value",p.institutionalValue,[["","Choose value"],["reported_yes","Reported yes"],["reported_no","Reported no"]]);
 const category=form.querySelector("select[name=source]"),reset=()=>{
 const source=category.value,capacity=Boolean(sourcePins[source]?.[5]),f=flag.querySelector("select"),v=flagValue.querySelector("select"),prior=f.value;
 f.replaceChildren();for(const id of ["",...(institution[source]?.[1]||[])]){const o=node("option",null,id?fieldLabels[id]:"Any characteristic");o.value=id;f.append(o)}f.value=Array.from(f.options).some(o=>o.value===prior)?prior:"";
 for(const el of [reported,min,max,sort]){const c=el.querySelector("input,select");c.disabled=!capacity;if(!capacity)c.value=c.name==="reported"?"all":c.name==="sort"?"name":""}
 for(const wrap of [fire,health]){const ff=wrap.querySelector("input");ff.disabled=source!=="nursing";if(ff.disabled)ff.value=""}
 f.disabled=!institution[source];v.disabled=!f.value;if(v.disabled)v.value="";
 hospiceZipInput.disabled=source!=="hospice";if(hospiceZipInput.disabled){hospiceZipInput.value="";hospiceZip.remove()}else if(!grid.contains(hospiceZip))grid.append(hospiceZip);
 };category.addEventListener("change",reset);flag.querySelector("select").addEventListener("change",reset);
 details.append(node("summary",null,"Advanced evidence filters"),grid,node("p","small","Capacity units remain separate. Historical health and fire rows are not current violations; missing evidence is not zero. Reported characteristics are not current service availability."));
 grid.append(fieldSelect,reported,min,max,sort,flag,flagValue,fire,health);reset();return details
}
function renderRows(rows,view,p,exportContext=null){const limit=25,page=Math.max(1,Math.min(Math.ceil(rows.length/limit)||1,/^\d{1,5}$/.test(p.page||"")?Number(p.page):1)),subset=rows.slice((page-1)*limit,page*limit),selected=new Set(),status=node("p","small","Select exact records from the current page."),save=button("Save selected",()=>{try{const chosen=subset.filter(r=>selected.has(key(r)));const count=saveRows(chosen);status.textContent=n(count)+" new records saved; "+n(chosen.length-count)+" already saved."}catch(e){status.textContent=e.message}}),exportBtn=button("Export selected",()=>exportRows(subset.filter(r=>selected.has(key(r)))),"secondary");save.disabled=exportBtn.disabled=true;
 const checks=[];let compareSelected=null;
 const refreshSelection=()=>{save.disabled=exportBtn.disabled=!selected.size;if(compareSelected)compareSelected.disabled=selected.size<2||selected.size>4;status.textContent=n(selected.size)+" selected"};
 const tr=subset.map(r=>{const c=node("input");c.type="checkbox";c.setAttribute("aria-label","Select "+r.name+" "+r.ccn);c.addEventListener("change",()=>{if(c.checked)selected.add(key(r));else selected.delete(key(r));refreshSelection()});checks.push([r,c]);return [c,providerLink(r),[r.city,r.state].filter(Boolean).join(", "),sourcePins[r.source][5]?(cap(r)===null?"Not reported":n(cap(r))+" "+sourcePins[r.source][5].toLowerCase()):"Not applicable",...(exportContext?.hospiceZip?[n(exportContext.hospiceZip.counts.get(r.ccn))]:[]),r.release]});
 const result=add(node("section","panel"),add(node("div","sectionhead"),node("h2",null,n(rows.length)+" matching source records"),node("small",null,"Exact source records, not property matches")),add(controls(),save,exportBtn,link("Open portfolio",route("portfolio"),"button secondary")),status);
 if(exportContext){
  const matched=button("Export matching directory evidence",()=>exportDirectoryEvidence(rows,exportContext,"matching"),"secondary"),current=button("Export current page evidence",()=>exportDirectoryEvidence(subset,exportContext,"page"),"secondary");
  matched.disabled=current.disabled=!rows.length;
  compareSelected=button("Save & compare",()=>{try{const chosen=subset.filter(r=>selected.has(key(r)));need(chosen.length>=2&&chosen.length<=4,"Select two to four exact records");saveRows(chosen);set("compare",{records:chosen.map(key).join("|"),directory_return:location.hash})}catch(e){status.textContent=e.message}},"secondary");compareSelected.disabled=true;
  const eligible=checks.filter(([r])=>validSaved({source:r.source,state:r.state,ccn:r.ccn,name:r.name,release:r.release}));
  const selectPage=button("Select page",()=>{for(const [r,c] of eligible){c.checked=true;selected.add(key(r))}refreshSelection()},"secondary"),clear=button("Clear selection",()=>{for(const [,c] of checks)c.checked=false;selected.clear();refreshSelection()},"secondary");selectPage.disabled=clear.disabled=!eligible.length;
  result.querySelector(".toolbar").append(matched,current,compareSelected,selectPage,clear);
 }
 if(!rows.length)return add(result,node("p","notice","No source records match these filters."));
 const resultsTable=table(["Select","Provider","Reported location","Capacity",...(exportContext?.hospiceZip?["Matched historical ZIP count"]:[]),"Source edition"],tr);
 if(exportContext?.hospiceZip){const header=resultsTable.querySelector("thead th:nth-child(5)");header.scope="col";header.setAttribute("role","columnheader")}
 result.append(resultsTable);
 const pager=add(node("div","pager"),node("span","page-count","Showing "+n((page-1)*limit+1)+"–"+n(Math.min(page*limit,rows.length))+" of "+n(rows.length)));if(page>1)pager.append(link("Previous",route(view,{...p,page:page-1}),"button secondary"));if(page*limit<rows.length)pager.append(link("Next",route(view,{...p,page:page+1}),"button secondary"));result.append(pager);return result}
// Explicit, bounded import of legacy advanced bookmarks; the legacy root remains intact.
async function legacyAdvancedBookmark(p,signal,epoch){
 const unsupported="This legacy bookmark is outside the qualified import scope; use the existing legacy application.";
 const query=location.hash.slice("#advanced?".length),pairs=new URLSearchParams(query),allowed=new Set(["source","state","field","q","page","run","reported","min_fire_rows"]);
 need(location.hash.startsWith("#advanced?")&&!query.includes("?")&&Array.from(pairs.keys()).every(k=>allowed.has(k))&&new Set(pairs.keys()).size===Array.from(pairs.keys()).length,unsupported);
 const nursingFire=p.source==="nursing";
 need((nursingFire?["NY","PA"].includes(p.state)&&/^[1-9]\d{0,5}$/.test(p.min_fire_rows||"")&&Number(p.min_fire_rows)<=firePin.rows:["long-term-hospital","rehabilitation"].includes(p.source)&&!pairs.has("min_fire_rows"))&&(!p.run||p.run==="1")&&(!p.reported||p.reported==="all"),unsupported);
 need(!p.field||["name","id","city","zip","address"].includes(p.field),unsupported);
 need(!p.page||/^[1-9]\d{0,4}$/.test(p.page),unsupported);
 const translated={source:p.source,state:p.state||"",field:p.field||"name",q:p.q||"",page:p.page||"1",...(nursingFire?{fire:p.min_fire_rows}:{})};
 const args=parameters(translated),[rows,fire]=await Promise.all([directory(p.source,signal),nursingFire?fireGroups(signal):null]);
 if(epoch!==serial||signal.aborted)return;
 const matches=filteredRows(rows,args,null,fire);
 const legacyOrder=matches.slice().sort((a,b)=>String(a.name||"").localeCompare(String(b.name||""),"en",{sensitivity:"base"})||String(a.state).localeCompare(String(b.state))||String(a.ccn).localeCompare(String(b.ccn)));
 need(matches.every((r,i)=>key(r)===key(legacyOrder[i])),unsupported);
 need(Number(translated.page)<=Math.max(1,Math.ceil(matches.length/25)),unsupported);
 location.replace(route("directory",translated));
}
async function discover(p,signal,epoch){
 const args=parameters(p);app.append(pagehead("Discover / exact provider records","Find facilities","Combine reported location, exact source identity, source-specific capacity and qualified historical evidence."));
 const form=add(node("form","search-form"),add(node("div","filterbar"),field("Search name, CCN, city, ZIP or address","q",p.q||""),field("Provider category","source",p.source||"",srcOpts()),field("Jurisdiction","state",p.state||"",stateOpts()),node("button",null,"Search")));
 form.append(advancedControls(form,args),link("Reset filters",route("directory")));form.addEventListener("submit",e=>{e.preventDefault();set("directory",Object.fromEntries(new FormData(form)))});app.append(add(node("section","panel"),form));
 if(communityZipPins[p.source])app.append(panel("Specialized service evidence",node("p","small","Investigate qualified historical service and ZIP coverage records."),link("Research community services",route("community-services",{source:p.source,state:p.state||""}),"button secondary")));
 if(p.source==="dialysis")app.append(panel("Specialized dialysis evidence",node("p","small","Investigate qualified Q3 2026 iQIES service observations, separate from Care Compare flags."),link("Research dialysis services",route("dialysis-services",{state:p.state||""}),"button secondary")));
 if(historicalPins[p.source])app.append(panel("Historical cost reports",node("p","small","Search published FY2024 report-level capacity with exact reporting periods."),link("Research historical reports",route("historical-reports",{source:p.source,state:p.state||""}),"button secondary")));
 if(p.source==="hospital")app.append(panel("CMS hospital quality research",link("Research hospital quality ratings",route("hospital-quality",{state:p.state||""}),"button secondary"),link("Research patient experience and CMS reference data",route("hospital-patient-experience",{kind:"hospital",state:p.state||""}),"button secondary"),link("Research clinical measures and benchmarks",route("hospital-clinical",{kind:"complications-hospital",state:p.state||""}),"button secondary"),link("Research outpatient surgery patient experience",route("hospital-outpatient-experience",{kind:"oas-hopd-hospital",state:p.state||""}),"button secondary"),link("Research CMS payment and performance",route("hospital-payment",{kind:"payment-mspb-hospital",state:p.state||""}),"button secondary"),link("Research cancer-hospital and additional clinical measures",route("hospital-additional-quality",{state:p.state||""}),"button secondary")));
 if(hospitalQcorCategories.includes(p.source))app.append(panel("Hospital regulatory research",link("Research hospital QCOR findings",route("hospital-regulatory",{state:p.state||""}),"button secondary"),link("Research hospital price transparency actions",route("hpt-enforcement",{state:p.state||""}),"button secondary")));
 if(p.source==="nursing")app.append(panel("Regulatory research",node("p","small","Investigate the dated survey summary and historical citation counts together."),link("Research nursing regulatory evidence",route("regulatory",{state:p.state||"",q:p.q||""}),"button secondary")));
 if(!p.source)app.append(panel("Market and geographic research",add(controls(),link("Research commercial markets",route("commercial",{state:p.state||""}),"button secondary"),link("Explore county hazard evidence",route("counties",{state:p.state||""}),"button secondary"),link("Research nursing regulatory evidence",route("regulatory",{state:p.state||""}),"button secondary"))));
 app.append(panel("Historical legal notice and survey research",link("Research CMS legal notices",route("public-notices"),"button secondary"),link("Research OPO surveys",route("opo-regulatory"),"button secondary"),link("Research CLIA laboratory surveys",route("clia-regulatory"),"button secondary"),link("Research CAH surveys",route("cah-regulatory"),"button secondary")));
 const load=node("p","loading","Checking pinned directory editions…");app.append(load);
 const [packs,flags,fire,health,hospiceZip]=await Promise.all([Promise.all((p.source?[p.source]:keys).map(k=>directory(k,signal))),args.institutionalField?institutionalIndex(p.source,signal):null,args.fire!==null?fireGroups(signal):null,args.health!==null?healthGroups(signal):null,args.hospiceZip!==null?communityZipEvidence("hospice",signal):null]);
 if(epoch!==serial)return;const result=filteredRows(packs.flat(),args,flags,fire,health,hospiceZip);load.replaceWith(renderRows(result,"directory",p,{args,flags,fire,health,hospiceZip}));
 const conditions=[];if(args.institutionalField)conditions.push(fieldLabels[args.institutionalField]+" · "+args.institutionalValue.replaceAll("_"," ")+" · "+sourcePins[p.source][1]);if(args.fire!==null)conditions.push("Minimum historical fire rows "+args.fire+" · "+firePin.release);if(args.health!==null)conditions.push("Minimum historical health rows "+args.health+" · "+healthPin.release);if(hospiceZip)conditions.push("Minimum historical hospice ZIP count "+args.hospiceZip+" · "+hospiceZip.release+". Unmatched agencies excluded as unknown, not zero. Reported office state is not service geography; historical counts do not establish current service coverage.");if(conditions.length)app.append(node("p","notice",conditions.join(" | ")));
}
async function chains(signal){const [rows,pack]=await Promise.all([directory("nursing",signal),exact("nursing-chain-evidence.json",pins["nursing-chain-evidence.json"],signal)]);need(pack.format_version===1&&pack.source==="nursing"&&pack.release===sourcePins.nursing[1]&&pack.directory_sha256===sourcePins.nursing[3]&&pack.source_sha256===institution.nursing[0]&&pack.groups.length===612&&pack.members.length===rows.length,"Chain scope mismatch");const groups=new Map(pack.groups.map(([id,name,size])=>[id,{id,name,size,members:[]} ])),by=new Map(rows.map(r=>[r.state+":"+r.ccn,r])),membership=new Map();need(groups.size===612,"Duplicate group IDs");let assigned=0;for(const [ccn,state,id] of pack.members){const k=state+":"+ccn;need(by.has(k)&&!membership.has(k)&&(id===null||groups.has(id)),"Chain identity mismatch");membership.set(k,id);if(id!==null){groups.get(id).members.push(by.get(k));assigned++}}need(assigned===10227&&membership.size===rows.length&&Array.from(groups.values()).every(g=>g.size===g.members.length),"Chain count mismatch");return {groups,membership}}
// Preserve the existing generic member export; this separate export retains the legacy source-specific affiliation contract.
function exportChainMembers(group,rows){const ordered=rows.slice().sort((a,b)=>a.state.localeCompare(b.state)||a.name.localeCompare(b.name)||a.ccn.localeCompare(b.ccn));csv("facilitysignal-cms-chain-"+group.id+".csv",[["source","release","cms_chain_id","cms_group_label","ccn","provider_name","city","state","reported_certified_beds","capacity_evidence"],...ordered.map(r=>["CMS Care Compare nursing",r.release,group.id,group.name,r.ccn,r.name,r.city,r.state,cap(r),cap(r)===null?"not_reported":"reported_numeric"])]);}
// On-demand organization report: reuse the existing validated regulatory shards, not a second data pipeline.
async function loadOrganizationRegulatory(rows,signal,dateScope=null){
 need(rows.every(r=>r.source==="nursing"&&r.release===sourcePins.nursing[1])&&new Set(rows.map(key)).size===rows.length,"Invalid organization member scope");
 const buckets=new Map(),counts=new Map(),dates=new Map();
 for(const r of rows){const b=nursingRegulatoryBucket(r.ccn,r.state);if(!buckets.has(b))buckets.set(b,[]);buckets.get(b).push(r)}
 const work=[...buckets];let next=0;
 async function worker(){while(next<work.length){signal.throwIfAborted();const [bucket,members]=work[next++],{manifest}=await loadNursingRegulatory(members[0],signal),pin=manifest.shards[bucket];
  const pack=await exact("cms-nursing-regulatory/shards/"+bucket+".json",pin.sha256,signal);
  for(const r of members){need(Object.hasOwn(pack.records,r.ccn),"Organization member evidence unavailable");const record=pack.records[r.ccn];counts.set(key(r),Object.fromEntries(nursingRegulatoryOrder.map(s=>[s,record[s].length])));if(dateScope?.axis)dates.set(key(r),organizationDateCounts(record,dateScope))}
 }}
 await Promise.all(Array.from({length:Math.min(4,work.length)},()=>worker()));signal.throwIfAborted();
 need(counts.size===rows.length,"Incomplete organization regulatory scope");
 return rows.map(r=>({provider:r,counts:counts.get(key(r)),date:dates.get(key(r))}));
}
function organizationRegulatorySummary(records){
 return nursingRegulatoryOrder.map(s=>{let matched=0,total=0;for(const r of records){const count=r.counts[s];need(Number.isSafeInteger(count)&&count>=0,"Invalid regulatory observation count");if(count>0)matched++;total+=count}need(Number.isSafeInteger(total),"Invalid regulatory total");return {source:s,matched,missing:records.length-matched,total}});
}
function exportOrganizationRegulatory(group,state,records,summaryOnly){
 const scope=state||"All jurisdictions",edition=sourcePins.nursing[1],prefix=[group.id,group.name,scope,edition,group.size,records.length],common=["cms_chain_id","cms_group_label","reported_jurisdiction_scope","source_edition","national_member_records","scoped_member_records"],sourceFields=["regulatory_family","dataset_id","source_sha256","association"];
 const identity=s=>[s,...nursingRegulatorySources[s].slice(0,3)];
 if(summaryOnly){csv("facilitysignal-organization-regulatory-summary-"+group.id+".csv",[[...common,...sourceFields,"members_with_matching_rows","members_without_matching_rows","historical_source_observations"],...organizationRegulatorySummary(records).map(r=>[...prefix,...identity(r.source),r.matched,r.missing,r.total])]);return}
 const ordered=records.slice().sort((a,b)=>a.provider.state.localeCompare(b.provider.state)||a.provider.name.localeCompare(b.provider.name)||a.provider.ccn.localeCompare(b.provider.ccn));
 csv("facilitysignal-organization-regulatory-members-"+group.id+".csv",[[...common,"ccn","reported_state","provider_name",...sourceFields,"historical_source_observations","coverage_status"],...ordered.flatMap(r=>nursingRegulatoryOrder.map(s=>[...prefix,r.provider.ccn,r.provider.state,r.provider.name,...identity(s),r.counts[s],r.counts[s]>0?"matching_historical_rows":"no_matching_historical_rows"]))]);
}
// Aggregate exactly one admitted date axis using original provider/field provenance; no event/ownership inference.
function organizationDateScope(p){
 return nursingChronologyFilter({nc_axis:p.od_axis,nc_from:p.od_from,nc_to:p.od_to,nc_mode:p.od_mode,nc_page:p.od_page});
}
function organizationDateCounts(record,scope){
 const [family,field]=nursingChronologyAxes.find(a=>nursingDateAxisKey(a)===scope.axis);
 const fields=nursingRegulatorySources[family][4],i=fields.indexOf(field),rows=record[family];
 need(i>=0&&Array.isArray(rows),"Unqualified organization date axis");
 let matching=0,missing=0;
 for(const row of rows){
  need(Array.isArray(row)&&row.length===fields.length,"Unqualified organization date reference");
  const date=row[i];
  if(!fiscalDate(date)){missing++;if(scope.mode==="undated")matching++}
  else if(scope.mode!=="undated"&&(!scope.from||date>=scope.from)&&(!scope.to||date<=scope.to))matching++;
 }
 return {matching,missing,retained:rows.length};
}
function organizationDateExport(group,p,scope,rows){
 const a=nursingChronologyAxes.find(x=>nursingDateAxisKey(x)===scope.axis),[family,field]=a, [datasetId,pin,association]=nursingRegulatorySources[family];
 const headers=["cms_chain_id","cms_group_label","reported_jurisdiction_scope","directory_ccn","directory_state","provider_name","regulatory_family","date_reference_field","source_edition","dataset_id","source_sha256","pack_manifest_sha256","association","date_qualification","inclusive_from","inclusive_through","matching_date_references","missing_or_uninterpreted_references","retained_family_rows"];
 return [headers,...rows.map(({provider:r,date:d})=>[group.id,group.name,p.state||"All jurisdictions",r.ccn,r.state,r.name,family,field,"2026-10-28",datasetId,pin,nursingRegulatoryPin,association,scope.mode==="undated"?"missing_or_uninterpreted":"calendar_date",scope.from,scope.to,d.matching,d.missing,d.retained])];
}
function organizationDatesPanel(group,p,scope,rows){
 const sec=panel("Dated regulatory evidence across members",node("p","small","Compare exact CMS date references for this reported affiliation group. These are historical source references, not unique inspections, verified corrections or current compliance."));sec.id="organization-regulatory-dates";
 const here={...p,id:group.id,regulatory:"1",orgdates:"1"};
 const fields=[["","Choose a reported date type"],...nursingChronologyAxes.map(a=>[nursingDateAxisKey(a),a[2]])];
 const bounds=[field("Reported date from","od_from",scope?.from||""),field("Reported date through","od_to",scope?.to||"")];
 for(const el of bounds)el.querySelector("input").type="date";
 const form=add(node("form","filterbar"),field("Source date reference","od_axis",scope?.axis||"",fields),field("Date qualification","od_mode",scope?.mode||"",[["","Reported calendar dates"],["undated","Missing or uninterpreted dates"]]),bounds,node("button",null,"Apply member chronology filters"));
 const mode=form.elements.namedItem("od_mode"),sync=()=>{for(const el of bounds){if(mode.value==="undated")el.remove();else form.insertBefore(el,form.lastElementChild)}};
 sync();mode.addEventListener("change",sync);
 form.addEventListener("submit",e=>{e.preventDefault();set("organizations",{...here,od_from:"",od_to:"",...Object.fromEntries(new FormData(form)),od_page:""})});sec.append(form);
 if(!scope){sec.append(node("p","notice","Invalid member chronology filter. Choose a known date type and compatible date bounds."));return sec}
 if(!scope.axis){sec.append(node("p","notice","Choose one source date type to compare and export member coverage."));return sec}
 const a=nursingChronologyAxes.find(a=>nursingDateAxisKey(a)===scope.axis),[family]=a;
 const scores=rows.map(r=>r.date),matching=scores.filter(x=>x.matching>0).length,noref=scores.filter(x=>x.retained===0).length;
 const total=scores.reduce((s,x)=>s+x.matching,0),uninterpreted=scores.reduce((s,x)=>s+x.missing,0);
 const pages=Math.max(1,Math.ceil(rows.length/25)),page=Math.min(scope.page,pages);
 const linkTo=r=>link(r.name,route("facility",{source:"nursing",state:r.state,ccn:r.ccn,regulatory_focus:1,nursing_chronology:1,nc_axis:scope.axis,nc_from:scope.from,nc_to:scope.to,nc_mode:scope.mode,return:route("organizations",here)}));
 const grid=table(["Member dossier","Matching references","Missing or uninterpreted","Retained source rows"],rows.slice((page-1)*25,page*25).map(({provider:r,date:d})=>[linkTo(r),n(d.matching),n(d.missing),d.retained?n(d.retained):"No matching historical rows"]));grid.id="organization-regulatory-dated-members";grid.setAttribute("role","region");grid.setAttribute("aria-label","Member date-reference coverage");grid.tabIndex=0;
 const pg=add(node("div","pager"),node("span","page-count","Member chronology page "+page+" of "+pages));
 if(page>1)pg.append(link("Previous member chronology page",route("organizations",{...here,od_page:page-1}),"button secondary"));
 if(page<pages)pg.append(link("Next member chronology page",route("organizations",{...here,od_page:page+1}),"button secondary"));
 return add(sec,node("p","notice",n(total)+" matching date references across "+n(matching)+" of "+n(rows.length)+" members. "+n(uninterpreted)+" dates in this source type are missing or uninterpreted; "+n(noref)+" members have no retained rows in this source family."),node("p","small",a[2]+" · CMS edition 2026-10-28 · "+nursingRegulatoryLinks[nursingRegulatorySources[family][2]]+". No date or affiliation inferred."),button("Export member chronology coverage (CSV)",()=>csv("facilitysignal-organization-member-chronology-"+group.id+".csv",organizationDateExport(group,p,scope,rows)),"secondary"),grid,pg);
}
function organizationRegulatoryReturn(group,p,page,dateScope){
 return route("organizations",{id:group.id,state:p.state,regulatory:1,regpage:page,orgdates:dateScope?"1":"",
  od_axis:dateScope?.axis,od_from:dateScope?.from,od_to:dateScope?.to,od_mode:dateScope?.mode,od_page:dateScope?.page});
}
function organizationRegulatoryTarget(provider,source,back){
 return route("facility",{source:"nursing",state:provider.state,ccn:provider.ccn,
  regulatory_source:source,regulatory_focus:1,return:back});
}
function organizationRegulatorySourceLinkRows(group,p,records,limit,dateScope,baseUrl){
 const fields=["cms_chain_id","cms_group_label","reported_jurisdiction_scope","source_edition","directory_ccn","directory_state","provider_name",
  "regulatory_family","dataset_id","source_sha256","association","regulatory_manifest_sha256","historical_source_observations","record_family_url"];
 const rows=records.flatMap((r,i)=>{
  const back=organizationRegulatoryReturn(group,p,Math.floor(i/limit)+1,dateScope);
  return nursingRegulatoryOrder.filter(s=>r.counts[s]>0).map(s=>[group.id,group.name,p.state||"All jurisdictions",sourcePins.nursing[1],r.provider.ccn,r.provider.state,r.provider.name,
   s,...nursingRegulatorySources[s].slice(0,3),nursingRegulatoryPin,r.counts[s],new URL(organizationRegulatoryTarget(r.provider,s,back),baseUrl).href]);
 });
 return [fields,...rows];
}
async function appendOrganizationRegulatory(group,rows,p,signal,epoch){
 const sec=panel("Organization regulatory evidence",node("p","loading","Checking the pinned regulatory records for this member scope…"));sec.id="organization-regulatory-report";sec.dataset.ready="loading";app.append(sec);
 const heading=node("h2",null,"Organization regulatory evidence"),notice=node("p","small","Historical CMS source edition October 28, 2026. Reported group affiliations are not legal ownership. Counts are source observations, not unique inspections, outstanding violations or current compliance. No matching historical rows does not establish absence of inspections or deficiencies.");
 if(!rows.length){sec.replaceChildren(heading,notice,node("p","notice","No reported members in this jurisdiction; no regulatory report available."));sec.dataset.ready="empty";return}
 try{
  const dated=p.orgdates==="1",dateScope=dated?organizationDateScope(p):null;
  const records=await loadOrganizationRegulatory(rows,signal,dateScope);if(epoch!==serial||signal.aborted)return;
  const summary=organizationRegulatorySummary(records),limit=25,page=Math.max(1,Math.min(Math.ceil(records.length/limit),/^\d{1,5}$/.test(p.regpage||"")?Number(p.regpage):1)),subset=records.slice((page-1)*limit,page*limit);
  const scopeHeaders=["Regulatory evidence","Members with matching rows","Members without matching rows","Historical source observations","Source association"];
  const scopeRows=summary.map(r=>[nursingRegulatoryLabels[r.source],n(r.matched)+" of "+n(records.length),n(r.missing),n(r.total),nursingRegulatoryLinks[nursingRegulatorySources[r.source][2]]]);
  const scope=table(scopeHeaders,scopeRows);scope.id="organization-regulatory-summary";
  const compactScope=add(node("ul","organization-evidence-summary-mobile"),scopeRows.map(([title,...values])=>
   add(node("li"),node("h3",null,title),facts(scopeHeaders.slice(1).map((label,i)=>[label,values[i]])))));
  compactScope.id="organization-regulatory-summary-mobile";
  compactScope.setAttribute("role","list");
  compactScope.setAttribute("aria-label","Organization regulatory evidence summary");
  const reportReturn=organizationRegulatoryReturn(group,p,page,dateScope);
  const members=namedTable("organization-regulatory-members","Member regulatory evidence",
   ["Member provider",...nursingRegulatoryOrder.map(s=>nursingRegulatoryLabels[s])],subset.map(r=>[providerLink(r.provider),
    ...nursingRegulatoryOrder.map(s=>{
     const count=r.counts[s];if(count===0)return "No matching rows";
     const target=organizationRegulatoryTarget(r.provider,s,reportReturn);
     const a=link(n(count),target);a.setAttribute("aria-label",n(count)+" "+nursingRegulatoryLabels[s]+" source observations for "+r.provider.name);
     return a;
    })]));
  const pager=add(node("div","pager"),node("span","page-count","Regulatory members "+n((page-1)*limit+1)+"–"+n(Math.min(page*limit,records.length))+" of "+n(records.length)));
  if(page>1)pager.append(link("Previous regulatory members",route("organizations",{...p,regpage:page-1}),"button secondary"));if(page*limit<records.length)pager.append(link("Next regulatory members",route("organizations",{...p,regpage:page+1}),"button secondary"));
  const evidenceLinks=button("Export links to source records (CSV)",()=>csv("facilitysignal-organization-source-links-"+group.id+".csv",
   organizationRegulatorySourceLinkRows(group,p,records,limit,dateScope,location.origin+location.pathname)),"secondary");
  evidenceLinks.disabled=!summary.some(r=>r.total>0);
  sec.replaceChildren(heading,node("p","muted",n(records.length)+" of "+n(group.size)+" national reported members · "+(p.state||"All jurisdictions")),notice,add(controls(),button("Export regulatory summary (CSV)",()=>exportOrganizationRegulatory(group,p.state,records,true),"secondary"),button("Export member regulatory evidence (CSV)",()=>exportOrganizationRegulatory(group,p.state,records,false),"secondary"),evidenceLinks,link(dated?"Hide member chronology":"Compare reported dates across members",route("organizations",{...p,orgdates:dated?"":"1",od_axis:"",od_from:"",od_to:"",od_mode:"",od_page:""}),"button secondary")),scope,compactScope,...(dated?[organizationDatesPanel(group,p,dateScope,records)]:[]),node("h3",null,"Member evidence — open provider for source records"),node("p","small","The source-links CSV covers all members in this jurisdiction with retained records. Links open the full source family, not a date-filtered list; the CSV preserves the edition used for its counts."),members,pager);sec.dataset.ready="true";
  if(dated)document.getElementById("organization-regulatory-dates")?.scrollIntoView();
 }catch(e){if(epoch!==serial||signal.aborted)return;sec.replaceChildren(heading,notice,node("p","notice","Verified regulatory evidence unavailable for this scope. No partial counts or export are presented."));sec.dataset.ready="error"}
}
// Historical report evidence for the selected 2026 reported affiliation cohort.
function organizationHistoricalEvidence(rows,reports,period=""){
 need(rows.every(r=>r.source==="nursing"&&r.release===sourcePins.nursing[1])&&new Set(rows.map(key)).size===rows.length,"Invalid organization historical member scope");
 const all=rows.map(provider=>({provider,reports:reportRows(reports,provider)}));
 const periods=[...new Set(all.flatMap(x=>x.reports.map(r=>r.period_begin+"/"+r.period_end)))].sort().reverse();
 need(!period||periods.includes(period),"Requested fiscal period is unavailable in this member scope");
 const members=all.map(x=>({provider:x.provider,totalReports:x.reports.length,matched:x.reports.filter(r=>!period||r.period_begin+"/"+r.period_end===period)}));
 const items=members.flatMap(x=>x.matched.map(report=>({provider:x.provider,report})));
 if(period)need(new Set(items.map(x=>key(x.provider))).size===items.length,"Multiple reports for same member and fiscal period");
 const measures=period?historicalPins.nursing.fields.map(field=>{const known=items.filter(x=>x.report.measures[field]!==null),total=known.reduce((a,x)=>a+x.report.measures[field],0);need(Number.isSafeInteger(total),"Invalid historical measure total");return {field,reported:known.length,missing:items.length-known.length,total:known.length?total:null}}):[];
 return {period,periods,members,items,matchedMembers:members.filter(x=>x.matched.length).length,measures};
}
function organizationHistoricalExportRows(group,state,evidence,expense){
 const pin=historicalPins.nursing,headers=["cms_chain_id","cms_group_label","affiliation_edition","reported_jurisdiction_scope","national_member_records","scoped_member_records","report_form","public_projection_sha256","selected_fiscal_period","ccn","reported_state","provider_name","report_coverage","report_key","period_begin","period_end",...pin.fields.flatMap(f=>[f,f+"_evidence"]),...expenseExportHeaders(expense)];
 const prefix=[group.id,group.name,sourcePins.nursing[1],state||"All jurisdictions",group.size,evidence.members.length,"CMS-2540-10",pin.payload,evidence.period||"All individual reports"];
 return [headers,...evidence.members.flatMap(x=>{const r=x.provider,base=[...prefix,r.ccn,r.state,r.name];return x.matched.length?x.matched.map(report=>[...base,"matching_report",report.report_key,report.period_begin,report.period_end,...pin.fields.flatMap(f=>[report.measures[f],historicalStatus(report.measures[f])]),...expenseExport(expense,r,report)]):[[...base,x.totalReports?"no_report_in_selected_period":"no_matching_historical_report","","","",...pin.fields.flatMap(()=>["","not_applicable_no_report"]),...expenseExport(expense,r)]]})];
}
async function appendOrganizationHistorical(group,rows,p,signal,epoch){
 const heading="Organization historical capacity evidence",sec=panel(heading,node("p","loading","Checking the qualified FY2024 skilled nursing cost-report projection…"));sec.id="organization-historical-report";sec.dataset.ready="loading";app.append(sec);
 const note=node("p","small","FY2024 selected CMS-2540-10 reports linked by exact provider and reported state to the October 28, 2026 affiliation cohort. This does not establish historic membership, current certified capacity, occupancy, property ownership or financial totals. Missing reports and missing measures are not zero. Only identical fiscal dates are aggregated.");
 if(!rows.length){sec.replaceChildren(node("h2",null,heading),note,node("p","notice","No reported members in this jurisdiction."));sec.dataset.ready="empty";return}
 try{
  const reports=await historicalReports("nursing",signal);if(epoch!==serial||signal.aborted)return;
  const all=organizationHistoricalEvidence(rows,reports),period=p.orgperiod||"";
  const picker=field("Exact fiscal period","orgperiod",all.periods.includes(period)?period:"",[["","All periods — individual reports only"],...all.periods.map(x=>[x,x.replace("/"," to ")])]);
  picker.querySelector("select").addEventListener("change",e=>set("organizations",{id:group.id,state:p.state,historical:"1",orgperiod:e.target.value}));
  sec.replaceChildren(node("h2",null,heading),note,picker);
  if(period&&!all.periods.includes(period)){sec.append(node("p","notice","Requested fiscal period is unavailable for this scope. No substitute period or values shown."));sec.dataset.ready="unavailable";return}
  const evidence=period?organizationHistoricalEvidence(rows,reports,period):all,limit=25,page=Math.max(1,Math.min(Math.ceil(evidence.items.length/limit)||1,/^\d{1,5}$/.test(p.histpage||"")?Number(p.histpage):1)),subset=evidence.items.slice((page-1)*limit,page*limit);
  const coverage=facts([["Scoped reported members",n(rows.length)],["Members with matching reports",n(evidence.matchedMembers)+" of "+n(rows.length)],["Members without matching reports",n(rows.length-evidence.matchedMembers)],["Matching report records",n(evidence.items.length)]]);coverage.id="organization-historical-coverage";sec.append(coverage);
  if(period){const totals=table(["Reported measure","Numeric reports","Missing measure","Sum of numeric reports"],evidence.measures.map(m=>[historicalFieldLabels[m.field],n(m.reported),n(m.missing),m.total===null?"Unavailable":n(m.total)]));totals.id="organization-historical-totals";sec.append(totals,node("p","small","Sums cover only matching numeric reports for the exact selected period, not all scoped members or current beds."))}else sec.append(node("p","small","Select an exact fiscal period to calculate comparable reported totals. All-period results retain separate report records."));
  const expense=await publicExpense("nursing",signal,sec);if(epoch!==serial||signal.aborted)return;
  sec.append(add(controls(),button("Export historical member evidence (CSV)",()=>csv("facilitysignal-organization-historical-"+group.id+".csv",organizationHistoricalExportRows(group,p.state,evidence,expense)),"secondary")));
  if(subset.length){const results=table(["Member provider","Report key","Fiscal period",...historicalPins.nursing.fields.map(f=>historicalFieldLabels[f]),...expenseHeading(expense)],subset.map(({provider:r,report:x})=>[providerLink(r),reportLink(r,x),x.period_begin+" to "+x.period_end,...historicalPins.nursing.fields.map(f=>historicalValue(x.measures[f])),...expenseCells(expense,r,x)]));results.id="organization-historical-reports";sec.append(results)}else sec.append(node("p","notice","No matching historical reports for these members."));
  const pager=add(node("div","pager"),node("span","page-count","Historical reports page "+page+" of "+Math.max(1,Math.ceil(evidence.items.length/limit))));if(page>1)pager.append(link("Previous historical reports",route("organizations",{...p,histpage:page-1}),"button secondary"));if(page*limit<evidence.items.length)pager.append(link("Next historical reports",route("organizations",{...p,histpage:page+1}),"button secondary"));sec.append(pager);sec.dataset.ready="true";
 }catch(e){if(epoch!==serial||signal.aborted)return;sec.replaceChildren(node("h2",null,heading),note,node("p","notice","Verified historical evidence unavailable or ambiguous. No substitute values or partial export shown."));sec.dataset.ready="error"}
}
const orgNoticeStates=Object.freeze({verified:"Verified retained notice",no_match:"No matching notice in this edition",unverified:"Registry association could not be verified"});
function orgNoticeRequest(p,query){
 if(p.org_notices!=="1"||query.getAll("org_notices").length!==1||query.getAll("id").length!==1||query.getAll("state").length>1||query.getAll("onpage").length>1)return false;
 return p.onpage===undefined||/^[1-9]\d{0,4}$/.test(p.onpage);
}
function orgNoticeCandidates(rows,noticeRows){
 need(rows.every(r=>r.source==="nursing"&&r.release===sourcePins.nursing[1]&&baseline.manifest.jurisdictions.includes(r.state)&&/^[A-Z0-9]{6}$/.test(r.ccn))&&new Set(rows.map(key)).size===rows.length,"Invalid organization member scope");
 const match=new Map(rows.map(r=>[key(r),[]]));
 for(const x of noticeRows){
  if(x[6]!=="registry_and_directory_candidate"||x[8]?.[0]!=="nursing")continue;
  const list=match.get(x[8].join(":"));if(list)list.push(x);
 }
 return rows.map(record=>({record,candidates:match.get(key(record)),state:"no_match",rows:[]}));
}
async function loadOrganizationNotices(rows,signal,read=publicNoticeIndex,lookup=loadCertification){
 signal.throwIfAborted();
 const pack=await read(signal),members=orgNoticeCandidates(rows,pack.rows),pending=members.filter(x=>x.candidates.length);
 let cursor=0;
 async function worker(){
  while(cursor<pending.length){
   signal.throwIfAborted();
   const e=pending[cursor++];e.state="unverified";
   try{
    const {item}=await lookup(certificationScopes.nursing[0],e.record.ccn,signal);
    signal.throwIfAborted();if(!verifiedSavedNoticeRows(e.record,e.candidates,item))continue;
    e.state="verified";e.rows=e.candidates.slice().sort((a,b)=>b[1].localeCompare(a[1])||a[0]-b[0]);
   }catch(e){signal.throwIfAborted()}
  }
 }
 await Promise.all(Array.from({length:Math.min(4,pending.length)},()=>worker()));
 signal.throwIfAborted();return {edition:pack.m.source.source_sha256,summary:pack.m.summary,members};
}
function orgNoticeExport(group,state,report){
 const columns=["cms_group_id","cms_reported_group_label","scope_reported_state","affiliation_directory_release","provider_ccn","provider_reported_state","provider_reported_name","notice_source_id","notice_source_sha256","member_evidence_status","retained_notice_count","notice_source_ordinal","reported_notice_date","reported_notice_action","registry_source_ordinal","exact_notice_path"];
 const rows=report.members.flatMap(m=>{
  const vals=[group.id,group.name,state,m.record.release,m.record.ccn,m.record.state,m.record.name,"FS-181",report.edition,m.state,m.state==="unverified"?"":m.rows.length];
  return m.rows.length?m.rows.map(x=>[...vals,x[0],x[1],x[4],x[7][1],noticeEditionPath(x,report.edition)]):[[...vals,"","","","",""]];
 });
 return [columns,...rows];
}
async function appendOrganizationNotices(group,rows,p,signal,epoch){
 const title="Historical CMS legal notices for reported members";
 const sec=panel(title,node("p","loading","Checking the historical notice edition and registry associations…"));sec.id="organization-legal-notices";app.append(sec);
 const disclaimer=node("p","small","CMS group affiliation comes from a separate retained directory edition and does not prove ownership or membership on a historical notice date. Notice, effective termination and rescission are distinct. This is not current status or a complete notice history.");
 const request=new URLSearchParams(location.hash.split("?").slice(1).join("?"));
 if(!orgNoticeRequest(p,request)){sec.replaceChildren(node("h2",null,title),disclaimer,node("p","notice","The requested exact group scope is invalid. No notice records were substituted."));sec.dataset.ready="unresolved";return}
 if(!rows.length){sec.replaceChildren(node("h2",null,title),disclaimer,node("p","notice","No reported members in this jurisdiction."));sec.dataset.ready="empty";return}
 try{
  const report=await loadOrganizationNotices(rows,signal);
  if(epoch!==serial||signal.aborted)return;
  const verified=report.members.filter(m=>m.state==="verified"),unverified=report.members.filter(m=>m.state==="unverified");
  const total=verified.reduce((sum,m)=>sum+m.rows.length,0);
  const ordered=report.members.slice().sort((a,b)=>Number(b.state==="verified")-Number(a.state==="verified")||Number(b.state==="unverified")-Number(a.state==="unverified")||a.record.state.localeCompare(b.record.state)||a.record.name.localeCompare(b.record.name)||a.record.ccn.localeCompare(b.record.ccn));
  const size=25,last=Math.ceil(ordered.length/size),page=Math.min(last,Number(p.onpage||1));
  const part=ordered.slice((page-1)*size,page*size),pg=add(node("div","pager"),node("span","page-count","Member page "+n(page)+" of "+n(last)));
  if(page>1)pg.append(link("Previous notice members",route("organizations",{...p,onpage:page-1}),"button secondary"));
  if(page<last)pg.append(link("Next notice members",route("organizations",{...p,onpage:page+1}),"button secondary"));
  const detail=part.map(m=>[providerLink(m.record),m.record.state,m.record.ccn,orgNoticeStates[m.state]]);
  const compact=add(node("ul","organization-notice-mobile"),part.map(m=>add(node("li","organization-notice-member"),providerLink(m.record),node("p","organization-notice-member-status",orgNoticeStates[m.state]),facts([["Reported state",m.record.state],["Reported CCN",m.record.ccn]]))));
  compact.id="organization-notice-mobile";compact.setAttribute("aria-label","Reported members and retained notice results");
  const exactLinks=node("ul","compact-list");exactLinks.id="organization-notice-source-links";
  for(const m of ordered.filter(m=>m.state==="verified")){
   for(const x of m.rows)exactLinks.append(add(node("li"),node("span",null,m.record.name+" · "),link(x[1]+" · "+x[4]+" · row "+x[0],noticeEditionPath(x,report.edition))));
  }
  const exactPanel=total?add(node("div"),node("h3",null,"Exact notice source links"),exactLinks):null;
  sec.replaceChildren(node("h2",null,title),disclaimer,facts([["Scoped member records",n(rows.length)],["Members with verified matching rows",n(verified.length)],["Verified retained notice rows",n(total)],["Members without a match in this edition",n(rows.length-verified.length-unverified.length)],["Association unresolved",n(unverified.length)],["Dates covered by the notice edition",report.summary.notice_date_min+" to "+report.summary.notice_date_max],["Affiliation edition",sourcePins.nursing[1]],["Notice source edition","FS-181 · "+report.edition.slice(0,12)]]),...(exactPanel?[exactPanel]:[]),button("Export member legal notices (CSV)",()=>csv("facilitysignal-organization-legal-notices-"+group.id+".csv",orgNoticeExport(group,p.state||"",report)),"secondary"),namedTable("organization-notice-members","Reported members and source-linked notice evidence",["Member provider","State","CCN","Retained edition result"],detail),compact,pg);
  sec.dataset.ready="true";
 }catch(e){if(epoch!==serial||signal.aborted)return;sec.replaceChildren(node("h2",null,title),disclaimer,node("p","notice","The retained notice source is unavailable for this scope. No counts or export were produced."));sec.dataset.ready="error"}
}
async function organizations(p,signal,epoch){if(Object.hasOwn(p,"org_notices"))need(p.id&&orgNoticeRequest(p,new URLSearchParams(location.hash.split("?").slice(1).join("?"))),"Invalid organization notice scope");need(!p.state||baseline.manifest.jurisdictions.includes(p.state),"Invalid jurisdiction");app.append(pagehead("Organizations / reported affiliations","Research healthcare groups","CMS nursing-chain membership is a reported publisher relationship, not proof of legal or property ownership."));const load=node("p","loading","Checking chain membership edition…");app.append(load);const c=await chains(signal);if(epoch!==serial)return;load.remove();
 if(p.id){const g=c.groups.get(p.id);need(g,"Group not in pinned release");const rows=g.members.filter(r=>!p.state||r.state===p.state).sort((a,b)=>a.name.localeCompare(b.name));const form=add(node("form","toolbar"),field("Reported jurisdiction","state",p.state||"",stateOpts()),node("button",null,"Filter"));form.addEventListener("submit",e=>{e.preventDefault();set("organizations",{id:g.id,state:new FormData(form).get("state"),regulatory:p.regulatory==="1"?"1":"",historical:p.historical==="1"?"1":"",org_notices:p.org_notices==="1"?"1":"",orgdates:p.orgdates,od_axis:p.od_axis,od_from:p.od_from,od_to:p.od_to,od_mode:p.od_mode})});const status=node("p","small","All matching members, across pages; maximum 100 total saved records.");const save=button("Save matching members",()=>{try{status.textContent=n(saveRows(rows))+" new records saved."}catch(e){status.textContent=e.message}});app.append(panel(g.name,node("p","muted","CMS group "+g.id+" · "+n(g.size)+" national member records · "+sourcePins.nursing[1]),form,add(controls(),save,button("Export matching members",()=>exportRows(rows),"secondary"),rows.length?button("Export affiliation evidence (CSV)",()=>exportChainMembers(g,rows),"secondary"):null,link(p.regulatory==="1"?"Hide regulatory report":"Investigate regulatory evidence",route("organizations",{...p,id:g.id,regulatory:p.regulatory==="1"?"":"1"}),"button secondary"),link(p.historical==="1"?"Hide historical capacity":"Investigate historical capacity",route("organizations",{...p,id:g.id,historical:p.historical==="1"?"":"1"}),"button secondary"),link(p.org_notices==="1"?"Hide member legal notices":"Review member legal notices",route("organizations",{...p,id:g.id,state:p.state,org_notices:p.org_notices==="1"?"":"1",onpage:""}),"button secondary"),link("All groups",route("organizations"),"button secondary")),status));if(p.regulatory==="1")await appendOrganizationRegulatory(g,rows,p,signal,epoch);if(epoch!==serial||signal.aborted)return;if(p.historical==="1")await appendOrganizationHistorical(g,rows,p,signal,epoch);if(epoch!==serial||signal.aborted)return;if(Object.hasOwn(p,"org_notices"))await appendOrganizationNotices(g,rows,p,signal,epoch);if(epoch!==serial||signal.aborted)return;app.append(renderRows(rows,"organizations",p));return}
 const form=add(node("form","filterbar"),field("Group name or ID","q",p.q||""),field("Jurisdiction","state",p.state||"",stateOpts()),node("button",null,"Find groups"));form.addEventListener("submit",e=>{e.preventDefault();set("organizations",Object.fromEntries(new FormData(form)))});const q=String(p.q||"").toLowerCase();let groups=Array.from(c.groups.values()).filter(g=>!q||g.name.toLowerCase().includes(q)||g.id===q).map(g=>({g,count:p.state?g.members.filter(r=>r.state===p.state).length:g.size})).filter(x=>x.count).sort((a,b)=>b.count-a.count);const page=Math.max(1,Math.min(Math.ceil(groups.length/25)||1,Number(p.page)||1)),show=groups.slice((page-1)*25,page*25);const content=panel(n(groups.length)+" matching groups",form,show.length?table(["Reported CMS group","Matching members","National members","Jurisdictions"],show.map(({g,count})=>[link(g.name,route("organizations",{id:g.id,state:p.state})),n(count),n(g.size),n(new Set(g.members.map(r=>r.state)).size)])):node("p","notice","No matching groups."));const pager=add(node("div","pager"),node("span","page-count","Page "+page));if(page>1)pager.append(link("Previous",route("organizations",{...p,page:page-1}),"button secondary"));if(page*25<groups.length)pager.append(link("Next",route("organizations",{...p,page:page+1}),"button secondary"));content.append(pager);app.append(content)}
async function institutionalIndex(source,signal){
 const cfg=institution[source];need(cfg,"Institutional evidence not applicable");
 const pack=await exact("institutional-evidence.json",pins["institutional-evidence.json"],signal),part=pack.sources[source],p=sourcePins[source];
 need(pack.format_version===1&&part.release===p[1]&&part.source_sha256===cfg[0]&&part.directory_sha256===p[3]&&part.fields.join("|")===cfg[1].join("|")&&part.records.length===p[2],"Institutional scope mismatch");
 const rows=await directory(source,signal),expected=new Set(rows.map(evidenceKey)),by=new Map(),yes=cfg[1].map(()=>0);
 for(const row of part.records){const id=row[1]+":"+row[0];need(expected.has(id)&&!by.has(id)&&row.length===cfg[1].length+2,"Institutional key mismatch");const values=row.slice(2);need(values.every(v=>["reported_yes","reported_no"].includes(v)),"Unqualified institutional value");values.forEach((v,i)=>{if(v==="reported_yes")yes[i]++});by.set(id,Object.fromEntries(cfg[1].map((f,i)=>[f,values[i]])))}
 need(by.size===expected.size&&yes.join("|")===cfg[2].join("|"),"Institutional count mismatch");return by
}
async function institutional(r,signal){const by=await institutionalIndex(r.source,signal),found=by.get(evidenceKey(r));need(found,"Exact institutional record missing");return institution[r.source][1].map(f=>[fieldLabels[f],found[f].replaceAll("_"," ")])}

const communityZipPins={
 "home-health":{file:"home-health-service-zip-counts.json",hash:"e69a8ed6b73825728a958a2d877f670aca62b4495faf0922d79649fa0bdf47db",catalog:"m5eg-upu5",modified:"2026-09-21",source:"2cffedfa197d19df8f01c66fba5dcd3bd602d1fdd3ba1b5410a3e4c0dd5acf6f",rows:581387,matched:12409,observations:581387,unmatched:0,directoryKey:"public_home_health_directory_sha256",fixture:"027002",fixtureCount:1},
 hospice:{file:"hospice-service-zip-counts.json",hash:"f3edf9398732d0a1b983fe51663c13a50f7e0d3e31b2ab491d63e6b747531e1d",catalog:"95rg-2usp",modified:"2026-11-05",source:"0e53dd46581968b23d11bd2e2a04ea8a62c33d5cd4396b0424ddc3aff0c54598",rows:278274,matched:5790,observations:258138,unmatched:680,directoryKey:"public_hospice_directory_sha256",fixture:"001500",fixtureCount:96}
};
const hhaServices={hash:"88dd0b1a9db445c8c5b33ad09225ed86a9a9c516ad6be3c259f035a3e06263e1",source:"7adf3e17961949bbd64ef243545aa387224d9837e8c5601476f5b11946e76d22",fields:["Nursing Care","Physical Therapy","Occupational Therapy","Speech Pathology","Medical Social","Home Health Aide"],counts:[[10208,34,2167],[9768,469,2172],[9347,887,2175],[8620,1590,2199],[7960,2243,2206],[9008,1230,2171]]};
const hhaServiceLabels={yes:"Reported yes",no:"Reported no",dash_marker:"Unknown (source dash)"};
const exactObjectKeys=(v,ks)=>v&&typeof v==="object"&&!Array.isArray(v)&&Object.keys(v).sort().join("|")===ks.slice().sort().join("|");
async function communityZipEvidence(source,signal){
 const p=communityZipPins[source],d=sourcePins[source];need(p&&d,"Unsupported service ZIP source");
 const [rows,pack]=await Promise.all([directory(source,signal),exact(p.file,p.hash,signal)]);
 const ids=new Set(rows.map(r=>r.ccn));need(ids.size===d[2],"Service ZIP directory identity collision");
 need(exactObjectKeys(pack,["format_version","dataset","publisher_release","publisher_modified","source_sha256",p.directoryKey,"source_rows","qualified_provider_count","qualified_distinct_provider_zip_rows","unmatched_directory_count","records"])&&pack.format_version===1&&pack.dataset===p.catalog&&pack.publisher_release===d[1]&&pack.publisher_modified===p.modified&&pack.source_sha256===p.source&&pack[p.directoryKey]===d[3]&&pack.source_rows===p.rows&&pack.qualified_provider_count===p.matched&&pack.qualified_distinct_provider_zip_rows===p.observations&&pack.unmatched_directory_count===p.unmatched&&p.matched+p.unmatched===d[2]&&pack.records&&typeof pack.records==="object"&&!Array.isArray(pack.records),"Service ZIP source lineage mismatch");
 const entries=Object.entries(pack.records);need(entries.length===p.matched&&pack.records[p.fixture]===p.fixtureCount,"Service ZIP cohort mismatch");
 let sum=0;for(const [id,count] of entries){need(ids.has(id)&&Number.isSafeInteger(count)&&count>=1&&count<=p.observations,"Invalid historical ZIP count");sum+=count}need(sum===p.observations,"Service ZIP count mismatch");return {rows,counts:new Map(entries),release:d[1]}
}
async function hhaServiceEvidence(signal){
 const d=sourcePins["home-health"],p=hhaServices,[rows,pack]=await Promise.all([directory("home-health",signal),exact("hha-service-evidence.json",p.hash,signal)]);
 need(exactObjectKeys(pack,["format_version","scope","source","release","source_sha256","public_directory_sha256","fields","records"])&&pack.format_version===1&&pack.scope==="existing public home-health provider source records only"&&pack.source==="care-compare-home-health"&&pack.release===d[1]&&pack.source_sha256===p.source&&pack.public_directory_sha256===d[3]&&Array.isArray(pack.fields)&&pack.fields.join("|")===p.fields.join("|")&&pack.records&&typeof pack.records==="object"&&!Array.isArray(pack.records)&&Object.keys(pack.records).length===d[2],"Home health service edition mismatch");
 const expected=new Set(rows.map(evidenceKey)),by=new Map(),counts=p.fields.map(()=>[0,0,0]);
 for(const [id,obs] of Object.entries(pack.records)){need(expected.has(id)&&!by.has(id)&&exactObjectKeys(obs,p.fields),"Home health service identity mismatch");for(let i=0;i<p.fields.length;i++){const v=obs[p.fields[i]],index=["yes","no","dash_marker"].indexOf(v);need(index>=0,"Unknown home health evidence state");counts[i][index]++}by.set(id,obs)}
 need(by.size===expected.size&&JSON.stringify(counts)===JSON.stringify(p.counts),"Home health service count mismatch");return by
}
async function appendCommunityServiceEvidence(grid,r,signal,epoch){
 if(!communityZipPins[r.source])return;
 if(r.source==="home-health"){
  const sec=panel("Reported home health services",node("p","loading","Checking source-reported service flags…"));grid.append(sec);
  try{const by=await hhaServiceEvidence(signal);if(epoch!==serial)return;const flags=by.get(evidenceKey(r));need(flags,"Exact service record missing");sec.replaceChildren(node("h2",null,"Reported home health services"),facts(hhaServices.fields.map(f=>[f,hhaServiceLabels[flags[f]]])),node("p","small","CMS source edition "+r.release+". A source flag does not establish current availability."),provenance("CMS source catalog",official(r.source)),link("Search home health services",route("community-services",{source:r.source,state:r.state})))}catch(e){if(epoch!==serial)return;sec.replaceChildren(node("h2",null,"Reported home health services"),node("p","notice","Qualified service flags unavailable; no yes/no value inferred."))}
 }
 const sec=panel("Historical service ZIP coverage",node("p","loading","Checking qualified coverage counts…"));grid.append(sec);
 try{const e=await communityZipEvidence(r.source,signal);if(epoch!==serial)return;const known=e.counts.has(r.ccn);sec.replaceChildren(node("h2",null,"Historical service ZIP coverage"),facts([["Distinct ZIPs in CMS service records",known?n(e.counts.get(r.ccn)):"No matched coverage — unknown"],["Source edition",e.release]]),node("p","small","Historical source records only. Agency office state does not locate service ZIPs. Counts do not establish current availability, patient totals or service boundaries."),provenance("CMS service ZIP source","https://data.cms.gov/provider-data/dataset/"+communityZipPins[r.source].catalog),link("Investigate service coverage",route("community-services",{source:r.source,state:r.state})))}catch(e){if(epoch!==serial)return;sec.replaceChildren(node("h2",null,"Historical service ZIP coverage"),node("p","notice","Qualified coverage evidence unavailable; no ZIP count inferred."))}
}
async function communityResearch(p,signal,epoch){
 const source=p.source||"home-health",service=p.service||"",value=p.value||"",zip=p.zip||"all",min=p.min_zip||"",state=p.state||"",q=String(p.q||"").trim();
 need(Object.hasOwn(communityZipPins,source),"Unsupported community service category");need(!state||baseline.manifest.jurisdictions.includes(state),"Invalid jurisdiction");need(q.length<=100&&["all","known","missing"].includes(zip),"Invalid service research filter");
 need(!service&&!value||source==="home-health"&&hhaServices.fields.includes(service)&&Object.hasOwn(hhaServiceLabels,value),"Choose an applicable service and source-reported value");
 need(!min||(/^[1-9]\d{0,5}$/.test(min)&&Number(min)<=communityZipPins[source].observations&&zip!=="missing"),"Minimum ZIP count must be a positive whole number and cannot be combined with missing coverage");
 app.append(pagehead("Discover / qualified community services","Research home health and hospice","Search historical CMS service flags and reported service ZIP counts while retaining exact source identity, release and missingness."));
 const category=field("Provider category","source",source,[["home-health","Home health agencies"],["hospice","Hospice providers"]]),serviceField=field("Home health service","service",service,[["","Any service"],...hhaServices.fields.map(f=>[f,f])]),valueField=field("Source-reported value","value",value,[["","Choose value"],...Object.entries(hhaServiceLabels)]),zipField=field("ZIP coverage","zip",zip,[["all","All coverage states"],["known","Matched ZIP count"],["missing","No matched ZIP count"]]),minField=field("Minimum historical ZIP count","min_zip",min);
 const minInput=minField.querySelector("input");minInput.type="number";minInput.min="1";minInput.max=String(communityZipPins[source].observations);minInput.step="1";
 const categoryInput=category.querySelector("select"),serviceInput=serviceField.querySelector("select"),valueInput=valueField.querySelector("select");
 const update=()=>{serviceInput.disabled=categoryInput.value!=="home-health";if(serviceInput.disabled)serviceInput.value="";valueInput.disabled=serviceInput.disabled||!serviceInput.value;if(valueInput.disabled)valueInput.value="";minInput.max=String(communityZipPins[categoryInput.value].observations)};
 categoryInput.addEventListener("change",update);serviceInput.addEventListener("change",update);update();
 const form=add(node("form","search-form"),add(node("div","filterbar"),field("Provider name","q",q),category,field("Reported office jurisdiction","state",state,stateOpts()),node("button",null,"Search")),add(node("div","advanced-grid"),serviceField,valueField,zipField,minField),node("p","small","ZIP counts describe historical provider-to-ZIP observations. Missing coverage is not zero, and office state is not service geography."),link("Reset service filters",route("community-services",{source})));
 form.addEventListener("submit",e=>{e.preventDefault();set("community-services",Object.fromEntries(new FormData(form)))});app.append(panel("Service research filters",form));
 const status=node("p","loading","Checking exact source editions…");app.append(status);
 const [z,flags]=await Promise.all([communityZipEvidence(source,signal),source==="home-health"?hhaServiceEvidence(signal):null]);if(epoch!==serial)return;
 const rows=z.rows.filter(r=>(!state||r.state===state)&&(!q||r.name.toLowerCase().includes(q.toLowerCase()))&&(!service||flags.get(evidenceKey(r))?.[service]===value)&&(zip==="all"||z.counts.has(r.ccn)===(zip==="known"))&&(!min||(z.counts.has(r.ccn)&&z.counts.get(r.ccn)>=Number(min)))).sort((a,b)=>a.name.localeCompare(b.name)||key(a).localeCompare(key(b)));
 status.remove();const matched=rows.filter(r=>z.counts.has(r.ccn)),total=matched.reduce((s,r)=>s+z.counts.get(r.ccn),0);
 app.append(panel("Matched evidence",facts([["Matching source records",n(rows.length)],["Records with matched ZIP counts",n(matched.length)],["Records without matched ZIP counts",n(rows.length-matched.length)],["Historical provider–ZIP observations",matched.length?n(total):"Unavailable"]]),node("p","small","ZIP observations can overlap across providers; do not interpret their sum as distinct geographic ZIPs or people.")));
 const limit=25,page=Math.max(1,Math.min(Math.ceil(rows.length/limit)||1,/^\d{1,5}$/.test(p.page||"")?Number(p.page):1)),subset=rows.slice((page-1)*limit,page*limit),selected=new Set(),selection=node("p","small","Select exact provider source records on this page.");
 const save=button("Save selected",()=>{try{selection.textContent=n(saveRows(subset.filter(r=>selected.has(key(r)))))+" new records saved."}catch(e){selection.textContent=e.message}});save.disabled=true;
 const head=["Select","Provider","Reported office","Matched historical ZIP count",...(service?[service]:[]),"Source edition"];
 const data=subset.map(r=>{const check=node("input");check.type="checkbox";check.setAttribute("aria-label","Select "+r.name+" "+r.ccn);check.addEventListener("change",()=>{if(check.checked)selected.add(key(r));else selected.delete(key(r));save.disabled=!selected.size;selection.textContent=n(selected.size)+" selected"});return [check,providerLink(r),[r.city,r.state].filter(Boolean).join(", "),z.counts.has(r.ccn)?n(z.counts.get(r.ccn)):"Unknown",...(service?[hhaServiceLabels[flags.get(evidenceKey(r))[service]]]:[]),r.release]});
 const exportBtn=button("Export matching evidence",()=>csv("facilitysignal-community-services.csv",[["Source","CCN","State","Provider","Source release","Matched historical ZIP count","ZIP evidence",...(source==="home-health"?hhaServices.fields:[])],...rows.map(r=>[source,r.ccn,r.state,r.name,r.release,z.counts.get(r.ccn)??"",z.counts.has(r.ccn)?"Matched historical coverage":"No matched coverage",...(flags?hhaServices.fields.map(f=>hhaServiceLabels[flags.get(evidenceKey(r))[f]]):[])])]),"secondary");exportBtn.disabled=!rows.length;
 const result=panel(n(rows.length)+" matching source records",add(controls(),save,exportBtn,link("Open portfolio",route("portfolio"),"button secondary")),selection,rows.length?table(head,data):node("p","notice","No records match these filters."));
 if(rows.length){const pager=add(node("div","pager"),node("span","page-count","Showing "+n((page-1)*limit+1)+"–"+n(Math.min(rows.length,page*limit))+" of "+n(rows.length)));if(page>1)pager.append(link("Previous",route("community-services",{...p,page:page-1}),"button secondary"));if(page*limit<rows.length)pager.append(link("Next",route("community-services",{...p,page:page+1}),"button secondary"));result.append(pager)}
 result.append(provenance("Official CMS service ZIP source","https://data.cms.gov/provider-data/dataset/"+communityZipPins[source].catalog));app.append(result)
}

// iQIES service observations are independent of Care Compare flags and directory capacity.
const dialysisPin={period:"2026-07-01/2026-09-30",payload:"9617a05946fc165416c1c69c937eaeb4d82f29871bd7f04a88413664c80cb738",source:"50b3fd74d88e08d2eaaf60e11a9230175acae0045b9fe9f803b91be8b8359dd2",dictionary:"bd68d76dc72ee5c3b3249c459644ff2ed90c8e8cf6e182b76742ec53164c0594",qualified:2194,pd:"b6fc6afc26efd139e8b4948913130ca161c20f42d5aaa20db8b9f2bc13f5f8b6",api:"8b2c0a70-7e47-4b0f-a592-e51eb315cead"};
const dialysisServiceFields={dlys_stn_cnt:"Approved in-center dialysis stations",hmdlys_srvc_sw:"In-center hemodialysis",prtnl_dlys_srvc_sw:"In-center peritoneal dialysis",home_trng_sprt_only_srvc_sw:"Onsite home training",sp_home_trng_sprt_pd_sw:"Continued home peritoneal dialysis"};
const dialysisLabels={reported_yes:"Reported yes",reported_no:"Reported no",reported_count:"Numeric count reported",not_available:"Not available",not_applicable_conflict:"Applicability conflict",blank:"Blank",unrecognized:"Unrecognized",unlinked:"No corroborated evidence",unavailable:"Source unavailable"};
const dialysisFieldKeys=Object.keys(dialysisServiceFields),dialysisBaseFields=dialysisFieldKeys.slice(0,4),pdField=dialysisFieldKeys[4];
const dialysisExpected={dlys_stn_cnt:{reported_count:2178,not_available:16},hmdlys_srvc_sw:{reported_yes:2043,reported_no:135,not_available:16},prtnl_dlys_srvc_sw:{reported_yes:126,reported_no:2052,not_available:16},home_trng_sprt_only_srvc_sw:{reported_yes:802,reported_no:1376,not_available:16}};
function countsEqual(a,b){return exactObjectKeys(a,Object.keys(b))&&Object.keys(b).every(k=>a[k]===b[k])}
async function dialysisServices(signal){
 const pin=dialysisPin,d=sourcePins.dialysis,[rows,pack]=await Promise.all([directory("dialysis",signal),exact("dialysis-service-evidence.json",pin.payload,signal)]);
 const ids=new Set(rows.map(r=>r.ccn));need(ids.size===d[2],"Dialysis directory identifier collision");
 need(exactObjectKeys(pack,["dictionary_sha256","fields","format_version","period","public_dialysis_sha256","records","registry","scope","source_sha256"])&&pack.format_version===1&&pack.registry==="iqies"&&pack.period===pin.period&&pack.scope==="corroborated existing public dialysis provider records only"&&pack.source_sha256===pin.source&&pack.dictionary_sha256===pin.dictionary&&pack.public_dialysis_sha256===d[3]&&exactObjectKeys(pack.fields,dialysisBaseFields)&&pack.records&&typeof pack.records==="object"&&!Array.isArray(pack.records)&&Object.keys(pack.records).length===pin.qualified,"Dialysis source lineage mismatch");
 const by=new Map(),counts=Object.fromEntries(dialysisBaseFields.map(k=>[k,{}]));for(const [id,obs] of Object.entries(pack.records)){
  need(ids.has(id)&&exactObjectKeys(obs,dialysisBaseFields),"Dialysis evidence identity mismatch");
  for(const [field,v] of Object.entries(obs)){const count=field==="dlys_stn_cnt";need(exactObjectKeys(v,count?["state","count"]:["state"])&&Object.hasOwn(dialysisLabels,v.state)&&!["unlinked","unavailable"].includes(v.state),"Invalid dialysis observation");
   need(count?["reported_count","not_available","not_applicable_conflict","blank","unrecognized"].includes(v.state)&&(v.state==="reported_count"?Number.isSafeInteger(v.count)&&v.count>=0:v.count===null):v.state!=="reported_count","Invalid dialysis count or flag");counts[field][v.state]=(counts[field][v.state]||0)+1}
  by.set(id,obs)
 }
 need(dialysisBaseFields.every(k=>countsEqual(counts[k],dialysisExpected[k])),"Dialysis observation counts mismatch");
 let pd=null;try{
  const x=await exact("dialysis-home-pd-evidence.json",pin.pd,signal),tally={reported_yes:0,reported_no:0,not_available:0};
  need(exactObjectKeys(x,["format_version","api_version","registry","period","field","source_sha256","dictionary_sha256","public_dialysis_sha256","approved_evidence_sha256","records"])&&x.format_version===1&&x.api_version===pin.api&&x.registry==="iqies"&&x.period===pin.period&&x.field===pdField&&x.source_sha256===pin.source&&x.dictionary_sha256===pin.dictionary&&x.public_dialysis_sha256===d[3]&&x.approved_evidence_sha256===pin.payload&&x.records&&typeof x.records==="object"&&!Array.isArray(x.records)&&Object.keys(x.records).length===pin.qualified,"Home PD lineage mismatch");
  for(const [id,v] of Object.entries(x.records)){need(by.has(id)&&Object.hasOwn(tally,v),"Invalid home PD observation");tally[v]++}
  need(countsEqual(tally,{reported_yes:981,reported_no:1197,not_available:16}),"Home PD count mismatch");pd=new Map(Object.entries(x.records));
 }catch(e){if(signal.aborted)throw e}
 return {rows,by,pd}
}
function dialysisValue(data,r,field){
 if(field===pdField&&!data.pd)return {state:"unavailable",count:null};
 if(!data.by.has(r.ccn))return {state:"unlinked",count:null};
 if(field===pdField)return {state:data.pd.get(r.ccn),count:null};
 return data.by.get(r.ccn)[field]
}
function dialysisDisplay(v){return v.state==="reported_count"?n(v.count):dialysisLabels[v.state]}
function dialysisDossierEvidenceRows(data,r){
 const d=sourcePins.dialysis,pin=dialysisPin;
 const record=r?.source==="dialysis"&&r.release===d[1]
  ?data.rows.find(x=>x.source==="dialysis"&&x.state===r.state&&x.ccn===r.ccn&&x.release===r.release):null;
 need(record,"Exact dialysis provider identity not verified");
 return [["Provider category","Reported jurisdiction","CCN","Provider","Directory release","Directory SHA-256","CMS source","Source period","Source SHA-256","Dictionary SHA-256","Public evidence payload SHA-256","Observation field","Evidence state","Reported value"],
  ...dialysisFieldKeys.map(f=>{
   const v=dialysisValue(data,record,f),payload=f===pdField?(data.pd?pin.pd:""):pin.payload;
   return [record.source,record.state,record.ccn,record.name,record.release,d[3],"CMS iQIES Provider of Services",pin.period,pin.source,pin.dictionary,payload,f,v.state,
    v.state==="reported_count"?v.count:v.state==="reported_yes"?"yes":v.state==="reported_no"?"no":""];
  })];
}
async function appendDialysisEvidence(grid,r,signal,epoch){
 if(r.source!=="dialysis")return;
 const sec=panel("Historical iQIES dialysis services",node("p","loading","Checking qualified Q3 2026 observations…"));grid.append(sec);
 try{const data=await dialysisServices(signal);if(epoch!==serial)return;
  sec.replaceChildren(node("h2",null,"Historical iQIES dialysis services"),facts(dialysisFieldKeys.map(f=>[dialysisServiceFields[f],dialysisDisplay(dialysisValue(data,r,f))])),node("p","small","Q3 2026 iQIES: a separate corroborated cohort. Historical approved station counts are not the Care Compare directory capacity measure; service flags do not establish current operation."),add(controls(),button("Download exact iQIES evidence",()=>csv("facilitysignal-dialysis-iqies-"+r.state+"-"+r.ccn+".csv",dialysisDossierEvidenceRows(data,r)),"secondary"),link("Research dialysis services",route("dialysis-services",{state:r.state}))));
 }catch(e){if(epoch!==serial)return;sec.replaceChildren(node("h2",null,"Historical iQIES dialysis services"),node("p","notice","Qualified iQIES evidence unavailable; no service value inferred."))}
}
async function dialysisResearch(p,signal,epoch){
 const fieldId=p.field||"hmdlys_srvc_sw",state=p.state||"",ev=p.value||"corroborated",q=String(p.q||"").trim(),min=p.min||"",max=p.max||"",requirePd=p.require_pd||"";
 need(dialysisFieldKeys.includes(fieldId)&&(!state||baseline.manifest.jurisdictions.includes(state))&&q.length<=100&&["all","corroborated","reported_yes","reported_no","reported_count","not_available","unlinked"].includes(ev)&&["","yes"].includes(requirePd),"Invalid dialysis filter");
 need(fieldId==="dlys_stn_cnt"?!["reported_yes","reported_no"].includes(ev):ev!=="reported_count","Evidence state does not apply to selected field");
 for(const x of [min,max])need(!x||(/^\d{1,7}$/.test(x)&&Number(x)<=1000000&&fieldId==="dlys_stn_cnt"&&["all","corroborated","reported_count"].includes(ev)),"Approved station bounds require numeric count evidence");
 need(!min||!max||Number(min)<=Number(max),"Minimum stations exceeds maximum");
 app.append(pagehead("Discover / qualified dialysis services","Research dialysis services","Compare Q3 2026 source-reported iQIES observations within the exact public provider cohort. Missing corroboration is not a negative service flag."));
 const ff=field("Historical observation","field",fieldId,Object.entries(dialysisServiceFields)),vf=field("Evidence state","value",ev,[]),lo=field("Minimum approved stations","min",min),hi=field("Maximum approved stations","max",max);
 for(const w of [lo,hi]){const c=w.querySelector("input");c.type="number";c.min="0";c.max="1000000";c.step="1"}
 const fs=ff.querySelector("select"),vs=vf.querySelector("select");const update=()=>{
  const count=fs.value==="dlys_stn_cnt",prior=vs.value||ev,opts=[["corroborated","Any corroborated observation"],["all","All provider records"],...(count?[["reported_count","Numeric count reported"]]:[["reported_yes","Reported yes"],["reported_no","Reported no"]]),["not_available","Not available"],["unlinked","No corroborated evidence"]];
  vs.replaceChildren();for(const [v,t] of opts){const o=node("option",null,t);o.value=v;vs.append(o)}vs.value=opts.some(o=>o[0]===prior)?prior:"corroborated";
  const enabled=count&&["all","corroborated","reported_count"].includes(vs.value);for(const w of [lo,hi]){const input=w.querySelector("input");input.disabled=!enabled;if(!enabled)input.value=""}
 };fs.addEventListener("change",update);vs.addEventListener("change",update);update();
 const form=add(node("form","search-form"),add(node("div","filterbar"),field("Provider name","q",q),ff,field("Reported jurisdiction","state",state,stateOpts()),node("button",null,"Search")),add(node("div","advanced-grid"),vf,lo,hi,field("Also require in-center peritoneal dialysis","require_pd",requirePd,[["","No additional requirement"],["yes","Reported yes"]])),node("p","small","Source period Q3 2026. Station counts and flags are historical observations, not verified current service availability."),link("Reset dialysis filters",route("dialysis-services")));
 form.addEventListener("submit",e=>{e.preventDefault();set("dialysis-services",Object.fromEntries(new FormData(form)))});app.append(panel("Dialysis evidence filters",form));
 const data=await dialysisServices(signal);if(epoch!==serial)return;
 need(fieldId!==pdField||data.pd,"Continued home peritoneal dialysis source unavailable; no results inferred");
 const rows=data.rows.filter(r=>{const v=dialysisValue(data,r,fieldId);return (!state||r.state===state)&&(!q||r.name.toLowerCase().includes(q.toLowerCase()))&&(ev==="all"||ev==="corroborated"&&data.by.has(r.ccn)||ev===v.state)&&(!min||v.state==="reported_count"&&v.count>=Number(min))&&(!max||v.state==="reported_count"&&v.count<=Number(max))&&(!requirePd||dialysisValue(data,r,"prtnl_dlys_srvc_sw").state==="reported_yes")}).sort((a,b)=>a.name.localeCompare(b.name)||key(a).localeCompare(key(b)));
 const matched=rows.filter(r=>data.by.has(r.ccn)),status=node("p","small","Select exact provider records on this page."),selected=new Set();
 const limit=25,page=Math.max(1,Math.min(Math.ceil(rows.length/limit)||1,/^\d{1,5}$/.test(p.page||"")?Number(p.page):1)),subset=rows.slice((page-1)*limit,page*limit);
 const save=button("Save selected",()=>{try{status.textContent=n(saveRows(subset.filter(r=>selected.has(key(r)))))+" new records saved."}catch(e){status.textContent=e.message}});save.disabled=true;
 const exportBtn=button("Export matching evidence",()=>csv("facilitysignal-dialysis-services.csv",[["Source","CCN","State","Provider","Directory release","iQIES period",...dialysisFieldKeys.flatMap(f=>[dialysisServiceFields[f]+" value",dialysisServiceFields[f]+" evidence"])],...rows.map(r=>[r.source,r.ccn,r.state,r.name,r.release,dialysisPin.period,...dialysisFieldKeys.flatMap(f=>{const v=dialysisValue(data,r,f);return [v.state==="reported_count"?v.count:"",dialysisLabels[v.state]]})])]),"secondary");
 const result=panel(n(rows.length)+" matching source records",facts([["Corroborated records",n(matched.length)],["Without corroboration",n(rows.length-matched.length)]]),add(controls(),save,exportBtn,link("Open portfolio",route("portfolio"),"button secondary")),status);
 if(rows.length)result.append(table(["Select","Provider","Reported location",...dialysisFieldKeys.map(f=>dialysisServiceFields[f])],subset.map(r=>{const check=node("input");check.type="checkbox";check.setAttribute("aria-label","Select "+r.name+" "+r.ccn);check.addEventListener("change",()=>{if(check.checked)selected.add(key(r));else selected.delete(key(r));save.disabled=!selected.size;status.textContent=n(selected.size)+" selected"});return [check,providerLink(r),[r.city,r.state].filter(Boolean).join(", "),...dialysisFieldKeys.map(f=>dialysisDisplay(dialysisValue(data,r,f)))]})));else result.append(node("p","notice","No matching source records."));
 const pager=add(node("div","pager"),node("span","page-count","Page "+page+" of "+Math.max(1,Math.ceil(rows.length/limit))));if(page>1)pager.append(link("Previous",route("dialysis-services",{...p,page:page-1}),"button secondary"));if(page*limit<rows.length)pager.append(link("Next",route("dialysis-services",{...p,page:page+1}),"button secondary"));result.append(pager);app.append(result)
}
function reportLink(r,x){return link(x.report_key,route("historical-report",{source:r.source,state:r.state,ccn:r.ccn,report:x.report_key,return:location.hash}))}
// FY2024 CMS-2540-10 statement. These filed amounts have a distinct source and grain.
const nursingStatementPin={"bytes":1760243,"header":{"cohort":"fb710c1ad8d8bdc94f0d42717c91b2a5ad7285bcb1cb6e2de9055faf5de3035f","coordinates":[["A000000","00100","00300"],["A000000","00200","00300"],["A000000","00500","00300"],["A000000","00600","00300"],["A000000","00700","00300"],["A000000","10000","00100"],["A000000","10000","00200"],["A000000","10000","00300"],["C000000","10000","00100"],["C000000","10000","00200"]],"form":"CMS-2540-10","keys":["report_key","ccn","state","period_begin","period_end"],"labels":["Buildings and fixtures","Movable equipment","Plant operation, maintenance and repairs","Laundry and linen","Housekeeping","Salary expense","Other expense","Total trial balance expense","Total costs","Gross patient charges"],"source":"a9937de2e88e083f13f32a1fb92998de3dbbd57d0542761822dc1b55ef5a5336","subscript_exclusions":[1,2,5,6,7],"unit":"as_filed","version":1,"year":2024},"sha":"f3d7547a84713553d25f863c07eb4e00ac8561d8e84a69b83c1762794ca4ffc7","states":[[13201,0,7,177,23],[8364,0,22,5013,9],[13383,0,0,8,17],[12839,0,6,561,2],[13298,0,1,105,4],[13408,0,0,0,0],[13408,0,0,0,0],[13408,0,0,0,0],[13408,0,0,0,0],[13407,0,0,1,0]]};
const nursingCostIDs=["buildings","equipment","plant","laundry","housekeeping","salaries","other","trial_balance","total_costs","charges"];
const nursingStatementNote="CMS-2540-10 · FY2024. Amounts as filed for the reporting complex. Building, equipment and operating expenses are trial balance amounts before adjustments. They do not establish property values, repair budgets or spending on specific findings. Gross charges do not measure collections.";
const nursingCostReason="A split cost category has extra reporting lines. Its base amount is withheld. Missing amounts stay blank. The trial balance, total costs and charges cover different concepts and should not be added together.";
function nursingStatementMap(pack,cohort){
 const {records,...header}=pack,meta=nursingStatementPin.header;
 need(JSON.stringify(header)===JSON.stringify(meta)&&Array.isArray(records)&&records.length===13408,"Nursing expense edition");
 const exact=new Map();
 for(const reports of cohort.values())for(const row of reports)exact.set(row.report_key,row);
 const out=new Map(),states=nursingCostIDs.map(()=>[0,0,0,0,0]);
 need(exact.size===records.length,"Nursing expense cohort");
 for(const rec of records){
  need(Array.isArray(rec)&&rec.length===3,"Expense record");
  const [identity,values,mask]=rec,x=exact.get(identity?.[0]);
  need(x&&Array.isArray(identity)&&identity.length===5&&meta.keys.every((k,i)=>identity[i]===x[k])&&!out.has(x.report_key)&&Array.isArray(values)&&values.length===10&&Number.isInteger(mask)&&mask>=0&&mask<32,"Expense identity");
  values.forEach((v,j)=>{
   const held=!!(mask&(1<<j));
   need((v===null||Number.isSafeInteger(v))&&(!held||v===null),"Expense reporting state");
   states[j][held?4:v===null?3:v<0?2:v===0?1:0]++
  });
  need(values.slice(5,8).every(Number.isSafeInteger)&&values[5]+values[6]===values[7],"Overall expense balance");
  out.set(x.report_key,{identity,values,mask})
 }
 need(JSON.stringify(states)===JSON.stringify(nursingStatementPin.states),"Nursing expense totals");
 return out
}
async function nursingStatement(signal){
 const [pack,cohort]=await Promise.all([exact("cms-snf-expenses/statement.json",nursingStatementPin.sha,signal,nursingStatementPin.bytes+1),historicalReports("nursing",signal)]);
 return nursingStatementMap(pack,cohort)
}
function nursingCostRow(data,{provider:r,report:x}){
 const a=data.get(x.report_key);
 need(a&&r.source==="nursing"&&x.ccn===r.ccn&&x.state===r.state&&nursingStatementPin.header.keys.every((k,i)=>a.identity[i]===x[k]),"No exact nursing statement");
 return a
}
function nursingCostState(a,i){
 const v=a.values[i];
 return a.mask&(1<<i)?"split":v===null?"missing":v<0?"negative":v===0?"zero":"positive"
}
function nursingCostText(a,i){
 return nursingCostState(a,i)==="split"?"Withheld · split category":a.values[i]===null?"Not reported":n(a.values[i])
}
function nursingCostCSV(items,data){
 const pin=nursingStatementPin,meta=pin.header;
 return [[...meta.keys,"provider","form","source_sha256","statement_sha256","amount_basis","report_url",
   ...nursingCostIDs.flatMap((id,i)=>[id,id+"_state",id+"_coordinate"])],
  ...items.map(item=>{
   const {provider:r,report:x}=item,a=nursingCostRow(data,item);
   const url=new URL(route("historical-report",{source:r.source,state:r.state,ccn:r.ccn,report:x.report_key}),location.href);
   return [...a.identity,r.name,meta.form,meta.source,pin.sha,"As filed for this reporting complex and fiscal period",url.href,
    ...nursingCostIDs.flatMap((_,i)=>[a.values[i],nursingCostState(a,i),meta.coordinates[i].join("/")])]
  })]
}
function nursingStatementMatches(rows,data,p,index){
 const mode=p.cost_state||"all",order=p.order||"directory",floor=p.at_least||"",q=(p.q||"").trim().toLowerCase(),ccn=(p.ccn||"").trim().toUpperCase();
 need(index>=0&&index<10&&p.source==="nursing"&&["directory","highest","lowest"].includes(order)&&["all","reported","missing","negative","split"].includes(mode)&&
  (!floor||(/^\d{1,15}$/.test(floor)&&["all","reported"].includes(mode))),"Invalid nursing cost filters");
 const hits=rows.filter(item=>{
  const {provider:r,report:x}=item;
  if(p.state&&r.state!==p.state||q&&!r.name.toLowerCase().includes(q)||ccn&&ccn!==r.ccn||p.period&&p.period!==x.period_begin+"/"+x.period_end)return false;
  const a=nursingCostRow(data,item),v=a.values[index];
  return (mode==="all"||mode==="reported"&&v!==null||mode===nursingCostState(a,index))&&(!floor||v!==null&&v>=Number(floor))
 });
 if(order!=="directory")hits.sort((a,b)=>{
  const left=data.get(a.report.report_key).values[index],right=data.get(b.report.report_key).values[index];
  if(left===null||right===null)return Number(left===null)-Number(right===null);
  return order==="highest"?right-left:left-right
 });
 return hits
}
function nursingSharedPeriod(items){
 const dates=new Set(items.map(({report:x})=>x.period_begin+"/"+x.period_end));
 return items.length>=2&&items.length<=4&&dates.size===1&&new Set(items.map(t=>key(t.provider))).size===items.length?[...dates][0]:null
}
async function addNursingStatement(root,items,signal,epoch){
 if(!items.length)return;
 const sec=panel("Nursing costs and property expenses");
 try{
  const data=await nursingStatement(signal);
  if(signal.aborted||epoch!==serial)return;
  const columns=items.map(item=>nursingCostRow(data,item)),meta=nursingStatementPin.header;
  sec.append(node("p","small",nursingStatementNote),
   namedTable("nursing-statement","Nursing report amounts",["Reported measure","CMS coordinate",...items.map(({provider:r,report:x})=>r.name+" · "+x.report_key+" · "+x.period_begin+" to "+x.period_end)],
    meta.labels.map((label,i)=>[label,meta.coordinates[i].join(" / "),...columns.map(a=>nursingCostText(a,i))])),
   node("p","small",nursingCostReason),add(controls(),
    button("Export nursing cost statements CSV",()=>csv("facilitysignal-nursing-statements.csv",nursingCostCSV(items,data)),"secondary"),
    link("Research nursing expenses",route("historical-reports",{source:"nursing",snf_cost:"plant",state:items.length===1?items[0].provider.state:""}))))
 }catch(e){
  if(signal.aborted||epoch!==serial)return;
  sec.append(node("p","notice","The nursing cost statement could not be verified. No amounts inferred."))
 }
 root.append(sec)
}
async function researchNursingCosts(p,rows,periods,signal,epoch){
 const allowed=["source","snf_cost","q","state","ccn","period","cost_state","at_least","order","page"];
 const i=nursingCostIDs.indexOf(p.snf_cost),meta=nursingStatementPin.header;
 need(i>=0&&Object.keys(p).every(k=>allowed.includes(k))&&(!p.page||/^[1-9]\d{0,3}$/.test(p.page)),"Invalid nursing statement request");
 const form=add(node("form","search-form"),add(node("div","filterbar"),
  field("Expense or charge","snf_cost",p.snf_cost,nursingCostIDs.map((id,j)=>[id,meta.labels[j]])),
  field("Reported jurisdiction","state",p.state||"",stateOpts()),field("Provider name","q",p.q||""),node("button",null,"Find nursing reports")),
  add(node("div","advanced-grid"),field("Exact CMS CCN","ccn",p.ccn||""),
   field("Exact fiscal period","period",p.period||"",[["","All fiscal periods"],...periods.map(v=>[v,v.replace("/"," to ")])]),
   field("Amount status","cost_state",p.cost_state||"all",[["all","All reports"],["reported","Amount reported"],["missing","Not reported"],["negative","Negative amount"],["split","Withheld · split category"]]),
   field("Minimum amount","at_least",p.at_least||""),field("Order reports by","order",p.order||"directory",[["directory","Directory order"],["highest","Highest amount first"],["lowest","Lowest amount first"]])));
 const min=form.elements.at_least,kind=form.elements.cost_state;
 min.type="number";min.min="0";min.step="1";min.max="999999999999999";
 const sync=()=>{min.disabled=!["all","reported"].includes(kind.value);if(min.disabled)min.value=""};kind.addEventListener("change",sync);sync();
 form.addEventListener("submit",e=>{e.preventDefault();set("historical-reports",{source:"nursing",...Object.fromEntries(new FormData(form))})});
 app.append(panel("Nursing costs and property expenses",form,node("p","small",nursingStatementNote),link("Back to capacity research",route("historical-reports",{source:"nursing"}))));
 let data;
 try{data=await nursingStatement(signal)}catch(e){if(!signal.aborted&&epoch===serial)app.append(node("p","notice","Nursing expenses are unavailable. No substitute reports shown."));return}
 if(signal.aborted||epoch!==serial)return;
 const hits=nursingStatementMatches(rows,data,p,i),limit=25,pages=Math.max(1,Math.ceil(hits.length/limit)),page=Math.min(Number(p.page||1),pages);
 const subset=hits.slice((page-1)*limit,page*limit);
 const count=kind=>hits.filter(item=>nursingCostState(nursingCostRow(data,item),i)===kind).length;
 const missing=count("missing"),held=count("split");
 const result=panel(n(hits.length)+" matching nursing cost reports",node("p","small",meta.labels[i]+" · "+meta.coordinates[i].join(" / ")),
  facts([["Reported amounts",n(hits.length-missing-held)],["Not reported",n(missing)],["Split categories withheld",n(held)],["Distinct provider records",n(new Set(hits.map(t=>key(t.provider))).size)]]),
  node("p","small",nursingCostReason));
 if(hits.length){
  result.append(fiscalDistribution(hits,p,meta.labels[i],item=>{const a=nursingCostRow(data,item);return nursingCostState(a,i)==="split"?null:a.values[i]}));
  const selected=new Set(),picked=()=>subset.filter(t=>selected.has(t.report.report_key)),providers=()=>[...new Map(picked().map(({provider:r})=>[key(r),r])).values()];
  const feedback=node("p","small","Choose two to four different providers with identical fiscal dates for comparison. You can save any selection.");
  feedback.setAttribute("role","status");
  const save=button("Save selected nursing homes",()=>{try{feedback.textContent=n(saveRows(providers()))+" new provider records saved."}catch(e){feedback.textContent=e.message}});
  const compare=button("Save and compare nursing reports",()=>{try{
   const period=nursingSharedPeriod(picked());if(!period)return;
   const list=providers();saveRows(list);set("compare",{records:list.map(key).join("|"),nursing_period:period})
  }catch(e){feedback.textContent=e.message}},"secondary");
  const share=publicFiscalShareButton(picked,"nursing");
  compare.disabled=save.disabled=true;
  result.append(add(controls(),button("Export matching nursing statements CSV",()=>csv("facilitysignal-nursing-cost-search.csv",nursingCostCSV(hits,data)),"secondary"),save,compare,share),feedback,
   namedTable("nursing-cost-results","Nursing expense matches",["Save","Provider","Report key","Fiscal period",meta.labels[i]],subset.map(item=>{
    const {provider:r,report:x}=item,c=node("input");c.type="checkbox";c.setAttribute("aria-label","Select "+r.name+" report "+x.report_key);
    c.addEventListener("change",()=>{
     if(c.checked)selected.add(x.report_key);else selected.delete(x.report_key);
     save.disabled=!selected.size;const shared=nursingSharedPeriod(picked());compare.disabled=share.disabled=!shared;
     feedback.textContent=n(selected.size)+" selected. "+(shared?"Shared fiscal period "+shared.replace("/"," to ")+".":"Choose two to four providers with identical fiscal dates to compare.")
    });
    return [c,providerLink(r),reportLink(r,x),x.period_begin+" to "+x.period_end,nursingCostText(nursingCostRow(data,item),i)]
   })));
  const bar=add(node("div","pager"),node("span","page-count","Page "+page+" of "+pages));
  if(page>1)bar.append(link("Previous",route("historical-reports",{...p,page:page-1}),"button secondary"));
  if(page<pages)bar.append(link("Next",route("historical-reports",{...p,page:page+1}),"button secondary"));
  result.append(bar)
 }else result.append(node("p","notice","No qualified nursing report matches these filters."));
 app.append(result)
}

// Verified CMS-2552-10 periods. Each measure stands on its own and may overlap others.
const hospitalFiscalPin={"bytes":1126159,"checks":[[2200,8,0,1353],[304,10,0,3247],[342,12,0,3207],[85,2,0,3474],[115,24,0,3422],[3,0,0,3558],[0,0,0,3561],[920,5,0,2636],[1238,13,0,2310],[528,3,0,3030],[1927,13,0,1621],[1431,7,0,2123],[536,7,0,3018],[3018,9,0,534],[219,8,0,3334],[179,51,0,3331]],"header":{"archive":"291749abb7dca4d20aa93e7a5f6c560c4052206a626b8755963a7891b0dc8af2","cells":{"A:10:7":[["A000000","01000","00700"]],"A:6:7":[["A000000","00600","00700"]],"A:7:7":[["A000000","00700","00700"]],"A:8:7":[["A000000","00800","00700"]],"A:9:7":[["A000000","00900","00700"]],"Buildings":[["G000000","01500","00100"],["G000000","01500","00200"],["G000000","01500","00300"],["G000000","01500","00400"]],"Fixed Equipment":[["G000000","01900","00100"],["G000000","01900","00200"],["G000000","01900","00300"],["G000000","01900","00400"]],"Land":[["G000000","01200","00100"],["G000000","01200","00200"],["G000000","01200","00300"],["G000000","01200","00400"]],"Land Improvements":[["G000000","01300","00100"],["G000000","01300","00200"],["G000000","01300","00300"],["G000000","01300","00400"]],"Leasehold Improvements":[["G000000","01700","00100"],["G000000","01700","00200"],["G000000","01700","00300"],["G000000","01700","00400"]],"Major Movable Equipment":[["G000000","02300","00100"],["G000000","02300","00200"],["G000000","02300","00300"],["G000000","02300","00400"]],"Minor Equipment Depreciable":[["G000000","02500","00100"],["G000000","02500","00200"],["G000000","02500","00300"],["G000000","02500","00400"]],"Overhead Non-Salary Costs":[["A000000","20000","00200"]],"Total Assets":[["G000000","03600","00100"],["G000000","03600","00200"],["G000000","03600","00300"],["G000000","03600","00400"]],"Total Fixed Assets":[["G000000","03000","00100"],["G000000","03000","00200"],["G000000","03000","00300"],["G000000","03000","00400"]],"Total Salaries From Worksheet A":[["A000000","20000","00100"]]},"certificate":"d0f242bf90f113661aba5979c745a4a056ecbebe595df56250330ce5defe0e01","cohort":"48691c4574b372eed3dd50b17b75b04cbeb48b4c1e03f4789d57c4ce8554e3d5","form":"CMS-2552-10","g_fields":["Land","Land Improvements","Buildings","Leasehold Improvements","Fixed Equipment","Major Movable Equipment","Minor Equipment Depreciable","Total Fixed Assets","Total Assets"],"keys":["report_key","ccn","state","period_begin","period_end"],"order":["A:6:7","A:7:7","A:8:7","A:9:7","A:10:7","Total Salaries From Worksheet A","Overhead Non-Salary Costs","Land","Land Improvements","Buildings","Leasehold Improvements","Fixed Equipment","Major Movable Equipment","Minor Equipment Depreciable","Total Fixed Assets","Total Assets"],"puf":"bde32414133a7b4ae0bb092654f805ad9d20335764cb4f91feeb4ca129c4e782","version":1},"sha":"b4aa66f4d1d3022a2edef36ef2c971ca6b5f042f04166fd405e9b59f3faf11d4"};
const hospitalAmounts=[
 ["maintenance","Maintenance and repairs","Adjusted cost for allocation"],
 ["plant","Operation of plant","Adjusted cost for allocation"],
 ["laundry","Laundry and linen","Adjusted cost for allocation"],
 ["housekeeping","Housekeeping","Adjusted cost for allocation"],
 ["dietary","Dietary services","Adjusted cost for allocation"],
 ["salaries","Total salaries","Trial balance before adjustments"],
 ["other","Other expenses","Total non-salary costs before adjustments"],
 ["land","Land","Reported land cost"],
 ["improvements","Land improvements","Reported improvement cost"],
 ["buildings","Buildings","Building cost before separate depreciation"],
 ["leasehold","Leasehold improvements","Reported leasehold improvement cost"],
 ["fixed","Fixed equipment","Building equipment account"],
 ["movable","Major movable equipment","Equipment account"],
 ["minor","Depreciable minor equipment","Equipment account"],
 ["fixed_assets","Total fixed assets","Includes accumulated depreciation entries"],
 ["assets","Total assets","Balance sheet total"]
];
const hospitalLimit="CMS FY2024 hospital reports use individual fiscal periods. Adjusted costs, trial balance expenses and asset balances overlap. Keep them separate. These figures do not establish ownership, installed systems, contractor payments or purchasing plans.";
const hospitalAttribution="CMS HCRIS and Hospital Provider Cost Report, form CMS-2552-10. FacilitySignal matched exact reports. CMS does not endorse this analysis.";
const hospitalDetailPin={"bytes":768498,"checks":[[2459,1,0,1101],[2272,3,0,1286],[2270,2,0,1289],[966,4,0,2591],[410,8,0,3143],[406,3,0,3152],[2492,8,0,1061],[763,35,0,2763],[754,27,0,2780],[771,6,0,2784],[154,34,0,3373],[145,6,0,3410],[758,5,0,2798],[142,9,0,3410],[140,1,0,3420],[43,27,0,3491],[0,0,0,3561],[124,0,0,3437],[122,6,0,3433],[2,0,0,3559],[9,1148,0,2404],[2002,0,0,1559]],"header":{"cells":[["A000000","00600","00100"],["A000000","00600","00200"],["A000000","00600","00300"],["A000000","00700","00100"],["A000000","00700","00200"],["A000000","00700","00300"],["A000000","00800","00100"],["A000000","00800","00200"],["A000000","00800","00300"],["A000000","00900","00100"],["A000000","00900","00200"],["A000000","00900","00300"],["A000000","01000","00100"],["A000000","01000","00200"],["A000000","01000","00300"],["A700003","00300","00900"],["C000001","20200","00300"],["G300000","00100","00100"],["G300000","00300","00100"],["G300000","00400","00100"],["G300000","02900","00100"],["S300002","01100","00400"]],"currency":"USD","fields":["maintenance_salaries","maintenance_other","maintenance_total","plant_salaries","plant_other","plant_total","laundry_salaries","laundry_other","laundry_total","housekeeping_salaries","housekeeping_other","housekeeping_total","dietary_salaries","dietary_other","dietary_total","depreciation","costs","patient_revenue","net_patient_revenue","operating_expenses","net_income","contract_direct"],"form":"CMS-2552-10","keys":["report_key","ccn","state","period_begin","period_end"],"numeric_source":"291749abb7dca4d20aa93e7a5f6c560c4052206a626b8755963a7891b0dc8af2","period_index":"48691c4574b372eed3dd50b17b75b04cbeb48b4c1e03f4789d57c4ce8554e3d5","puf":"bde32414133a7b4ae0bb092654f805ad9d20335764cb4f91feeb4ca129c4e782","version":1},"path":"statement.json","sha":"6a4aacb73dfd4fb9e1e4c7036869fc4e56b7981206c2ab7bafc38a98993a1b36"};
const hospitalDetailMeasures=[
 ["depreciation","Depreciation cost","Capital costs for buildings, fixtures and movable equipment","A-7 III line 3 column 9"],
 ["total_costs","Total hospital costs","Cost report total for the cost-to-charge calculation","C I line 202 column 3"],
 ["gross_revenue","Total patient revenue","Patient revenue before allowances and discounts","G-3 line 1 column 1"],
 ["net_revenue","Net patient revenue","Patient revenue after allowances and discounts","G-3 line 3 column 1"],
 ["operating_expense","Total operating expenses","Operating expenses in the statement of revenues and expenses","G-3 line 4 column 1"],
 ["net_income","Net income or loss","Includes other income and expenses for the fiscal period","G-3 line 29 column 1"],
 ["contract_direct","Contract labour for direct patient care","Adjusted amount for direct care only. Excludes management and housekeeping. This amount does not indicate wages or hours.","S-3 II line 11 column 4"],
 ...hospitalAmounts.slice(0,5).flatMap(([id,label],i)=>[["salary","salaries"],["nonsalary","other costs"],["total","total"]].map(([code,basis],j)=>
  [id+"_"+code,label+" · "+basis,"Trial balance before reclassifications and adjustments","A line "+(i+6)+" column "+(j+1)]))
];
const fiscalMeasures=[...hospitalAmounts,...hospitalDetailMeasures];
const fiscalDetailNote="Figures cover each report’s own fiscal dates. The five service breakdowns show costs before adjustments. The total already includes salaries and other costs. Keep it separate from adjusted amounts and hospital totals. A blank means the figure was not reported.";
const fiscalSections=["Hospital income and costs (USD)","Service costs before adjustments (USD)"];
function fiscalSource(i){
 if(i<16)return {pin:hospitalFiscalPin,native:i<5,scope:hospitalLimit};
 return {pin:hospitalDetailPin,native:i>=23,scope:fiscalDetailNote};
}
function validatedFiscalDetail(pack,pin,original){
 need(exactObjectKeys(pack,[...Object.keys(pin.header),"records"])&&Object.entries(pin.header).every(([k,v])=>JSON.stringify(pack[k])===JSON.stringify(v))&&Array.isArray(pack.records)&&pack.records.length===original.size,"Hospital detail source mismatch");
 const rows=new Map(),counts=pin.header.fields.map(()=>[0,0,0,0]);
 for(const pair of pack.records){
  need(Array.isArray(pair)&&pair.length===2,"Hospital detail row");
  const [identity,values]=pair,row=original.get(identity[0]);
  need(row&&!rows.has(identity[0])&&Array.isArray(identity)&&identity.length===5&&pin.header.keys.every((k,i)=>row.x[k]===identity[i])&&Array.isArray(values)&&values.length===counts.length,"Hospital detail period mismatch");
  rows.set(identity[0],values.map((raw,i)=>{
   if(raw===null){counts[i][0]++;return null}
   need(Number.isSafeInteger(raw),"Invalid reported amount");
   counts[i][raw<0?1:raw>0?3:2]++;return raw
  }))
 }
 need(rows.size===3561&&JSON.stringify(counts)===JSON.stringify(pin.checks),"Hospital detail coverage");
 return rows
}
async function loadFiscalDetails(original,signal){
 const pin=hospitalDetailPin;
 let verified;
 try{
  const raw=await exact("cms-hospital-fiscal-detail/"+pin.path,pin.sha,signal,pin.bytes+1);
  verified=validatedFiscalDetail(raw,pin,original)
 }catch(e){signal.throwIfAborted()}
 signal.throwIfAborted();
 for(const [k,row] of original){
  const values=verified?.get(k);
  row.details=values?[...values.slice(15),...values.slice(0,15)]:null
 }
 return original
}
function showFiscalDetails(sec,evidence,items){
 const columns=items.map(({report:x})=>evidence.get(x.report_key).details);
 for(const [j,title] of fiscalSections.entries()){
  sec.append(node("h3",null,title));
  if(!columns.every(Boolean)){
   sec.append(node("p","notice","These figures could not be verified. They are unavailable for this review."));continue
  }
  const offset=j?23:16,indices=Array.from({length:j?15:7},(_,i)=>offset+i);
  sec.append(namedTable("fiscal-detail-"+j,title,["Measure",...items.map(({provider:r,report:x})=>r.name+" · "+x.period_begin+" to "+x.period_end),"Basis","Worksheet"],
   indices.map((i,k)=>[fiscalMeasures[i][1],...columns.map(data=>showHospitalAmount(data[i-16])),fiscalMeasures[i][2],hospitalCoordinate(i)])),
   button(j?"Export service costs CSV":"Export income and costs CSV",()=>csv("facilitysignal-"+(j?"service-costs.csv":"statement.csv"),hospitalFinancialCSV(items,evidence,indices)),"secondary"))
 }
 sec.append(node("p","small",fiscalDetailNote));
 if(columns.every(Boolean))sec.append(button("Export all 38 financial measures CSV",()=>csv("facilitysignal-financial-measures.csv",hospitalFinancialCSV(items,evidence,fiscalMeasures.map((_,i)=>i))),"secondary"))
}
function periodSurveyRows(record,report){
 if(!record)return [];
 if(record.directory_sources.length!==1||record.directory_sources[0]!=="hospital")return null;
 return record.rows.filter(row=>fiscalDate(row[2])&&row[2]>=report.period_begin&&row[2]<=report.period_end)
}
async function appendHospitalPeriodSurveys(r,x,signal,epoch,back){
 const label="Hospital surveys during this fiscal period",heading=node("h2",null,label);
 const context=node("p","small","CMS QCOR Hospital 2567 records with the same CCN and state, dated "+x.period_begin+" to "+x.period_end+". The dates show timing only. They do not connect an expense to a finding or establish present compliance.");
 const status=node("p","loading","Checking retained survey evidence…");
 status.setAttribute("role","status");
 const sec=add(node("section","panel"),heading,context,status);sec.id="hospital-fiscal-survey-evidence";sec.dataset.ready="loading";app.append(sec);
 const all=link("Review full hospital survey history",route("hospital-regulatory",{state:r.state,ccn:r.ccn}),"button secondary");
 const allowed=new Set(["cms-qcor-hospital/manifest.json","cms-qcor-hospital/shards/"+nursingRegulatoryBucket(r.ccn,r.state)+".json"]);
 let used=false;
 async function load(reloadPath=""){
 let source,issue;
 try{source=await hospitalQcor(r.ccn,r.state,signal,reloadPath)}catch(e){issue=e}
 if(signal.aborted||epoch!==serial)return;
 const rows=source&&periodSurveyRows(source.record,x);
 sec.replaceChildren(heading,context);
 if(!rows?.length){
  sec.dataset.ready=!source?"unavailable":rows===null?"ambiguous":"empty";
  sec.append(node("p","notice",!source?"Survey evidence could not be verified.":rows===null?"The directory match is ambiguous. Review the survey source separately.":"No matching survey rows were found for these dates in the retained edition."),all);
  if(!used&&issue?.status===503&&allowed.has(issue.sourcePath)){
   sec.append(button("Retry fiscal-period survey evidence",async()=>{
    if(used||signal.aborted||epoch!==serial)return;
    used=true;sec.dataset.ready="loading";sec.replaceChildren(heading,context,status);
    await load(issue.sourcePath);
    if(!signal.aborted&&epoch===serial){heading.tabIndex=-1;heading.focus({preventScroll:true})}
   },"secondary"));
  }
  return
 }
 const {groups,ungrouped}=hospitalReportedSurveyGroups(rows);
 const href=(row,context)=>route("hospital-finding",{state:r.state,ccn:r.ccn,ordinal:row[0],fiscal_report:x.report_key,fiscal_return:context});
 sec.append(facts([["Reported survey keys",n(groups.length)],["Tag rows",n(rows.filter(a=>a[7]==="tag").length)],["Memo rows",n(rows.filter(a=>a[7]==="memo").length)]]),
  node("p","small","A key groups rows by event ID and date. Memos are separate from deficiency tags. "+(ungrouped?n(ungrouped)+" rows lack a full key. ":"")+"CMS capture of November 25, 2026."),
  namedTable("hospital-period-surveys","Survey observations in this report period",["Survey date","Event ID","Survey type","Record","Source row"],rows.map(a=>[a[2],a[1]||"Unreported",a[3]||"Unreported",a[7]==="memo"?"Memo":"Tag "+(a[4]||"unreported"),link("Open row "+a[0],href(a,back))])),
  add(controls(),button("Export survey rows for this period CSV",()=>csv("facilitysignal-period-surveys-"+x.report_key+".csv",[
   ["ccn","state","report_key","period_begin","period_end","fiscal_cohort_sha256","survey_source","survey_source_sha256","source_capture",...hospitalQcorLabels,"facilitysignal_url","association"],
   ...rows.map(a=>[r.ccn,r.state,x.report_key,x.period_begin,x.period_end,historicalPins.hospital.payload,"FS-020",hospitalQcorSource,source.manifest.source.source_capture,...a,new URL(href(a),location.href).href,"Exact CCN, state and date overlap only"])
  ]),"secondary"),all));sec.dataset.ready="true"
 }
 await load()
}

function hospitalCoordinate(i){
 if(i>=16)return fiscalMeasures[i][3];
 const coords=hospitalFiscalPin.header.cells[hospitalFiscalPin.header.order[i]],first=coords[0];
 return (i<7?"A":"G")+" line "+Number(first[1].slice(0,3))+(i<7?" column "+Number(first[2].slice(0,3)):" columns 1–4");
}
function validateHospitalAmounts(pack,reports){
 const pin=hospitalFiscalPin;
 need(exactObjectKeys(pack,[...Object.keys(pin.header),"records"])&&Object.entries(pin.header).every(([k,v])=>JSON.stringify(pack[k])===JSON.stringify(v))&&pack.records.length===3561,"Hospital projection structure");
 const allowed=new Map(),evidence=new Map(),counts=hospitalAmounts.map(()=>[0,0,0,0]);
 for(const records of reports.values())for(const x of records){
  need(!allowed.has(x.report_key),"Conflicting hospital report keys");allowed.set(x.report_key,x)
 }
 need(allowed.size===3561,"Hospital report cohort");
 for(const row of pack.records){
  need(Array.isArray(row)&&row.length===3,"Hospital accounting row");
  const [k,values,status]=row,x=allowed.get(k[0]);
  need(x&&!evidence.has(k[0])&&Array.isArray(k)&&k.length===5&&pin.header.keys.every((key,i)=>x[key]===k[i])&&Array.isArray(values)&&values.length===16&&Array.isArray(status)&&status.length===9,"Hospital fiscal identity");
  const amounts=values.map((raw,i)=>{
   if(i>=7)need(["equal_one","equal_multiple","both_absent"].includes(status[i-7])&&(raw===null)===(status[i-7]==="both_absent"),"Asset source mismatch");
   if(raw===null){counts[i][0]++;return null}
   need(typeof raw==="string"&&/^[+-]?[0-9]+(?:\.0*)?$/.test(raw)&&Number.isSafeInteger(Number(raw)),"Hospital amount invalid");
   const v=Number(raw);counts[i][v<0?1:v>0?3:2]++;return v
  });
  evidence.set(k[0],{x,amounts,status})
 }
 need(evidence.size===3561&&JSON.stringify(counts)===JSON.stringify(pin.checks),"Hospital measure coverage");return evidence
}
async function hospitalAmountsForReports(signal){
 const p=hospitalFiscalPin;
 const [pack,periods]=await Promise.all([exact("cms-hospital-fy2024/property-periods.json",p.sha,signal,p.bytes+1),historicalReports("hospital",signal)]);
 return loadFiscalDetails(validateHospitalAmounts(pack,periods),signal);
}
function hospitalAmountsFor(evidence,r,x){
 const row=evidence?.get(x.report_key);
 need(r.source==="hospital"&&row&&r.ccn===x.ccn&&r.state===x.state&&hospitalFiscalPin.header.keys.every(k=>row.x[k]===x[k]),"Fiscal report mismatch");
 return [...row.amounts,...(row.details||Array(22).fill(undefined))];
}
const showHospitalAmount=v=>v===null?"Not reported":(v<0?"−":"")+"$"+n(Math.abs(v));
function hospitalFiscalMatrix(items,evidence){
 const fields=fiscalMeasures.map(([id])=>id+"_usd");
 need(fields.length===38&&new Set(fields).size===38,"Hospital financial columns");
 const seen=new Set();
 return [["ccn","state","provider","report_key","period_begin","period_end",...fields,"report_url","costs_projection_sha256","statement_projection_sha256","scope"],
 ...items.map(({provider:r,report:x})=>{
  const values=hospitalAmountsFor(evidence,r,x);
  need(!seen.has(x.report_key)&&values.length===fields.length&&values.every(v=>v===null||Number.isSafeInteger(v)),"Incomplete or duplicate fiscal report");
  seen.add(x.report_key);
  const href=route("historical-report",{source:r.source,state:r.state,ccn:r.ccn,report:x.report_key});
  return [r.ccn,r.state,r.name,x.report_key,x.period_begin,x.period_end,...values,new URL(href,location.href).href,hospitalFiscalPin.sha,hospitalDetailPin.sha,"CMS FY2024. Blank amounts are unknown. Measures may overlap. Compare identical fiscal dates only. See the report for definitions and worksheets."]
 })]
}
function hospitalFinancialCSV(items,evidence,indices){
 return [["ccn","state","provider","report_key","period_begin","period_end","metric","label","value_usd","status","definition","worksheet","source","source_sha256","projection_sha256","scope"],
 ...items.flatMap(({provider:r,report:x})=>{
  const values=hospitalAmountsFor(evidence,r,x);
  return indices.map(i=>{
   const v=values[i],{pin:p,native,scope}=fiscalSource(i);
   need(v!==undefined,"Unverified fiscal field");
   return [r.ccn,r.state,r.name,x.report_key,x.period_begin,x.period_end,fiscalMeasures[i][0],fiscalMeasures[i][1],v,v===null?"not_reported":v<0?"reported_negative":v===0?"reported_zero":"reported_positive",fiscalMeasures[i][2],hospitalCoordinate(i),native?"CMS HCRIS FY2024":"CMS Hospital Provider Cost Report FY2024",native?i<16?p.header.archive:p.header.numeric_source:p.header.puf,p.sha,scope]
  })
 })]
}
function hospitalAmountPanel(evidence,items){
 const sec=panel("Hospital costs and property balances (USD)",node("p","small",hospitalLimit));
 if(!evidence){sec.append(node("p","notice","Hospital accounting records could not be verified. No amounts inferred."));return sec}
 const columns=items.map(({provider:r,report:x})=>hospitalAmountsFor(evidence,r,x));
 sec.append(namedTable("hospital-property-amounts","Hospital costs and property balances",["Measure",...items.map(({provider:r,report:x})=>r.name+" · "+x.period_begin+" to "+x.period_end),"Basis","Worksheet"],hospitalAmounts.map(([,label,basis],i)=>[label,...columns.map(values=>showHospitalAmount(values[i])),basis,hospitalCoordinate(i)])),
  node("p","small","A negative figure preserves a signed entry. A missing amount remains unknown. "+hospitalAttribution),
  add(controls(),button("Export hospital costs and balances CSV",()=>csv("facilitysignal-hospital-fiscal.csv",hospitalFinancialCSV(items,evidence,hospitalAmounts.map((_,i)=>i))),"secondary"),
   link("Research hospital expenses",route("historical-reports",{source:"hospital",finance:"maintenance"}),"button secondary")));
 showFiscalDetails(sec,evidence,items);
 return sec
}
async function addHospitalAmountPanel(container,items,signal,epoch){
 let evidence;
 try{evidence=await hospitalAmountsForReports(signal)}catch(e){signal.throwIfAborted()}
 if(epoch===serial&&!signal.aborted)container.append(hospitalAmountPanel(evidence,items))
}
async function fiscalSearch(p,rows,periods,signal,epoch){
 const allowed=["source","finance","q","state","ccn","period","amount_state","at_least","page","order"];
 const order=p.order||"directory";
 const i=fiscalMeasures.findIndex(x=>x[0]===p.finance),mode=p.amount_state||"all",floor=p.at_least||"",q=(p.q||"").trim(),ccn=(p.ccn||"").toUpperCase();
 need(["directory","highest","lowest"].includes(order)&&i>=0&&p.source==="hospital"&&Object.keys(p).every(k=>allowed.includes(k))&&["all","reported","missing","negative"].includes(mode)&&
  (!floor||(/^\d{1,15}$/.test(floor)&&["all","reported"].includes(mode)))&&(!p.page||/^[1-9]\d{0,3}$/.test(p.page)),"Invalid hospital cost filters");
 const form=add(node("form","search-form"),add(node("div","filterbar"),field("Measure","finance",p.finance,fiscalMeasures.map(([id,label])=>[id,label])),
  field("Reported jurisdiction","state",p.state||"",stateOpts()),field("Provider name","q",q),node("button",null,"Find reports")),
  add(node("div","advanced-grid"),field("Exact CMS CCN","ccn",ccn),field("Exact fiscal period","period",p.period||"",[["","All fiscal periods"],...periods.map(x=>[x,x.replace("/"," to ")])]),
   field("Amount status","amount_state",mode,[["all","All reports"],["reported","Amount reported"],["missing","Not reported"],["negative","Negative amount"]]),field("Minimum USD","at_least",floor),
   field("Order reports by","order",order,[["directory","Directory order"],["highest","Highest amount first"],["lowest","Lowest amount first"]])));
 const min=form.elements.at_least,kind=form.elements.amount_state;
 min.type="number";min.min="0";min.max="999999999999999";min.step="1";
 const sync=()=>{min.disabled=["missing","negative"].includes(kind.value);if(min.disabled)min.value=""};sync();kind.addEventListener("change",sync);
 form.addEventListener("submit",e=>{e.preventDefault();set("historical-reports",{source:"hospital",...Object.fromEntries(new FormData(form))})});
 app.append(panel("Hospital costs and property balances",form,node("p","small",i>=16?fiscalDetailNote:hospitalLimit),link("Back to capacity research",route("historical-reports",{source:"hospital"}))));
 let evidence;
 try{
  evidence=await hospitalAmountsForReports(signal);
  if(i>=16)need(evidence.values().next().value.details,"Requested measure unavailable")
 }catch(e){
  signal.throwIfAborted();if(epoch===serial)app.append(panel("Hospital accounting unavailable",node("p","notice","The hospital accounting file could not be verified. No amounts inferred.")));return
 }
 if(epoch!==serial||signal.aborted)return;
 const amount=({provider:r,report:x})=>hospitalAmountsFor(evidence,r,x)[i];
 const hits=rows.filter(item=>{
  const {provider:r,report:x}=item,v=amount(item);
  return (!p.state||r.state===p.state)&&(!q||r.name.toLowerCase().includes(q.toLowerCase()))&&(!ccn||r.ccn===ccn)&&(!p.period||p.period===x.period_begin+"/"+x.period_end)&&
    (mode==="all"||mode==="reported"&&v!==null||mode==="missing"&&v===null||mode==="negative"&&v!==null&&v<0)&&(!floor||v!==null&&v>=Number(floor))
 });
 if(order!=="directory"){
  const amounts=new Map(hits.map(item=>[item,amount(item)]));
  hits.sort((a,b)=>{
   const left=amounts.get(a),right=amounts.get(b);
   if(left===null||right===null)return Number(left===null)-Number(right===null);
   return order==="highest"?right-left:left-right
  })
 }
 const limit=25,pages=Math.max(1,Math.ceil(hits.length/limit)),page=Math.min(Number(p.page||1),pages),subset=hits.slice((page-1)*limit,page*limit);
 const result=panel(n(hits.length)+" matching cost reports",node("p","small",fiscalMeasures[i][1]+" · "+fiscalMeasures[i][2]+" · "+hospitalCoordinate(i)),
  facts([["Distinct provider records",n(new Set(hits.map(({provider:r})=>key(r))).size)],["Reported values",n(hits.filter(x=>amount(x)!==null).length)],["Missing amounts",n(hits.filter(x=>amount(x)===null).length)]]));
 if(hits.length)result.append(fiscalDistribution(hits,p,fiscalMeasures[i][1],amount));
 if(order!=="directory"&&!p.period)result.append(node("p","small","These reports cover different fiscal dates and may vary in length. Choose an exact fiscal period for comparisons."));
 if(hits.length){
  const selected=new Map(),feedback=node("p","small","Select two to four hospitals with the same fiscal dates to compare them. You can save any selection.");
  const picked=()=>subset.filter(item=>selected.has(item.report.report_key));
  const distinct=()=>[...new Map(picked().map(({provider:r})=>[key(r),r])).values()];
  const save=button("Save selected hospitals",()=>{try{feedback.textContent=n(saveRows(distinct()))+" new provider records saved."}catch(e){feedback.textContent=e.message}});
  const samePeriod=()=>{
   const items=picked(),dates=new Set(items.map(({report:x})=>x.period_begin+"/"+x.period_end));
   return items.length>=2&&items.length<=4&&dates.size===1&&distinct().length===items.length?[...dates][0]:null
  };
  const compareReports=button("Save and compare reports",()=>{
   try{
    const period=samePeriod();if(!period)return;
    const providers=distinct();saveRows(providers);
    set("compare",{records:providers.map(key).join("|"),hospital_period:period})
   }catch(e){feedback.textContent=e.message}
  },"secondary");
  const sheet=button("Export selected reports CSV",()=>csv("facilitysignal-selected-reports.csv",hospitalFinancialCSV(picked(),evidence,fiscalMeasures.map((_,i)=>i))),"secondary");
  const share=publicFiscalShareButton(picked,"hospital");
  save.disabled=compareReports.disabled=sheet.disabled=true;
  feedback.setAttribute("role","status");
  result.append(add(controls(),button(i>=16?"Export matching financial measure CSV":"Export all matching costs CSV",()=>csv("facilitysignal-hospital-"+p.finance+".csv",hospitalFinancialCSV(hits,evidence,[i])),"secondary"),save,compareReports,share,evidence.values().next().value.details?sheet:null,
   evidence.values().next().value.details?button("Export all 38 measures for matching reports",()=>csv("facilitysignal-matching-hospital-reports.csv",hospitalFiscalMatrix(hits,evidence)),"secondary"):null,link("Open portfolio","#portfolio","button secondary")),feedback,
   namedTable("hospital-expense-results","Hospital expense matches",["Save","Provider","Report key","Fiscal period",fiscalMeasures[i][1]+" (USD)"],subset.map(item=>{
    const {provider:r,report:x}=item,c=node("input");c.type="checkbox";c.setAttribute("aria-label","Select "+r.name+" report "+x.report_key);
    c.addEventListener("change",()=>{
     if(c.checked)selected.set(x.report_key,r);else selected.delete(x.report_key);
     save.disabled=sheet.disabled=!selected.size;
     const shared=samePeriod();compareReports.disabled=share.disabled=!shared;
     feedback.textContent=n(selected.size)+" reports selected. "+(shared?"Shared fiscal period "+shared.replace("/"," to ")+".":"To compare, select two to four hospitals with the same fiscal dates.")
    });
    return [c,providerLink(r),reportLink(r,x),x.period_begin+" to "+x.period_end,showHospitalAmount(amount(item))]
   })));
  const bar=add(node("div","pager"),node("span","page-count","Page "+page+" of "+pages));
  if(page>1)bar.append(link("Previous",route("historical-reports",{...p,page:page-1}),"button secondary"));
  if(page<pages)bar.append(link("Next",route("historical-reports",{...p,page:page+1}),"button secondary"));
  result.append(bar)
 }else result.append(node("p","notice","No qualified report matches these filters."));
 result.append(node("p","small",hospitalAttribution));app.append(result)
}

function historicalValue(v){return v===null?"Not reported":n(v)}
function historicalStatus(v){return v===null?"not_reported":v===0?"reported_zero":"reported_positive"}
const historicalFieldLabels={available_beds_at_period_end:"Available beds at period end",available_bed_days:"Available bed days"};
function historicalExportRows(source,items,expense){const pin=historicalPins[source];return [["Form","CCN","State","Provider","Report key","Period begin","Period end",...pin.fields.flatMap(f=>[historicalFieldLabels[f],historicalFieldLabels[f]+" evidence"]),...expenseExportHeaders(expense)],...items.map(({provider:r,report:x})=>[pin.form,r.ccn,r.state,r.name,x.report_key,x.period_begin,x.period_end,...pin.fields.flatMap(f=>[x.measures[f],historicalStatus(x.measures[f])]),...expenseExport(expense,r,x)])]}
function exactHistoricalReportQuery(query){
 return ["source","state","ccn","report"].every(k=>query.getAll(k).length===1)&&query.getAll("return").length<=1;
}
async function historicalReport(p,signal,epoch,routeHash){
 const query=new URLSearchParams(routeHash.slice(1).split("?").slice(1).join("?"));
 need(exactHistoricalReportQuery(query),"Invalid or ambiguous exact historical report link. No different report was substituted.");
 const source=p.source,pin=historicalPins[source];need(Object.hasOwn(historicalPins,source)&&baseline.manifest.jurisdictions.includes(p.state)&&/^[A-Z0-9]{6}$/.test(p.ccn||"")&&/^\d{1,20}$/.test(p.report||""),"Invalid exact historical report identity");
 const [reports,providers]=await Promise.all([historicalReports(source,signal),directory(source,signal)]);if(epoch!==serial)return;
 const r=providers.find(x=>x.ccn===p.ccn&&x.state===p.state);need(r,"Exact historical provider not found");const x=reportRows(reports,r).find(x=>x.report_key===p.report);need(x,"Exact historical report not found; no substitute report shown");
 const period=x.period_begin+"/"+x.period_end,back=typeof p.return==="string"&&p.return.length<1000&&/^#(?:historical-reports|fiscal-evidence|compare|facility|facility-brief|organizations|commercial)(?:\?|$)/.test(p.return)?p.return:route("historical-reports",{source,state:r.state,ccn:r.ccn,period});
 app.append(link("Back to historical research",back),pagehead("Discover / exact historical report","Historical cost report "+x.report_key,r.name+" · "+sourceLabel(source)+" · "+r.state+" · "+r.ccn),panel("Report identity",facts([["Form",pin.form==="hospital"?"CMS-2552-10":"CMS-2540-10"],["Report key",x.report_key],["CCN",r.ccn],["Reported jurisdiction",r.state],["Fiscal period",x.period_begin+" to "+x.period_end],["Directory edition",r.release]]),provenance("CMS cost-report source",pin.official)),panel("Reported capacity measures",facts(pin.fields.map(f=>[historicalFieldLabels[f],historicalValue(x.measures[f])])),node("p","small","Historical selected FY2024 public measures only; no current capacity, occupancy, financial totals or physical property inference. Missing is not zero."),add(controls(),button("Export exact report",()=>csv("facilitysignal-historical-report.csv",historicalExportRows(source,[{provider:r,report:x}]))),link("Open provider dossier",route("facility",{source,state:r.state,ccn:r.ccn,return:location.hash}),"button secondary"),link("Find reports in the same fiscal period",route("historical-reports",{source,state:r.state,period}),"button secondary"),snfPublic()?link("Compare this report with peers",publicFiscalPeerLink(r,x),"button secondary"):null)));
 if(source==="nursing"&&snfFinancialActive()){let data;try{data=await snfFinancialReports(signal)}catch(e){signal.throwIfAborted()}if(epoch!==serial||signal.aborted)return;app.append(snfFinancialPanel(r,[x],data));if(snfPublic()){
   await addNursingStatement(app,[{provider:r,report:x}],signal,epoch);
   if(epoch===serial&&!signal.aborted)await appendReportFindings(r,x,signal,epoch,back)
  }}
 if(source==="hospital"&&snfPublic()){
  await addHospitalAmountPanel(app,[{provider:r,report:x}],signal,epoch);
  if(epoch===serial&&!signal.aborted)await appendHospitalPeriodSurveys(r,x,signal,epoch,back)
 }
}
async function appendHistoricalComparison(p,details,signal,epoch){
 for(const source of ["hospital","nursing"]){
  const group=details.filter(x=>x.saved.source===source);if(group.length<2)continue;
  const sec=panel("Same fiscal period — "+sourceLabel(source),node("p","loading","Resolving exact historical reports…"));app.append(sec);
  const heading="Same fiscal period — "+sourceLabel(source);
  const note=node("p","small","Compare exact shared fiscal dates within the same CMS form only. These historical reported measures are not current certified capacity or physical assets.");
  try{
   need(group.every(x=>x.record),"Selected provider unresolved");
   const reports=await historicalReports(source,signal);if(epoch!==serial)return;
   const by=group.map(x=>new Map(reportRows(reports,x.record).map(r=>[r.period_begin+"/"+r.period_end,r])));
   const common=[...by[0].keys()].filter(period=>by.every(m=>m.has(period))).sort().reverse();
   const param=source+"_period",requested=p[param]||"",selected=requested||common[0]||"";
   sec.replaceChildren(node("h2",null,heading),note);
   if(!common.length){sec.append(node("p","notice",by.some(m=>!m.size)?"At least one selected provider has no matched historical report. Missing is not zero.":"The selected providers have no exact fiscal period in common. Different periods are not compared."));continue}
   const valid=common.includes(selected);
   const picker=field("Shared fiscal period",param,valid?selected:"",[["","Choose a verified fiscal period"],...common.map(period=>[period,period.replace("/"," to ")])]);
   picker.querySelector("select").addEventListener("change",e=>{if(common.includes(e.target.value))set("compare",{...p,[param]:e.target.value})});
   sec.append(picker);
   if(!valid){sec.append(node("p","notice","Requested fiscal period is unavailable for these providers. No substitute period shown."));continue}
   const items=group.map((x,i)=>({provider:x.record,report:by[i].get(selected)})),pin=historicalPins[source];
   const expense=await publicExpense(source,signal,sec);if(epoch!==serial||signal.aborted)return;
   sec.append(table(["Provider","Report key","Fiscal period",...pin.fields.map(f=>historicalFieldLabels[f]),...expenseHeading(expense)],items.map(({provider:r,report:x})=>[providerLink(r),reportLink(r,x),selected.replace("/"," to "),...pin.fields.map(f=>historicalValue(x.measures[f])),...expenseCells(expense,r,x)])),add(controls(),button("Export "+sourceLabel(source)+" fiscal-period comparison",()=>csv("facilitysignal-"+pin.form+"-fiscal-period.csv",historicalExportRows(source,items,expense)))));
   if(source==="hospital"&&snfPublic())await addHospitalAmountPanel(sec,items,signal,epoch);
   if(source==="nursing"&&snfPublic())await addNursingStatement(sec,items,signal,epoch);
  }catch(e){if(epoch!==serial||signal.aborted)return;sec.replaceChildren(node("h2",null,heading),node("p","notice","Historical comparison unavailable or ambiguous. No substitute values shown."))}
 }
}
function fiscalRegulatorySummary(source,report,payload){
 const blank=status=>({status,counts:source==="hospital"?[null,null,null,null]:[null,null],latest:null});
 if(source==="hospital"){
  if(!payload.record)return blank("no_retained_source_record");
  const rows=periodSurveyRows(payload.record,report);
  if(rows===null)return blank("ambiguous_directory_association");
  const group=hospitalReportedSurveyGroups(rows),memos=rows.filter(row=>row[7]==="memo").length;
  const sorted=rows.slice().sort((a,b)=>b[2].localeCompare(a[2])||a[0]-b[0]);
  const latest=sorted.length?{date:sorted[0][2],ordinal:sorted[0][0],kind:sorted[0][7]}:null;
  return {status:rows.length?"rows_in_period":"no_rows_in_period",counts:[group.groups.length,rows.length-memos,memos,group.ungrouped],latest}
 }
 need(source==="nursing","Unsupported fiscal regulatory form");
 const rows=nursingPeriodRows(payload.records,report),health=rows.filter(x=>x.family==="health_citations").length;
 return {status:rows.length?"rows_in_period":"no_rows_in_period",counts:[health,rows.length-health],
  latest:rows.length?{date:rows[0].row[0],family:rows[0].family,position:rows[0].position,tag:rows[0].row[2]}:null}
}
function fiscalRegulatoryHref(r,x,v,back){
 if(!v)return "";
 return r.source==="hospital"?route("hospital-finding",{state:r.state,ccn:r.ccn,ordinal:v.ordinal,fiscal_report:x.report_key,fiscal_return:back})
  :route("nursing-finding",{state:r.state,ccn:r.ccn,edition:r.release,pack:nursingRegulatoryPin,family:v.family,position:v.position,fiscal_report:x.report_key,fiscal_return:back})
}
const fiscalRegulatoryStatuses={
 rows_in_period:"Rows in this edition",no_rows_in_period:"No dated rows in this edition",no_retained_source_record:"No retained source record",
 ambiguous_directory_association:"Directory match ambiguous",unavailable:"Source not verified"
};
async function publicFiscalRegulatoryPanel(items,source,signal,epoch,routeHash){
 const hospital=source==="hospital",header=hospital?["Reported survey keys","Tag rows","Memo rows","Rows without a full key"]:["Health citation rows","Fire and emergency citation rows"];
 const edition=hospital?"CMS QCOR Hospital 2567 · captured November 25, 2026":"CMS nursing home health and fire citations · October 28, 2026 edition";
 const pin=hospital?hospitalQcorPin:nursingRegulatoryPin;
 const sec=panel("Regulatory evidence during these fiscal dates",
  node("p","small",edition+". Matched only by exact CCN, reported state and survey date. These observations do not explain expenses, count distinct inspections or establish current compliance. The regulatory edition is shown separately from the pinned financial comparison."),
  node("p","loading","Checking each provider’s retained evidence…"));sec.id="public-fiscal-regulatory";app.append(sec);
 const results=await Promise.all(items.map(async ({provider:r,report:x})=>{
  try{const data=hospital?await hospitalQcor(r.ccn,r.state,signal):await loadNursingRegulatory(r,signal);return fiscalRegulatorySummary(source,x,data)}
  catch(e){return {status:"unavailable",counts:header.map(()=>null),latest:null}}
 }));
 if(signal.aborted||epoch!==serial)return;
 sec.querySelector(".loading").remove();
 const absolute=href=>href?new URL(href,location.origin+location.pathname).href:"";
 const tableRows=items.map(({provider:r,report:x},i)=>{
  const p=results[i],v=p.latest,href=fiscalRegulatoryHref(r,x,v,routeHash);
  const label=v?(hospital?(v.kind==="memo"?"Memo row ":"Tag row ")+v.ordinal:(v.family==="health_citations"?"Health ":"Fire ")+(v.tag||"citation")+" · row "+v.position)+" · "+v.date:"";
  return [providerLink(r),reportLink(r,x),fiscalRegulatoryStatuses[p.status],...p.counts.map(v=>v===null?"Not established":n(v)),href?link(label,href):"No in-period row available"]
 });
 sec.append(namedTable("public-fiscal-regulatory-rows","Regulatory evidence by report",["Provider","Fiscal report","Retained evidence",...header,"Latest exact dated row"],tableRows),
  button("Export fiscal-period regulatory context CSV",()=>csv("facilitysignal-"+source+"-fiscal-regulatory-context.csv",[
   ["source","ccn","state","report_key","period_begin","period_end","fiscal_cohort_sha256","regulatory_edition","regulatory_manifest_sha256","retained_evidence_state",...header,"latest_source_date","latest_exact_row","exact_report_url","association"],
   ...items.map(({provider:r,report:x},i)=>{
    const p=results[i],a=route("historical-report",{source,state:r.state,ccn:r.ccn,report:x.report_key,return:routeHash});
    return [source,r.ccn,r.state,x.report_key,x.period_begin,x.period_end,historicalPins[source].payload,edition,pin,p.status,...p.counts,p.latest?.date||"",absolute(fiscalRegulatoryHref(r,x,p.latest,routeHash)),absolute(a),"Exact CCN, state and date overlap only; no expense attribution or current compliance."]
   })
  ]),"secondary"));
 sec.dataset.ready="true";
}

function publicFiscalEdition(source){
 need(Object.hasOwn(historicalPins,source),"Unsupported public fiscal form");
 const statement=source==="hospital"?hospitalFiscalPin.sha+"."+hospitalDetailPin.sha:nursingStatementPin.sha;
 return historicalPins[source].payload+"."+statement;
}
function publicFiscalSelection(query){
 const keys=["source","edition","reports"],source=query.get("source"),packed=query.get("reports")||"";
 need([...query.keys()].length===3&&keys.every(k=>query.getAll(k).length===1)&&Object.hasOwn(historicalPins,source)&&packed.length<=124,"Invalid exact fiscal comparison link");
 need(query.get("edition")===publicFiscalEdition(source),"This edition of the fiscal comparison is not available. No substitute edition selected.");
 const refs=packed.split("|").map(raw=>{
  const m=/^([A-Z]{2}):([A-Z0-9]{6}):(\d{1,20})$/.exec(raw);
  need(m&&baseline.manifest.jurisdictions.includes(m[1]),"Invalid exact fiscal report identity");
  return {state:m[1],ccn:m[2],id:m[3]};
 });
 need(refs.length>=2&&refs.length<=4&&new Set(refs.map(x=>x.ccn)).size===refs.length&&new Set(refs.map(x=>x.id)).size===refs.length,"Choose two to four distinct exact provider reports");
 return {source,refs};
}
function publicFiscalItems(selection,reports,providers){
 const byProvider=new Map(providers.map(r=>[evidenceKey(r),r]));
 const items=selection.refs.map(ref=>{
  const provider=byProvider.get(evidenceKey(ref));
  need(provider?.source===selection.source,"Exact fiscal provider not found. No substitute selected.");
  const report=reportRows(reports,provider).find(x=>x.report_key===ref.id);
  need(report&&report.ccn===ref.ccn&&report.state===ref.state,"Exact fiscal report not found. No substitute selected.");
  return {provider,report};
 });
 need(nursingSharedPeriod(items),"Different fiscal periods are not compared. No substitute period selected.");
 return items;
}
function publicFiscalLink(items,source){
 need(nursingSharedPeriod(items)&&items.every(({provider:r,report:x})=>r.source===source&&r.state===x.state&&r.ccn===x.ccn),"Choose two to four exact reports with identical fiscal dates");
 return route("fiscal-evidence",{source,edition:publicFiscalEdition(source),reports:items.map(({provider:r,report:x})=>r.state+":"+r.ccn+":"+x.report_key).join("|")});
}
function publicFiscalShareButton(picked,source){
 const btn=button("Open shareable fiscal comparison",()=>{
  const hash=publicFiscalLink(picked(),source);location.hash=hash;
 },"secondary");
 btn.disabled=true;return btn;
}
async function publicFiscalEvidence(signal,epoch,routeHash){
 need(snfPublic(),"Public fiscal comparison is only available in the published product");
 const q=new URLSearchParams(routeHash.slice(routeHash.indexOf("?")+1)),selection=publicFiscalSelection(q),source=selection.source;
 const [reports,providers]=await Promise.all([historicalReports(source,signal),directory(source,signal)]);
 if(epoch!==serial||signal.aborted)return;
 const items=publicFiscalItems(selection,reports,providers),period=nursingSharedPeriod(items),pin=historicalPins[source];
 const form=source==="hospital"?"CMS-2552-10":"CMS-2540-10";
 const address=node("input");address.readOnly=true;address.type="url";address.value=new URL(publicFiscalLink(items,source),location.origin+location.pathname).href;
 const holder=node("label","fiscal-share-address","Exact public comparison link");holder.append(address);
 const feedback=node("p","small","Anyone with this link can reopen these public reports. It does not save anything to a portfolio.");feedback.setAttribute("role","status");
 const share=button("Copy exact comparison link",async()=>{
  try{await navigator.clipboard.writeText(address.value);feedback.textContent="Exact public comparison link copied."}
  catch{address.select();feedback.textContent="The link is selected. Copy it using your browser or keyboard."}
 },"secondary");
 app.append(pagehead("Compare / exact historical evidence","Public fiscal comparison",sourceLabel(source)+" · "+form+" · "+period.replace("/"," to ")),
  panel("Exact reports",node("p","small","These are historical amounts for the named reporting complexes and the identical fiscal dates shown. Missing is not zero. This comparison does not establish current costs, compliance, property values, or equivalent services."),
   namedTable("public-fiscal-exact-reports","Reports in this comparison",["Provider","Report key","Exact fiscal dates",...pin.fields.map(f=>historicalFieldLabels[f])],
    items.map(({provider:r,report:x})=>[providerLink(r),reportLink(r,x),period.replace("/"," to "),...pin.fields.map(f=>historicalValue(x.measures[f]))])),
   add(controls(),button("Export exact comparison reports CSV",()=>csv("facilitysignal-"+pin.form+"-public-fiscal-reports.csv",historicalExportRows(source,items)),"secondary"),
    link("Compare the first report with other peers",publicFiscalPeerLink(items[0].provider,items[0].report),"button secondary"))),
  panel("Share this comparison",holder,add(controls(),share),feedback));
 if(source==="hospital")await addHospitalAmountPanel(app,items,signal,epoch);
 else await addNursingStatement(app,items,signal,epoch);
 if(epoch===serial&&!signal.aborted)await publicFiscalRegulatoryPanel(items,source,signal,epoch,routeHash);
}


function publicFiscalPeerLink(r,x){
 return route("historical-reports",{source:r.source,state:r.state,period:x.period_begin+"/"+x.period_end,peer:r.state+":"+r.ccn+":"+x.report_key});
}
function publicFiscalPeerAnchor(params,source,period,all){
 if(!params.has("peer"))return null;
 need(snfPublic()&&["peer","source","period"].every(k=>params.getAll(k).length===1)&&
  !["finance","snf_cost","cost_state","amount_state","at_least"].some(k=>params.has(k))&&!!period&&params.get("period")===period&&params.get("source")===source,
  "Invalid exact comparison anchor. No different report was substituted.");
 const fields=/^([A-Z]{2}):([A-Z0-9]{6}):(\d{1,20})$/.exec(params.get("peer")||"");
 need(fields,"Invalid exact comparison anchor. No different report was substituted.");
 const [,state,ccn,id]=fields,matches=all.filter(({provider:r,report:x})=>r.source===source&&r.state===state&&r.ccn===ccn&&
  x.state===state&&x.ccn===ccn&&x.report_key===id&&x.period_begin+"/"+x.period_end===period);
 need(matches.length===1,"Exact comparison anchor was not found for this form and fiscal period. No different report was substituted.");
 return matches[0];
}
function publicFiscalPeerSelection(subset,selected,anchor){
 const items=subset.filter(({provider:r,report:x})=>selected.has(x.report_key)&&(!anchor||r.ccn!==anchor.provider.ccn));
 return anchor?[anchor,...items]:items;
}
function publicFiscalPeerControls(subset,source,anchor,clear){
 const selected=new Set(),items=()=>publicFiscalPeerSelection(subset,selected,anchor),btn=publicFiscalShareButton(items,source);
 const feedback=node("p","small");feedback.setAttribute("role","status");
 const sync=()=>{
  const current=items(),shared=nursingSharedPeriod(current);btn.disabled=!shared;
  feedback.textContent=current.length+" selected. "+(shared?"Exact fiscal period "+shared.replace("/"," to ")+". Open the shareable comparison without saving to a portfolio.":"Choose two to four different providers with identical fiscal dates.");
 };
 const checkbox=(r,x)=>{
  if(anchor&&r.ccn===anchor.provider.ccn)return node("span","small",x.report_key===anchor.report.report_key?"Pinned report":"Same provider");
  const c=node("input");c.type="checkbox";c.setAttribute("aria-label","Select "+r.name+" report "+x.report_key);
  c.addEventListener("change",()=>{if(c.checked)selected.add(x.report_key);else selected.delete(x.report_key);sync()});
  return c;
 };
 sync();
 const prefix=anchor?"Pinned: "+anchor.provider.name+" · "+anchor.provider.state+" "+anchor.provider.ccn+" · report "+anchor.report.report_key+". The pinned report stays selected across pages. ":"";
 return {checkbox,panel:panel("Compare exact public reports",node("p","small",prefix+"Choose other reports on this page. Paging or changing filters clears the other checkboxes."),add(controls(),btn,anchor?link("Clear pinned report",clear,"button secondary"):null),feedback)};
}

async function historicalResearch(p,signal,epoch,routeHash){
 const source=p.source||"hospital",period=p.period||"",state=p.state||"",ccn=String(p.ccn||"").trim().toUpperCase(),q=String(p.q||"").trim(),reported=p.reported||"all",min=p.min||"";
 need(Object.hasOwn(historicalPins,source)&&(!state||baseline.manifest.jurisdictions.includes(state))&&(!ccn||/^[A-Z0-9]{6}$/.test(ccn))&&q.length<=100&&["all","numeric","missing"].includes(reported),"Invalid report search");
 need(!min||/^\d{1,7}$/.test(min)&&Number(min)<=1000000&&reported!=="missing","Invalid available-bed minimum");
 app.append(pagehead("Discover / historical cost-report evidence","Research historical reports","Browse exact FY2024 selected public hospital and skilled nursing reports. Form, report key and fiscal period remain separate. No aggregation of noncomparable reporting periods or current certified capacity."));
 const [reports,providers]=await Promise.all([historicalReports(source,signal),directory(source,signal)]);if(epoch!==serial)return;
 const rows=[];for(const r of providers)for(const x of reportRows(reports,r))rows.push({provider:r,report:x});
 const periods=[...new Set(rows.map(x=>x.report.period_begin+"/"+x.report.period_end))].sort();need(!period||periods.includes(period),"Requested fiscal period not present in the selected form");
 const raw=new URLSearchParams(routeHash.slice(routeHash.indexOf("?")+1)),anchor=publicFiscalPeerAnchor(raw,source,period,rows);
 if(p.snf_cost||p.cost_state){
  need(snfPublic()&&source==="nursing"&&p.snf_cost,"Exact nursing expense research requires the published product");
  return researchNursingCosts(p,rows,periods,signal,epoch)
 }
 if(p.finance||p.amount_state||p.at_least){
  need(snfPublic()&&p.finance,"Exact hospital financial research requires the published product");
  return fiscalSearch(p,rows,periods,signal,epoch)
 }
 const category=field("Cost-report form","source",source,[["hospital","Hospital"],["nursing","Skilled nursing"]]),date=field("Exact fiscal period","period",period,[["","All periods (individual reports)"],...periods.map(p=>[p,p.replace("/"," to ")])]);const minField=field("Minimum available beds","min",min);const mi=minField.querySelector("input");mi.type="number";mi.min="0";mi.max="1000000";mi.step="1";
 category.querySelector("select").addEventListener("change",e=>set("historical-reports",{source:e.target.value,state,ccn,q}));
 const form=add(node("form","search-form"),add(node("div","filterbar"),field("Provider name","q",q),category,field("Reported jurisdiction","state",state,stateOpts()),node("button",null,"Search")),add(node("div","advanced-grid"),field("Exact CMS CCN","ccn",ccn),date,field("Capacity evidence","reported",reported,[["all","Any reported state"],["numeric","Numeric reported"],["missing","Not reported"]]),minField),node("p","small","These reports are not an inventory of current capacity or a complete financial statement."),link("Reset report filters",route("historical-reports",{source})));
 if(anchor){date.querySelector("select").disabled=true;for(const [name,value] of [["peer",p.peer],["period",period]]){const h=node("input");h.type="hidden";h.name=name;h.value=value;form.append(h)}}
 form.addEventListener("submit",e=>{e.preventDefault();set("historical-reports",Object.fromEntries(new FormData(form)))});app.append(panel("Report research filters",form));
 if(source==="hospital"&&snfPublic())form.append(add(controls(),link("Research hospital costs and property balances",route("historical-reports",{source,finance:"maintenance",ccn,state,q,period}),"button secondary"),link("Research hospital income and expenses",route("historical-reports",{source,finance:"net_income",ccn,state,q,period}),"button secondary")));
 if(source==="nursing"&&snfPublic())form.append(add(controls(),link("Research nursing costs and property expenses",route("historical-reports",{source,snf_cost:"plant",ccn,state,q,period}),"button secondary")));
 const expense=await publicExpense(source,signal,form);if(epoch!==serial||signal.aborted)return;
 const mode=p.contract_labor||"all",minimum=p.contract_min||"";
 need(["all","reported","missing"].includes(mode)&&(!minimum||(/^\d{1,15}$/.test(minimum)&&mode!=="missing")),"Invalid contract expense filter");
 if(!expense&&(mode!=="all"||minimum)){form.append(node("p","notice","This expense filter requires verified nursing reports. No substitute results shown."));return}
 if(expense){
  const threshold=field("Minimum contract expense (USD)","contract_min",minimum);
  const amount=threshold.querySelector("input");amount.type="number";amount.min="0";amount.step="1";amount.max="999999999999999";
  const status=field("Contract personnel expense","contract_labor",mode,[["all","All reports"],["reported","Reported amount"],["missing","Not reported"]]);
  const toggle=()=>{amount.disabled=status.querySelector("select").value==="missing";if(amount.disabled)amount.value=""};
  status.querySelector("select").addEventListener("change",toggle);toggle();
  form.querySelector(".advanced-grid").append(status,threshold);
 }
 const hits=rows.filter(({provider:r,report:x})=>{
  if(expense){const v=snfFinancialRow(expense,r,x).contract_labor_usd;if((mode==="missing"&&v!==null)||(mode==="reported"&&v===null)||(minimum&&(v===null||v<Number(minimum))))return false}
  const v=x.measures.available_beds_at_period_end;return (!state||r.state===state)&&(!ccn||r.ccn===ccn)&&(!q||r.name.toLowerCase().includes(q.toLowerCase()))&&(!period||x.period_begin+"/"+x.period_end===period)&&(reported==="all"||reported==="numeric"&&v!==null||reported==="missing"&&v===null)&&(!min||v!==null&&v>=Number(min))}).sort((a,b)=>a.provider.name.localeCompare(b.provider.name)||b.report.period_begin.localeCompare(a.report.period_begin)||a.report.report_key.localeCompare(b.report.report_key));
 const limit=25,page=Math.max(1,Math.min(Math.ceil(hits.length/limit)||1,/^\d{1,5}$/.test(p.page||"")?Number(p.page):1)),subset=hits.slice((page-1)*limit,page*limit),pin=historicalPins[source],labels=source==="nursing"?["Available beds at period end","Available bed days"]:["Available beds at period end"];
 const result=panel(n(hits.length)+" matching historical reports",facts([["Matched source records",n(new Set(hits.map(x=>key(x.provider))).size)],["Reports with numeric beds",n(hits.filter(x=>x.report.measures.available_beds_at_period_end!==null).length)]]),add(controls(),button("Export matching reports",()=>csv("facilitysignal-historical-reports.csv",[["Form","CCN","State","Provider","Report key","Period begin","Period end",...labels,...expenseExportHeaders(expense)],...hits.map(({provider:r,report:x})=>[pin.form,r.ccn,r.state,r.name,x.report_key,x.period_begin,x.period_end,...pin.fields.map(f=>x.measures[f]),...expenseExport(expense,r,x)])])),link("Open portfolio",route("portfolio"),"button secondary")));
 const peer=snfPublic()&&(hits.length||anchor)?publicFiscalPeerControls(subset,source,anchor,route("historical-reports",{...p,peer:null,page:null})):null;
 if(peer)result.append(peer.panel);
 if(hits.length)result.append(table([...(peer?["Compare"]:[]),"Provider","Report key","Fiscal period",...labels,...expenseHeading(expense)],subset.map(({provider:r,report:x})=>[...(peer?[peer.checkbox(r,x)]:[]),providerLink(r),reportLink(r,x),x.period_begin+" to "+x.period_end,...pin.fields.map(f=>x.measures[f]===null?"Not reported":n(x.measures[f])),...expenseCells(expense,r,x)])));else result.append(node("p","notice","No matching historical reports."));
 const pager=add(node("div","pager"),node("span","page-count","Page "+page+" of "+Math.max(1,Math.ceil(hits.length/limit))));if(page>1)pager.append(link("Previous",route("historical-reports",{...p,page:page-1}),"button secondary"));if(page*limit<hits.length)pager.append(link("Next",route("historical-reports",{...p,page:page+1}),"button secondary"));result.append(pager);app.append(result)
}
// Native regulatory, regional and commercial research. Only existing, qualified public projections.
const cyclePin={payload:"7013f208cc98eee164bb67e52b53289012a8a9b004407fda88c5ced255dca5d8",dataset:"tbry-pc2d",release:"2026-10-28",processing:"2026-10-01",cycle:1,field:"Total Number of Fire Safety Deficiencies",source:"2aefb25a631161fc060af82bd3fa10923356e08b93d8521f4061051e8271f687",rows:14686,missing:3,zero:2506,positive:12177};
async function cycleEvidence(signal){
 const p=cyclePin,[rows,d]=await Promise.all([directory("nursing",signal),exact("nursing-cycle1-fire-summary.json",p.payload,signal)]);
 const ids=new Map(rows.map(r=>[r.ccn,r]));need(ids.size===p.rows,"Survey directory identity collision");
 need(exactObjectKeys(d,["format_version","dataset","release","processing_date","cycle","field","source_sha256","public_nursing_sha256","records"])&&d.format_version===1&&d.dataset===p.dataset&&d.release===p.release&&d.processing_date===p.processing&&d.cycle===p.cycle&&d.field===p.field&&d.source_sha256===p.source&&d.public_nursing_sha256===sourcePins.nursing[3]&&d.records&&typeof d.records==="object"&&!Array.isArray(d.records)&&Object.keys(d.records).length===p.rows,"Survey summary lineage mismatch");
 const by=new Map(),counts={missing:0,zero:0,positive:0};for(const [id,value] of Object.entries(d.records)){
  const r=ids.get(id);need(r&&(value===null||Number.isSafeInteger(value)&&value>=0),"Invalid survey observation");by.set(evidenceKey(r),value);counts[value===null?"missing":value===0?"zero":"positive"]++
 }
 need(by.size===p.rows&&counts.missing===p.missing&&counts.zero===p.zero&&counts.positive===p.positive,"Survey count-state totals mismatch");return by
}
const cycleState=v=>v===null?"Count not reported":v===0?"Reported zero":"Reported positive";
const cycleDisplay=v=>v===null?"Count not reported":v===0?"0 (reported zero)":n(v);
const historicalGroupValue=(by,r)=>by.has(evidenceKey(r))?by.get(evidenceKey(r)):null;
const groupStatus=v=>v===null?"No matching historical group":"Matched historical group";
const groupDisplay=v=>v===null?"No matching group":n(v);
async function appendSurveySummary(grid,r,signal,epoch){
 if(r.source!=="nursing")return;
 const sec=panel("Fire safety survey summary — cycle 1",node("p","loading","Checking the exact dated survey summary…"));sec.id="nursing-cycle1-fire-summary";grid.append(sec);
 try{const by=await cycleEvidence(signal);if(epoch!==serial)return;need(by.has(evidenceKey(r)),"Survey source record missing");const v=by.get(evidenceKey(r));
 sec.replaceChildren(node("h2",null,"Fire safety survey summary — cycle 1"),facts([["Reported fire safety deficiencies",cycleDisplay(v)],["Publisher release",cyclePin.release],["Processing date",cyclePin.processing],["Survey cycle",1]]),node("p","small","Cycle 1 is the newest cycle in this retained edition, not a common survey date. Separate from historical multi-cycle citation counts. Neither establishes current compliance."),node("small",null,"CMS Survey Summary · "+cyclePin.dataset+" · "+cyclePin.field),link("Investigate regulatory evidence",route("regulatory",{state:r.state,q:r.ccn})))
 }catch(e){if(epoch!==serial)return;sec.replaceChildren(node("h2",null,"Fire safety survey summary — cycle 1"),node("p","notice","Qualified survey summary unavailable; no count or compliance status inferred."))}
}
function numberField(label,name,value,min=0,max=1000000){const w=field(label,name,value),c=w.querySelector("input");c.type="number";c.min=String(min);c.max=String(max);c.step="1";return w}
function boundedInteger(v,min,max){need(v===""||/^\d{1,7}$/.test(v)&&Number(v)>=min&&Number(v)<=max,"Invalid numeric filter");return v===""?null:Number(v)}
function regulatoryComparisonReturn(value){
 if(typeof value!=="string"||value.length>2048||!/^#regulatory(?:\?[^#]*)?$/.test(value))return "";
 const raw=new URLSearchParams(value.split("?").slice(1).join("?")),allowed=new Set(["state","q","cycle","scope","min_cycle","min_health","min_fire","page"]);
 const entries=[...raw],k=new Set();for(const [name,v] of entries){if(!allowed.has(name)||k.has(name)||/[\u0000-\u001f\u007f]/.test(v))return "";k.add(name)}
 const p=Object.fromEntries(entries),q=p.q??"";
 if(q.length>100||p.state&&!baseline.manifest.jurisdictions.includes(p.state)||p.scope&&!["all","portfolio"].includes(p.scope)||p.cycle&&!["all","numeric","zero","positive","missing"].includes(p.cycle)||p.page&&!/^[1-9]\d{0,4}$/.test(p.page))return "";
 try{const a=boundedInteger(p.min_cycle??"",0,1000000);boundedInteger(p.min_health??"",1,healthPin.rows);boundedInteger(p.min_fire??"",1,firePin.rows);if(a!==null&&p.cycle==="missing")return ""}catch{return ""}
 return route("regulatory",p)
}
function selectedNursingComparison(rows,selected,returnHash){
 const back=regulatoryComparisonReturn(returnHash),picked=rows.filter(r=>selected.has(key(r)));
 need(back&&picked.length===selected.size&&picked.length>=2&&picked.length<=4&&picked.every(r=>r.source==="nursing"&&/^[A-Z0-9]{6}$/.test(r.ccn)&&baseline.manifest.jurisdictions.includes(r.state))&&new Set(picked.map(key)).size===picked.length,"Select two to four exact nursing records from this page");
 return {picked,params:{records:picked.map(key).join("|"),regulatory_return:back,portfolio_source:"nursing"}}
}
function researchTable(view,p,rows,columns,displayRow,exportHeader,exportRow,filename){
 const limit=25,page=Math.max(1,Math.min(Math.ceil(rows.length/limit)||1,/^\d{1,5}$/.test(p.page||"")?Number(p.page):1)),subset=rows.slice((page-1)*limit,page*limit),selected=new Set(),status=node("p","small","Select records on this page, or save the complete matching scope if it fits the 100-record portfolio limit.");status.setAttribute("role","status");
 const save=button("Save selected",()=>{try{status.textContent=n(saveRows(subset.filter(r=>selected.has(key(r)))))+" new records saved."}catch(e){status.textContent=e.message}});save.disabled=true;
 const saveAll=button("Save matching records",()=>{try{status.textContent=n(saveRows(rows))+" new records saved."}catch(e){status.textContent=e.message}},"secondary");saveAll.disabled=!rows.length;
 const exportAll=button("Export matching evidence",()=>csv(filename,[exportHeader,...rows.map(exportRow)]),"secondary");exportAll.disabled=!rows.length;
 const compareSelected=view==="regulatory"?button("Save & compare selected nursing records",()=>{try{
  const {picked,params}=selectedNursingComparison(subset,selected,route("regulatory",{...p,page:page===1?"":page}));
  saveRows(picked);set("compare",params);
 }catch(e){status.textContent=e.message}},"secondary"):null;
 if(compareSelected)compareSelected.disabled=true;
 const result=panel(n(rows.length)+" matching source records",add(controls(),save,saveAll,exportAll,link("Open portfolio",route("portfolio"),"button secondary"),compareSelected),status);
 if(rows.length)result.append(table(["Select","Provider","Reported location",...columns],subset.map(r=>{const c=node("input");c.type="checkbox";c.setAttribute("aria-label","Select "+r.name+" "+r.ccn);c.addEventListener("change",()=>{if(c.checked)selected.add(key(r));else selected.delete(key(r));save.disabled=!selected.size;if(compareSelected)compareSelected.disabled=selected.size<2||selected.size>4;status.textContent=n(selected.size)+" selected"});return [c,providerLink(r),[r.city,r.state].filter(Boolean).join(", "),...displayRow(r)]})));else result.append(node("p","notice","No matching source records."));
 const pager=add(node("div","pager"),node("span","page-count","Page "+page+" of "+Math.max(1,Math.ceil(rows.length/limit))));if(page>1)pager.append(link("Previous",route(view,{...p,page:page-1}),"button secondary"));if(page*limit<rows.length)pager.append(link("Next",route(view,{...p,page:page+1}),"button secondary"));result.append(pager);return result
}
async function regulatoryResearch(p,signal,epoch){
 const state=p.state||"",q=String(p.q||"").trim(),cycle=p.cycle||"all",scope=p.scope||"all",cm=p.min_cycle||"",hm=p.min_health||"",fm=p.min_fire||"";
 need((!state||baseline.manifest.jurisdictions.includes(state))&&q.length<=100&&["all","numeric","zero","positive","missing"].includes(cycle)&&["all","portfolio"].includes(scope),"Invalid regulatory filter");
 const minCycle=boundedInteger(cm,0,1000000),minHealth=boundedInteger(hm,1,healthPin.rows),minFire=boundedInteger(fm,1,firePin.rows);need(minCycle===null||cycle!=="missing","A numeric minimum cannot include missing cycle counts");
 app.append(pagehead("Discover / regulatory evidence","Nursing regulatory research","Investigate historical health and fire citation groups alongside the separate dated fire survey summary. Counts are not current outstanding violations, incidents or a compliance score."));
 const form=add(node("form","search-form"),add(node("div","filterbar"),field("Provider name or exact CCN","q",q),field("Reported jurisdiction","state",state,stateOpts()),field("Research scope","scope",scope,[["all","All nursing source records"],["portfolio","Saved nursing records"]]),node("button",null,"Search")),add(node("div","advanced-grid"),field("Cycle 1 count evidence","cycle",cycle,[["all","All count states"],["numeric","Numeric reported"],["zero","Reported zero"],["positive","Reported positive"],["missing","Count not reported"]]),numberField("Minimum cycle 1 count","min_cycle",cm),numberField("Minimum historical health rows","min_health",hm,1,healthPin.rows),numberField("Minimum historical fire rows","min_fire",fm,1,firePin.rows)),node("p","small","All conditions use AND logic; unmatched historical groups never satisfy numeric thresholds."),link("Reset regulatory filters",route("regulatory")));
 form.addEventListener("submit",e=>{e.preventDefault();set("regulatory",Object.fromEntries(new FormData(form)))});app.append(panel("Historical regulatory filters",form,link("Search hospital QCOR regulatory records",route("hospital-regulatory"),"button secondary")));
 const [dir,health,fire,survey]=await Promise.all([directory("nursing",signal),healthGroups(signal),fireGroups(signal),cycleEvidence(signal)]);if(epoch!==serial)return;
 const savedRows=scope==="portfolio"?saved().filter(r=>r.source==="nursing"):[],selection=new Set(savedRows.map(key)),exactIds=new Set(dir.map(key));
 const rows=dir.filter(r=>{const cv=survey.get(evidenceKey(r)),h=historicalGroupValue(health,r),f=historicalGroupValue(fire,r);return (!state||r.state===state)&&(!q||r.ccn.toLowerCase()===q.toLowerCase()||r.name.toLowerCase().includes(q.toLowerCase()))&&(scope!=="portfolio"||selection.has(key(r)))&&(cycle==="all"||cycle==="numeric"&&cv!==null||cycle==="zero"&&cv===0||cycle==="positive"&&cv!==null&&cv>0||cycle==="missing"&&cv===null)&&(minCycle===null||cv!==null&&cv>=minCycle)&&(minHealth===null||h!==null&&h>=minHealth)&&(minFire===null||f!==null&&f>=minFire)}).sort((a,b)=>a.name.localeCompare(b.name)||key(a).localeCompare(key(b)));
 const h=rows.map(r=>historicalGroupValue(health,r)),f=rows.map(r=>historicalGroupValue(fire,r)),c=rows.map(r=>survey.get(evidenceKey(r)));
 if(scope==="portfolio"){const unresolved=savedRows.filter(r=>!exactIds.has(key(r))).length;app.append(node("p","notice",n(savedRows.length)+" saved nursing source records; "+n(unresolved)+" unresolved in the pinned directory before filters."))}
 app.append(panel("Evidence coverage in the matching scope",table(["Evidence","Numeric / matched records","Unknown or missing","Reported total"],[["Historical health citation rows",n(h.filter(v=>v!==null).length),n(h.filter(v=>v===null).length),h.some(v=>v!==null)?n(h.reduce((s,v)=>s+(v??0),0)):"Unavailable"],["Historical fire citation rows",n(f.filter(v=>v!==null).length),n(f.filter(v=>v===null).length),f.some(v=>v!==null)?n(f.reduce((s,v)=>s+(v??0),0)):"Unavailable"],["Cycle 1 fire safety deficiencies",n(c.filter(v=>v!==null).length),n(c.filter(v=>v===null).length),c.some(v=>v!==null)?n(c.reduce((s,v)=>s+(v??0),0)):"Unavailable"]]),facts([["Cycle 1 reported zero",n(c.filter(v=>v===0).length)],["Cycle 1 reported positive",n(c.filter(v=>v!==null&&v>0).length)],["Cycle 1 not reported",n(c.filter(v=>v===null).length)],["Survey processing date",cyclePin.processing]]),node("small",null,"All source editions: October 28, 2026. Do not add the three measures together.")));
 app.append(researchTable("regulatory",{state,q,cycle,scope,min_cycle:cm,min_health:hm,min_fire:fm,page:p.page},rows,["Health citation rows","Fire citation rows","Cycle 1 fire deficiencies"],r=>[groupDisplay(historicalGroupValue(health,r)),groupDisplay(historicalGroupValue(fire,r)),cycleDisplay(survey.get(evidenceKey(r)))],["Source","CCN","State","Provider","Directory release","Health citation rows","Health evidence","Health release","Fire citation rows","Fire evidence","Fire release","Cycle 1 deficiencies","Cycle evidence","Survey release","Processing date"],r=>{const h=historicalGroupValue(health,r),f=historicalGroupValue(fire,r),c=survey.get(evidenceKey(r));return [r.source,r.ccn,r.state,r.name,r.release,h,groupStatus(h),healthPin.release,f,groupStatus(f),firePin.release,c,cycleState(c),cyclePin.release,cyclePin.processing]},"facilitysignal-regulatory-evidence.csv"));
}
const countyPin={payload:"0b765490a5f106b66920c58a4de3a923441ff686f32b82c0ec097b31f06e117c",attributes:"3410c2974a744faf88f3efffd5e707ab00617ad5834b44e929860a6a8cf7baea",edition:"December 2025 (v1.20)",counties:3232,hazards:19};
async function countyEvidence(signal){
 const p=countyPin,d=await exact("fema-county-reference.json",p.payload,signal);
 need(d.version===1&&d.scope==="public FEMA county planning ratings only; no facility or property attribution"&&d.edition===p.edition&&d.source?.attributes_sha256===p.attributes&&typeof d.source.attribution==="string"&&Array.isArray(d.counties)&&d.counties.length===p.counties&&Array.isArray(d.hazards)&&d.hazards.length===p.hazards&&d.hazards.every(x=>Array.isArray(x)&&x.length===2&&typeof x[0]==="string"&&typeof x[1]==="string")&&new Set(d.hazards.map(x=>x[0])).size===p.hazards&&typeof d.rating_alphabet==="string"&&Array.isArray(d.rating_literals)&&d.rating_alphabet.length===d.rating_literals.length&&new Set(d.rating_alphabet).size===d.rating_alphabet.length&&d.rating_literals[0]===null&&d.rating_literals.every(x=>x===null||typeof x==="string"),"County reference scope mismatch");
 const ids=new Set();for(const r of d.counties){need(Array.isArray(r)&&r.length===5&&/^\d{5}$/.test(r[0])&&!ids.has(r[0])&&baseline.manifest.jurisdictions.includes(r[1])&&typeof r[2]==="string"&&r[2].length<=100&&(r[3]===null||typeof r[3]==="string")&&typeof r[4]==="string"&&r[4].length===p.hazards&&[...r[4]].every(c=>d.rating_alphabet.includes(c)),"County reference row mismatch");ids.add(r[0])}
 return d
}
const countyLiteral=(d,c)=>{const v=d.rating_literals[d.rating_alphabet.indexOf(c)];return v===null?"Not reported (null)":v===""?"Not reported (blank)":v};
async function countyResearch(p,signal,epoch){
 const d=await countyEvidence(signal);if(epoch!==serial)return;
 const state=p.state||"",hazard=p.hazard||"composite",q=String(p.q||"").trim(),rating=p.rating||"all",idx=d.hazards.findIndex(x=>x[0]===hazard);need((!state||baseline.manifest.jurisdictions.includes(state))&&idx>=0&&q.length<=100&&(rating==="all"||rating.length===1&&d.rating_alphabet.includes(rating)),"Invalid county filter");
 app.append(pagehead("Evidence / environmental geography","County natural hazard reference","Compare FEMA community-level planning ratings for 3,232 counties and equivalents. These are not individual facility exposure, insurance eligibility, pricing or estimated losses."));
 if(p.fips){const r=d.counties.find(x=>x[0]===p.fips);need(r,"County not in pinned reference");const back=route("counties",{state,hazard,q,rating,page:p.page});app.append(panel(r[2]+(r[3]?" "+r[3]:"")+" · "+r[1],facts([["County FIPS",r[0]],["Publisher edition",d.edition]]),table(["Hazard","Publisher rating"],d.hazards.map((x,i)=>[x[1],countyLiteral(d,r[4][i])])),add(controls(),link("Back to county results",back,"button secondary"),link("Explore jurisdiction providers",route("directory",{state:r[1]}),"button secondary"),button("Export county ratings",()=>csv("facilitysignal-county-ratings.csv",[["FIPS","State","County","Edition","Hazard","Publisher rating","Rating code"],...d.hazards.map((x,i)=>[r[0],r[1],r[2],d.edition,x[1],d.rating_literals[d.rating_alphabet.indexOf(r[4][i])],r[4][i]])]))),node("p","small","Jurisdiction handoff does not assign the selected county to a provider."),node("p","small",d.source.attribution)));return}
 const form=add(node("form","search-form"),add(node("div","filterbar"),field("County name or FIPS","q",q),field("Reported jurisdiction","state",state,stateOpts()),field("Hazard","hazard",hazard,d.hazards),node("button",null,"Search")),add(node("div","advanced-grid"),field("Publisher rating","rating",rating,[["all","All rating states"],...[...d.rating_alphabet].map(c=>[c,countyLiteral(d,c)])])),link("Reset county filters",route("counties")));
 form.addEventListener("submit",e=>{e.preventDefault();set("counties",Object.fromEntries(new FormData(form)))});app.append(panel("County reference filters",form));
 const rows=d.counties.filter(r=>(!state||r[1]===state)&&(rating==="all"||r[4][idx]===rating)&&(!q||r[0]===q||r[2].toLowerCase().includes(q.toLowerCase()))),counts=new Map();for(const r of rows)counts.set(r[4][idx],(counts.get(r[4][idx])||0)+1);
 app.append(panel("Rating distribution · "+d.hazards[idx][1],table(["Publisher rating","County records"],[...d.rating_alphabet].map(c=>[countyLiteral(d,c),n(counts.get(c)||0)])),node("small",null,d.edition+" · missing or unreported ratings remain distinct from low ratings.")));
 const limit=25,page=Math.max(1,Math.min(Math.ceil(rows.length/limit)||1,/^\d{1,5}$/.test(p.page||"")?Number(p.page):1)),subset=rows.slice((page-1)*limit,page*limit);
 const result=panel(n(rows.length)+" matching county records",add(controls(),button("Export matching county evidence",()=>csv("facilitysignal-county-reference.csv",[["FIPS","State","County","County type","Edition","Hazard","Publisher rating","Rating code"],...rows.map(r=>[r[0],r[1],r[2],r[3],d.edition,d.hazards[idx][1],d.rating_literals[d.rating_alphabet.indexOf(r[4][idx])],r[4][idx]])]))));
 if(rows.length)result.append(table(["County / equivalent","State","FIPS","Publisher rating"],subset.map(r=>[link(r[2]+(r[3]?" "+r[3]:""),route("counties",{state,hazard,q,rating,page,fips:r[0]})),r[1],r[0],countyLiteral(d,r[4][idx])])));else result.append(node("p","notice","No matching county records."));
 const pager=add(node("div","pager"),node("span","page-count","Page "+page+" of "+Math.max(1,Math.ceil(rows.length/limit))));if(page>1)pager.append(link("Previous",route("counties",{...p,page:page-1}),"button secondary"));if(page*limit<rows.length)pager.append(link("Next",route("counties",{...p,page:page+1}),"button secondary"));result.append(pager,node("p","small",d.source.attribution));app.append(result)
}
// Market contexts describe observed evidence, never purchasing intent or equipment need.
const marketContexts={
 "dialysis-water":{label:"Water treatment / dialysis",source:"dialysis",type:"institution",field:"in_center_hemodialysis",note:"Reported in-center hemodialysis yes in Care Compare. No water-treatment installation, service need or purchasing intent established."},
 "fire-protection":{label:"Fire protection / nursing facilities",source:"nursing",type:"cycle",note:"Positive cycle 1 fire safety deficiency count in the dated CMS survey summary. Not a current finding, open violation or confirmed service need."},
 "hospital-emergency":{label:"Hospital engineering / emergency services",source:"hospital",type:"institution",field:"emergency_services",note:"Reported emergency services yes in Care Compare. No HVAC, electrical or mechanical asset verified."},
 "community-health":{label:"Community care / nursing services",source:"home-health",type:"hha",field:"Nursing Care",note:"Reported Nursing Care yes; not current availability or verified procurement."},
 "property-nursing":{label:"Property management / nursing facility market",source:"nursing",type:"directory",note:"Published nursing provider records and certified-bed counts. No physical property, owner, elevator, boiler or HVAC identity inferred."},
 "ltch-infrastructure":{label:"Mechanical services / long-term care hospital market",source:"long-term-hospital",type:"directory",note:"Published long-term hospital records and reported total beds. No equipment inventory, engineering requirement or confirmed demand."},
 "hospital-market":{label:"Laboratory, imaging and construction / hospital market",source:"hospital",type:"directory",note:"Published hospital records only. Individual laboratory, imaging, construction and procurement associations are not established here."}
};
const procurementAuditHash="2328695e44f85a20cb206dfb6f3e819297567381d23f62317281d74c91e11bcf";
async function procurementCoverage(signal){
 const d=await exact("../research/procurement_awards_audit_20261126.json",procurementAuditHash,signal),a=d.audit;
 need(Number.isSafeInteger(d.qualification_run)&&d.qualification_run===45824522674&&a?.qualification==="bounded_award_page_schema_and_grain"&&a.publisher==="USAspending.gov"&&a.sample_rows===100&&a.unique_generated_award_ids===100&&a.retained_row_level_records===0&&a.confirmed_active_opportunities===0&&a.confirmed_facility_relationships===0&&a.request?.page===1&&a.reuse_review==="pending","Procurement audit scope mismatch");return a
}
// Deliberately distinguish a reported negative or zero from an unpublished value.
function commercialEvidenceState(type,value){
 if(type==="directory")return "directory";
 if(type==="institution")return value==="reported_yes"?"matching":value==="reported_no"?"nonmatching":"unknown";
 if(type==="hha")return value==="yes"?"matching":value==="no"?"nonmatching":"unknown";
 if(type==="cycle")return Number.isSafeInteger(value)&&value>=0?(value>0?"matching":"nonmatching"):"unknown";
 throw Error("Unknown market evidence type");
}
function commercialCohortEvidence(type,filtered,read){
 const counts={matching:0,nonmatching:0,unknown:0,directory:0},matches=[];
 for(const r of filtered){const state=commercialEvidenceState(type,read(r));counts[state]++;if(state==="matching"||state==="directory")matches.push(r)}
 return {counts,matches};
}
function commercialCoverageRows(m,coverage,displayN){
 const {counts}=coverage,edition=m.type==="cycle"?cyclePin.release:sourcePins[m.source][1],dataset=m.type==="cycle"?cyclePin.dataset:sourcePins[m.source][4];
 if(m.type==="directory")return [["Criteria evidence","Provider category only"],["No facility-specific criterion applied",displayN(counts.directory)],["Directory source",dataset+" · "+edition]];
 return [["Meets the reported criterion",displayN(counts.matching)],[m.type==="cycle"?"Reported zero in this cycle":"Reported no",displayN(counts.nonmatching)],["Missing or unknown",displayN(counts.unknown)],["Criterion source",dataset+" · "+edition],...(m.type==="cycle"?[["CMS processing date",cyclePin.processing]]:[])];
}
// Research only the verified CMS tags in this dated public citation pack.
// The publisher can group sprinkler and alarm tags under "Smoke Deficiencies".
const systemTopics={
 infection_control:["Infection prevention and control",["F0880"]],
 sprinkler:["Automatic sprinklers",["K0351","K0352","K0353","K0354"]],
 fire_alarm:["Fire alarms",["K0341","K0342","K0343","K0345","K0346"]],
 heating_and_ventilation:["Heating and ventilation",["K0521","F0923"]],
 backup_water_supply:["Backup water supply",["F0922"]],
 essential_equipment:["Essential equipment",["F0908"]],
 electrical:["Electrical systems and equipment",["K0911","K0919"]],
 emergency_power:["Emergency and standby power",["E0041","K0918"]],
 medical_gas:["Medical gas systems and equipment",["K0907","K0922","K0923"]],
 fire_protection:["Alarm power, smoke detection and extinguishers", ["K0344", "K0347", "K0355", "K0400"]],
 smoke_barriers:["Fire doors and smoke containment", ["K0362", "K0363", "K0371", "K0372", "K0374", "K0379", "K0761", "K0771"]],
 mechanical:["Heating units and mechanical systems", ["K0522", "K0523", "K0781", "K0900", "K0901"]],
 elevators:["Elevators, escalators and dumbwaiters", ["K0531", "K0532"]],
 electrical_testing:["Wiring, receptacles and electrical testing", ["K0511", "K0912", "K0914", "K0917", "K0920", "K0921"]],
 critical_power:["Power continuity and alarms", ["F0906", "K0915", "K0916"]],
 medical_supply:["Gas and vacuum inspection and storage", ["K0902", "K0904", "K0905", "K0906", "K0908", "K0909", "K0910", "K0926", "K0927", "K0929", "K0930"]],
 medical_equipment:["Clinical equipment and resident call systems", ["F0907", "F0909", "F0919", "K0924", "K0928"]],
 construction:["Construction and protected spaces", ["K0311", "K0321", "K0324", "K0541", "K0791"]]
};
const systemFollowUp={
 infection_control:"Review the original finding and any reported correction. This broad tag alone does not establish a water problem, Legionella, an outbreak or a current infection.",
 sprinkler:"Request the latest sprinkler inspection and service records and evidence of any follow-up work.",
 fire_alarm:"Ask for the latest alarm inspection report, service history and records of any outstanding work.",
 heating_and_ventilation:"Confirm whether ventilation uses windows, mechanical equipment or both. Request the current equipment list and service history.",
 backup_water_supply:"Request the current water continuity plan and dated supply records. These citations do not measure water quality.",
 essential_equipment:"Identify the equipment involved from the original inspection and compare it with the current inventory and service records.",
 electrical:"Review the latest electrical inspection and maintenance records for the areas covered by the original inspection.",
 emergency_power:"Confirm the current standby power arrangement and request dated maintenance and test records.",
 medical_gas:"Request the current equipment list and service records for medical gas and vacuum systems.",
 fire_protection:"Check the current equipment inventory and inspection dates.",
 smoke_barriers:"Request the most recent door and smoke barrier inspection records.",
 mechanical:"Confirm the affected system and ask for current maintenance records.",
 elevators:"Confirm the type of device and the latest inspection date.",
 electrical_testing:"Review the original finding and request the latest electrical inspection report.",
 critical_power:"Confirm the scope of the finding against the most recent inspection.",
 medical_supply:"Review the cited item alongside current inspection, training and storage records.",
 medical_equipment:"Identify the equipment in the source record. Request the latest inspection or service documentation.",
 construction:"Verify any recent construction and request the applicable inspection record."
};
const systemTagLabels={F0880:"Infection prevention and control program",K0351:"Installation",K0352:"Supervision",K0353:"Inspection, testing and maintenance",K0354:"Outage procedures",
 K0341:"Audible alarms",K0342:"Activation",K0343:"Transmission",K0345:"Installation, maintenance and testing",K0346:"Outage procedures",
 K0521:"Heating and ventilation systems",F0923:"Outside ventilation",F0922:"Backup water supply",F0908:"Essential equipment",
 K0911:"Electrical systems",K0919:"Electrical equipment",E0041:"Emergency and standby power",K0918:"Alternate power source",
 K0907:"Medical gas and vacuum maintenance",K0922:"Medical gas equipment",K0923:"Medical gas storage",
 K0344:"Alternate alarm power",
 K0347:"Smoke detection",
 K0355:"Portable fire extinguishers",
 K0400:"High-rise sprinkler requirements",
 K0362:"Corridor walls",
 K0363:"Corridor and hallway doors",
 K0371:"Smoke compartments",
 K0372:"Smoke barriers",
 K0374:"Smoke barrier doors",
 K0379:"Smoke barrier openings",
 K0761:"Fire door inspections",
 K0771:"Smoke control testing",
 K0522:"Externally vented heating",
 K0523:"HVAC heating units",
 K0781:"Portable space heaters",
 K0900:"Mechanical requirements",
 K0901:"Building systems risk assessment",
 K0531:"Elevator fire service controls",
 K0532:"Dumbwaiters or escalators",
 K0511:"Wiring and gas equipment",
 K0912:"Receptacle grounding",
 K0914:"Receptacle testing",
 K0917:"Receptacle markings",
 K0920:"Power strips and extension cords",
 K0921:"Equipment testing and maintenance",
 F0906:"Power supply for safety services",
 K0915:"Life support power supply",
 K0916:"Remote alarm power",
 K0902:"Gas and vacuum systems",
 K0904:"Medical gas alarm panel",
 K0905:"Gas containers",
 K0906:"Cylinder storage",
 K0908:"Gas and vacuum inspections",
 K0909:"Piping identification",
 K0910:"Testing after pipeline work",
 K0926:"Medical gas training",
 K0927:"Oxygen transfer area",
 K0929:"Oxygen cylinder handling",
 K0930:"Liquid oxygen storage",
 F0907:"Resident equipment and space",
 F0909:"Bed and rail safety inspections",
 F0919:"Resident call system",
 K0924:"Anesthesia equipment testing",
 K0928:"Equipment labeling",
 K0311:"Vertical shafts",
 K0321:"Special area fire protection",
 K0324:"Cooking facilities",
 K0541:"Linen and trash chutes",
 K0791:"Exits during construction"
};
// One row per exact fiscal report. A financial amount must never repeat per citation.
function findingsWithinReports(providers,hits,capacity,expense){
 const reports=[],seen=new Set();
 let outside=0,noReport=0,inside=0,checked=0;
 for(const r of providers){
  const dates=reportRows(capacity,r),perReport=new Map();
  for(const hit of hits.get(key(r))){
   const day=hit.row[0];need(fiscalDate(day),"Invalid survey date");checked++;
   const x=dates.find(t=>t.period_begin<=day&&day<=t.period_end);
   if(!x){if(dates.length)outside++;else noReport++;continue}
   if(!perReport.has(x.report_key)){
    need(!seen.has(x.report_key),"Repeated financial report");
    seen.add(x.report_key);
    const group={r,x,amount:snfFinancialRow(expense,r,x).contract_labor_usd,findings:[]};
    perReport.set(x.report_key,group);reports.push(group);
   }
   perReport.get(x.report_key).findings.push(hit);inside++;
  }
 }
 need(checked===outside+noReport+inside,"Incomplete fiscal match");
 return {reports,inside,outside,noReport};
}
const periodLimits="Matching dates show when a survey occurred. Contract personnel expense covers specified care and management roles. It cannot be assigned to these citations, repairs or vendors.";
function reportFindingCsv(rows,f){
 return [["state","ccn","provider","report_key","period_begin","period_end","available_beds_at_period_end","available_bed_days","contract_labor_usd","amount_status",
  "matching_citation_rows","topic","survey_dates","matched_tags","citation_references","report_url","research_url","source","financial_projection_sha256","capacity_sha256","citation_pack_sha256","use_limit"],
  ...rows.map(({r,x,amount,findings})=>[r.state,r.ccn,r.name,x.report_key,x.period_begin,x.period_end,x.measures.available_beds_at_period_end,x.measures.available_bed_days,amount,historicalStatus(amount),
   findings.length,systemTopics[f.topic][0],[...new Set(findings.map(h=>h.row[0]))].sort().join(" | "),[...new Set(findings.map(h=>h.row[2]))].sort().join(" | "),
   findings.map(h=>h.family+" #"+h.position+" "+h.row[0]+" "+h.row[2]).join(" | "),
   "https://jeremyhennessy.github.io/FacilitySignal/product/"+route("historical-report",{source:"nursing",state:r.state,ccn:r.ccn,report:x.report_key}),
   "https://jeremyhennessy.github.io/FacilitySignal/product/"+route("commercial",{...f,minimum:undefined,context:"nursing-systems",review:"periods"}),
   "CMS FY2024 PUF · CMS-2540-10 S3-Part2-Line-14-Column-3 and Care Compare 2026-10-28",snfFinancialPin.sha,historicalPins.nursing.payload,nursingRegulatoryPin,periodLimits])];
}
async function showPeriodReview(p,f,rows,hits,signal,epoch){
 const back=route("commercial",{...p,review:"",period_page:""});
 const sec=panel("Findings within cost-report periods",link("Back to matching facilities",back),node("p","loading","Checking report dates and expense records…"));
 app.append(sec);
 try{
  const [capacity,expense]=await Promise.all([historicalReports("nursing",signal),snfFinancialReports(signal)]);
  if(epoch!==serial||signal.aborted)return;
  const {reports,inside,outside,noReport}=findingsWithinReports(rows,hits,capacity,expense);
  const numeric=reports.filter(t=>t.amount!==null).length,scope=reports.filter(t=>p.review==="periods"||(p.review==="reported")===(t.amount!==null));
  const page=Math.min(Number(p.period_page||1),Math.max(1,Math.ceil(scope.length/25))),offset=25*(page-1);
  const picker=field("Contract personnel amount","review",p.review,[["periods","All matching reports"],["reported","Amount reported"],["missing","Amount not reported"]]);
  picker.querySelector("select").addEventListener("change",e=>set("commercial",{...p,review:e.target.value,period_page:""}));
  sec.lastChild.remove();
  sec.append(node("p","small","Survey dates must fall within the exact CMS fiscal period for the same state and CCN, including the first and last day. "+periodLimits),
   facts([["Findings within a period",n(inside)],["Outside available periods",n(outside)],["Without a matched provider report",n(noReport)],["Distinct reports",n(reports.length)],["Reports with an amount",n(numeric)],["Reports with no amount",n(reports.length-numeric)]]),
   node("p","small",snfFinancialPin.limit));
  if(!reports.length){sec.append(node("p","notice","No matching report periods for these findings. No expense inferred."));return}
  sec.append(add(controls(),picker),node("h3",null,n(scope.length)+(scope.length===1?" selected report":" selected reports")));
  if(!scope.length){sec.append(node("p","notice","No reports match this amount filter."));return}
  sec.append(button("Export one row per report (CSV)",()=>csv("facilitysignal-"+f.state+"-"+f.topic+"-cost-reports.csv",reportFindingCsv(scope,f))),
   namedTable("period-review","Reports with matching findings",["Provider","Report key","Fiscal period","Contract personnel (USD)","Findings in period"],scope.slice(offset,offset+25).map(({r,x,amount,findings})=>{
    const list=add(node("details"),node("summary",null,n(findings.length)+(findings.length===1?" finding":" findings")));
    for(const h of findings)list.append(add(node("p","small"),link(h.row[0]+" · "+h.row[2],systemFindingHref(r,h,f,route("commercial",p)))));
    return [link(r.name,route("facility",{source:"nursing",state:r.state,ccn:r.ccn,return:route("commercial",p)})),reportLink(r,x),x.period_begin+" to "+x.period_end,amount===null?"Not reported":n(amount),list];
   })));
  const pager=add(node("div","pager"),node("span","page-count","Page "+page+" of "+Math.ceil(scope.length/25)));
  if(page>1)pager.append(link("Previous reports",route("commercial",{...p,period_page:page-1})));
  if(offset+25<scope.length)pager.append(link("Next reports",route("commercial",{...p,period_page:page+1})));
  sec.append(pager);
 }catch(e){
  if(epoch!==serial||signal.aborted)return;
  sec.replaceChildren(node("h2",null,"Findings within cost-report periods"),link("Back to matching facilities",back),
   node("p","notice","Report dates or amounts could not be verified. No report matches or financial export are available."));
 }
}
function nursingPeriodRows(records,x){
 const found=[];
 for(const family of nursingCitationFamilies){
  records[family].forEach((row,i)=>{
   if(fiscalDate(row[0])&&row[0]>=x.period_begin&&row[0]<=x.period_end)found.push({family,position:i+1,row})
  })
 }
 return found.sort((a,b)=>b.row[0].localeCompare(a.row[0])||a.family.localeCompare(b.family)||a.position-b.position)
}
function nursingPeriodPanel(records,r,x,back){
 const rows=nursingPeriodRows(records,x);
 const sec=panel("Health and fire citations during this fiscal period",
  node("p","small","Survey dates from "+x.period_begin+" to "+x.period_end+". These CMS citation rows include the infrastructure subset above. A single inspection can generate several rows. "+periodLimits));
 if(!rows.length){
  sec.append(node("p","notice","No health or fire citation rows matched these dates in the October 28, 2026 edition. This does not establish compliance."));return sec
 }
 const href=({family,position},context)=>route("nursing-finding",{state:r.state,ccn:r.ccn,edition:r.release,pack:nursingRegulatoryPin,family,position,fiscal_report:x.report_key,fiscal_return:context});
 const health=rows.filter(a=>a.family==="health_citations").length;
 sec.append(facts([["Health citation rows",n(health)],["Fire and emergency citation rows",n(rows.length-health)]]),
  button("Export citations for this period CSV",()=>csv("facilitysignal-nursing-period-"+x.report_key+".csv",[
   ["ccn","state","report_key","period_begin","period_end","fiscal_cohort_sha256","source","dataset_id","release","source_sha256","pack_manifest_sha256","retained_pack_position",...nursingRegulatorySources.health_citations[4],"facilitysignal_url","association"],
   ...rows.map(a=>[r.ccn,r.state,x.report_key,x.period_begin,x.period_end,historicalPins.nursing.payload,a.family,nursingRegulatorySources[a.family][0],r.release,nursingRegulatorySources[a.family][1],nursingRegulatoryPin,a.position,...a.row,new URL(href(a),location.href).href,"Exact CCN and state with in-period survey date. No expense attribution."])
  ]),"secondary"),
  namedTable("nursing-period-citations","Nursing citations in this report period",["Survey date","Family","Tag","Scope / severity","Reported correction","Exact citation"],
   rows.map(a=>[a.row[0],a.family==="health_citations"?"Health":"Fire and emergency",a.row[2],a.row[5]||"Not reported",a.row[6]||"Not reported",link("Open "+a.row[2]+" · "+a.position,href(a,back))])),
  node("p","small","Each link uses the retained row position within this provider and source. Reported correction wording does not establish present status."));
 return sec
}
async function appendReportFindings(r,x,signal,epoch,back){
 const sec=panel("Infrastructure findings during this fiscal period");
 try{
  const {records}=await loadNursingRegulatory(r,signal);
  if(epoch!==serial||signal.aborted)return;
  const citations=nursingPeriodPanel(records,r,x,back);
  const found=[];
  for(const topic of Object.keys(systemTopics)){
   if(topic==="infection_control")continue; // F0880 is separate from the 69 infrastructure tags.
   const filters={topic,from:x.period_begin,to:x.period_end};
   const hits=systemMatches(records,filters);
   if(hits.length)found.push([link(systemTopics[topic][0],route("commercial",{context:"nursing-systems",state:r.state,q:r.ccn,...filters})),n(hits.length),hits[0].row[0],[...new Set(hits.map(h=>h.row[2]))].sort().join(", ")]);
  }
  sec.append(node("p","small","CMS nursing home citations · October 28, 2026 · 69 selected tags in 17 topics. "+periodLimits),
   found.length?namedTable("period-finding-topics","Infrastructure findings in this report period",["Open matching findings","Citation rows","Latest survey","Tags"],found):
   node("p","notice","No selected citations during this period. This does not establish compliance."));
  app.append(sec,citations,originalCitationView(r,records,signal,{report:x}));return
 }catch(e){if(epoch!==serial||signal.aborted)return;sec.append(node("p","notice","Infrastructure and citation coverage unavailable. No finding count inferred."))}
 app.append(sec);
}

// A provider-level institutional snapshot, never attached to historical survey or cost rows.
const rolePin={sha:"35196113e562cc3d862021742f60b0b55c571689ccc4b722f3f74b940208f1aa",source:"7a103a44530a2cc8756d9a9d3cfa01819ad74ef67f59d7eefa798d5573518045",path:"cms-nursing-roles/organization-counts.json"};
const providerRoles=[
 ["direct5","5% or greater direct ownership interest","Direct ownership interest of 5% or more"],
 ["indirect5","5% or greater indirect ownership interest","Indirect ownership interest of 5% or more"],
 ["mortgage","5% or greater mortgage interest","Mortgage interest of 5% or more"],
 ["security","5% or greater security interest","Security interest of 5% or more"],
 ["adp","adp of the snf","Additional disclosable party"],
 ["direct","direct ownership interest","Direct ownership interest"],
 ["general","general partnership interest","General partnership interest"],
 ["indirect","indirect ownership interest","Indirect ownership interest"],
 ["limited","limited partnership interest","Limited partnership interest"],
 ["management","operational/managerial control","Operational or managerial control"],
 ["trustee","trustee of the snf","Trustee of the facility"]
];
const roleLimit="Counts refer to CMS rows for organizations only. One organization can appear more than once. These records do not establish property title, current control or who was responsible at the time of a survey or expense.";
const roleContext="CMS Care Compare · Ownership (y2hd-n93e) · Processed October 1, 2026 · Released October 28, 2026. ";
function parseRoles(doc,dir){
 need(exactObjectKeys(doc,["dataset","release","processing_date","publisher_sha256","directory_sha256","fields","roles","records"])&&
  doc.dataset==="y2hd-n93e"&&doc.release==="2026-10-28"&&doc.processing_date==="2026-10-01"&&doc.publisher_sha256===rolePin.source&&
  doc.directory_sha256===sourcePins.nursing[3]&&JSON.stringify(doc.fields)==='["state","ccn","organization_role_row_counts"]'&&
  JSON.stringify(doc.roles)===JSON.stringify(providerRoles.map(x=>x[1]))&&Array.isArray(doc.records)&&doc.records.length===12052,"Organization role scope mismatch");
 const keys=new Set(dir.map(evidenceKey)),by=new Map(),totals=providerRoles.map(()=>0);
 let pairs=0;
 for(const row of doc.records){
  need(Array.isArray(row)&&row.length===3,"Role row fields");const [state,ccn,v]=row,id=evidenceKey({state,ccn});
  need(typeof state==="string"&&typeof ccn==="string"&&keys.has(id)&&!by.has(id)&&Array.isArray(v)&&v.length===11&&
   v.every(n=>Number.isSafeInteger(n)&&n>=0&&n<=71270)&&v.some(n=>n>0),"Role identity or count");
  v.forEach((a,i)=>{totals[i]+=a;if(a)pairs++});by.set(id,v);
 }
 need(keys.size===14686&&pairs===31034&&totals.join(",")==="8139,9171,1573,1604,30239,2057,289,4975,396,12442,385","Incomplete role totals");
 return by;
}
async function roleCounts(dir,signal){
 need(snfPublic(),"Organization data requires the admitted public site");
 return parseRoles(await exact(rolePin.path,rolePin.sha,signal,483627),dir);
}
const roleHeaders=["state","ccn","provider","organization_role_coverage",...providerRoles.map(x=>x[1]),"dataset","processing_date","release","publisher_sha256","projection_sha256","use_limit"];
function roleExport(r,v){
 return [r.state,r.ccn,r.name,v?"organization_rows_present":"unknown_no_organization_row",...(v||providerRoles.map(()=>null)),
  "CMS y2hd-n93e","2026-10-01","2026-10-28",rolePin.source,rolePin.sha,roleLimit];
}
function matchesRole(v,category){
 if(category==="any")return true;
 if(category==="unknown")return !v;
 if(category==="reported")return !!v;
 const i=providerRoles.findIndex(t=>t[0]===category);need(i>=0,"Unknown role filter");
 return !!v&&v[i]>0;
}
function roleList(v){return providerRoles.flatMap((t,i)=>v[i]?[[t[2],n(v[i])]]:[])}
const noRole="No organizational row in this edition. Ownership and management remain unknown.";
async function roleResearch(p,signal,epoch){
 const {state="",q="",role="any",scope="all"}=p;
 const roles=[["any","All coverage states"],["reported","Any organizational role"],["unknown","No organization row"],...providerRoles.map(x=>[x[0],x[2]])];
 need(Object.keys(p).every(k=>["context","state","q","role","scope","page"].includes(k))&&(!state||baseline.manifest.jurisdictions.includes(state))&&q.length<=100&&roles.some(t=>t[0]===role)&&["all","portfolio"].includes(scope)&&(!p.page||/^[1-9][0-9]{0,4}$/.test(p.page)),"Invalid organization filters");
 const form=add(node("form","search-form"),add(node("div","filterbar"),
  field("Provider name or exact CCN","q",q),field("Reported jurisdiction","state",state,stateOpts()),field("Reported role","role",role,roles),node("button",null,"Find providers")),
  add(node("div","advanced-grid"),field("Research scope","scope",scope,[["all","All nursing home records"],["portfolio","Saved nursing home records"]])));
 form.addEventListener("submit",e=>{e.preventDefault();set("commercial",{context:"nursing-roles",...Object.fromEntries(new FormData(form))})});
 app.append(link("Back to commercial markets",route("commercial",{state})),pagehead("Markets & services / Nursing homes","Research reported organization roles",roleContext+roleLimit),
  panel("Organization role filters",form,node("p","small","A blank in the export means no organization row was available. Zero means that the selected category did not appear among the reported organization rows.")));
 const dir=await directory("nursing",signal);let by;
 try{by=await roleCounts(dir,signal)}catch(e){if(epoch===serial&&!signal.aborted)app.append(node("p","notice","The organization file could not be verified. No results or exports are available."));return}
 if(epoch!==serial||signal.aborted)return;
 const selected=scope==="portfolio"?new Set(saved().filter(r=>r.source==="nursing").map(key)):null,values=r=>by.get(evidenceKey(r));
 const term=q.trim().toLowerCase(),rows=dir.filter(r=>(!selected||selected.has(key(r)))&&(!state||r.state===state)&&(!term||r.ccn.toLowerCase()===term||r.name.toLowerCase().includes(term))&&matchesRole(values(r),role));
 const covered=rows.filter(r=>values(r)).length;
 const show=r=>{const v=values(r);if(!v)return ["Unknown",noRole];
  const list=roleList(v);return [n(v.reduce((s,c)=>s+c,0)),add(node("details"),node("summary",null,n(list.length)+(list.length===1?" role":" roles")),...list.map(([label,count])=>node("p","small",label+" · "+count)))];};
 const result=researchTable("commercial",p,rows,["Organization rows","Reported roles"],show,roleHeaders,r=>roleExport(r,values(r)),"facilitysignal-nursing-organization-roles.csv");
 const region=result.querySelector(".table-scroll");if(region){region.setAttribute("role","region");region.setAttribute("aria-label","Providers by reported role");region.tabIndex=0}
 const review=panel("Coverage in these results",facts([["With organization rows",n(covered)],["Without organization rows",n(rows.length-covered)]]),
  node("p","small","For property due diligence, confirm the operating entity, deed and lease with current documents. A reported financial interest alone cannot identify the landlord."),
  provenance("CMS ownership data","https://data.cms.gov/provider-data/dataset/y2hd-n93e"));
 if(selected)review.append(node("p","small",n(selected.size)+" saved nursing records · "+n(selected.size-dir.filter(r=>selected.has(key(r))).length)+" unresolved before filters."));
 app.append(review,result);
}
function appendProviderRoles(r,dir,signal,epoch){
 const sec=panel("Reported organization roles",node("p","small",roleContext+roleLimit));
 sec.id="provider-organization-roles";
 const state=node("p","small");state.setAttribute("role","status");
 const show=button("Show reported organization roles",async()=>{
  show.disabled=true;state.textContent="Checking the organization file…";
  try{
  const v=(await roleCounts(dir,signal)).get(evidenceKey(r));if(epoch!==serial||signal.aborted)return;
  state.textContent=v?"Reported categories for this provider":"No organizational row available.";show.remove();
  sec.append(v?namedTable("reported-roles","Reported roles for this provider",["Reported role","Organization rows"],roleList(v)):node("p","notice",noRole),
   add(controls(),link("Research organization roles",route("commercial",{context:"nursing-roles",state:r.state,q:r.ccn}),"button secondary"),
   button("Export organization role counts (CSV)",()=>csv("facilitysignal-"+r.state+"-"+r.ccn+"-roles.csv",[roleHeaders,roleExport(r,v)]))),
   provenance("CMS ownership data","https://data.cms.gov/provider-data/dataset/y2hd-n93e"));
  }catch(e){if(epoch!==serial||signal.aborted)return;state.textContent="Organization role data could not be verified. No count inferred.";show.disabled=false}
 });
 sec.append(show,state);app.append(sec);
}

function systemFilters(p,states){
 const {state="",topic="sprinkler",tag="",q="",city="",min="",from="",to="",severity="",correction=""}=p;
 need(Object.keys(p).every(k=>["context","state","topic","tag","q","city","min","from","to","severity","correction","page","review","period_page"].includes(k))&&
  (!p.review||(["periods","reported","missing"].includes(p.review)&&state&&snfPublic()))&&
  (!p.period_page||p.review&&/^[1-9][0-9]{0,4}$/.test(p.period_page))&&
  p.context==="nursing-systems"&&(!state||states.has(state))&&Object.hasOwn(systemTopics,topic)&&
  (!tag||systemTopics[topic][1].includes(tag))&&q.length<=100&&city.length<=100&&
  (!from||fiscalDate(from))&&(!to||fiscalDate(to))&&(!from||!to||from<=to)&&
  nursingSeverityFilter(severity)!=="invalid"&&nursingCorrectionFilter(correction)!=="invalid"&&
  (!p.page||/^[1-9][0-9]{0,4}$/.test(p.page))&&route("commercial",p).length<970,"Invalid infrastructure filters");
 return {state,topic,tag,q:q.trim(),city:city.trim(),min,minimum:boundedInteger(min,0,1000000),from,to,severity,correction};
}
function systemMatches(records,f){
 const matches=[],codes=f.tag?[f.tag]:systemTopics[f.topic][1];
 for(const family of nursingCitationFamilies){
  records[family].forEach((row,i)=>{
   if(!codes.includes(row[2]))return;
   need((row[2][0]==="F"?"health_citations":"fire_citations")===family&&fiscalDate(row[0]),"Citation identity or date mismatch");
   if(nursingCitationDateSeverityMatches(row,f.from,f.to,f.severity)&&nursingCorrectionMatches(row[7],f.correction))
    matches.push({family,position:i+1,row});
  });
 }
 return matches.sort((a,b)=>b.row[0].localeCompare(a.row[0])||a.row[2].localeCompare(b.row[2])||a.position-b.position);
}
async function systemCohort(providers,f,signal){
 const work=new Map(),hits=new Map();
 for(const r of providers){
  const bucket=nursingRegulatoryBucket(r.ccn,r.state);
  if(!work.has(bucket))work.set(bucket,[]);
  work.get(bucket).push(r);
 }
 const groups=[...work.values()];let next=0,checked=0;
 async function readGroup(){
  while(next<groups.length){
   signal.throwIfAborted();
   const group=groups[next++],{verifiedBucketRecords}=await loadNursingRegulatory(group[0],signal);
   for(const r of group){
    need(Object.hasOwn(verifiedBucketRecords,r.ccn),"Missing source member");
    const rows=systemMatches(verifiedBucketRecords[r.ccn],f);
    if(rows.length)hits.set(key(r),rows);
    checked++;
   }
  }
 }
 await Promise.all(Array.from({length:Math.min(groups.length,3)},()=>readGroup()));
 signal.throwIfAborted();need(checked===providers.length,"Incomplete regional evidence");
 return hits;
}
function systemFindingHref(r,hit,f,back){
 const {family,position,row}=hit;
 return route("nursing-finding",{ccn:r.ccn,state:r.state,family,position,edition:r.release,pack:nursingRegulatoryPin,
  saved_tag:row[2],q:row[2],from:f.from,to:f.to,correction:f.correction,severity:f.severity,return:back});
}
function systemExport(rows,hits,f){
 const fields=nursingRegulatorySources.fire_citations[4];
 need(JSON.stringify(fields)===JSON.stringify(nursingRegulatorySources.health_citations[4]),"Citation schema mismatch");
 const output=[["ccn","state","provider","city","certified_beds","directory_edition","directory_sha256",f.topic==="infection_control"?"issue_topic":"infrastructure_topic","family",
  "cms_dataset","source_sha256","public_pack_sha256","position_in_provider_family",...fields,"finding_url","suggested_follow_up","use_limit"]];
 for(const r of rows)for(const hit of hits.get(key(r))){
  const {family,position,row}=hit,[dataset,pin]=nursingRegulatorySources[family];
  output.push([r.ccn,r.state,r.name,r.city,cap(r),r.release,sourcePins.nursing[3],systemTopics[f.topic][0],family,dataset,pin,
   nursingRegulatoryPin,position,...row,"https://jeremyhennessy.github.io/FacilitySignal/product/"+systemFindingHref(r,hit,f,""),systemFollowUp[f.topic],
   "Historical CMS record only. Current status, installation, remediation and purchasing intent are unknown."]);
 }
 return output;
}
async function systemResearch(p,signal,epoch){
 const dir=await directory("nursing",signal);if(epoch!==serial)return;
 const states=new Set(dir.map(r=>r.state).sort()),f=systemFilters(p,states),[label,tags]=systemTopics[f.topic];
 const topic=field("Issue topic","topic",f.topic,Object.entries(systemTopics).map(([k,x])=>[k,x[0]]));
 const tag=field("CMS deficiency tag","tag",f.tag,[["","All listed tags for this topic"],...tags.map(t=>[t,t+" · "+systemTagLabels[t]])]);
 topic.querySelector("select").addEventListener("change",()=>{
  const choices=systemTopics[topic.querySelector("select").value][1],picker=tag.querySelector("select");
  picker.replaceChildren(new Option("All listed tags for this topic",""),...choices.map(t=>new Option(t+" · "+systemTagLabels[t],t)));
 });
 const locationField=field("Reported jurisdiction","state",f.state,[["","Choose a jurisdiction"],...[...states].map(s=>[s,s])]);
 locationField.querySelector("select").required=true;
 const start=field("Surveyed from","from",f.from),end=field("Surveyed through","to",f.to);
 for(const group of [start,end])group.querySelector("input").type="date";
 const form=add(node("form","search-form"),add(node("div","filterbar"),locationField,topic,tag,node("button",null,"Find findings")),
  add(node("div","advanced-grid"),field("Provider name or exact CCN","q",f.q),field("City","city",f.city),numberField("Minimum certified beds","min",f.min),
   start,end,field("Scope and severity","severity",f.severity,nursingSeverityOptions.filter(x=>x[0]!=="invalid")),
   field("Reported correction evidence","correction",f.correction,nursingCorrectionOptions)),
  node("p","small","Use one jurisdiction at a time. Survey dates are inclusive. Select a topic to see its tags. Different tags for a system may appear under other CMS categories."));
 form.addEventListener("submit",e=>{e.preventDefault();
  const values=Object.fromEntries(new FormData(form)),a=start.querySelector("input");
  if(values.from&&values.to&&values.from>values.to){a.setCustomValidity("Choose a start date on or before the end date.");a.reportValidity();a.setCustomValidity("");return}
  set("commercial",{context:"nursing-systems",...values});
 });
 app.append(link("Back to commercial markets",route("commercial",{state:f.state})),
  pagehead("Markets & services / Nursing homes",f.topic==="infection_control"?"Research infection control findings":"Research infrastructure findings",f.topic==="infection_control"?systemFollowUp.infection_control:"Find historical CMS citations for a building system, open the exact finding and save facilities for comparison."),
  panel("Search by topic and survey date",form));
 if(!f.state){app.append(issueSummary(f.topic));return}
 const providers=dir.filter(r=>r.state===f.state&&(!f.q||r.ccn===f.q.toUpperCase()||r.name.toLowerCase().includes(f.q.toLowerCase()))&&
  (!f.city||String(r.city||"").toLowerCase().includes(f.city.toLowerCase()))&&(f.minimum===null||cap(r)!==null&&cap(r)>=f.minimum));
 const loading=node("p","loading","Checking all matching facility records in "+f.state+"…");loading.setAttribute("role","status");app.append(loading);
 let hits;
 try{hits=await systemCohort(providers,f,signal)}catch(e){
  if(epoch!==serial||signal.aborted)return;
  loading.replaceWith(node("p","notice","The complete citation records could not be verified. No partial totals, results or exports are shown."));return;
 }
 if(epoch!==serial||signal.aborted)return;
 const paired=r=>hits.get(key(r)),rows=providers.filter(r=>hits.has(key(r))).sort((a,b)=>paired(b)[0].row[0].localeCompare(paired(a)[0].row[0])||key(a).localeCompare(key(b)));
 const total=rows.reduce((s,r)=>s+paired(r).length,0),scope=f.tag?[f.tag]:tags,back=route("commercial",p);
 const summary=panel(label+" · "+f.state,facts([["Facilities checked",n(providers.length)],["Facilities with findings",n(rows.length)],["Historical citation rows",n(total)],["Exact tags included",scope.join(", ")]]),
  node("p","small","CMS Care Compare · October 28, 2026. A provider may have several rows from one survey. No match does not establish compliance. These records do not confirm installed equipment, outstanding work or a purchase decision."));
 loading.replaceWith(summary);
 if(total)summary.append(citationTrends(rows,hits,p),node("h3",null,"What to verify"),node("p",null,systemFollowUp[f.topic]),
  node("p","small","For due diligence, open the provider dossier or review a specific citation. To compare facilities, save two to four records and open your portfolio."),
  button("Download all matching findings (CSV)",()=>csv("facilitysignal-"+f.state+"-"+f.topic+"-findings.csv",systemExport(rows,hits,f))));
 if(total&&snfPublic()){
  if(p.review){await showPeriodReview(p,f,rows,hits,signal,epoch);return}
  summary.append(add(controls(),link("Review cost reports for these findings",route("commercial",{...p,review:"periods"}),"button secondary")));
 }
 function details(r){
  const list=paired(r),more=add(node("details"),node("summary",null,"Review "+n(list.length)+(list.length===1?" finding":" findings")));
  for(const hit of list)more.append(add(node("p","small"),link(hit.row[0]+" · "+hit.row[2],systemFindingHref(r,hit,f,back)),node("br"),hit.row[4],node("br"),regulatoryCell("correction_evidence",hit.row[7])));
  return more;
 }
 const results=researchTable("commercial",p,rows,["Exact findings","Certified beds","Latest matching survey"],
  r=>[details(r),cap(r),paired(r)[0].row[0]],
  ["Source","CCN","State","Provider","City","Directory release","Certified beds","Topic","Included tags","Matched rows","Latest matching survey","Matching tags","Public pack SHA256","Suggested follow-up","Use limit"],
  r=>[r.source,r.ccn,r.state,r.name,r.city,r.release,cap(r),label,scope.join(" "),paired(r).length,paired(r)[0].row[0],
   [...new Set(paired(r).map(hit=>hit.row[2]))].sort().join(" "),nursingRegulatoryPin,systemFollowUp[f.topic],"Historical only. No current compliance or buying inference."],
  "facilitysignal-"+f.state+"-"+f.topic+"-facilities.csv");
 const tableRegion=results.querySelector(".table-scroll");
 if(tableRegion){
  tableRegion.setAttribute("role","region");
  tableRegion.setAttribute("aria-label",f.topic==="infection_control"?"Facilities with reported infection control findings":"Facilities with matching infrastructure findings");
  tableRegion.tabIndex=0;
 }
 app.append(results);
}

const addressLimit="The street line, city, state and five-digit ZIP agree after ignoring case and extra spaces. Unit numbers and punctuation must match. Source dates vary. This does not verify a shared building, parcel, owner or operator.";
function addressKey(r){
 const [street,city,state,zip]=[r.address,r.city,r.state,r.zip].map(v=>String(v??"").trim().toUpperCase().replace(/\s+/g," "));
 if(!city||!state||!/^\d{5}$/.test(zip)||zip==="00000"||!/^\d/.test(street)||!/[A-Z]/.test(street)||
    /\b(?:P\.?\s*O\.?|POST OFFICE)\s*BOX\b|\bRR\s*[0-9]|\bRURAL ROUTE/.test(street))return null;
 return JSON.stringify([street,city,state,zip])
}
function reportedAddressGroups(rows){
 const groups=new Map(),seen=new Set();let skipped=0;
 for(const r of rows){
  need(!seen.has(key(r)),"Duplicate provider record");seen.add(key(r));
  const k=addressKey(r);if(!k){skipped++;continue}
  if(!groups.has(k))groups.set(k,[]);
  groups.get(k).push(r)
 }
 const shared=[];
 for(const list of groups.values()){
  if(list.length<2)continue;
  list.sort((a,b)=>key(a).localeCompare(key(b)));
  shared.push(list)
 }
 shared.sort(([a],[b])=>a.state.localeCompare(b.state)||a.city.localeCompare(b.city)||a.address.localeCompare(b.address)||key(a).localeCompare(key(b)));
 return {shared,skipped}
}
function addressMatches(groups,{q="",state="",category="",other=""}){
 const term=q.trim().toUpperCase();
 return groups.filter(group=>(!state||group[0].state===state)&&
  (!category||group.some(r=>r.source===category))&&(!other||group.some(r=>r.source===other))&&
  (!term||group.some(r=>r.ccn===term||[r.address,r.city,r.zip,r.name].some(v=>String(v).toUpperCase().includes(term)))))
}
function sharedAddressRoute(r){
 return route("commercial",{context:"reported-addresses",source:r.source,state:r.state,ccn:r.ccn})
}
function addressExport(groups){
 return [["group_reference","matching_records","category","ccn","provider","address","city","state","zip","directory_edition","directory_sha256","facility_url","address_review_url","limits"],
 ...groups.flatMap(group=>group.map(r=>[key(group[0]),group.length,r.source,r.ccn,r.name,r.address,r.city,r.state,r.zip,r.release,sourcePins[r.source][3],
  new URL(route("facility",{source:r.source,state:r.state,ccn:r.ccn}),location.href).href,new URL(sharedAddressRoute(group[0]),location.href).href,addressLimit]))]
}
async function addressResearch(p,signal,epoch){
 const state=p.state||"",q=(p.q||"").trim(),category=p.category||"",other=p.other||"",direct=Object.hasOwn(p,"ccn")||Object.hasOwn(p,"source");
 const allowed=direct?["context","state","source","ccn"]:["context","state","q","category","other","page"];
 const params=new URLSearchParams(location.hash.split("?").slice(1).join("?"));
 need(Object.keys(p).every(k=>allowed.includes(k))&&allowed.every(k=>params.getAll(k).length<=1)&&
  (!state||baseline.manifest.jurisdictions.includes(state))&&(!category||keys.includes(category))&&(!other||keys.includes(other))&&
  (!other||category!==other)&&q.length<=100&&(!p.page||/^[1-9][0-9]{0,3}$/.test(p.page))&&
  (!direct||keys.includes(p.source)&&state&&/^[A-Z0-9]{6}$/.test(p.ccn||"")),"Select valid provider categories and an exact address reference.");
 app.append(pagehead("Commercial research / reported addresses","Shared reported addresses","Review separate CMS provider records that list the same address. "+addressLimit));
 if(!direct){
  const form=add(node("form","search-form"),add(node("div","filterbar"),field("Address, city, ZIP, provider or exact CCN","q",q),field("Reported jurisdiction","state",state,stateOpts()),node("button",null,"Find addresses")),
   add(node("div","advanced-grid"),field("Include category","category",category,srcOpts()),field("Also include category","other",other,srcOpts())),
   node("p","small","Choose two different categories to find addresses with both. Results keep every matching provider record at each address."));
  form.addEventListener("submit",e=>{
   e.preventDefault();const values=Object.fromEntries(new FormData(form));
   if(values.other&&values.category===values.other){feedback.textContent="Choose two different categories or clear one.";return}
   set("commercial",{context:"reported-addresses",...values})
  });
  const feedback=node("p","small");feedback.setAttribute("role","status");
  app.append(panel("Find matching records",form,feedback,link("Reset address filters",route("commercial",{context:"reported-addresses"}))))
 }
 const all=link("Review all shared addresses",route("commercial",{context:"reported-addresses",state}),"button secondary");
 const back=link("Back to commercial research",route("commercial",{state}),"button secondary");
 let records;
 try{records=(await Promise.all(keys.map(k=>directory(k,signal)))).flat();need(records.length===48004,"Directory coverage")}
 catch(e){signal.throwIfAborted();if(epoch===serial)app.append(panel("Address review unavailable",node("p","notice","The seven source directories could not all be verified. No partial matches are shown."),back));return}
 if(epoch!==serial||signal.aborted)return;
 const {shared,skipped}=reportedAddressGroups(records);
 let groups;
 if(direct){
  const anchor=records.find(r=>r.source===p.source&&r.state===state&&r.ccn===p.ccn);
  need(anchor,"The requested provider record could not be verified.");
  groups=shared.filter(list=>list.includes(anchor));
  const ret=link("Open source record",route("facility",{source:p.source,state,ccn:p.ccn}),"button secondary");
  app.append(panel(anchor.name,node("p","small",[anchor.address,anchor.city,state,anchor.zip].filter(Boolean).join(", ")),add(controls(),ret,all)));
  if(!groups.length){app.append(panel("No shared address shown",node("p","notice",addressKey(anchor)?"No second record met the exact address rule. Variations in spelling or unit numbers may prevent a match.":"The reported address is outside the street and ZIP rules. No association was made.")));return}
 }else groups=addressMatches(shared,{q,state,category,other});
 const size=10,pages=Math.max(1,Math.ceil(groups.length/size)),page=Math.min(pages,Number(p.page||1)),subset=groups.slice((page-1)*size,page*size);
 const total=groups.reduce((s,list)=>s+list.length,0);
 const summary=panel("Address review",facts([["Matching addresses",n(groups.length)],["Provider records",n(total)],["Multiple categories",n(groups.filter(g=>new Set(g.map(r=>r.source)).size>1).length)]]),
  node("p","small","National coverage across seven CMS directories. "+n(skipped)+" of "+n(records.length)+" records fall outside the matching rules, which require a numbered street, city, state and ZIP and exclude identified postal boxes and rural routes."),
  add(controls(),groups.length?button("Export matching addresses CSV",()=>csv("facilitysignal-addresses.csv",addressExport(groups))):null,link("Open portfolio","#portfolio","button secondary"),back));
 if(!groups.length)summary.append(node("p","notice","No shared address matched these filters."));
 app.append(summary);
 for(const [i,group] of subset.entries()){
  const first=group[0],title=[first.address,first.city,first.state,first.zip].join(", ");
  const status=node("p","small");status.setAttribute("role","status");
  const save=button("Save these providers",()=>{try{status.textContent=n(saveRows(group))+" new provider records saved."}catch(e){status.textContent=e.message}});
  const rows=group.map(r=>[providerLink(r),sourceLabel(r.source),[r.address,r.city,r.state,r.zip].join(", "),r.release,
   ["hospital","nursing"].includes(r.source)?link("Research reports",route("historical-reports",{source:r.source,state:r.state,ccn:r.ccn})):"See dossier"]);
  app.append(panel(title,namedTable("reported-address-"+i,title,["Provider and CCN","CMS category","Reported address","Edition","Cost reports"],rows),
   add(controls(),save,direct?null:link("Open address",sharedAddressRoute(first),"button secondary")),status))
 }
 if(pages>1)app.append(add(node("div","pager"),page>1?link("Previous",route("commercial",{...p,page:page-1}),"button secondary"):null,node("span","page-count","Page "+page+" of "+pages),page<pages?link("Next",route("commercial",{...p,page:page+1}),"button secondary"):null))
}
// Institutional water and property evidence. This is the sole admitted public derivative.
const waterPin={file:"nyc-property-refresh/evidence.json",sha:"02a8d34a68d6fda12e92fd944c34364440a45d00046897bb6b7f402742427c5b"};
const originalWaterPin={file:"institutional-water/evidence.json",sha:"2044e2a4d1ee3f8fb16d92f728cde8b181ab28859f40c80e11efae6903bdc6fc"};
const waterFamilies={
 "FS-094":"Cooling tower registrations","FS-095":"Cooling tower inspection results",
 "FS-183":"Drinking water tank activity","FS-185":"Boiler and industrial permits","FS-186":"Elevator and device filings",
 "FS-188":"Building and lot verification","FS-189":"Tax lot and flood map history",
 "FS-190":"Energy, water and reported hospital resources","FS-191":"Boiler inspection filings",
 "FS-192":"Construction and service permits","FS-193":"Electrical work applications"
};
const lotLimits="Parcel assessments are for taxation. They may cover several buildings. A 2007 or preliminary 2015 map flag concerns part of the tax lot and cannot establish current building flood risk.";
const benchmarkLimits="Self-reported annual building data can include estimates. Equipment and capacity fields describe a reporting year. Blanks and unavailable readings cannot be read as zero.";
const buildingScopes={
 "FS-183":"Owner-reported annual inspections and Health Department oversight activities have different meanings. One tank can appear in multiple records. This activity does not establish water quality or a verified repair.",
 "FS-185":"The permit source includes industrial operations. Quantities and dates concern the reported application. Installed equipment and present operating status are unknown.",
 "FS-186":"The city records several classes of devices. A filing date does not establish the inspection outcome. Device numbers are excluded.",
 "FS-188":"The care-site record and city building record agree on one building and physical tax lot. A single PLUTO parcel also matches. Editions may differ in date. This does not verify a provider, owner or tenant.",
 "FS-189":lotLimits,
 "FS-190":benchmarkLimits,
 "FS-191":"The boiler filing reports a building number only. The matching city building and tax lot were checked separately. Reported defects concern that inspection. A later correction or current condition remains unknown.",
 "FS-192":"Approved permit records can repeat a job estimate. An estimate is not the amount paid. Issuance does not confirm completion.",
 "FS-193":"An electrical application describes the reported work. Review its status and dates before relying on it. An application alone cannot confirm installation."
};
function buildingValueLabel(d,id,col){
 const labels={base_bbl:"Physical tax lot",bin:"Building ID",bbl:"Tax lot",lotarea:"Lot area (sq ft)",bldgarea:"Building area on lot (sq ft)",landuse:"Land use code",ownertype:"Ownership type code",
  bldgclass:"Building class",areasource:"Area source code",numbldgs:"Buildings on lot",numfloors:"Reported floor count",assessland:"Assessed land value (USD)",assesstot:"Total assessment (USD)",
  exempttot:"Exempt amount (USD)",yearbuilt:"Year built",yearalter1:"First alteration year field",yearalter2:"Second alteration year field",firm07_flag:"2007 floodplain flag",pfirm15_flag:"2015 preliminary floodplain flag",version:"PLUTO version"};
 return labels[col]||waterLabel[col]||d.definitions[id].labels?.[col]||col
}
const waterBoundary="The city reports these records for the same building and tax lot. A match does not establish who owns or uses the equipment, who was responsible for an inspection, or present compliance.";
const distributionBoundary="Distribution system samples describe the public supply. They do not establish water quality inside any building.";
const waterLabel={
 row:"Source row",uid:"City facility ID",facname:"Reported facility",boro:"Borough",zipcode:"ZIP",address:"Address",facsubgrp:"Group",factype:"Site type",
 capacity:"Reported capacity",captype:"Unit",datasource:"Source agency record",overagency:"Oversight agency",optype:"Operator type",
 reported_organization:"Reported operator",bin_bbl:"Building / tax lot",address_candidates:"CMS address candidates",
 system_id:"System ID",date_registered:"Registered",activeequipment:"Active equipment at publication",sampledates:"Reported Legionella test dates",
 inspection_date:"Inspected",inspection_type:"Inspection type",violation_code:"Violation code",law_section:"Cited provision",violation_type:"Violation category",
 activity_type:"Activity",activity_year:"Activity year",status:"Reported status",number_of_dwt:"Reported tanks",compliance_year:"Compliance year",date_of_occurrence:"Occurrence date",
 requestid:"Request ID",applicationid:"Application ID",requesttype:"Request",issuedate:"Issue date",expirationdate:"Expiry date",primaryfuel:"Primary fuel",secondaryfuel:"Secondary fuel",quantity:"Reported quantity",
 device_type:"Device type",device_status:"Device status",status_date:"Status date",equipment_type:"Equipment type",periodic_report_year:"Periodic report year",
 cat1_report_year:"Category 1 year",cat1_latest_report_filed:"Category 1 filed",cat5_latest_report_filed:"Category 5 filed",periodic_latest_inspection:"Latest periodic inspection",
 sampledatetime:"Sample date and time",borough:"Borough",sample_type:"Sample type",analyte:"Parameter",final:"Published result",units:"Units",resultstatus:"Result status"
};
function waterRoute(p={}){return route("commercial",{context:"building-water",...p})}
const waterSiteListFields=["q","family","type","boro","source","ccn","page"];
function waterListBookmark(p){
 const q=new URLSearchParams();
 for(const k of waterSiteListFields)if(p[k])q.set(k,p[k]);
 return q.toString()
}
function waterListReturn(value){
 const q=new URLSearchParams(value||""),out=Object.fromEntries(q);
 need(Object.keys(out).every(k=>waterSiteListFields.includes(k)&&q.getAll(k).length===1&&out[k].length<=100)&&
  (!out.page||/^[1-9][0-9]{0,3}$/.test(out.page))&&
  ((!out.source&&!out.ccn)||(keys.includes(out.source)&&/^[A-Z0-9]{6}$/.test(out.ccn||""))),
  "Invalid city site return scope.");
 return out
}
function waterValues(row,columns){
 need(Array.isArray(row)&&row.length===columns.length,"Unexpected water evidence fields.");
 return Object.fromEntries(columns.map((c,i)=>[c,row[i]]))
}
function waterIndex(d){
 need(d.version===1&&keys.every(k=>d.directories[k]===sourcePins[k][3])&&d.sites.length===d.summary.sites&&
  Object.keys(d.properties).length===d.summary.properties&&d.distribution.length===d.summary.distribution&&
  d.incidence.series.national.rows.length===26&&d.incidence.series.jurisdictions.rows.length===624,"Unverified edition.");
 const sites=d.sites.map(row=>{
  const info=waterValues(row,d.columns["FS-182"]),k=info.bin_bbl;
  need(!k||/^[1-5][0-9]{6}[/][1-5][0-9]{9}$/.test(k)&&Object.hasOwn(d.properties,k),"Invalid property key.");
  const records=k?{...d.properties[k]}:{};
  if(records["FS-188"]){
   const lot=k.split("/")[1];
   need(d.parcels?.[lot]?.length===1,"Verified parcel record missing.");
   records["FS-189"]=d.parcels[lot]
  }
  return {...info,records}
 });
 need(new Set(sites.map(s=>s.row)).size===sites.length,"Ambiguous city site.");
 return sites.sort((a,b)=>a.facname.localeCompare(b.facname)||a.row.localeCompare(b.row))
}
function waterOptions(rows,key,all){
 return [["",all],...[...new Set(rows.map(r=>r[key]).filter(Boolean))].sort().map(s=>[s,s])]
}
function waterForm(p,fields,label){
 const form=node("form","search-form water-form"),submit=node("button",null,label);
 submit.type="submit";add(form,add(node("div","filterbar"),fields,submit));
 form.addEventListener("submit",e=>{e.preventDefault();location.hash=waterRoute({...p,...Object.fromEntries(new FormData(form))})});
 return form
}
function waterPage(p,rows,per=25){
 const total=Math.ceil(rows.length/per)||1,page=Math.min(Number(p.page||1),total),nav=controls();
 if(page>1)nav.append(link("Previous page",waterRoute({...p,page:page-1}),"button secondary"));
 nav.append(node("span","small","Page "+n(page)+" of "+n(total)));
 if(page<total)nav.append(link("Next page",waterRoute({...p,page:page+1}),"button secondary"));
 return {subset:rows.slice((page-1)*per,page*per),nav}
}
function waterCode(d,sid,rows){
 const idx=d.columns[sid].indexOf("violation_code");
 return idx<0?0:rows.filter(r=>r[idx]).length
}
const distributionArchiveEdition=Object.freeze({publisherEdition:"2026-11-09",capturedUtc:"2026-12-15T12:14:09.294172+00:00"});
function historicalDistributionExportFields(d,columns,row){
 const archive=d.measurementArchive;
 if(!archive)return [];
 const query=waterRoute({view:"supply",month:archive.month,record:row[columns.indexOf("row")],pack:d.measurementDigest});
 return [archive.month,archive.publisherEdition,archive.capturedUtc,new URL(query,location.origin+location.pathname).href]
}
function waterExport(d,sid,rows,k="",oneRecord=false){
 const src=d.sources[sid],header=d.columns[sid];
 const historical=sid==="FS-184"&&d.measurementArchive;
 csv("FacilitySignal-"+sid+(oneRecord?"-exact-record.csv":"-records.csv"),[[...header,"source_dataset","source_updated_utc","building_lot","evidence_sha256","scope",...(historical?["collection_month","publisher_edition","archive_captured_utc","record_url"]:[])],
  ...rows.map(r=>[...r,src.dataset,src.rows_updated_utc,sid==="FS-189"?k.split("/")[1]:k,d.measurementDigest||waterPin.sha,sid==="FS-184"?distributionBoundary:buildingScopes[sid]||waterBoundary,...(historical?historicalDistributionExportFields(d,header,r):[])])])
}
function waterSource(d,id){
 const {dataset,rows_updated_utc,finished}=d.sources[id],def=d.definitions[id];
 const fields=add(node("details","water-record"),node("summary",null,"Source and field definitions"),
  node("p","small",def.name+" · "+def.agency+" · NYC Open Data "+dataset+" · updated "+rows_updated_utc.slice(0,10)+" · retrieved "+finished.slice(0,10)+" · "+def.frequency),
  facts(Object.entries(def.fields).map(([key,txt])=>[buildingValueLabel(d,id,key),txt||"See the publisher’s data dictionary."])),
  node("p","small","Source row is the city’s row identifier for this edition. Blank fields are unknown. City agencies retain their data. This independent summary carries no city endorsement or warranty."));
 return fields
}
function waterSiteLocation(r){
 const tail=[r.boro,r.zipcode].filter(Boolean).join(", ");
 const street=r.address||"Street address not reported";
 return tail?street+(r.address?", ":" · ")+tail:street
}
function waterSiteBoundary(pair){
 return (pair?waterBoundary:"This city site record has no usable building and tax lot pair. No equipment or inspection records can be linked by that identifier.")+" Property title remains unverified."
}
function waterFilters(sites,p){
 const text=(p.q||"").trim().toUpperCase();
 return sites.filter(r=>(!p.type||r.factype===p.type)&&(!p.boro||r.boro===p.boro)&&
  (!p.family||r.records[p.family]?.length)&&
  (!p.source||r.address_candidates.some(([k,id])=>k===p.source&&id===p.ccn))&&
  (!text||[r.facname,r.address,r.zipcode,r.reported_organization,r.bin_bbl,r.uid].some(x=>String(x??"").toUpperCase().includes(text))))
}
function waterTowerReview(d,sites){
 const pairs=new Map(),values=[];
 for(const site of sites){
  if(!site.bin_bbl)continue;
  if(!pairs.has(site.bin_bbl))pairs.set(site.bin_bbl,new Set());
  pairs.get(site.bin_bbl).add(site.row)
 }
 for(const [pair,siteRows] of pairs){
  const records=d.properties[pair],groups=new Map();
  for(const family of ["FS-094","FS-095"]){
   for(const raw of records[family]||[]){
    const row=waterValues(raw,d.columns[family]),id=String(row.system_id??"").trim();
    if(!groups.has(id))groups.set(id,{"FS-094":[],"FS-095":[]});
    groups.get(id)[family].push(row.row)
   }
  }
  for(const [id,group] of groups){
   const reg=group["FS-094"],ins=group["FS-095"];
   const status=!id?"Missing system ID. Rows cannot be linked.":!reg.length?"Inspection rows only. Check registry history.":!ins.length?"Registration rows only. Request inspection records.":"Both sources report the ID. Review inspection details.";
   values.push([pair,id,reg.length,ins.length,status,reg.join(" | "),ins.join(" | "),[...siteRows].join(" | ")])
  }
 }
 return values
}
function waterTowerCoverage(towers){
 const pairs=new Set(),out={properties:0,registered:0,registeredWithInspections:0,inspectionOnly:0,registrationRows:0,inspectionRows:0,unlinkedRows:0};
 for(const [pair,id,reg,ins] of towers){
  pairs.add(pair);
  out.registrationRows+=reg;
  out.inspectionRows+=ins;
  if(!id){out.unlinkedRows+=reg+ins;continue}
  if(reg){out.registered++;if(ins)out.registeredWithInspections++}
  else if(ins)out.inspectionOnly++;
 }
 out.properties=pairs.size;
 return out
}
function towerInspectionBreakdown(d,rows,back){
 const byPair=new Map(),groups=new Map(),family="FS-095";
 for(const site of rows){
  if(!site.bin_bbl||!site.records[family]?.length)continue;
  if(!byPair.has(site.bin_bbl))byPair.set(site.bin_bbl,[]);
  byPair.get(site.bin_bbl).push(site)
 }
 for(const [pair,sites] of byPair){
  const site=sites[0],resolve=waterExactRecordResolver(d,site,{family,back},family);
  for(const raw of site.records[family]){
   const record=waterValues(raw,d.columns[family]),label=record.violation_type||"Type not reported";
   if(!groups.has(label))groups.set(label,[]);
   groups.get(label).push({pair,sites,raw,record,href:resolve(record.row)})
  }
 }
 const box=add(node("details","evidence-breakdown"),node("summary",null,"Review inspection rows by reported violation type"));
 box.append(node("p","small","The city may report multiple rows for one inspection. A missing type does not mean no violation. Shared building and lot pairs count once per type. Links open the source row through one matching city listing. Check all listings before attributing responsibility."));
 for(const [label,items] of [...groups].sort(([a],[b])=>a.localeCompare(b))){
  items.sort((a,b)=>String(b.record.inspection_date||"").localeCompare(String(a.record.inspection_date||""))||a.record.row.localeCompare(b.record.row));
  const count=new Set(items.map(x=>x.pair)).size;
  const part=lazyEvidence(label+" · "+n(items.length)+" rows · "+n(count)+" building/lot pairs",()=>{
   const tab=node("div"),state=node("span","small");
   state.setAttribute("aria-live","polite");
   let start=0;
   const prev=button("Previous records",()=>show(start-20),"secondary"),next=button("More records",()=>show(start+20),"secondary");
   function show(index){
    start=index;prev.disabled=start===0;next.disabled=start+20>=items.length;
    state.textContent=n(start+1)+"–"+n(Math.min(start+20,items.length))+" of "+n(items.length);
    const t=table(["Open inspection row","Violation code","System ID","Building / lot","Source row"],items.slice(start,start+20).map(({pair,record:r,href})=>[
     href?link(r.inspection_date?.slice(0,10)||"Open record",href):"Unresolved",r.violation_code||"Not reported",r.system_id||"Missing",pair,r.row]));
    t.tabIndex=0;t.setAttribute("role","region");t.setAttribute("aria-label",label+" inspection rows");
    tab.replaceChildren(t)
   }
   show(0);
   const source=d.sources[family];
   return [button("Export these inspection rows",()=>csv("facilitysignal-tower-inspections.csv",[
    ["building_lot","matching_site_keys",...d.columns[family],"dataset","edition","sha256","source_row_url","scope"],
    ...items.map(({pair,sites,raw,href})=>[pair,sites.map(s=>s.row).join(" | "),...raw,source.dataset,source.rows_updated_utc,waterPin.sha,href?new URL(href,location.origin+location.pathname).href:"",waterBoundary])
   ]),"secondary"),add(controls(),prev,state,next),tab]
  });
  box.append(part)
 }
 return box
}

function waterList(d,sites,p){
 const types=waterOptions(sites,"factype","All site types"),boroughs=waterOptions(sites,"boro","All boroughs");
 need((!p.family||Object.hasOwn(waterFamilies,p.family))&&(!p.boro||boroughs.some(x=>x[0]===p.boro))&&
  (!p.type||types.some(x=>x[0]===p.type)),"Unknown building filter.");
 const back=waterListBookmark(p),rows=waterFilters(sites,p),properties=[...new Set(rows.map(r=>r.bin_bbl).filter(Boolean))];
 const siteHref=r=>waterRoute({family:p.family,site:r.row,back});
 const {subset,nav}=waterPage(p,rows);
 if(p.source)app.append(panel("CMS address review",node("p",null,"Showing city records with the same reported street and ZIP as "+sourceLabel(p.source)+" · NY "+p.ccn+". A shared address may be administrative. Facility identity and equipment use remain unverified."),
  link("Return to provider",route("facility",{source:p.source,state:"NY",ccn:p.ccn}))));
 app.append(panel("Find New York City facilities",waterForm({source:p.source,ccn:p.ccn},[
  field("Facility, operator, address, ZIP, building or lot","q",p.q),
  field("Borough","boro",p.boro||"",boroughs),field("Site type","type",p.type||"",types),
  field("Property evidence","family",p.family||"",[["","All sites"],...Object.entries(waterFamilies)])],"Find city sites"),
  link("Clear filters",waterRoute({source:p.source,ccn:p.ccn})),node("p","small","City Planning reports hospitals and nursing homes. Building records require the same building identification number (BIN) and borough, block and lot (BBL). Some sites share buildings or report administrative addresses. Missing records leave coverage unknown.")));
 const section=panel(n(rows.length)+" city site records",facts([["Distinct building and lot pairs",n(properties.length)],["Site records without a usable pair",n(rows.filter(r=>!r.bin_bbl).length)],
  ["Pairs corroborated by building and parcel data",n(properties.filter(k=>d.properties[k]["FS-188"]).length)],
  ["Pairs with equipment, permit or benchmark evidence",n(properties.filter(k=>Object.keys(d.properties[k]).some(id=>id!=="FS-188")).length)]]));
 if(rows.length){
  const towers=waterTowerReview(d,rows);
  if(towers.length){
   const c=waterTowerCoverage(towers);
   section.append(node("h3",null,"Cooling tower evidence for matching sites"),
    facts([["Building/lot pairs with tower evidence",n(c.properties)],
     ["Registered building/lot + system ID groups",n(c.registered)],
     ["Registered groups also in inspection source",n(c.registeredWithInspections)],
     ["Inspection-only building/lot + system ID groups",n(c.inspectionOnly)],
     ["Original registration rows",n(c.registrationRows)],
     ["Original inspection rows",n(c.inspectionRows)],
     ["Original rows without a linkable system ID",n(c.unlinkedRows)]]),
    node("p","small","Counts cover the entire filtered result. Shared properties count once. An inspection row can repeat a visit; missing records do not establish compliance or equipment use."),
    button("Export cooling tower review CSV",()=>csv("FacilitySignal-tower-review.csv",[
     ["building_lot","system_id","registration_rows","inspection_rows","review","registration_source_rows","inspection_source_rows","matching_city_site_rows","registration_dataset","registration_updated_utc","inspection_dataset","inspection_updated_utc","evidence_sha256","scope"],
     ...towers.map(row=>[...row,d.sources["FS-094"].dataset,d.sources["FS-094"].rows_updated_utc,d.sources["FS-095"].dataset,d.sources["FS-095"].rows_updated_utc,waterPin.sha,"Property evidence only. Counts are source rows. Verify current operation, responsibility and compliance independently."])
    ]),"secondary"))
   if(c.inspectionRows)section.append(towerInspectionBreakdown(d,rows,back));
  }
  const columns=d.columns["FS-182"].filter(x=>x!=="address_candidates");
  section.append(button("Export matching sites CSV",()=>csv("FacilitySignal-city-sites.csv",[[...columns,"site_url","city_dataset","updated_utc","evidence_sha256","limits"],...rows.map(r=>[
   ...columns.map(k=>r[k]),new URL(siteHref(r),location.origin+location.pathname).href,d.sources["FS-182"].dataset,d.sources["FS-182"].rows_updated_utc,waterPin.sha,waterBoundary])])),
   namedTable("water-sites","New York City sites",["Facility","Reported address","Building / lot","Records at this property"],subset.map(r=>[
    add(node("div"),link(r.facname,siteHref(r)),node("small",null,r.factype)),
    waterSiteLocation(r),r.bin_bbl||"Unresolved",
    Object.entries(r.records).map(([k,v])=>waterFamilies[k]+" ("+n(v.length)+")").join(" · ")||"None linked"])),nav)
 }else section.append(node("p",null,"No site matched this search. Coverage outside these city records remains unknown."));
 section.append(waterSource(d,"FS-182"));app.append(section)
}
function waterComparison(d,sites,r,p){
 const choice=field("Compare with another city site","other",p.other||"",[["","Select a site"],...sites.filter(s=>s!==r).map(s=>[s.row,s.facname+" · "+(s.address||waterSiteLocation(s))])]);
 const form=waterForm({site:r.row,family:p.family,back:p.back},[choice],"Compare sites");
 const section=panel("Compare property evidence",form);
 if(p.other){
  const other=sites.find(s=>s.row===p.other);
  need(other&&other!==r,"Invalid second city site.");
  const pair=[r,other],same=r.bin_bbl&&r.bin_bbl===other.bin_bbl;
  const rows=[["Facility",...pair.map(s=>s.facname)],["City source row",...pair.map(s=>s.row)],["Building / lot",...pair.map(s=>s.bin_bbl||"Unresolved")],
   ["Institutional operator",...pair.map(s=>s.reported_organization||"Unknown or withheld")],["Site type",...pair.map(s=>s.factype)],
   ...Object.entries(waterFamilies).map(([sid,label])=>[label,...pair.map(s=>s.records[sid]?.length||"None linked")])];
  if(!same&&r.bin_bbl&&other.bin_bbl&&r.bin_bbl.split("/")[1]===other.bin_bbl.split("/")[1])section.append(node("p","small","Both sites report the same tax lot. Count shared parcel assessments only once."));
  if(same)section.append(node("p","notice","Both site records point to the same building and lot. The property records are shared and should only be counted once."));
  const annual=pair.map(site=>(site.records["FS-190"]||[]).map(x=>waterValues(x,d.columns["FS-190"])));
  const years=[...new Set(annual[0].map(x=>x.report_year))].filter(y=>annual.every(batch=>batch.filter(r=>r.report_year===y).length===1)).sort().reverse();
  if(years.length){
   const y=years[0],two=annual.map(batch=>batch.find(r=>r.report_year===y));
   for(const column of ["water_use_all_water_sources","site_eui_kbtu_ft","electricity_use_grid_purchase_1","direct_ghg_emissions_metric","hospital_general_medical_4","hospital_general_medical_6"]){
    rows.push([y+" · "+buildingValueLabel(d,"FS-190",column),...two.map(r=>r[column]||"Unknown")])
   }
   section.append(node("p","small","Latest shared reporting year with one filing per site. "+benchmarkLimits))
  }else section.append(node("p","small","No shared year with one qualified building benchmark at both sites."));
  section.append(namedTable("water-compare","Property comparison",["Evidence","First site","Second site"],rows),
   node("p","small","Counts refer to source rows at each building and lot. No record linked leaves equipment and compliance unknown."),
   add(controls(),button("Export comparison CSV",()=>csv("FacilitySignal-building-comparison.csv",[["evidence","first_site","second_site","same_property","edition_sha256","scope"],...rows.map(row=>[...row,same?"yes":r.bin_bbl&&other.bin_bbl?"no":"unknown",waterPin.sha,waterBoundary])])),
    link("Open second site",waterRoute({site:p.other,back:p.back}),"button secondary")))
 }
 return section
}
const waterExactFamilies=["FS-094","FS-095","FS-183","FS-185","FS-186","FS-188","FS-189","FS-190","FS-191","FS-192","FS-193"];
// One edition-bound route for both native drill-through and shareable CSV links.
function waterExactRecordResolver(d,r,p,family){
 const columns=d.columns[family],index=columns?.indexOf("row")??-1,counts=new Map();
 if(index>=0&&waterExactFamilies.includes(family)){
  for(const v of r.records[family]||[])counts.set(v[index],(counts.get(v[index])||0)+1)
 }
 return id=>typeof id==="string"&&/^[A-Za-z0-9_.~-]{1,100}$/.test(id)&&counts.get(id)===1?
  waterRoute({site:r.row,family,record:id,pack:waterPin.sha,from_family:p.family,page:p.page,other:p.other,back:p.back}):null
}
function waterRecordLinkExport(d,r,p,family,base,resolve=waterExactRecordResolver(d,r,p,family)){
 const rows=r.records[family]||[],index=d.columns[family]?.indexOf("row")??-1,src=d.sources[family];
 const values=[];
 if(index>=0)for(const row of rows){
  const href=resolve(row[index]);if(!href)continue;
  values.push([r.row,r.bin_bbl,waterFamilies[family],row[index],src.dataset,src.rows_updated_utc,waterPin.sha,
   new URL(href,base).href,buildingScopes[family]||waterBoundary])
 }
 return {unlinked:rows.length-values.length,values}
}
function waterExactSelection(d,r,p){
 need(p.pack===(d.measurementDigest||waterPin.sha)&&waterExactFamilies.includes(p.family)&&/^[A-Za-z0-9_.~-]{1,100}$/.test(p.record||""),
  "This exact city source reference could not be verified for the retained edition.");
 const columns=d.columns[p.family],i=columns?.indexOf("row")??-1;
 const rows=i<0?[]:(r.records[p.family]||[]).filter(row=>row[i]===p.record);
 need(rows.length===1,"This property does not have one exact matching city source row. No other record was substituted.");
 return rows[0]
}
function waterExactPublisher(family,dataset){
 if(family==="FS-094"&&dataset==="y4fw-iqfr")return "https://data.cityofnewyork.us/City-Government/NYC-Cooling-Tower-Registrations/y4fw-iqfr";
 if(family==="FS-095"&&dataset==="f9wb-g8mb")return "https://data.cityofnewyork.us/Health/NYC-Cooling-Tower-System-Inspection-Results/f9wb-g8mb/data";
 return null
}
function waterExactDetail(d,r,p){
 const row=waterExactSelection(d,r,p),cols=d.columns[p.family],src=d.sources[p.family];
 const publisher=waterExactPublisher(p.family,src.dataset),sourceLink=publisher?node("a","button secondary","Open current NYC Open Data dataset"):null;
 if(sourceLink){sourceLink.href=publisher;sourceLink.target="_blank";sourceLink.rel="noopener noreferrer"}
 const back=waterRoute({site:r.row,family:p.from_family,page:p.page,other:p.other,back:p.back});
 const scope=buildingScopes[p.family]||(p.family==="FS-094"?"The registration can contain reported test dates, not test results or illness information.":"This is one source row, not a distinct inspection count. A reported code does not establish a hearing outcome or current compliance.");
 const sec=panel(buildingScopes[p.family]?waterFamilies[p.family]+" · Exact source row":"Exact cooling tower source row",
  link("Return to building records",back,"button secondary"),
  node("p",null,scope),facts([["City care-site record",r.facname],["City care-site source row",r.row],[buildingScopes[p.family]?"Care site building / lot":"Building / lot",r.bin_bbl],
   ["Source family",waterFamilies[p.family]],["NYC Open Data dataset",src.dataset],["Retained source updated",src.rows_updated_utc]]),
  facts(cols.map((col,i)=>[buildingValueLabel(d,p.family,col),row[i]])),
  sourceLink?add(node("div","notice"),sourceLink,node("p","small","The publisher dataset may have changed since this retained edition. Export the retained row for the exact evidence shown here.")):null,
  button("Export exact city record CSV",()=>waterExport(d,p.family,[row],r.bin_bbl,true),"secondary"),
  waterSource(d,p.family));
 sec.id="water-exact-record";app.append(sec)
}
function cityEditionRows(before,after){
 const groups=new Map(),remaining=new Set(before),out=[];
 for(const row of before){
  const key=JSON.stringify(row.slice(1));
  if(!groups.has(key))groups.set(key,[]);
  groups.get(key).push(row)
 }
 for(const row of after){
  const match=groups.get(JSON.stringify(row.slice(1)))?.pop();
  if(match)remaining.delete(match);
  else out.push(["Current only",row])
 }
 for(const row of remaining)out.push(["December 14 only",row]);
 return out
}
function cityChanges(d,r,signal){
 const section=node("div"),status=node("p","small","Compare reported fields in five city datasets against December 14. A revision can appear as a row in each edition. A missing row does not establish that a condition ended.");
 status.setAttribute("role","status");
 const show=button("Review building changes",async()=>{
  show.disabled=true;status.textContent="Checking the December 14 archive…";
  try{
   const prior=await exact(originalWaterPin.file,originalWaterPin.sha,signal);
   if(signal.aborted)return;
   const old=waterIndex(prior).find(s=>s.row===r.row);
   need(old&&old.bin_bbl===r.bin_bbl,"Building mismatch");
   const exported=[],summary=[];
   for(const family of ["FS-094","FS-185","FS-186","FS-191","FS-192"]){
    need(JSON.stringify(prior.columns[family])===JSON.stringify(d.columns[family]),"Fields differ");
    const changes=cityEditionRows(old.records[family]||[],r.records[family]||[]);
    const current=changes.filter(([side])=>side==="Current only").length;
    summary.push([waterFamilies[family],n(current),n(changes.length-current)]);
    for(const [side,row] of changes){
     const [edition,pack]=side==="Current only"?[d,waterPin.sha]:[prior,originalWaterPin.sha];
     const ref={site:r.row,family,record:row[0],pack};
     waterExactSelection({...edition,measurementDigest:pack},side==="Current only"?r:old,ref);
     exported.push([r.row,r.bin_bbl,family,waterFamilies[family],side,row[0],edition.sources[family].rows_updated_utc,
      pack,new URL(waterRoute(ref),location.href).href,JSON.stringify(waterValues(row,edition.columns[family])),buildingScopes[family]||waterBoundary])
    }
   }
   status.textContent="Counts compare reported values, including repeated rows. A change to the row ID alone is ignored. A revised record may count in both editions. Check both editions before drawing conclusions.";
   show.remove();
   section.append(facts(summary.map(([name,now,old])=>[name,now+" current only · "+old+" December 14 only"])));
   if(exported.length)section.append(button("Export building changes CSV",()=>csv("FacilitySignal-building-changes.csv",[
    ["site","building_lot","family","source","edition","row","source_updated_utc","evidence_sha256","record_url","reported_fields","scope"],...exported]),"secondary"))
  }catch(e){
   if(!signal.aborted){status.textContent="Could not verify both editions. No comparison is available.";show.disabled=false}
  }
 },"secondary");
 return add(section,show,status)
}
function waterSite(d,sites,p,signal){
 const r=sites.find(v=>v.row===p.site);
 need(r,"City site reference unavailable for this edition.");
 const k=r.bin_bbl,[bin,bbl]=k.split("/");
 if(Object.hasOwn(p,"record"))return waterExactDetail(d,r,p);
 const drill=panel(r.facname,link("Return to city sites",waterRoute(waterListReturn(p.back))),
  facts([["Reported site type",r.factype],["Building and tax lot check",r.records["FS-188"]?"Confirmed in city building and parcel records":k?"Site record only. Independent match unresolved.":"Identifiers missing or incomplete"],["Reported address",waterSiteLocation(r)],["Building ID (BIN)",bin||"Unresolved"],["Tax lot (BBL)",bbl||"Unresolved"],
   ["Reported institutional operator",r.reported_organization||"Unknown or withheld"],["Operator type",r.optype],["Oversight",r.overagency],
   ["Reported capacity",r.capacity],["Capacity unit",r.captype],["City facility ID",r.uid],["Source agency record",r.datasource],["Source row",r.row]]),
  node("p","notice",waterSiteBoundary(k)),waterSource(d,"FS-182"));
 if(k&&waterPin.sha!==originalWaterPin.sha)drill.append(cityChanges(d,r,signal));
 app.append(drill,waterComparison(d,sites,r,p));
 const others=k?sites.filter(x=>x.row!==r.row&&x.bin_bbl===k):[];
 if(others.length)drill.append(node("h3",null,"Other records at this building and lot"),add(controls(),others.map(x=>link(x.facname,waterRoute({site:x.row,back:p.back})))));
 if(r.address_candidates.length){
  app.append(panel("CMS address candidates",node("p","small","Reported street and ZIP agree. Verify provider identity independently before using the city evidence."),
   table(["Category","NY provider record","Directory date"],r.address_candidates.map(([src,id,date])=>[sourceLabel(src),link(id,route("facility",{source:src,state:"NY",ccn:id,return:location.hash})),date]))))
 }
 const available=Object.keys(waterFamilies).filter(id=>r.records[id]?.length),chosen=p.family||available[0];
 need(!p.family||available.includes(p.family),"No matching evidence group at this property.");
 if(!chosen){
  app.append(panel("Property records",node("p",null,k?"No reviewed records linked to this pair. Coverage remains unknown.":"A usable building and lot pair was unavailable. No equipment has been assigned.")));return
 }
 app.append(panel("Building records",namedTable("water-summary","Building records by source",["Source","Source rows","Rows with a violation code"],available.map(id=>[
  link(waterFamilies[id],waterRoute({site:p.site,family:id,back:p.back})),n(r.records[id].length),["FS-095","FS-183"].includes(id)?n(waterCode(d,id,r.records[id])):"Not applicable"])),
  node("p","small","Counts refer to source rows. A system or inspection can appear more than once. A registration or filing alone does not show the equipment currently operates.")));
 const scope={
  ...buildingScopes,
  "FS-094":"The registry excludes decommissioned systems. Test dates show when a Legionella water test was reported. The registry provides no test result or illness information.",
  "FS-095":"An inspection can have multiple rows. A blank code means the row has no reported code. A citation does not establish the outcome of a hearing or an unresolved violation."
 };
 const raw=r.records[chosen],columns=d.columns[chosen],dateKey={"FS-094":"date_registered","FS-095":"inspection_date","FS-183":"activity_year","FS-185":"issuedate","FS-186":"status_date",
  "FS-190":"report_year","FS-191":"inspection_date","FS-192":"issued_date","FS-193":"filing_date"}[chosen];
 const dated=raw.map(v=>waterValues(v,columns));
 const order=v=>{const t=String(v||""),m=/^(\d{1,2})[/](\d{1,2})[/](\d{4})(?: |$)/.exec(t);return m?m[3]+"-"+m[1].padStart(2,"0")+"-"+m[2].padStart(2,"0"):t};
 if(dateKey)dated.sort((a,b)=>order(b[dateKey]).localeCompare(order(a[dateKey])));
 const {subset,nav}=waterPage({...p,family:chosen},dated,10);
 const sec=panel(waterFamilies[chosen],node("p",null,scope[chosen]),
  button("Export building records CSV",()=>waterExport(d,chosen,raw,k)),waterSource(d,chosen),nav);
 const exactRecord=waterExactRecordResolver(d,r,p,chosen);
 if(waterExactFamilies.includes(chosen)){
  const index=waterRecordLinkExport(d,r,p,chosen,location.origin+location.pathname,exactRecord);
  if(index.values.length)sec.append(button("Export links to building source rows (CSV)",()=>csv("FacilitySignal-"+chosen+"-source-row-links.csv",[
   ["city_site_row","site_building_lot","source_family","source_row","source_dataset","source_updated_utc","evidence_sha256","record_url","scope"],...index.values]),"secondary"));
  if(index.unlinked)sec.append(node("p","small",n(index.unlinked)+" source rows have no unique shareable link. The building records CSV retains those rows."));
 }
 const registered=new Set((r.records["FS-094"]||[]).map(row=>row[d.columns["FS-094"].indexOf("system_id")]).filter(Boolean));
 for(const row of subset){
  const details=add(node("details","water-record"),node("summary",null,[dateKey?row[dateKey]?.slice(0,10)||"Date unknown":waterFamilies[chosen],row.system_id?"System "+row.system_id:row.activity_type||row.requesttype||row.device_type||row.work_type||row.pressure_type||row.primary_property_type||row.filing_type||row.version||row.bin||"Record",row.violation_code||row.device_status||row.status||row.report_status||row.permit_status||row.job_status||""].filter(Boolean).join(" · ")),
   facts(columns.map(col=>[buildingValueLabel(d,chosen,col),row[col]])));
  if(chosen==="FS-095")details.append(node("p","small",registered.has(row.system_id)?"System ID also appears in the registration extract for this building and lot.":"No matching registration verified for this system at this building and lot."));
  const href=exactRecord(row.row);
  if(href)details.append(link("Open exact source row "+row.row,href));
  if(row===subset[0])details.open=true;
  sec.append(details)
 }
 sec.id="water-property-records";app.append(sec)
}
function distributionSelection(rows,p,digest=waterPin.sha){
 need(p.pack===digest&&/^[A-Za-z0-9_.~-]{1,100}$/.test(p.record||""),"Invalid distribution result edition or identifier.");
 const matches=rows.filter(r=>r.row===p.record);
 need(matches.length===1,"No unique measurement in this selection. No other result was substituted.");
 return matches[0]
}
function cityPermitIndex(d,sites){
 const catalog=new Map(),ids=new Set(),rows=[];
 for(const s of sites){
  if(!s.records["FS-192"])continue;
  if(!catalog.has(s.bin_bbl))catalog.set(s.bin_bbl,[]);
  catalog.get(s.bin_bbl).push(s)
 }
 for(const [pair,group] of Object.entries(d.properties)){
  for(const source of group["FS-192"]||[]){
   const r=waterValues(source,d.columns["FS-192"]),linked=catalog.get(pair);
   need(linked?.length&&group["FS-188"]&&r.row&&!ids.has(r.row)&&r.job_filing_number&&r.issued_date,
    "The permit and property could not be verified.");
   ids.add(r.row);
   rows.push({...r,pair,linked,source,year:r.issued_date.slice(0,4)})
  }
 }
 need(rows.length===d.summary.records["FS-192"],"Incomplete permit coverage.");
 return rows.sort((a,b)=>b.issued_date.localeCompare(a.issued_date)||a.row.localeCompare(b.row))
}
function cityPermitRows(rows,p){
 const q=(p.q||"").trim().toUpperCase();
 return rows.filter(r=>(!p.trade||r.work_type===p.trade)&&(!p.year||r.year===p.year)&&
  (!p.reason||r.filing_reason===p.reason)&&(!p.status||r.permit_status===p.status)&&
  (!q||[r.pair,r.job_filing_number,...r.linked.flatMap(s=>[s.facname,s.address,s.boro,s.zipcode])].some(v=>String(v||"").toUpperCase().includes(q))))
}
function cityPermits(d,sites,p){
 const family="FS-192",src=d.sources[family],cols=d.columns[family],all=cityPermitIndex(d,sites);
 const filters=[["Work type","trade","work_type","All work types"],["Issue year","year","year","All years"],
  ["Filing reason","reason","filing_reason","All reasons"],["Reported status","status","permit_status","All statuses"]];
 const fields=filters.map(([label,param,key,placeholder])=>{
  const opts=waterOptions(all,key,placeholder);
  need(!p[param]||opts.some(([v])=>v===p[param]),"Unknown permit filter.");
  return field(label,param,p[param]||"",opts)
 });
 const rows=cityPermitRows(all,p);
 const scope="Each row is a city permit record at a matching building and lot. A filing can include several trades or renewals. A shared address does not identify the customer. "+buildingScopes[family];
 const exact=r=>waterRoute({view:"permits",record:r.row,pack:waterPin.sha});
 if(Object.hasOwn(p,"record")){
  const matches=rows.filter(r=>r.row===p.record);
  need(p.pack===(d.measurementDigest||waterPin.sha)&&matches.length===1,"No exact permit matches this edition and search.");
  const r=matches[0];
  const sec=panel("Permit record · "+r.job_filing_number,link("Return to permit results",waterRoute({...p,record:null,pack:null}),"button secondary"),
   node("p","small",scope),facts([["Building / lot",r.pair],["City dataset",src.dataset],["Retained source updated",src.rows_updated_utc],...cols.map(c=>[buildingValueLabel(d,family,c),r[c]])]),
   node("h3",null,"City sites at this building"),node("p","small","Open the same permit in each site’s building history. These links refer to one shared source row."),
   ...r.linked.map(s=>link(s.facname+" · "+s.address,waterRoute({site:s.row,family,record:r.row,pack:d.measurementDigest||waterPin.sha,from_family:family}),"button secondary")),
   button("Export exact permit CSV",()=>waterExport(d,family,[r.source],r.pair,true),"secondary"),waterSource(d,family));
  sec.id="city-permit";app.append(sec);return
 }
 const {subset,nav}=waterPage(p,rows);
 const sec=panel("New York City permit history",node("p","small",scope),
  waterForm({view:"permits"},[field("City site, address, building, lot or filing","q",p.q),...fields],"Filter permits"),
  link("Clear permit filters",waterRoute({view:"permits"})),
  facts([["Permit records",n(rows.length)],["Distinct filing numbers",n(new Set(rows.map(r=>r.job_filing_number)).size)],
   ["Building and lot pairs",n(new Set(rows.map(r=>r.pair)).size)],["City sites at those properties",n(new Set(rows.flatMap(r=>r.linked.map(s=>s.row))).size)]]));
 if(rows.length)sec.append(button("Export matching permits CSV",()=>csv("FacilitySignal-permits.csv",[
  [...cols,"building_lot","city_site_rows","record_url","city_dataset","updated_utc","evidence_sha256","limits"],
  ...rows.map(r=>[...r.source,r.pair,r.linked.map(s=>s.row).join(" | "),new URL(exact(r),location.href).href,src.dataset,src.rows_updated_utc,waterPin.sha,scope])])),
  namedTable("city-permits","Matching city permits",["Filing and issue date","Work and status","City sites at property"],
   subset.map(r=>[add(node("div"),link(r.job_filing_number,waterRoute({...p,record:r.row,pack:waterPin.sha})),node("small",null,r.issued_date.slice(0,10))),
    add(node("div"),r.work_type,node("small",null,r.filing_reason+" · "+r.permit_status)),
    add(node("div"),r.linked.map(s=>s.facname).join(" · "),node("small",null,r.pair))])),nav);
 else sec.append(node("p",null,"No records match these filters in the retained permit history."));
 sec.append(waterSource(d,family));app.append(sec)
}
function waterDistributionRows(values,p){
 const from=p.sample_from||"",to=p.sample_to||"";
 need((!from||fiscalDate(from))&&(!to||fiscalDate(to))&&(!from||!to||from<=to),
  "Invalid sample date range. Enter valid dates with the start on or before the end.");
 return values.filter(r=>{
  if((p.analyte&&r.analyte!==p.analyte)||(p.boro&&(r.borough||"unreported")!==p.boro)||
     (p.sample_type&&r.sample_type!==p.sample_type)||(p.resultstatus&&r.resultstatus!==p.resultstatus))return false;
  if(!from&&!to)return true;
  const day=typeof r.sampledatetime==="string"?r.sampledatetime.split("T",1)[0]:"";
  return fiscalDate(day)&&(!from||day>=from)&&(!to||day<=to)
 }).sort((a,b)=>b.sampledatetime.localeCompare(a.sampledatetime))
}
function waterSampleDateField(label,name,value){
 const input=node("input");input.type="date";input.name=name;input.value=value||"";
 return add(node("label",null,label),input)
}
function waterDistribution(d,p){
 const id="FS-184",columns=d.columns[id],values=d.distribution.map(r=>waterValues(r,columns));
 const options=waterOptions(values,"analyte","All parameters"),areas=waterOptions(values,"borough","All boroughs");
 if(values.some(r=>!r.borough))areas.push(["unreported","Borough not reported"]);
 const types=waterOptions(values,"sample_type","All sample types"),statuses=waterOptions(values,"resultstatus","All statuses");
 need([[p.analyte,options],[p.boro,areas],[p.sample_type,types],[p.resultstatus,statuses]].every(([v,list])=>!v||list.some(([k])=>k===v)),"Invalid water sample filter.");
 const rows=waterDistributionRows(values,p),archive=d.measurementArchive;
 const archiveFacts=()=>facts([["Collection month",archive.month],["NYC publisher edition",archive.publisherEdition],["Archive captured (UTC)",archive.capturedUtc]]);
 const statusNote="The city reports a status for each measurement. A Warning label alone does not confirm a violation or an exposure.";
 if(Object.hasOwn(p,"record")){
  const r=distributionSelection(rows,p,d.measurementDigest),src=d.sources[id];
  const section=panel("Distribution water measurement",
   link("Return to water results",waterRoute({...p,record:null,pack:null}),"button secondary"),
   node("p",null,distributionBoundary+" "+statusNote),
   facts(columns.map(k=>[waterLabel[k],r[k]])),
   facts([["NYC Open Data dataset",src.dataset],["Retained source updated",src.rows_updated_utc]]),
   ...(archive?[archiveFacts()]:[]),
   button("Export exact measurement CSV",()=>waterExport(d,id,[columns.map(c=>r[c])],"",true),"secondary"),waterSource(d,id));
  section.id="water-measurement";app.append(section);return
 }
 const {subset,nav}=waterPage(p,rows);
 const section=panel("Distribution water quality",node("p",null,"New York City · "+(p.month||"September 2026")+". "+distributionBoundary),
  ...(archive?[archiveFacts()]:[]),
  waterForm({view:"supply"},[field("Collection month","month",p.month||"",[["","September 2026"],...Object.keys(distributionMonths).reverse().map(m=>[m,m])])],"Open month"),
  node("p","small","Changing month clears filters. Date ranges apply within the selected month."),
  waterForm({view:"supply",month:p.month},[field("Parameter","analyte",p.analyte||"",options),field("Sample borough","boro",p.boro||"",areas),
   field("Sample type","sample_type",p.sample_type||"",types),field("Result status","resultstatus",p.resultstatus||"",statuses),
   waterSampleDateField("Sample date from","sample_from",p.sample_from),waterSampleDateField("Sample date through","sample_to",p.sample_to)],"Filter water results"),
  node("p","small","Date filters include both endpoints and use the collection date as reported by NYC, without a time-zone conversion."),
  link("Clear measurement filters",waterRoute({view:"supply",month:p.month})),
  node("h3",null,n(rows.length)+(rows.length===1?" matching observation":" matching observations")),node("p","small","One sample can have many measurements. Select a collection time to review and export one result. Missing values remain unknown. "+statusNote));
 if(rows.length)section.append(button("Export water results CSV",()=>waterExport(d,id,rows.map(r=>columns.map(c=>r[c])))),
  namedTable("water-results","Distribution measurements",["Collection time","Borough","Parameter","Published result","Unit","Status","Sample type","Source row"],
   subset.map(r=>[link(r.sampledatetime.replace("T"," ").replace(/\.000$/,""),waterRoute({...p,record:r.row,pack:d.measurementDigest||waterPin.sha})),r.borough,r.analyte,r.final,r.units,r.resultstatus,r.sample_type,r.row])),nav);
 section.append(waterSource(d,id));app.append(section)
}
function waterRates(d,p){
 const data=d.incidence,all=[...data.series.national.rows,...data.series.jurisdictions.rows],area=p.area||"US";
 const places=["US",...[...new Set(data.series.jurisdictions.rows.map(r=>r[0]))].sort()];
 need(places.includes(area),"Invalid CDC reporting area.");
 const selected=all.filter(r=>r[0]===area).sort((a,b)=>b[1]-a[1]);
 const label=area==="US"?"United States":area;
 app.append(panel("Legionnaires’ disease incidence",node("p",null,"Annual reported cases per 100,000 people. These population rates cannot identify an outbreak, an exposure source or risk at an individual facility."),
  waterForm({view:"rates"},[field("Reporting area","area",area,places.map(k=>[k,k==="US"?"United States":k]))],"Show annual rates"),
  node("h3",null,label),node("p","small","New York and New York City are separate CDC reporting areas. CDC marks 2024 and 2025 as provisional."),
  button("Export annual rates CSV",()=>csv("FacilitySignal-Legionnaires-incidence.csv",[[...data.columns,"unit","source","source_sha256","edition","limits","disclaimer"],...selected.map(r=>[...r,"reported cases per 100,000 population",data.publisher,(area==="US"?data.series.national:data.series.jurisdictions).sha256,data.edition,data.scope,data.disclaimer])])),
  namedTable("water-rates","Annual reported incidence",["Year","Cases per 100,000","Publication status"],selected.map(r=>[r[1],r[2],r[3]])),
  node("p","small",data.publisher+" · Legionellosis Surveillance and Trends · "+data.edition+". Historical extract. CDC may revise the figures. "+data.disclaimer)))
}
const distributionMonths={"2025-10":["79f3f1bb403bdf1ce563734408894f990b3e7c7a377e9768ed37154bcc8e9a2c",21054],"2025-11":["be8dac5d6bcf36a5b0f84ee48480157b00c4a4dc55890fad325ecd86c45bbd33",20443],"2025-12":["f0491dffdcdfaade8f50848aff4280c77fe1e5512fe266678f9bed7020aac280",22701],"2026-01":["582fa9a6558486a7da038f2282120e0a6287adbd75aa688ea610370528fcbe3a",20363],"2026-02":["e466dc7d37f63de127fb41cb48af5165b0d9cf397ad3c8f23d779e5fc66f015d",19106],"2026-03":["71f9a391b89a58585dbd563817efffe44a228f1fbeb7f612ab36a27e13179e5c",22644],"2026-04":["5029288e2b9892386aa2fcb2bae7164786dd52f2caddc6246421e0e03113e310",18962],"2026-05":["0adb20ff523898cb7c7c5802f476af8c6f05ff788993457c4f5ec16fdbfe82e8",19637],"2026-06":["9b2bb31ef62827dc863a782bfec46f315681f49c9db0cc0de2ecee21f8799313",20249],"2026-07":["7b20b985d16acb7b84541be80c90b766d1ca5ffb8d7ff07220808aab5404609b",20128],"2026-08":["a72ce0aca9f8bb6eef58dd8a9e0417f83936d23ee417ad7396d9ebeff3e380fa",19426]};
async function historicalDistribution(d,p,signal){
 const pin=distributionMonths[p.month];
 need(Object.hasOwn(distributionMonths,p.month),"Unknown distribution month.");
 const archive=await exact("water-history/"+p.month+".json",pin[0],signal);
 need(archive.source==="FS-184"&&archive.dataset==="bkwf-xfky"&&archive.month===p.month&&archive.rows.length===pin[1]&&
  JSON.stringify(archive.columns)===JSON.stringify(d.columns["FS-184"]),"Distribution edition mismatch.");
 return {...d,distribution:archive.rows,measurementDigest:pin[0],measurementArchive:{...distributionArchiveEdition,month:p.month},sources:{...d.sources,"FS-184":{...d.sources["FS-184"],finished:distributionArchiveEdition.capturedUtc}}}
}
function waterOutbreaks(data,p){
 const basis=p.basis||"onset";
 const groups={onset:["First illness year","Waterborne reports","Listing Legionella","Listing Legionella in care settings"],
  area:["Exposure area","Waterborne reports","Listing Legionella"],classification:["Legionella classification","Reports"]};
 need(Object.hasOwn(groups,basis),"Unknown report grouping.");
 const columns=groups[basis],rows=[...data[basis]];
 if(basis==="onset")rows.reverse();
 const source="FacilitySignal calculations from CDC National Outbreak Reporting System, data revision December 20, 2024. Original data freely available from CDC.";
 const disclaimer="CDC, ATSDR, HHS and the U.S. government do not endorse FacilitySignal, Pharm3r or their services.";
 const limits="Counts describe voluntarily reported outbreaks. They do not measure patient numbers, population rates or current risk at a facility. Reporting changed over time. The first illness year and reported exposure area are separate summaries.";
 const method="Legionella includes confirmed, suspected and unresolved reports. Care settings include hospitals, nursing and long-term care, assisted living and rehabilitation. Each qualifying report counts once even if settings overlap.";
 const url="https://data.cdc.gov/d/5xkq-dg7x";
 const original=node("a",null,"Original CDC data");original.href=url;original.target="_blank";original.rel="noopener noreferrer";
 const section=panel("Waterborne outbreak reports",node("p",null,"1971–2023 · 3,106 reported outbreaks. Of 937 listing Legionella, 374 mention at least one care setting."),
  node("p","notice",limits),node("p",null,method),node("p","small",source),node("p",null,disclaimer),original,
  waterForm({view:"outbreaks"},[field("Group reports by","basis",basis,[["onset","First illness year"],["area","Exposure area"],["classification","Legionella classification"]])],"Show reports"),
  button("Export outbreak summary CSV",()=>csv("FacilitySignal-water-reports-"+basis+".csv",[[...columns,"source","original","limits","method","disclaimer"],...rows.map(r=>[...r,source,url,limits,method,disclaimer])])),
  namedTable("water-outbreaks","Outbreak report totals",columns,rows));
 app.append(section)
}
async function waterResearch(p,signal,epoch){
 const mode=p.site?"detail":p.view||"sites",fields={detail:["site","other","family","page","back","record","pack","from_family"],sites:waterSiteListFields,permits:["view","trade","reason","year","status","q","page","pack","record"],outbreaks:["view","basis"],supply:["view","month","analyte","boro","sample_type","resultstatus","sample_from","sample_to","page","record","pack"],rates:["view","area"]};
 const params=new URLSearchParams(location.hash.split("?").slice(1).join("?"));
 need(Object.hasOwn(fields,mode)&&Object.keys(p).every(k=>["context",...fields[mode]].includes(k)&&params.getAll(k).length===1&&p[k].length<=(k==="back"?1600:100))&&
  (!p.page||/^[1-9][0-9]{0,3}$/.test(p.page))&&((!p.source&&!p.ccn)||(keys.includes(p.source)&&/^[A-Z0-9]{6}$/.test(p.ccn||""))),
  "Invalid or ambiguous property evidence reference.");
 if(p.back)waterListReturn(p.back);
 need(Object.hasOwn(p,"record")===Object.hasOwn(p,"pack")&&(!Object.hasOwn(p,"from_family")||(Object.hasOwn(p,"record")&&waterExactFamilies.includes(p.from_family)&&p.from_family===p.family)),"Invalid exact city source reference or return scope.");
 app.append(pagehead("Markets & services","Water and building research","Explore New York City property records, city water measurements and separate CDC population trends."),
  add(controls(),link("City care sites",waterRoute(),"button secondary"),link("Permit history",waterRoute({view:"permits"}),"button secondary"),link("Distribution results",waterRoute({view:"supply"}),"button secondary"),
   link("National medical water systems",route("commercial",{context:"medical-water"}),"button secondary"),
   link("Legionnaires’ disease rates",waterRoute({view:"rates"}),"button secondary"),link("Outbreak reports",waterRoute({view:"outbreaks"}),"button secondary"),link("Dialysis services",route("commercial",{context:"dialysis-water"}),"button secondary"),
   link("Backup water findings",route("commercial",{context:"nursing-systems",topic:"backup_water_supply"}),"button secondary")));
 let d,sites;
 try{
  if(mode==="outbreaks"){
   const reports=await exact("water-history/reports.json","8891773d695e493f2629778c6de0a84bdafe4563504b2c16f630a47d1d751ac0",signal);
   if(epoch===serial&&!signal.aborted)waterOutbreaks(reports,p);
   return
  }
  const historical=p.pack===originalWaterPin.sha,edition=historical?originalWaterPin:waterPin;
  d=await exact(edition.file,edition.sha,signal);
  if(historical)d={...d,measurementDigest:edition.sha};
  sites=waterIndex(d);
  if(mode==="supply"&&p.month)d=await historicalDistribution(d,p,signal);
  if(p.source){
   const src=await directory(p.source,signal);
   need(src.some(r=>r.state==="NY"&&r.ccn===p.ccn),"Invalid provider record.")
  }
 }catch(e){signal.throwIfAborted();if(epoch===serial)app.append(panel("Water evidence unavailable",node("p","notice","The source edition or provider reference could not be verified. No partial results are shown.")));return}
 if(epoch!==serial||signal.aborted)return;
 if(p.pack===originalWaterPin.sha)app.append(node("p","notice","This link opens the December 14 archive. Return to results to see the newer edition."));
 if(mode==="detail")return waterSite(d,sites,p,signal);
 if(mode==="permits")return cityPermits(d,sites,p);
 if(mode==="supply")return waterDistribution(d,p);
 if(mode==="rates")return waterRates(d,p);
 waterList(d,sites,p)
}

const federalContextPin="3c36e722b0044f8609b0ee70417cbdad62154916f27c7f0f649aa42c89d242c1";
const federalRoute=(p={})=>route("commercial",{context:"federal-awards",...p});
function contractMarkets(d,p){
 const a=p.agency||"",region=p.region||"",code=p.industry||"";
 const agencies=[["va","Veterans Affairs"],["hhs","Health and Human Services"]];
 const areas=[...new Set(agencies.flatMap(([id])=>Object.keys(d.markets[id].regions)))].sort();
 const label=k=>k==="unassigned"?"Place unassigned":k||"National";
 need(Object.keys(p).every(k=>["context","agency","region","industry"].includes(k))&&
  (!a||agencies.some(([id])=>a===id))&&(!region||areas.includes(region))&&(!code||Object.hasOwn(d.industries,code)),"Invalid award filter");
 const industries=Object.entries(d.industries),rows=[];
 let all=0;
 for(const [id,name] of agencies){
  if(a&&a!==id)continue;
  const market=d.markets[id];
  all+=region?market.regions[region]||0:market.total;
  for(const [key,title] of industries){
   if(code&&key!==code)continue;
   const r=market.sectors[key],count=region?r.regions[region]||0:r.count;
   if(count)rows.push({name,key,title,count,id,edition:market.edition,date:market.retrieved,
    reported:region?null:r.reported,amount:region?null:r.amount});
  }
 }
 rows.sort((x,y)=>y.count-x.count||x.key.localeCompare(y.key));
 const form=add(node("form","search-form"),add(node("div","filterbar"),
  field("Awarding department","agency",a,[["","Both departments"],...agencies]),
  field("Place of performance","region",region,[["","National"],...areas.map(k=>[k,label(k)])]),
  field("Industry","industry",code,[["","All 14 selected industries"],...industries.map(([k,v])=>[k,k+" · "+v])]),
  node("button",null,"Filter awards")),link("Clear award filters",federalRoute()));
 form.addEventListener("submit",event=>{event.preventDefault();set("commercial",{context:"federal-awards",...Object.fromEntries(new FormData(form))})});
 const scope=region?"Counts use the reported place of performance. Dollar totals are available only for the national selection.":"Reported amounts are summed within one department and industry when at least three amounts are available.";
 const caveat="These are historical prime awards by original transaction date. They do not identify an open bid, a facility purchase or an October payment.";
 const exportRows=[["Publisher","Source","Award period","Retrieved UTC","Department","Performance region","NAICS","Industry","Award count","Amounts reported nationally","National sum of reported USD","Amount scope","Limits","Source SHA-256"],
  ...rows.map(r=>["USAspending.gov","FS-060","2026-10",r.date,r.name,label(region),r.key,r.title,r.count,r.reported,r.amount,scope,caveat,r.edition])];
 const save=button("Export award groups CSV",()=>csv("facilitysignal-october-2026-award-groups.csv",exportRows),"secondary");
 save.disabled=!rows.length;
 app.append(pagehead("Commercial markets / USAspending.gov","Federal service contracts","October 2026 · New prime awards from Veterans Affairs and Health and Human Services"),
  panel("Choose a market",form,node("p","small",caveat)),
  panel("Award groups",facts([["Matching selected industries",n(rows.reduce((s,r)=>s+r.count,0))],["All industries in this geography and department selection",n(all)],["Place of performance",label(region)]]),
   node("p","small",scope),add(controls(),save,link("Return to commercial markets",route("commercial"))),
   rows.length?namedTable("award-matches","Federal award groups",["Department","Industry","Awards",...(region?[]:["Amounts reported","Sum of reported USD"])],
    rows.map(r=>[r.name,link(r.key+" · "+r.title,federalRoute({industry:r.key,region})),n(r.count),
     ...(region?[]:[n(r.reported),r.amount===null?"Withheld":new Intl.NumberFormat("en-US",{style:"currency",currency:"USD"}).format(r.amount)])])):
    node("p","notice","No awards in these selected industries met the filters. Other types of contracts may exist.")),
  panel("How to read the records",node("p",null,"Industry follows the reported NAICS classification. Select a code to compare departments. Performance geography differs from the recipient’s address. Unknown and non-US places are grouped as unassigned."),
   node("p","small","USAspending.gov · FS-060 · Base transaction dates October 1–31, 2026. Retrieved November 30, 2026. Counts include reported zeros. Amounts may change as awards are updated. Each export includes the source fingerprint.")));
}
function medicalWaterHistory(d,p){
 need(Object.keys(p).every(k=>k==="context"),"Unexpected water system filter");
 const w=d.water,v=w.VIOLATIONS_ENFORCEMENT,visits=w.SITE_VISITS,samples=w.LCR_SAMPLES;
 const labels={MCL:"Maximum contaminant level",MON:"Monitoring",MR:"Monitoring and reporting",MRDL:"Maximum residual disinfectant level",Other:"Other",RPT:"Reporting",TT:"Treatment technique"};
 const limitations="EPA service area at the snapshot. Historical events may predate the relationship. No attribution to a provider, drinking tap, patient or current conditions.";
 const stats=[
  ["Reported medical service areas by system",w.system_keys],["Unresolved system identifiers excluded",w.unresolved],
  ["Included systems",w.eligible_keys],["Medical service area marked primary",w.primary_flag.Y],
  ["Marked secondary",w.primary_flag.N],["Primary flag absent",w.primary_flag.absent],
  ["Systems with visits",visits.systems],["Distinct visits",visits.distinct_keys],
  ["Systems with lead or copper reports",samples.systems],["Lead 90th-percentile records (PB90)",w.results.PB90],["Copper 90th-percentile records (CU90)",w.results.CU90],
  ["Reported violation and enforcement rows",v.rows],["Rows without a violation key",v.excluded.missing_id],
  ["Repeated rows for keyed violations",v.repeated_rows],["Distinct violations",v.distinct_keys],
  ["Classified by EPA as health based",w.health.Y],["Violations with linked action",w.with_actions],
  ["Distinct linked actions",w.linked_actions],["Violation and action pairs",w.pairs]];
 const types=Object.entries(w.violations).map(([k,total])=>[labels[k]+" ("+k+")",total]);
 const exported=[["Publisher","Reference","Snapshot","Scope","Measure","Count","Limitation","Source SHA-256"],
  ...[...stats,...types].map(([k,x])=>["EPA ECHO","FS-064",w.quarter,"All retained history or snapshot",k,x,limitations,w.edition]),
  ...w.years.flatMap(([y,a,b])=>[["Visit year",a],["Violation start year",b]].map(([k,x])=>["EPA ECHO","FS-064",w.quarter,y,k,x,limitations,w.edition]))];
 app.append(pagehead("Building water / EPA ECHO","Water systems serving medical areas","National SDWIS snapshot · Federal fiscal year 2026, quarter 3"),
  panel("Which systems are included?",node("p",null,limitations),facts(stats.slice(0,6).map(([k,x])=>[k,n(x)])),
   add(controls(),button("Export national water counts CSV",()=>csv("facilitysignal-sdwis-2026q3.csv",exported),"secondary"),link("Return to water and building evidence",waterRoute()))),
  panel("Historical visits and reporting",facts(stats.slice(6,11).map(([k,x])=>[k,n(x)])),
   node("p","small","Lead and copper figures count reported 90th-percentile records for monitoring periods. They are not concentrations, exceedance counts or individual tap results."),
   namedTable("water-years","Water system history by year",["Calendar year","Site visits","Violations by start year"],[...w.years].reverse().map(([y,a,b])=>[String(y),n(a),n(b)])),
   node("p","small","The table shows 2016–2025. The totals use the full retained history, including earlier dates and the partial 2026 reporting year. These counts are not rates.")),
  panel("Violations and related actions",facts(stats.slice(11).map(([k,x])=>[k,n(x)])),
   namedTable("water-categories","Violation categories",["EPA category","Distinct violations"],types.map(([k,x])=>[k,n(x)])),
   node("p","small","One violation can have multiple actions, and one action can cover several violations. Counts exclude rows without a violation key. Actions can include resolutions. A historical entry does not imply an open violation or medical harm.")),
  panel("Source and scope",node("p",null,"EPA ECHO · Safe Drinking Water Information System · FS-064 · Service area MF, including secondary and unspecified primary status. The service area is a classification of the water system. Reporting may be incomplete, delayed or revised."),
   node("p","small","Service areas, site visits, lead and copper samples, violations and enforcement. Source file dated October 14, 2026. Retrieved December 14, 2026.")));
}
async function federalResearch(p,signal,epoch){
 let d;
 try{
  d=await exact("federal-context/summary.json",federalContextPin,signal,6091);
  need(d.version===1&&d.water.quarter==="2026Q3"&&d.markets.va.total===4325&&d.markets.hhs.total===161,"Mismatched edition");
 }catch(e){signal.throwIfAborted();if(epoch===serial)app.append(panel("Federal evidence unavailable",node("p","notice","The national summary could not be verified. No partial counts are shown.")));return}
 if(epoch!==serial||signal.aborted)return;
 if(p.context==="medical-water")return medicalWaterHistory(d,p);
 return contractMarkets(d,p);
}
async function commercialResearch(p,signal,epoch){
 if(snfPublic()&&(p.context==="federal-awards"||p.context==="medical-water"))return federalResearch(p,signal,epoch);
 if(p.context==="building-water"&&snfPublic())return waterResearch(p,signal,epoch);
 if(p.context==="reported-addresses"&&snfPublic())return addressResearch(p,signal,epoch);
 if(p.context==="nursing-systems")return systemResearch(p,signal,epoch);
 if(p.context==="nursing-roles"&&snfPublic())return roleResearch(p,signal,epoch);
 const context=p.context||"dialysis-water",state=p.state||"",q=String(p.q||"").trim(),min=p.min||"";
 need(Object.hasOwn(marketContexts,context)&&(!state||baseline.manifest.jurisdictions.includes(state))&&q.length<=100,"Invalid commercial research filter");const m=marketContexts[context],unit=sourcePins[m.source][5],minimum=boundedInteger(min,0,1000000);need(minimum===null||unit,"This source has no qualified directory capacity measure");
 app.append(pagehead("Discover / commercial market intelligence","Research commercial markets","Build evidence-backed facility cohorts by industry context and geography. Review the actual reported evidence, save source records and export your matching scope. No lead score or purchasing-intent inference."));
 const ctx=field("Industry research context","context",context,Object.entries(marketContexts).map(([k,v])=>[k,v.label])),minField=numberField("Minimum reported directory capacity","min",min),mi=minField.querySelector("input");mi.disabled=!unit;
 ctx.querySelector("select").addEventListener("change",e=>set("commercial",{context:e.target.value,state,q}));
 const form=add(node("form","search-form"),add(node("div","filterbar"),field("Provider name or exact CCN","q",q),ctx,field("Reported jurisdiction","state",state,stateOpts()),node("button",null,"Search")),add(node("div","advanced-grid"),minField),node("p","small",m.note),link("Reset market filters",route("commercial",{context})));
 form.addEventListener("submit",e=>{e.preventDefault();set("commercial",Object.fromEntries(new FormData(form)))});app.append(panel("Market research filters",form,
  add(controls(),link("Research nursing home infrastructure findings",route("commercial",{context:"nursing-systems",state}),"button secondary"),
   snfPublic()?link("Research hospital costs and property balances",route("historical-reports",{source:"hospital",finance:"maintenance",state}),"button secondary"):null,
   snfPublic()?link("Research nursing home organization roles",route("commercial",{context:"nursing-roles",state}),"button secondary"):null,
   snfPublic()?link("Review shared reported addresses",route("commercial",{context:"reported-addresses",state}),"button secondary"):null,
   snfPublic()?link("Explore water and building evidence",waterRoute(),"button secondary"):null,
   snfPublic()?link("Explore federal service contracts",federalRoute(),"button secondary"):null)));
 const [dir,ev]=await Promise.all([directory(m.source,signal),m.type==="institution"?institutionalIndex(m.source,signal):m.type==="cycle"?cycleEvidence(signal):m.type==="hha"?hhaServiceEvidence(signal):null]);if(epoch!==serial)return;
 const value=r=>m.type==="institution"?ev.get(evidenceKey(r))?.[m.field]:m.type==="cycle"?ev.get(evidenceKey(r)):m.type==="hha"?ev.get(evidenceKey(r))?.[m.field]:null;
 const label=m.type==="institution"?fieldLabels[m.field]:m.type==="cycle"?"Cycle 1 fire safety deficiencies":m.type==="hha"?m.field:"Provider category";
 const observed=r=>m.type==="cycle"?n(value(r)):m.type==="institution"||m.type==="hha"?"Reported yes":sourceLabel(r.source);
 const filtered=dir.filter(r=>(!state||r.state===state)&&(!q||r.ccn.toLowerCase()===q.toLowerCase()||r.name.toLowerCase().includes(q.toLowerCase()))&&(minimum===null||cap(r)!==null&&cap(r)>=minimum));
 const coverage=commercialCohortEvidence(m.type,filtered,value),rows=coverage.matches.sort((a,b)=>a.name.localeCompare(b.name)||key(a).localeCompare(key(b))),known=unit?rows.filter(r=>cap(r)!==null):[],geo=new Map();
 for(const r of rows)geo.set(r.state,(geo.get(r.state)||0)+1);
 const reported=unit&&known.length?n(known.reduce((s,r)=>s+cap(r),0))+" "+unit:"Not available / applicable";
 app.append(panel("Cohort evidence and scale",facts([["Matching source records",n(rows.length)],["Before evidence criterion",n(filtered.length)],["Represented jurisdictions",n(geo.size)],["Reported capacity sum",reported],...(unit?[["Matched records with reported capacity",n(known.length)+" of "+n(rows.length)]]:[])]),node("p","small",m.note+" Directory edition "+sourcePins[m.source][1]+". Capacity units are not mixed."),node("h3",null,"Criterion coverage before cohort selection"),facts(commercialCoverageRows(m,coverage,n)),node("p","small",m.type==="directory"?"Directory records are not evidence of service demand or equipment.":"Missing or unknown is excluded from the cohort and is not a reported no."),geo.size?table(["Reported jurisdiction","Matching records"],[...geo].sort((a,b)=>b[1]-a[1]||a[0].localeCompare(b[0])).map(([st,count])=>[link(st,route("commercial",{context,state:st,q,min})),n(count)])):node("p","small","No matching source records to group by jurisdiction.")));
 app.append(researchTable("commercial",p,rows,[label,"Directory capacity","Source edition"],r=>[observed(r),unit?(cap(r)===null?"Not reported":n(cap(r))+" "+unit):"Not applicable",r.release],["Source","CCN","State","Provider","Directory release","Industry research context","Evidence field","Source value","Reported capacity","Capacity unit","Evidence qualification"],r=>[r.source,r.ccn,r.state,r.name,r.release,m.label,label,m.type==="cycle"?value(r):m.type==="directory"?sourceLabel(r.source):observed(r),unit?cap(r):null,unit||"",m.note],"facilitysignal-commercial-cohort.csv"));
 const sec=panel("Procurement evidence coverage",node("p","small","Historical award qualification is distinct from this market cohort. No active solicitation or facility-specific award is asserted."));app.append(sec);
 if(snfPublic())sec.append(link("Compare October 2026 VA and HHS contract groups",federalRoute()),node("p","small","The earlier sample below was a separate coverage check."));
 try{const a=await procurementCoverage(signal);if(epoch!==serial)return;sec.append(facts([["VA award-search sample screened",n(a.sample_rows)],["Qualified public award records retained",n(a.retained_row_level_records)],["Confirmed facility relationships",n(a.confirmed_facility_relationships)],["Confirmed active opportunities in this audit",n(a.confirmed_active_opportunities)]]),node("p","small","USAspending.gov · October 2026 search window; bounded first page, no retained award identities, recipient names or amounts. Procurement row-level publication remains pending."))}catch(e){if(epoch!==serial)return;sec.append(node("p","notice","Qualified procurement audit unavailable; no opportunity count inferred."))}
}
async function appendVhaCoverage(signal,epoch){
 const sec=panel("VA emergency department reporting coverage (OP-22)",node("p","loading","Checking qualified aggregate coverage…"));app.append(sec);
 try{const d=await exact("vha-op22-coverage.json","1ace13558581d05d0d1c027727529098963b036d80348e75e981c19810977185",signal);if(epoch!==serial)return;need(d.version===1&&d.scope==="historical CMS VHA OP-22 aggregate coverage"&&d.receipt_sha256==="d4243a3cc7ee8259d44d446bf70f1a2a569f0fd9b98eb72ac0109462d4d558d6"&&d.group?.id==="vha-op22-coverage"&&d.group.rows.length===6&&d.group.rows[0][1]===132,"VA aggregate scope mismatch");sec.replaceChildren(node("h2",null,d.group.title),node("p","muted",d.group.note),table(d.group.columns,d.group.rows.map(r=>[r[0],n(r[1])])),node("small",null,"CMS OP-22 · historical aggregate coverage only."))}catch(e){if(epoch!==serial)return;sec.replaceChildren(node("h2",null,"VA emergency department reporting coverage (OP-22)"),node("p","notice","Qualified aggregate coverage unavailable."))}
}

/* Exact CMS nursing historical regulatory observations. Pinned public PDC fields only. */
const nursingRegulatoryPin="509b708992019d429e4006c91a63e8e535715d1020a72a686b65cbcecdb2d948";
const nursingRegulatorySources={"fire_citations":["ifjz-ge4w","54a18c6409013e2bdcac2da315ddc4557430a993fd324abecd34d7d071c70cb7","exact_ccn_state",200387,["survey_date","survey_type","tag","category","tag_description","scope_severity","reported_correction_wording","correction_evidence","reported_correction_date","correction_date_evidence"]],"health_citations":["r5ix-sfxw","15185c61678f9bcc663076de666d5054a0ca34249c97206cf9e0e3f4ae922473","exact_ccn_state",418682,["survey_date","survey_type","tag","category","tag_description","scope_severity","reported_correction_wording","correction_evidence","reported_correction_date","correction_date_evidence"]],"penalties":["g6vv-u9sr","5b2be235e7cfbba04d3a6fb6441b2634aa43d309f4cb61cd247410211207cd01","exact_ccn_state",15007,["source_ordinal","penalty_date","penalty_type","fine_id","reported_fine_usd","reported_payment_denial_start","reported_denial_days","processing_date"]],"survey_dates":["svdt-c123","f4997d4adbbc155e3e6472a3d12fc1f278766f9f815c300d48f35ea35a813d20","ccn_only_directory_candidate",148956,["source_ordinal","survey_date","survey_type","cycle","processing_date"]],"survey_summary":["tbry-pc2d","2aefb25a631161fc060af82bd3fa10923356e08b93d8521f4061051e8271f687","prior_same_state_check_raw_state_not_retained",43931,["source_ordinal","cycle","health_survey_date","fire_survey_date","reported_health_count","reported_fire_count","processing_date"]]};
const nursingRegulatoryOrder=["survey_dates","health_citations","fire_citations","survey_summary","penalties"];
const nursingRegulatoryLabels={survey_dates:"Inspection dates",health_citations:"Health deficiencies",fire_citations:"Fire safety and emergency preparedness deficiencies",survey_summary:"Survey-cycle summaries",penalties:"Penalties and payment denials"};
const nursingRegulatoryFields={source_ordinal:"Source row",survey_date:"Survey date",survey_type:"Survey type",tag:"Deficiency tag",category:"Category",tag_description:"Published tag description",scope_severity:"Scope / severity",reported_correction_wording:"Reported correction wording",correction_evidence:"Correction interpretation",reported_correction_date:"Reported correction date",correction_date_evidence:"Date evidence",cycle:"Survey cycle",processing_date:"CMS processing date",health_survey_date:"Health survey date",fire_survey_date:"Fire survey date",reported_health_count:"Health deficiencies",reported_fire_count:"Fire deficiencies",penalty_date:"Penalty date",penalty_type:"Penalty type",fine_id:"CMS fine ID",reported_fine_usd:"Reported fine (USD)",reported_payment_denial_start:"Payment denial start",reported_denial_days:"Denial days"};
const nursingRegulatoryLinks={exact_ccn_state:"Exact source CCN and reported state",ccn_only_directory_candidate:"CCN-only directory association; the inspection-date source does not report state",prior_same_state_check_raw_state_not_retained:"Prior same-state association verified; original state not retained in the archive"};
const nursingRegulatoryInterpretations={source_reports_date_of_correction:"Source reports a correction date; not independently verified",source_reports_plan:"Source reports a correction plan",source_reports_past_noncompliance:"Source reports past noncompliance",blank:"Blank source wording",unmapped:"Uninterpreted source wording",non_iso_uninterpreted:"Uninterpreted date",invalid_iso:"Invalid calendar date",after_release:"After source edition date",on_or_before_release:"On or before source edition"};
const nursingCitationFamilies=["health_citations","fire_citations"];
const nursingCorrectionOptions=[["","All reported correction evidence"],["source_reports_date_of_correction",nursingRegulatoryInterpretations.source_reports_date_of_correction],["source_reports_plan",nursingRegulatoryInterpretations.source_reports_plan],["source_reports_past_noncompliance",nursingRegulatoryInterpretations.source_reports_past_noncompliance],["blank",nursingRegulatoryInterpretations.blank],["unmapped",nursingRegulatoryInterpretations.unmapped],["not_reported","No retained interpretation"],["other","Other retained interpretation"]];
function nursingCorrectionFilter(v){return nursingCorrectionOptions.some(([k])=>k===v)?v:(v?"invalid":"")}
function nursingCorrectionMatches(value,filter){if(!filter)return true;if(filter==="invalid")return false;if(filter==="not_reported")return value===null||value==="";if(filter==="other")return value!==null&&value!==""&&!nursingCorrectionOptions.some(([k])=>k===value);return value===filter}
const nursingSeverityOptions=[["","All published severity codes"],...Array.from("ABCDEFGHIJKL",v=>[v,v]),["not_reported","Not reported"],["other","Other retained code"],["invalid","Invalid filter — no matches"]];
function nursingSeverityFilter(v){return nursingSeverityOptions.some(([k])=>k===v)?v:(v?"invalid":"")}
function nursingCitationDateBound(v){return String(v??"").slice(0,100)}
function nursingCitationDateSeverityMatches(row,from,to,severity){
 if((from&&!fiscalDate(from))||(to&&!fiscalDate(to))||(from&&to&&from>to))return false;
 if((from||to)&&(!fiscalDate(row[0])||(from&&row[0]<from)||(to&&row[0]>to)))return false;
 const code=row[5];if(!severity)return true;if(severity==="invalid")return false;
 if(severity==="not_reported")return code===null||code==="";
 if(severity==="other")return code!==null&&code!==""&&!/^[A-L]$/.test(code);
 return code===severity;
}
// October institutional source rows. All other date and correction interpretations stay separate.
const originalNursingHash="3b30625ec3516dda7679e9d8ea75b4e0e3e8bdb508c9912a0c3745ac269c66da";
const inspectionFlags=["Standard inspection","Complaint inspection","Infection control inspection","Informal dispute (IDR)","Independent informal dispute (IIDR)"];
const originalColumns=family=>["CMS Certification Number (CCN)","Provider Name","Provider Address","City/Town","State","ZIP Code","Survey Date",...(family==="health_citations"?["Survey Footnote"]:[]),
 "Survey Type","Deficiency Prefix","Deficiency Category","Deficiency Tag Number",...(family==="fire_citations"?["Tag Version"]:[]),
 "Deficiency Description","Scope Severity Code","Deficiency Corrected","Correction Date","Inspection Cycle","Standard Deficiency","Complaint Deficiency","Infection Control Inspection Deficiency","Citation under IDR","Citation under IIDR","Location","Processing Date"];
function originalNursingValues(r,a,code){
 const {row,family}=a,health=family==="health_citations",ordinal=Math.floor(code/256),cycle=code&3;
 need(Number.isSafeInteger(code)&&nursingCitationFamilies.includes(family)&&ordinal>=1&&ordinal<=nursingRegulatorySources[family][3]&&cycle>0&&(health||!(code&128))&&/^[A-Z][0-9]{4}$/.test(row[2]),"Original citation position");
 const flags=inspectionFlags.map((_,i)=>code&(4<<i)?"Y":"N");
 const values=[r.ccn,r.name,r.address,r.city,r.state,r.zip,row[0],...(health?[code&128?"29":""]:[]),row[1],row[2][0],row[3],row[2].slice(1),...(health?[]:["New"]),
  row[4],row[5],row[6]||"",row[8]||"",String(cycle),...flags,[r.address,r.city,r.state,r.zip].join(","),"2026-10-01"];
 need(values.length===24&&values.every(v=>typeof v==="string"),"Missing original field");
 return {...a,ordinal,cycle,flags,values}
}
function originalRows(r,records,selection,doc){
 const pair=doc.records[r.ccn];
 need(doc.version===1&&doc.edition==="2026-10-28"&&doc.base===nursingRegulatoryPin&&doc.directory===sourcePins.nursing[3]&&doc.processing==="2026-10-01"&&doc.fire_tag_version==="New"&&doc.health_footnote==="29"&&
  Array.isArray(pair)&&pair.length===2&&nursingCitationFamilies.every((s,i)=>doc.families[i]===s&&doc.sources[i]===nursingRegulatorySources[s][1]&&Array.isArray(pair[i])&&pair[i].length===records[s].length),"Source edition does not match");
 return selection.map(a=>{
  const {family,position,row}=a;
  need(Number.isInteger(position)&&position>0&&records[family][position-1]===row,"Position changed");
  return originalNursingValues(r,a,pair[nursingCitationFamilies.indexOf(family)][position-1])
 })
}
function matchingOriginalRows(rows,kind,cycle){
 return rows.filter(a=>(!cycle||String(a.cycle)===cycle)&&(!kind||(kind==="both"?a.flags[0]==="Y"&&a.flags[1]==="Y":kind==="review"?a.flags[3]==="Y"||a.flags[4]==="Y":a.flags[Number(kind)]==="Y")))
}
function originalRecordLink(r,a,report){
 return route("nursing-finding",{state:r.state,ccn:r.ccn,family:a.family,position:a.position,pack:nursingRegulatoryPin,edition:"2026-10-28",fiscal_report:report?.report_key})
}
function originalExport(r,rows,family,report){
 return [[...originalColumns(family),"CMS data row","CMS dataset","Edition","Source SHA-256","Retained position","Evidence URL","Fiscal report","Period start","Period end"],
  ...rows.filter(a=>a.family===family).map(a=>[...a.values,a.ordinal,nursingRegulatorySources[family][0],"2026-10-28",nursingRegulatorySources[family][1],a.position,
   new URL(originalRecordLink(r,a,report),location.href).href,report?.report_key||"",report?.period_begin||"",report?.period_end||""])]
}
function originalCitationView(r,records,signal,{finding,report}={}){
 const box=node("details","panel advanced-options"),title=finding?"Inspection flags and 24 original CMS fields":report?"Inspection flags during this fiscal period":"Review inspection flags and original CMS fields";
 box.id="original-citation-review";
 // Details wraps its contents in an anonymous grid item. Leave overflow with the named table.
 box.style.display="block";
 const summary=node("summary",null,title),result=node("div");
 box.append(summary,result);
 let busy=false;
 box.addEventListener("toggle",async()=>{
  if(!box.open||busy||signal.aborted||result.dataset.ready)return;
  busy=true;
  result.replaceChildren(node("p","loading","Checking the October citation fields…"));
  try{
   const doc=await exact("cms-nursing-original/citations.json",originalNursingHash,signal,5734480);
   if(signal.aborted)return;
   const selected=finding?[finding]:report?nursingPeriodRows(records,report):nursingCitationFamilies.flatMap(family=>records[family].map((row,i)=>({family,position:i+1,row}))).sort((a,b)=>b.row[0].localeCompare(a.row[0]));
   const rows=originalRows(r,records,selected,doc);
   const intro=node("p","small","CMS Care Compare · October 28, 2026. Cycle 1 is the most recent in this edition. Standard cycles follow inspections. Complaint cycles use annual windows. A citation can involve both a standard inspection and a complaint inspection. Each row counts once. Dispute flags reflect the source at that time and do not establish the outcome.");
   const out=node("div");
   const exportsFor=list=>nursingCitationFamilies.filter(s=>list.some(a=>a.family===s)).map(s=>button(
    "Export original "+(s==="health_citations"?"health":"fire and emergency")+" fields CSV",
    ()=>csv("facilitysignal-"+r.ccn+"-"+s+".csv",originalExport(r,list,s,report)),"secondary"));
   if(finding){
    const a=rows[0];
    out.append(facts([["Inspection cycle",a.cycle],...inspectionFlags.map((label,i)=>[label,a.flags[i]==="Y"?"Yes":"No"]),["CMS data row",n(a.ordinal)]]),
     ...exportsFor(rows),node("p","small","Data row numbers exclude the header. Blank fields appear as “Not reported” and remain blank in the export."),
     namedTable("nursing-original-fields","Original CMS citation fields",["CMS field","Reported value"],originalColumns(a.family).map((k,i)=>[k,a.values[i]])));
    result.replaceChildren(intro,out)
   }else{
    const kind=field("Inspection or dispute","inspection_flag","",[["","All citation rows"],...inspectionFlags.map((s,i)=>[String(i),s]),["both","Both standard and complaint"],["review","Either dispute flag"]]);
    const cycle=field("Inspection cycle","inspection_cycle","",[["","All cycles"],["1","Cycle 1"],["2","Cycle 2"],["3","Cycle 3"]]);
    const form=add(node("form","filterbar"),kind,cycle,node("button",null,"Apply inspection filters"));
    out.setAttribute("aria-live","polite");
    const show=()=>{
     const matches=matchingOriginalRows(rows,kind.querySelector("select").value,cycle.querySelector("select").value);
     if(!matches.length){out.replaceChildren(node("p","notice","No matching citation rows in this edition. This does not establish compliance."));return}
     out.replaceChildren(facts([["Citation rows",n(matches.length)],["Complaint inspection",n(matchingOriginalRows(matches,"1","").length)],["Either dispute flag",n(matchingOriginalRows(matches,"review","").length)]]),
      ...exportsFor(matches),node("p","small","Open a tag for all 24 fields. The exports include every matching citation in the selected family."),
      namedTable("nursing-original-results","Matching original citations",["Survey date","Open tag","Cycle","Inspection and dispute flags","CMS data row"],matches.map(a=>[
       a.row[0],link(a.row[2],originalRecordLink(r,a,report)),a.cycle,inspectionFlags.filter((_,i)=>a.flags[i]==="Y").join(" · ")||"None marked",a.ordinal])))
    };
    form.addEventListener("submit",e=>{e.preventDefault();show()});
    show();
    result.replaceChildren(intro,node("p","small",report?"Only rows with survey dates in report "+report.report_key+". The dates do not attribute any expense to a finding.":"All health, fire and emergency citations for this facility. These filters are independent of the regulatory history filters."),form,out)
   }
   result.dataset.ready="true"
  }catch(e){
   if(!signal.aborted)result.replaceChildren(node("p","notice","The original October fields could not be verified. No flags were inferred. Close and reopen this section to retry."))
  }finally{busy=false}
 });
 return box
}

function nursingRegulatoryBucket(ccn,state){return state+"-"+([...ccn].reduce((a,c)=>a+c.charCodeAt(0),0)%8)}
async function loadNursingRegulatory(r,signal){
 const basePath="cms-nursing-regulatory/",manifest=await exact(basePath+"manifest.json",nursingRegulatoryPin,signal);
 need(manifest.format_version===1&&manifest.release==="2026-10-28"&&manifest.directory_sha256===sourcePins.nursing[3]&&manifest.provider_records===sourcePins.nursing[2]&&exactObjectKeys(manifest.sources,nursingRegulatoryOrder),"Nursing regulatory manifest identity mismatch");
 for(const s of nursingRegulatoryOrder){
  const [dataset,sha,linkage,total,fields]=nursingRegulatorySources[s],x=manifest.sources[s];
  need(x.dataset===dataset&&x.source_sha256===sha&&x.linkage===linkage&&x.source_rows===total&&x.release===manifest.release&&JSON.stringify(x.fields)===JSON.stringify(fields),"Regulatory source edition mismatch")
 }
 const directoryRows=await directory("nursing",signal);
 const bucket=nursingRegulatoryBucket(r.ccn,r.state),pin=manifest.shards[bucket];
 need(pin&&Number.isSafeInteger(pin.bytes)&&pin.bytes>0&&pin.bytes<=16*1024*1024&&exactObjectKeys(pin.rows,nursingRegulatoryOrder),"Regulatory shard pin unavailable");
 const expected=directoryRows.filter(x=>nursingRegulatoryBucket(x.ccn,x.state)===bucket).map(x=>x.ccn);
 const pack=await exact(basePath+"shards/"+bucket+".json",pin.sha256,signal);
 need(pack.format_version===1&&pack.release===manifest.release&&pack.bucket===bucket&&expected.length===pin.providers&&new Set(expected).size===expected.length&&exactObjectKeys(pack.records,expected),"Regulatory shard provider membership mismatch");
 const sums=Object.fromEntries(nursingRegulatoryOrder.map(s=>[s,0]));
 for(const value of Object.values(pack.records)){
  need(exactObjectKeys(value,nursingRegulatoryOrder),"Regulatory row grain mismatch");
  for(const s of nursingRegulatoryOrder){const rows=value[s];need(Array.isArray(rows)&&rows.every(row=>Array.isArray(row)&&row.length===nursingRegulatorySources[s][4].length&&row.every(v=>v===null||typeof v==="string"||Number.isSafeInteger(v))),"Regulatory row shape mismatch");sums[s]+=rows.length}
 }
 need(nursingRegulatoryOrder.every(s=>sums[s]===pin.rows[s]),"Regulatory shard totals mismatch");
 need(Object.hasOwn(pack.records,r.ccn)&&directoryRows.some(x=>x.ccn===r.ccn&&x.state===r.state),"No exact nursing source record");
 return {records:pack.records[r.ccn],manifest,verifiedBucketRecords:pack.records};
}
function regulatoryCell(fieldName,value){
 if(value===null||value==="")return "Not reported";
 if(fieldName==="reported_fine_usd")return new Intl.NumberFormat("en-US",{style:"currency",currency:"USD",maximumFractionDigits:0}).format(value);
 if(fieldName==="correction_evidence"||fieldName==="correction_date_evidence")return nursingRegulatoryInterpretations[value]||String(value);
 return String(value)
}
// Date context groups literal projected date references, never inspection-event identities.
const nursingDateAxes=[
 ["survey_dates","survey_date","Reported survey dates"],
 ["health_citations","survey_date","Health finding survey dates"],
 ["fire_citations","survey_date","Fire finding survey dates"],
 ["survey_summary","health_survey_date","Summary health survey dates"],
 ["survey_summary","fire_survey_date","Summary fire survey dates"],
 ["penalties","penalty_date","Penalty dates"]
];
const nursingCorrectionDateAxes=[
 ["health_citations","reported_correction_date","Reported health finding correction dates"],
 ["fire_citations","reported_correction_date","Reported fire finding correction dates"]
];
const nursingDenialDateAxes=[["penalties","reported_payment_denial_start","Reported payment denial start dates"]];
const nursingDateAxisKey=([family,field])=>family+":"+field;
function nursingDateContext(records,axes=nursingDateAxes){
 need(exactObjectKeys(records,nursingRegulatoryOrder),"Invalid regulatory date-context families");
 const dates=new Map(),undated=new Map();
 for(const axis of axes){
  const [family,field]=axis,axisKey=nursingDateAxisKey(axis),fields=nursingRegulatorySources[family][4],index=fields.indexOf(field),rows=records[family];
  need(index>=0&&Array.isArray(rows),"Invalid date-context field");
  const missing=[];undated.set(axisKey,missing);
  rows.forEach((row,i)=>{need(Array.isArray(row)&&row.length===fields.length,"Invalid date-context row");const date=row[index],item={position:i+1,row};if(!fiscalDate(date)){missing.push(item);return}if(!dates.has(date))dates.set(date,new Map());const group=dates.get(date);if(!group.has(axisKey))group.set(axisKey,[]);group.get(axisKey).push(item)});
 }
 const order=[...dates.keys()].sort().reverse();
 return {dates,order,undated,axes};
}
function nursingDateReferences(context,axisKey,date){
 need(context.axes.some(axis=>nursingDateAxisKey(axis)===axisKey),"Unknown date reference type");
 need(date==="undated"||context.dates.has(date),"Date unavailable in this provider's retained evidence");
 return (date==="undated"?context.undated:context.dates.get(date)).get(axisKey)||[];
}
function nursingDateContextExportRows(r,manifest,axis,date,items){
 const [family,field]=axis,source=nursingRegulatorySources[family],fields=source[4];
 return [["source","dataset_id","release","directory_ccn","directory_state","association","pack_manifest_sha256","date_reference_field","date_context","retained_pack_position",...fields],...items.map(x=>[family,source[0],manifest.release,r.ccn,r.state,source[2],nursingRegulatoryPin,field,date,x.position,...x.row])];
}
function nursingDateContextDefaultAxis(context,date,requested){
 if(requested)return requested;
 const references=date==="undated"?context.undated:context.dates.get(date);
 const chosen=context.axes.find(axis=>references?.get(nursingDateAxisKey(axis))?.length);
 return nursingDateAxisKey(chosen??context.axes[0]);
}
function nursingFindingContextState(family,row,mode,requestedDate,requestedPage){
 if(!nursingCitationFamilies.includes(family)||!["survey","correction"].includes(mode))return null;
 const fieldName=mode==="correction"?"reported_correction_date":"survey_date";
 const idx=nursingRegulatorySources[family][4].indexOf(fieldName),literal=row[idx];
 const date=fiscalDate(literal)?literal:"undated";
 if(date!==requestedDate)return null;
 return {nursing_date_context:"1",nursing_context_corrections:mode==="correction"?"1":"",
          nursing_context_date:date,nursing_context_axis:family+":"+fieldName,
          nursing_context_page:/^[1-9][0-9]{0,7}$/.test(String(requestedPage||""))?String(requestedPage):1};
}
function nursingDateContextFindingLink(r,manifest,axis,item,date,contextPage,initial){
 const [family,fieldName]=axis;
 if(!nursingCitationFamilies.includes(family)||!["survey_date","reported_correction_date"].includes(fieldName))return item.position;
 const mode=fieldName==="reported_correction_date"?"correction":"survey";
 if(!nursingFindingContextState(family,item.row,mode,date,contextPage))return item.position;
 const entry=link(String(item.position),route("nursing-finding",{ccn:r.ccn,state:r.state,family,
  position:item.position,edition:manifest.release,pack:nursingRegulatoryPin,date_mode:mode,
  date_ref:date,date_page:contextPage,return:initial.return}));
 entry.setAttribute("aria-label","Open exact retained finding "+item.position);
 return entry;
}
function nursingDateContextPanel(r,records,manifest,initial){
 const sec=add(node("section","panel"),node("h3",null,"Regulatory date context"),node("p","small","Browse retained source records by their literal dates. A shared date is research context, not a unique inspection, event link, verified correction or current compliance finding. Survey-summary health and fire dates are separate references; the inspection-date source uses a CCN-only association."));sec.id="nursing-date-context";
 const denialMode=initial.nursing_context_denials==="1",correctionMode=!denialMode&&initial.nursing_context_corrections==="1",axes=denialMode?nursingDenialDateAxes:correctionMode?nursingCorrectionDateAxes:nursingDateAxes;
 const switchMode=button(correctionMode||denialMode?"Show survey and penalty date context":"Explore reported correction dates",()=>set("facility",{...parse().p,nursing_date_context:"1",nursing_context_corrections:correctionMode||denialMode?"":"1",nursing_context_denials:"",nursing_context_date:"",nursing_context_axis:"",nursing_context_page:1,regulatory_focus:1}),"secondary");
 sec.append(switchMode);
 if(!correctionMode&&!denialMode)sec.append(button("Explore reported payment denial start dates",()=>set("facility",{...parse().p,nursing_date_context:"1",nursing_context_corrections:"",nursing_context_denials:"1",nursing_context_date:"",nursing_context_axis:"",nursing_context_page:1,regulatory_focus:1}),"secondary"));
 if(denialMode)sec.append(node("p","notice","Payment denial start dates are reported historical source references, distinct from penalty dates. Missing dates include financial fine records where no denial start was reported. Neither a date nor reported denial days establish a served interval, outstanding liability, or current compliance."));
 if(correctionMode)sec.append(node("p","notice","Reported correction dates and wording are historical source observations, not verified remediation, revisit results or current compliance. Dates before a survey or after the source edition are preserved as reported; missing or uninterpreted dates remain separate."));
 const context=nursingDateContext(records,axes),hasUndated=[...context.undated.values()].some(items=>items.length),options=[...context.order.map(d=>[d,d]),...(hasUndated?[["undated","Missing or uninterpreted date"]]:[])];
 if(!options.length){sec.append(node("p","notice","No retained date references for this provider."));sec.dataset.ready="empty";return sec}
 const selected=String(initial.nursing_context_date||options[0][0]),axisKey=nursingDateContextDefaultAxis(context,selected,String(initial.nursing_context_axis||"")),axis=axes.find(a=>nursingDateAxisKey(a)===axisKey),validDate=options.some(([v])=>v===selected);
 const dateControl=field("Retained date context","nursing_context_date",validDate?selected:"",[["","Choose a retained date"],...options]),axisControl=field("Source date reference","nursing_context_axis",axis?axisKey:"",[["","Choose a source date reference"],...axes.map(a=>[nursingDateAxisKey(a),a[2]])]);
 dateControl.querySelector("select").required=true;axisControl.querySelector("select").required=true;
 const form=add(node("form","filterbar"),dateControl,axisControl,node("button",null,"Apply date context"));form.addEventListener("submit",e=>{e.preventDefault();const values=new FormData(form);set("facility",{...parse().p,nursing_date_context:"1",nursing_context_date:values.get("nursing_context_date"),nursing_context_axis:values.get("nursing_context_axis"),nursing_context_page:1,regulatory_focus:1})});sec.append(form);
 if(!validDate||!axis){sec.append(node("p","notice","Requested date or source reference is unavailable. Choose retained evidence; no substitute values shown."));sec.dataset.ready="unavailable";return sec}
 const counts=namedTable("nursing-date-context-counts","Source date-reference counts",["Source date reference","Matching source references","Provider association"],axes.map(a=>[a[2],n(nursingDateReferences(context,nursingDateAxisKey(a),selected).length),nursingRegulatoryLinks[nursingRegulatorySources[a[0]][2]]]));sec.append(counts);
 const items=nursingDateReferences(context,axisKey,selected),fields=nursingRegulatorySources[axis[0]][4],page=Math.max(1,Math.min(Math.ceil(items.length/25)||1,/^[1-9][0-9]{0,7}$/.test(initial.nursing_context_page||"")?Number(initial.nursing_context_page):1)),rows=items.slice((page-1)*25,page*25);
 const exp=button("Export selected date-context records",()=>csv("facilitysignal-nursing-date-context.csv",nursingDateContextExportRows(r,manifest,axis,selected,items)),"secondary");exp.disabled=!items.length;
 sec.append(node("h3",null,axis[2]),node("p","notice",n(items.length)+" matching source references in this selection."),node("p","small","Retained position is one-based in the pinned provider/source array, not a CMS event identifier. Summary fields remain as reported. Missing date values are shown as missing or uninterpreted, not reassigned."),exp);
 if(rows.length)sec.append(namedTable("nursing-date-context-records","Original retained date-context records",["Retained position",...fields.map(f=>nursingRegulatoryFields[f]||f)],rows.map(x=>[nursingDateContextFindingLink(r,manifest,axis,x,selected,page,initial),...x.row.map((v,i)=>regulatoryCell(fields[i],v))])));else sec.append(node("p","notice","No matching source references for this date and type; this does not establish absence of an inspection or finding."));
 const pager=add(node("div","pager"),node("span","page-count","Date-context page "+page+" of "+Math.max(1,Math.ceil(items.length/25))));const pageTo=p=>set("facility",{...parse().p,nursing_date_context:"1",nursing_context_date:selected,nursing_context_axis:axisKey,nursing_context_page:p,regulatory_focus:1});if(page>1)pager.append(button("Previous date-context records",()=>pageTo(page-1),"secondary"));if(page*25<items.length)pager.append(button("Next date-context records",()=>pageTo(page+1),"secondary"));sec.append(pager);sec.dataset.ready="true";return sec;
}
// Cross-source chronology indexes literal date fields, not inferred inspection events.
const nursingChronologyAxes=[...nursingDateAxes,...nursingCorrectionDateAxes,...nursingDenialDateAxes];
function nursingChronologyFilter({nc_axis:axis="",nc_from:from="",nc_to:to="",nc_mode:mode="",nc_page:page=""}={}){
 if((axis!==""&&!nursingChronologyAxes.some(a=>nursingDateAxisKey(a)===axis))||
    (from!==""&&!fiscalDate(from))||(to!==""&&!fiscalDate(to))||(from&&to&&from>to)||
    (mode!==""&&mode!=="undated")||(mode==="undated"&&(from||to))||
    (page!==""&&(typeof page!=="string"||!/^[1-9][0-9]{0,7}$/.test(page))))return null;
 return {axis,from,to,mode,page:page?Number(page):1};
}
function nursingChronologySelection(records,{axis,from,to,mode}){
 const context=nursingDateContext(records,nursingChronologyAxes),rows=[];
 let missing=0;
 const axes=context.axes.filter(a=>!axis||nursingDateAxisKey(a)===axis);
 for(const a of axes)missing+=context.undated.get(nursingDateAxisKey(a)).length;
 const append=(date,a,items)=>items.forEach((item,i)=>rows.push({date,axis:a,position:item.position,row:item.row,contextPage:Math.floor(i/25)+1}));
 if(mode==="undated"){
  for(const a of axes)append(null,a,context.undated.get(nursingDateAxisKey(a)));
 }else for(const date of context.order){
  if((from&&date<from)||(to&&date>to))continue;
  for(const a of axes)append(date,a,context.dates.get(date).get(nursingDateAxisKey(a))||[]);
 }
 return {rows,missing};
}
function nursingChronologyExportRows(r,manifest,rows){
 const cols=["source","dataset_id","release","directory_ccn","directory_state","association","pack_manifest_sha256","date_reference_field","retained_pack_position","retained_date_literal","date_qualification","retained_source_row_json"];
 return [cols,...rows.map(({date,axis:[family,field],position,row})=>{
  const [dataset,,association,,fields]=nursingRegulatorySources[family];
  return [family,dataset,manifest.release,r.ccn,r.state,association,nursingRegulatoryPin,field,position,row[fields.indexOf(field)],
          date?"calendar_date":"missing_or_uninterpreted",JSON.stringify(Object.fromEntries(fields.map((key,i)=>[key,row[i]])))];
 })];
}
function nursingChronologyPanel(r,records,manifest,initial){
 const sec=add(node("section","panel"),node("h3",null,"Nursing regulatory chronology"),node("p","small","Compare literal CMS dates across five retained sources. Each row is a source date reference, not a distinct inspection. Reported correction or payment denial does not verify remediation, a served interval or current compliance."));
 sec.id="nursing-chronology";
 const filter=nursingChronologyFilter(initial);
 const dateControls=[field("Reported date from","nc_from",filter?.from||""),field("Reported date through","nc_to",filter?.to||"")];
 for(const el of dateControls)el.querySelector("input").type="date";
 const modes=[["","Reported calendar dates"],["undated","Missing or uninterpreted dates"]];
 const axes=[["","All date reference types"],...nursingChronologyAxes.map(a=>[nursingDateAxisKey(a),a[2]])];
 const form=add(node("form","filterbar"),field("Source date reference","nc_axis",filter?.axis||"",axes),field("Date qualification","nc_mode",filter?.mode||"",modes),dateControls,node("button",null,"Apply chronology filters"));
 // Shared form display rules can override hidden. Remove inapplicable inputs from layout and FormData.
 const mode=form.elements.namedItem("nc_mode"),sync=()=>{for(const el of dateControls){if(mode.value==="undated")el.remove();else form.insertBefore(el,form.lastElementChild)}};
 sync();mode.addEventListener("change",sync);
 const here=()=>({...parse().p,nursing_chronology:"1",regulatory_focus:1});
 form.addEventListener("submit",e=>{e.preventDefault();set("facility",{...here(),nc_from:"",nc_to:"",...Object.fromEntries(new FormData(form)),nc_page:""})});sec.append(form);
 if(!filter){sec.append(node("p","notice","Invalid chronology filter. Choose an available reference type and a valid date range, or show missing dates without a range."));return sec}
 const {rows,missing}=nursingChronologySelection(records,filter),pages=Math.max(1,Math.ceil(rows.length/25)),page=Math.min(filter.page,pages);
 const orig=x=>{
  const [family,key]=x.axis,date=x.date||"undated";
  const exact=nursingDateContextFindingLink(r,manifest,x.axis,x,date,x.contextPage,initial);
  if(typeof exact!=="number")return exact;
  return link("Browse source rows ("+x.position+")",route("facility",{source:"nursing",state:r.state,ccn:r.ccn,regulatory_focus:1,nursing_date_context:"1",nursing_context_date:date,nursing_context_axis:nursingDateAxisKey(x.axis),nursing_context_page:x.contextPage,nursing_context_denials:key==="reported_payment_denial_start"?"1":"",return:initial.return}));
 };
 const exp=button("Export matching date references",()=>csv("facilitysignal-nursing-chronology.csv",nursingChronologyExportRows(r,manifest,rows)),"secondary");exp.disabled=!rows.length;
 sec.append(node("p","notice",n(rows.length)+" matching source date references. "+n(missing)+" missing or uninterpreted references across selected reference types; no dates inferred."),node("p","small","CMS edition "+manifest.release+". Retained position is one-based within this provider and source, not an event ID. Dates outside an edition are shown as reported."),exp);
 if(!rows.length){sec.append(node("p","notice","No retained source references match this selection. This does not establish absence of a regulatory event."));return sec}
 const region=table(["Reported date","Evidence","Date reference","Provider association"],rows.slice((page-1)*25,page*25).map(x=>[x.date||"Missing or uninterpreted",orig(x),x.axis[2],nursingRegulatoryLinks[nursingRegulatorySources[x.axis[0]][2]]]));
 region.id="nursing-chronology-results";region.setAttribute("role","region");region.setAttribute("aria-label","Matching nursing regulatory date references");region.tabIndex=0;
 const pager=add(node("div","pager"),node("span","page-count","Chronology page "+page+" of "+pages));
 const pageTo=i=>set("facility",{...here(),nc_page:i});
 if(page>1)pager.append(button("Previous chronology page",()=>pageTo(page-1),"secondary"));
 if(page<pages)pager.append(button("Next chronology page",()=>pageTo(page+1),"secondary"));
 return add(sec,node("p","small","On narrow screens, scroll the table to read all columns."),region,pager);
}
async function appendNursingRegulatoryDossier(r,signal,epoch,initial={}){
 if(r.source!=="nursing")return;
 const sec=panel("CMS inspections & regulatory history",node("p","loading","Checking the verified historical CMS records…"));sec.id="nursing-regulatory-history";app.append(sec);
 try{
  const {records,manifest}=await loadNursingRegulatory(r,signal);if(epoch!==serial)return;
  const heading=node("h2",null,"CMS inspections & regulatory history");
  const disclaimer=node("p","small","Historical CMS Provider Data Catalog, edition October 28, 2026. These are source observations, not distinct inspections or open violations. Reported corrections are not independently verified; fines are not outstanding balances. No current compliance conclusion or government endorsement.");
  const scope=table(["Evidence type","Records in this edition","Association"],nursingRegulatoryOrder.map(s=>[nursingRegulatoryLabels[s],n(records[s].length),nursingRegulatoryLinks[nursingRegulatorySources[s][2]]]));
  const source=nursingRegulatoryOrder.includes(initial.regulatory_source)?initial.regulatory_source:"survey_dates",initialQuery=String(initial.regulatory_q||"").trim().slice(0,100).toLocaleLowerCase("en-US");
  const choose=field("Regulatory record type","regulatory_source",source,nursingRegulatoryOrder.map(s=>[s,nursingRegulatoryLabels[s]]));
  const search=field("Search selected regulatory records","regulatory_q",initialQuery);
  const form=add(node("form","filterbar"),choose,search,node("button",null,"Apply filters"));
  const detail=node("div","panel");detail.id="nursing-regulatory-results";detail.setAttribute("aria-live","polite");
  let currentSource=source,query=initialQuery,page=/^[1-9][0-9]{0,7}$/.test(initial.regulatory_page||"")?Number(initial.regulatory_page):1;
  let correction=nursingCitationFamilies.includes(source)?nursingCorrectionFilter(initial.regulatory_correction||""):"";
  const correctionControl=field("Reported correction evidence","regulatory_correction",correction,[...nursingCorrectionOptions,["invalid","Invalid filter — no matches"]]);
  let from=nursingCitationFamilies.includes(source)?nursingCitationDateBound(initial.regulatory_from):"",to=nursingCitationFamilies.includes(source)?nursingCitationDateBound(initial.regulatory_to):"",severity=nursingCitationFamilies.includes(source)?nursingSeverityFilter(initial.regulatory_severity||""):"";
  const fromControl=field("Survey date from (YYYY-MM-DD)","regulatory_from",from),toControl=field("Survey date through (YYYY-MM-DD)","regulatory_to",to),severityControl=field("Published scope / severity code","regulatory_severity",severity,nursingSeverityOptions);
  // Duplicate only the selected visible wording; native labels/options and interaction stay intact.
  function selectedWording(label){
   const select=label.querySelector("select"),wording=node("span","nursing-selected-option");
   wording.setAttribute("aria-hidden","true");label.append(wording);
   const sync=()=>{wording.textContent=select.selectedOptions[0]?.textContent||""};
   select.addEventListener("change",sync);sync();return sync;
  }
  selectedWording(choose);const syncCorrectionWording=selectedWording(correctionControl);
  const citationControls=[correctionControl,fromControl,toControl,severityControl];
  function syncCorrectionControl(){if(nursingCitationFamilies.includes(currentSource)){for(const c of citationControls)form.insertBefore(c,form.lastElementChild);correctionControl.querySelector("select").value=correction;syncCorrectionWording();fromControl.querySelector("input").value=from;toControl.querySelector("input").value=to;severityControl.querySelector("select").value=severity}else for(const c of citationControls)c.remove()}
  let resultTableObserver=null;
  signal.addEventListener("abort",()=>resultTableObserver?.disconnect(),{once:true});
  function regulatoryResultTable(headers,rows){
   const region=table(headers,rows),hint=node("p","small nursing-regulatory-scroll-hint","Scroll horizontally to view all columns, or focus the table and use the left and right arrow keys.");
   hint.id="nursing-regulatory-scroll-hint";hint.hidden=true;
   region.classList.add("nursing-regulatory-scroll-region");region.setAttribute("role","region");region.setAttribute("aria-label","Regulatory result table");region.tabIndex=0;
   const sync=()=>{const overflow=region.scrollWidth>region.clientWidth+1;hint.hidden=!overflow;if(overflow)region.setAttribute("aria-describedby",hint.id);else region.removeAttribute("aria-describedby")};
   resultTableObserver=new ResizeObserver(sync);resultTableObserver.observe(region);resultTableObserver.observe(region.firstElementChild);
   return add(node("div","nursing-regulatory-table-group"),hint,region);
  }
  function renderDetail(){
   resultTableObserver?.disconnect();resultTableObserver=null;
   const s=currentSource,fields=nursingRegulatorySources[s][4],raw=records[s],matched=raw.filter(row=>(!nursingCitationFamilies.includes(s)||(nursingCorrectionMatches(row[7],correction)&&nursingCitationDateSeverityMatches(row,from,to,severity)))&&(!query||row.some((value,i)=>value!==null&&[String(value),regulatoryCell(fields[i],value)].some(v=>v.toLocaleLowerCase("en-US").includes(query)))));
   const pages=Math.max(1,Math.ceil(matched.length/25));page=Math.min(Math.max(1,page),pages);
   const rows=matched.slice((page-1)*25,page*25);
   const csvRows=()=>csv("facilitysignal-"+r.ccn+"-"+s+".csv",[["source","dataset_id","release","directory_ccn","directory_state","association",...fields],...matched.map(row=>[s,nursingRegulatorySources[s][0],manifest.release,r.ccn,r.state,nursingRegulatorySources[s][2],...row])]);
   const exportButton=button("Export matching regulatory records",csvRows,"secondary");exportButton.disabled=!matched.length;
   const pager=add(node("div","pager"),node("span","page-count","Page "+page+" of "+pages));
   if(page>1)pager.append(button("Previous",()=>{page--;applyRegulatoryState()},"secondary"));
   if(page<pages)pager.append(button("Next",()=>{page++;applyRegulatoryState()},"secondary"));
   detail.replaceChildren(node("h3",null,nursingRegulatoryLabels[s]),node("p","small","CMS dataset "+nursingRegulatorySources[s][0]+" · "+manifest.release+" · "+nursingRegulatoryLinks[nursingRegulatorySources[s][2]]),
    node("p","notice",n(matched.length)+" matching regulatory source records of "+n(raw.length)+" for this provider."),...((nursingCitationFamilies.includes(s)&&((from&&!fiscalDate(from))||(to&&!fiscalDate(to))||(from&&to&&from>to)))?[node("p","notice","Invalid survey date range. Use valid YYYY-MM-DD dates in ascending order.")]:[]),add(controls(),exportButton),
    rows.length?regulatoryResultTable(fields.map(k=>nursingRegulatoryFields[k]||k),rows.map(row=>row.map((value,i)=>i===2&&["health_citations","fire_citations"].includes(s)?link(regulatoryCell(fields[i],value),route("nursing-finding",{ccn:r.ccn,state:r.state,family:s,position:raw.indexOf(row)+1,edition:manifest.release,pack:nursingRegulatoryPin,q:query,correction,from,to,severity,page,return:initial.return})):regulatoryCell(fields[i],value)))):node("p","notice",raw.length?"No records match the current filter.":"No matching source observations in this retained edition; this is not evidence of compliance."),pager);
  }
  // Persist applied state without replacing the current dossier or losing focus.
  // Traversal between distinct fragment entries uses the existing hashchange renderer.
  function applyRegulatoryState(){
   renderDetail();
   const {view,p}=parse();
   if(epoch!==serial||signal.aborted||view!=="facility"||p.source!==r.source||p.state!==r.state||p.ccn!==r.ccn)return;
   const next=route("facility",{...p,regulatory_source:currentSource,regulatory_q:query,regulatory_correction:correction,regulatory_from:from,regulatory_to:to,regulatory_severity:severity,regulatory_page:page,regulatory_focus:1});
   if(next!==location.hash)history.pushState(null,"",next);
  }
  form.addEventListener("submit",e=>{e.preventDefault();const v=new FormData(form);currentSource=v.get("regulatory_source");query=String(v.get("regulatory_q")||"").trim().slice(0,100).toLocaleLowerCase("en-US");correction=nursingCitationFamilies.includes(currentSource)?nursingCorrectionFilter(v.get("regulatory_correction")||""):"";from=nursingCitationFamilies.includes(currentSource)?nursingCitationDateBound(v.get("regulatory_from")):"";to=nursingCitationFamilies.includes(currentSource)?nursingCitationDateBound(v.get("regulatory_to")):"";severity=nursingCitationFamilies.includes(currentSource)?nursingSeverityFilter(v.get("regulatory_severity")||""):"";page=1;applyRegulatoryState()});
  choose.querySelector("select").addEventListener("change",()=>{currentSource=choose.querySelector("select").value;query="";correction="";from="";to="";severity="";search.querySelector("input").value="";syncCorrectionControl();page=1;applyRegulatoryState()});
  const chronologyOpen=initial.nursing_chronology==="1",contextOpen=!chronologyOpen&&initial.nursing_date_context==="1",contextToggle=button(contextOpen?"Hide regulatory date context":"Explore regulatory date context",()=>set("facility",{...parse().p,nursing_chronology:"",nursing_date_context:contextOpen?"":"1",nursing_context_corrections:"",nursing_context_denials:"",nursing_context_date:"",nursing_context_axis:"",nursing_context_page:"",regulatory_focus:1}),"secondary");
  const chronologyToggle=button(chronologyOpen?"Hide regulatory chronology":"Explore regulatory chronology",()=>set("facility",{...parse().p,nursing_chronology:chronologyOpen?"":"1",nursing_date_context:"",nc_axis:"",nc_mode:"",nc_from:"",nc_to:"",nc_page:"",regulatory_focus:1}),"secondary");
  sec.replaceChildren(heading,disclaimer,scope,contextToggle,chronologyToggle,...(contextOpen?[nursingDateContextPanel(r,records,manifest,initial)]:[]),...(chronologyOpen?[nursingChronologyPanel(r,records,manifest,initial)]:[]),form,detail,node("p","small","Tag descriptions are CMS generic descriptions, not individual inspection narratives. Source row counts include repeated historical observations. Summary category breakdowns are unavailable."),originalCitationView(r,records,signal));
  syncCorrectionControl();renderDetail();sec.dataset.ready="true";
 }catch(e){if(epoch!==serial||signal.aborted)return;sec.replaceChildren(node("h2",null,"CMS inspections & regulatory history"),node("p","notice","Verified individual regulatory records are unavailable. No missing values or compliance status inferred."));sec.dataset.ready="error"}
}


/* A nursing finding is keyed by its retained position within one immutable
 * provider/source array, not a fabricated publisher citation identifier. */
function nursingRelatedCitationRows(raw,position){
 const tag=raw[position-1]?.[2];
 if(typeof tag!=="string"||!/^[A-Z][0-9]{4}$/.test(tag))return [];
 return raw.flatMap((row,i)=>i+1!==position&&row[2]===tag?[{position:i+1,row,date:fiscalDate(row[0])?row[0]:""}]:[])
  .sort((a,b)=>(a.date<b.date?1:a.date>b.date?-1:0)||a.position-b.position);
}
function nursingFindingCarry(p){
 const prior={};
 for(const key of ["q","correction","from","to","severity","page","date_mode","date_ref","date_page","return"]){
  if(typeof p[key]==="string"&&p[key].length<= (key==="return"?500:100))prior[key]=p[key];
 }
 return prior;
}
// CMS State Operations Manual, chapter 7, §§7400 and 7410.2; historical code meaning only.
// The October 2026 publisher dictionary and admitted health/fire records use B–L.
function nursingScopeSeverityContext(family,code){
 if((family!=="health_citations"&&family!=="fire_citations")||typeof code!=="string"||!/^[B-L]$/.test(code))return null;
 const idx=code.charCodeAt(0)-65;
 const scope=["isolated","pattern","widespread"][idx%3];
 const severity=["no actual harm; only minimal harm was possible","no actual harm; more than minimal harm was possible, below immediate jeopardy","actual harm; below immediate jeopardy","immediate jeopardy"][Math.floor(idx/3)];
 return {scope,severity,code};
}
function nursingScopeSeverityNote(family,code,prefix="Published CMS code"){
 const info=nursingScopeSeverityContext(family,code);
 return info?node("p","small",prefix+" "+info.code+": "+info.scope+"; "+info.severity+"."):null;
}
function nursingFindingComparison(raw,anchor,picked){
 if(!/^[1-9][0-9]{0,7}$/.test(String(picked??"")))return null;
 const position=Number(picked),a=raw[anchor-1],b=raw[position-1];
 if(!Array.isArray(a)||!Array.isArray(b)||a.length!==10||b.length!==10||position===anchor||typeof a[2]!=="string"||!/^[A-Z][0-9]{4}$/.test(a[2])||a[2]!==b[2])return null;
 const absent=v=>v===null||v==="";
 const evidence=(x,y)=>absent(x)&&absent(y)?"Not reported in either":absent(x)||absent(y)?"Reported in one":x===y?"Same retained value":"Different retained values";
 return {position,values:a.map((v,i)=>[v,b[i],evidence(v,b[i])])};
}
// Exact public reading-list pointers. Keep these separate from saved facilities and their CSV.
const nursingEvidenceStoreKey="facilitysignal.public.nursing-evidence.v1",nursingEvidenceLimit=60;
function nursingEvidenceBookmarkKey(b){return [b.state,b.ccn,b.family,b.edition,b.pack,b.position,b.compare_position,b.tag].join(":")}
function validNursingEvidenceBookmark(b,jurisdictions){
 return !!b&&typeof b==="object"&&!Array.isArray(b)&&Object.keys(b).sort().join("|")==="ccn|compare_position|edition|family|pack|position|state|tag"&&
 typeof b.ccn==="string"&&/^[A-Z0-9]{6}$/.test(b.ccn)&&jurisdictions.includes(b.state)&&["health_citations","fire_citations"].includes(b.family)&&
 typeof b.edition==="string"&&/^\d{4}-\d{2}-\d{2}$/.test(b.edition)&&typeof b.pack==="string"&&/^[a-f0-9]{64}$/.test(b.pack)&&
 Number.isInteger(b.position)&&b.position>=1&&b.position<1e8&&Number.isInteger(b.compare_position)&&b.compare_position>=0&&b.compare_position<1e8&&b.compare_position!==b.position&&
 typeof b.tag==="string"&&/^[A-Z][0-9]{4}$/.test(b.tag);
}
function readNursingEvidenceBookmarks(storage,jurisdictions){
 const raw=storage.getItem(nursingEvidenceStoreKey);
 if(raw===null)return [];
 need(raw.length<=24000,"Saved nursing evidence could not be verified; storage unchanged.");
 let entries;try{entries=JSON.parse(raw)}catch{throw Error("Saved nursing evidence could not be verified; storage unchanged.")}
 need(Array.isArray(entries)&&entries.length<=nursingEvidenceLimit&&entries.every(b=>validNursingEvidenceBookmark(b,jurisdictions))&&
  new Set(entries.map(nursingEvidenceBookmarkKey)).size===entries.length,"Saved nursing evidence could not be verified; storage unchanged.");
 return entries;
}
function writeNursingEvidenceBookmark(storage,jurisdictions,b){
 need(validNursingEvidenceBookmark(b,jurisdictions),"Invalid nursing evidence pointer.");
 const entries=readNursingEvidenceBookmarks(storage,jurisdictions),k=nursingEvidenceBookmarkKey(b);
 if(entries.some(x=>nursingEvidenceBookmarkKey(x)===k))return false;
 need(entries.length<nursingEvidenceLimit,"Saved nursing evidence limit reached; no changes were made.");
 storage.setItem(nursingEvidenceStoreKey,JSON.stringify([...entries,b]));return true;
}
function removeNursingEvidenceBookmark(storage,jurisdictions,b){
 const entries=readNursingEvidenceBookmarks(storage,jurisdictions),k=nursingEvidenceBookmarkKey(b),keep=entries.filter(x=>nursingEvidenceBookmarkKey(x)!==k);
 if(keep.length!==entries.length)storage.setItem(nursingEvidenceStoreKey,JSON.stringify(keep));
}
function nursingEvidenceBookmarkLink(b,edition,pack){
 if(b.edition!==edition||b.pack!==pack)return null;
 return route("nursing-finding",{ccn:b.ccn,state:b.state,family:b.family,edition:b.edition,pack:b.pack,position:b.position,saved_tag:b.tag,
  ...(b.compare_position?{related_page:1,compare_position:b.compare_position}:{})});
}
function nursingEvidenceSaveActions(label,b){
 const status=node("small",null);status.setAttribute("role","status");
 return add(controls(),button(label,()=>{try{
  status.textContent=writeNursingEvidenceBookmark(localStorage,baseline.manifest.jurisdictions,b)?"Saved in this browser.":"Already saved in this browser.";
 }catch(e){status.textContent=e instanceof Error&&/storage unchanged|limit reached|Invalid nursing evidence/.test(e.message)?e.message:"Browser storage unavailable; evidence was not saved."}},"secondary"),
 link("View saved nursing evidence",route("portfolio",{nursing_evidence:1})),status);
}
function savedNursingEvidencePanel(scope={}){
 const sec=panel("Saved nursing evidence",node("p","small","These browser-local bookmarks point to exact published historical rows, not current findings, compliance or saved facility records. No notes or account are stored."),
  link("Back to saved facilities",route("portfolio",scope)));
 sec.id="portfolio-nursing-evidence";const status=node("p","small");status.setAttribute("role","status");
 try{
  const regions=baseline.manifest.jurisdictions,entries=readNursingEvidenceBookmarks(localStorage,regions);
  if(!entries.length){sec.append(node("p","notice","No nursing findings saved. Open an exact nursing finding or comparison to save it here."),link("Explore inspections and citations",route("inspections")));return sec}
  const rows=entries.map(b=>{
   const href=nursingEvidenceBookmarkLink(b,"2026-10-28",nursingRegulatoryPin),kind=b.compare_position?"Rows "+b.position+" and "+b.compare_position:"Row "+b.position;
   const target=href?link((b.compare_position?"Open comparison ":"Open finding ")+b.tag,href):node("span","small","Saved edition unavailable; no replacement used");
   const remove=button("Remove",()=>{try{removeNursingEvidenceBookmark(localStorage,regions,b);const replacement=savedNursingEvidencePanel(scope);sec.replaceWith(replacement);replacement.querySelector("h2").tabIndex=-1;replacement.querySelector("h2").focus();}catch{status.textContent="The bookmark could not be removed; storage was not cleared."}},"secondary compact");
   remove.setAttribute("aria-label","Remove saved "+(b.compare_position?"comparison ":"finding ")+b.tag+" for "+b.ccn+", "+kind);
   return [target,b.ccn+" ("+b.state+")",nursingRegulatoryLabels[b.family],b.tag+" · "+kind,b.edition,remove];
  });
  const tableBox=table(["Open evidence","Provider","Citation family","Retained row","Saved CMS edition","Action"],rows);
  tableBox.setAttribute("role","region");tableBox.setAttribute("aria-label","Saved exact nursing findings and comparisons");tableBox.tabIndex=0;
  sec.append(node("p","small","Open a saved item from the first column. On a narrow screen, scroll the table right to see the edition or Remove."),tableBox,status);
 }catch{sec.append(node("p","notice","Saved nursing evidence could not be verified. No bookmarks were opened or changed."))}
 return sec;
}
function nursingFindingComparisonPanel(c,fields,pin){
 const {state,ccn,family,manifest,position,returnTo,recordHref}=pin;
 const id="nursing-finding-comparison";
 if(!c){
  const invalid=panel("Comparison unavailable",node("p","notice","Choose a different retained finding with the exact same tag, provider, citation family and CMS edition."),link("Back to same-tag history",returnTo));
  invalid.id=id;return invalid;
 }
 const data=nursingRegulatorySources[family],render=(i,value)=>regulatoryCell(fields[i],value);
 const rows=c.values.map(([a,b,status],i)=>[nursingRegulatoryFields[fields[i]],render(i,a),render(i,b),status]);
 const report=()=>csv("facilitysignal-nursing-comparison-"+[state,ccn,family,position,c.position].join("-")+".csv",[
  ["dataset_id","release","ccn","state","citation_family","association","pack_manifest_sha256","selected_retained_position","compared_retained_position","field","selected_retained_value","compared_retained_value","comparison"],
  ...c.values.map(([a,b,status],i)=>[data[0],manifest.release,ccn,state,family,data[2],nursingRegulatoryPin,position,c.position,fields[i],a,b,status])
 ]);
 const results=table(["Retained field","Selected row "+position,"Compared row "+c.position,"Comparison"],rows);
 results.tabIndex=0;results.setAttribute("role","region");results.setAttribute("aria-label","Side-by-side retained CMS findings");
 const box=panel("Compare two retained findings",node("p","small","These rows match on provider, tag, citation family and CMS edition. Differences in retained values do not prove repeat violations, changes in risk or verified correction."),
  facts([["CMS dataset",data[0]],["CMS edition",manifest.release],["Provider",ccn+" ("+state+")"],["Exact tag",c.values[2][0]]]),
  nursingScopeSeverityNote(family,c.values[5][0],"Selected row CMS code"),nursingScopeSeverityNote(family,c.values[5][1],"Compared row CMS code"),
  node("p","small","CMS classifications are historical. Scope describes how widely CMS reported a finding at the time, not whether the issue persists."),results,
  add(controls(),link("Back to same-tag history",returnTo,"secondary"),link("Open retained row "+c.position,recordHref,"secondary"),button("Export two-row comparison",report,"secondary")),
  nursingEvidenceSaveActions("Save exact comparison",{state,ccn,family,edition:manifest.release,pack:nursingRegulatoryPin,position,compare_position:c.position,tag:c.values[2][0]}));
 box.id=id;box.style.gridTemplateColumns="minmax(0,1fr)";return box;
}
function nursingRelatedCitationPanel(p, raw, fields, position, family, state, ccn, manifest){
 const related=nursingRelatedCitationRows(raw,position);
 if(!related.length)return null;
 const viewSize=8,pages=Math.ceil(related.length/viewSize);
 const stablePage=v=>/^[1-9][0-9]{0,7}$/.test(String(v||""))?Number(v):1;
 const page=Math.min(stablePage(p.related_page),pages);
 const origin=/^[1-9][0-9]{0,7}$/.test(String(p.related_from||""))&&related.some(item=>item.position===Number(p.related_from))?Number(p.related_from):0;
 const prior=nursingFindingCarry(p);
 const routePage=(pos,from,rgPage,compare)=>route("nursing-finding",{...prior,ccn,state,family,edition:manifest.release,pack:nursingRegulatoryPin,position:pos,related_from:from||"",related_page:rgPage||"",compare_position:compare||""});
 const pane=add(node("details","panel"),node("summary",null,"Other retained findings with this tag ("+n(related.length)+")"));
 pane.id="nursing-finding-same-tag";pane.open=Boolean(p.related_page||origin);
 // Keep the expandable table from contributing its intrinsic width to the dossier.
 pane.style.display="block";
 const body=node("div");Object.assign(body.style,{display:"grid",gridTemplateColumns:"minmax(0,1fr)",gap:"12px",marginTop:"12px"});
 if(origin)body.append(link("Back to the finding you started from",routePage(origin,0,1)));
 body.append(node("p","small","Exact tag, same provider record, citation family and CMS edition. These are retained source rows, not a count of distinct inspections, repeat violations or current compliance."));
 const results=table(["Reported survey date","Survey type","Published scope / severity","Reported correction date","Exact finding","Compare"],related.slice((page-1)*viewSize,page*viewSize).map(item=>[
  ...[0,1,5,8].map(i=>regulatoryCell(fields[i],item.row[i])),
  link("Open retained row "+item.position,routePage(item.position,origin||position,page)),
  link("Compare row "+item.position,routePage(position,origin,page,item.position))]));
 results.setAttribute("role","region");results.setAttribute("aria-label","Other published records with the exact same tag");results.tabIndex=0;
 body.append(results);
 if(pages>1){
  const controls=add(node("div","pager"),node("span","page-count","Same-tag history page "+page+" of "+pages));
  if(page>1)controls.append(link("Previous same-tag records",routePage(position,origin,page-1)));
  if(page<pages)controls.append(link("Next same-tag records",routePage(position,origin,page+1)));
  body.append(controls);
 }
 return add(pane,body);
}
function exactNursingFindingQuery(query){
 const identity=["ccn","state","family","position","edition","pack"];
 const context=["fiscal_report","fiscal_return","saved_tag","date_mode","date_ref","date_page","q","correction","from","to","severity","page","return","compare_position","related_from","related_page"];
 return identity.every(k=>query.getAll(k).length===1)&&context.every(k=>query.getAll(k).length<=1);
}
const nursingWaterAppendix="https://www.cms.gov/Regulations-and-Guidance/Guidance/Manuals/Downloads/som107ap_pp_guidelines_ltcf.pdf#page=822";
const nursingWaterF880Effective="2025-04-25";
function nursingWaterGuidance(family,row){
 if(family!=="health_citations"||row?.[2]!=="F0880")return null;
 const date=fiscalDate(row[0])?row[0]:"";
 const timing=date?(date<nursingWaterF880Effective?"The survey predates the April 25, 2025 effective date printed for this F880 edition.":"The survey is on or after the April 25, 2025 effective date printed for this F880 edition."):"No qualified survey date is available for comparison with the displayed guidance.";
 const out=panel("Building water and infection prevention",
  node("p",null,"CMS Appendix PP discusses building-water management under this broad infection-prevention tag. F880 alone does not establish a water-system deficiency, a Legionella finding or an outbreak."),
  node("p","small",timing+" This reference does not identify what the surveyor cited or establish current compliance."),
  add(node("p","small"),"CMS State Operations Manual · Appendix PP · F880 · Water Management · ",provenance("CMS Appendix PP F880 water guidance",nursingWaterAppendix)));
 out.id="nursing-finding-water-guidance";
 return out
}

async function nursingFindingDetail(p,signal,epoch,routeHash){
 const query=new URLSearchParams(routeHash.slice(1).split("?").slice(1).join("?"));
 need(exactNursingFindingQuery(query),"Invalid or ambiguous exact nursing finding link. No different record was substituted.");
 const family=p.family,ccn=p.ccn||"",state=p.state||"";
 need(["health_citations","fire_citations"].includes(family)&&/^[A-Z0-9]{6}$/.test(ccn)&&baseline.manifest.jurisdictions.includes(state),"Invalid nursing finding key");
 need(p.edition==="2026-10-28"&&p.pack===nursingRegulatoryPin,"Nursing finding edition is unavailable; use the current verified dossier");
 need(/^[1-9][0-9]{0,7}$/.test(p.position||""),"Invalid retained pack position");
 const position=Number(p.position),dir=await directory("nursing",signal),r=dir.find(x=>x.ccn===ccn&&x.state===state);
 need(r,"Exact nursing provider record not found");
 const {records,manifest}=await loadNursingRegulatory(r,signal);if(epoch!==serial||signal.aborted)return;
 const raw=records[family],row=raw[position-1],fields=nursingRegulatorySources[family][4];
 need(row,"Exact retained nursing finding not found");
 if(Object.hasOwn(p,"saved_tag"))need(typeof p.saved_tag==="string"&&/^[A-Z][0-9]{4}$/.test(p.saved_tag)&&row[2]===p.saved_tag,"Saved nursing evidence tag no longer matches the exact source row");
 const dateContext=nursingFindingContextState(family,row,p.date_mode,p.date_ref,p.date_page);
 const back=route("facility",{source:"nursing",state,ccn,...(dateContext||{}),regulatory_source:family,regulatory_q:String(p.q||"").slice(0,100),regulatory_correction:nursingCorrectionFilter(p.correction||""),regulatory_from:nursingCitationDateBound(p.from),regulatory_to:nursingCitationDateBound(p.to),regulatory_severity:nursingSeverityFilter(p.severity||""),regulatory_page:/^[1-9][0-9]{0,7}$/.test(p.page||"")?p.page:1,regulatory_focus:1,return:p.return});
 if(/^\d{1,20}$/.test(p.fiscal_report||"")&&fiscalDate(row[0])){
  let periods;
  try{periods=await historicalReports("nursing",signal)}catch(e){signal.throwIfAborted()}
  if(epoch!==serial||signal.aborted)return;
  const match=periods&&reportRows(periods,r).find(x=>x.report_key===p.fiscal_report&&x.period_begin<=row[0]&&row[0]<=x.period_end);
  if(match)app.append(link("Back to cost report "+match.report_key,route("historical-report",{source:"nursing",state,ccn,report:match.report_key,return:typeof p.fiscal_return==="string"&&p.fiscal_return.length<1000&&/^#(?:historical-reports|fiscal-evidence)\?[^#]+$/.test(p.fiscal_return)?p.fiscal_return:""})))
 }
 const f=i=>regulatoryCell(fields[i],row[i]),label=nursingRegulatoryLabels[family],dataset=nursingRegulatorySources[family][0];
 app.append(link(dateContext?"Back to facility date context":"Back to facility regulatory history",back),pagehead("Nursing / "+label,"Deficiency tag "+f(2),r.name+" · "+state+" · "+ccn+" · "+f(0)));
 const identity=panel("Published finding",facts([["Survey date",f(0)],["Survey type",f(1)],["Deficiency tag",f(2)],["Category",f(3)],["Scope / severity code",f(5)]]),nursingScopeSeverityNote(family,row[5]),node("p","small","Scope and severity are shown as published. This historical observation is not a current compliance conclusion."),node("h3",null,"Published tag description"),node("p",null,f(4)),node("p","small","The description is the generic CMS tag wording, not the individual inspection narrative."));identity.id="nursing-finding-record";
 const correction=panel("Reported correction evidence",facts([["Reported correction wording",f(6)],["Correction interpretation",f(7)],["Reported correction date",f(8)],["Date evidence",f(9)]]),node("p","small","Reported correction is not independent evidence of a completed correction or revisit. Individual inspection narratives and follow-up verification remain unavailable."));correction.id="nursing-finding-correction";
 const headers=["source","dataset_id","release","directory_ccn","directory_state","association","retained_pack_position","pack_manifest_sha256",...fields];
 const exportSelected=()=>csv("facilitysignal-nursing-finding.csv",[headers,[family,dataset,manifest.release,ccn,state,nursingRegulatorySources[family][2],position,nursingRegulatoryPin,...row]]);
 const source=panel("Exact source provenance",facts([["Dataset ID",dataset],["Source edition",manifest.release],["Provider association",nursingRegulatoryLinks[nursingRegulatorySources[family][2]]],["Retained pack position",position],["Pack manifest SHA-256",nursingRegulatoryPin]]),node("p","small","Position is one-based within this provider and citation family in the pinned delivery array. It is not a CMS citation ID, source-file ordinal or distinct inspection identifier."),button("Export exact finding",exportSelected,"secondary"),
  /^[A-Z][0-9]{4}$/.test(row[2]||"")?nursingEvidenceSaveActions("Save exact finding",{state,ccn,family,edition:manifest.release,pack:nursingRegulatoryPin,position,compare_position:0,tag:row[2]}):null);source.id="nursing-finding-provenance";
 app.append(identity);const waterGuidance=nursingWaterGuidance(family,row);if(waterGuidance)app.append(waterGuidance);app.append(correction,source,originalCitationView(r,records,signal,{finding:{family,position,row}}));
 const related=nursingRelatedCitationPanel(p,raw,fields,position,family,state,ccn,manifest);
 if(related)app.append(related);
 if(Object.hasOwn(p,"compare_position")){
  const c=nursingFindingComparison(raw,position,p.compare_position),origin=nursingFindingComparison(raw,position,p.related_from)?.position;
  const relatedPage=/^[1-9][0-9]{0,7}$/.test(p.related_page||"")?p.related_page:"1";
  const stateParams={...nursingFindingCarry(p),ccn,state,family,edition:manifest.release,pack:nursingRegulatoryPin,position,related_from:origin,related_page:relatedPage};
  const returnTo=route("nursing-finding",stateParams);
  const recordHref=c?route("nursing-finding",{...stateParams,position:c.position,related_from:position}):returnTo;
  const comparison=nursingFindingComparisonPanel(c,fields,{state,ccn,family,manifest,position,returnTo,recordHref});
  if(related)app.insertBefore(comparison,related);else app.append(comparison);
  requestAnimationFrame(()=>{if(epoch===serial&&!signal.aborted){comparison.tabIndex=-1;comparison.focus();}});
 }
}

const hospitalQcorPin="abf49ff108e06e7444fe8184d7137586866ee6e8f75e9a91a8f418a8cdfb149d";
const hospitalQcorSource="0827c681005f3fe61b5e46f6448c3128456b5a7b25b0318738ab764d418c4eec";
const hospitalQcorCategories=["hospital","long-term-hospital","rehabilitation"];
const hospitalQcorFields=["source_ordinal","survey_event_id","survey_date","survey_type","deficiency_tag","published_tag_description","tag_type","row_kind","reported_hospital_subtype","cms_region"];
const hospitalQcorLabels=["Source row","Survey event ID","Survey date","Survey type","Tag","Published generic tag description","Tag type","Row kind","Reported subtype","CMS region"];
async function hospitalQcor(ccn,state,signal,reloadPath=""){
 need(/^[A-Z0-9]{6}$/.test(ccn)&&/^[A-Z]{2}$/.test(state),"Invalid QCOR source key");
 const root="cms-qcor-hospital/",m=await exact(root+"manifest.json",hospitalQcorPin,signal,20_000_000,reloadPath===root+"manifest.json");
 need(m.format_version===1&&m.source.source_id==="FS-020"&&m.source.source_sha256===hospitalQcorSource&&m.source.publisher_release===null&&m.source.source_capture==="2026-11-25T19:05:37.859410+00:00"&&JSON.stringify(m.source.fields)===JSON.stringify(hospitalQcorFields)&&m.summary.rows===284391&&m.summary.events===81025&&m.summary.source_ccn_state_keys===6952&&exactObjectKeys(m.directories,hospitalQcorCategories),"Hospital QCOR manifest mismatch");
 for(const s of hospitalQcorCategories){const x=m.directories[s];need(x.sha256===sourcePins[s][3]&&x.release===sourcePins[s][1]&&x.records===sourcePins[s][2],"Hospital QCOR directory pin mismatch")}
 const bucket=nursingRegulatoryBucket(ccn,state),pin=m.shards[bucket];
 if(!pin)return {record:null,manifest:m};
 need(Number.isSafeInteger(pin.bytes)&&pin.bytes>0&&pin.bytes<=16*1024*1024,"Hospital QCOR shard size invalid");
 const shardPath=root+"shards/"+bucket+".json",pack=await exact(shardPath,pin.sha256,signal,20_000_000,reloadPath===shardPath);
 need(pack.format_version===1&&pack.bucket===bucket&&pack.source_sha256===hospitalQcorSource&&Object.keys(pack.records).length===pin.provider_keys,"Hospital QCOR shard mismatch");
 let total=0;for(const [id,v] of Object.entries(pack.records)){
  need(/^[A-Z0-9]{6}$/.test(id)&&nursingRegulatoryBucket(id,state)===bucket&&exactObjectKeys(v,["directory_sources","rows"])&&Array.isArray(v.directory_sources)&&new Set(v.directory_sources).size===v.directory_sources.length&&v.directory_sources.every(s=>hospitalQcorCategories.includes(s))&&Array.isArray(v.rows)&&v.rows.every(row=>Array.isArray(row)&&row.length===10&&Number.isSafeInteger(row[0])&&row.slice(1).every(x=>x===null||typeof x==="string")&&["memo","tag"].includes(row[7])),"Hospital QCOR row mismatch");total+=v.rows.length;
 }
 need(total===pin.rows,"Hospital QCOR row total mismatch");
 const record=Object.hasOwn(pack.records,ccn)?pack.records[ccn]:null;
 if(record){
  const dirs=await Promise.all(hospitalQcorCategories.map(s=>directory(s,signal)));
  const candidates=hospitalQcorCategories.filter((s,i)=>dirs[i].some(r=>r.ccn===ccn&&r.state===state)).sort();
  need(JSON.stringify(candidates)===JSON.stringify([...record.directory_sources].sort()),"Hospital QCOR association changed")
 }
 return {record,manifest:m};
}
function hospitalReportedSurveyGroups(rows){
 const groups=new Map();let ungrouped=0;
 for(const r of rows){
  if(typeof r[1]!=="string"||r[1]===""||!fiscalDate(r[2])){ungrouped++;continue}
  const key=JSON.stringify([r[1],r[2]]);
  const g=groups.get(key)||{event:r[1],date:r[2],ordinal:r[0],tags:0,memos:0};
  g.ordinal=Math.min(g.ordinal,r[0]);
  if(r[7]==="tag")g.tags++;else g.memos++;
  groups.set(key,g)
 }
 return {groups:[...groups.values()].sort((a,b)=>b.date.localeCompare(a.date)||a.event.localeCompare(b.event)||a.ordinal-b.ordinal),ungrouped}
}
function renderHospitalQcor(sec,ccn,state,record,m,source,initial={}){
 const heading=node("h2",null,"CMS hospital inspections & regulatory history");
 const disclaimer=node("p","small","Historical CMS QCOR Hospital 2567 structured source records, captured November 25, 2026; publisher release date not reported. Memo rows are not deficiency citations. Survey-event groups are not necessarily distinct inspections. No current compliance, correction, property or accreditation conclusion.");
 if(!record){sec.replaceChildren(heading,disclaimer,node("p","notice","No matching historical source observations in this retained edition; not evidence of compliance."));sec.dataset.ready="true";return}
 const candidates=record.directory_sources;
 if(source&&(candidates.length!==1||candidates[0]!==source)){
  sec.replaceChildren(heading,disclaimer,node("p","notice","Ambiguous or unresolved directory association. Individual records remain separate in source-native research."),link("Inspect separate QCOR source record",route("hospital-regulatory",{ccn,state}),"button secondary"));sec.dataset.ready="true";return
 }
 const association=candidates.length===1?"One exact CCN and reported-state directory candidate ("+sourceLabel(candidates[0])+")":candidates.length>1?"Multiple exact CCN and state directory candidates; unresolved":"No exact directory candidate; source-native record only";
 const raw=record.rows,summary=hospitalReportedSurveyGroups(raw),events=summary.groups.length,groupMode=initial.qcor_view==="survey";
 const selectedKind=["all","tag","memo"].includes(initial.kind)?initial.kind:"all",selectedQuery=String(initial.q||"").trim().slice(0,100),selectedPage=/^[1-9][0-9]{0,5}$/.test(initial.page||"")?Number(initial.page):1;
 const kind=field("Record kind","qcor_kind",selectedKind,[["all","All source rows"],["tag","Deficiency-tag rows"],["memo","Memo rows"]]),search=field("Search hospital regulatory records","qcor_q",selectedQuery);
 const form=add(node("form","filterbar"),kind,search,node("button",null,"Apply hospital filters"));
 const detail=node("div","panel");detail.id="hospital-qcor-results";detail.setAttribute("aria-live","polite");
 let k=selectedKind,q=selectedQuery.toLocaleLowerCase("en-US"),page=selectedPage;
 const modeLink=link(groupMode?"Show individual QCOR source rows":"Group by reported survey key",route("hospital-regulatory",{ccn,state}),"button secondary");
 function draw(syncUrl=false){
  const matches=raw.filter(row=>(k==="all"||row[7]===k)&&(!q||row.some(v=>v!==null&&String(v).toLocaleLowerCase("en-US").includes(q))));
  modeLink.href=route("hospital-regulatory",{ccn,state,kind:k==="all"?"":k,q,qcor_view:groupMode?"":"survey"});
  if(groupMode){
   const {groups,ungrouped}=hospitalReportedSurveyGroups(matches),pages=Math.max(1,Math.ceil(groups.length/25));page=Math.min(Math.max(1,page),pages);
   if(syncUrl)history.replaceState(history.state,"",route("hospital-regulatory",{ccn,state,kind:k==="all"?"":k,q,page:page>1?page:"",qcor_view:"survey"}));
   const groupHref=g=>route("hospital-finding",{ccn,state,ordinal:g.ordinal,kind:k,q,page,qcor_view:"survey"});
   const pager=add(node("div","pager"),node("span","page-count","Page "+page+" of "+pages));
   if(page>1)pager.append(button("Previous",()=>{page--;draw(true)},"secondary"));
   if(page<pages)pager.append(button("Next",()=>{page++;draw(true)},"secondary"));
   const out=button("Export matching QCOR survey-key groups (CSV)",()=>csv("facilitysignal-qcor-reported-survey-keys-"+state+"-"+ccn+".csv",[
    ["reported_ccn","reported_state","source_id","source_sha256","source_capture","directory_association","reported_survey_event_id","reported_survey_date","matching_tag_rows","matching_memo_rows","representative_matching_source_ordinal","facilitysignal_url"],
    ...groups.map(g=>[ccn,state,"FS-020",hospitalQcorSource,m.source.source_capture,association,g.event,g.date,g.tags,g.memos,g.ordinal,new URL(groupHref(g),location.href).href])]),"secondary");
   out.disabled=!groups.length;
   const groupedRows=matches.length-ungrouped;
   const groupCount=n(groups.length)+" reported survey "+(groups.length===1?"key":"keys");
   const rowCount=n(groupedRows)+" matching QCOR source "+(groupedRows===1?"row":"rows");
   const ungroupedNote=ungrouped===1?"1 matching row lacks a qualified key.":n(ungrouped)+" matching rows lack a qualified key.";
   detail.replaceChildren(node("p","notice",groupCount+" across "+rowCount+". "+ungroupedNote),node("p","small","A key combines the reported survey ID and date. It is not a unique inspection. Counts reflect the current filter; open a key to see all its retained source rows."),add(controls(),out),groups.length?namedTable("hospital-qcor-survey-groups","Reported QCOR survey-key groups",["Reported survey key (ID · date)","Matching tag rows","Matching memo rows"],groups.slice((page-1)*25,page*25).map(g=>[link(g.event+" · "+g.date,groupHref(g)),n(g.tags),n(g.memos)])):node("p","notice","No qualified survey keys match these filters."),pager);
   return
  }
  const pages=Math.max(1,Math.ceil(matches.length/25));page=Math.min(Math.max(1,page),pages);
  const out=button("Export matching hospital records",()=>csv("facilitysignal-qcor-"+state+"-"+ccn+".csv",[["source_id","source_sha256","source_capture","reported_ccn","reported_state","directory_association",...hospitalQcorFields],...matches.map(row=>["FS-020",hospitalQcorSource,m.source.source_capture,ccn,state,association,...row])]),"secondary");out.disabled=!matches.length;
  const pager=add(node("div","pager"),node("span","page-count","Page "+page+" of "+pages));if(page>1)pager.append(button("Previous",()=>{page--;draw()},"secondary"));if(page<pages)pager.append(button("Next",()=>{page++;draw()},"secondary"));
  detail.replaceChildren(node("p","notice",n(matches.length)+" matching QCOR source rows of "+n(raw.length)+"."),add(controls(),out),matches.length?table(hospitalQcorLabels,matches.slice((page-1)*25,page*25).map(row=>row.map((v,i)=>i===0?link(String(v),route("hospital-finding",{ccn,state,ordinal:v,source,kind:k,q,page})):v===null||v===""?"Not reported":String(v)))):node("p","notice","No records match the current filter."),pager)
 }
 form.addEventListener("submit",e=>{e.preventDefault();const v=new FormData(form);k=v.get("qcor_kind");q=String(v.get("qcor_q")||"").trim().slice(0,100).toLocaleLowerCase("en-US");page=1;draw(groupMode)});
 sec.replaceChildren(heading,disclaimer,facts([["Reported source CCN",ccn],["Reported source state",state],["Association",association],["Reported survey-key groups",n(events)],["Rows without a qualified survey key",n(summary.ungrouped)],["Deficiency-tag rows",n(raw.filter(r=>r[7]==="tag").length)],["Memo rows",n(raw.filter(r=>r[7]==="memo").length)]]),add(controls(),modeLink),form,detail,node("p","small","Structured published tag descriptions are not inspection narratives. Source ordinal and repeated rows are preserved."));draw();sec.dataset.ready="true";
}
async function appendHospitalQcor(r,signal,epoch){
 if(!hospitalQcorCategories.includes(r.source))return;
 const sec=panel("CMS hospital inspections & regulatory history",node("p","loading","Checking the verified QCOR source records…"));sec.id="hospital-qcor-history";app.append(sec);
 try{const {record,manifest}=await hospitalQcor(r.ccn,r.state,signal);if(epoch===serial)renderHospitalQcor(sec,r.ccn,r.state,record,manifest,r.source)}catch(e){if(epoch!==serial||signal.aborted)return;sec.replaceChildren(node("h2",null,"CMS hospital inspections & regulatory history"),node("p","notice","Verified QCOR individual records unavailable. No compliance status inferred."));sec.dataset.ready="error"}
}
async function hospitalRegulatoryResearch(p,signal,epoch){
 const ccn=String(p.ccn||"").trim().toUpperCase(),state=String(p.state||"").trim().toUpperCase();
 need((!ccn||/^[A-Z0-9]{6}$/.test(ccn))&&(!state||/^[A-Z]{2}$/.test(state)),"Invalid QCOR source lookup");
 app.append(pagehead("Discover / hospital regulatory evidence","Hospital QCOR source records","Search exact historical reported CCN and state, including unmatched or ambiguous directory candidates. Source-native results are not confirmed facility identity."));
 const form=add(node("form","filterbar"),field("Reported CCN","ccn",ccn),field("Reported state (two letters)","state",state),node("button",null,"Find QCOR source records"));
 form.addEventListener("submit",e=>{e.preventDefault();set("hospital-regulatory",Object.fromEntries(new FormData(form)))});app.append(panel("Exact historical source lookup",form,link("Back to nursing regulatory research",route("regulatory")),link("Search ten additional QCOR source families",route("additional-regulatory"),"button secondary"),link("Search EMTALA source records",route("emtala-regulatory",{ccn,state}),"button secondary"),link("Research hospital price transparency actions",route("hpt-enforcement",{state}),"button secondary")));
 if(!ccn||!state)return;
 const sec=panel("CMS hospital inspections & regulatory history",node("p","loading","Checking retained QCOR source…"));sec.id="hospital-qcor-history";app.append(sec);
 try{const {record,manifest}=await hospitalQcor(ccn,state,signal);if(epoch!==serial)return;renderHospitalQcor(sec,ccn,state,record,manifest,null,p);if(record?.directory_sources.length)sec.append(add(controls(),...record.directory_sources.map(s=>link("Open "+sourceLabel(s)+" directory candidate",route("facility",{source:s,state,ccn,return:route("hospital-regulatory",{ccn,state})}),"button secondary"))))}catch(e){if(epoch!==serial||signal.aborted)return;sec.replaceChildren(node("h2",null,"CMS hospital inspections & regulatory history"),node("p","notice","Verified QCOR individual records unavailable. No compliance status inferred."));sec.dataset.ready="error"}
}


const hospitalWaterAppendix="https://www.cms.gov/regulations-and-guidance/guidance/manuals/downloads/som107ap_a_hospitals.pdf#page=402";
const hospitalWaterExpiredMemo="https://www.cms.gov/medicare/provider-enrollment-and-certification/surveycertificationgeninfo/policy-and-memos-to-states-and-regions-items/survey-and-cert-letter-17-30-";
const hospitalWaterGuidanceFrom="2025-09-05";
function hospitalWaterPublisherReference(label,href){
 need(href===hospitalWaterAppendix||href===hospitalWaterExpiredMemo,"Unknown hospital water publisher reference");
 return provenance(label,href);
}
function hospitalWaterGuidance(row,candidates){
 if(row[4]!=="A0750"||row[6]!=="Standard"||row[7]!=="tag"||row[8]!=="Short Term"||candidates.length!==1||candidates[0]!=="hospital")return null;
 const timing=!fiscalDate(row[2])?"This record has no qualified survey date.":row[2]<hospitalWaterGuidanceFrom?"The survey predates the September 5, 2025 effective date printed in the displayed guidance.":"The survey is on or after the September 5, 2025 effective date printed in the displayed guidance.";
 const sec=panel("Building water and infection prevention",node("p",null,"CMS Appendix A includes building-water management in its guidance for this broad infection-prevention tag. A0750 alone does not establish a water-system deficiency, a Legionella finding or an outbreak."),node("p","small",timing+" This is a reference, not a determination of what the surveyor cited or whether the facility is currently compliant."),add(node("p","small"),"CMS State Operations Manual · Appendix A · A-0750 · pp. 401–402 · ",hospitalWaterPublisherReference("CMS Appendix A water guidance",hospitalWaterAppendix)),add(node("p","small"),"CMS S&C 17-30 · archived memo · ",hospitalWaterPublisherReference("Expired CMS water memo",hospitalWaterExpiredMemo)),node("p","small","CMS marked the separate historical memo expired on September 2, 2025. Its expiry does not determine which other requirements apply."));
 sec.id="hospital-water-guidance";
 return sec;
}

function hospitalEarlierWaterRows(rows,anchor){
 if(!fiscalDate(anchor[2]))return [];
 return rows.filter(r=>r[0]!==anchor[0]&&r[4]===anchor[4]&&r[6]===anchor[6]&&r[7]===anchor[7]&&r[8]===anchor[8]&&fiscalDate(r[2])&&r[2]<anchor[2])
  .sort((a,b)=>b[2].localeCompare(a[2])||a[0]-b[0]);
}
function hospitalEarlierWaterPanel(record,anchor,manifest,back,context,association){
 const rows=hospitalEarlierWaterRows(record.rows,anchor),out=panel("Earlier A0750 observations at this hospital",
  node("p","small","Same reported hospital CCN and state, exact tag, Standard tag type and Short Term subtype in this retained CMS edition. Rows are not counts of inspections or water-related failures. A repeated tag does not establish that an issue persisted or that water was involved."));
 out.id="hospital-earlier-water-history";
 if(!rows.length){out.append(node("p","notice",fiscalDate(anchor[2])?"No earlier dated matching row is retained. This does not establish compliance.":"This record has no qualified survey date, so an earlier-history comparison is unavailable."));return out}
 const csvRows=()=>[["source_id","source_sha256","source_capture","reported_ccn","reported_state","directory_association","anchor_source_ordinal","anchor_survey_date",...hospitalQcorFields],
  ...rows.map(r=>["FS-020",hospitalQcorSource,manifest.source.source_capture,back.ccn,back.state,association,anchor[0],anchor[2],...r])];
 const results=node("div",null);
 out.append(node("p","small",n(rows.length)+" earlier matching source "+(rows.length===1?"row":"rows")+"."),button("Export earlier A0750 rows (CSV)",
  ()=>csv("facilitysignal-qcor-a0750-history-"+back.state+"-"+back.ccn+"-"+anchor[0]+".csv",csvRows()),"secondary"),results);
 let page=1;
 function draw(){
  const pages=Math.ceil(rows.length/25),nav=add(node("div","pager"),node("span","page-count","Page "+page+" of "+pages));
  if(page>1)nav.append(button("Previous",()=>{page--;draw()},"secondary"));
  if(page<pages)nav.append(button("Next",()=>{page++;draw()},"secondary"));
  results.replaceChildren(namedTable("hospital-earlier-water-rows","Earlier retained source rows",["Survey date","Reported event ID","Source row"],
    rows.slice((page-1)*25,page*25).map(r=>[r[2],r[1]||"Not reported",link("Open source row "+r[0],route("hospital-finding",{...back,...context,ordinal:r[0]}))])),pages>1?nav:node("span"));
 }
 draw();return out
}

/* A source-native reading view, not a reconstructed survey report. */
async function hospitalFindingDetail(p,signal,epoch){
 const ccn=String(p.ccn||"").trim().toUpperCase(),state=String(p.state||"").trim().toUpperCase(),ordinal=String(p.ordinal||"");
 need(/^[A-Z0-9]{6}$/.test(ccn)&&/^[A-Z]{2}$/.test(state)&&/^[1-9][0-9]{0,7}$/.test(ordinal),"Invalid hospital finding source key");
 const {record,manifest:m}=await hospitalQcor(ccn,state,signal);if(epoch!==serial||signal.aborted)return;
 const back={ccn,state,kind:["all","tag","memo"].includes(p.kind)?p.kind:"all",q:String(p.q||"").trim().slice(0,100),page:/^[1-9][0-9]{0,5}$/.test(p.page||"")?p.page:"1",qcor_view:p.qcor_view==="survey"?"survey":""};
 const rows=record?.rows.filter(x=>x[0]===Number(ordinal))||[];
 need(rows.length===1,"No unique finding at this source ordinal and provider key");
 const row=rows[0],candidates=record.directory_sources;
 const association=candidates.length===1?"One exact CCN and reported-state directory candidate ("+sourceLabel(candidates[0])+")":candidates.length>1?"Multiple exact CCN and state directory candidates; unresolved":"No exact directory candidate; source-native record only";
 const isMemo=row[7]==="memo",title=isMemo?"CMS survey memo":"CMS deficiency-tag observation";
 const links=[link(back.qcor_view==="survey"?"Back to matching survey keys":"Back to matching QCOR records",route("hospital-regulatory",back),"button secondary")];
 const timelineSource=candidates.length===1&&candidates[0]===p.source&&p.timeline_focus==="1"?candidates[0]:"";
 if(candidates.length===1&&candidates[0]==="hospital"&&/^\d{1,20}$/.test(p.fiscal_report||"")&&fiscalDate(row[2])){
  let periods;
  try{periods=await historicalReports("hospital",signal)}catch(e){signal.throwIfAborted()}
  if(epoch!==serial||signal.aborted)return;
  const match=periods&&reportRows(periods,{state,ccn,source:"hospital"}).find(x=>x.report_key===p.fiscal_report&&x.period_begin<=row[2]&&row[2]<=x.period_end);
  if(match)links.unshift(link("Back to cost report "+match.report_key,route("historical-report",{source:"hospital",state,ccn,report:match.report_key,return:typeof p.fiscal_return==="string"&&p.fiscal_return.length<1000&&/^#(?:historical-reports|fiscal-evidence)\?[^#]+$/.test(p.fiscal_return)?p.fiscal_return:""}),"button secondary"))
 }
 const incomingTimeline=timelineSource?hospitalTimelineState(p,timelineSource):null;
 const timelineReturn=incomingTimeline&&!incomingTimeline.error?hospitalTimelineRouteState(incomingTimeline):{};
 if(timelineReturn.timeline_focus)links.unshift(link("Back to filtered facility timeline",route("facility",{source:timelineSource,state,ccn,...timelineReturn}),"button secondary"));
 if(candidates.length===1)links.push(link("Open "+sourceLabel(candidates[0])+" directory candidate",route("facility",{source:candidates[0],ccn,state,return:route("hospital-regulatory",back)}),"button secondary"));
 app.append(pagehead("Regulatory / CMS hospital QCOR",title,"Read one exact historical source record and its related source-scoped survey records. The source does not establish current compliance."),add(controls(),links));
 const finding=panel("Reported finding details",facts([["CMS certification number (CCN)",ccn],["Reported state",state],["Survey date",row[2]],["Survey event ID",row[1]],["Survey type",row[3]],["Reported tag",row[4]],["Reported tag type",row[6]],["Source row",row[0]],["Record kind",isMemo?"Memo — not a deficiency citation":"Deficiency-tag observation"],["Directory association",association]]));
 finding.id="hospital-finding-record";
 app.append(finding,panel("What the published tag describes",node("p",null,row[5]||"No generic description reported."),node("p","small","This is the publisher's generic tag description, not the inspector's actual narrative or evidence that the finding remains unresolved.")),panel("Inspection report and follow-up",node("p","notice","Inspection narrative, plan of correction, correction date and revisit outcome are not available in this qualified projection. No correction or enforcement outcome is inferred from this record.")));
 const waterGuidance=hospitalWaterGuidance(row,candidates);if(waterGuidance)app.append(waterGuidance,hospitalEarlierWaterPanel(record,row,m,back,{source:p.source,...timelineReturn},association));
 const completeKey=typeof row[1]==="string"&&row[1]!==""&&fiscalDate(row[2]);
 const group=completeKey?record.rows.filter(x=>x[1]===row[1]&&x[2]===row[2]):[row];
 const event=panel("Records with this reported survey key",node("p","small",completeKey?"Exact reported CCN, state, event ID and survey date within the retained hospital QCOR source. Repeated source rows remain; not a cross-source or unique inspection count.":"The event identifier or date is unqualified; no other rows are grouped."),facts([["Related source observations",n(group.length)],["Deficiency-tag observations",n(group.filter(x=>x[7]==="tag").length)],["Memo observations",n(group.filter(x=>x[7]==="memo").length)]]));
 event.id="hospital-finding-event";
 const exportGroup=button("Export exact survey-key records",()=>csv("facilitysignal-qcor-survey-"+state+"-"+ccn+"-"+ordinal+".csv",[["source_id","source_sha256","source_capture","reported_ccn","reported_state","directory_association",...hospitalQcorFields],...group.map(x=>["FS-020",hospitalQcorSource,m.source.source_capture,ccn,state,association,...x])]),"secondary");
 const results=node("div","panel");let page=1;
 function draw(){
  const pages=Math.max(1,Math.ceil(group.length/25));
  page=Math.max(1,Math.min(page,pages));
  const pager=add(node("div","pager"),node("span","page-count","Page "+page+" of "+pages));if(page>1)pager.append(button("Previous",()=>{page--;draw()},"secondary"));if(page<pages)pager.append(button("Next",()=>{page++;draw()},"secondary"));
  results.replaceChildren(table(["Source row","Reported tag","Generic tag description","Tag type","Record kind"],group.slice((page-1)*25,page*25).map(x=>[x[0]===row[0]?String(x[0]):link(String(x[0]),route("hospital-finding",{...back,ordinal:x[0],source:p.source,...timelineReturn})),x[4],x[5],x[6],x[7]==="memo"?"Memo":"Deficiency-tag observation"])),pager);
 }
 event.append(add(controls(),exportGroup),results);draw();app.append(event,panel("Source and coverage",facts([["Publisher","CMS — QCOR Hospital 2567"],["Source register","FS-020"],["Capture",m.source.source_capture],["Publisher release date","Not reported"],["Reported subtype",row[8]],["CMS region",row[9]],["Source workbook SHA-256",hospitalQcorSource]]),node("p","small","Accreditation applicability and missing narrative fields remain separate source qualifications. Source ordinals and original fields are preserved in export.")));
}

const emtalaPin="3f031da1b74a89b68b8c234f8833fe80f9010e4ed21cc60d96f2288778757713";
const emtalaSource="a7ce02e260fb2b2bcbb5838bb3dff97b34674347e2f1c21840386a82e3cb212b";
const emtalaFields=hospitalQcorFields.slice(0,9);
const emtalaLabels=hospitalQcorLabels.slice(0,9);
const emtalaTitle="CMS EMTALA historical findings";
const emtalaFindingKey=row=>JSON.stringify([row[1],row[2],row[4],row[6],row[7]]);
function emtalaExactQuery(params){
 const keys=["ccn","state","event","date","edition"],seen=[...params.keys()];
 if(!["event","date","edition"].some(k=>params.has(k)))return null;
 need(seen.length===keys.length&&keys.every(k=>params.getAll(k).length===1),"Invalid exact EMTALA event link; no different records were substituted.");
 const q=Object.fromEntries(params);
 need(/^[A-Z0-9]{6}$/.test(q.ccn)&&/^[A-Z]{2}$/.test(q.state)&&/^[A-Z0-9]{6}$/.test(q.event)&&fiscalDate(q.date)&&q.edition===emtalaSource,"Invalid or stale exact EMTALA event link; no different records were substituted.");
 return q
}
function emtalaExactPath(ccn,state,row){return route("emtala-regulatory",{ccn,state,event:row[1],date:row[2],edition:emtalaSource})}
function emtalaExactRows(record,q){return (record?.rows||[]).filter(row=>row[1]===q.event&&row[2]===q.date).sort((a,b)=>a[0]-b[0])}
function emtalaSourceCsv(ccn,state,association,m,rows){
 return [["source_key","source_sha256","source_capture","reported_ccn","reported_state","directory_association","hospital_exact_finding_key_overlap",...emtalaFields],...rows.map(row=>["cms-qcor-emtala",emtalaSource,m.source.source_capture,ccn,state,association,"yes",...row])]
}
function renderEmtalaExactEvent(sec,q,record,m){
 const heading=node("h2",null,"Exact retained EMTALA survey event"),back=link("All retained EMTALA findings for this provider",route("emtala-regulatory",{ccn:q.ccn,state:q.state}),"button secondary");
 const rows=emtalaExactRows(record,q);
 if(!rows.length){sec.replaceChildren(heading,node("p","notice","This exact provider, event and date combination is not in the retained EMTALA edition. No other findings were substituted."),back);sec.dataset.ready="missing-event";return}
 const cs=record.directory_sources;
 const association=cs.length===1?"One exact CCN and reported-state directory candidate ("+sourceLabel(cs[0])+")":cs.length?"Multiple exact CCN and state directory candidates; unresolved":"No exact directory candidate; source-native record only";
 const presentation=rows.map(row=>row.map(v=>v===null||v===""?"Not reported":String(v)));
 const detail=table(emtalaLabels,presentation);
 detail.id="emtala-exact-event-findings";
 const compact=add(node("ul","emtala-event-findings-mobile"),presentation.map(row=>add(node("li","emtala-event-finding"),
  node("h3",null,"Tag "+row[4]),node("p","emtala-event-finding-description",row[5]),
  facts([["Source row",row[0]],["Survey type",row[3]],["Tag type",row[6]],["Row kind",row[7]],["Reported subtype",row[8]]]))));
 compact.id="emtala-exact-event-mobile";
 compact.setAttribute("aria-label","Exact retained EMTALA finding rows");
 const controlsRow=add(controls(),back,button("Export exact EMTALA event (CSV)",()=>csv("facilitysignal-emtala-event-"+q.state+"-"+q.ccn+"-"+q.event+"-"+q.date+".csv",emtalaSourceCsv(q.ccn,q.state,association,m,rows)),"secondary"));
 if(cs.length===1)controlsRow.append(link("Open "+sourceLabel(cs[0])+" directory candidate",route("facility",{source:cs[0],state:q.state,ccn:q.ccn,return:route("emtala-regulatory",q)}),"button secondary"));
 sec.replaceChildren(heading,node("p","small","Historical structured source rows. These findings overlap the general hospital QCOR source. Do not count them twice or infer current compliance, corrective action, case narrative or confirmed property identity."),facts([["Reported provider",q.state+" · "+q.ccn],["Survey event ID",q.event],["Reported date",q.date],["Exact retained finding rows",n(rows.length)],["Survey type not reported",n(rows.filter(r=>r[3]==="").length)],["Directory association",association],["Source edition","EMTALA QCOR · "+q.edition.slice(0,12)],["Source captured",m.source.source_capture]]),controlsRow,detail,compact,provenance("CMS QCOR EMTALA 2567s",m.source.source_url));sec.dataset.ready="exact-event"
}
async function loadEmtala(ccn,state,signal){
 need(/^[A-Z0-9]{6}$/.test(ccn)&&/^[A-Z]{2}$/.test(state),"Invalid EMTALA source key");
 const root="cms-qcor-emtala/",m=await exact(root+"manifest.json",emtalaPin,signal),s=m.summary;
 need(m.format_version===1&&m.source.name==="CMS QCOR EMTALA 2567s"&&m.source.source_sha256===emtalaSource&&m.source.publisher_release===null&&m.source.source_capture==="2026-12-01T19:40:25.097541+00:00"&&JSON.stringify(m.source.fields)===JSON.stringify(emtalaFields)&&exactObjectKeys(m.directories,hospitalQcorCategories)&&s.source_rows===11772&&s.source_event_keys===4822&&s.source_ccn_state_keys===2665&&s.missing_survey_type_rows===22&&s.narrative_fields===0&&s.canonical_properties_confirmed===0&&s.hospital_overlap_rows.exact_hospital_event_key_rows===11772&&s.hospital_overlap_rows.exact_hospital_structured_finding_key_rows===11772&&Object.keys(m.shards).length===390,"EMTALA manifest mismatch");
 for(const family of hospitalQcorCategories){const d=m.directories[family];need(d.sha256===sourcePins[family][3]&&d.release===sourcePins[family][1]&&d.records===sourcePins[family][2],"EMTALA directory edition mismatch")}
 const bucket=nursingRegulatoryBucket(ccn,state),pin=m.shards[bucket];
 if(!pin)return {record:null,manifest:m};
 need(Number.isSafeInteger(pin.bytes)&&pin.bytes>0&&pin.bytes<=16*1024*1024,"EMTALA shard size invalid");
 const pack=await exact(root+"shards/"+bucket+".json",pin.sha256,signal);
 need(pack.format_version===1&&pack.bucket===bucket&&pack.source_sha256===emtalaSource&&Object.keys(pack.records).length===pin.provider_keys,"EMTALA shard mismatch");
 const ordinals=new Set();let total=0;
 for(const [id,v] of Object.entries(pack.records)){
  need(/^[A-Z0-9]{6}$/.test(id)&&nursingRegulatoryBucket(id,state)===bucket&&exactObjectKeys(v,["directory_sources","rows"])&&Array.isArray(v.directory_sources)&&new Set(v.directory_sources).size===v.directory_sources.length&&v.directory_sources.every(f=>hospitalQcorCategories.includes(f))&&Array.isArray(v.rows)&&v.rows.length>0,"EMTALA provider record mismatch");
  for(const row of v.rows){
   need(Array.isArray(row)&&row.length===9&&Number.isSafeInteger(row[0])&&row[0]>=2&&row[0]<=11773&&!ordinals.has(row[0])&&typeof row[1]==="string"&&/^[A-Z0-9]{6}$/.test(row[1])&&typeof row[2]==="string"&&/^\d{4}-\d{2}-\d{2}$/.test(row[2])&&typeof row[3]==="string"&&typeof row[4]==="string"&&/^[A-Z0-9]{1,5}$/.test(row[4])&&(row[5]===null||typeof row[5]==="string")&&typeof row[6]==="string"&&row[7]==="tag"&&typeof row[8]==="string","EMTALA structured row mismatch");
   ordinals.add(row[0]);total++;
  }
 }
 need(total===pin.rows,"EMTALA shard population mismatch");
 const record=Object.hasOwn(pack.records,ccn)?pack.records[ccn]:null;
 if(record){
  const hospital=await hospitalQcor(ccn,state,signal);
  need(hospital.record&&JSON.stringify(hospital.record.directory_sources)===JSON.stringify(record.directory_sources),"EMTALA and hospital candidate association mismatch");
  const keys=new Set(hospital.record.rows.map(emtalaFindingKey));
  need(record.rows.every(row=>keys.has(emtalaFindingKey(row))),"EMTALA hospital structured-key overlap changed");
 }
 return {record,manifest:m}
}
function renderEmtala(sec,ccn,state,record,m,source){
 const heading=node("h2",null,emtalaTitle),note=node("p","small","Historical Emergency Medical Treatment and Labor Act (EMTALA) structured CMS QCOR 2567 source records, captured December 1, 2026; publisher release date not reported. All retained findings have an exact structured finding key in the separately displayed hospital history. Do not add these observations to hospital findings as distinct violations. No current compliance, correction or property identity conclusion; narratives were not retained.");
 const lookup=link("Search EMTALA source records",route("emtala-regulatory",{ccn,state}),"button secondary");
 if(!record){sec.replaceChildren(heading,note,node("p","notice","No matching EMTALA observations in this retained edition; not evidence of compliance."),lookup);sec.dataset.ready="true";return}
 const candidates=record.directory_sources;
 if(source&&(candidates.length!==1||candidates[0]!==source)){
  sec.replaceChildren(heading,note,node("p","notice","EMTALA directory association is ambiguous or unresolved. Findings remain separate in source-native research."),lookup);sec.dataset.ready="true";return
 }
 const association=candidates.length===1?"One exact CCN and reported-state directory candidate ("+sourceLabel(candidates[0])+")":candidates.length>1?"Multiple exact CCN and state directory candidates; unresolved":"No exact directory candidate; source-native record only";
 const raw=record.rows,events=new Set(raw.map(row=>JSON.stringify([row[1],row[2]]))).size;
 const form=add(node("form","filterbar"),field("Survey type reporting","emtala_type","all",[["all","All source rows"],["reported","Survey type reported"],["missing","Survey type not reported"]]),field("Search EMTALA findings","emtala_q",""),node("button",null,"Apply EMTALA filters"));
 const detail=node("div","panel");detail.id="emtala-qcor-results";detail.setAttribute("aria-live","polite");let mode="all",q="",page=1;
 function draw(){
  const matches=raw.filter(row=>(mode==="all"||(mode==="reported"?row[3]!=="":row[3]===""))&&(!q||row.some(v=>v!==null&&String(v).toLocaleLowerCase("en-US").includes(q))));
  const pages=Math.max(1,Math.ceil(matches.length/25));page=Math.min(Math.max(1,page),pages);
  const out=button("Export matching EMTALA records",()=>csv("facilitysignal-emtala-"+state+"-"+ccn+".csv",emtalaSourceCsv(ccn,state,association,m,matches)),"secondary");out.disabled=!matches.length;
  const pager=add(node("div","pager"),node("span","page-count","Page "+page+" of "+pages));if(page>1)pager.append(button("Previous",()=>{page--;draw()},"secondary"));if(page<pages)pager.append(button("Next",()=>{page++;draw()},"secondary"));
  detail.replaceChildren(node("p","notice",n(matches.length)+" matching EMTALA source rows of "+n(raw.length)+"."),add(controls(),out),matches.length?table(emtalaLabels,matches.slice((page-1)*25,page*25).map(row=>row.map((v,i)=>i===1&&fiscalDate(row[2])?link(v,emtalaExactPath(ccn,state,row)):v===null||v===""?"Not reported":String(v)))):node("p","notice","No EMTALA records match the current filter."),pager)
 }
 form.addEventListener("submit",e=>{e.preventDefault();const v=new FormData(form);mode=v.get("emtala_type");q=String(v.get("emtala_q")||"").trim().slice(0,100).toLocaleLowerCase("en-US");page=1;draw()});
 sec.replaceChildren(heading,note,facts([["Reported source CCN",ccn],["Reported source state",state],["Association",association],["Historical EMTALA source rows",n(raw.length)],["EMTALA survey-event groups",n(events)],["Rows with survey type not reported",n(raw.filter(row=>row[3]==="").length)],["Exact hospital finding-key overlap rows",n(raw.length)]]),form,detail,provenance("CMS QCOR EMTALA 2567s",m.source.source_url),lookup);draw();sec.dataset.ready="true"
}
function emtalaUnavailable(sec){sec.replaceChildren(node("h2",null,emtalaTitle),node("p","notice","Verified EMTALA individual records unavailable. No compliance status inferred."));sec.dataset.ready="error"}
async function appendEmtala(r,signal,epoch){
 if(!hospitalQcorCategories.includes(r.source))return;
 const sec=panel(emtalaTitle,node("p","loading","Checking the verified EMTALA source records…"));sec.id="emtala-qcor-history";app.append(sec);
 try{const {record,manifest}=await loadEmtala(r.ccn,r.state,signal);if(epoch===serial)renderEmtala(sec,r.ccn,r.state,record,manifest,r.source)}catch(e){if(epoch!==serial||signal.aborted)return;emtalaUnavailable(sec)}
}
async function emtalaResearch(p,signal,epoch){
 const exactEvent=emtalaExactQuery(new URLSearchParams(location.hash.split("?").slice(1).join("?")));
 const ccn=String(p.ccn||"").trim().toUpperCase(),state=String(p.state||"").trim().toUpperCase();
 need((!ccn||/^[A-Z0-9]{6}$/.test(ccn))&&(!state||/^[A-Z]{2}$/.test(state)),"Invalid EMTALA source lookup");
 app.append(pagehead("Discover / hospital regulatory evidence","EMTALA source records","Investigate retained historical EMTALA structured findings by reported CCN and state, including unresolved source records. Source observations overlap the general hospital findings and are not current compliance determinations."));
 const form=add(node("form","filterbar"),field("Reported CCN","ccn",ccn),field("Reported state (two letters)","state",state),node("button",null,"Find EMTALA source records"));
 form.addEventListener("submit",e=>{e.preventDefault();set("emtala-regulatory",Object.fromEntries(new FormData(form)))});app.append(panel("Exact EMTALA source lookup",form,link("Back to hospital QCOR research",route("hospital-regulatory",{ccn,state}),"button secondary")));
 if(!ccn||!state)return;
 const sec=panel(emtalaTitle,node("p","loading","Checking retained EMTALA source…"));sec.id="emtala-qcor-history";app.append(sec);
 try{const {record,manifest}=await loadEmtala(ccn,state,signal);if(epoch!==serial)return;if(exactEvent){renderEmtalaExactEvent(sec,exactEvent,record,manifest);return}renderEmtala(sec,ccn,state,record,manifest,null);if(record?.directory_sources.length)sec.append(add(controls(),...record.directory_sources.map(f=>link("Open "+sourceLabel(f)+" directory candidate",route("facility",{source:f,state,ccn,return:route("emtala-regulatory",{ccn,state})}),"button secondary"))))}catch(e){if(epoch!==serial||signal.aborted)return;emtalaUnavailable(sec)}
}

const hptPin="75ca8a0f0a14998a4561424f10b9eb0c4cd24f2926bff39decf450ed9d545c2d",hptSource="3f221b9685ce5181bda5a61d28c79ba982c3071004f82787543a74272510cee9";
const hptTitle="CMS hospital price transparency enforcement history";
const hptFields=["source_ordinal","source_row_sha256","case_id","reported_hospital_name","reported_address","reported_city","reported_state","action","action_date_raw","action_category","action_date_iso","action_date_state","directory_association","directory_candidates"];
const hptActions={"Administrative Closure":84,"CAP Request":2107,"CMP Notice":29,"Closure Notice":3869,"Met Requirements":3620,"Warning Notice":3646};
const hptDates={ambiguous:"Ambiguous — raw date only",both_same:"Same date under either interpretation",mdy_only:"Only month/day/year is valid"};
const hptAssoc={single_exact_candidate:"One exact directory candidate",multiple_exact_candidates:"Multiple exact directory candidates; unresolved",no_exact_candidate:"No exact directory candidate; source-native only"};
const hptDisplayName=value=>value.trim().replace(/\s+/g," ");
const hptCandidateKey=pair=>pair.join(":");
const hptMatch=(x,r)=>x[13].some(p=>hptCandidateKey(p)===key(r));
async function hptManifest(signal){
 const m=await exact("cms-hpt-enforcement/manifest.json",hptPin,signal),s=m.summary;
 need(m.format_version===1&&m.source.source_id==="FS-169"&&m.source.source_sha256===hptSource&&m.source.publisher_version==="1d33e294-6eed-48eb-a073-0c3e09847526"&&m.source.period==="2026-07-01/2026-07-31"&&m.source.source_capture==="2026-12-01T20:34:57.682013+00:00"&&JSON.stringify(m.source.fields)===JSON.stringify(hptFields)&&exactObjectKeys(m.directories,hospitalQcorCategories)&&s.stored_rows===13355&&s.distinct_nonblank_case_ids===8038&&s.case_ids_with_multiple_reported_location_tuples===0&&s.exact_duplicate_row_excess===0&&s.hospital_name_layout_control_rows===3&&s.canonical_properties_confirmed===0&&Object.keys(s.public_field_domain_exceptions).length===0&&Object.keys(m.shards).length===53,"HPT edition mismatch");
 need(exactObjectKeys(s.action_categories,Object.keys(hptActions))&&Object.keys(hptActions).every(k=>s.action_categories[k]===hptActions[k])&&s.action_date_states.ambiguous===4733&&s.action_date_states.both_same===425&&s.action_date_states.mdy_only===8197&&s.directory_association_rows.single_exact_candidate===2515&&s.directory_association_rows.multiple_exact_candidates===3&&s.directory_association_rows.no_exact_candidate===10837&&s.candidate_relationships===2521,"HPT summary mismatch");
 let total=0;for(const [st,p] of Object.entries(m.shards)){need(baseline.manifest.jurisdictions.includes(st)&&Number.isSafeInteger(p.rows)&&p.rows>0&&Number.isSafeInteger(p.bytes)&&p.bytes>0&&p.bytes<=16*1024*1024&&/^[a-f0-9]{64}$/.test(p.sha256),"HPT shard pin");total+=p.rows}
 need(total===13355,"HPT manifest population");
 for(const family of hospitalQcorCategories){const d=m.directories[family];need(d.sha256===sourcePins[family][3]&&d.release===sourcePins[family][1]&&d.records===sourcePins[family][2],"HPT directory pin")}
 return m
}
async function hptState(state,m,signal){
 need(baseline.manifest.jurisdictions.includes(state),"Invalid HPT reported state");
 const p=m.shards[state];if(!p)return [];
 const sh=await exact("cms-hpt-enforcement/shards/"+state+".json",p.sha256,signal);
 need(exactObjectKeys(sh,["format_version","source_sha256","state","rows"])&&sh.format_version===1&&sh.source_sha256===hptSource&&sh.state===state&&Array.isArray(sh.rows)&&sh.rows.length===p.rows,"HPT shard mismatch");
 const directories=await Promise.all(hospitalQcorCategories.map(f=>directory(f,signal)));
 const present=new Set(directories.flat().filter(r=>r.state===state).map(key)),seen=new Set();
 for(const row of sh.rows){
  need(Array.isArray(row)&&row.length===14&&Number.isSafeInteger(row[0])&&row[0]>=1&&row[0]<=13355&&!seen.has(row[0])&&/^[a-f0-9]{64}$/.test(row[1])&&typeof row[2]==="string"&&/^\d{1,4}$/.test(row[2])&&row.slice(3,10).every(x=>typeof x==="string"&&x.length>0&&x.length<=512)&&row[6].trim().toUpperCase()===state&&Object.hasOwn(hptActions,row[9])&&row[7].trim()===row[9]&&/^\d{1,2}\/\d{1,2}\/\d{4}$/.test(row[8].trim())&&Object.hasOwn(hptDates,row[11])&&(row[11]==="ambiguous"?row[10]===null:typeof row[10]==="string"&&/^\d{4}-\d{2}-\d{2}$/.test(row[10]))&&Object.hasOwn(hptAssoc,row[12])&&Array.isArray(row[13]),"HPT source row mismatch");
  const expected=row[13].length===0?"no_exact_candidate":row[13].length===1?"single_exact_candidate":"multiple_exact_candidates";
  need(row[12]===expected&&row[13].every(pair=>Array.isArray(pair)&&pair.length===3&&hospitalQcorCategories.includes(pair[0])&&pair[1]===state&&present.has(hptCandidateKey(pair)))&&new Set(row[13].map(hptCandidateKey)).size===row[13].length,"HPT candidate mismatch");
  seen.add(row[0]);
 }
 return sh.rows
}
async function loadHptForProvider(r,signal){
 const m=await hptManifest(signal),all=await hptState(r.state,m,signal),candidates=all.filter(x=>hptMatch(x,r));
 return {manifest:m,assigned:candidates.filter(x=>x[13].length===1),unresolved:candidates.filter(x=>x[13].length>1)};
}
function hptExactActionSelection(fragment){
 if(!fragment.startsWith("#hpt-enforcement?"))return null;
 const q=new URLSearchParams(fragment.slice("#hpt-enforcement?".length));
 if(!q.has("ordinal")&&!q.has("edition"))return null;
 const fields=["state","case","ordinal","edition"];
 need(q.size===fields.length&&fields.every(k=>q.getAll(k).length===1),"Invalid exact price-transparency action link. No broader lookup was substituted.");
 const state=q.get("state"),caseId=q.get("case"),raw=q.get("ordinal"),edition=q.get("edition"),ordinal=Number(raw);
 need(baseline.manifest.jurisdictions.includes(state)&&/^\d{1,4}$/.test(caseId)&&/^[1-9]\d{0,4}$/.test(raw)&&ordinal<=13355&&/^[a-f0-9]{64}$/.test(edition),"Invalid exact price-transparency action link. No broader lookup was substituted.");
 need(edition===hptSource,"This exact price-transparency action belongs to a different source edition. No broader lookup was substituted.");
 return {state,caseId,ordinal,edition};
}
function hptExactActionHref(row){
 return route("hpt-enforcement",{state:row[6].trim().toUpperCase(),case:row[2],ordinal:row[0],edition:hptSource});
}
function hptExactActionRow(rows,target){
 return rows.find(r=>r[0]===target.ordinal&&r[2]===target.caseId&&r[6].trim().toUpperCase()===target.state)??null;
}
function hptNotice(){return node("p","small","Historical CMS investigation actions in the July 2026 publisher edition, captured December 1, 2026. A case can have repeated actions; neither rows nor case IDs establish unique penalties or facilities. Exact reported name, address, city and state directory candidates are not confirmed physical-site relationships. No current compliance, outstanding fine amount or penalty balance inferred. Ambiguous dates remain unnormalized.")}
function hptActionResultNotice(count,total,exactRow=null){
 const notice=node("p","notice",n(count)+" matching historical action "+(count===1?"row":"rows")+" of "+n(total)+".");
 if(!exactRow)return notice;
 const raw=String(exactRow[8]??""),status=fiscalDate(exactRow[10])?"Qualified action date: "+exactRow[10]:raw.trim()?"No qualified action date. Reported: "+raw:"No qualified action date. Source date not reported.";
 return add(notice,node("br"),node("strong",null,"CMS action row "+exactRow[0]+" · "+exactRow[7]),node("br"),node("span",null,status))
}
function hptListFilters(params){
 const text=name=>typeof params[name]==="string"?params[name]:"";
 const rawPage=text("page");
 return {
  action:Object.hasOwn(hptActions,text("action"))?text("action"):"all",
  q:text("q").trim().slice(0,100),
  date:Object.hasOwn(hptDates,text("date"))?text("date"):"all",
  page:/^[1-9]\d{0,3}$/.test(rawPage)?Number(rawPage):1
 }
}
function hptListPath(state,caseId,{action,q,date,page}){
 return route("hpt-enforcement",{state,case:caseId,action:action==="all"?"":action,q,date:date==="all"?"":date,page:page>1?page:""})
}
function renderHptRows(sec,rows,m,state,source=null,ambiguous=0,initial={}){
 const heading=node("h2",null,hptTitle),cases=new Set(rows.map(x=>x[2]));
 const filters=add(node("form","filterbar"),field("Action type","hpt_action",initial.action||"all",[["all","All historical actions"],...Object.keys(hptActions).map(k=>[k,k])]),field("Case ID, hospital, address or city","hpt_q",initial.q||""),field("Date interpretation","hpt_date",initial.date||"all",[["all","All date states"],["ambiguous","Ambiguous date"],["both_same","Both interpretations agree"],["mdy_only","Only month/day/year valid"]]),node("button",null,"Apply enforcement filters"));
 const results=node("div","panel");results.id="hpt-enforcement-results";results.setAttribute("aria-live","polite");
 let action=initial.action||"all",q=initial.q||"",date=initial.date||"all",page=initial.page||1;
 function saveListHistory(){
  if(!initial.list)return;
  const next=hptListPath(state,initial.list.caseId,{action,q,date,page});
  // Keep applied list controls in the URL, without reloading the verified shard.
  // Back/Forward still emit hashchange and reconstruct the matching list.
  if(next!==location.hash)history.pushState(history.state,"",next)
 }
 function draw(){
  const needle=q.toLocaleLowerCase("en-US");
  const matches=rows.filter(r=>(action==="all"||r[9]===action)&&(date==="all"||r[11]===date)&&(!needle||r.slice(2,10).some(x=>hptDisplayName(x).toLocaleLowerCase("en-US").includes(needle))));
  const pages=Math.max(1,Math.ceil(matches.length/25));page=Math.min(Math.max(1,page),pages);
  const out=button("Export matching enforcement actions",()=>csv("facilitysignal-hpt-"+state+".csv",[["source_id","source_sha256","publisher_version",...hptFields],...matches.map(r=>["FS-169",hptSource,m.source.publisher_version,...r.slice(0,13),JSON.stringify(r[13])])]),"secondary");out.disabled=!matches.length;
  const pager=add(node("div","pager"),node("span","page-count","Page "+page+" of "+pages));if(page>1)pager.append(button("Previous",()=>{page--;saveListHistory();draw()},"secondary"));if(page<pages)pager.append(button("Next",()=>{page++;saveListHistory();draw()},"secondary"));
  const labels=["Source row","Case ID","Reported hospital","Reported address","City","State","Historical action","Raw action date","Qualified date","Date interpretation","Directory association"];
  const values=matches.slice((page-1)*25,page*25).map(r=>{
   const actionLink=link(String(r[0]),hptExactActionHref(r));actionLink.setAttribute("aria-label","Open CMS action row "+r[0]);
   const caseHref=route("hpt-enforcement",{state,case:r[2]});
   return [actionLink,link(r[2],caseHref),hptDisplayName(r[3]),r[4],r[5],r[6],r[7],r[8],r[10]??"Not normalized",hptDates[r[11]],add(node("div"),node("p","small",hptAssoc[r[12]]),...r[13].map(p=>link(sourceLabel(p[0])+" · "+p[2],route("facility",{source:p[0],state:p[1],ccn:p[2],return:initial.exactAction?hptExactActionHref(r):caseHref}))))];
  });
  results.replaceChildren(initial.exactAction?hptActionResultNotice(matches.length,rows.length,matches[0]??null):node("p","notice",n(matches.length)+" matching historical action rows of "+n(rows.length)+"."),add(controls(),out),matches.length?table(labels,values):node("p","notice","No historical action rows match this filter; not evidence of compliance."),pager)
 }
 filters.addEventListener("submit",e=>{e.preventDefault();const v=new FormData(filters);action=v.get("hpt_action");date=v.get("hpt_date");q=String(v.get("hpt_q")||"").trim().slice(0,100);page=1;saveListHistory();draw()});
 const overview=facts([["Reported jurisdiction",state],["Historical action observations",n(rows.length)],["Distinct investigation case IDs",n(cases.size)],["Civil monetary penalty notice rows",n(rows.filter(x=>x[9]==="CMP Notice").length)],["Ambiguous date rows",n(rows.filter(x=>x[11]==="ambiguous").length)],...(source?[["Unresolved multi-candidate rows excluded from dossier",n(ambiguous)]]:[])]);
 sec.replaceChildren(heading,hptNotice(),overview);
 if(source){sec.append(node("p","small","Only rows with one exact directory candidate matching this provider are included. Other candidate actions remain source-native."),link("Search all jurisdiction enforcement actions",route("hpt-enforcement",{state}),"button secondary"))}
 if(initial.exactAction)sec.append(node("p","notice","Showing exact published CMS action row "+initial.exactAction.ordinal+", not every action in this investigation."),link("View all actions for this investigation",route("hpt-enforcement",{state,case:initial.exactAction.caseId}),"button secondary"));
 sec.append(filters,results,provenance("CMS HPT historical action data",m.source.source_url));draw();sec.dataset.ready="true"
}
function hptUnavailable(sec){sec.replaceChildren(node("h2",null,hptTitle),node("p","notice","Verified historical price transparency actions unavailable. No compliance status inferred."));sec.dataset.ready="error"}
async function appendHpt(r,signal,epoch){
 if(!hospitalQcorCategories.includes(r.source))return;
 const sec=panel(hptTitle,node("p","loading","Checking the historical enforcement edition…"));sec.id="hpt-enforcement-history";app.append(sec);
 try{const {manifest,assigned,unresolved}=await loadHptForProvider(r,signal);if(epoch!==serial)return;renderHptRows(sec,assigned,manifest,r.state,r,unresolved.length);void appendHospitalDossierCmpEvidence(sec,assigned,r,signal,epoch)}catch(e){if(epoch!==serial||signal.aborted)return;hptUnavailable(sec)}
}
async function hptResearch(p,signal,epoch){
 const target=hptExactActionSelection(location.hash);
 const state=target?.state??String(p.state||"").trim().toUpperCase(),caseId=target?.caseId??String(p.case||"").trim();
 need((!state||baseline.manifest.jurisdictions.includes(state))&&(!caseId||/^\d{1,4}$/.test(caseId)),"Invalid HPT source lookup");
 const m=await hptManifest(signal);if(epoch!==serial)return;
 app.append(pagehead("Discover / historical enforcement","Hospital price transparency actions","Research source-native CMS hospital enforcement history by reported jurisdiction and optional exact investigation case ID."));
 const form=add(node("form","filterbar"),field("Reported jurisdiction","state",state,[["","Select a jurisdiction"],...baseline.manifest.jurisdictions.map(s=>[s,s])]),field("Exact investigation case ID (optional)","case",caseId),node("button",null,"Find enforcement actions"));
 form.addEventListener("submit",e=>{e.preventDefault();set("hpt-enforcement",Object.fromEntries(new FormData(form)))});
 app.append(panel("Historical enforcement source lookup",form,hptNotice(),facts([["National historical source rows",n(m.summary.stored_rows)],["Distinct investigation case IDs",n(m.summary.distinct_nonblank_case_ids)],["Reported jurisdiction groups",n(m.summary.jurisdiction_groups)],...Object.keys(hptActions).map(a=>[a+" rows",n(m.summary.action_categories[a])])]),link("Back to hospital QCOR research",route("hospital-regulatory",{state}),"button secondary"),link("Research historical CMP notices",route("cmp-notice"),"button secondary")));
 if(!state)return;
 const sec=panel(hptTitle,node("p","loading","Checking jurisdiction action rows…"));sec.id="hpt-enforcement-history";app.append(sec);
 try{
  const rows=await hptState(state,m,signal);if(epoch!==serial)return;
  if(target){
   const found=hptExactActionRow(rows,target);
   if(!found){sec.replaceChildren(node("h2",null,"Exact price-transparency action unavailable"),node("p","notice","No published CMS action matches this edition, jurisdiction, investigation and source row. No broader lookup was substituted."));sec.dataset.ready="invalid";return;}
   renderHptRows(sec,[found],m,state,null,0,{exactAction:target});
   void appendExactCmpReturn(sec,found,signal,epoch);
  }else{
   const scoped=caseId?rows.filter(r=>r[2]===caseId):rows;
   renderHptRows(sec,scoped,m,state,null,0,{...hptListFilters(p),list:{caseId}});
   if(caseId)void appendHptCaseCmpEvidence(sec,scoped,state,caseId,signal,epoch)
  }
 }catch(e){if(epoch!==serial||signal.aborted)return;hptUnavailable(sec)}
}


const cmpPin="a974759ad71c5e64ea3a448a63a6ea8eda6ad37b40d66acfcbb8e608704ca302",cmpSource="0e5c00ba6b5ef1834cd41b12a02db2bb98a7be5a61bc5e1dabe0b53bf9b200e6";
const cmpTitle="CMS historical civil monetary penalty notice index";
const cmpRefStates={pdf_path_qualified:"Official PDF path qualified; contents not retrieved",unresolved_non_pdf_suffix:"Document reference unresolved"};
// Exact internal pointers independently rebuilt from the two current admitted public editions.
const cmpActionPointers=Object.freeze({
 5753:["TX","25","2023-04-19"],
 5755:["IL","89","2023-07-24"],
 5758:["TX","334","2024-12-19"],
 5761:["AR","563","2023-07-20"],
 5762:["TX","697","2024-12-19"],
 5763:["FL","698","2023-08-23"],
 5764:["TX","1111","2023-07-20"],
 5766:["CA","1384","2023-09-27"],
 5767:["AL","1388","2025-02-27"],
 5768:["NC","1391","2023-08-23"],
 5769:["PR","1462","2023-08-22"],
 5771:["NY","1648","2023-08-22"],
 5772:["PA","1669","2025-02-27"],
 5773:["NJ","2553","2025-02-24"],
 5775:["AR","2621","2025-05-13"],
 5777:["LA","2692","2025-05-13"],
 5778:["LA","2757","2025-03-17"]
});
function cmpExactHptHref(ref){
 if(ref.actions.length!==1||!Number.isSafeInteger(ref.actions[0])||!Object.hasOwn(cmpActionPointers,ref.actions[0]))return "";
 const ordinal=ref.actions[0],[state,caseId,day]=cmpActionPointers[ordinal];
 if(ref.day!==day||!baseline.manifest.jurisdictions.includes(state))return "";
 return route("hpt-enforcement",{state,case:caseId,ordinal,edition:hptSource});
}
function cmpActionCell(ref){
 const href=cmpExactHptHref(ref);
 return href?link("Action row "+ref.actions[0],href):ref.actions.length?"Action row "+ref.actions[0]+" (link unavailable)":"No exact action candidate";
}
function cmpLimit(){return node("p","small","Historical notice-index observations and action-date references, not unique penalties. Exact name/date action candidates are not confirmed case or physical-site identities. No monetary amounts, PDF content, outstanding liability, appeal outcome or current compliance inferred.")}
async function cmpIndex(signal){
 const m=await exact("cms-cmp-notice-index/manifest.json",cmpPin,signal),s=m.summary,p=m.shards.notices;
 need(m.format_version===1&&m.source.source_id==="FS-169"&&m.source.source_key==="cms-hpt-cmp-notice-index"&&m.source.source_sha256===cmpSource&&m.source.hpt_manifest_sha256===hptPin&&m.source.hpt_source_sha256===hptSource&&m.source.native_qualification_run===46768711793&&m.source.publisher_page_modified==="11/24/2026 08:17 AM"&&JSON.stringify(m.source.fields)===JSON.stringify(["source_ordinal","reported_hospital_label","effective_date","under_review_marker","action_references"])&&JSON.stringify(m.source.reference_fields)===JSON.stringify(["action_date","reference_state","hpt_action_candidate_ordinals","indirect_directory_candidate"])&&exactObjectKeys(m.shards,["notices"])&&p.rows===28&&p.bytes===6667&&p.sha256==="0d156629d19eda52b62117a0a89cf813bb8e7dd976a4e2eaeb7387d9ef55fa4d","CMP edition mismatch");
 const sh=await exact("cms-cmp-notice-index/shards/notices.json",p.sha256,signal);
 need(exactObjectKeys(sh,["format_version","rows","source_sha256"])&&sh.format_version===1&&sh.source_sha256===cmpSource&&Array.isArray(sh.rows)&&sh.rows.length===28,"CMP shard mismatch");
 const refs=[],ids=new Set();let review=0,multi=0;
 for(const [i,row] of sh.rows.entries()){
  need(Array.isArray(row)&&row.length===5&&row[0]===i+1&&typeof row[1]==="string"&&row[1].length>0&&row[1].length<=300&&fiscalDate(row[2])&&[0,1].includes(row[3])&&row[3]===Number(/\bunder review\b/i.test(row[1]))&&Array.isArray(row[4])&&row[4].length>=1&&row[4].length<=2,"CMP notice row mismatch");
  review+=row[3];multi+=Number(row[4].length>1);
  for(const [j,ref] of row[4].entries()){
   need(Array.isArray(ref)&&ref.length===4&&fiscalDate(ref[0])&&ref[0]>=row[2]&&Object.hasOwn(cmpRefStates,ref[1])&&Array.isArray(ref[2])&&ref[2].length<=1&&ref[2].every(x=>Number.isSafeInteger(x)&&x>=1&&x<=13355&&!ids.has(x)),"CMP reference mismatch");
   const c=ref[3];need(c===null||(ref[2].length===1&&Array.isArray(c)&&c.length===3&&hospitalQcorCategories.includes(c[0])&&baseline.manifest.jurisdictions.includes(c[1])&&/^[A-Z0-9]{6}$/.test(c[2])),"CMP indirect directory candidate mismatch");
   ref[2].forEach(x=>ids.add(x));refs.push({ordinal:row[0],label:row[1],effective:row[2],review:row[3],reference:j+1,day:ref[0],state:ref[1],actions:ref[2],candidate:c})
  }
 }
 const unique=refs.filter(x=>x.candidate!==null);
 need(refs.length===29&&review===1&&multi===1&&ids.size===17&&refs.filter(x=>!x.actions.length).length===12&&refs.filter(x=>x.state==="pdf_path_qualified").length===27&&unique.length===1&&s.notice_index_rows===28&&s.action_date_mentions===29&&s.exact_hpt_action_candidate_mentions.single===17&&s.exact_hpt_action_candidate_mentions.none===12&&s.exact_hpt_action_candidate_mentions.multiple===0&&s.reference_states.unresolved_non_pdf_suffix===2&&s.indirect_directory_candidate_states.single_action_single_directory_candidate===1&&s.confirmed_property_links===0&&s.monetary_amounts_retained===0&&s.pdfs_retrieved===0,"CMP summary mismatch");
 // Recheck the sole indirect dossier association against its exact HPT source row.
 const c=unique[0],hm=await hptManifest(signal),all=await hptState(c.candidate[1],hm,signal),action=all.find(x=>x[0]===c.actions[0]);
 need(action&&action[9]==="CMP Notice"&&action[10]===c.day&&hptDisplayName(action[3]).toLocaleLowerCase("en-US")===hptDisplayName(c.label).toLocaleLowerCase("en-US")&&action[13].length===1&&hptCandidateKey(action[13][0])===hptCandidateKey(c.candidate),"CMP indirect action linkage mismatch");
 return {m,refs}
}
const cmpReferenceParams=["row","ref","edition"],cmpScopeParams=["q","year","doc","association"];
const cmpYears=["2022","2023","2024","2025","2026"];
const cmpAssociations=[["single","One action candidate"],["none","No action candidate"],["directory","Indirect directory candidate"]];
function cmpNoticeScope(values){
 const q=String(values.q??"").trim().slice(0,100),year=String(values.year??""),doc=String(values.doc??""),association=String(values.association??"");
 return {q,year:cmpYears.includes(year)?year:"",doc:Object.hasOwn(cmpRefStates,doc)?doc:"",association:cmpAssociations.some(([v])=>v===association)?association:""};
}
function cmpNoticeScopeFromQuery(query){
 return cmpNoticeScope(Object.fromEntries(cmpScopeParams.filter(k=>query.getAll(k).length===1).map(k=>[k,query.get(k)])));
}
function cmpReferencePath(x,scope={}){return route("cmp-notice",{row:x.ordinal,ref:x.reference,edition:cmpSource,...cmpNoticeScope(scope)})}
function cmpReferenceLink(x,scope){const a=link(String(x.reference),cmpReferencePath(x,scope));a.setAttribute("aria-label","Open exact reference "+x.ordinal+"."+x.reference);return a}
function cmpReferenceForExactAction(action,refs){
 const [ordinal,,caseId,label,,,jurisdiction,,,kind,day]=action;
 if(kind!=="CMP Notice"||!fiscalDate(day)||!Object.hasOwn(cmpActionPointers,ordinal))return null;
 const [state,pinnedCase,pinnedDay]=cmpActionPointers[ordinal];
 if(String(jurisdiction).trim().toUpperCase()!==state||caseId!==pinnedCase||day!==pinnedDay)return null;
 const hits=refs.filter(ref=>ref.actions.includes(ordinal));
 if(hits.length!==1)return null;
 const ref=hits[0];
 return ref.actions.length===1&&ref.day===day&&
   hptDisplayName(ref.label).toLocaleLowerCase("en-US")===hptDisplayName(label).toLocaleLowerCase("en-US")?ref:null;
}
function hospitalDossierCmpEvidence(actions,r,refs){
 const key=hptCandidateKey([r.source,r.state,r.ccn]);
 return actions.filter(action=>action[9]==="CMP Notice"&&action[13].length===1&&hptCandidateKey(action[13][0])===key)
  .map(action=>{
   const ref=cmpReferenceForExactAction(action,refs);
   return {action,ref:ref?.candidate&&hptCandidateKey(ref.candidate)===key?ref:null};
  });
}
async function appendHospitalDossierCmpEvidence(parent,actions,r,signal,epoch){
 const initial=hospitalDossierCmpEvidence(actions,r,[]);
 if(!initial.length)return;
 const title="Historical CMP notice references for this provider";
 const scope=node("p","small","The retained index and exact CMS action must both point to this one directory candidate. This is historical source evidence, not confirmed property identity, PDF content, a penalty balance or current compliance.");
 const sec=panel(title,node("p","loading","Checking exact retained notice references…"));sec.id="hospital-dossier-cmp-links";sec.dataset.ready="loading";sec.setAttribute("aria-live","polite");parent.append(sec);
 try{
  const {refs}=await cmpIndex(signal);
  if(signal.aborted||epoch!==serial)return;
  const checked=hospitalDossierCmpEvidence(actions,r,refs),linked=checked.filter(x=>x.ref);
  sec.replaceChildren(node("h3",null,title),scope);
  if(!linked.length){
   sec.append(node("p","notice","No verified exact notice reference for this directory candidate in the retained index. This is not evidence that no notice exists."));sec.dataset.ready="unlinked";return;
  }
  const rows=linked.map(({action,ref})=>{
   const id=ref.ordinal+"."+ref.reference,a=link("Notice "+id,cmpReferencePath(ref));a.setAttribute("aria-label","Open CMP notice reference "+id);
   return [a,link("Action row "+action[0],hptExactActionHref(action)),ref.day,cmpRefStates[ref.state]];
  });
  sec.append(facts([["Linked references",n(linked.length)],["Assigned CMP Notice actions without a verified exact reference",n(checked.length-linked.length)]]),
   namedTable("hospital-dossier-cmp-reference-table","Exact retained CMP notice references for this provider",["Exact retained reference","Exact historical action","Reported action date","Document reference"],rows),
   add(controls(),button("Export linked provider CMP references (CSV)",()=>csv("facilitysignal-provider-cmp-"+r.state+"-"+r.ccn+".csv",cmpReferenceCsv(linked.map(x=>x.ref))),"secondary")));
  sec.dataset.ready="true";
 }catch{
  if(signal.aborted||epoch!==serial)return;
  sec.replaceChildren(node("h3",null,title),scope,node("p","notice","The notice index could not be verified. The historical action rows remain available."));sec.dataset.ready="unavailable";
 }
}
function hptCaseCmpRows(actions,state,caseId,refs){
 return actions.filter(action=>action[9]==="CMP Notice"&&action[6].trim().toUpperCase()===state&&action[2]===caseId)
  .map(action=>({action,ref:cmpReferenceForExactAction(action,refs)}));
}
async function appendHptCaseCmpEvidence(parent,actions,state,caseId,signal,epoch){
 const title="Historical CMP notice references in this investigation";
 const scoped=hptCaseCmpRows(actions,state,caseId,[]);
 if(!scoped.length)return;
 const sec=panel(title,node("p","loading","Checking the retained CMS notice references…"));
 sec.id="hpt-case-cmp-evidence";sec.setAttribute("aria-live","polite");parent.append(sec);
 const scope=node("p","small","This section covers CMP Notice action rows in the selected investigation, independent of the action filters above. Same reported name and action date in separate retained editions do not prove a shared property, distinct penalty or current compliance.");
 try{
  const {refs}=await cmpIndex(signal);
  if(epoch!==serial||signal.aborted)return;
  const entries=hptCaseCmpRows(actions,state,caseId,refs),linked=entries.flatMap(x=>x.ref?[x.ref]:[]);
  const summary=facts([["Retained CMP Notice action rows",n(entries.length)],["Exact retained notice links",n(linked.length)],["Without a verified exact reference in this edition",n(entries.length-linked.length)]]);
  const shown=entries.map(({action,ref})=>{
   let entry="No verified exact reference";
   if(ref){
    const label=ref.ordinal+"."+ref.reference;
    entry=link("Notice "+label,cmpReferencePath(ref));
    entry.setAttribute("aria-label","Open CMP notice reference "+label)
   }
   return [entry,link("Action row "+action[0],hptExactActionHref(action)),
    action[10]||String(action[8]||"")+" (not normalized)",ref?cmpRefStates[ref.state]:"Not linked"];
  });
  const mapped=namedTable("hpt-case-cmp-link-table","CMP notice references for this case",["Exact retained notice reference","Exact CMS action","Reported action date","Document reference"],shown);
  sec.replaceChildren(node("h2",null,title),scope,summary);
  if(linked.length)sec.append(add(controls(),button("Export linked CMS notice references (CSV)",()=>csv("facilitysignal-hpt-case-"+state+"-"+caseId+"-linked-cmp.csv",cmpReferenceCsv(linked)),"secondary")));
  sec.append(mapped);sec.dataset.ready="true"
 }catch(e){
  if(epoch!==serial||signal.aborted)return;
  sec.replaceChildren(node("h2",null,title),scope,node("p","notice","The retained notice index could not be verified. This does not establish that the investigation has no notice."));
  sec.dataset.ready="unavailable"
 }
}
async function appendExactCmpReturn(sec,action,signal,epoch){
 if(action[9]!=="CMP Notice"||!Object.hasOwn(cmpActionPointers,action[0]))return;
 try{
  const {refs}=await cmpIndex(signal);
  if(epoch!==serial||signal.aborted)return;
  const ref=cmpReferenceForExactAction(action,refs);
  if(!ref)return;
  const related=panel("Related historical CMS notice reference",
   node("p","small","Exact reported name and action-date association across the retained editions; not a confirmed case or property identity."),
   link("Open CMP notice reference "+ref.ordinal+"."+ref.reference,cmpReferencePath(ref),"button secondary"));
  related.id="hpt-cmp-exact-reference";sec.append(related)
 }catch{ /* Keep the independently loaded action visible; no substitute notice. */ }
}
function cmpReferenceRequest(hash){
 const at=hash.indexOf("?");if(at<0)return undefined;
 const q=new URLSearchParams(hash.slice(at+1));
 if(!cmpReferenceParams.some(k=>q.has(k)))return undefined;
 const allowed=[...cmpReferenceParams,...cmpScopeParams];
 if([...q.keys()].some(k=>!allowed.includes(k)||q.getAll(k).length!==1)||cmpReferenceParams.some(k=>q.getAll(k).length!==1)||q.get("edition")!==cmpSource||
    !/^(?:[1-9]|1[0-9]|2[0-8])$/.test(q.get("row")||"")||!/^[12]$/.test(q.get("ref")||""))return null;
 const scope=cmpNoticeScopeFromQuery(q);
 if(cmpScopeParams.some(k=>q.has(k)&&scope[k]!==q.get(k)))return null;
 return {row:Number(q.get("row")),ref:Number(q.get("ref")),scope}
}
const cmpCsvHeader=["source_id","source_sha256","source_ordinal","reference_ordinal","reported_hospital_label","effective_date","under_review_marker","action_date","reference_state","hpt_action_candidate_ordinals","indirect_directory_candidate"];
function cmpReferenceCsv(refs){return [cmpCsvHeader,...refs.map(x=>["FS-169",cmpSource,x.ordinal,x.reference,x.label,x.effective,x.review,x.day,x.state,JSON.stringify(x.actions),JSON.stringify(x.candidate)])]}
function cmpExactUnavailable(sec){
 sec.replaceChildren(node("h2",null,"Exact CMP reference unavailable"),cmpLimit(),node("p","notice","No reference matches this exact source row, reference number and edition. No substitute is shown."),link("Browse all historical CMP references",route("cmp-notice"),"button secondary"));sec.dataset.ready="error"
}
function renderCmpExact(sec,ref,refs,m,scope){
 const result=add(node("section","panel"),node("h3",null,ref.label),facts([["Source row / reference",ref.ordinal+" / "+ref.reference],["Reported effective date",ref.effective],["Action date",ref.day],["Publisher review marker",ref.review?"Literal under-review marker":"No under-review marker"],["Document reference",cmpRefStates[ref.state]],["Historical action candidate row",ref.actions.length?ref.actions.join(", "):"No exact action candidate"],["Source edition",m.source.publisher_page_modified]]),button("Export this exact notice reference",()=>csv("facilitysignal-cmp-notice-"+ref.ordinal+"-"+ref.reference+".csv",cmpReferenceCsv([ref])),"secondary"));
 result.id="cmp-exact-reference";
 const actionHref=cmpExactHptHref(ref);
 if(actionHref)result.append(link("Open historical CMS action row "+ref.actions[0],actionHref,"button secondary"));
 const others=refs.filter(x=>x.ordinal===ref.ordinal&&x.reference!==ref.reference);
 if(others.length)result.append(add(controls(),...others.map(x=>link("Other reference: "+x.day,cmpReferencePath(x,scope),"button secondary"))));
 if(ref.candidate)result.append(link("Open indirect directory candidate",route("facility",{source:ref.candidate[0],state:ref.candidate[1],ccn:ref.candidate[2],return:cmpReferencePath(ref,scope)}),"button secondary"));
 const scoped=Object.values(scope).some(Boolean);
 sec.replaceChildren(node("h2",null,"Exact retained CMS CMP reference"),cmpLimit(),result,link(scoped?"Return to filtered historical CMP references":"Browse all historical CMP references",route("cmp-notice",scope),"button secondary"),provenance("CMS CMP historical notice index",m.source.source_url));sec.dataset.ready="true"
}
function renderCmp(sec,refs,m,r=null){
 const fromHash=new URLSearchParams(location.hash.split("?").slice(1).join("?")),initial=r?cmpNoticeScope({}):cmpNoticeScopeFromQuery(fromHash);
 const filters=add(node("form","filterbar"),field("Hospital label or source row","cmp_q",initial.q),field("Action year","cmp_year",initial.year,[["","All years"],...cmpYears.map(y=>[y,y])]),field("Reference state","cmp_state",initial.doc,[["","All reference states"],...Object.entries(cmpRefStates)]),field("Action association","cmp_link",initial.association,[["","All candidate states"],...cmpAssociations]),node("button",null,"Apply notice filters"));
 const read=()=>{const v=new FormData(filters);return cmpNoticeScope({q:v.get("cmp_q"),year:v.get("cmp_year"),doc:v.get("cmp_state"),association:v.get("cmp_link")})};
 const detail=node("div","panel");detail.id="cmp-notice-results";detail.setAttribute("aria-live","polite");
 function draw(){
  const scope=read(),q=scope.q.toLocaleLowerCase("en-US"),{year:y,doc:st,association:a}=scope;
  const list=route("cmp-notice",r?{}:scope);
  const matches=refs.filter(x=>(!q||String(x.ordinal)===q||x.label.toLocaleLowerCase("en-US").includes(q))&&(!y||x.day.startsWith(y+"-"))&&(!st||x.state===st)&&(!a||(a==="single"&&x.actions.length===1)||(a==="none"&&!x.actions.length)||(a==="directory"&&x.candidate)));
  const out=button("Export matching notice references",()=>csv("facilitysignal-cmp-notice-index.csv",cmpReferenceCsv(matches)),"secondary");out.disabled=!matches.length;
  const rows=matches.map(x=>[x.ordinal,cmpReferenceLink(x,r?{}:scope),x.label,x.effective,x.day,x.review?"Literal under-review marker":"No under-review marker",cmpRefStates[x.state],cmpActionCell(x),x.candidate?link(sourceLabel(x.candidate[0])+" · "+x.candidate[2],route("facility",{source:x.candidate[0],state:x.candidate[1],ccn:x.candidate[2],return:list})):"No unique directory candidate"]);
  detail.replaceChildren(node("p","notice",n(matches.length)+" matching action-date references; "+n(new Set(matches.map(x=>x.ordinal)).size)+" notice-index observations."),add(controls(),out),rows.length?table(["Source row","Reference","Reported hospital","Effective date","Action date","Publisher review marker","Document reference","Historical action candidate row","Indirect directory candidate"],rows):node("p","notice","No notice references match this scope; not evidence of compliance."))
 }
 filters.addEventListener("submit",e=>{
  e.preventDefault();
  if(!r){
   const href=route("cmp-notice",read());
   if(location.hash!==href)history.replaceState(history.state,"",href);
  }
  draw()
 });
 sec.replaceChildren(node("h2",null,cmpTitle),cmpLimit(),facts([["Source edition",m.source.publisher_page_modified],["Source capture",m.source.source_capture.slice(0,10)],["Notice-index observations in scope",n(new Set(refs.map(x=>x.ordinal)).size)],["Action-date references in scope",n(refs.length)],["Single exact historical action candidates",n(refs.filter(x=>x.actions.length===1).length)],["Unmatched references",n(refs.filter(x=>!x.actions.length).length)],["Indirect unique directory candidates",n(refs.filter(x=>x.candidate).length)]]));
 if(r)sec.append(node("p","small","Only the indirect unique historical directory candidate matching this exact provider is included."),link("Search all historical notice references",route("cmp-notice"),"button secondary"));
 sec.append(filters,detail,provenance("CMS CMP historical notice index",m.source.source_url));draw();sec.dataset.ready="true"
}
function cmpUnavailable(sec){sec.replaceChildren(node("h2",null,cmpTitle),node("p","notice","Verified historical notice index unavailable. No compliance status inferred."));sec.dataset.ready="error"}
async function appendCmp(r,signal,epoch){
 if(!hospitalQcorCategories.includes(r.source))return;
 const sec=panel(cmpTitle,node("p","loading","Checking the qualified historical notice index…"));sec.id="cmp-notice-history";app.append(sec);
 try{const {m,refs}=await cmpIndex(signal);if(epoch===serial)renderCmp(sec,refs.filter(x=>x.candidate&&hptCandidateKey(x.candidate)===key(r)),m,r)}catch(e){if(epoch===serial&&!signal.aborted)cmpUnavailable(sec)}
}
async function cmpResearch(p,signal,epoch){
 app.append(pagehead("Discover / historical enforcement","Historical CMP notice research","Research the separate CMS notice index, source action-date references and qualified historical action candidates."));
 app.append(panel("Related research",link("Back to hospital price transparency actions",route("hpt-enforcement"),"button secondary")));
 const sec=panel(cmpTitle,node("p","loading","Checking the qualified historical notice index…"));sec.id="cmp-notice-history";app.append(sec);
 const key=cmpReferenceRequest(location.hash);
 if(key===null){cmpExactUnavailable(sec);return}
 try{
  const {m,refs}=await cmpIndex(signal);if(epoch!==serial||signal.aborted)return;
  if(key){const ref=refs.find(x=>x.ordinal===key.row&&x.reference===key.ref);if(ref)renderCmpExact(sec,ref,refs,m,key.scope);else cmpExactUnavailable(sec)}
  else renderCmp(sec,refs,m)
 }catch(e){if(epoch===serial&&!signal.aborted)cmpUnavailable(sec)}
}

const extensionQcorPin="4f056c74aee5d710400dda02cff06c3350f48fa571c883431c9249439d09afe5";
const extensionQcorSources={"FS-023":["Critical access hospitals","ba7884671a35de85271db27693b1440f1086b75c1d57bc539e9a501975820400",56226,"hospital","2026-11-26T13:14:17.201417+00:00"],"FS-024":["Transplant programs","fd21478cc1952c97846dbb131c71d19385cbbff8d5f8ea2bafb3570674737a43",6634,null,"2026-11-26T13:14:17.397771+00:00"],"FS-025":["Ambulatory surgery centers","87be909585e91ce0c2bf97586944e79eb640fc338dab5b7d54b9bc8c93be9bbb",61443,null,"2026-11-26T13:10:57.848547+00:00"],"FS-026":["Rural health clinics","6bc5ea259da6149770068d823f8223704e05e6505032d7b0528aa98bc3a66fc1",16481,null,"2026-11-26T13:18:38.340221+00:00"],"FS-027":["Federally qualified health centers","058bd6dbe8dafcb775d1c7eda09fb225197627b4a1a821d3906a65959a63c4ea",875,null,"2026-11-26T13:18:52.869045+00:00"],"FS-028":["X-ray suppliers","1993d3954d0df88e8735343f117795fb1355a728b0f872feb37bcd28fe89d17e",751,null,"2026-11-26T13:10:55.946954+00:00"],"FS-029":["Psychiatric residential treatment facilities","a82e78cb58b6e94099190e353dfd7cf2405cf3f204d738eb3acdbc77e304ae9b",3458,null,"2026-11-26T13:14:57.447581+00:00"],"FS-030":["Comprehensive outpatient rehabilitation facilities","aa9157fb1c59901ab6a38c41aced4fe79a2093a6b238cb9715f7538904184239",1104,null,"2026-11-26T13:15:05.578844+00:00"],"FS-031":["Intermediate care facilities for individuals with intellectual disabilities","4522aff6cf8242a7315814d1629c58729c2a17971038b51a3e717780ca8e4dda",385312,null,"2026-11-26T13:31:38.243816+00:00"],"FS-032":["Home health agencies","a494dbdc6b25d3e96eceb3267494b950a3093ae6cc2d3fa37e700d37c1513ef9",95789,"home-health","2026-11-26T13:15:29.716436+00:00"]};
const extensionQcorFields=["source_ordinal","survey_event_id","survey_date","row_kind"];
const extensionQcorKinds={memo:"Memo (not a deficiency citation)",nonmemo_tag:"Non-memo tag row (tag text not retained)",no_tag_reported:"No tag reported"};
function extensionQcorKey(sid,ccn){
 return typeof ccn==="string"&&(sid==="FS-025"?/^\d{2}C\d{7}$/.test(ccn):sid==="FS-028"?/^\d{2}X\d{7}$/.test(ccn):/^(?:\d{2}[A-Z0-9]\d{3}|[A-D]\d{5}|E[1-3]\d{4})$/.test(ccn))
}
function extensionQcorBucket(sid,ccn){return sid+"-"+String([...ccn].reduce((a,c)=>a+c.charCodeAt(0),0)%32).padStart(2,"0")}
async function extensionQcorManifest(signal){
 const m=await exact("cms-qcor-extension/manifest.json",extensionQcorPin,signal);
 need(m.format_version===1&&exactObjectKeys(m.sources,Object.keys(extensionQcorSources))&&exactObjectKeys(m.directories,["hospital","home-health"]),"QCOR extension manifest mismatch");
 for(const [sid,p] of Object.entries(extensionQcorSources)){const x=m.sources[sid];need(x.name===p[0]&&x.source_sha256===p[1]&&x.expected.rows===p[2]&&x.directory_candidate_family===p[3]&&x.source_capture===p[4]&&x.publisher_release===null&&JSON.stringify(x.fields)===JSON.stringify(extensionQcorFields),"QCOR extension edition mismatch")}
 for(const s of ["hospital","home-health"]){const d=m.directories[s];need(d.release===sourcePins[s][1]&&d.records===sourcePins[s][2]&&d.sha256===sourcePins[s][3],"QCOR extension directory mismatch")}
 return m
}
// Browse only the six named reduced editions with complete source ordinal coverage.
const browseFamilies=["FS-024","FS-026","FS-027","FS-028","FS-029","FS-030"];
const surveyScope="These historical CMS QCOR rows do not identify the source state or confirm a link to a property. A memo is not a deficiency. Tag text, survey type, corrections and narratives are unavailable. No current compliance conclusion follows.";
function surveyRequest(q){
 const p=Object.fromEntries(q),{sid,browse,contains="",from="",to="",kind="",page="",ccn="",survey_id="",survey_day="",survey_pin=""}=p;
 const fields=["sid","browse","contains","from","to","kind","page"],group=["ccn","survey_id","survey_day","survey_pin"];
 const detail=group.some(k=>q.has(k));
 need(browse==="surveys"&&browseFamilies.includes(sid)&&[...q.keys()].every(k=>[...fields,...group].includes(k)&&q.getAll(k).length===1)&&
  /^[A-Za-z0-9-]{0,20}$/.test(contains)&&(!from||fiscalDate(from))&&(!to||fiscalDate(to))&&(!from||!to||from<=to)&&
  ["","memo","nonmemo_tag","mixed"].includes(kind)&&(!page||/^[1-9][0-9]{0,3}$/.test(page)),"Invalid survey filters");
 if(detail)need(extensionQcorKey(sid,ccn)&&/^[0-9A-Z-]{6,9}$/.test(survey_id)&&fiscalDate(survey_day)&&survey_pin===extensionQcorSources[sid][1],"Invalid survey identity or edition");
 const filters={sid,browse,contains,from,to,kind,page};
 return {filters,detail:detail?{ccn,survey_id,survey_day,survey_pin}:null};
}
function surveyGroups(sid,ccn,rows){
 const groups=new Map();
 for(const row of rows){
  const [ordinal,event,day,kind]=row,k=event+"|"+day;
  need(ordinal>=2&&ordinal<=extensionQcorSources[sid][2]+1&&/^[0-9A-Z-]{6,9}$/.test(event)&&fiscalDate(day)&&["memo","nonmemo_tag"].includes(kind),"Survey row outside scope");
  let g=groups.get(k);
  if(!g){g={sid,ccn,event,day,rows:[],memos:0};groups.set(k,g)}
  g.rows.push(row);if(kind==="memo")g.memos++;
 }
 return [...groups.values()];
}
function surveyFilter(g,f){
 const text=f.contains.toUpperCase();
 return (!text||g.ccn.includes(text)||g.event.includes(text))&&(!f.from||f.from<=g.day)&&(!f.to||g.day<=f.to)&&
  (!f.kind||(f.kind==="memo"?g.memos>0:f.kind==="nonmemo_tag"?g.rows.length>g.memos:g.memos>0&&g.rows.length>g.memos));
}
function surveyLink(g,f){
 return route("additional-regulatory",{...f,sid:g.sid,browse:"surveys",ccn:g.ccn,survey_id:g.event,survey_day:g.day,survey_pin:extensionQcorSources[g.sid][1]});
}
async function surveyPopulation(sid,signal){
 need(browseFamilies.includes(sid),"Unsupported survey family");
 const manifest=await extensionQcorManifest(signal),source=manifest.sources[sid],buckets=Object.keys(manifest.shards).filter(k=>k.startsWith(sid+"-"));
 const groups=[],keys=new Set(),ordinals=new Set();
 let next=0,memos=0;
 async function worker(){
  while(next<buckets.length){
   const bucket=buckets[next++];signal.throwIfAborted();
   const records=await checkedExtensionRecords(sid,bucket,manifest,signal);
   for(const [ccn,record] of Object.entries(records)){
    need(!keys.has(ccn)&&!record.directory_candidates.length,"Unverified survey association");
    keys.add(ccn);
    for(const g of surveyGroups(sid,ccn,record.rows)){
     for(const row of g.rows){need(!ordinals.has(row[0]),"Repeated survey ordinal");ordinals.add(row[0])}
     groups.push(g);memos+=g.memos;
    }
   }
  }
 }
 await Promise.all([worker(),worker(),worker()]);signal.throwIfAborted();
 need(ordinals.size===source.expected.rows&&keys.size===source.expected.ccns&&groups.length===source.expected.events&&
  memos===source.expected.kinds.memo&&ordinals.size-memos===source.expected.kinds.nonmemo_tag,"Incomplete survey evidence");
 return groups.sort((a,b)=>b.day.localeCompare(a.day)||a.ccn.localeCompare(b.ccn)||a.event.localeCompare(b.event));
}
function surveyExport(groups){
 return [["source_id","source_sha256","source_capture","source_ccn","source_state",...extensionQcorFields,"exact_group_url","use_limit"],
  ...groups.flatMap(g=>{
   const spec=extensionQcorSources[g.sid],url="https://jeremyhennessy.github.io/FacilitySignal/product/"+surveyLink(g,{});
   return g.rows.map(row=>[g.sid,spec[1],spec[4],g.ccn,"",...row,url,surveyScope]);
  })];
}
async function browseAdditional(q,signal,epoch){
 let req;
 try{req=surveyRequest(q)}catch(e){
  app.append(pagehead("Inspections & risk","Survey link unavailable","The filters or exact source reference could not be verified. No other record was selected."),link("Back to survey sources",route("additional-regulatory")));return
 }
 const {filters:f,detail}=req,sid=f.sid,source=extensionQcorSources[sid],back=route("additional-regulatory",f);
 const note=node("p","small","CMS QCOR · "+sid+" · Captured "+source[4].slice(0,10)+". Publisher release date unknown. "+surveyScope);
 if(detail){
  const {ccn,survey_id:event,survey_day:day}=detail;
  app.append(link("Back to survey results",back),pagehead("Inspections & risk / "+source[0],"Historical survey group",ccn+" · "+event+" · "+day),note);
  try{
   const {record}=await loadExtensionQcor(sid,ccn,signal);if(epoch!==serial||signal.aborted)return;
   const g=surveyGroups(sid,ccn,record?.rows||[]).find(g=>g.event===event&&g.day===day);
   if(!g){app.append(node("p","notice","No exact group matched this identifier, event, date and edition."));return}
   app.append(panel("Rows in this group",facts([["Source rows",n(g.rows.length)],["Memo rows",n(g.memos)],["Non-memo tag rows",n(g.rows.length-g.memos)]]),
    add(controls(),button("Export this survey group (CSV)",()=>csv("facilitysignal-"+sid+"-"+ccn+"-"+event+"-"+day+".csv",surveyExport([g]))),
     link("All rows for this identifier",route("additional-regulatory",{sid,ccn}),"button secondary")),
    namedTable("survey-row-list","All rows in the survey group",["Source row","Event ID","Survey date","Retained record kind"],g.rows.map(r=>[String(r[0]),r[1],r[2],extensionQcorKinds[r[3]]]))));
  }catch(e){if(epoch===serial&&!signal.aborted)app.append(node("p","notice","This survey group could not be verified. No substitute shown."))}
  return;
 }
 const family=field("Survey family","sid",sid,browseFamilies.map(k=>[k,extensionQcorSources[k][0]]));
 const from=field("Surveyed from","from",f.from),to=field("Surveyed through","to",f.to),query=field("Identifier or event contains","contains",f.contains);
 for(const l of [from,to])l.querySelector("input").type="date";
 query.querySelector("input").maxLength=20;
 const form=add(node("form","search-form"),add(node("div","filterbar"),family,query,node("button",null,"Find surveys")),
  add(node("div","advanced-grid"),from,to,field("Group contains","kind",f.kind,[["","All groups"],["memo","At least one memo"],["nonmemo_tag","At least one non-memo tag"],["mixed","Both kinds"]])));
 form.addEventListener("submit",e=>{e.preventDefault();set("additional-regulatory",{browse:"surveys",...Object.fromEntries(new FormData(form))})});
 app.append(link("Back to additional survey sources",route("additional-regulatory",{sid})),pagehead("Inspections & risk","Browse historical surveys",source[0]),
  panel("Find survey groups",form,node("p","small","Use the full event ID to distinguish suffixes. Groups retain every row for the same source identifier, event ID and survey date, including repeated entries."),note));
 const loading=node("p","loading","Verifying this survey family…");app.append(loading);
 try{
  const all=await surveyPopulation(sid,signal);if(epoch!==serial||signal.aborted)return;
  const groups=all.filter(g=>surveyFilter(g,f)),total=groups.reduce((s,g)=>s+g.rows.length,0),pages=Math.max(1,Math.ceil(groups.length/25)),page=Math.min(Number(f.page||1),pages);
  const sec=panel(n(groups.length)+(groups.length===1?" survey group":" survey groups"),facts([["Distinct source identifiers",n(new Set(groups.map(g=>g.ccn)).size)],["Original rows",n(total)]]));
  if(groups.length){
   sec.append(button("Export all matching survey rows (CSV)",()=>csv("facilitysignal-"+sid+"-historical-surveys.csv",surveyExport(groups))),
    namedTable("survey-groups","Matching survey groups",["Source identifier","Open event ID","Survey date","Memo rows","Non-memo tag rows"],groups.slice((page-1)*25,page*25).map(g=>[g.ccn,link(g.event,surveyLink(g,f)),g.day,n(g.memos),n(g.rows.length-g.memos)])));
   const pager=add(node("div","pager"),node("span","page-count","Page "+page+" of "+pages));
   if(page>1)pager.append(link("Previous surveys",route("additional-regulatory",{...f,page:page-1})));
   if(page<pages)pager.append(link("Next surveys",route("additional-regulatory",{...f,page:page+1})));
   sec.append(pager);
  }else sec.append(node("p","notice","No survey groups match these filters. This does not establish compliance."));
  loading.replaceWith(sec);
 }catch(e){if(epoch===serial&&!signal.aborted)loading.replaceWith(node("p","notice","The complete survey family could not be verified. No partial results or exports are available."))}
}

async function checkedExtensionRecords(sid,bucket,m,signal){
 const pin=m.shards[bucket],source=m.sources[sid],family=source.directory_candidate_family;
 need(pin&&Number.isSafeInteger(pin.bytes)&&pin.bytes>0&&pin.bytes<=16*1024*1024,"QCOR extension shard size invalid");
 const pack=await exact("cms-qcor-extension/shards/"+bucket+".json",pin.sha256,signal);
 need(pack.format_version===1&&pack.bucket===bucket&&pack.source_id===sid&&pack.source_sha256===source.source_sha256&&Object.keys(pack.records).length===pin.provider_keys,"QCOR extension shard mismatch");
 let total=0;for(const [id,v] of Object.entries(pack.records)){
  need(extensionQcorKey(sid,id)&&extensionQcorBucket(sid,id)===bucket&&exactObjectKeys(v,["directory_candidates","rows"])&&Array.isArray(v.directory_candidates)&&v.directory_candidates.every(x=>Array.isArray(x)&&x.length===2&&family&&x[0]===family&&/^[A-Z]{2}$/.test(x[1]))&&Array.isArray(v.rows)&&v.rows.every(row=>Array.isArray(row)&&row.length===4&&Number.isSafeInteger(row[0])&&typeof row[1]==="string"&&/^\d{4}-\d{2}-\d{2}$/.test(row[2])&&Object.hasOwn(extensionQcorKinds,row[3])),"QCOR extension row mismatch");total+=v.rows.length;
 }
 need(total===pin.rows,"QCOR extension row total mismatch");
 return pack.records;
}
async function loadExtensionQcor(sid,ccn,signal){
 need(Object.hasOwn(extensionQcorSources,sid)&&extensionQcorKey(sid,ccn),"Invalid QCOR source identifier");
 const m=await extensionQcorManifest(signal),bucket=extensionQcorBucket(sid,ccn),pin=m.shards[bucket],source=m.sources[sid],family=source.directory_candidate_family;
 if(!pin)return {record:null,source};
 need(Number.isSafeInteger(pin.bytes)&&pin.bytes>0&&pin.bytes<=16*1024*1024,"QCOR extension shard size invalid");
 const records=await checkedExtensionRecords(sid,bucket,m,signal);
 const record=Object.hasOwn(records,ccn)?records[ccn]:null;
 if(record&&family){
  const dir=await directory(family,signal),candidates=dir.filter(x=>x.ccn===ccn).map(x=>family+":"+x.state).sort();
  need(JSON.stringify(candidates)===JSON.stringify(record.directory_candidates.map(x=>x.join(":")).sort()),"QCOR extension association changed");
 }
 return {record,source}
}
// A source-only bookmark for the already-admitted, reduced FS-025 edition.
const extensionAscParams=["sid","ccn","asc_event","asc_date","asc_pin"];
function extensionAscEventKey(sid,ccn,event,date,pin){
 if(sid!=="FS-025"||!extensionQcorKey(sid,ccn)||pin!==extensionQcorSources[sid][1]||
    typeof event!=="string"||!/^[A-Z0-9][A-Z0-9-]{0,23}$/.test(event)||
    typeof date!=="string"||!/^\d{4}-\d{2}-\d{2}$/.test(date))return null;
 const t=new Date(date+"T00:00:00Z");
 if(!Number.isFinite(+t)||t.toISOString().slice(0,10)!==date)return null;
 return {sid,ccn,asc_event:event,asc_date:date,asc_pin:pin}
}
function extensionAscEventRequest(hash){
 const i=hash.indexOf("?");if(i<0)return undefined;
 const q=new URLSearchParams(hash.slice(i+1));
 if(!["asc_event","asc_date","asc_pin"].some(k=>q.has(k)))return undefined;
 if(q.size!==extensionAscParams.length||extensionAscParams.some(k=>q.getAll(k).length!==1))return null;
 return extensionAscEventKey(...extensionAscParams.map(k=>q.get(k)))
}
function extensionAscEventRows(record,ref){
 return (record?.rows||[]).filter(row=>row[1]===ref.asc_event&&row[2]===ref.asc_date)
}
function extensionAscEventUnavailable(sec,ccn){
 const back=route("additional-regulatory",{sid:"FS-025",ccn:extensionQcorKey("FS-025",ccn)?ccn:""});
 sec.replaceChildren(node("h2",null,"Exact ASC survey event unavailable"),node("p","notice","No verified event for this complete reported identifier, date and source edition. Broader records were not substituted."),link("Return to ASC source lookup",back,"button secondary"));
 sec.dataset.ready="invalid"
}
function extensionAscEventView(sec,ref,record,source){
 const rows=extensionAscEventRows(record,ref);
 if(!rows.length){extensionAscEventUnavailable(sec,ref.ccn);return}
 const columns=["source_id","source_sha256","source_capture","source_ccn","source_state","directory_association",...extensionQcorFields],
       scope="No applicable directory family; source-native only",
       back=route("additional-regulatory",{sid:ref.sid,ccn:ref.ccn});
 const save=button("Export this exact ASC survey event",()=>csv(
  "facilitysignal-asc-survey-"+ref.ccn+"-"+ref.asc_event+"-"+ref.asc_date+".csv",
  [columns,...rows.map(row=>[ref.sid,source.source_sha256,source.source_capture,ref.ccn,"",scope,...row])]
 ),"secondary");
 sec.replaceChildren(node("h2",null,"Exact ASC survey event"),
  node("p","small","Historical CMS QCOR source observations at the reported event and date. Memo rows are not citations; the source does not identify a current violation, physical site, correction or directory match."),
  facts([["Reported source identifier",ref.ccn],["Reported survey event ID",ref.asc_event],["Reported survey date",ref.asc_date],
   ["Retained observations",n(rows.length)],["Memo rows",n(rows.filter(row=>row[3]==="memo").length)],
   ["Non-memo tag rows",n(rows.filter(row=>row[3]==="nonmemo_tag").length)],["Source state","Not reported"],
   ["Association",scope],["Publisher release","Not reported"],["Archive capture (UTC)",source.source_capture],
   ["Source family",ref.sid+" · "+source.name],["Source SHA-256",source.source_sha256]]),
  add(controls(),link("Return to ASC source records",back,"button secondary"),save),
  namedTable("asc-survey-event-rows","Exact ASC survey event observations",["Source row","Survey event ID","Survey date","Retained row kind"],
   rows.map(row=>[String(row[0]),row[1],row[2],extensionQcorKinds[row[3]]])),
  node("p","small","Individual tag codes, descriptions, survey types and narratives are not retained in this edition."));
 sec.dataset.ready="true"
}
const icfReducedSid="FS-031",icfReducedKeys=["sid","ccn","event","date","edition"];
function icfReducedGroupRef(q){
 if(!["event","date","edition","observation"].some(key=>q.has(key)))return undefined;
 const keys=q.has("observation")?[...icfReducedKeys,"observation"]:icfReducedKeys;
 if(q.size!==keys.length||keys.some(key=>q.getAll(key).length!==1))return null;
 const k=Object.fromEntries(q);
 if(k.sid!==icfReducedSid||!extensionQcorKey(k.sid,k.ccn)||!fiscalDate(k.date)
    ||!k.event||k.event.length>100||k.event.trim()!==k.event||/[\x00-\x1f\x7f]/.test(k.event)
    ||k.edition!==extensionQcorSources[icfReducedSid][1]
    ||(q.has("observation")&&(!/^[1-9][0-9]{0,5}$/.test(k.observation)||+k.observation<2||+k.observation>385313)))return null;
 return k;
}
function icfReducedRowRef(ccn,row){
 return icfReducedGroupRef(new URLSearchParams({sid:icfReducedSid,ccn,event:row[1],date:row[2],edition:extensionQcorSources[icfReducedSid][1]}))
}
function icfReducedGroupRows(rows,ref){
 return rows.filter(row=>row[1]===ref.event&&row[2]===ref.date&&(!ref.observation||row[0]===Number(ref.observation)))
}
const icfPublicRoute="https://jeremyhennessy.github.io/FacilitySignal/product/";
function icfReducedExportRows(source,ref,rows,withLinks=false){
 const fields=["source_id","source_sha256","source_capture","source_ccn","source_state","directory_association",...extensionQcorFields];
 if(!withLinks)return [fields,...rows.map(row=>[ref.sid,ref.edition,source.source_capture,ref.ccn,"","No applicable directory family; source-native only",...row])];
 const group={sid:ref.sid,ccn:ref.ccn,event:ref.event,date:ref.date,edition:ref.edition},seen=new Set();
 need(!ref.observation&&rows.length>0&&source.source_sha256===ref.edition&&
  icfReducedGroupRef(new URLSearchParams(group)),"Unverified ICF-IID group for linked export");
 const groupURL=icfPublicRoute+route("additional-regulatory",group);
 const links=rows.map(row=>{
  const observation=String(row[0]);
  need(row[1]===group.event&&row[2]===group.date&&!seen.has(observation)&&
   icfReducedGroupRef(new URLSearchParams({...group,observation})),"Unverified ICF-IID observation for linked export");
  seen.add(observation);
  return [groupURL,icfPublicRoute+route("additional-regulatory",{...group,observation})];
 });
 const legacy=icfReducedExportRows(source,ref,rows);
 return [[...legacy[0],"exact_group_url","exact_observation_url"],...legacy.slice(1).map((row,i)=>[...row,...links[i]])];
}
function icfReducedGroup(sec,source,record,ref){
 const back=link("Back to retained ICF-IID source records",route("additional-regulatory",{sid:ref.sid,ccn:ref.ccn}),"button secondary");
 const single=Boolean(ref.observation),group={sid:ref.sid,ccn:ref.ccn,event:ref.event,date:ref.date,edition:ref.edition};
 const context=single?link("Back to this exact survey group",route("additional-regulatory",group),"button secondary"):null;
 const head=node("h2",null,single?"Exact historical ICF-IID observation":"Exact historical ICF-IID survey group");
 const note=node("p","small","Reduced CMS QCOR archive captured "+source.source_capture.slice(0,10)+". Publisher edition and source state not reported. No individual tag codes, survey type, correction evidence, narratives, confirmed facility/property, or current compliance are inferred.");
 const rows=icfReducedGroupRows(record?.rows||[],ref);
 if(!rows.length||(single&&rows.length!==1)){const nav=add(controls(),back);if(context)nav.prepend(context);sec.replaceChildren(head,note,node("p","notice",single?"No exact observation matches this source identifier, event, date, row and edition. No other record was substituted.":"No exact group matches this source identifier, event, date and edition. No other record was substituted."),nav);sec.dataset.ready="true";return}
 const out=button(single?"Export this exact ICF-IID observation":"Export this exact ICF-IID survey group",()=>csv("facilitysignal-FS-031-"+ref.ccn+"-"+ref.date+"-row-"+rows[0][0]+(single?"-observation.csv":"-survey.csv"),icfReducedExportRows(source,ref,rows)),"secondary");
 const results=table(["Source row","Survey event ID","Survey date","Retained row kind"],rows.map(row=>{const number=String(row[0]);if(single)return [number,row[1],row[2],extensionQcorKinds[row[3]]];const a=link(number,route("additional-regulatory",{...group,observation:number}));a.setAttribute("aria-label","Open ICF-IID source observation "+number);return [a,row[1],row[2],extensionQcorKinds[row[3]]]}));
 results.querySelector("table").setAttribute("aria-label","Retained survey rows");
 for(const header of results.querySelectorAll("thead th"))header.scope="col";
 const nav=add(controls(),back,out);if(context)nav.prepend(context);
 if(!single)nav.append(button("Export ICF-IID group with source links",()=>csv("facilitysignal-FS-031-"+ref.ccn+"-"+ref.date+"-row-"+rows[0][0]+"-linked-survey.csv",icfReducedExportRows(source,ref,rows,true)),"secondary"));
 sec.replaceChildren(head,note,facts([["Source identifier",ref.ccn],["Reported event ID",ref.event],["Reported survey date",ref.date],[single?"Source row":"Original source rows",single?ref.observation:n(rows.length)],["Memo rows (not deficiency citations)",n(rows.filter(row=>row[3]==="memo").length)]]),nav,add(node("div","icf-exact-rows"),results));
 sec.dataset.ready="true"
}
function renderExtensionQcor(sec,sid,ccn,record,source,r=null){
 const heading=node("h2",null,r?"Additional CMS QCOR historical source candidates":"Additional CMS QCOR source records");
 const note=node("p","small",source.name+" · "+sid+" · archive capture "+source.source_capture.slice(0,10)+". Publisher release date and source state are not reported. Individual tag codes, descriptions, survey types, corrections and narratives were not retained. Non-memo tag rows are not verified current violations; no current compliance or property conclusion.");
 if(!record){sec.replaceChildren(heading,note,node("p","notice","No matching source-native observations in this retained edition; not evidence of compliance."));sec.dataset.ready="true";return}
 const candidates=record.directory_candidates,association=!source.directory_candidate_family?"No applicable directory family; source-native only":!candidates.length?"No CCN-only directory candidate; source-native only":candidates.length===1?"One same-family CCN-only candidate; original source state unavailable":"Multiple same-family CCN-only candidates; unresolved";
 if(r&&(candidates.length!==1||candidates[0][0]!==r.source||candidates[0][1]!==r.state)){
  sec.replaceChildren(heading,note,node("p","notice","Unresolved directory association. Records remain separate in source-native research."),link("Inspect separate additional QCOR source",route("additional-regulatory",{sid,ccn}),"button secondary"));sec.dataset.ready="true";return
 }
 const raw=record.rows,events=new Set(raw.map(row=>row[1]+":"+row[2])).size;
 const kind=field("Retained record kind","ext_kind","all",[["all","All source rows"],...Object.entries(extensionQcorKinds)]),search=field("Search event ID or survey date","ext_q","");
 const form=add(node("form","filterbar"),kind,search,node("button",null,"Apply QCOR filters"));
 const detail=node("div","panel");detail.id="extension-qcor-results";detail.setAttribute("aria-live","polite");let k="all",q="",page=1;
 function draw(){
  const matches=raw.filter(row=>(k==="all"||row[3]===k)&&(!q||row.some(v=>String(v).toLocaleLowerCase("en-US").includes(q))));
  const pages=Math.max(1,Math.ceil(matches.length/25));page=Math.min(Math.max(1,page),pages);
  const out=button("Export matching additional QCOR records",()=>csv("facilitysignal-"+sid+"-"+ccn+".csv",[["source_id","source_sha256","source_capture","source_ccn","source_state","directory_association",...extensionQcorFields],...matches.map(row=>[sid,source.source_sha256,source.source_capture,ccn,"",association,...row])]),"secondary");out.disabled=!matches.length;
  const pager=add(node("div","pager"),node("span","page-count","Page "+page+" of "+pages));if(page>1)pager.append(button("Previous",()=>{page--;draw()},"secondary"));if(page<pages)pager.append(button("Next",()=>{page++;draw()},"secondary"));
  detail.replaceChildren(node("p","notice",n(matches.length)+" matching additional QCOR source rows of "+n(raw.length)+"."),add(controls(),out),matches.length?table(["Source row","Survey event ID","Survey date","Retained row kind"],matches.slice((page-1)*25,page*25).map(row=>{const ref=!r&&browseFamilies.includes(sid)?{sid,browse:"surveys",ccn,survey_id:row[1],survey_day:row[2],survey_pin:source.source_sha256}:!r&&sid===icfReducedSid?icfReducedRowRef(ccn,row):extensionAscEventKey(sid,ccn,row[1],row[2],source.source_sha256);const ev=ref?link(row[1],route("additional-regulatory",ref)):row[1];if(ref&&sid===icfReducedSid)ev.setAttribute("aria-label","Open reported ICF-IID event "+row[1]+" for "+row[2]);return [String(row[0]),ev,row[2],extensionQcorKinds[row[3]]]})):node("p","notice","No records match the current filter."),pager)
 }
 form.addEventListener("submit",e=>{e.preventDefault();const v=new FormData(form);k=v.get("ext_kind");q=String(v.get("ext_q")||"").trim().slice(0,100).toLocaleLowerCase("en-US");page=1;draw()});
 sec.replaceChildren(heading,note,facts([["Source identifier",ccn],["Source state","Not reported"],["Association",association],["Survey-event groups",n(events)],["Non-memo tag rows",n(raw.filter(v=>v[3]==="nonmemo_tag").length)],["Memo rows",n(raw.filter(v=>v[3]==="memo").length)]]),form,detail);
 if(!r&&candidates.length)sec.append(add(controls(),...candidates.map(x=>link("Open "+sourceLabel(x[0])+" "+x[1]+" directory candidate",route("facility",{source:x[0],state:x[1],ccn,return:route("additional-regulatory",{sid,ccn})}),"button secondary"))));
 draw();sec.dataset.ready="true"
}
async function appendExtensionQcor(r,signal,epoch){
 const sid=r.source==="hospital"?"FS-023":r.source==="home-health"?"FS-032":null;if(!sid)return;
 const sec=panel("Additional CMS QCOR historical source candidates",node("p","loading","Checking the retained QCOR source…"));sec.id="extension-qcor-history";app.append(sec);
 try{const {record,source}=await loadExtensionQcor(sid,r.ccn,signal);if(epoch===serial)renderExtensionQcor(sec,sid,r.ccn,record,source,r)}catch(e){if(epoch!==serial||signal.aborted)return;sec.replaceChildren(node("h2",null,"Additional CMS QCOR historical source candidates"),node("p","notice","Verified additional QCOR records unavailable. No compliance status inferred."));sec.dataset.ready="error"}
}
async function additionalRegulatoryResearch(p,signal,epoch){
 const surveyQuery=new URLSearchParams(location.hash.slice(location.hash.indexOf("?")+1));
 if(["browse","survey_id","survey_day","survey_pin"].some(k=>surveyQuery.has(k)))return browseAdditional(surveyQuery,signal,epoch);
 const ref=extensionAscEventRequest(location.hash);
 if(ref!==undefined){
  app.append(pagehead("Discover / additional regulatory evidence","ASC survey-event evidence","Exact source-native grouping from one retained CMS QCOR edition."));
  const sec=panel("Exact ASC survey event",node("p","loading","Checking the retained source…"));sec.id="asc-survey-event";app.append(sec);
  if(!ref){extensionAscEventUnavailable(sec,p.ccn);return}
  try{const {record,source}=await loadExtensionQcor(ref.sid,ref.ccn,signal);if(epoch===serial&&!signal.aborted)extensionAscEventView(sec,ref,record,source)}
  catch(e){if(epoch!==serial||signal.aborted)return;
   sec.replaceChildren(node("h2",null,"Exact ASC survey event unavailable"),node("p","notice","The retained source could not be verified. No broader records were substituted."),link("Return to ASC source records",route("additional-regulatory",{sid:ref.sid,ccn:ref.ccn}),"button secondary"));
   sec.dataset.ready="error"}
  return
 }
 const query=new URLSearchParams(location.hash.slice(1).split("?").slice(1).join("?")), icfRef=icfReducedGroupRef(query);
 if(icfRef===null){
  app.append(pagehead("Discover / additional regulatory evidence","Unsupported historical survey link","No survey was selected."),panel("Exact reduced ICF-IID link required",node("p","notice","The source identifier, event, date and retained edition must match exactly. No substitute record was opened."),link("Back to additional regulatory research",route("additional-regulatory",{sid:icfReducedSid}),"button secondary")));
  return
 }
 const sid=p.sid||"FS-023",ccn=String(p.ccn||"").trim().toUpperCase();need(Object.hasOwn(extensionQcorSources,sid)&&(!ccn||extensionQcorKey(sid,ccn)),"Invalid additional QCOR source key");
 const m=await extensionQcorManifest(signal);if(epoch!==serial)return;
 app.append(pagehead("Discover / additional regulatory evidence","Additional QCOR regulatory research","Ten retained source families. Exact source-specific identifier lookup; no inferred source state, tag details or facility identity."));
 const form=add(node("form","filterbar"),field("QCOR source family","sid",sid,Object.entries(extensionQcorSources).map(([id,v])=>[id,v[0]])),field("Exact source CCN / identifier","ccn",ccn),node("button",null,"Find additional QCOR records"));form.addEventListener("submit",e=>{e.preventDefault();set("additional-regulatory",Object.fromEntries(new FormData(form)))});
 app.append(panel("Source-native lookup",form,add(controls(),link("Back to hospital QCOR research",route("hospital-regulatory")),link("CMS certification registry research",route("certification-registry"),"button secondary"))));
 app.append(add(controls(),link("Browse six survey families by date",route("additional-regulatory",{browse:"surveys",sid:browseFamilies.includes(sid)?sid:"FS-026"}),"button secondary")));
 if(sid==="FS-023")app.append(panel("Enriched CAH edition",node("p","small","This reduced edition is preserved for historical comparison. Its observations overlap the enriched CAH edition."),link("Research structured CAH surveys",route("cah-regulatory",{ccn}),"button secondary")));
 if(!ccn){app.append(panel("Retained source coverage",table(["Source family","Retained source rows","Distinct source CCNs","Survey-event groups"],Object.entries(m.sources).map(([id,x])=>[x.name,n(x.expected.rows),n(x.expected.ccns),n(x.expected.events)])),node("p","small","Source categories and survey-event groups can overlap; never sum them as unique properties or violations.")));return}
 const sec=panel("Additional CMS QCOR source records",node("p","loading","Checking retained source…"));sec.id="extension-qcor-history";app.append(sec);
 try{const {record,source}=await loadExtensionQcor(sid,ccn,signal);if(epoch===serial){if(icfRef)icfReducedGroup(sec,source,record,icfRef);else renderExtensionQcor(sec,sid,ccn,record,source)}}catch(e){if(epoch!==serial||signal.aborted)return;sec.replaceChildren(node("h2",null,"Additional CMS QCOR source records"),node("p","notice","Verified additional QCOR records unavailable. No compliance status inferred."));sec.dataset.ready="error"}
}



const cahPin="ee1bbc91c01ead95af58838a1d6c4733fdbd0aff5e91e5662441618cd8a3dd38",cahSource="3155a2152874f5b89767de4834b6e500dcaeed78020a6350b6078c824089c386";
const cahTitle="Historical CMS CAH 2567 structured survey evidence",cahFields=["source_ordinal","reported_ccn","survey_event","survey_date","reported_state","state_status","survey_type","survey_type_status","deficiency_tag","tag_type","tag_type_status","row_kind","directory_association","candidate_directory_state"];
const cahKinds={memo:"Memo (not a citation)",nonmemo_tag:"Non-memo deficiency tag"},cahTypes={standard:"Standard",complaint:"Complaint",unqualified_literal:"Withheld unqualified type"},cahAssociations={one_exact_ccn_state_candidate:"Exact historical CCN/state candidate",no_ccn_candidate:"No directory CCN candidate"};
function cahLimit(){return node("p","small","The enriched CAH edition matches all 56,226 prior reduced observations by source ordinal. Do not add the two editions as distinct findings or surveys. Memo rows are not citations. Survey dates are not correction dates. Historical directory candidates do not establish confirmed provider or property identity or current compliance. Unknown survey types are withheld; correction fields, descriptions and narratives were not retained.")}
function cahCounts(rows){const events=new Set(),tagged=new Set(),providers=new Set(),candidates=new Set(),kinds={},types={},associations={},states={};for(const x of rows){const e=JSON.stringify([x[1],x[2],x[3]]);events.add(e);providers.add(x[1]);if(x[11]==="nonmemo_tag")tagged.add(e);if(x[12]==="one_exact_ccn_state_candidate")candidates.add(x[1]+":"+x[4]);for(const [map,k] of [[kinds,x[11]],[types,x[6]??x[7]],[associations,x[12]],[states,x[4]]])map[k]=(map[k]||0)+1}return {observations:rows.length,providers:providers.size,events:events.size,tagged:tagged.size,candidates:candidates.size,kinds,types,associations,states}}
const cahEqual=(a,b)=>exactObjectKeys(a,Object.keys(b))&&Object.keys(b).every(k=>a[k]===b[k]);
async function cahManifest(signal){
 const m=await exact("cms-qcor-cah/manifest.json",cahPin,signal),s=m.summary,h=s.historical_reduced_comparison;
 need(m.format_version===1&&m.source.source_id==="FS-023"&&m.source.source_key==="cms-qcor-cah-structured-fields"&&m.source.source_sha256===cahSource&&m.source.prior_reduced_manifest_sha256===extensionQcorPin&&m.source.prior_reduced_source_sha256===extensionQcorSources["FS-023"][1]&&m.source.directory_sha256===sourcePins.hospital[3]&&m.source.archive_run===46861324934&&m.source.publisher_edition_date===null&&JSON.stringify(m.source.fields)===JSON.stringify(cahFields),"CAH source edition mismatch");
 need(s.stored_rows===56226&&s.distinct_provider_keys===1407&&s.distinct_reported_ccn_state_contexts===1407&&s.source_scoped_event_keys===10718&&s.event_keys_with_nonmemo_tags===7831&&s.event_keys_without_nonmemo_tags===2887&&cahEqual(s.row_kinds,{memo:10667,nonmemo_tag:45559})&&cahEqual(s.recognized_survey_types,{standard:46144,complaint:7733})&&cahEqual(s.survey_type_status,{recognized_literal:53877,unqualified_literal:2349})&&cahEqual(s.association_states,{one_exact_ccn_state_candidate:54021,no_ccn_candidate:2205})&&s.distinct_exact_directory_candidates===1326&&s.confirmed_provider_links===0&&s.confirmed_property_links===0&&s.names_addresses_narratives_retained===0&&s.correction_fields_present===false,"CAH source population mismatch");
 need(h.exact_reduced_tuple_multiset_overlap===56226&&h.same_ordinal_reduced_tuple_matches===56226&&h.prior_observations===56226&&h.new_observations===56226&&h.prior_only_tuple_occurrences===0&&h.new_only_tuple_occurrences===0&&h.same_reduced_ordinal_population===true&&h.same_raw_workbook===false,"CAH overlap mismatch");
 need(Object.keys(m.shards).length===45&&exactObjectKeys(m.shards,Object.keys(s.reported_state_counts))&&Object.entries(m.shards).every(([st,p])=>baseline.manifest.jurisdictions.includes(st)&&exactObjectKeys(p,["bytes","rows","sha256"])&&Number.isSafeInteger(p.bytes)&&p.bytes>0&&p.bytes<=2*1024*1024&&p.rows===s.reported_state_counts[st]&&Number.isSafeInteger(p.rows)&&p.rows>0)&&Object.values(m.shards).reduce((a,p)=>a+p.rows,0)===56226,"CAH shard inventory mismatch");
 return m
}
async function cahLoadRows(m,states,signal){
 const dir=await directory("hospital",signal),by=new Map();for(const r of dir){if(!by.has(r.ccn))by.set(r.ccn,new Set());by.get(r.ccn).add(r.state)}
 const rows=[],ordinals=new Set();
 for(let i=0;i<states.length;i+=5){
  const group=await Promise.all(states.slice(i,i+5).map(async st=>{const p=m.shards[st];need(p,"CAH state absent from pinned edition");const sh=await exact("cms-qcor-cah/shards/"+st+".json",p.sha256,signal);need(exactObjectKeys(sh,["format_version","source_sha256","state","rows"])&&sh.format_version===1&&sh.source_sha256===cahSource&&sh.state===st&&Array.isArray(sh.rows)&&sh.rows.length===p.rows,"CAH shard mismatch");return [st,sh.rows]}));
  for(const [st,rr] of group){let previous=1;for(const x of rr){
   need(Array.isArray(x)&&x.length===14&&Number.isSafeInteger(x[0])&&x[0]>previous&&x[0]<=56227&&!ordinals.has(x[0])&&extensionQcorKey("FS-023",x[1])&&typeof x[2]==="string"&&x[2].length<=32&&/^[A-Z0-9]+(?:-[A-Z0-9]+)*$/.test(x[2])&&fiscalDate(x[3])&&x[3]>=m.summary.survey_date_min&&x[3]<=m.summary.survey_date_max&&x[4]===st&&x[5]==="qualified_postal_code","CAH row identity mismatch");
   need((x[7]==="recognized_literal"&&["standard","complaint"].includes(x[6])||x[7]==="unqualified_literal"&&x[6]===null)&&(x[8]===null||typeof x[8]==="string"&&/^[A-Z][0-9]{4}$/.test(x[8]))&&["standard","condition","memo"].includes(x[9])&&x[10]==="recognized_literal"&&Object.hasOwn(cahKinds,x[11])&&x[11]===(x[9]==="memo"||typeof x[8]==="string"&&/^[A-Z]0000$/.test(x[8])?"memo":"nonmemo_tag")&&(x[11]==="memo"||x[8]!==null),"CAH structured field mismatch");
   const d=by.get(x[1]);need(d?d.has(st)&&x[12]==="one_exact_ccn_state_candidate"&&x[13]===st:x[12]==="no_ccn_candidate"&&x[13]===null,"CAH historical directory association mismatch");
   previous=x[0];ordinals.add(x[0]);rows.push(x);
  }}
 }
 if(states.length===45){const s=m.summary,a=cahCounts(rows);need(a.observations===s.stored_rows&&a.providers===s.distinct_provider_keys&&a.events===s.source_scoped_event_keys&&a.tagged===s.event_keys_with_nonmemo_tags&&a.candidates===s.distinct_exact_directory_candidates&&cahEqual(a.kinds,s.row_kinds)&&cahEqual(a.types,{...s.recognized_survey_types,unqualified_literal:s.survey_type_status.unqualified_literal})&&cahEqual(a.associations,s.association_states)&&cahEqual(a.states,s.reported_state_counts),"CAH national reconciliation")}
 return rows
}
function cahForm(m,p={},dossier=false){
 const from=field("Survey date from","from",p.from||""),to=field("Survey date through","to",p.to||"");from.querySelector("input").type="date";to.querySelector("input").type="date";
 return add(node("form","filterbar"),...(!dossier?[field("Reported jurisdiction","state",p.state||"",[["","All jurisdictions"],...Object.keys(m.shards).map(st=>[st,st])])]:[]),field("Exact CCN, event ID, tag or source row","q",p.q||p.ccn||""),field("Survey type","type",p.type||"all",[["all","All survey types"],...Object.entries(cahTypes)]),field("Retained row kind","kind",p.kind||"all",[["all","All observations"],...Object.entries(cahKinds)]),field("Directory association","association",p.association||"all",[["all","All associations"],...Object.entries(cahAssociations)]),from,to,node("button",null,"Apply CAH filters"))
}
const cahSurveyKeys=["state","ccn","event","date","edition"];
function cahSurveyRef(params){
 if(!["event","date","edition"].some(k=>params.has(k)))return undefined;
 if(params.size!==cahSurveyKeys.length||cahSurveyKeys.some(k=>params.getAll(k).length!==1))return null;
 const p=Object.fromEntries(params);
 return /^[A-Z]{2}$/.test(p.state)&&/^[A-Z0-9]{6}$/.test(p.ccn)&&/^[A-Z0-9]{6}$/.test(p.event)&&fiscalDate(p.date)&&p.date>="2010-01-04"&&p.date<="2026-09-10"&&p.edition===cahSource?p:null
}
function cahSurveyRowRef(x){
 if(x[5]!=="qualified_postal_code")return null;
 return cahSurveyRef(new URLSearchParams({state:x[4],ccn:x[1],event:x[2],date:x[3],edition:cahSource}))
}
function cahSurveyMatches(x,p){const q=cahSurveyRowRef(x);return !!q&&cahSurveyKeys.every(k=>q[k]===p[k])}
function cahResults(detail,m,rows,p,dossier=false,exactSurvey=false){
 const q=String(p.q||p.ccn||"").trim().toUpperCase(),type=p.type||"all",kind=p.kind||"all",association=p.association||"all",lo=p.from||"",hi=p.to||"";
 if((lo&&!fiscalDate(lo))||(hi&&!fiscalDate(hi))||(lo&&hi&&lo>hi)){detail.replaceChildren(node("p","notice","Enter a valid survey date range."));return}
 need((type==="all"||Object.hasOwn(cahTypes,type))&&(kind==="all"||Object.hasOwn(cahKinds,kind))&&(association==="all"||Object.hasOwn(cahAssociations,association)),"Invalid CAH filter");
 const matches=rows.filter(x=>(!q||[String(x[0]),x[1],x[2],x[8]].includes(q))&&(type==="all"||(x[6]??x[7])===type)&&(kind==="all"||x[11]===kind)&&(association==="all"||x[12]===association)&&(!lo||x[3]>=lo)&&(!hi||x[3]<=hi)).sort((a,b)=>b[3].localeCompare(a[3])||a[0]-b[0]);
 const a=cahCounts(matches),max=Math.max(1,Math.ceil(matches.length/25));let page=1;
 const out=button("Export matching CAH observations",()=>csv("facilitysignal-cah-surveys.csv",[["source_id","source_sha256","source_capture","prior_reduced_source_sha256",...cahFields],...matches.map(x=>["FS-023",cahSource,m.source.source_capture,m.source.prior_reduced_source_sha256,...x])]),"secondary");out.disabled=!matches.length;
 function draw(){
  const pager=add(node("div","pager"),node("span","page-count","Page "+page+" of "+max));if(page>1)pager.append(button("Previous",()=>{page--;draw()},"secondary"));if(page<max)pager.append(button("Next",()=>{page++;draw()},"secondary"));
  const records=matches.slice((page-1)*25,page*25).map(x=>{
   const key=exactSurvey?null:cahSurveyRowRef(x),event=key?link(x[2],route("cah-regulatory",key)):x[2];
   if(key)event.setAttribute("aria-label","Open reported CAH survey "+key.event+" dated "+key.date);
   return [x[0],!dossier&&x[12]==="one_exact_ccn_state_candidate"?link(x[1],route("facility",{source:"hospital",state:x[4],ccn:x[1],return:location.hash})):x[1],x[4],event,x[3],cahTypes[x[6]??x[7]],x[8],x[9],cahKinds[x[11]],cahAssociations[x[12]]]
  });
  detail.replaceChildren(node("p","notice",n(a.observations)+" matching historical CAH observations."),facts([["Source CCNs",n(a.providers)],["Source-scoped survey event keys",n(a.events)],["Event keys with non-memo tags in filtered rows",n(a.tagged)],["Memo rows",n(a.kinds.memo||0)],["Non-memo tag rows",n(a.kinds.nonmemo_tag||0)],["Historical candidate keys",n(a.candidates)]]),add(controls(),out),records.length?table(["Source row","Reported CCN","Reported state","Survey event ID","Survey date","Survey type","Deficiency tag","Tag type","Row kind","Directory association"],records):node("p","notice","No retained CAH observations match this scope; not evidence of compliance."),pager)
 }
 draw()
}
function cahUnavailable(sec){sec.replaceChildren(node("h2",null,cahTitle),node("p","notice","Verified structured CAH evidence unavailable. No compliance, correction or provider identity inferred."));sec.dataset.ready="error"}

function cahEarlierGroupRows(stateRows,anchor){
 const owned=stateRows.filter(x=>x[4]===anchor.state&&x[1]===anchor.ccn);
 const tagged=x=>x[11]==="nonmemo_tag"&&/^[A-Z][0-9]{4}$/.test(x[8]||"")&&["standard","condition"].includes(x[9]);
 const pair=x=>x[8]+":"+x[9];
 const choices=new Map(owned.filter(x=>tagged(x)&&cahSurveyMatches(x,anchor)).map(x=>[pair(x),{tag:x[8],kind:x[9],groups:[]}]));
 const buckets=new Map();
 for(const row of owned){
  if(!tagged(row)||row[3]>=anchor.date)continue;
  const choice=choices.get(pair(row)),ref=cahSurveyRowRef(row);
  if(!choice||!ref)continue;
  const key=pair(row)+":"+ref.date+":"+ref.event;
  if(!buckets.has(key)){const group={ref,rows:[]};buckets.set(key,group);choice.groups.push(group)}
  buckets.get(key).rows.push(row);
 }
 for(const choice of choices.values())choice.groups.sort((a,b)=>b.ref.date.localeCompare(a.ref.date)||a.ref.event.localeCompare(b.ref.event));
 return [...choices.values()].sort((a,b)=>a.tag.localeCompare(b.tag)||a.kind.localeCompare(b.kind));
}
function cahEarlierCitationPanel(m,anchor,stateRows){
 const choices=cahEarlierGroupRows(stateRows,anchor),sec=panel("Earlier CAH observations with this reported tag",
  node("p","small","Only earlier dates in this retained CAH edition, matching the same reported CCN, jurisdiction, tag and tag type. Each link opens the cited survey key. A matching tag does not establish a repeat violation, correction status or current compliance."));
 sec.id="cah-earlier-tag-history";
 if(!choices.length){sec.append(node("p","notice","No eligible non-memo tag is reported in this survey group."));return sec}
 // Keep the analyst's selection on this Back/Forward entry without changing source URLs.
 const scope=JSON.stringify(cahSurveyKeys.map(k=>anchor[k]));
 const cached=history.state?.facilitySignalCahEarlierTag;
 const remembered=cached?.scope===scope?choices.findIndex(x=>x.tag===cached.tag&&x.kind===cached.kind):-1;
 const initial=remembered>=0?remembered:Math.max(0,choices.findIndex(x=>x.groups.length));
 const form=field("Tag and tag type in this survey group","earlier_tag",String(initial),choices.map((x,i)=>[String(i),x.tag+" · "+x.kind]));
 const select=form.querySelector("select"),view=node("div");
 view.style.minWidth="0"; // Let the table scroll inside this grid child, not across the page.
 view.setAttribute("aria-live","polite");sec.append(form,view);
 const draw=()=>{
  const choice=choices[Number(select.value)];
  if(!choice?.groups.length){view.replaceChildren(node("p","notice","No earlier observation for the selected tag and type is retained. This is not an all-clear."));return}
  const rows=choice.groups.flatMap(g=>g.rows),dates=new Set(choice.groups.map(g=>g.ref.date));
  const spreadsheet=button("Export earlier matching CAH rows",()=>csv("facilitysignal-cah-earlier-tags-"+anchor.state+"-"+anchor.ccn+"-"+anchor.event+"-"+anchor.date+"-"+choice.tag+"-"+choice.kind+".csv",[
   ["source_id","source_sha256","source_capture","anchor_event","anchor_reported_date",...cahFields],
   ...rows.map(x=>[m.source.source_id,m.source.source_sha256,m.source.source_capture,anchor.event,anchor.date,...x])
  ]),"secondary");
  view.replaceChildren(facts([["Earlier reported dates",n(dates.size)],["Earlier reported survey keys",n(choice.groups.length)],["Matching source rows",n(rows.length)]]),spreadsheet,
   table(["Earlier reported date","Reported survey key","Matching source rows"],choice.groups.map(g=>[g.ref.date,link(g.ref.event,route("cah-regulatory",g.ref)),n(g.rows.length)])));
 };
 select.addEventListener("change",()=>{
  const choice=choices[Number(select.value)];
  if(choice){
   const prior=history.state;
   const preserved=prior&&typeof prior==="object"&&!Array.isArray(prior)?prior:{};
   try{history.replaceState({...preserved,facilitySignalCahEarlierTag:{scope,tag:choice.tag,kind:choice.kind}},"")}
   catch(_){/* Keep the active control usable if history storage is unavailable. */}
  }
  draw();
 });draw();return sec
}

async function cahResearch(p,signal,epoch){
 app.append(pagehead("Discover / historical regulatory evidence","Critical access hospital survey research","Search enriched CMS survey and deficiency observations, with exact historical directory-candidate navigation."),panel("Related research",link("Prior reduced CAH edition",route("additional-regulatory",{sid:"FS-023",ccn:p.ccn||""}),"button secondary"),link("Hospital QCOR research",route("hospital-regulatory"),"button secondary")));
 const sec=panel(cahTitle,node("p","loading","Checking qualified historical CAH records…"));sec.id="cah-history";app.append(sec);
 try{
 const params=new URLSearchParams(location.hash.split("?").slice(1).join("?")),key=cahSurveyRef(params);
 const invalid=()=>{sec.replaceChildren(node("h2",null,cahTitle),node("p","notice","This link does not identify a retained CAH survey group. No broader results or compliance status are inferred."),link("Search all CAH observations",route("cah-regulatory"),"button secondary"));sec.dataset.ready="invalid"};
 if(key===null){invalid();return}
 const m=await cahManifest(signal);if(epoch!==serial||signal.aborted)return;
 if(key){
  if(!Object.hasOwn(m.shards,key.state)){invalid();return}
  const stateRows=await cahLoadRows(m,[key.state],signal),rows=stateRows.filter(x=>cahSurveyMatches(x,key));
  if(epoch!==serial||signal.aborted)return;
  if(!rows.length){invalid();return}
  const detail=node("div","panel");detail.id="cah-results";detail.setAttribute("aria-live","polite");
  const supported=rows.every(x=>x[12]==="one_exact_ccn_state_candidate"&&x[13]===key.state);
  const distinct=Array.from(new Set(rows.map(x=>cahTypes[x[6]??x[7]]))).join(", ");
  sec.replaceChildren(node("h2",null,"Exact reported CAH survey"),cahLimit(),node("p","small","Rows share the published survey key in this edition. A group is not a count of inspections or proof of current compliance."),facts([["Survey event ID",key.event],["Reported survey date",key.date],["Reported CCN",key.ccn],["Reported jurisdiction",key.state],["Reported survey type",distinct],["Source capture",m.source.source_capture.slice(0,10)]]),add(controls(),supported?link("Open linked hospital dossier",route("facility",{source:"hospital",state:key.state,ccn:key.ccn,return:route("cah-regulatory",key)}),"button secondary"):node("p","small","No historical hospital directory candidate is established for this group."),link("Search all CAH observations",route("cah-regulatory",{state:key.state,ccn:key.ccn}),"button secondary")),detail,provenance("CMS CAH 2567 structured workbook",m.source.source_url));
  cahResults(detail,m,rows,{},false,true);sec.append(cahEarlierCitationPanel(m,key,stateRows));sec.dataset.ready="true";return
 }
 need(!p.state||Object.hasOwn(m.shards,p.state),"Invalid CAH jurisdiction");
 const f=cahForm(m,p),detail=node("div","panel");detail.id="cah-results";detail.setAttribute("aria-live","polite");f.addEventListener("submit",e=>{e.preventDefault();set("cah-regulatory",{...Object.fromEntries(new FormData(f)),run:1})});
 sec.replaceChildren(node("h2",null,cahTitle),cahLimit(),facts([["Retained source observations",n(m.summary.stored_rows)],["Reported jurisdictions",n(Object.keys(m.shards).length)],["Source capture",m.source.source_capture.slice(0,10)],["Publisher edition date","Not reported"]]),f,detail,provenance("CMS CAH 2567 structured workbook",m.source.source_url));
 if(p.run==="1"||p.state||p.ccn||p.q){detail.append(node("p","loading","Checking selected source shards…"));const rows=await cahLoadRows(m,p.state?[p.state]:Object.keys(m.shards),signal);if(epoch!==serial)return;cahResults(detail,m,rows,p)}
 else detail.append(node("p","notice","Choose a jurisdiction or enter an exact identifier, then apply filters. Leaving the jurisdiction blank searches all 45 reported states."));
 sec.dataset.ready="true"
 }catch(e){if(epoch===serial&&!signal.aborted)cahUnavailable(sec)}
}
async function appendCah(r,signal,epoch){
 if(r.source!=="hospital")return;
 const sec=panel(cahTitle,node("p","loading","Checking historical CAH candidate association…"));sec.id="cah-history";app.append(sec);
 try{const m=await cahManifest(signal),rows=Object.hasOwn(m.shards,r.state)?await cahLoadRows(m,[r.state],signal):[];const matched=rows.filter(x=>x[1]===r.ccn&&x[4]===r.state&&x[12]==="one_exact_ccn_state_candidate"&&x[13]===r.state);if(epoch!==serial)return;
 const f=cahForm(m,{},true),detail=node("div","panel");detail.id="cah-results";detail.setAttribute("aria-live","polite");
 f.addEventListener("submit",e=>{e.preventDefault();cahResults(detail,m,matched,Object.fromEntries(new FormData(f)),true)});
 sec.replaceChildren(node("h2",null,cahTitle),cahLimit(),node("p","small","Only exact same-CCN and reported-state historical hospital directory candidates are shown in this dossier."),facts([["Source capture",m.source.source_capture.slice(0,10)],["Retained observations for this candidate",n(matched.length)]]),add(controls(),link("Search CAH observations",route("cah-regulatory",{state:r.state,ccn:r.ccn}),"button secondary"),link("Prior reduced CAH edition",route("additional-regulatory",{sid:"FS-023",ccn:r.ccn}),"button secondary")),f,detail,provenance("CMS CAH 2567 structured workbook",m.source.source_url));const recent=matched.slice().sort((a,b)=>b[3].localeCompare(a[3])||a[0]-b[0]).map(cahSurveyRowRef).find(Boolean);if(recent)sec.insertBefore(link("Open a recent CAH survey group",route("cah-regulatory",recent),"button secondary"),f);cahResults(detail,m,matched,{},true);sec.dataset.ready="true"
 }catch(e){if(epoch===serial&&!signal.aborted)cahUnavailable(sec)}
}

const certificationPin="08f95d8bd09de10ec3ddadae458892e91ffa4c5952e40ad68f0aa780c851cb6d";
const certificationSources={qies:["QIES","8c83318826efc7de996811c22b67f5422ad639581e94830817645d5c0585bf7c",13598],iqies:["iQIES","50b3fd74d88e08d2eaaf60e11a9230175acae0045b9fe9f803b91be8b8359dd2",100334],clia:["CLIA laboratory registry","b7b7dce68abec2ad69b6c3378ff14e0b1c4e12f5dda433d12db2cf8eb4c5b1bf",686058]};
const certificationScopes={"hospital":["qies","1"],"rehabilitation":["qies","1"],"long-term-hospital":["qies","1"],"nursing":["iqies","20"],"dialysis":["iqies","7"],"home-health":["iqies","3"],"hospice":["iqies","12"]};
const certificationFields=["source_ordinal","reported_state","provider_type_code","subtype_code","certification_date_text","termination_date_text","registry_status_code","iqies_termination_code","iqies_termination_value_state","iqies_federal_status_id","iqies_survey_compliance_value_state","iqies_termination_date","iqies_termination_date_state"];
const certificationLabels=["Source row","Reported state","Provider type code","Subtype code","Certification date (raw text)","Termination / expiration date (raw text)","Reported registry status","iQIES termination code","iQIES termination value state","iQIES federal status ID","iQIES survey compliance value state","iQIES parsed termination date","iQIES termination date state"];
const certificationPairFields=["directory_source","directory_state","association_state","address_text_agrees","city_text_agrees","zip5_agrees"];
const certificationKey=k=>typeof k==="string"&&/^[A-Z0-9]{6,12}$/.test(k)&&/\d/.test(k);
const certificationBucket=(r,k)=>r+"-"+String([...k].reduce((n,c)=>n+c.charCodeAt(0),0)%128).padStart(3,"0");
async function certificationManifest(signal){
 const m=await exact("cms-certification/manifest.json",certificationPin,signal);
 need(m.format_version===1&&exactObjectKeys(m.sources,Object.keys(certificationSources))&&exactObjectKeys(m.directories,Object.keys(certificationScopes))&&JSON.stringify(m.pair_fields)===JSON.stringify(certificationPairFields),"CMS certification manifest mismatch");
 for(const [r,p] of Object.entries(certificationSources)){const s=m.sources[r];need(s.source_sha256===p[1]&&s.source_rows===p[2]&&s.period==="2026-07-01/2026-09-30"&&JSON.stringify(s.fields)===JSON.stringify(certificationFields),"CMS certification source edition mismatch")}
 for(const d of Object.keys(certificationScopes)){const p=m.directories[d];need(p.release===sourcePins[d][1]&&p.records===sourcePins[d][2]&&p.sha256===sourcePins[d][3],"CMS certification directory mismatch")}
 return m
}
async function loadCertification(registry,key,signal){
 need(Object.hasOwn(certificationSources,registry)&&certificationKey(key),"Invalid exact registry key");
 const m=await certificationManifest(signal),bucket=certificationBucket(registry,key),pin=m.shards[bucket],source=m.sources[registry];
 if(!pin)return {item:null,source};
 need(Number.isSafeInteger(pin.bytes)&&pin.bytes>0&&pin.bytes<=16*1024*1024,"CMS certification shard size invalid");
 const pack=await exact("cms-certification/shards/"+bucket+".json",pin.sha256,signal);
 need(pack.format_version===1&&pack.registry===registry&&pack.bucket===bucket&&pack.source_sha256===source.source_sha256&&Object.keys(pack.records).length===pin.records,"CMS certification shard mismatch");
 const item=Object.hasOwn(pack.records,key)?pack.records[key]:null;if(!item)return {item,source};
 const row=item.record,pairs=item.directory_candidates;
 need(exactObjectKeys(item,["record","directory_candidates"])&&Array.isArray(row)&&row.length===certificationFields.length&&Number.isSafeInteger(row[0])&&row[0]>0&&row[0]<=source.source_rows&&row.slice(1).every(x=>x===null||typeof x==="string")&&(row[1]===null||/^[A-Z]{2}$/.test(row[1]))&&Array.isArray(pairs),"CMS certification record shape");
 if(registry==="iqies")need(["recognized","blank","unknown"].includes(row[8])&&(row[7]!==null)===(row[8]==="recognized")&&["reported_yes","reported_no","blank","unknown"].includes(row[10])&&["reported","blank","unknown","not_available","ambiguous"].includes(row[12])&&(row[11]!==null)===(row[12]==="reported"),"CMS certification derived state mismatch");
 else need(row.slice(7).every(x=>x===null),"Unexpected iQIES-derived fields");
 for(const p of pairs)need(Array.isArray(p)&&p.length===6&&Object.hasOwn(certificationScopes,p[0])&&certificationScopes[p[0]][0]===registry&&p[1]===row[1]&&p[2]==="same_state"&&row[2]!==null&&/^\d+$/.test(row[2])&&String(Number(row[2]))===certificationScopes[p[0]][1]&&p.slice(3).every(v=>v===null||v===0||v===1),"CMS certification candidate mismatch");
 need(new Set(pairs.map(p=>p[0])).size===pairs.length,"Duplicate CMS certification candidate");
 return {item,source}
}
function renderCertification(sec,registry,key,item,source,r=null){
 const heading=node("h2",null,"Historical CMS certification & registry evidence");
 const note=node("p","small",source.name+" · "+source.period+". Historical reported source values only. Raw date text is not an interpreted date. Missing or suppressed values remain unavailable; iQIES ambiguous dates are not guessed. This is not proof of current certification, compliance, operation or physical-property identity.");
 const native=link("Inspect separate registry source",route("certification-registry",{registry,key}),"button secondary");
 if(!item){sec.replaceChildren(heading,note,node("p","notice","No matching source-native registry observation in this edition; not evidence of non-certification."),r?native:null);sec.dataset.ready="true";return}
 const pairs=item.directory_candidates,eligible=r&&pairs.length===1&&pairs[0][0]===r.source&&pairs[0][1]===r.state;
 if(r&&!eligible){sec.replaceChildren(heading,note,node("p","notice","Unresolved directory association. Registry observations remain separate in source-native research."),native);sec.dataset.ready="true";return}
 const a=registry==="clia"?"CLIA source identifier only; not joined to the facility directory":pairs.length===1?"One exact same-state and provider-type directory candidate; not a confirmed property":pairs.length?"Multiple exact directory candidates; unresolved":"No exact directory candidate; source-native record only";
 const values=item.record;
 const fieldRows=certificationLabels.map((l,i)=>[l,values[i]===null?"Not available in qualified projection":String(values[i])]);
 const pairText=v=>v===null?"Not available":v===1?"Agrees":"Does not agree";
 const detail=node("div","panel");detail.id="certification-results";
 const exportButton=button("Export exact registry record",()=>csv("facilitysignal-"+registry+"-"+key+".csv",[["registry","source_identifier","source_period","source_sha256",...certificationFields],[registry,key,source.period,source.source_sha256,...values]]),"secondary");
 detail.append(facts([["Source identifier",key],["Registry",certificationSources[registry][0]],["Association",a]]),exportButton,table(["Retained field","Reported value"],fieldRows),node("p","small","Provider type and status are source codes or text. A CLIA identifier is not assumed to be a CCN. No source names or addresses were projected."));
 if(pairs.length)detail.append(table(["Directory category","State","Association","Address text","City text","ZIP5"],pairs.map(p=>[sourceLabel(p[0]),p[1],"Same state and provider type",...p.slice(3).map(pairText)])),button("Export candidate associations",()=>csv("facilitysignal-"+registry+"-"+key+"-associations.csv",[["registry","source_identifier",...certificationPairFields],...pairs.map(p=>[registry,key,...p])]),"secondary"));
 sec.replaceChildren(heading,note,detail);
 if(!r&&pairs.length)sec.append(add(controls(),...pairs.map(p=>link("Open "+sourceLabel(p[0])+" "+p[1]+" directory candidate",route("facility",{source:p[0],state:p[1],ccn:key,return:route("certification-registry",{registry,key})}),"button secondary"))));
 sec.dataset.ready="true"
}
async function appendCertification(r,signal,epoch){
 const registry=certificationScopes[r.source]?.[0];if(!registry)return;
 const sec=panel("Historical CMS certification & registry evidence",node("p","loading","Checking retained registry source…"));sec.id="certification-history";app.append(sec);
 try{const {item,source}=await loadCertification(registry,r.ccn,signal);if(epoch===serial)renderCertification(sec,registry,r.ccn,item,source,r)}catch(e){if(epoch!==serial||signal.aborted)return;sec.replaceChildren(node("h2",null,"Historical CMS certification & registry evidence"),node("p","notice","Verified registry observations unavailable. No certification or compliance status inferred."));sec.dataset.ready="error"}
}
const surveyRegistryScopes=Object.freeze({
 "hha-regulatory":{source:"home-health",type:"3",stateIndex:28,ordinalIndex:29,association:"iqies_hha_registry_candidate",ref:hhaSurveyRef,manifest:hhaSurveyManifest,shard:hhaSurveyShard,matches:hhaSurveyRefMatches},
 "hospice-regulatory":{source:"hospice",type:"12",stateIndex:29,ordinalIndex:30,association:"iqies_hospice_registry_candidate",ref:hospiceSurveyRef,manifest:hospiceSurveyManifest,shard:hospiceSurveyShard,matches:hospiceSurveyRefMatches}
});
function exactSurveyRegistryOrdinal(scope,source,rows){
 if(source.certification_manifest_sha256!==certificationPin||source.certification_period!=="2026-07-01/2026-09-30"||!rows.length)return null;
 const ordinal=rows[0][scope.ordinalIndex];
 return Number.isSafeInteger(ordinal)&&ordinal>0&&rows.every(x=>x[scope.stateIndex]===scope.association&&x[scope.ordinalIndex]===ordinal)?ordinal:null
}
function verifiedSurveyRegistryItem(scope,ref,ordinal,item){
 const r=item?.record,ds=item?.directory_candidates;
 return !!r&&!!ds&&r[0]===ordinal&&r[1]===ref.state&&String(Number(r[2]))===scope.type&&ds.length===1&&ds[0][0]===scope.source&&ds[0][1]===ref.state&&ds[0][2]==="same_state"
}
function surveyRegistryOrigin(value,registry,key,item){
 if(registry!=="iqies"||!item||typeof value!=="string"||value.length>512)return null;
 const cut=value.indexOf("?");if(cut<0||value[0]!=="#")return null;
 const view=value.slice(1,cut),scope=Object.hasOwn(surveyRegistryScopes,view)?surveyRegistryScopes[view]:null;
 if(!scope)return null;
 const ref=scope.ref(new URLSearchParams(value.slice(cut+1)));
 if(!ref||ref.ccn!==key||!verifiedSurveyRegistryItem(scope,ref,item.record[0],item))return null;
 return {view,scope,ref}
}
async function appendExactSurveyRegistry(sec,view,ref,m,rows,signal,epoch){
 const scope=surveyRegistryScopes[view],ordinal=exactSurveyRegistryOrdinal(scope,m.source,rows);
 const box=node("div","panel");box.id="survey-registry-link";
 const p=node("p","small","A separate historical iQIES registry observation, not the registry status at the survey date or today.");
 const heading=node("h3",null,"Related historical registry evidence");
 box.append(heading,p);box.setAttribute("aria-live","polite");
 const result=sec.querySelector("#hha-results,#hospice-results");if(result)sec.insertBefore(box,result);else sec.append(box);
 if(ordinal===null){box.append(node("p","small","No single retained registry candidate is qualified for the entire survey group."));box.dataset.ready="unresolved";return}
 const checking=node("p","loading","Checking the pinned iQIES row…");box.append(checking);
 try{
  const {item,source}=await loadCertification("iqies",ref.ccn,signal);if(epoch!==serial||signal.aborted||!box.isConnected)return;
  checking.remove();
  if(!verifiedSurveyRegistryItem(scope,ref,ordinal,item)){box.append(node("p","small","The historical registry row or directory identity could not be matched; sources remain separate."));box.dataset.ready="unresolved";return}
  box.append(facts([["iQIES registry source row",String(ordinal)],["Registry edition",source.period]]),link("Open matched historical iQIES record",route("certification-registry",{registry:"iqies",key:ref.ccn,return:route(view,ref)}),"button secondary"));
  box.dataset.ready="true"
 }catch(e){if(epoch!==serial||signal.aborted||!box.isConnected)return;checking.remove();box.append(node("p","small","The pinned registry is unavailable. The exact survey record remains available separately."));box.dataset.ready="error"}
}
async function appendSurveyRegistryReturn(sec,registry,key,item,value,signal,epoch){
 const origin=surveyRegistryOrigin(value,registry,key,item);if(!origin)return;
 const {view,scope,ref}=origin;
 try{
  const m=await scope.manifest(signal);if(epoch!==serial||signal.aborted||!Object.hasOwn(m.shards,ref.state))return;
  const rows=(await scope.shard(m,ref.state,signal)).filter(x=>scope.matches(x,ref));
  if(epoch!==serial||signal.aborted||!sec.isConnected)return;
  const ordinal=exactSurveyRegistryOrdinal(scope,m.source,rows);
  if(ordinal!==null&&verifiedSurveyRegistryItem(scope,ref,ordinal,item))sec.append(link("Return to exact reported survey",route(view,ref),"button secondary"));
 }catch(e){/* Failure of the survey return never invalidates the separate registry record. */}
}
function exactHomeRegistryRequest(query,registry,key,manifest){
 const extra=["edition","ordinal","provider","state"];
 if(!extra.some(name=>query.has(name)))return null;
 const fields=["registry","key",...extra];
 if(query.size!==fields.length||fields.some(name=>query.getAll(name).length!==1)||query.get("registry")!=="iqies"||
    registry!=="iqies"||query.get("key")!==key||!certificationKey(key)||key.length!==6)return false;
 const edition=query.get("edition"),provider=query.get("provider"),state=query.get("state"),raw=query.get("ordinal");
 const spec=provider==="home-health"?surveyRegistryScopes["hha-regulatory"]:provider==="hospice"?surveyRegistryScopes["hospice-regulatory"]:null;
 if(!spec||!baseline.manifest.jurisdictions.includes(state)||edition!==manifest.sources.iqies.source_sha256||
    !/^[1-9]\d{0,8}$/.test(raw)||Number(raw)>manifest.sources.iqies.source_rows)return false;
 return {spec,state,source:provider,ccn:key,ordinal:Number(raw)}
}
function cliaRegistryBookmark(query,key,manifest){
 if(!["edition","ordinal","provider","state","return"].some(k=>query.has(k)))return null;
 const fields=["registry","key","edition","ordinal","state"];
 if(query.has("return"))fields.push("return");
 if(query.size!==fields.length||fields.some(k=>query.getAll(k).length!==1)||query.get("registry")!=="clia"||
    query.get("key")!==key||!cliaSurveyKey(key)||query.get("edition")!==manifest.sources.clia.source_sha256)return false;
 const raw=query.get("ordinal"),state=query.get("state"),origin=query.get("return"),prefix="#clia-regulatory?";
 if(!/^[1-9]\d{0,8}$/.test(raw)||Number(raw)>manifest.sources.clia.source_rows||!baseline.manifest.jurisdictions.includes(state))return false;
 const row={state,ordinal:Number(raw),edition:query.get("edition")};
 if(origin===null)return {...row,ref:null};
 if(origin.length>512||!origin.startsWith(prefix))return false;
 const ref=cliaExactRef(new URLSearchParams(origin.slice(prefix.length)));
 if(!ref||ref.clia!==key||ref.state!==state)return false;
 return {...row,ref}
}
function cliaGroupRegistryOrdinal(rows,ref){
 const ordinal=rows[0]?.[9];
 return Number.isSafeInteger(ordinal)&&ordinal>0&&rows.every(x=>cliaExactMatches(x,ref)&&x[8]==="clia_registry_candidate"&&x[9]===ordinal)?ordinal:null
}
function cliaRegistryEvidenceMatches(item,source,ref,ordinal,edition){
 return !!item&&item.record[0]===ordinal&&item.record[1]===ref.state&&item.directory_candidates.length===0&&source.source_sha256===edition
}
async function appendExactCliaRegistry(sec,ref,m,rows,signal,epoch){
 const ordinal=cliaGroupRegistryOrdinal(rows,ref),edition=m.source.registry_source_sha256;
 const box=add(node("div","panel"),node("h3",null,"Related historical CLIA registry evidence"),
  node("p","small","The registry describes a separate historical edition, not certification or compliance at the survey date or today."));
 box.id="clia-exact-registry-link";box.setAttribute("aria-live","polite");
 sec.insertBefore(box,sec.querySelector("#clia-results"));
 const unresolved=()=>{box.append(node("p","small","No single qualified same-state registry row matches this complete survey group."));box.dataset.ready="unresolved"};
 if(ordinal===null){unresolved();return}
 const loading=node("p","loading","Checking the pinned CLIA registry row…");box.append(loading);
 try{
  const {item,source}=await loadCertification("clia",ref.clia,signal);
  if(epoch!==serial||signal.aborted||!box.isConnected)return;
  loading.remove();
  if(!cliaRegistryEvidenceMatches(item,source,ref,ordinal,edition)){unresolved();return}
  box.append(facts([["CLIA registry source row",String(ordinal)],["Registry edition",source.period]]),
   link("Open matched historical CLIA record",route("certification-registry",{registry:"clia",key:ref.clia,edition,ordinal:String(ordinal),state:ref.state,return:route("clia-regulatory",ref)}),"button secondary"));
  box.dataset.ready="true"
 }catch(e){
  if(epoch!==serial||signal.aborted||!box.isConnected)return;
  loading.remove();box.append(node("p","small","The pinned registry is unavailable. The exact survey group and its export remain available."));box.dataset.ready="error"
 }
}
function certificationRetryAllowed(error,registry,key){
 if(error?.status!==503)return false;
 const path=error.sourcePath;
 return path==="cms-certification/manifest.json"||
  (!!key&&path==="cms-certification/shards/"+certificationBucket(registry,key)+".json");
}
function certificationResearchUnavailable(sec,error,registry,key,retry){
 sec.replaceChildren(node("h2",null,"Historical CMS certification & registry evidence"),node("p","notice","Verified registry observations unavailable. No certification or compliance status inferred."));
 if(certificationRetryAllowed(error,registry,key))sec.append(button("Retry registry verification",retry,"secondary"));
 sec.dataset.ready="error";
}
async function certificationResearch(p,signal,epoch){
 const registry=p.registry||"iqies",key=String(p.key||"").trim().toUpperCase();need(Object.hasOwn(certificationSources,registry)&&(!key||certificationKey(key)),"Invalid exact registry key");
 const bookmark=location.hash;
 const retry=()=>{if(epoch===serial&&!signal.aborted&&location.hash===bookmark)location.reload()};
 let m;
 try{m=await certificationManifest(signal)}
 catch(error){
  if(epoch!==serial||signal.aborted)return;
  if(!certificationRetryAllowed(error,registry,key))throw error;
  const sec=panel("Historical CMS certification & registry evidence");sec.id="certification-history";app.append(sec);
  certificationResearchUnavailable(sec,error,registry,key,retry);return;
 }
 if(epoch!==serial||signal.aborted)return;
 app.append(pagehead("Discover / registry evidence","CMS certification registry research","Exact source-specific identifiers in the qualified Q3 2026 Provider of Services projections. Source records, not current operational or compliance determinations."));
 const form=add(node("form","filterbar"),field("Registry source","registry",registry,Object.entries(certificationSources).map(([k,v])=>[k,v[0]])),field("Exact source identifier","key",key),node("button",null,"Find registry record"));form.addEventListener("submit",e=>{e.preventDefault();set("certification-registry",Object.fromEntries(new FormData(form)))});
 app.append(panel("Source-native lookup",form,link("Back to additional QCOR research",route("additional-regulatory")),link("Research CMS legal notices",route("public-notices"),"button secondary"),link("Research OPO surveys",route("opo-regulatory"),"button secondary"),link("Research CLIA laboratory surveys",route("clia-regulatory"),"button secondary")));
 const exactQuery=new URLSearchParams(location.hash.slice(1).split("?").slice(1).join("?"));
 const exactClia=registry==="clia"?cliaRegistryBookmark(exactQuery,key,m):null;
 const exactHome=registry==="clia"?null:exactHomeRegistryRequest(exactQuery,registry,key,m);
 const invalidExact=sec=>{sec.replaceChildren(node("h2",null,"Historical CMS certification & registry evidence"),
  node("p","notice","This exact registry bookmark does not match the retained edition, row or provider. No other record has been substituted."),
  link("Search the historical registry",route("certification-registry",{registry:registry==="clia"?"clia":"iqies"}),"button secondary"));sec.dataset.ready="invalid"};
 if(exactHome===false||exactClia===false){const sec=panel("Historical CMS certification & registry evidence");sec.id="certification-history";invalidExact(sec);app.append(sec);return}
 if(!key){app.append(panel("Retained registry coverage",table(["Source","Retained rows","Period"],Object.entries(m.sources).map(([k,v])=>[certificationSources[k][0],n(v.source_rows),v.period])),node("p","small","Registry namespaces may overlap. "+n(m.suppressed_field_values["iqies:subtype"])+" iQIES subtype values were excluded by the qualified structured-field projection.")));return}
 const sec=panel("Historical CMS certification & registry evidence",node("p","loading","Checking retained registry source…"));sec.id="certification-history";app.append(sec);
 try{const {item,source}=await loadCertification(registry,key,signal);if(epoch===serial&&!signal.aborted){
  if(exactClia){
   const {ref,state,ordinal,edition}=exactClia;
   if(!cliaRegistryEvidenceMatches(item,source,{state},ordinal,edition)){invalidExact(sec);return}
   // A standalone exact row carries no claimed survey relationship.
   if(!ref){renderCertification(sec,registry,key,item,source);await appendRegistryCliaNotices(registry,key,item,source,signal,epoch);return}
   const survey=await cliaSurveyManifest(signal);
   if(epoch!==serial||signal.aborted)return;
   if(!Object.hasOwn(survey.shards,ref.state)||survey.source.registry_source_sha256!==edition){invalidExact(sec);return}
   const rows=(await cliaSurveyShard(survey,ref.state,signal)).filter(x=>cliaExactMatches(x,ref));
   if(epoch!==serial||signal.aborted)return;
   if(cliaGroupRegistryOrdinal(rows,ref)!==ordinal){invalidExact(sec);return}
   renderCertification(sec,registry,key,item,source);
   sec.append(link("Return to exact reported CLIA survey group",route("clia-regulatory",ref),"button secondary"));
   await appendRegistryCliaNotices(registry,key,item,source,signal,epoch);
   return
  }
  if(exactHome){
   if(!verifiedSurveyRegistryItem(exactHome.spec,exactHome,exactHome.ordinal,item)){invalidExact(sec);return}
   renderCertification(sec,registry,key,item,source);
   sec.append(link("Return to historical regulatory brief",route("home-care-brief",{source:exactHome.source,state:exactHome.state,ccn:exactHome.ccn}),"button secondary"));
   return
  }
  renderCertification(sec,registry,key,item,source);
  await appendRegistryOpo(registry,key,item,signal,epoch,p.return);await appendRegistryClia(registry,key,item,signal,epoch);
  await appendSurveyRegistryReturn(sec,registry,key,item,p.return,signal,epoch);
  await appendRegistryCliaNotices(registry,key,item,source,signal,epoch)
 }}catch(e){if(epoch!==serial||signal.aborted)return;certificationResearchUnavailable(sec,e,registry,key,retry)}
}




/* Source-scoped, separately admitted CMS hospice historical factual records. */
const hospiceSurveyRoot="cms-qcor-hospice/",hospiceSurveyPin="2c68f65cd425f22763d4ac5c652e702a12869124d00ca57058ac480e1dd895d3",hospiceSurveySource="a553bf377fa9a6fb4ec27c11c822bfe4f65c22ca9a5cec84c2010623c9817ef6";
const hospiceSurveyFields=["source_ordinal","state_code","reported_state","reported_ccn_status","qualified_ccn_literal","ccn_qualification","survey_authority","survey_type","survey_type_status","survey_end_date","survey_event","survey_event_status","additional_event_disposition","survey_visit","survey_visit_status","certification_status","certification_status_status","deficiency_tag","deficiency_tag_status","tag_level","tag_level_status","immediate_jeopardy","immediate_jeopardy_status","row_kind","cfr_literal","cfr_literal_status","disclosure_eligibility","directory_association_state","directory_candidate","registry_association_state","registry_candidate_ordinal"];
const hospiceSurveyTitle="Historical CMS hospice survey evidence";
const hospiceSurveyKinds={memo:"Memo (not a deficiency citation)",no_tag_reported:"No tag reported",nonmemo_tag:"Non-memo deficiency tag"};
const hospiceSurveyAuthorities={posted_ao_factual_review_candidate:"Accrediting organization (AO)",posted_state_agency_factual_review_candidate:"State agency"};
function hospiceSurveyLimit(){return node("p","small","Published historical factual observations from October 2021 through September 2026, not distinct inspections or current violations. 10,532 observations from before the AO disclosure cutoff remain excluded. Memos are not citations; absence of a tag or matching record does not establish compliance. Provider and registry candidates are historical same-state matches, not confirmed facilities, properties or current certification. Narratives, correction plans and unqualified identifiers are excluded.")}
async function hospiceSurveyManifest(signal){
 const m=await exact(hospiceSurveyRoot+"manifest.json",hospiceSurveyPin,signal),s=m.summary,src=m.source;
 need(m.format_version===1&&src.source_id==="FS-021"&&src.source_sha256===hospiceSurveySource&&src.report_period==="2021-10-01/2026-09-30"&&src.source_observations===89041&&src.eligible_observations===78509&&src.held_observations===10532&&src.certification_manifest_sha256===certificationPin&&src.certification_period==="2026-07-01/2026-09-30"&&JSON.stringify(src.fields)===JSON.stringify(hospiceSurveyFields),"Hospice source edition mismatch");
 const states=Object.keys(m.shards);
 need(states.length===54&&exactObjectKeys(m.shards,Object.keys(s.state_observations))&&states.every(st=>baseline.manifest.jurisdictions.includes(st)&&Number.isSafeInteger(m.shards[st].rows)&&m.shards[st].rows>0&&m.shards[st].rows===s.state_observations[st]&&Number.isSafeInteger(m.shards[st].bytes)&&m.shards[st].bytes>0&&m.shards[st].bytes<20_000_000&&/^[a-f0-9]{64}$/.test(m.shards[st].sha256)),"Hospice jurisdiction inventory mismatch");
 need(states.reduce((a,st)=>a+m.shards[st].rows,0)===78509&&states.reduce((a,st)=>a+m.shards[st].bytes,0)===50397820&&s.source_observations===78509&&s.projected_rows_sha256==="7ffc719f8f366910a7dbf0cf98a12962a10ac643b5962e118e39d5eae2d88864"&&s.row_kinds.memo===11894&&s.row_kinds.no_tag_reported===4780&&s.row_kinds.nonmemo_tag===61835&&s.disclosure_eligibility.posted_ao_factual_review_candidate===45953&&s.disclosure_eligibility.posted_state_agency_factual_review_candidate===32556,"Hospice national population mismatch");
 return m
}
async function hospiceSurveyShard(m,st,signal){
 need(Object.hasOwn(m.shards,st),"Invalid hospice jurisdiction");
 const pin=m.shards[st],d=await exact(hospiceSurveyRoot+"shards/"+st+".json",pin.sha256,signal);
 need(exactObjectKeys(d,["format_version","source_sha256","state","rows"])&&d.format_version===1&&d.source_sha256===hospiceSurveySource&&d.state===st&&Array.isArray(d.rows)&&d.rows.length===pin.rows,"Hospice shard identity mismatch");
 let last=0;
 for(const x of d.rows){
  need(Array.isArray(x)&&x.length===hospiceSurveyFields.length&&Number.isSafeInteger(x[0])&&x[0]>last&&x[0]<=89042&&x[1]===st&&(x[4]===null||typeof x[4]==="string"&&/^[A-Z0-9]{6}$/.test(x[4]))&&fiscalDate(x[9])&&x[9]>="2021-10-01"&&x[9]<="2026-09-30"&&Object.hasOwn(hospiceSurveyKinds,x[23])&&Object.hasOwn(hospiceSurveyAuthorities,x[26])&&(x[26]!=="posted_ao_factual_review_candidate"||x[9]>="2022-10-01")&&typeof x[28]==="boolean"&&(!x[28]||x[4]!==null)&&(!x[30]||Number.isSafeInteger(x[30])&&x[30]>0),"Hospice qualified source row mismatch");
  last=x[0]
 }
 return d.rows
}
async function hospiceSurveyRows(m,st,signal){
 if(st!=="all")return hospiceSurveyShard(m,st,signal);
 const states=Object.keys(m.shards).sort(),rows=[];
 for(let i=0;i<states.length;i+=6){if(signal.aborted)throw Error("Hospice request cancelled");for(const a of await Promise.all(states.slice(i,i+6).map(k=>hospiceSurveyShard(m,k,signal))))rows.push(...a)}
 rows.sort((a,b)=>a[0]-b[0]);const kinds={},authorities={};let last=0;
 for(const x of rows){need(x[0]>last,"Duplicate hospice source ordinal");last=x[0];kinds[x[23]]=(kinds[x[23]]||0)+1;authorities[x[26]]=(authorities[x[26]]||0)+1}
 const s=m.summary;need(rows.length===78509&&exactObjectKeys(kinds,Object.keys(s.row_kinds))&&Object.keys(kinds).every(k=>kinds[k]===s.row_kinds[k])&&exactObjectKeys(authorities,Object.keys(s.disclosure_eligibility))&&Object.keys(authorities).every(k=>authorities[k]===s.disclosure_eligibility[k]),"Hospice national row parity");
 return rows
}
function hospiceSurveyControls(m,p){
 const lo=field("Survey date from","from",p.from||""),hi=field("Survey date through","to",p.to||"");lo.querySelector("input").type="date";hi.querySelector("input").type="date";
 const f=add(node("form","filterbar"),field("Reported jurisdiction","state",p.state||"",[["","Choose a jurisdiction"],["all","All jurisdictions (load all records)"],...Object.keys(m.shards).sort().map(st=>[st,st])]),field("Exact CCN, event ID, tag or source row","q",p.q||""),field("Record kind","kind",p.kind||"",[["","All observations"],...Object.entries(hospiceSurveyKinds)]),field("Survey authority","authority",p.authority||"",[["","All admitted authorities"],...Object.entries(hospiceSurveyAuthorities)]),field("Provider association","association",p.association||"",[["","All associations"],["linked","Directory candidate"],["unlinked","No directory candidate"]]),field("Immediate jeopardy","ij",p.ij||"",[["","All values"],["yes","Reported yes"],["no","Reported no"],["missing","Not reported / unavailable"]]),lo,hi,field("Order","sort",p.sort||"source",[["source","Source row"],["recent","Most recent survey date"]]),node("button",null,"Search hospice surveys"));
 f.addEventListener("submit",e=>{e.preventDefault();set("hospice-regulatory",Object.fromEntries(new FormData(f)))});return f
}
const hospiceSurveyRefKeys=["state","ccn","event","date","reporter","edition"];
const hospiceSurveyGroupReporters={"State Agency":"posted_state_agency_factual_review_candidate",ACHC:"posted_ao_factual_review_candidate",TJC:"posted_ao_factual_review_candidate"};
function hospiceSurveyRef(params){
 const p=Object.fromEntries(params);
 if(!["ccn","event","date","reporter","edition"].some(k=>params.has(k)))return undefined;
 if(params.size!==hospiceSurveyRefKeys.length||hospiceSurveyRefKeys.some(k=>params.getAll(k).length!==1))return null;
 return /^[A-Z]{2}$/.test(p.state)&&/^[A-Z0-9]{6}$/.test(p.ccn)&&p.event.length<=64&&/^[A-Za-z0-9]+(?:[-_][A-Za-z0-9]+)*$/.test(p.event)&&fiscalDate(p.date)&&p.date>="2021-10-01"&&p.date<="2026-09-30"&&Object.hasOwn(hospiceSurveyGroupReporters,p.reporter)&&(p.reporter==="State Agency"||p.date>="2022-10-01")&&p.edition===hospiceSurveySource?p:null
}
function hospiceSurveyRowRef(x){
 if(x[28]!==true||x[5]!=="documented_same_state"||x[11]!=="qualified"||x[12]!=="prior_qualified"||x[27]!=="hospice_directory_candidate"||!Object.hasOwn(hospiceSurveyGroupReporters,x[6])||x[26]!==hospiceSurveyGroupReporters[x[6]])return null;
 return hospiceSurveyRef(new URLSearchParams({state:x[1],ccn:x[4],event:x[10],date:x[9],reporter:x[6],edition:hospiceSurveySource}))
}
function hospiceSurveyRefMatches(x,p){const key=hospiceSurveyRowRef(x);return !!key&&hospiceSurveyRefKeys.every(k=>key[k]===p[k])}
const hospiceObservationKeys=["state","row","edition"];
function hospiceObservationRef(params){
 if(!params.has("row"))return undefined;
 if(params.size!==hospiceObservationKeys.length||hospiceObservationKeys.some(k=>params.getAll(k).length!==1))return null;
 const [state,row,edition]=hospiceObservationKeys.map(k=>params.get(k)),ordinal=Number(row);
 return /^[A-Z]{2}$/.test(state)&&/^[1-9][0-9]{0,4}$/.test(row)&&ordinal>=2&&ordinal<=89042&&edition===hospiceSurveySource?{state,row,edition}:null
}
function hospiceObservationMatches(x,ref){return x[1]===ref.state&&x[0]===Number(ref.row)}
function renderHospiceSurveyRows(sec,m,rows,{dossier=false,exactSurvey=false,exactObservation=false}={}){
 const detail=node("div","panel");detail.id="hospice-results";detail.dataset.rows=String(rows.length);detail.setAttribute("aria-live","polite");
 const stats=facts([["Matching historical observations",n(rows.length)],["Non-memo tag rows",n(rows.filter(x=>x[23]==="nonmemo_tag").length)],["Memo rows",n(rows.filter(x=>x[23]==="memo").length)],["No reported tag",n(rows.filter(x=>x[23]==="no_tag_reported").length)],["Directory candidate observations",n(rows.filter(x=>x[28]).length)]]);
 const out=button("Export matching hospice observations",()=>csv("facilitysignal-hospice-surveys.csv",[["source_id","source_sha256","source_period",...hospiceSurveyFields],...rows.map(x=>[m.source.source_id,hospiceSurveySource,m.source.report_period,...x])]),"secondary");out.disabled=!rows.length;
 const record=panel("Source observation detail",node("p","small","Select a source row to inspect all retained factual fields and qualification states."));record.id="hospice-row-detail";
 function inspect(x,scroll=true){
  record.replaceChildren(node("h3",null,"Source observation "+x[0]),hospiceSurveyLimit(),table(["Source field","Retained value"],hospiceSurveyFields.map((k,i)=>[k.replaceAll("_"," "),x[i]])));
  if(!exactObservation)record.append(link("Open permanent hospice observation link",route("hospice-regulatory",{state:x[1],row:x[0],edition:hospiceSurveySource}),"button secondary"));
  record.dataset.ordinal=String(x[0]);if(scroll)record.scrollIntoView({block:"nearest"})
 }
 let index=1;const max=Math.max(1,Math.ceil(rows.length/25));
 function draw(){
  const pager=add(node("div","pager"),node("span","page-count","Page "+index+" of "+max));if(index>1)pager.append(button("Previous",()=>{index--;draw()},"secondary"));if(index<max)pager.append(button("Next",()=>{index++;draw()},"secondary"));
  const entries=rows.slice((index-1)*25,index*25).map(x=>{
   const key=exactSurvey?null:hospiceSurveyRowRef(x),event=key?link(x[10],route("hospice-regulatory",key)):x[10];
   if(key)event.setAttribute("aria-label","Open reported hospice survey "+key.event+" dated "+key.date+" by "+key.reporter);
   return [button(String(x[0]),()=>inspect(x),"secondary compact"),!dossier&&x[28]?link(x[4],route("facility",{source:"hospice",state:x[1],ccn:x[4],return:location.hash})):x[4],x[1],x[9],event,x[17],hospiceSurveyKinds[x[23]],x[21],hospiceSurveyAuthorities[x[26]],x[28]?"Historical directory candidate":"No directory candidate"]
  });
  detail.replaceChildren(stats,add(controls(),out),entries.length?table(["Source row","Qualified CCN","Jurisdiction","Survey end date","Survey event","Tag","Record kind","Immediate jeopardy","Authority","Provider association"],entries):node("p","notice","No retained hospice observations match this scope; not evidence of compliance."),pager,record)
 }
 sec.append(detail);draw();if(exactObservation&&rows.length===1)inspect(rows[0],false)
}
function hospiceSurveyUnavailable(sec){sec.replaceChildren(node("h2",null,hospiceSurveyTitle),node("p","notice","Verified historical hospice observations unavailable. No certification, compliance or facility association inferred."));sec.dataset.ready="error"}
async function hospiceSurveyResearch(p,signal,epoch){
 app.append(pagehead("Inspections & risk / hospice","Hospice survey research","Search admitted published historical source observations, reported tags and qualified provider associations."),panel("Related research",link("Return to inspections & risk",route("inspections"),"button secondary"),link("Browse hospice providers",route("directory",{source:"hospice"}),"button secondary")));
 const sec=panel(hospiceSurveyTitle,node("p","loading","Checking qualified historical hospice records…"));sec.id="hospice-regulatory-history";app.append(sec);
 try{
  const params=new URLSearchParams(location.hash.split("?").slice(1).join("?")),observation=hospiceObservationRef(params);
  const key=observation===undefined?hospiceSurveyRef(params):undefined;
  const invalid=(name="survey group")=>{sec.replaceChildren(node("h2",null,hospiceSurveyTitle),node("p","notice","This link does not identify a retained hospice "+name+". No broader results or compliance status are inferred."),link("Search all hospice observations",route("hospice-regulatory"),"button secondary"));sec.dataset.ready="invalid"};
  if(observation===null){invalid("source observation");return}
  if(key===null){invalid();return}
  const m=await hospiceSurveyManifest(signal);
  if(epoch!==serial||signal.aborted)return;
  if(observation){
   if(!Object.hasOwn(m.shards,observation.state)){invalid("source observation");return}
   const rows=(await hospiceSurveyShard(m,observation.state,signal)).filter(x=>hospiceObservationMatches(x,observation));
   if(epoch!==serial||signal.aborted)return;
   if(rows.length!==1){invalid("source observation");return}
   sec.replaceChildren(node("h2",null,"Exact reported hospice observation"),hospiceSurveyLimit(),
    facts([["Reported jurisdiction",observation.state],["Source row",observation.row],["Source report period",m.source.report_period]]),
    link("Browse hospice observations in this jurisdiction",route("hospice-regulatory",{state:observation.state}),"button secondary"));
   renderHospiceSurveyRows(sec,m,rows,{exactObservation:true});sec.append(provenance("CMS QCOR published hospice structured survey workbook",m.source.report_url));sec.dataset.ready="true";return
  }
  if(key){
   if(!Object.hasOwn(m.shards,key.state)){invalid();return}
   const rows=(await hospiceSurveyShard(m,key.state,signal)).filter(x=>hospiceSurveyRefMatches(x,key));
   if(epoch!==serial||signal.aborted)return;
   if(!rows.length){invalid();return}
   const distinct=i=>Array.from(new Set(rows.map(x=>x[i]).filter(x=>x!==null))).join(", ");
   const details=facts([["Reported survey event",key.event],["Reported survey end date",key.date],["Reported authority",key.reporter],["Qualified CCN",key.ccn],["Reported jurisdiction",key.state],["Reported survey type",distinct(7)],["Reported visit",distinct(13)],["Source report period",m.source.report_period]]);
   sec.replaceChildren(node("h2",null,"Exact reported hospice survey"),hospiceSurveyLimit(),node("p","small","Rows share the exact published event key and authority within this edition. They are observations, not distinct inspections or a finding of current compliance."),details,add(controls(),link("Open linked hospice dossier",route("facility",{source:"hospice",state:key.state,ccn:key.ccn,return:route("hospice-regulatory",key)}),"button secondary"),link("Search all hospice observations",route("hospice-regulatory",{state:key.state,q:key.ccn}),"button secondary")));
   renderHospiceSurveyRows(sec,m,rows,{exactSurvey:true});sec.append(provenance("CMS QCOR published hospice structured survey workbook",m.source.report_url));sec.dataset.ready="true";await appendExactSurveyRegistry(sec,"hospice-regulatory",key,m,rows,signal,epoch);return
  }
  const st=p.state||"",q=String(p.q||"").trim().toUpperCase(),kind=p.kind||"",authority=p.authority||"",association=p.association||"",ij=p.ij||"",lo=p.from||"",hi=p.to||"",sort=p.sort||"source";
  need((!st||st==="all"||Object.hasOwn(m.shards,st))&&q.length<=100&&(!kind||Object.hasOwn(hospiceSurveyKinds,kind))&&(!authority||Object.hasOwn(hospiceSurveyAuthorities,authority))&&["","linked","unlinked"].includes(association)&&["","yes","no","missing"].includes(ij)&&(!lo||fiscalDate(lo))&&(!hi||fiscalDate(hi))&&["source","recent"].includes(sort),"Invalid hospice search scope");
  if(epoch!==serial||signal.aborted)return;
  sec.replaceChildren(node("h2",null,hospiceSurveyTitle),hospiceSurveyLimit(),facts([["Source report period",m.source.report_period],["Retained national observations",n(m.summary.source_observations)],["Excluded observations",n(m.source.held_observations)],["Historical registry period",m.source.certification_period]]),hospiceSurveyControls(m,p));
  if(lo&&hi&&lo>hi){sec.append(node("p","notice","Start date must not follow end date."));sec.dataset.ready="true";return}
  if(!st){sec.append(node("p","small","Choose a jurisdiction to load its records, or select all jurisdictions for national research."),table(["Reported jurisdiction","Retained observations"],Object.keys(m.shards).sort().map(k=>[link(k,route("hospice-regulatory",{...p,state:k})),n(m.shards[k].rows)])));sec.dataset.ready="true";return}
  const loading=node("p","loading","Loading verified historical hospice records…");sec.append(loading);
  let rows=await hospiceSurveyRows(m,st,signal);if(epoch!==serial||signal.aborted)return;
  rows=rows.filter(x=>(!q||[x[0],x[4],x[10],x[17]].some(v=>v!==null&&String(v).toUpperCase()===q))&&(!kind||x[23]===kind)&&(!authority||x[26]===authority)&&(!association||x[28]===(association==="linked"))&&(!ij||(ij==="missing"?x[21]===null:String(x[21]).toLowerCase()===ij))&&(!lo||x[9]>=lo)&&(!hi||x[9]<=hi));if(sort==="recent")rows.sort((a,b)=>b[9].localeCompare(a[9])||a[0]-b[0]);loading.remove();
  renderHospiceSurveyRows(sec,m,rows);sec.append(provenance("CMS QCOR published hospice structured survey workbook",m.source.report_url));sec.dataset.ready="true"
 }catch(e){if(epoch===serial&&!signal.aborted)hospiceSurveyUnavailable(sec)}
}
async function appendHospiceSurvey(r,signal,epoch){
 if(r.source!=="hospice")return;
 const sec=panel(hospiceSurveyTitle,node("p","loading","Checking historical hospice observations…"));sec.id="hospice-regulatory-history";app.append(sec);
 try{
  const m=await hospiceSurveyManifest(signal),source=Object.hasOwn(m.shards,r.state)?await hospiceSurveyShard(m,r.state,signal):[],rows=source.filter(x=>x[28]===true&&x[4]===r.ccn&&x[1]===r.state);
  if(epoch!==serial||signal.aborted)return;
  sec.replaceChildren(node("h2",null,hospiceSurveyTitle),hospiceSurveyLimit(),node("p","small","Only observations with the qualified directory candidate, exact CCN and reported jurisdiction are included."),link("Search all hospice observations",route("hospice-regulatory",{state:r.state,q:r.ccn}),"button secondary"));
  const recent=rows.slice().sort((a,b)=>b[9].localeCompare(a[9])||a[0]-b[0]).map(hospiceSurveyRowRef).find(Boolean);
  if(recent)sec.append(link("Open a recent hospice survey group",route("hospice-regulatory",recent),"button secondary"));
  renderHospiceSurveyRows(sec,m,rows,{dossier:true});sec.append(provenance("CMS QCOR published hospice structured survey workbook",m.source.report_url));sec.dataset.ready="true"
 }catch(e){if(epoch===serial&&!signal.aborted)hospiceSurveyUnavailable(sec)}
}

/* Source-scoped, separately admitted CMS home-health historical factual records. */
const hhaSurveyRoot="cms-qcor-hha-factual/",hhaSurveyPin="5f9b09fa60bec68d849215a0a2fd01cb89893220a4664b1e483079fa03cb2243",hhaSurveySource="6595a4aaa3cafe026be88ec94979c8eabfeca8171911381e4e377c0da9940e56";
const hhaSurveyFields=["source_ordinal","state_code","reported_state","reported_ccn_status","qualified_ccn_literal","source_context","survey_authority","survey_type","survey_type_status","survey_date","survey_event","survey_event_status","deficiency_tag","deficiency_tag_status","reported_tag_level","reported_tag_level_status","reported_ij","reported_ij_status","reported_certification","reported_certification_status","reported_cfr","reported_cfr_status","reported_visit","reported_visit_status","enriched_row_kind","disclosure_review_state","directory_association_state","directory_candidate","registry_association_state","registry_candidate_ordinal"];
const hhaSurveyTitle="Historical CMS home health survey evidence";
const hhaSurveyKinds={memo:"Memo (not a deficiency citation)",no_tag_reported:"No tag reported",nonmemo_tag:"Non-memo deficiency tag",unresolved_tag_kind:"Finding type unresolved"};
const hhaSurveyAuthorities={posted_ao_hha_factual_review_candidate:"Accrediting organization (AO)",posted_sa_factual_review_candidate:"State agency"};
function hhaSurveyLimit(){return node("p","small","Historical CMS home health survey observations, October 2021 through September 2026. These are not unique inspections or current violations. Memos and unresolved finding types are not confirmed deficiency citations; no matching record is not proof of compliance. Exact directory and registry candidates do not confirm a physical facility or current certification. Certification and visit values are retained only for state-agency records. Narratives, correction plans and unqualified identifier literals are excluded.")}
async function hhaSurveyManifest(signal,reload=false){
 const m=await exact(hhaSurveyRoot+"manifest.json",hhaSurveyPin,signal,undefined,reload),s=m.summary,src=m.source;
 need(m.format_version===1&&src.source_id==="FS-032"&&src.source_sha256===hhaSurveySource&&src.report_period==="2021-10-01/2026-09-30"&&src.source_observations===134770&&src.certification_manifest_sha256===certificationPin&&src.certification_period==="2026-07-01/2026-09-30"&&src.publication_status==="CANDIDATE_NOT_APPROVED"&&JSON.stringify(src.fields)===JSON.stringify(hhaSurveyFields),"HHA source edition mismatch");
 const states=Object.keys(m.shards);
 need(states.length===55&&exactObjectKeys(m.shards,Object.keys(s.state_observations))&&states.every(st=>baseline.manifest.jurisdictions.includes(st)&&Number.isSafeInteger(m.shards[st].rows)&&m.shards[st].rows>0&&m.shards[st].rows===s.state_observations[st]&&Number.isSafeInteger(m.shards[st].bytes)&&m.shards[st].bytes>0&&m.shards[st].bytes<32*1024*1024&&/^[a-f0-9]{64}$/.test(m.shards[st].sha256)),"Home health jurisdiction inventory mismatch");
 need(states.reduce((a,st)=>a+m.shards[st].rows,0)===134770&&states.reduce((a,st)=>a+m.shards[st].bytes,0)===80735603&&s.source_observations===134770&&s.projected_rows_sha256==="d0e6b615d9e9183f166d95d34730460454ae78192483cd3e04e58aeb1088fbfa"&&s.row_kinds.memo===21740&&s.row_kinds.no_tag_reported===7880&&s.row_kinds.nonmemo_tag===86386&&s.row_kinds.unresolved_tag_kind===18764&&s.disclosure_review_states.posted_ao_hha_factual_review_candidate===74969&&s.disclosure_review_states.posted_sa_factual_review_candidate===59801&&s.directory_association_states.hha_directory_candidate===118557&&s.registry_association_states.iqies_hha_registry_candidate===127661,"HHA national population mismatch");
 return m
}
async function hhaSurveyShard(m,st,signal,reload=false){
 need(Object.hasOwn(m.shards,st),"Invalid home-health jurisdiction");
 const pin=m.shards[st],d=await exact(hhaSurveyRoot+"shards/"+st+".json",pin.sha256,signal,32*1024*1024,reload);
 need(exactObjectKeys(d,["format_version","source_sha256","state","rows"])&&d.format_version===1&&d.source_sha256===hhaSurveySource&&d.state===st&&Array.isArray(d.rows)&&d.rows.length===pin.rows,"Home health shard identity mismatch");
 let last=0;
 for(const x of d.rows){
  need(Array.isArray(x)&&x.length===hhaSurveyFields.length&&Number.isSafeInteger(x[0])&&x[0]>last&&x[0]>=2&&x[0]<=134771&&x[1]===st&&(x[4]===null||typeof x[4]==="string"&&/^[0-9A-E][0-9][0-9]{4}$/.test(x[4])&&x[5]==="same_state")&&fiscalDate(x[9])&&x[9]>="2021-10-01"&&x[9]<="2026-09-30"&&Object.hasOwn(hhaSurveyKinds,x[24])&&Object.hasOwn(hhaSurveyAuthorities,x[25])&&(x[25]!=="posted_ao_hha_factual_review_candidate"||(x[18]===null&&x[22]===null))&&typeof x[27]==="boolean"&&x[27]===(x[26]==="hha_directory_candidate")&&(!x[27]||x[4]!==null)&&(x[29]===null||Number.isSafeInteger(x[29])&&x[29]>0&&x[4]!==null)&&(x[29]!==null)===(x[28]==="iqies_hha_registry_candidate"),"HHA qualified source row mismatch");
  last=x[0]
 }
 return d.rows
}
async function hhaSurveyRows(m,st,signal,reload=false){
 if(st!=="all")return hhaSurveyShard(m,st,signal,reload);
 const states=Object.keys(m.shards).sort(),rows=[];
 for(let i=0;i<states.length;i+=6){if(signal.aborted)throw Error("Home health request cancelled");for(const a of await Promise.all(states.slice(i,i+6).map(k=>hhaSurveyShard(m,k,signal,reload))))rows.push(...a)}
 rows.sort((a,b)=>a[0]-b[0]);const kinds={},authorities={};let last=0;
 for(const x of rows){need(x[0]===last+1||last===0&&x[0]===2,"HHA national source ordinal mismatch");last=x[0];kinds[x[24]]=(kinds[x[24]]||0)+1;authorities[x[25]]=(authorities[x[25]]||0)+1}
 const s=m.summary;need(rows.length===134770&&rows.at(-1)[0]===134771&&exactObjectKeys(kinds,Object.keys(s.row_kinds))&&Object.keys(kinds).every(k=>kinds[k]===s.row_kinds[k])&&exactObjectKeys(authorities,Object.keys(s.disclosure_review_states))&&Object.keys(authorities).every(k=>authorities[k]===s.disclosure_review_states[k]),"Home health national row parity");
 return rows
}
function hhaSurveyControls(m,p){
 const lo=field("Survey date from","from",p.from||""),hi=field("Survey date through","to",p.to||"");lo.querySelector("input").type="date";hi.querySelector("input").type="date";
 const f=add(node("form","filterbar"),field("Reported jurisdiction","state",p.state||"",[["","Choose a jurisdiction"],["all","All jurisdictions (load all records)"],...Object.keys(m.shards).sort().map(st=>[st,st])]),field("Exact CCN, event ID, tag or source row","q",p.q||""),field("Record kind","kind",p.kind||"",[["","All observations"],...Object.entries(hhaSurveyKinds)]),field("Survey authority","authority",p.authority||"",[["","All admitted authorities"],...Object.entries(hhaSurveyAuthorities)]),field("Provider association","association",p.association||"",[["","All associations"],["linked","Directory candidate"],["unlinked","No directory candidate"]]),field("Immediate jeopardy","ij",p.ij||"",[["","All values"],["yes","Reported yes"],["no","Reported no"],["missing","Not reported / unavailable"]]),lo,hi,field("Order","sort",p.sort||"source",[["source","Source row"],["recent","Most recent survey date"]]),node("button",null,"Search home health surveys"));
 f.addEventListener("submit",e=>{e.preventDefault();set("hha-regulatory",Object.fromEntries(new FormData(f)))});return f
}
const hhaSurveyRefKeys=["state","ccn","event","date","reporter","edition"];
function hhaSurveyRef(params){
 const p=Object.fromEntries(params);
 if(!["ccn","event","date","reporter","edition"].some(k=>params.has(k)))return undefined;
 if(params.size!==hhaSurveyRefKeys.length||hhaSurveyRefKeys.some(k=>params.getAll(k).length!==1))return null;
 return /^[A-Z]{2}$/.test(p.state)&&/^[0-9A-E][0-9][0-9]{4}$/.test(p.ccn)&&p.event.length<=64&&/^[A-Za-z0-9]+(?:[-_][A-Za-z0-9]+)*$/.test(p.event)&&fiscalDate(p.date)&&/^(state agency|sa|chap|tjc|achc)$/i.test(p.reporter)&&p.edition===hhaSurveySource?p:null
}
function hhaSurveyRowRef(x){
 if(x[27]!==true||x[11]!=="qualified"||!Object.hasOwn(hhaSurveyAuthorities,x[25]))return null;
 return hhaSurveyRef(new URLSearchParams({state:x[1],ccn:x[4],event:x[10],date:x[9],reporter:x[6],edition:hhaSurveySource}))
}
function hhaSurveyRefMatches(x,p){
 const k=hhaSurveyRowRef(x);
 return !!k&&hhaSurveyRefKeys.every(a=>k[a]===p[a])
}
function hhaObservationRef(params){
 if(!params.has("row"))return undefined;
 if(params.size!==3||["state","row","edition"].some(k=>params.getAll(k).length!==1))return null;
 const state=params.get("state"),row=params.get("row"),edition=params.get("edition"),ordinal=Number(row);
 return /^[A-Z]{2}$/.test(state)&&/^[1-9][0-9]{0,5}$/.test(row)&&ordinal>=2&&ordinal<=134771&&edition===hhaSurveySource?{state,row,edition}:null
}
const hhaProviderTagKeys=["state","provider","tag","edition"];
function hhaProviderTagRef(params){
 if(!params.has("provider"))return undefined;
 if(params.size!==hhaProviderTagKeys.length||hhaProviderTagKeys.some(k=>params.getAll(k).length!==1))return null;
 const [state,provider,tag,edition]=hhaProviderTagKeys.map(k=>params.get(k));
 return /^[A-Z]{2}$/.test(state)&&/^[0-9A-E][0-9][0-9]{4}$/.test(provider)&&/^[A-Z][0-9]{4}$/.test(tag)&&edition===hhaSurveySource?{state,provider,tag,edition}:null
}
function hhaProviderTagMatches(x,p){return x[1]===p.state&&x[4]===p.provider&&x[12]===p.tag&&x[24]==="nonmemo_tag"&&x[27]===true}
function hhaObservationMatches(observation,ref){return observation[1]===ref.state&&observation[0]===Number(ref.row)}
function renderHhaSurveyRows(sec,m,rows,{dossier=false,exactSurvey=false,exactObservation=false}={}){
 const detail=node("div","panel");detail.id="hha-results";detail.dataset.rows=String(rows.length);detail.setAttribute("aria-live","polite");
 const stats=facts([["Matching historical observations",n(rows.length)],["Non-memo tag rows",n(rows.filter(x=>x[24]==="nonmemo_tag").length)],["Memo rows",n(rows.filter(x=>x[24]==="memo").length)],["No reported tag",n(rows.filter(x=>x[24]==="no_tag_reported").length)],["Finding type unresolved",n(rows.filter(x=>x[24]==="unresolved_tag_kind").length)],["Directory candidate observations",n(rows.filter(x=>x[27]).length)]]);
 const out=button("Export matching home health observations",()=>csv("facilitysignal-home-health-surveys.csv",[["source_id","source_sha256","source_period",...hhaSurveyFields],...rows.map(x=>[m.source.source_id,hhaSurveySource,m.source.report_period,...x])]),"secondary");out.disabled=!rows.length;
 const record=panel("Source observation detail",node("p","small","Select a source row to inspect all retained factual fields and qualification states."));record.id="hha-row-detail";
 function inspect(x,scroll=true){
  record.replaceChildren(node("h3",null,"Source observation "+x[0]),hhaSurveyLimit(),table(["Source field","Retained value"],hhaSurveyFields.map((k,i)=>[k.replaceAll("_"," "),x[i]])));
  if(!exactObservation)record.append(link("Open permanent observation link",route("hha-regulatory",{state:x[1],row:x[0],edition:hhaSurveySource}),"button secondary"));
  if(x[29]!==null)record.append(link("Inspect historical iQIES registry candidate",route("certification-registry",{registry:"iqies",key:x[4]}),"button secondary"));
  record.dataset.ordinal=String(x[0]);if(scroll)record.scrollIntoView({block:"nearest"})
 }
 let index=1;const max=Math.max(1,Math.ceil(rows.length/25));
 function draw(){
  const pager=add(node("div","pager"),node("span","page-count","Page "+index+" of "+max));if(index>1)pager.append(button("Previous",()=>{index--;draw()},"secondary"));if(index<max)pager.append(button("Next",()=>{index++;draw()},"secondary"));
  const entries=rows.slice((index-1)*25,index*25).map(x=>{
   const key=exactSurvey?null:hhaSurveyRowRef(x),event=key?link(x[10],route("hha-regulatory",key)):x[10];
   if(key)event.setAttribute("aria-label","Open reported home health survey "+key.event+" dated "+key.date+" by "+key.reporter);
   return [button(String(x[0]),()=>inspect(x),"secondary compact"),!dossier&&x[27]?link(x[4],route("facility",{source:"home-health",state:x[1],ccn:x[4],return:location.hash})):x[4],x[1],x[9],event,x[12],hhaSurveyKinds[x[24]],x[16],hhaSurveyAuthorities[x[25]],x[27]?"Historical directory candidate":"No directory candidate"]
  });
  detail.replaceChildren(stats,add(controls(),out),entries.length?table(["Source row","Qualified CCN","Jurisdiction","Survey date","Survey event","Tag","Record kind","Immediate jeopardy","Authority","Provider association"],entries):node("p","notice","No retained home health observations match this scope; not evidence of compliance."),pager,record)
 }
 sec.append(detail);draw();if(exactObservation&&rows.length===1)inspect(rows[0],false)
}
function hhaSurveyUnavailable(sec,retry){sec.replaceChildren(node("h2",null,hhaSurveyTitle),node("p","notice","Verified historical home health observations unavailable. No certification, compliance or facility association inferred."));if(retry)sec.append(button("Retry home health verification",retry,"secondary"));sec.dataset.ready="error"}
async function hhaSurveyResearch(p,signal,epoch){
 app.append(pagehead("Inspections & risk / home-health","Home health survey research","Search admitted published historical source observations, reported tags and qualified provider associations."),panel("Related research",link("Return to inspections & risk",route("inspections"),"button secondary"),link("Browse home health agencies",route("directory",{source:"home-health"}),"button secondary")));
 const sec=panel(hhaSurveyTitle,node("p","loading","Checking qualified historical home-health records…"));sec.id="hha-regulatory-history";sec.dataset.jurisdiction=p.state||"";app.append(sec);
 async function load(reload){
  if(epoch!==serial||signal.aborted||!sec.isConnected)return;
  if(reload){sec.dataset.ready="loading";sec.replaceChildren(node("h2",null,hhaSurveyTitle),node("p","loading","Checking qualified historical home-health records…"))}
 try{
   const params=new URLSearchParams(location.hash.split("?").slice(1).join("?")),observation=hhaObservationRef(params);
   const providerTag=hhaProviderTagRef(params),key=observation===undefined&&providerTag===undefined?hhaSurveyRef(params):undefined;
   const invalidEvent=(name="survey group")=>{sec.replaceChildren(node("h2",null,hhaSurveyTitle),node("p","notice","This link does not identify a retained home health "+name+". No broader results or compliance status are inferred."),link("Search all home health observations",route("hha-regulatory"),"button secondary"));sec.dataset.ready="invalid"};
   if(providerTag===null){invalidEvent("provider and deficiency tag");return}
   if(observation===null){invalidEvent("source observation");return}
   if(key===null){invalidEvent();return}
   const m=await hhaSurveyManifest(signal,reload);
   if(providerTag){
    if(!Object.hasOwn(m.shards,providerTag.state)){invalidEvent("provider and deficiency tag");return}
    const rows=(await hhaSurveyShard(m,providerTag.state,signal,reload)).filter(x=>hhaProviderTagMatches(x,providerTag));
    if(epoch!==serial||signal.aborted)return;
    if(!rows.length){invalidEvent("provider and deficiency tag");return}
    sec.replaceChildren(node("h2",null,"Exact home health provider deficiency tag"),hhaSurveyLimit(),
     facts([["Qualified CCN",providerTag.provider],["Reported jurisdiction",providerTag.state],["Reported tag",providerTag.tag],["Source report period",m.source.report_period]]),
     link("Return to home health dossier",route("facility",{source:"home-health",state:providerTag.state,ccn:providerTag.provider}),"button secondary"));
    renderHhaSurveyRows(sec,m,rows,{dossier:true});sec.append(provenance("CMS QCOR published home-health structured survey workbook",m.source.report_url));sec.dataset.ready="true";return
   }
   if(observation){
    if(epoch!==serial||signal.aborted)return;
    if(!Object.hasOwn(m.shards,observation.state)){invalidEvent("source observation");return}
    const row=(await hhaSurveyShard(m,observation.state,signal,reload)).find(x=>hhaObservationMatches(x,observation));
    if(epoch!==serial||signal.aborted)return;
    if(!row){invalidEvent("source observation");return}
    sec.replaceChildren(node("h2",null,"Exact reported home health observation"),hhaSurveyLimit(),facts([["Reported jurisdiction",observation.state],["Source row",observation.row],["Source report period",m.source.report_period]]),link("Browse observations in this jurisdiction",route("hha-regulatory",{state:observation.state}),"button secondary"));
    renderHhaSurveyRows(sec,m,[row],{exactObservation:true});sec.append(provenance("CMS QCOR published home-health structured survey workbook",m.source.report_url));sec.dataset.ready="true";return
   }
   if(key){
    if(epoch!==serial||signal.aborted)return;
    if(!Object.hasOwn(m.shards,key.state)){invalidEvent();return}
    const rows=(await hhaSurveyShard(m,key.state,signal,reload)).filter(x=>hhaSurveyRefMatches(x,key));
    if(epoch!==serial||signal.aborted)return;
    if(!rows.length){invalidEvent();return}
    const summary=facts([["Reported survey event",key.event],["Reported survey date",key.date],["Reported authority",key.reporter],["Qualified CCN",key.ccn],["Reported jurisdiction",key.state],["Source report period",m.source.report_period]]);
    sec.replaceChildren(node("h2",null,"Exact reported home health survey"),hhaSurveyLimit(),node("p","small","Grouped within this published edition using the exact reported key and authority. The rows may include tags, memos or other observations, not distinct inspections or current compliance."),summary,add(controls(),link("Open linked home health dossier",route("facility",{source:"home-health",state:key.state,ccn:key.ccn,return:route("hha-regulatory",key)}),"button secondary"),link("Search all home health observations",route("hha-regulatory",{state:key.state,q:key.ccn}),"button secondary")));
    renderHhaSurveyRows(sec,m,rows,{exactSurvey:true});sec.append(provenance("CMS QCOR published home-health structured survey workbook",m.source.report_url));sec.dataset.ready="true";await appendExactSurveyRegistry(sec,"hha-regulatory",key,m,rows,signal,epoch);return
   }
   const st=p.state||"",q=String(p.q||"").trim().toUpperCase(),kind=p.kind||"",authority=p.authority||"",association=p.association||"",ij=p.ij||"",lo=p.from||"",hi=p.to||"",sort=p.sort||"source";
  need((!st||st==="all"||Object.hasOwn(m.shards,st))&&q.length<=100&&(!kind||Object.hasOwn(hhaSurveyKinds,kind))&&(!authority||Object.hasOwn(hhaSurveyAuthorities,authority))&&["","linked","unlinked"].includes(association)&&["","yes","no","missing"].includes(ij)&&(!lo||fiscalDate(lo))&&(!hi||fiscalDate(hi))&&["source","recent"].includes(sort),"Invalid home-health search scope");
  if(epoch!==serial||signal.aborted)return;
  sec.replaceChildren(node("h2",null,hhaSurveyTitle),hhaSurveyLimit(),facts([["Source report period",m.source.report_period],["Retained national observations",n(m.summary.source_observations)],["Held identifier occurrences",n(m.summary.field_presence.qualified_ccn_literal.null)],["Historical registry period",m.source.certification_period]]),hhaSurveyControls(m,p));
  if(lo&&hi&&lo>hi){sec.append(node("p","notice","Start date must not follow end date."));sec.dataset.ready="true";return}
  if(!st){sec.append(node("p","small","Choose a jurisdiction to load its records, or select all jurisdictions for national research."),table(["Reported jurisdiction","Retained observations"],Object.keys(m.shards).sort().map(k=>[link(k,route("hha-regulatory",{...p,state:k})),n(m.shards[k].rows)])));sec.dataset.ready="true";return}
  const loading=node("p","loading","Loading verified historical home-health records…");sec.append(loading);
  let rows=await hhaSurveyRows(m,st,signal,reload);if(epoch!==serial||signal.aborted)return;
  rows=rows.filter(x=>(!q||[x[0],x[4],x[10],x[12]].some(v=>v!==null&&String(v).toUpperCase()===q))&&(!kind||x[24]===kind)&&(!authority||x[25]===authority)&&(!association||x[27]===(association==="linked"))&&(!ij||(ij==="missing"?x[16]===null:String(x[16]).toLowerCase()===ij))&&(!lo||x[9]>=lo)&&(!hi||x[9]<=hi));if(sort==="recent")rows.sort((a,b)=>b[9].localeCompare(a[9])||a[0]-b[0]);loading.remove();
  renderHhaSurveyRows(sec,m,rows);sec.append(provenance("CMS QCOR published home-health structured survey workbook",m.source.report_url));sec.dataset.ready="true"
 }catch(e){if(epoch===serial&&!signal.aborted)hhaSurveyUnavailable(sec,()=>load(true))}
 }
 await load(false)
}
async function appendHhaSurvey(r,signal,epoch){
 if(r.source!=="home-health")return;
 const sec=panel(hhaSurveyTitle,node("p","loading","Checking historical home health observations…"));sec.id="hha-regulatory-history";app.append(sec);
 try{
  const m=await hhaSurveyManifest(signal),source=Object.hasOwn(m.shards,r.state)?await hhaSurveyShard(m,r.state,signal):[],rows=source.filter(x=>x[27]===true&&x[4]===r.ccn&&x[1]===r.state);
  if(epoch!==serial||signal.aborted)return;
  sec.replaceChildren(node("h2",null,hhaSurveyTitle),hhaSurveyLimit(),node("p","small","Only observations with the qualified directory candidate, exact CCN and reported jurisdiction are included."),link("Search all home health observations",route("hha-regulatory",{state:r.state,q:r.ccn}),"button secondary"));
  let latest=null;
  for(const x of rows){const y=hhaSurveyRowRef(x);if(y&&(!latest||y.date>latest.date))latest=y}
  if(latest)sec.append(link("Open a recent home health survey group",route("hha-regulatory",latest),"button secondary"));
  renderHhaSurveyRows(sec,m,rows,{dossier:true});sec.append(provenance("CMS QCOR published home-health structured survey workbook",m.source.report_url));sec.dataset.ready="true";return rows
 }catch(e){if(epoch===serial&&!signal.aborted)hhaSurveyUnavailable(sec);return null}
}

/* Historical laboratory survey observations. CLIA identifiers remain separate
 * from CCNs and facility/property identities. Every state shard is hash-pinned. */
const cliaSurveyRoot="cms-qcor-clia/",cliaSurveyPin="805a4ef4baaadb6c48335a22717ba8a5813ed4d6d30e41f9ae59a4d8ab8b3cfb",cliaSurveySource="38231292777ec333da8db8055a6b92dc7881cc4083d661564dc5b2f8ebd26d0f";
const cliaSurveyFields=["source_ordinal","reported_clia_id","survey_event","survey_date","deficiency_tag","row_kind","reported_state","state_status","association_state","registry_candidate_ordinal"];
const cliaSurveyTitle="Historical CMS CLIA laboratory survey evidence";
const cliaSurveyKinds={memo:"Memo (not a deficiency citation)",nonmemo_tag:"Non-memo deficiency tag"};
const cliaSurveyAssociations={clia_registry_candidate:"Exact same-state CLIA registry candidate",no_clia_registry_candidate:"No CLIA registry candidate",registry_state_mismatch:"Registry state mismatch"};
const cliaSurveyKey=k=>typeof k==="string"&&/^[0-9]{2}D[0-9]{7}$/.test(k);
const cliaSurveyEvent=x=>JSON.stringify([x[1],x[2],x[3]]);
const cliaExactKeys=["state","clia","event","date","edition"];
function cliaExactRef(params){
 if(!["clia","event","date","edition"].some(k=>params.has(k)))return undefined;
 if(params.size!==cliaExactKeys.length||cliaExactKeys.some(k=>params.getAll(k).length!==1))return null;
 const p=Object.fromEntries(params);
 return /^[A-Z]{2}$/.test(p.state)&&cliaSurveyKey(p.clia)&&typeof p.event==="string"&&p.event.length<=32&&/^[A-Z0-9]+(?:-[A-Z0-9]+)*$/.test(p.event)&&fiscalDate(p.date)&&p.edition===cliaSurveySource?p:null
}
function cliaExactRowRef(x){
 if(x[7]!=="qualified_postal_code")return null;
 return cliaExactRef(new URLSearchParams({state:x[6],clia:x[1],event:x[2],date:x[3],edition:cliaSurveySource}))
}
function cliaExactMatches(x,p){
 return x[7]==="qualified_postal_code"&&x[6]===p.state&&x[1]===p.clia&&x[2]===p.event&&x[3]===p.date&&p.edition===cliaSurveySource
}
function cliaSurveyLimit(){return node("p","small","Historical laboratory survey observations; source-scoped event keys are not unique nationwide inspections. Memos are not citations; survey dates are not correction dates. Exact CLIA identifier/state matches to the Q3 2026 registry are historical registry candidates, not CCNs or confirmed facilities, properties, current certification or compliance. Names, addresses, inspection narratives and correction plans were not retained. Unmatched and mismatched observations remain independently researchable.")}
async function cliaSurveyManifest(signal){
 const m=await exact(cliaSurveyRoot+"manifest.json",cliaSurveyPin,signal),s=m.summary,source=m.source;
 need(m.format_version===1&&source.source_key==="cms-qcor-clia-2567"&&source.source_sha256===cliaSurveySource&&source.certification_manifest_sha256===certificationPin&&source.certification_period==="2026-07-01/2026-09-30"&&source.registry_source_sha256===certificationSources.clia[1]&&source.linkage_qualification_run===47173101795&&source.publisher_edition_date===null&&JSON.stringify(source.fields)===JSON.stringify(cliaSurveyFields),"CLIA source edition mismatch");
 const states=Object.keys(m.shards);
 need(states.length===56&&exactObjectKeys(m.shards,Object.keys(s.reported_state_counts))&&states.every(st=>baseline.manifest.jurisdictions.includes(st)&&Number.isSafeInteger(m.shards[st].rows)&&m.shards[st].rows>0&&m.shards[st].rows===s.reported_state_counts[st]&&Number.isSafeInteger(m.shards[st].bytes)&&m.shards[st].bytes>0&&m.shards[st].bytes<=16*1024*1024&&/^[a-f0-9]{64}$/.test(m.shards[st].sha256)),"CLIA jurisdiction inventory mismatch");
 need(states.reduce((a,st)=>a+m.shards[st].rows,0)===187643&&states.reduce((a,st)=>a+m.shards[st].bytes,0)===38458958&&s.source_observations===187643&&s.distinct_clia_identifiers===28843&&s.source_scoped_event_keys===82873&&s.event_keys_with_nonmemo_tags===31900&&s.event_keys_without_nonmemo_tags===50973&&s.row_kinds.memo===62679&&s.row_kinds.nonmemo_tag===124964&&s.association_states.clia_registry_candidate===187568&&s.association_states.no_clia_registry_candidate===46&&s.association_states.registry_state_mismatch===29&&s.distinct_registry_candidate_ordinals===28815&&s.confirmed_facility_associations===0&&s.confirmed_property_links===0&&s.names_addresses_narratives_retained===0,"CLIA national population mismatch");
 return m
}
async function cliaSurveyShard(m,st,signal){
 need(Object.hasOwn(m.shards,st),"Invalid CLIA jurisdiction");
 const pin=m.shards[st],d=await exact(cliaSurveyRoot+"shards/"+st+".json",pin.sha256,signal);
 need(exactObjectKeys(d,["format_version","source_sha256","state","rows"])&&d.format_version===1&&d.source_sha256===cliaSurveySource&&d.state===st&&Array.isArray(d.rows)&&d.rows.length===pin.rows,"CLIA shard identity mismatch");
 let last=1;const contexts=new Map();
 for(const x of d.rows){
  need(Array.isArray(x)&&x.length===10&&Number.isSafeInteger(x[0])&&x[0]>last&&x[0]<=187644&&cliaSurveyKey(x[1])&&typeof x[2]==="string"&&x[2].length<=32&&/^[A-Z0-9]+(?:-[A-Z0-9]+)*$/.test(x[2])&&fiscalDate(x[3])&&x[3]>=m.summary.survey_date_min&&x[3]<=m.summary.survey_date_max&&(x[4]===null||typeof x[4]==="string"&&/^[A-Z][0-9]{4}$/.test(x[4]))&&Object.hasOwn(cliaSurveyKinds,x[5])&&(x[5]!=="nonmemo_tag"||x[4]!==null&&!/^[A-Z]0000$/.test(x[4]))&&x[6]===st&&x[7]==="qualified_postal_code"&&Object.hasOwn(cliaSurveyAssociations,x[8])&&(x[8]==="clia_registry_candidate"?Number.isSafeInteger(x[9])&&x[9]>0&&x[9]<=certificationSources.clia[2]+1:x[9]===null),"CLIA source row mismatch");
  last=x[0];const c=JSON.stringify([x[8],x[9]]);need(!contexts.has(x[1])||contexts.get(x[1])===c,"CLIA association context mismatch");contexts.set(x[1],c)
 }
 return d.rows
}
async function cliaSurveyRows(m,st,signal){
 if(st!=="all")return cliaSurveyShard(m,st,signal);
 const states=Object.keys(m.shards).sort(),rows=[];
 for(let i=0;i<states.length;i+=6){if(signal.aborted)throw new Error("CLIA request cancelled");for(const a of await Promise.all(states.slice(i,i+6).map(k=>cliaSurveyShard(m,k,signal))))rows.push(...a)}
 rows.sort((a,b)=>a[0]-b[0]);const assoc=new Map(),counts={},kinds={},events=new Set(),tagged=new Set(),ordinals=new Set();
 for(const [i,x] of rows.entries()){need(x[0]===i+2,"CLIA national source ordinal mismatch");const c=JSON.stringify([x[6],x[8],x[9]]);need(!assoc.has(x[1])||assoc.get(x[1])===c,"CLIA national association context mismatch");assoc.set(x[1],c);counts[x[8]]=(counts[x[8]]||0)+1;kinds[x[5]]=(kinds[x[5]]||0)+1;const k=cliaSurveyEvent(x);events.add(k);if(x[5]==="nonmemo_tag")tagged.add(k);if(x[9]!==null)ordinals.add(x[9])}
 const s=m.summary;need(rows.length===s.source_observations&&assoc.size===s.distinct_clia_identifiers&&events.size===s.source_scoped_event_keys&&tagged.size===s.event_keys_with_nonmemo_tags&&events.size-tagged.size===s.event_keys_without_nonmemo_tags&&ordinals.size===s.distinct_registry_candidate_ordinals&&exactObjectKeys(counts,Object.keys(s.association_states))&&Object.keys(counts).every(k=>counts[k]===s.association_states[k])&&exactObjectKeys(kinds,Object.keys(s.row_kinds))&&Object.keys(kinds).every(k=>kinds[k]===s.row_kinds[k]),"CLIA national row parity");
 return rows
}
function cliaSurveyControls(m,p){
 const lo=field("Survey date from","from",p.from||""),hi=field("Survey date through","to",p.to||"");lo.querySelector("input").type="date";hi.querySelector("input").type="date";
 const f=add(node("form","filterbar"),field("Reported jurisdiction","state",p.state||"",[["","Choose a jurisdiction"],["all","All jurisdictions (load all records)"],...Object.keys(m.shards).sort().map(st=>[st,st])]),field("Exact CLIA ID, event ID, tag or source row","q",p.q||""),field("Record kind","kind",p.kind||"",[["","All observations"],...Object.entries(cliaSurveyKinds)]),field("Registry association","association",p.association||"",[["","All associations"],...Object.entries(cliaSurveyAssociations)]),lo,hi,field("Order","sort",p.sort||"source",[["source","Source row"],["recent","Most recent survey date"]]),node("button",null,"Search CLIA surveys"));
 f.addEventListener("submit",e=>{e.preventDefault();set("clia-regulatory",Object.fromEntries(new FormData(f)))});return f
}
function renderCliaSurveyRows(sec,m,rows,{registry=false,page=1,exactGroup=false}={}){
 const detail=node("div","panel");detail.id="clia-results";detail.setAttribute("aria-live","polite");
 const ev=new Set(rows.map(cliaSurveyEvent)),tagged=new Set(rows.filter(x=>x[5]==="nonmemo_tag").map(cliaSurveyEvent));
 const stats=facts([["Matching historical source observations",n(rows.length)],["Distinct reported CLIA identifiers",n(new Set(rows.map(x=>x[1])).size)],["Source-scoped event keys in filtered rows",n(ev.size)],["Event keys with non-memo tags in filtered rows",n(tagged.size)],["Memo rows",n(rows.filter(x=>x[5]==="memo").length)],["Non-memo tag rows",n(rows.filter(x=>x[5]==="nonmemo_tag").length)]]);
 const out=button("Export matching CLIA observations",()=>csv("facilitysignal-clia-surveys.csv",[["source_id","source_sha256","source_capture",...cliaSurveyFields],...rows.map(x=>[m.source.source_id,cliaSurveySource,m.source.source_capture,...x])]),"secondary");out.disabled=!rows.length;
 const max=Math.max(1,Math.ceil(rows.length/25));let index=Math.max(1,Math.min(max,page));
 function draw(){
  const pager=add(node("div","pager"),node("span","page-count","Page "+index+" of "+max));if(index>1)pager.append(button("Previous",()=>{index--;draw()},"secondary"));if(index<max)pager.append(button("Next",()=>{index++;draw()},"secondary"));
  const records=rows.slice((index-1)*25,index*25).map(x=>{
   const ref=exactGroup?null:cliaExactRowRef(x),event=ref?link(x[2],route("clia-regulatory",ref)):x[2];
   if(ref)event.setAttribute("aria-label","Open reported CLIA survey "+ref.event+" dated "+ref.date);
   return [x[0],!registry&&x[8]==="clia_registry_candidate"?link(x[1],route("certification-registry",{registry:"clia",key:x[1]})):x[1],x[6],event,x[3],x[4],cliaSurveyKinds[x[5]],cliaSurveyAssociations[x[8]],x[9]]
  });
  detail.replaceChildren(stats,add(controls(),out),records.length?table(["Source row","Reported CLIA identifier","Reported state","Survey event ID","Survey date","Reported tag","Record kind","Historical registry association","Registry source row"],records):node("p","notice","No retained CLIA observations match this scope; not evidence of compliance."),pager)
 }
 sec.append(detail);draw()
}
function cliaSurveyUnavailable(sec){sec.replaceChildren(node("h2",null,cliaSurveyTitle),node("p","notice","Verified historical CLIA observations unavailable. No certification, compliance or facility association inferred."));sec.dataset.ready="error"}
function cliaExactUnavailable(sec){
 sec.replaceChildren(node("h2",null,"Exact reported CLIA survey unavailable"),node("p","notice","No retained observations were verified for the complete survey key and edition. No broader lookup was substituted."),link("Search historical CLIA observations",route("clia-regulatory"),"button secondary"));
 sec.dataset.ready="invalid"
}
async function cliaSurveyResearch(p,signal,epoch){
 app.append(pagehead("Discover / historical regulatory evidence","CLIA laboratory survey research","Inspect qualified source-native laboratory surveys, reported tags and separately qualified registry associations."),panel("Related research",link("CMS certification registry research",route("certification-registry",{registry:"clia"}),"button secondary"),link("Additional QCOR research",route("additional-regulatory"),"button secondary")));
 const sec=panel(cliaSurveyTitle,node("p","loading","Checking qualified historical CLIA records…"));sec.id="clia-history";app.append(sec);
 const exactGroup=cliaExactRef(new URLSearchParams(location.hash.slice(location.hash.indexOf("?")+1)));
 if(exactGroup===null){cliaExactUnavailable(sec);return}
 try{
  if(exactGroup){
   const m=await cliaSurveyManifest(signal),{state,clia,event,date}=exactGroup;
   if(epoch!==serial||signal.aborted)return;
   if(!Object.hasOwn(m.shards,state)||date<m.summary.survey_date_min||date>m.summary.survey_date_max){cliaExactUnavailable(sec);return}
   const rows=(await cliaSurveyShard(m,state,signal)).filter(x=>cliaExactMatches(x,exactGroup));
   if(epoch!==serial||signal.aborted)return;
   if(!rows.length){cliaExactUnavailable(sec);return}
   sec.replaceChildren(node("h2",null,"Exact reported CLIA survey group"),cliaSurveyLimit(),facts([["Reported CLIA identifier",clia],["Reported jurisdiction",state],["Survey event ID",event],["Reported survey date",date],["Source capture",m.source.source_capture.slice(0,10)],["Historical registry period",m.source.certification_period]]),link("Search this laboratory's historical observations",route("clia-regulatory",{state,q:clia}),"button secondary"));
   renderCliaSurveyRows(sec,m,rows,{exactGroup:true});sec.append(provenance("CMS QCOR CLIA 2567 structured workbook",m.source.source_url));sec.dataset.ready="true";
   await appendExactCliaRegistry(sec,exactGroup,m,rows,signal,epoch);return
  }
  const m=await cliaSurveyManifest(signal),st=p.state||"",q=String(p.q||"").trim().toUpperCase(),kind=p.kind||"",association=p.association||"",lo=p.from||"",hi=p.to||"",sort=p.sort||"source";
  need((!st||st==="all"||Object.hasOwn(m.shards,st))&&q.length<=100&&(!kind||Object.hasOwn(cliaSurveyKinds,kind))&&(!association||Object.hasOwn(cliaSurveyAssociations,association))&&(!lo||fiscalDate(lo))&&(!hi||fiscalDate(hi))&&["source","recent"].includes(sort),"Invalid CLIA search scope");
  if(epoch!==serial||signal.aborted)return;
  sec.replaceChildren(node("h2",null,cliaSurveyTitle),cliaSurveyLimit(),facts([["Source capture",m.source.source_capture.slice(0,10)],["Publisher edition date","Not reported"],["National retained observations",n(m.summary.source_observations)],["Historical registry period",m.source.certification_period],["Survey date range",m.summary.survey_date_min+" — "+m.summary.survey_date_max]]),cliaSurveyControls(m,p));
  if(lo&&hi&&lo>hi){sec.append(node("p","notice","Start date must not follow end date."));sec.dataset.ready="true";return}
  if(!st){sec.append(node("p","small","Choose a reported jurisdiction for a smaller download, or explicitly select all jurisdictions for national research. Counts are overlapping source observations, not distinct inspections."),table(["Reported jurisdiction","Retained observations"],Object.keys(m.shards).sort().map(k=>[link(k,route("clia-regulatory",{...p,state:k})),n(m.shards[k].rows)])));sec.dataset.ready="true";return}
  const loading=node("p","loading","Loading exact selected CLIA source records…");sec.append(loading);
  let rows=await cliaSurveyRows(m,st,signal);if(epoch!==serial||signal.aborted)return;
  rows=rows.filter(x=>(!q||[String(x[0]),x[1],x[2],x[4]].includes(q))&&(!kind||x[5]===kind)&&(!association||x[8]===association)&&(!lo||x[3]>=lo)&&(!hi||x[3]<=hi));if(sort==="recent")rows.sort((a,b)=>b[3].localeCompare(a[3])||a[0]-b[0]);loading.remove();
  renderCliaSurveyRows(sec,m,rows);sec.append(provenance("CMS QCOR CLIA 2567 structured workbook",m.source.source_url));sec.dataset.ready="true"
 }catch(e){if(epoch===serial&&!signal.aborted)cliaSurveyUnavailable(sec)}
}
async function appendRegistryClia(registry,key,item,signal,epoch){
 if(registry!=="clia"||!item||!cliaSurveyKey(key)||!baseline.manifest.jurisdictions.includes(item.record[1]))return;
 const sec=panel(cliaSurveyTitle,node("p","loading","Checking historical CLIA registry associations…"));sec.id="clia-history";app.append(sec);
 try{
  const m=await cliaSurveyManifest(signal),st=item.record[1],source=await cliaSurveyShard(m,st,signal),rows=source.filter(x=>x[1]===key&&x[8]==="clia_registry_candidate");
  need(!item.directory_candidates.length&&rows.every(x=>x[6]===st&&x[9]===item.record[0]),"CLIA historical registry association mismatch");if(epoch!==serial||signal.aborted)return;
  sec.replaceChildren(node("h2",null,cliaSurveyTitle),cliaSurveyLimit(),node("p","small","Only observations matching this exact CLIA identifier, reported state and historical registry source ordinal are included."),link("Search source CLIA observations",route("clia-regulatory",{state:st,q:key}),"button secondary"),link("Search all historical CLIA observations",route("clia-regulatory"),"button secondary"));
  renderCliaSurveyRows(sec,m,rows,{registry:true});sec.dataset.ready="true"
 }catch(e){if(epoch===serial&&!signal.aborted)cliaSurveyUnavailable(sec)}
}

const opoPin="b72d9c8849219baeda87b2afeabc70f1ec2102e87d04e5398c75300844b6ec7a",opoSource="2e2d82fd5975de1ccd73034ef0a0fa1b3f113ea36c24822dfbf6be62e7ead880";
const opoTitle="Historical CMS OPO 2567 survey evidence",opoFields=["source_ordinal","reported_ccn","survey_event","survey_date","deficiency_tag","row_kind","reported_state","state_status","registry_candidate_ordinal"];
const opoKinds={memo:"Memo (not a deficiency citation)",nonmemo_tag:"Non-memo deficiency tag"};
const opoEvent=x=>JSON.stringify([x[6],x[1],x[2],x[3]]);
const opoProvider=k=>typeof k==="string"&&/^[0-9]{2}P[0-9]{3}$/.test(k);
const opoSurveyKeys=["state","ccn","event","date","edition"];
function opoSurveyRef(params){
 if(!["event","date","edition"].some(k=>params.has(k)))return undefined;
 if(params.size!==opoSurveyKeys.length||opoSurveyKeys.some(k=>params.getAll(k).length!==1))return null;
 const p=Object.fromEntries(params);
 return /^[A-Z]{2}$/.test(p.state)&&opoProvider(p.ccn)&&p.event.length<=32&&/^[A-Z0-9]+(?:-[A-Z0-9]+)*$/.test(p.event)&&fiscalDate(p.date)&&p.date>="2010-02-11"&&p.date<="2026-11-04"&&p.edition===opoSource?p:null
}
function opoSurveyRowRef(x){
 if(x[7]!=="qualified_postal_code")return null;
 return opoSurveyRef(new URLSearchParams({state:x[6],ccn:x[1],event:x[2],date:x[3],edition:opoSource}))
}
function opoSurveyMatches(x,p){const q=opoSurveyRowRef(x);return !!q&&opoSurveyKeys.every(k=>q[k]===p[k])}
function opoSurveyRegistryReturn(raw,key,state,matched){
 if(typeof raw!=="string"||raw.length>350||!raw.startsWith("#opo-regulatory?"))return null;
 const q=opoSurveyRef(new URLSearchParams(raw.slice("#opo-regulatory?".length)));
 return q&&q.ccn===key&&q.state===state&&matched.some(x=>opoSurveyMatches(x,q))?q:null
}
const opoBookmarkStore="facilitysignal.product.qualified-opo-surveys.v1";
const opoBookmarkLimit=50;
const opoBookmarkKey=p=>JSON.stringify(opoSurveyKeys.map(k=>p[k]));
function validOpoBookmark(p,regions){
 return exactObjectKeys(p,opoSurveyKeys)&&opoSurveyKeys.every(k=>typeof p[k]==="string"&&p[k].length<=64)&&
  regions.includes(p.state)&&!!opoSurveyRef(new URLSearchParams(p))
}
function readOpoBookmarks(storage,regions){
 const raw=storage.getItem(opoBookmarkStore);
 if(raw===null)return [];
 need(raw.length<=14000,"Saved OPO surveys could not be verified; storage unchanged.");
 let a;try{a=JSON.parse(raw)}catch{throw Error("Saved OPO surveys could not be verified; storage unchanged.")}
 need(Array.isArray(a)&&a.length<=opoBookmarkLimit&&a.every(p=>validOpoBookmark(p,regions))&&
      new Set(a.map(opoBookmarkKey)).size===a.length,"Saved OPO surveys could not be verified; storage unchanged.");
 return a
}
function writeOpoBookmark(storage,regions,p,verifiedRows){
 need(validOpoBookmark(p,regions)&&verifiedRows.some(x=>opoSurveyMatches(x,p)),"No verified exact survey was saved.");
 const a=readOpoBookmarks(storage,regions),k=opoBookmarkKey(p);
 if(a.some(b=>opoBookmarkKey(b)===k))return false;
 need(a.length<opoBookmarkLimit,"Saved OPO survey limit reached; storage unchanged.");
 storage.setItem(opoBookmarkStore,JSON.stringify([...a,Object.fromEntries(opoSurveyKeys.map(k=>[k,p[k]]))]));return true
}
function removeOpoBookmark(storage,regions,p){
 const a=readOpoBookmarks(storage,regions),k=opoBookmarkKey(p),b=a.filter(q=>opoBookmarkKey(q)!==k);
 if(b.length===a.length)return false;
 storage.setItem(opoBookmarkStore,JSON.stringify(b));return true
}
function verifiedOpoBookmarkRoute(p,regions,keys){
 if(!validOpoBookmark(p,regions)||!keys.has(opoBookmarkKey(p)))return null;
 return route("opo-regulatory",Object.fromEntries(opoSurveyKeys.map(k=>[k,p[k]])))
}

function opoBookmarkActions(survey,rows){
 const status=node("small",null);status.setAttribute("role","status");
 return add(controls(),button("Save exact OPO survey",()=>{try{
  status.textContent=writeOpoBookmark(localStorage,baseline.manifest.jurisdictions,survey,rows)?"Saved in this browser.":"Already saved in this browser."
 }catch(e){status.textContent=e instanceof Error&&/storage unchanged|No verified exact survey/.test(e.message)?e.message:"Browser storage unavailable; survey was not saved."}},"secondary"),
 link("View saved OPO surveys",route("portfolio",{opo_evidence:1})),status)
}
async function savedOpoPanel(scope,signal,epoch){
 const back=link("Back to saved facilities",route("portfolio",scope));
 const sec=panel("Saved OPO surveys",node("p","small","Browser-only bookmarks to exact, published historical OPO survey groups. A bookmark is not a saved facility, inspection conclusion or current compliance assessment. No observations or private notes are copied into storage."),back);
 sec.id="portfolio-opo-evidence";
 const slot=node("div"),status=node("p","small");status.setAttribute("role","status");sec.append(slot,status);
 const regions=baseline.manifest.jurisdictions,keys=new Set();
 let entries;
 try{entries=readOpoBookmarks(localStorage,regions)}catch{slot.append(node("p","notice","Saved OPO surveys could not be verified. Nothing was changed."));app.append(sec);return}
 function draw(){
  if(!entries.length){slot.replaceChildren(node("p","notice","No exact OPO surveys saved in this browser."),link("Explore historical OPO surveys",route("opo-regulatory")));return}
  const data=entries.map(p=>{
   const to=verifiedOpoBookmarkRoute(p,regions,keys);
   const remove=button("Remove",()=>{try{
    removeOpoBookmark(localStorage,regions,p);entries=readOpoBookmarks(localStorage,regions);draw();status.textContent="Saved survey removed.";sec.querySelector("h2").tabIndex=-1;sec.querySelector("h2").focus()
   }catch{status.textContent="The bookmark could not be removed; storage was not cleared."}},"secondary compact");
   remove.setAttribute("aria-label","Remove saved OPO survey "+p.event+" for "+p.ccn);
   return [to?link("Open exact survey "+p.event,to):node("span","small","Exact saved survey unavailable; no replacement used"),p.ccn,p.state,p.date,remove]
  });
  const box=table(["Open evidence","Reported OPO CCN","Reported jurisdiction","Survey date","Action"],data);
  box.setAttribute("role","region");box.setAttribute("aria-label","Saved exact OPO surveys");box.tabIndex=0;slot.replaceChildren(box)
 }
 app.append(sec);
 if(!entries.length){draw();return}
 slot.append(node("p","loading","Verifying the saved survey keys against the current published source…"));
 try{
  const {rows}=await opoIndex(signal);if(epoch!==serial||signal.aborted)return;
  for(const x of rows){const p=opoSurveyRowRef(x);if(p)keys.add(opoBookmarkKey(p))}
  draw()
 }catch{if(epoch===serial&&!signal.aborted){status.textContent="Published OPO source unavailable. No substitute evidence opened.";draw()}}
}
function opoLimit(){return node("p","small","Historical OPO survey observations; source-scoped event keys are not distinct nationwide inspections. Memo rows are not citations. Survey dates are not correction dates. Exact same-state iQIES type 13 registry candidates in Q3 2026 are historical associations, not confirmed physical properties or current compliance. No names, addresses, narratives or correction plans were retained.")}
function opoSummary(rows){const ev=new Set(rows.map(opoEvent)),tagged=new Set(rows.filter(x=>x[5]==="nonmemo_tag").map(opoEvent));return {observations:rows.length,providers:new Set(rows.map(x=>x[1])).size,events:ev.size,tagged:tagged.size,untagged:ev.size-tagged.size,memo:rows.filter(x=>x[5]==="memo").length,nonmemo:rows.filter(x=>x[5]==="nonmemo_tag").length}}
async function opoIndex(signal){
 const m=await exact("cms-qcor-opo/manifest.json",opoPin,signal),s=m.summary,p=m.shards.observations;
 need(m.format_version===1&&m.source.source_id==="FS-021"&&m.source.source_key==="cms-qcor-opo-2567"&&m.source.source_sha256===opoSource&&m.source.certification_manifest_sha256===certificationPin&&m.source.certification_period==="2026-07-01/2026-09-30"&&m.source.linkage_qualification_run===46799119395&&m.source.publisher_edition_date===null&&JSON.stringify(m.source.fields)===JSON.stringify(opoFields)&&exactObjectKeys(m.shards,["observations"])&&p.rows===917&&p.bytes===150715&&p.sha256==="b7213eccf433f5b797aa43ec6d8fbde4625010e951a05b7302dfa3c77f46fc31","OPO edition mismatch");
 const sh=await exact("cms-qcor-opo/shards/observations.json",p.sha256,signal);
 need(exactObjectKeys(sh,["format_version","rows","source_sha256"])&&sh.format_version===1&&sh.source_sha256===opoSource&&Array.isArray(sh.rows)&&sh.rows.length===917,"OPO shard mismatch");
 const associations=new Map(),ordinals=new Set(),states={};
 for(const [i,x] of sh.rows.entries()){
  need(Array.isArray(x)&&x.length===9&&x[0]===i+2&&opoProvider(x[1])&&typeof x[2]==="string"&&x[2].length<=32&&/^[A-Z0-9]+(?:-[A-Z0-9]+)*$/.test(x[2])&&fiscalDate(x[3])&&(x[4]===null||typeof x[4]==="string"&&/^[A-Z][0-9]{4}$/.test(x[4]))&&Object.hasOwn(opoKinds,x[5])&&(x[5]!=="nonmemo_tag"||x[4]!==null&&!/^[A-Z]0000$/.test(x[4]))&&baseline.manifest.jurisdictions.includes(x[6])&&x[7]==="qualified_postal_code"&&Number.isSafeInteger(x[8])&&x[8]>0&&x[8]<=certificationSources.iqies[2],"OPO observation mismatch");
  const association=JSON.stringify([x[6],x[8]]);need(!associations.has(x[1])||associations.get(x[1])===association,"OPO ambiguous historical association");associations.set(x[1],association);ordinals.add(x[8]);states[x[6]]=(states[x[6]]||0)+1;
 }
 const a=opoSummary(sh.rows),dates=sh.rows.map(x=>x[3]).sort();
 need(a.observations===s.source_observations&&a.providers===s.distinct_provider_keys&&a.events===s.distinct_survey_event_keys&&a.tagged===s.events_with_nonmemo_tag&&a.untagged===s.events_without_nonmemo_tag&&a.memo===s.row_kinds.memo&&a.nonmemo===s.row_kinds.nonmemo_tag&&a.observations===917&&a.providers===58&&a.events===263&&a.tagged===154&&a.untagged===109&&a.memo===342&&a.nonmemo===575&&ordinals.size===58&&s.distinct_registry_candidate_ordinals===58&&exactObjectKeys(states,Object.keys(s.reported_state_counts))&&Object.keys(states).every(k=>states[k]===s.reported_state_counts[k])&&dates[0]===s.survey_date_min&&dates.at(-1)===s.survey_date_max&&s.confirmed_property_links===0&&s.names_addresses_narratives_retained===0,"OPO population mismatch");
 return {m,rows:sh.rows}
}
function renderOpo(sec,m,rows,p={}){
 const registry=!!p.registry,st=p.state||"all",survey=p.exactSurvey;
 const from=field("Survey date from","opo_from",""),to=field("Survey date through","opo_to","");from.querySelector("input").type="date";to.querySelector("input").type="date";
 const f=add(node("form","filterbar"),field("Exact CCN, event ID, tag or source row","opo_q",p.ccn||""),field("Reported jurisdiction","opo_state",st,[["all","All jurisdictions"],...Object.keys(m.summary.reported_state_counts).map(x=>[x,x])]),field("Retained row kind","opo_kind","all",[["all","All observations"],...Object.entries(opoKinds)]),from,to,node("button",null,"Apply OPO filters"));
 const detail=node("div","panel");detail.id="opo-results";detail.setAttribute("aria-live","polite");let page=1;
 function draw(){
  const v=new FormData(f),q=String(v.get("opo_q")||"").trim().toUpperCase(),state=v.get("opo_state"),kind=v.get("opo_kind"),lo=v.get("opo_from"),hi=v.get("opo_to");
  if(lo&&hi&&lo>hi){detail.replaceChildren(node("p","notice","Start date must not follow end date."));return}
  const matches=rows.filter(x=>(!q||[String(x[0]),x[1],x[2],x[4]].includes(q))&&(state==="all"||x[6]===state)&&(kind==="all"||x[5]===kind)&&(!lo||x[3]>=lo)&&(!hi||x[3]<=hi));
  const a=opoSummary(matches),out=button("Export matching OPO observations",()=>csv("facilitysignal-opo-surveys.csv",[["source_id","source_sha256","source_capture",...opoFields],...matches.map(x=>["FS-021",opoSource,m.source.source_capture,...x])]),"secondary");out.disabled=!matches.length;
  const max=Math.max(1,Math.ceil(matches.length/25));page=Math.max(1,Math.min(max,page));const pager=add(node("div","pager"),node("span","page-count","Page "+page+" of "+max));if(page>1)pager.append(button("Previous",()=>{page--;draw()},"secondary"));if(page<max)pager.append(button("Next",()=>{page++;draw()},"secondary"));
  const records=matches.slice((page-1)*25,page*25).map(x=>{
   const key=survey?null:opoSurveyRowRef(x),event=key?link(x[2],route("opo-regulatory",key)):x[2];
   if(key)event.setAttribute("aria-label","Open reported OPO survey "+key.event+" dated "+key.date);
   return [x[0],survey?x[1]:link(x[1],route("certification-registry",{registry:"iqies",key:x[1]})),x[6],event,x[3],x[4]??"Not reported",opoKinds[x[5]],x[8]]
  });
  detail.replaceChildren(node("p","notice",n(a.observations)+" matching historical OPO observations."),facts([["Source CCNs",n(a.providers)],["Source-scoped survey event keys",n(a.events)],["Event keys with non-memo tags in filtered rows",n(a.tagged)],["Other event keys in filtered rows",n(a.untagged)],["Memo rows",n(a.memo)],["Non-memo tag rows",n(a.nonmemo)]]),add(controls(),out),records.length?table(["Source row","Historical iQIES candidate","Reported state","Survey event ID","Survey date","Reported tag","Row kind","Registry source row"],records):node("p","notice","No retained OPO observations match this scope; not evidence of compliance."),pager)
 }
 f.addEventListener("submit",e=>{e.preventDefault();page=1;draw()});
 sec.replaceChildren(node("h2",null,survey?"Exact reported OPO survey":opoTitle),opoLimit(),facts([["Source capture",m.source.source_capture.slice(0,10)],["Publisher edition date","Not reported"],["Retained observations in this scope",n(rows.length)],["Historical registry edition",m.source.certification_period]]));
 if(survey){
  sec.append(facts([["Reported OPO CCN",survey.ccn],["Reported jurisdiction",survey.state],["Survey event ID",survey.event],["Reported survey date",survey.date]]),add(controls(),link("Open historical iQIES registry candidate",route("certification-registry",{registry:"iqies",key:survey.ccn,return:route("opo-regulatory",survey)}),"button secondary"),link("Search this OPO’s historical observations",route("opo-regulatory",{state:survey.state,ccn:survey.ccn}),"button secondary")),opoBookmarkActions(survey,rows))
 }else{
  if(registry){
   const recent=rows.reduce((a,x)=>!a||x[3]>a[3]?x:a,null),ref=recent&&opoSurveyRowRef(recent);
   sec.append(node("p","small","Only observations matching this exact historical iQIES source identifier, type, reported state and source ordinal are included."),add(controls(),link("Search all historical OPO observations",route("opo-regulatory"),"button secondary")));
   if(p.returnSurvey)sec.append(link("Back to exact OPO survey",route("opo-regulatory",p.returnSurvey),"button secondary"));
   if(ref)sec.append(link("Open a recent OPO survey group",route("opo-regulatory",ref),"button secondary"))
  }
  sec.append(f)
 }
 sec.append(detail);if(survey)sec.append(opoTimelinePanel(p.editionRows,survey,m.source.source_capture));
 sec.append(provenance("CMS OPO 2567 structured workbook",m.source.source_url));draw();sec.dataset.ready="true"
}
function opoTimelineGroups(allRows,survey){
 const anchor=allRows.find(x=>opoSurveyMatches(x,survey));
 if(!anchor)return [];
 const groups=new Map();
 for(const x of allRows){
  if(x[6]!==survey.state||x[1]!==survey.ccn||x[8]!==anchor[8])continue;
  const ref=opoSurveyRowRef(x);if(!ref||ref.edition!==survey.edition)continue;
  const key=opoBookmarkKey(ref);
  if(!groups.has(key))groups.set(key,{ref,ordinals:[],memoRows:0,nonMemoRows:0});
  const g=groups.get(key);g.ordinals.push(x[0]);if(x[5]==="memo")g.memoRows++;else if(x[5]==="nonmemo_tag")g.nonMemoRows++
 }
 return [...groups.values()].sort((a,b)=>b.ref.date.localeCompare(a.ref.date)||a.ref.event.localeCompare(b.ref.event))
}
const opoTimelineCsvFields=["source_id","source_sha256","source_capture","reported_state","reported_ccn","reported_event_id","reported_survey_date","source_observation_count","memo_row_count","nonmemo_tag_row_count","source_ordinals","selected_exact_survey"];
function opoTimelineRows(groups,survey,capture){
 const active=opoBookmarkKey(survey);
 return groups.map(g=>["FS-021",g.ref.edition,capture,g.ref.state,g.ref.ccn,g.ref.event,g.ref.date,g.ordinals.length,g.memoRows,g.nonMemoRows,g.ordinals.join(";"),opoBookmarkKey(g.ref)===active?"yes":"no"])
}
function opoTimelinePanel(allRows,survey,capture){
 const groups=opoTimelineGroups(allRows,survey),active=opoBookmarkKey(survey);
 const sec=node("section","panel");sec.id="opo-exact-timeline";sec.setAttribute("aria-labelledby","opo-timeline-heading");
 const heading=node("h3",null,"Survey timeline for this reported OPO");heading.id="opo-timeline-heading";sec.append(heading);
 if(!groups.length){sec.append(node("p","notice","No exact survey history could be verified. No broader history was substituted."));return sec}
 sec.append(node("p","small",n(groups.length)+" retained survey groups for this reported OPO CCN and jurisdiction in the same CMS edition. Counts refer to source rows, not distinct deficiencies, corrections or current compliance."));
 const out=button("Export this OPO survey timeline",()=>csv("facilitysignal-opo-survey-timeline.csv",[opoTimelineCsvFields,...opoTimelineRows(groups,survey,capture)]),"secondary");
 const count=(label,value)=>{
  const caption=node("span","opo-timeline-count-label",label);caption.setAttribute("aria-hidden","true");
  return add(node("span"),caption,node("span","opo-timeline-count-value",n(value)))
 };
 const grid=table(["Reported survey date","Exact reported survey","Source observations","Memo rows","Non-memo tag rows"],groups.map(g=>[
  g.ref.date,opoBookmarkKey(g.ref)===active?node("span",null,g.ref.event+" (current survey)"):link("Open survey "+g.ref.event,route("opo-regulatory",g.ref)),
  count("Source rows",g.ordinals.length),count("Memo rows",g.memoRows),count("Non-memo tag rows",g.nonMemoRows)
 ]));grid.setAttribute("role","region");grid.setAttribute("aria-label","Exact OPO survey timeline");grid.tabIndex=0;
 // Explicit table roles preserve structure when phone styles lay the same cells out as a grid.
 for(const [selector,role] of [["table","table"],["thead,tbody","rowgroup"],["tr","row"],["th","columnheader"],["td","cell"]]){
  for(const item of grid.querySelectorAll(selector))item.setAttribute("role",role)
 }
 for(const header of grid.querySelectorAll("th"))header.scope="col";
 sec.append(add(controls(),out),grid);return sec
}
function opoUnavailable(sec){sec.replaceChildren(node("h2",null,opoTitle),node("p","notice","Verified historical OPO observations unavailable. No compliance or property association inferred."));sec.dataset.ready="error"}
function opoSurveyInvalid(sec){sec.replaceChildren(node("h2",null,"Exact OPO survey unavailable"),node("p","notice","No retained OPO observations match this complete reported survey key and edition. No broader lookup was substituted."),link("Search all historical OPO observations",route("opo-regulatory"),"button secondary"));sec.dataset.ready="invalid"}
async function opoResearch(p,signal,epoch){
 app.append(pagehead("Discover / historical regulatory evidence","OPO survey research","Inspect qualified CMS organ procurement organization survey observations and navigate to source-native historical iQIES registry evidence."),panel("Related research",link("CMS certification registry research",route("certification-registry"),"button secondary"),link("Additional QCOR research",route("additional-regulatory"),"button secondary")));
 const sec=panel(opoTitle,node("p","loading","Checking qualified historical OPO records…"));sec.id="opo-history";app.append(sec);
 const exactSurvey=opoSurveyRef(new URLSearchParams(location.hash.slice(location.hash.indexOf("?")+1)));
 if(exactSurvey===null){opoSurveyInvalid(sec);return}
 try{
  const {m,rows}=await opoIndex(signal);if(epoch!==serial||signal.aborted)return;
  if(exactSurvey){
   const group=rows.filter(x=>opoSurveyMatches(x,exactSurvey));
   if(!group.length){opoSurveyInvalid(sec);return}
   renderOpo(sec,m,group,{exactSurvey,editionRows:rows});return
  }
  need(!p.state||Object.hasOwn(m.summary.reported_state_counts,p.state),"Invalid OPO jurisdiction");need(!p.ccn||opoProvider(p.ccn),"Invalid OPO source CCN");renderOpo(sec,m,rows,p)
 }catch(e){if(epoch===serial&&!signal.aborted)opoUnavailable(sec)}
}
async function appendRegistryOpo(registry,key,item,signal,epoch,origin){
 if(registry!=="iqies"||!item||!opoProvider(key)||String(Number(item.record[2]))!=="13")return;
 const sec=panel(opoTitle,node("p","loading","Checking historical OPO registry association…"));sec.id="opo-history";app.append(sec);
 try{const {m,rows}=await opoIndex(signal),matched=rows.filter(x=>x[1]===key);need(matched.every(x=>x[6]===item.record[1]&&x[8]===item.record[0]),"OPO historical registry association mismatch");if(epoch===serial)renderOpo(sec,m,matched,{registry:true,returnSurvey:opoSurveyRegistryReturn(origin,key,item.record[1],matched)})}catch(e){if(epoch===serial&&!signal.aborted)opoUnavailable(sec)}
}

const publicNoticePin="ba5a4841dd413564b90a82e3d41377dd16b889e58a75dfcb7430803a47ee5b9a",publicNoticeSource="2b4e8264d90ce5c9cc3a13d32b37112b68cb1d64f0316661164d40dfa323f825";
const publicNoticeTitle="Historical CMS public certification and termination notices";
const publicNoticeFields=["source_ordinal","notice_date","reported_provider_type","reported_state","qualified_action","reported_identifier_shape","association_state","registry_candidate","directory_candidate"];
const publicNoticeStates={clia_registry_candidate:"CLIA registry candidate only",conflicting_notice_context:"Conflicting notice context",missing_reported_state:"Missing reported jurisdiction",no_registry_candidate:"No registry candidate",registry_and_directory_candidate:"Registry and directory candidate",registry_candidate_without_directory:"Registry candidate without directory",registry_state_mismatch:"Registry jurisdiction mismatch",registry_type_mismatch:"Registry provider-type mismatch",unresolved_action:"Unresolved action",unresolved_identifier:"Unresolved identifier",unsupported_provider_type:"Unsupported provider type"};
const publicNoticeAssocCounts={clia_registry_candidate:145,conflicting_notice_context:11,missing_reported_state:1,no_registry_candidate:7,registry_and_directory_candidate:119,registry_candidate_without_directory:70,registry_state_mismatch:4,registry_type_mismatch:4,unresolved_action:1,unresolved_identifier:2,unsupported_provider_type:18};
function publicNoticeLimit(){return node("p","small","Historical notice observations, not effective terminations or current certification, sanctions or compliance. Exact program/state associations are source-scoped candidates, not confirmed properties. CLIA registry candidates remain separate from facility records. Unresolved identifiers and actions are not inferred. No provider names, document URLs or bodies are included.")}
async function publicNoticeIndex(signal){
 const m=await exact("cms-public-certification-notices/manifest.json",publicNoticePin,signal),s=m.summary,p=m.shards.notices;
 need(m.format_version===1&&m.source.source_id==="FS-181"&&m.source.source_key==="cms-public-certification-notices"&&m.source.source_sha256===publicNoticeSource&&m.source.certification_manifest_sha256===certificationPin&&m.source.certification_period==="2026-07-01/2026-09-30"&&m.source.linkage_qualification_run===46781077134&&JSON.stringify(m.source.fields)===JSON.stringify(publicNoticeFields)&&JSON.stringify(m.source.registry_candidate_fields)===JSON.stringify(["registry","source_ordinal","reported_identifier","reported_state"])&&JSON.stringify(m.source.directory_candidate_fields)===JSON.stringify(["directory_source","reported_state","ccn"])&&exactObjectKeys(m.shards,["notices"])&&p.rows===382&&p.bytes===103947&&p.sha256==="7e380451a8ae0c2c4927656ba9aa95ea8e967b4c13ed85fe9c12b5f559a5cfbc","Public notice edition mismatch");
 const sh=await exact("cms-public-certification-notices/shards/notices.json",p.sha256,signal);
 need(exactObjectKeys(sh,["format_version","rows","source_sha256"])&&sh.format_version===1&&sh.source_sha256===publicNoticeSource&&Array.isArray(sh.rows)&&sh.rows.length===382,"Public notice shard mismatch");
 const counts={},actions={},types={},states={},shapes={},registries={},directories={},regKeys=new Set(),dirKeys=new Set();let unknown=0;
 const bump=(o,k)=>o[k]=(o[k]||0)+1,parity=(a,b)=>exactObjectKeys(a,Object.keys(b))&&Object.keys(b).every(k=>a[k]===b[k]);
 for(const [i,x] of sh.rows.entries()){
  need(Array.isArray(x)&&x.length===9&&x[0]===i+1&&fiscalDate(x[1])&&Object.hasOwn(s.provider_type_counts,x[2])&&(x[3]===null||baseline.manifest.jurisdictions.includes(x[3]))&&(x[4]===null||Object.hasOwn(s.action_counts,x[4]))&&Object.hasOwn(s.identifier_shape_counts,x[5])&&Object.hasOwn(publicNoticeStates,x[6]),"Public notice row mismatch");
  const reg=x[7],d=x[8],associated=["clia_registry_candidate","registry_and_directory_candidate","registry_candidate_without_directory"].includes(x[6]);
  need(associated===(reg!==null)&&(x[6]==="registry_and_directory_candidate")===(d!==null),"Public notice association shape");
  if(reg!==null){
   need(Array.isArray(reg)&&reg.length===4&&Object.hasOwn(certificationSources,reg[0])&&Number.isSafeInteger(reg[1])&&reg[1]>0&&reg[1]<=certificationSources[reg[0]][2]&&certificationKey(reg[2])&&reg[3]===x[3]&&x[3]!==null&&x[4]!==null&&(reg[0]==="clia")===(x[6]==="clia_registry_candidate"),"Public notice registry candidate mismatch");
   bump(registries,reg[0]);regKeys.add(reg[0]+":"+reg[1]);
  }
  if(d!==null){
   need(Array.isArray(d)&&d.length===3&&Object.hasOwn(certificationScopes,d[0])&&certificationScopes[d[0]][0]===reg[0]&&d[1]===x[3]&&d[2]===reg[2]&&/^[A-Z0-9]{6}$/.test(d[2]),"Public notice directory candidate mismatch");
   bump(directories,d[0]);dirKeys.add(JSON.stringify(d));
  }
  bump(counts,x[6]);bump(types,x[2]);bump(states,x[3]??"missing");bump(shapes,x[5]);if(x[4]===null)unknown++;else bump(actions,x[4]);
 }
 need(parity(counts,publicNoticeAssocCounts)&&parity(counts,s.association_states)&&parity(actions,s.action_counts)&&parity(types,s.provider_type_counts)&&parity(states,s.jurisdiction_counts)&&parity(shapes,s.identifier_shape_counts)&&parity(registries,s.registry_candidate_mentions)&&parity(directories,s.directory_candidate_mentions)&&regKeys.size===313&&dirKeys.size===109&&s.distinct_registry_candidate_ordinals===313&&s.distinct_directory_candidates===109&&unknown===1&&s.unresolved_action_rows===1&&s.withheld_identifier_rows===48&&s.source_observations===382&&s.provider_names_retained===0&&s.document_downloads===0&&s.confirmed_property_links===0,"Public notice population mismatch");
 return {m,rows:sh.rows}
}
function selectPublicNoticeScope(rows,p,params){
 if(params.getAll("row").length>1||params.getAll("state").length>1||params.getAll("edition").length>1)return null;
 if(p.edition!==undefined&&(p.row===undefined||p.edition!==publicNoticeSource))return null;
 if(p.row===undefined)return rows;
 if(typeof p.row!=="string"||!/^[1-9][0-9]{0,2}$/.test(p.row))return null;
 const row=rows[Number(p.row)-1];
 return row&&String(row[0])===p.row&&(p.state===undefined||p.state===row[3])?[row]:null;
}
function noticeEditionPath(row,edition,ret){
 return route("public-notices",{row:row[0],state:row[3],edition,notice_return:ret})
}
function savedNoticeRouteOrigin(p){
 return route("compare",{records:p.records,notice_review:1,portfolio_source:p.portfolio_source,portfolio_state:p.portfolio_state})
}
function verifiedSavedNoticeReturn(raw,row){
 if(typeof raw!=="string"||!/^#compare\?[^#]{1,2048}$/.test(raw)||!Array.isArray(row?.[8]))return null;
 const q=new URLSearchParams(raw.slice("#compare?".length)),allowed=new Set(["records","notice_review","portfolio_source","portfolio_state"]);
 if([...q.keys()].some(k=>!allowed.has(k)||q.getAll(k).length!==1)||q.get("notice_review")!=="1")return null;
 const records=String(q.get("records")||"").split("|");
 if(records.length<2||records.length>4||new Set(records).size!==records.length||!records.includes(row[8].join(":")))return null;
 try{
  const have=new Set(saved().map(key));if(!records.every(k=>have.has(k)))return null;
  const origin=portfolioOrigin(Object.fromEntries(q));
  return savedNoticeRouteOrigin({records:records.join("|"),portfolio_source:origin.source,portfolio_state:origin.state})
 }catch{return null}
}
function renderPublicNotices(sec,rows,m,r=null,p={}){
 const f=add(node("form","filterbar"),field("Exact source row or qualified registry identifier","pn_q"),field("Notice year","pn_year","all",[["all","All years"],["2025","2025"],["2026","2026"]]),field("Reported jurisdiction","pn_state",p.state||"all",[["all","All jurisdictions"],["missing","Not reported"],...Object.keys(m.summary.jurisdiction_counts).filter(x=>x!=="missing").map(x=>[x,x])]),field("Qualified action","pn_action","all",[["all","All actions"],["unresolved","Unresolved action"],...Object.keys(m.summary.action_counts).map(x=>[x,x])]),field("Candidate association","pn_link","all",[["all","All association states"],...Object.entries(publicNoticeStates)]),node("button",null,"Apply legal notice filters"));
 const detail=node("div","panel");detail.id="public-notice-results";detail.setAttribute("aria-live","polite");let page=1;
 const regLink=x=>x[7]?link(certificationSources[x[7][0]][0]+" · "+x[7][2],route("certification-registry",{registry:x[7][0],key:x[7][2]})):"Identifier withheld / unresolved";
 const detailLink=x=>{const href=x[6]==="clia_registry_candidate"?noticeEditionPath(x,publicNoticeSource):route("public-notices",{row:x[0]});const a=link(String(x[0]),href);a.setAttribute("aria-label","Open CMS notice row "+x[0]);return a};
 const dirLink=x=>x[8]?link(sourceLabel(x[8][0])+" · "+x[8][2],route("facility",{source:x[8][0],state:x[8][1],ccn:x[8][2],return:route("public-notices",{row:x[0]})})):"No qualified directory candidate";
 function draw(){
  const v=new FormData(f),q=String(v.get("pn_q")||"").trim().toUpperCase(),y=v.get("pn_year"),st=v.get("pn_state"),a=v.get("pn_action"),l=v.get("pn_link");
  const matches=rows.filter(x=>(!q||String(x[0])===q||x[7]?.[2]===q)&&(y==="all"||x[1].startsWith(y+"-"))&&(st==="all"||st===(x[3]??"missing"))&&(a==="all"||a===(x[4]??"unresolved"))&&(l==="all"||l===x[6]));
  const out=button("Export matching legal notices",()=>csv("facilitysignal-public-legal-notices.csv",[["source_id","source_sha256",...publicNoticeFields],...matches.map(x=>["FS-181",publicNoticeSource,...x.slice(0,7),JSON.stringify(x[7]),JSON.stringify(x[8])])]),"secondary");out.disabled=!matches.length;
  const max=Math.max(1,Math.ceil(matches.length/25));page=Math.max(1,Math.min(max,page));const pager=add(node("div","pager"),node("span","page-count","Page "+page+" of "+max));if(page>1)pager.append(button("Previous",()=>{page--;draw()},"secondary"));if(page<max)pager.append(button("Next",()=>{page++;draw()},"secondary"));
  const show=matches.slice((page-1)*25,page*25).map(x=>[p.row?x[0]:detailLink(x),x[1],x[2],x[3]??"Not reported",x[4]??"Unresolved action",publicNoticeStates[x[6]],regLink(x),dirLink(x)]);
  detail.replaceChildren(node("p","notice",n(matches.length)+" matching historical notice observations."),add(controls(),out),show.length?table(["Source row","Notice date","Reported provider type","Reported jurisdiction","Qualified action","Association state","Registry candidate","Directory candidate"],show):node("p","notice","No notice observations match this scope; not evidence of compliance."),pager)
 }
 f.addEventListener("submit",e=>{e.preventDefault();page=1;draw()});
 sec.replaceChildren(node("h2",null,publicNoticeTitle),publicNoticeLimit(),facts([["Source capture",m.source.source_capture.slice(0,10)],["Notice observations in scope",n(rows.length)],["Registry and directory candidates",n(rows.filter(x=>x[6]==="registry_and_directory_candidate").length)],["CLIA registry-only candidates",n(rows.filter(x=>x[6]==="clia_registry_candidate").length)],["Other registry-only candidates",n(rows.filter(x=>x[6]==="registry_candidate_without_directory").length)],["Unresolved or unsupported observations",n(rows.filter(x=>x[7]===null).length)]]));
 if(r)sec.append(node("p","small","Only qualified registry-and-directory candidates matching this exact provider are included."),link("Search all historical legal notices",route("public-notices"),"button secondary"));
 if(p.row)sec.append(node("p","notice","Exact retained CMS notice row "+rows[0][0]+". The edition’s original association status is shown below."),link("View all historical legal notices",route("public-notices"),"button secondary"));
 if(p.row&&p.edition===m.source.source_sha256){const back=verifiedSavedNoticeReturn(p.notice_return,rows[0]);if(back)sec.append(link("Back to saved notice review",back,"button secondary"))}
 if(!p.row)sec.append(f);sec.append(detail,provenance("CMS public certification and termination notices",m.source.source_url));draw();sec.dataset.ready="true"
}
function cliaNoticeKey(row,item){
 if(!row||row[6]!=="clia_registry_candidate"||row[8]!==null||!Array.isArray(row[7])||
    !item||!Array.isArray(item.record)||!Array.isArray(item.directory_candidates)||item.directory_candidates.length!==0)return null;
 const [registry,ordinal,clia,state]=row[7];
 return registry==="clia"&&Number.isSafeInteger(ordinal)&&ordinal>0&&cliaSurveyKey(clia)&&
    typeof state==="string"&&/^[A-Z]{2}$/.test(state)&&row[3]===state&&item.record[0]===ordinal&&item.record[1]===state?{clia,state,ordinal}:null
}
function cliaRegistryNoticeRows(rows,key,item,source,noticeSource){
 if(!cliaSurveyKey(key)||source?.source_sha256!==certificationSources.clia[1]||
    source.period!==noticeSource?.certification_period||noticeSource?.certification_manifest_sha256!==certificationPin||
    noticeSource?.source_sha256!==publicNoticeSource)return null;
 return rows.filter(row=>cliaNoticeKey(row,item)?.clia===key)
  .sort((a,b)=>b[1].localeCompare(a[1])||a[0]-b[0])
}
async function appendRegistryCliaNotices(registry,key,item,source,signal,epoch){
 if(epoch!==serial||signal.aborted||registry!=="clia"||!item||!cliaSurveyKey(key)||!baseline.manifest.jurisdictions.includes(item.record[1]))return;
 const title="Historical legal notices for this laboratory registry record";
 const sec=panel(title,node("p","loading","Checking retained notices against the exact historical registry row…"));
 sec.id="clia-registry-notices";app.append(sec);
 const attach=(state,...children)=>{
  if(epoch!==serial||signal.aborted||!sec.isConnected)return;
  sec.replaceChildren(node("h2",null,title),
   node("p","small","Notices share this exact reported laboratory identifier, state and row in a fixed registry edition. Notice dates are not effective dates. A shared registry record does not connect a notice to a particular survey or establish current certification, correction or compliance."),...children);
  sec.dataset.ready=state
 };
 try{
  const {m,rows}=await publicNoticeIndex(signal),matched=cliaRegistryNoticeRows(rows,key,item,source,m.source);
  if(matched===null){attach("unverified",node("p","notice","The notice edition does not match this historical registry. The registry record remains available."));return}
  const origin=provenance("CMS public certification and termination notices",m.source.source_url);
  if(!matched.length){
   attach("not_found",node("p","notice","No qualified notices point to this exact record in the retained edition. This does not establish that no notices were issued."),origin);return
  }
  const fields=["notice_source_id","notice_source_sha256","notice_source_ordinal","reported_notice_date","reported_provider_type","reported_state","qualified_action","association_state","registry_source_sha256","registry_period","registry_source_ordinal","clia_identifier","evidence_path"];
  const values=matched.map(x=>["FS-181",publicNoticeSource,...x.slice(0,5),x[6],source.source_sha256,source.period,item.record[0],key,noticeEditionPath(x,publicNoticeSource)]);
  attach("true",node("p","small",n(matched.length)+" retained notice observations. Separate source rows are kept even when they describe the same laboratory."),
   add(controls(),button("Export historical laboratory notices",()=>csv("facilitysignal-clia-"+key+"-historical-notices.csv",[fields,...values]),"secondary")),
   namedTable("clia-registry-notice-chronology","Historical CMS notices for the exact laboratory registry record",["Notice date and type","Qualified action","Exact notice"],
    matched.map(x=>[add(node("div"),node("time",null,x[1]),node("small",null,x[2])),x[4]??"Unresolved action",link("Open CMS notice row "+x[0],noticeEditionPath(x,publicNoticeSource))])),
   origin)
 }catch(e){attach("error",node("p","notice","Verified historical notices are unavailable. The separate registry record remains available."))}
}
function cliaNoticeGroups(rows,key){
 const groups=new Map();
 for(const row of rows){
  if(row[1]!==key.clia||row[6]!==key.state)continue;
  const ref=cliaExactRowRef(row);
  if(!ref)continue;
  const id=JSON.stringify([ref.event,ref.date]);if(!groups.has(id))groups.set(id,{ref,rows:[]});
  groups.get(id).rows.push(row)
 }
 return [...groups.values()].filter(g=>g.rows.every(x=>cliaExactMatches(x,g.ref)&&x[8]==="clia_registry_candidate"&&x[9]===key.ordinal))
   .sort((a,b)=>b.ref.date.localeCompare(a.ref.date)||a.ref.event.localeCompare(b.ref.event))
}
async function appendCliaNoticeSurveys(app,notice,signal,epoch){
 const sec=panel("Historical surveys for this laboratory registry record",node("p","loading","Checking the exact historical registry record and retained survey groups…"));
 sec.id="clia-notice-surveys";app.append(sec);
 const attach=(status,...children)=>{
  if(epoch!==serial||signal.aborted)return;
  sec.replaceChildren(node("h2",null,"Historical surveys for this laboratory registry record"),
    node("p","small","Both sources point to the same record in a fixed historical registry edition. This does not link a notice to a particular survey or establish current certification, correction, compliance, or a facility or property match."),...children);
  sec.dataset.ready=status
 };
 try{
  const [,ordinal,clia,state]=notice[7];
  const {item,source}=await loadCertification("clia",clia,signal);
  const key=cliaNoticeKey(notice,item);
  if(epoch!==serial||signal.aborted)return;
  if(!key||source.source_sha256!==certificationSources.clia[1]||source.period!=="2026-07-01/2026-09-30"){
   attach("unverified",node("p","notice","The notice’s historical registry pointer could not be verified. The original notice remains available above."));return
  }
  const m=await cliaSurveyManifest(signal);
  const rows=Object.hasOwn(m.shards,state)?await cliaSurveyShard(m,state,signal):[];
  const groups=cliaNoticeGroups(rows,key);
  const related=link("Open exact historical laboratory registry record",route("certification-registry",{registry:"clia",key:clia,edition:source.source_sha256,ordinal:String(ordinal),state}),"button secondary");
  if(!groups.length){
   attach("not_found",node("p","notice","No qualifying survey groups in the retained survey edition. This is not evidence that no surveys occurred."),related);return
  }
  const fields=["notice_source_id","notice_source_sha256","notice_source_ordinal","registry_period","registry_source_sha256","registry_source_ordinal","reported_state","clia_identifier","survey_source_id","survey_source_key","survey_source_sha256","reported_survey_date","survey_event","retained_group_observations","evidence_path"];
  const values=groups.map(({ref,rows})=>["FS-181",publicNoticeSource,notice[0],source.period,source.source_sha256,ordinal,state,clia,m.source.source_id,m.source.source_key,ref.edition,ref.date,ref.event,rows.length,route("clia-regulatory",ref)]);
  const actions=add(controls(),related,button("Export historical laboratory survey groups",()=>csv("facilitysignal-clia-notice-"+notice[0]+"-surveys.csv",[fields,...values]),"secondary"));
  attach("true",node("p","small",n(groups.length)+" exact survey keys share this registry record; these are not distinct inspection counts."),actions,
    namedTable("clia-notice-survey-groups","Retained survey groups for the exact historical laboratory registry record",["Reported survey date","Source-scoped event","Retained observations","Exact evidence"],groups.map(({ref,rows})=>[ref.date,ref.event,n(rows.length),link("Open "+ref.event+" · "+ref.date,route("clia-regulatory",ref))])),
    provenance("CMS historical CLIA survey source",m.source.source_url))
 }catch(e){attach("error",node("p","notice","Verified historical survey evidence is unavailable. The original notice remains available above."))}
}
function publicNoticeUnavailable(sec){sec.replaceChildren(node("h2",null,publicNoticeTitle),node("p","notice","Verified historical legal notices unavailable. No certification or compliance status inferred."));sec.dataset.ready="error"}
async function publicNoticeResearch(p,signal,epoch){
 app.append(pagehead("Discover / historical regulatory notices","CMS legal notice research","Search qualified historical notices separately from the certification registry. Notice dates are not effective termination dates."),panel("Related research",link("CMS certification registry research",route("certification-registry"),"button secondary")));
 const sec=panel(publicNoticeTitle,node("p","loading","Checking qualified historical notices…"));sec.id="public-notice-history";app.append(sec);
 try{
  const {m,rows}=await publicNoticeIndex(signal);if(epoch!==serial||signal.aborted)return;
  const query=new URLSearchParams(location.hash.slice(1).split("?").slice(1).join("?")),scoped=selectPublicNoticeScope(rows,p,query);
  if(scoped===null||p.state&&!Object.hasOwn(m.summary.jurisdiction_counts,p.state)){
   sec.replaceChildren(node("h2",null,publicNoticeTitle),node("p","notice",p.edition!==undefined&&p.edition!==m.source.source_sha256?"This link points to a different CMS notice edition. Row numbers are edition-specific.":"This link does not identify one retained CMS notice row or a valid jurisdiction."),link("View all historical legal notices",route("public-notices"),"button secondary"));sec.dataset.ready="invalid";return
  }
  renderPublicNotices(sec,scoped,m,null,query.getAll("notice_return").length>1?{...p,notice_return:undefined}:p);
  if(p.row&&p.edition===publicNoticeSource&&p.state===scoped[0]?.[3]&&scoped[0]?.[6]==="clia_registry_candidate")await appendCliaNoticeSurveys(app,scoped[0],signal,epoch);
 }catch(e){if(epoch===serial&&!signal.aborted)publicNoticeUnavailable(sec)}
}
async function appendPublicNotices(r,signal,epoch){
 const sec=panel(publicNoticeTitle,node("p","loading","Checking qualified historical notices…"));sec.id="public-notice-history";app.append(sec);
 try{const {m,rows}=await publicNoticeIndex(signal),matched=rows.filter(x=>x[8]&&x[8][0]===r.source&&x[8][1]===r.state&&x[8][2]===r.ccn);
 if(matched.length){const {item}=await loadCertification(matched[0][7][0],r.ccn,signal);need(item&&item.directory_candidates.length===1&&item.directory_candidates[0][0]===r.source&&item.directory_candidates[0][1]===r.state&&matched.every(x=>x[7][0]===matched[0][7][0]&&x[7][1]===item.record[0]&&x[7][3]===item.record[1]),"Public notice dossier registry mismatch")}
 if(epoch===serial)renderPublicNotices(sec,matched,m,r)}catch(e){if(epoch===serial&&!signal.aborted)publicNoticeUnavailable(sec)}
}


/* R07: bounded hospital timeline. Source observations remain separate, not unique events.
   The existing qualified loaders enforce pins, field domains and candidate relationships. */
const hospitalNoticeTimelineKind="Historical legal notice";
const hospitalNoticeTimelineSource="cms-legal-notice";
const hospitalNoticeTimelineLabel="CMS historical legal notices";
const hospitalTimelineKinds=["Survey memo","Deficiency-tag observation","EMTALA finding observation","Enforcement action"];
function hospitalTimelineState(p,providerSource){
 const sources=["all","hospital-qcor","emtala-qcor","hpt-enforcement",...(providerSource==="hospital"?["cah-enriched",hospitalNoticeTimelineSource]:[])];
 const choose=(k,opts)=>p[k]===undefined||p[k]===""?"all":opts.includes(p[k])?p[k]:null;
 const source=choose("timeline_source",sources),kind=choose("timeline_kind",["all",...hospitalTimelineKinds,...(providerSource==="hospital"?[hospitalNoticeTimelineKind]:[])]),dates=choose("timeline_dates",["all","known","unknown"]);
 const from=p.timeline_from||"",to=p.timeline_to||"",q=String(p.timeline_q||"").trim().slice(0,100);
 const page=/^[1-9][0-9]{0,7}$/.test(p.timeline_page||"")?Number(p.timeline_page):1;
 const error=!source||!kind||!dates?"No supported timeline filter matches this link. Apply valid filters to continue.":(from&&!fiscalDate(from))||(to&&!fiscalDate(to))||(from&&to&&from>to)?"Enter a valid observation date range.":"";
 return {source:source||"all",kind:kind||"all",dates:dates||"all",from,to,q,page,error}
}
function hospitalTimelineRouteState(a){
 return {timeline_source:a.source==="all"?"":a.source,timeline_kind:a.kind==="all"?"":a.kind,timeline_dates:a.dates==="all"?"":a.dates,timeline_from:a.from,timeline_to:a.to,timeline_q:a.q,timeline_page:a.page===1?"":a.page,timeline_focus:1}
}
async function appendHospitalObservationTimeline(r,signal,epoch,initial={}){
 if(!hospitalQcorCategories.includes(r.source))return;
 const title="Hospital regulatory observation timeline",sec=panel(title,node("p","loading","Checking qualified source observations…"));sec.id="hospital-observation-timeline";app.append(sec);
 const sourceSpecs=[
  {id:"hospital-qcor",label:"Hospital QCOR",sha:hospitalQcorSource,link:route("hospital-regulatory",{state:r.state,ccn:r.ccn}),note:"Memo and tag rows; source-scoped survey keys only.",async load(){
   const {record}=await hospitalQcor(r.ccn,r.state,signal);
   if(!record)return {rows:[],status:"No matching source key"};
   if(record.directory_sources.length!==1||record.directory_sources[0]!==r.source)return {rows:[],status:"Unresolved association; source-native only"};
   return {rows:record.rows.map(x=>({ordinal:x[0],date:fiscalDate(x[2])?x[2]:null,raw:x[2],kind:x[7]==="memo"?"Survey memo":"Deficiency-tag observation",reference:x[1],detail:x[4],association:"One exact CCN/state directory candidate",overlap:"May overlap other survey sources"})),status:"Qualified historical candidate"}
  }},
  {id:"emtala-qcor",label:"EMTALA QCOR",sha:emtalaSource,link:route("emtala-regulatory",{state:r.state,ccn:r.ccn}),note:"All retained structured finding keys overlap hospital QCOR; not additional findings.",async load(){
   const {record}=await loadEmtala(r.ccn,r.state,signal);
   if(!record)return {rows:[],status:"No matching source key"};
   if(record.directory_sources.length!==1||record.directory_sources[0]!==r.source)return {rows:[],status:"Unresolved association; source-native only"};
   return {rows:record.rows.map(x=>({ordinal:x[0],date:fiscalDate(x[2])?x[2]:null,raw:x[2],kind:"EMTALA finding observation",reference:x[1],detail:x[4],association:"One exact CCN/state directory candidate",overlap:"Exact structured finding key also in hospital QCOR",href:fiscalDate(x[2])?emtalaExactPath(r.ccn,r.state,x):null})),status:"Qualified overlapping historical candidate"}
  }},
  {id:"hpt-enforcement",label:"Price transparency enforcement",sha:hptSource,link:route("hpt-enforcement",{state:r.state}),note:"Historical actions; ambiguous action dates remain unnormalized.",async load(){
   const m=await hptManifest(signal),all=await hptState(r.state,m,signal),relevant=all.filter(x=>hptMatch(x,r)),matched=relevant.filter(x=>x[13].length===1);
   return {rows:matched.map(x=>({ordinal:x[0],date:fiscalDate(x[10])?x[10]:null,raw:x[8],kind:"Enforcement action",reference:x[2],detail:x[7],association:"One exact directory candidate",overlap:"Repeated actions and case IDs are not unique incidents",href:hptExactActionHref(x)})),status:relevant.length>matched.length?"Qualified candidate rows; "+n(relevant.length-matched.length)+" ambiguous rows excluded":matched.length?"Qualified historical candidate":"No matching qualified candidate"}
  }},
  ...(r.source==="hospital"?[{id:"cah-enriched",label:"CAH enriched QCOR",sha:cahSource,link:route("cah-regulatory",{state:r.state,ccn:r.ccn}),note:"Enriched CAH edition only; the exactly overlapping reduced edition is not added.",async load(){
   const m=await cahManifest(signal),all=Object.hasOwn(m.shards,r.state)?await cahLoadRows(m,[r.state],signal):[],matched=all.filter(x=>x[1]===r.ccn&&x[4]===r.state&&x[12]==="one_exact_ccn_state_candidate"&&x[13]===r.state);
   return {rows:matched.map(x=>({ordinal:x[0],date:x[3],raw:x[3],kind:x[11]==="memo"?"Survey memo":"Deficiency-tag observation",reference:x[2],detail:x[8],association:"Exact historical CCN/state candidate",overlap:"Prior reduced CAH edition excluded; cross-source uniqueness not established"})),status:matched.length?"Qualified historical candidate":"No matching qualified candidate"}
  }},{id:hospitalNoticeTimelineSource,label:hospitalNoticeTimelineLabel,sha:publicNoticeSource,link:route("public-notices",{state:r.state}),note:"Historical notice dates are not effective terminations; rescissions remain distinct.",async load(){
   const scope=await loadHospitalNoticeEvidence(r,signal);
   if(scope.state==="source_unavailable")throw Error("Historical legal notice source unavailable");
   if(scope.state==="registry_unverified")return {rows:[],status:"Unresolved association; source-native only"};
   const rows=scope.rows.map(x=>({ordinal:x[0],date:x[1],raw:x[1],kind:hospitalNoticeTimelineKind,
    reference:String(x[0]),detail:x[4],association:"One verified historical registry and exact typed directory candidate",
    overlap:"Separate notice source; no link to a QCOR survey or effective termination",href:noticeEditionPath(x,scope.manifest.source.source_sha256)}));
   return {rows,status:rows.length?"Qualified historical candidate":"No matching qualified candidate"}
  }}]:[])
 ];
 const resolved=await Promise.allSettled(sourceSpecs.map(s=>s.load()));if(epoch!==serial||signal.aborted)return;
 const observations=[],coverage=[];
 for(let i=0;i<sourceSpecs.length;i++){
  const spec=sourceSpecs[i],result=resolved[i];
  if(result.status==="rejected"){coverage.push([spec.label,"Unavailable",null,spec.note]);continue}
  const {rows,status}=result.value;coverage.push([spec.label,status,rows.length,spec.note]);
  for(const x of rows)observations.push({...x,source:spec.id,label:spec.label,sha:spec.sha,href:x.href??spec.link})
 }
 // No summed unique-event count. Stable source ordinal preserves repeated source rows.
 observations.sort((a,b)=>(b.date||"").localeCompare(a.date||"")||a.source.localeCompare(b.source)||a.ordinal-b.ordinal);
 let state=hospitalTimelineState(initial,r.source);
 const from=field("Observation date from","timeline_from",state.from),to=field("Observation date through","timeline_to",state.to);from.querySelector("input").type="date";to.querySelector("input").type="date";
 const form=add(node("form","filterbar"),field("Timeline source","timeline_source",state.source,[["all","All supported sources"],...sourceSpecs.map(s=>[s.id,s.label])]),field("Observation type","timeline_kind",state.kind,[["all","All observation types"],...hospitalTimelineKinds.map(k=>[k,k]),...(r.source==="hospital"?[[hospitalNoticeTimelineKind,hospitalNoticeTimelineKind]]:[])]),field("Date qualification","timeline_dates",state.dates,[["all","All dates"],["known","Qualified dates"],["unknown","Unnormalized / missing dates"]]),from,to,field("Search source reference, row or detail","timeline_q",state.q),node("button",null,"Apply timeline filters"));
 const results=node("div","panel");results.id="hospital-timeline-results";results.setAttribute("aria-live","polite");
 function draw(){
  if(state.error){results.replaceChildren(node("p","notice",state.error));return}
  const {source,kind,dates,from:lo,to:hi}=state,q=state.q.toLocaleLowerCase("en-US");
  const matches=observations.filter(x=>(source==="all"||x.source===source)&&(kind==="all"||x.kind===kind)&&(dates==="all"||(dates==="known"?!!x.date:!x.date))&&(!lo||x.date&&x.date>=lo)&&(!hi||x.date&&x.date<=hi)&&(!q||[x.ordinal,x.reference,x.detail,x.raw].some(v=>v!==null&&v!==undefined&&String(v).toLocaleLowerCase("en-US").includes(q))));
  const pages=Math.max(1,Math.ceil(matches.length/25));state.page=Math.min(state.page,pages);const page=state.page;
  const out=button("Export matching timeline observations",()=>csv("facilitysignal-hospital-timeline-"+r.state+"-"+r.ccn+".csv",[["provider_source","reported_state","provider_ccn","source_key","source_sha256","source_ordinal","qualified_date","raw_date","observation_type","source_reference","source_detail","association","overlap_scope"],...matches.map(x=>[r.source,r.state,r.ccn,x.source,x.sha,x.ordinal,x.date,x.raw,x.kind,x.reference,x.detail,x.association,x.overlap])]),"secondary");out.disabled=!matches.length;
  const pager=add(node("div","pager"),node("span","page-count","Page "+page+" of "+pages));if(page>1)pager.append(button("Previous",()=>{state.page--;applyState()},"secondary"));if(page<pages)pager.append(button("Next",()=>{state.page++;applyState()},"secondary"));
  const perSource=sourceSpecs.map((s,i)=>[s.label,coverage[i][2]===null?"Unavailable":coverage[i][1].startsWith("Unresolved association")?"Unresolved association":n(matches.filter(x=>x.source===s.id).length)]);
  results.replaceChildren(node("p","small","Matching source observations by family; overlapping rows are not additive unique events."),facts(perSource),add(controls(),out),matches.length?table(["Qualified date","Raw date","Source","Source row","Observation type","Source reference","Reported detail","Association","Overlap scope"],matches.slice((page-1)*25,page*25).map(x=>[x.date??"Unnormalized / missing",x.raw,link(x.label,x.href),x.source==="hospital-qcor"?link(String(x.ordinal),route("hospital-finding",{ccn:r.ccn,state:r.state,ordinal:x.ordinal,source:r.source,...hospitalTimelineRouteState(state)})):x.source===hospitalNoticeTimelineSource?link(String(x.ordinal),x.href):x.ordinal,x.kind,x.reference,x.detail,x.association,x.overlap])):node("p","notice","No retained observations match these filters. Missing observations are not evidence of compliance."),pager)
 }
 function applyState(){
  draw();const {view,p}=parse();
  if(state.error||epoch!==serial||signal.aborted||view!=="facility"||p.source!==r.source||p.state!==r.state||p.ccn!==r.ccn)return;
  const next=route("facility",{...p,...hospitalTimelineRouteState(state)});
  if(next!==location.hash)history.pushState(null,"",next);
 }
 form.addEventListener("submit",e=>{e.preventDefault();state=hospitalTimelineState(Object.fromEntries(new FormData(form)),r.source);applyState()});
 sec.replaceChildren(node("h2",null,title),node("p","small","Bounded historical observation timeline: hospital QCOR, EMTALA, price transparency enforcement, enriched CAH and CMS legal notices where applicable. These are source observations, not a deduplicated event register or current compliance assessment. No confirmed property identity. Other regulatory and registry sources remain in their separate dossiers; date-range filters exclude unnormalized dates."),table(["Source family","Coverage status","Retained candidate observations","Source limitations"],coverage),form,results);draw();sec.dataset.ready="true";
}


/* CMS Hospital General Information: exact provider rows, not inferred quality.
   All 37 permitted original literals and source definitions remain available. */
const hospitalGeneralPin={manifest:"f6f2d93bd0e8d22a595f2b0acd032df26050e8da897918a8c1af63c910bf0801",source:"ff2a82a7149975fb86348e7f901aa3bcd9f3701e8b0ecd0ab34702df193ff559",release:"2026-11-12",literal:"f308ce8db78db3d8cb215473e3e74a5a08ffd544540e70af7b7b8e40fc528dea"};
const hospitalGeneralRoot="cms-hospital-general/";
const generalRating=x=>x[3][11].trim();
const generalValue=v=>v===""?"Not reported (blank)":v;
const generalRatings=["1","2","3","4","5","Not Available"];
async function hospitalGeneralManifest(signal){
 const m=await exact(hospitalGeneralRoot+"manifest.json",hospitalGeneralPin.manifest,signal);
 need(m.format_version===1&&m.source.catalog_id==="xubh-q36u"&&m.source.source_sha256===hospitalGeneralPin.source&&m.source.release===hospitalGeneralPin.release&&m.source.directory_sha256===sourcePins.hospital[3]&&m.source.fields.length===37&&m.source.fields.every((f,i)=>f.ordinal===(i<7?i+1:i+2)&&typeof f.field==="string"&&typeof f.meaning==="string"&&typeof f.unit==="string")&&m.source.fields[11].field==="Hospital overall rating"&&m.summary.source_rows===5435&&m.summary.public_fields===37&&m.summary.exact_directory_source_keys===5435&&m.summary.unmatched_source_keys===0&&m.summary.projected_rows_sha256===hospitalGeneralPin.literal&&Object.keys(m.shards).length===56&&Object.keys(m.shards).every(s=>baseline.manifest.jurisdictions.includes(s))&&Object.values(m.shards).reduce((a,x)=>a+x.rows,0)===5435,"Hospital general manifest mismatch");
 return m
}
async function hospitalGeneralState(m,state,signal,dirs){
 const p=m.shards[state];need(p&&Number.isInteger(p.rows)&&p.rows>0,"Unknown hospital jurisdiction");
 const d=await exact(hospitalGeneralRoot+"shards/"+state+".json",p.sha256,signal),expected=new Set(dirs.filter(x=>x.state===state).map(x=>x.ccn)),seen=new Set(),ordinals=new Set();
 need(d.format_version===1&&d.source_sha256===hospitalGeneralPin.source&&d.state===state&&Array.isArray(d.rows)&&d.rows.length===p.rows&&expected.size===p.rows,"Hospital general jurisdiction mismatch");
 for(const row of d.rows){need(Array.isArray(row)&&row.length===4&&Number.isInteger(row[0])&&row[0]>0&&row[0]<=5435&&!ordinals.has(row[0])&&expected.has(row[1])&&!seen.has(row[1])&&row[2]===state&&Array.isArray(row[3])&&row[3].length===37&&row[3].every(v=>typeof v==="string")&&generalRatings.includes(generalRating(row)),"Hospital general provider/field mismatch");seen.add(row[1]);ordinals.add(row[0])}
 return d.rows
}
async function hospitalGeneralRows(m,state,signal,dirs){
 const states=state?[state]:Object.keys(m.shards).sort(),rows=[];
 for(let i=0;i<states.length;i+=8){const batch=await Promise.all(states.slice(i,i+8).map(s=>hospitalGeneralState(m,s,signal,dirs)));rows.push(...batch.flat())}
 need(new Set(rows.map(x=>x[0])).size===rows.length,"Duplicate hospital general source row");
 if(!state){need(rows.length===5435&&generalRatings.every(r=>rows.filter(x=>generalRating(x)===r).length===m.summary.official_rating_literal_counts[r]),"National hospital general population mismatch")}
 return rows
}
function exportHospitalGeneral(m,rows,name){
 csv(name,[["Source edition","Source SHA-256","Source ordinal","Normalized CMS certification number","Reported state key",...m.source.fields.map(f=>f.field)],...rows.map(x=>[hospitalGeneralPin.release,hospitalGeneralPin.source,x[0],x[1],x[2],...x[3]])])
}
function hospitalGeneralScope(){
 return node("p","small","Official CMS Hospital General Information, November 12, 2026 source edition. Ratings are CMS-reported quality stars, not FacilitySignal scores or current compliance. The edition date is not the measurement period. Footnote codes are preserved. The CMS edition crosswalk and measure dates are available in patient experience and reference research; group-level measurement periods are not inferred from those rows. Patient survey measures are a separate dataset. Telephone values are withheld under the existing source-use policy.")
}
async function appendHospitalGeneral(r,signal,epoch){
 if(r.source!=="hospital")return;
 const sec=panel("CMS hospital quality and general information",node("p","loading","Checking exact CMS provider fields…"));sec.id="hospital-general-information";app.append(sec);
 try{
  const m=await hospitalGeneralManifest(signal),dirs=await directory("hospital",signal),rows=await hospitalGeneralState(m,r.state,signal,dirs),x=rows.find(x=>x[1]===r.ccn);need(x,"No exact hospital general information row");if(epoch!==serial||signal.aborted)return;
  const v=x[3],rating=generalRating(x),detail=node("details"),summary=node("summary",null,"All 37 published source fields and definitions");
  const query=field("Find a source field or value","hospital_general_field"),results=node("div");results.id="hospital-general-fields";
  function draw(){const q=query.querySelector("input").value.trim().toLowerCase(),fields=m.source.fields.map((f,i)=>[f.ordinal,f.field,generalValue(v[i]),f.meaning,f.unit]).filter(row=>!q||row.some(y=>String(y).toLowerCase().includes(q)));results.replaceChildren(node("p","small",n(fields.length)+" of 37 source fields"),fields.length?table(["Source column","Original field","Published value","Definition","Units"],fields):node("p","notice","No source fields match this search."))}
  query.querySelector("input").addEventListener("input",draw);draw();detail.append(summary,query,results);
  sec.replaceChildren(node("h2",null,"CMS hospital quality and general information"),facts([["CMS overall hospital quality rating",rating==="Not Available"?"Not Available":rating+" of 5 stars"],["Source edition",m.source.release],["Hospital type",generalValue(v[7])],["Hospital ownership",generalValue(v[8])],["Emergency services",generalValue(v[9])],["Birthing-Friendly designation",generalValue(v[10])],["CMS rating footnote",generalValue(v[12])]]),hospitalGeneralScope(),add(controls(),button("Export all 37 hospital fields",()=>exportHospitalGeneral(m,[x],"facilitysignal-hospital-general-"+r.state+"-"+r.ccn+".csv"),"secondary"),link("Research hospital quality ratings",route("hospital-quality",{state:r.state}),"button secondary"),link("CMS footnote definitions",route("hospital-patient-experience",{kind:"footnote"}),"button secondary"),link("CMS measure dates",route("hospital-patient-experience",{kind:"dates"}),"button secondary")),detail);
  sec.dataset.ready="true"
 }catch(e){if(epoch!==serial||signal.aborted)return;sec.replaceChildren(node("h2",null,"CMS hospital quality and general information"),node("p","notice","Verified CMS hospital quality fields are unavailable; no rating is inferred."));sec.dataset.ready="error"}
}
async function hospitalQualityResearch(p,signal,epoch){
 const state=p.state||"",rating=p.rating||"",q=p.q||"",sort=p.sort||"name";
 need(!state||baseline.manifest.jurisdictions.includes(state),"Invalid hospital jurisdiction");
 need(!rating||generalRatings.includes(rating),"Invalid CMS rating");need(["name","rating-desc","rating-asc","state"].includes(sort)&&q.length<=100,"Invalid hospital quality filter");
 app.append(pagehead("Discover / CMS hospital quality","Research hospital quality ratings","Official source-reported overall quality stars and all qualified Hospital General Information fields."));
 const form=add(node("form","filterbar"),field("Search hospital name, CCN, or any source field","q",q),field("Jurisdiction","state",state,stateOpts()),field("CMS overall rating","rating",rating,[["","All ratings"],...generalRatings.map(x=>[x,x==="Not Available"?x:x+" stars"])]),field("Sort","sort",sort,[["name","Hospital name"],["rating-desc","Highest reported rating"],["rating-asc","Lowest reported rating"],["state","Jurisdiction"]]),node("button",null,"Apply quality filters"));
 form.addEventListener("submit",e=>{e.preventDefault();set("hospital-quality",Object.fromEntries(new FormData(form)))});
 app.append(panel("Quality research filters",form,hospitalGeneralScope(),link("Reset quality filters",route("hospital-quality"),"button secondary")));
 const m=await hospitalGeneralManifest(signal),dirs=await directory("hospital",signal),all=await hospitalGeneralRows(m,state,signal,dirs);if(epoch!==serial||signal.aborted)return;
 const by=new Map(dirs.map(r=>[r.state+":"+r.ccn,r])),query=q.trim().toLowerCase();
 const matches=all.filter(x=>(!rating||generalRating(x)===rating)&&(!query||[x[1],x[2],...x[3]].some(v=>v.toLowerCase().includes(query))));
 const name=(a,b)=>a[3][1].localeCompare(b[3][1])||a[2].localeCompare(b[2])||a[1].localeCompare(b[1]);
 const val=x=>generalRating(x)==="Not Available"?null:Number(generalRating(x));
 matches.sort((a,b)=>sort==="name"?name(a,b):sort==="state"?a[2].localeCompare(b[2])||name(a,b):val(a)===null?val(b)===null?name(a,b):1:val(b)===null?-1:(sort==="rating-desc"?val(b)-val(a):val(a)-val(b))||name(a,b));
 const pages=Math.max(1,Math.ceil(matches.length/25)),page=Math.max(1,Math.min(pages,/^\d{1,5}$/.test(p.page||"")?Number(p.page):1)),subset=matches.slice((page-1)*25,page*25),params={state,rating,q,sort};
 const out=button("Export matching hospital source rows",()=>exportHospitalGeneral(m,matches,"facilitysignal-hospital-general.csv"),"secondary");out.disabled=!matches.length;
 const pager=add(node("div","pager"),node("span","page-count","Page "+page+" of "+pages));
 if(page>1)pager.append(link("Previous",route("hospital-quality",{...params,page:page-1}),"button secondary"));if(page<pages)pager.append(link("Next",route("hospital-quality",{...params,page:page+1}),"button secondary"));
 const rows=table(["Hospital","Jurisdiction","Hospital type","Ownership","CMS overall rating","Rating footnote"],subset.map(x=>[providerLink(by.get(x[2]+":"+x[1])),x[2],generalValue(x[3][7]),generalValue(x[3][8]),generalRating(x),generalValue(x[3][12])]));
 const result=panel(n(matches.length)+" matching hospital source rows",facts(generalRatings.map(r=>[r==="Not Available"?r:r+" stars",n(matches.filter(x=>generalRating(x)===r).length)])),add(controls(),out),matches.length?rows:node("p","notice","No hospital source rows match these filters."),pager);result.id="hospital-quality-results";app.append(result)
}


/* Exact CMS HCAHPS and reference data. Source measures and benchmark grains remain separate. */
const hcahpsPin="aafe3f9e3808966de4915b0b5969538f699e85bd4a3b2a7230c07c8d5ed08dc8",hcahpsRoot="cms-hospital-reference-hcahps/",hcahpsSpecs={"dates":{"id":"4j6d-yzce","sha":"14ee2147903fec299dd1d0a73e47adb0dc381f47688bf30e81953f78b5ac5b94","fields":["Measure ID","Measure Name","Measure Start Quarter","Start Date","Measure End Quarter","End Date"],"rows":178,"providers":0},"footnote":{"id":"y9us-9xdf","sha":"5214e1468fb04c5cdeac8920f2c446cccaa65e2f6f929424cd228042a52d963e","fields":["Footnote","Footnote Text"],"rows":32,"providers":0},"hospital":{"id":"dgck-syfz","sha":"c7cc9241c9726f15a00e9e6c44b7fd72ceb16f173a515776faa0fcb50dd71069","fields":["Facility ID","Facility Name","Address","City/Town","State","ZIP Code","County/Parish","HCAHPS Measure ID","HCAHPS Question","HCAHPS Answer Description","Patient Survey Star Rating","Patient Survey Star Rating Footnote","HCAHPS Answer Percent","HCAHPS Answer Percent Footnote","HCAHPS Linear Mean Value","Number of Completed Surveys","Number of Completed Surveys Footnote","Survey Response Rate Percent","Survey Response Rate Percent Footnote","Start Date","End Date"],"rows":512209,"providers":4787},"national":{"id":"99ue-w85f","sha":"53d699851fbabd2791c59ae17b4e725d42846cf44f8fb32f094d2194b43b1f73","fields":["HCAHPS Measure ID","HCAHPS Question","HCAHPS Answer Description","HCAHPS Answer Percent","Footnote","Start Date","End Date"],"rows":84,"providers":0},"state":{"id":"84jm-wiui","sha":"7e159a3109dff5a62bbd99ec7c1969c5d0c0c7358ed4167c4cdaac40ffded098","fields":["State","HCAHPS Measure ID","HCAHPS Question","HCAHPS Answer Description","HCAHPS Answer Percent","Footnote","Start Date","End Date"],"rows":4704,"providers":0}};
const hcahpsLabels={hospital:"Hospital patient experience",state:"State patient-experience benchmarks",national:"National patient-experience benchmarks",dates:"CMS measure dates",footnote:"CMS footnote definitions"};
const hcahpsScope="CMS November 12, 2026 source edition. Patient-experience records are published aggregate survey measure and response-category observations, not individual reviews. Survey counts and response rates repeat across measures: do not sum them. Reporting periods are the publisher Start Date and End Date, not the edition date. Hospital survey stars are not the overall hospital quality rating. Blank, Not Available and Not Applicable remain separate. Telephone values are withheld under the existing policy.";
async function hcahpsManifest(signal){
 const m=await exact(hcahpsRoot+"manifest.json",hcahpsPin,signal);
 need(m.format_version===1&&Object.keys(m.sources).sort().join("|")===Object.keys(hcahpsSpecs).sort().join("|")&&Object.keys(m.shards).length===60,"HCAHPS manifest scope");
 for(const [k,s] of Object.entries(hcahpsSpecs)){
  const x=m.sources[k],q=m.summary[k];
  need(x.dataset_id===s.id&&x.source_sha256===s.sha&&x.edition==="2026-11-12"&&x.fields.map(f=>f.field).join("|")===s.fields.join("|")&&q.rows===s.rows&&q.public_fields===s.fields.length&&q.distinct_exact_directory_candidates===s.providers&&Object.values(m.shards).filter(p=>p.dataset===k).reduce((a,p)=>a+p.rows,0)===s.rows,"HCAHPS source scope");
 }
 need(Object.keys(m.shards).every(k=>/^(hospital-[A-Z]{2}|(state|national|dates|footnote)-all)$/.test(k)&&m.shards[k].dataset+"-"+m.shards[k].group===k),"HCAHPS shard scope");
 return m
}
async function hcahpsRows(m,kind,group,signal,dirs=[]){
 const pin=m.shards[kind+"-"+group],spec=hcahpsSpecs[kind];need(pin&&pin.dataset===kind&&pin.group===group,"HCAHPS source shard unavailable");
 const doc=await exact(hcahpsRoot+"shards/"+kind+"-"+group+".json",pin.sha256,signal),d=doc.dictionary;
 need(doc.format_version===1&&doc.dataset===kind&&doc.group===group&&doc.source_sha256===spec.sha&&Array.isArray(d)&&d.every(v=>typeof v==="string")&&new Set(d).size===d.length&&Array.isArray(doc.rows)&&doc.rows.length===pin.rows,"HCAHPS shard contract");
 const by=new Set(dirs.filter(r=>r.state===group).map(r=>r.ccn)),used=new Set();let prev=0;
 const rows=doc.rows.map(row=>{
  need(Array.isArray(row)&&row.length===spec.fields.length+1&&Number.isSafeInteger(row[0])&&row[0]>prev&&row[0]<=spec.rows&&row.slice(1).every(i=>Number.isInteger(i)&&i>=0&&i<d.length),"HCAHPS source row");
  prev=row[0];row.slice(1).forEach(i=>used.add(i));const v=row.slice(1).map(i=>d[i]);
  if(kind==="hospital")need(v[4].trim().toUpperCase()===group&&by.has(v[0].trim().toUpperCase()),"HCAHPS provider candidate mismatch");
  return [row[0],v]
 });need(used.size===d.length,"HCAHPS unused dictionary entries");return rows
}
function hcahpsExport(kind,rows,file){
 const s=hcahpsSpecs[kind];csv(file||"facilitysignal-"+kind+"-hcahps.csv",[["Source edition","Dataset ID","Source SHA-256","Source ordinal",...s.fields],...rows.map(([o,v])=>["2026-11-12",s.id,s.sha,o,...v])])
}
function footnoteIndex(rows){
 const map=new Map();for(const [,v] of rows){const k=v[0].trim();if(!map.has(k))map.set(k,[]);map.get(k).push(v[1])}return map
}
function footnoteMeaning(raw,index){
 if(!raw.trim())return "Not reported (blank)";
 const codes=raw.trim().split(/[\s,;]+/);
 if(!codes.every(c=>/^\d+$/.test(c)))return "Unresolved source literal: "+raw;
 return codes.map(c=>{const v=index.get(c);return c+": "+(v?.length===1?v[0]:"No unique exact definition in this edition")}).join(" | ")
}
function surveyKey(v,kind){return JSON.stringify(kind==="hospital"?[v[7],v[9],v[19],v[20]]:kind==="state"?[v[1],v[3],v[6],v[7]]:[v[0],v[2],v[5],v[6]])}
function benchmarkIndex(rows,kind,state){const map=new Map();for(const [,v] of rows){if(kind==="state"&&v[0]!==state)continue;const k=surveyKey(v,kind);if(!map.has(k))map.set(k,[]);map.get(k).push(v)}return map}
function benchmarkValue(map,key,kind){const v=map.get(key);return !v?"No exact measure/period match":v.length!==1?"Ambiguous publisher match":generalValue(v[0][kind==="state"?4:3])}
async function hcahpsReferences(m,signal,state){
 const [footnotes,states,national]=await Promise.all([hcahpsRows(m,"footnote","all",signal),hcahpsRows(m,"state","all",signal),hcahpsRows(m,"national","all",signal)]);
 return {footnotes:footnoteIndex(footnotes),state:benchmarkIndex(states,"state",state),national:benchmarkIndex(national,"national",state)}
}
function hcahpsRowDetails(kind,row,refs){
 const [o,v]=row,s=hcahpsSpecs[kind],detail=add(node("section","panel"),node("h3",null,"Source record "+o),facts([["Source edition","2026-11-12"],["Dataset ID",s.id],["Source SHA-256",s.sha]]));
 const fields=s.fields.map((f,i)=>[f,generalValue(v[i]),f.includes("Footnote")&&refs?footnoteMeaning(v[i],refs.footnotes):""]);
 detail.append(table(["Original source field","Published value","Qualified footnote definition"],fields));
 if(kind==="hospital"&&refs){const k=surveyKey(v,kind);detail.append(facts([["Exact state benchmark answer percent",benchmarkValue(refs.state,k,"state")],["Exact national benchmark answer percent",benchmarkValue(refs.national,k,"national")]]),node("p","small","Benchmarks match only on exact measure ID, answer description and start/end date. No comparison is inferred when no unique match exists."))}
 return detail
}
function hcahpsTable(sec,kind,rows,options={}){
 const fields=hcahpsSpecs[kind].fields,refs=options.refs;
 const search=field("Search source measures or values","hcahps_q",options.query||""),sort=field("Sort","hcahps_sort","ordinal",[["ordinal","Publisher row order"],["measure","Measure / code"]]),form=add(node("form","filterbar"),search,sort,node("button",null,"Apply patient experience filters"));
 const results=node("div","panel");results.id=options.dossier?"hcahps-dossier-results":"hcahps-research-results";const details=node("div","hcahps-row-details panel");let page=1;
 function draw(){
  const q=search.querySelector("input").value.trim().toLowerCase(),mode=sort.querySelector("select").value,mi=fields.findIndex(f=>f==="HCAHPS Measure ID"||f==="Measure ID"||f==="Footnote");
  let matches=rows.filter(x=>!q||x[1].some(v=>v.toLowerCase().includes(q))||String(x[0])===q);
  if(mode==="measure"&&mi>=0)matches=matches.slice().sort((a,b)=>a[1][mi].localeCompare(b[1][mi])||a[0]-b[0]);
  const pages=Math.max(1,Math.ceil(matches.length/25));page=Math.min(page,pages);const subset=matches.slice((page-1)*25,page*25);
  const out=button("Export matching source records",()=>hcahpsExport(kind,matches),"secondary");out.disabled=!matches.length;
  const headers=kind==="hospital"?["Source row",...(options.dossier?[]:["Hospital"]), "Measure","Published answer","Survey stars","Answer percent","Linear mean","Reporting period","Details"]:["Source row",...fields,"Details"];
  const body=subset.map(x=>{const [o,v]=x,open=button("View source row "+o,()=>{details.replaceChildren(hcahpsRowDetails(kind,x,refs));results.append(details);details.scrollIntoView({block:"nearest"})},"secondary compact");
   if(kind!=="hospital")return [o,...v.map(generalValue),open];
   const r=options.by?.get(v[4].trim().toUpperCase()+":"+v[0].trim().toUpperCase());
   return [o,...(options.dossier?[]:[r?providerLink(r):generalValue(v[1])]),v[7],generalValue(v[9]),generalValue(v[10]),generalValue(v[12]),generalValue(v[14]),v[19]+" to "+v[20],open]
  });
  const pager=add(node("div","pager"),node("span","page-count","Page "+page+" of "+pages));
  if(page>1)pager.append(button("Previous",()=>{page--;draw()},"secondary"));if(page<pages)pager.append(button("Next",()=>{page++;draw()},"secondary"));
  results.replaceChildren(node("p","small",n(matches.length)+" matching source records of "+n(rows.length)+"."),add(controls(),out),matches.length?table(headers,body):node("p","notice","No source records match these filters."),pager);
  details.replaceChildren()
 }
 form.addEventListener("submit",e=>{e.preventDefault();page=1;draw()});sec.append(form,results);draw()
}
async function appendHospitalHcahps(r,signal,epoch){
 if(r.source!=="hospital")return;
 const sec=panel("CMS patient experience (HCAHPS)",node("p","loading","Checking published survey measures…"));sec.id="hospital-hcahps";app.append(sec);
 try{
  const m=await hcahpsManifest(signal),dirs=await directory("hospital",signal),all=await hcahpsRows(m,"hospital",r.state,signal,dirs),rows=all.filter(x=>x[1][0].trim().toUpperCase()===r.ccn),refs=await hcahpsReferences(m,signal,r.state);
  if(epoch!==serial||signal.aborted)return;
  sec.replaceChildren(node("h2",null,"CMS patient experience (HCAHPS)"),node("p","small",hcahpsScope),link("Research patient experience and CMS reference data",route("hospital-patient-experience",{kind:"hospital",state:r.state}),"button secondary"));
  const summary=rows.filter(x=>x[1][7]==="H_STAR_RATING");
  if(summary.length===1){const v=summary[0][1];sec.append(facts([["CMS patient survey summary star rating",generalValue(v[10])],["Completed surveys (summary row)",generalValue(v[15])],["Survey response rate percent (summary row)",generalValue(v[17])],["Reporting period",v[19]+" to "+v[20]],["Survey rating footnote",footnoteMeaning(v[11],refs.footnotes)]]))}
  else if(!rows.length){sec.append(node("p","notice","No matching HCAHPS source rows in this edition. No rating or patient experience result is inferred."));sec.dataset.ready="true";return}
  else sec.append(node("p","notice","No unique patient survey summary-star row. Inspect original measures below."));
  hcahpsTable(sec,"hospital",rows,{dossier:true,refs});sec.dataset.ready="true"
 }catch(e){if(epoch!==serial||signal.aborted)return;sec.replaceChildren(node("h2",null,"CMS patient experience (HCAHPS)"),node("p","notice","Verified patient-experience source unavailable; no rating is inferred."));sec.dataset.ready="error"}
}
async function hospitalHcahpsResearch(p,signal,epoch){
 const kind=p.kind||"hospital",state=p.state||"",q=p.q||"";need(Object.hasOwn(hcahpsSpecs,kind)&&(!state||baseline.manifest.jurisdictions.includes(state))&&q.length<=100,"Invalid patient experience scope");
 app.append(pagehead("Discover / CMS patient experience","Research patient experience and CMS reference data",hcahpsScope));
 const form=add(node("form","filterbar"),field("Publisher dataset","kind",kind,Object.entries(hcahpsLabels)),field("Jurisdiction","state",state,stateOpts()),node("button",null,"Open dataset"));
 form.addEventListener("submit",e=>{e.preventDefault();set("hospital-patient-experience",Object.fromEntries(new FormData(form)))});
 app.append(panel("Choose dataset",form,node("p","small","Hospital observations are served by jurisdiction to avoid downloading all 512,209 measure rows at once. State and national benchmarks and source definitions retain their separate publisher grain.")));
 const m=await hcahpsManifest(signal);if(epoch!==serial||signal.aborted)return;
 const sec=panel(hcahpsLabels[kind],facts([["Complete published source population",n(hcahpsSpecs[kind].rows)],["Source edition","2026-11-12"],["Dataset ID",hcahpsSpecs[kind].id],["Original permitted fields",hcahpsSpecs[kind].fields.length]]));app.append(sec);
 if(kind==="hospital"&&!state){sec.append(node("p","notice","Select a jurisdiction to search, inspect and export its complete hospital source rows."));return}
 const dirs=kind==="hospital"?await directory("hospital",signal):[],group=kind==="hospital"?state:"all",all=await hcahpsRows(m,kind,group,signal,dirs),refs=kind==="hospital"?await hcahpsReferences(m,signal,state):{footnotes:footnoteIndex(await hcahpsRows(m,"footnote","all",signal))};
 if(epoch!==serial||signal.aborted)return;
 const rows=kind==="state"&&state?all.filter(x=>x[1][0]===state):all,by=new Map(dirs.map(r=>[r.state+":"+r.ccn,r]));
 hcahpsTable(sec,kind,rows,{query:q,refs,by})
}


/* Source-native clinical rows. Keep the five hospital and ten benchmark grains distinct. */
const clinicalPin="d391abe9c2b7a98e6d9b6f1cc0feb711885ec1437e13db40ace36ba9bc035c97",clinicalRoot="cms-hospital-clinical/",clinicalSpecs={"complications-hospital":{"id":"ynj2-r877","sha":"3cacd2a3b81226b70c72274259a907526588ba558eec5e14fb411553babc735a","fields":["Facility ID","Facility Name","Address","City/Town","State","ZIP Code","County/Parish","Measure ID","Measure Name","Compared to National","Denominator","Score","Lower Estimate","Higher Estimate","Footnote","Start Date","End Date"],"rows":95740,"providers":4787,"literal":"a158fbb5340671186d25b181f6daf36d03c7ebcd680d427772fb13cd2de6e4e0"},"complications-national":{"id":"qqw3-t4ie","sha":"f9529529ca139f58126cafa66e21550ae323d70ecbd3dc64b0f066a7c2450cc7","fields":["Measure ID","Measure Name","National Rate","Number of Hospitals Worse","Number of Hospitals Same","Number of Hospitals Better","Number of Hospitals Too Few","Footnote","Start Date","End Date"],"rows":20,"providers":0,"literal":"b5e9fb988a0dcd72949cadd6b973b57bc94ddfee8ed19fc206555d6355f967c8"},"complications-state":{"id":"bs2r-24vh","sha":"235fafddd67c68b7fd077dcf4857ea9edbe427f078a6dbd579e7ed34ccd141aa","fields":["State","Measure ID","Measure Name","Number of Hospitals Worse","Number of Hospitals Same","Number of Hospitals Better","Number of Hospitals Too Few","Footnote","Start Date","End Date"],"rows":1120,"providers":0,"literal":"cd9ae7bf746055af64304491560b33536622a0d62f3882006675d2ab5823f5a0"},"imaging-hospital":{"id":"wkfw-kthe","sha":"00fb2c4d94aa793b3a7ab3f3ad86c3e6f8397df32c8816d4aa2366f185c95b7f","fields":["Facility ID","Facility Name","Address","City/Town","State","ZIP Code","County/Parish","Measure ID","Measure Name","Score","Footnote","Start Date","End Date"],"rows":9246,"providers":4623,"literal":"36595cacd354c39518db29df89cc7ffb6c70d63562d62289015f20943bc3cc00"},"imaging-national":{"id":"di9i-zzrc","sha":"a9bed905bca0e1eeee859ec1449e6eb5acbb6e3c98d395eecedfe05817c9bc15","fields":["Measure ID","Measure Name","Score","Footnote","Start Date","End Date"],"rows":2,"providers":0,"literal":"5d632b028ce9a35f0a47fbd7f116d9965208e287c642f7d7c93e40e1b3a52816"},"imaging-state":{"id":"if5v-4x48","sha":"1b7a1320642315f1f666c559fca0d4a7109d807df29dcfa0e4e9bd46413d516e","fields":["State","Measure ID","Measure Name","Score","Footnote","Start Date","End Date"],"rows":112,"providers":0,"literal":"0e39db9f74d4e2573c7116e6915227fe5d6a36086025fffc61b6816b53093a85"},"infections-hospital":{"id":"77hc-ibv8","sha":"586b831541f567106c438c7f72cb312786282a55fe8a98559e8d990fa8144001","fields":["Facility ID","Facility Name","Address","City/Town","State","ZIP Code","County/Parish","Measure ID","Measure Name","Compared to National","Score","Footnote","Start Date","End Date"],"rows":172332,"providers":4787,"literal":"e79797a826aab3c387ad9d5ad9d2245ce6d1755db90686d9917006478e7f998d"},"infections-national":{"id":"yd3s-jyhd","sha":"f9c710762693648a5eddc0047a9e0f39d057e826142057b61ec6637cb8d384b4","fields":["Measure ID","Measure Name","Score","Footnote","Start Date","End Date"],"rows":6,"providers":0,"literal":"a8565cbc9aff52c48c29deeb30ce741b29b765439e5b15e2e41bd681d9c78c37"},"infections-state":{"id":"k2ze-bqvw","sha":"97433a18652a22e2b7390880b8f732f5e9c1ba8fcfb9fb2259bf69bced017cd2","fields":["State","Measure ID","Measure Name","Score","Footnote","Start Date","End Date"],"rows":1008,"providers":0,"literal":"c5031540a443231fe29d85ba5b06939392cd169f954931153350457b672460f2"},"timely-hospital":{"id":"yv7e-xc69","sha":"473241c09b40010baa4b734d0b8bed540d2c275491368da5d08be4f19a019b92","fields":["Facility ID","Facility Name","Address","City/Town","State","ZIP Code","County/Parish","Condition","Measure ID","Measure Name","Score","Sample","Footnote","Start Date","End Date"],"rows":161313,"providers":4655,"literal":"0d6a5881a4b19bed942f34865b42464a85c37b4c8ad88f08ee740bb01a1e0e56"},"timely-national":{"id":"isrn-hqyy","sha":"3ff3550e2c367fa89f97fe126148a9f5d4eae066173aff426ae8f9cc225947ea","fields":["Measure ID","Measure Name","Condition","Category","Score","Footnote","Start Date","End Date"],"rows":57,"providers":0,"literal":"12016e3a49460d0f307d2f3856d10888608cc0c86ad361c0d9e6bd7a599e75a0"},"timely-state":{"id":"apyc-v239","sha":"07e6b3399ad5e53c5ee77b074a8ae49df76a917a46a636ec1aafa98c2ea8872c","fields":["State","Condition","Measure ID","Measure Name","Score","Footnote","Start Date","End Date"],"rows":2408,"providers":0,"literal":"cc56710e9ea6d2e46d102f0a7910c3ad304eb2c2a1d24d99b3bc0c6b7831701c"},"unplanned-hospital":{"id":"632h-zaca","sha":"c89470bb1fa175dbe4765c4f61609cc02d14bf321006eb2408886a8173b029d7","fields":["Facility ID","Facility Name","Address","City/Town","State","ZIP Code","County/Parish","Measure ID","Measure Name","Compared to National","Denominator","Score","Lower Estimate","Higher Estimate","Number of Patients","Number of Patients Returned","Footnote","Start Date","End Date"],"rows":67018,"providers":4787,"literal":"b8e1a308c16dc8825b39568ebe6e65e1de08df6d793d665b58e49131eccd4612"},"unplanned-national":{"id":"cvcs-xecj","sha":"fcf5beb1973e80bcb40b329694c1fcb31fb22a42aa758e2219f005268beb85c0","fields":["Measure ID","Measure Name","National Rate","Number of Hospitals Worse","Number of Hospitals Same","Number of Hospitals Better","Number of Hospitals Too Few","Footnote","Start Date","End Date","Number of Hospitals Fewer","Number of Hospitals Average","Number of Hospitals More","Number of Hospitals Too Small"],"rows":14,"providers":0,"literal":"62d2445c789c2fa968cf01b8ab13dd01cf11c45bb96445f18a37626fbaef7650"},"unplanned-state":{"id":"4gkm-5ypv","sha":"509be240641f843a859ff60d7ddd25b30ecf61e3356bff8634c91b95fabec82e","fields":["State","Measure ID","Measure Name","Number of Hospitals Worse","Number of Hospitals Same","Number of Hospitals Better","Number of Hospitals Too Few","Footnote","Start Date","End Date","Number of Hospitals Fewer","Number of Hospitals Average","Number of Hospitals More","Number of Hospitals Too Small"],"rows":784,"providers":0,"literal":"7ff17230d2e7b8e2d365ddaacbe82e42d7f2f83d9bf63664105df5bc0acd0a77"}};
const clinicalFamilies={complications:"Complications and deaths",unplanned:"Unplanned hospital visits",infections:"Healthcare-associated infections",timely:"Timely and effective care",imaging:"Outpatient imaging efficiency"};
const clinicalScope="CMS November 12, 2026 edition. Original clinical measure values, reporting dates, estimates, denominators and footnotes. These observations are not individual patient records, unique adverse events or compliance findings. Score and rate units are measure-specific; no cross-measure rankings or derived risk scores are inferred. Blank, Not Available and Not Applicable remain distinct. Telephone is withheld under the existing policy.";
const clinicalIsHospital=k=>k.endsWith("-hospital"),clinicalLabel=k=>clinicalFamilies[k.split("-")[0]]+" — "+({"hospital":"Hospital measures","state":"State benchmark","national":"National benchmark"}[k.split("-")[1]]);
const clinicalGet=(k,v,f)=>{const i=clinicalSpecs[k].fields.indexOf(f);return i<0?"":v[i]};
async function clinicalManifest(signal){
 const m=await exact(clinicalRoot+"manifest.json",clinicalPin,signal);
 need(m.format_version===1&&Object.keys(m.sources).sort().join("|")===Object.keys(clinicalSpecs).sort().join("|")&&Object.keys(m.shards).length===290,"Clinical manifest scope");
 for(const [k,s] of Object.entries(clinicalSpecs)){
  const x=m.sources[k],q=m.summary[k];need(x.dataset_id===s.id&&x.source_sha256===s.sha&&x.edition==="2026-11-12"&&x.fields.map(f=>f.field).join("|")===s.fields.join("|")&&q.rows===s.rows&&q.public_fields===s.fields.length&&q.distinct_exact_directory_candidates===s.providers&&q.literal_sha256===s.literal&&Object.values(m.shards).filter(p=>p.dataset===k).reduce((a,p)=>a+p.rows,0)===s.rows,"Clinical source scope");
 }
 need(Object.entries(m.shards).every(([k,p])=>Object.hasOwn(clinicalSpecs,p.dataset)&&k===p.dataset+"-"+p.group&&(clinicalIsHospital(p.dataset)?baseline.manifest.jurisdictions.includes(p.group):p.group==="all")),"Clinical shard scope");return m
}
async function clinicalRows(m,kind,group,signal,dirs=[]){
 const spec=clinicalSpecs[kind],p=m.shards[kind+"-"+group];if(!p&&clinicalIsHospital(kind))return [];
 need(p&&p.dataset===kind&&p.group===group,"Clinical source shard unavailable");const doc=await exact(clinicalRoot+"shards/"+kind+"-"+group+".json",p.sha256,signal),d=doc.dictionary;
 need(doc.format_version===1&&doc.dataset===kind&&doc.group===group&&doc.source_sha256===spec.sha&&Array.isArray(d)&&d.every(v=>typeof v==="string")&&new Set(d).size===d.length&&Array.isArray(doc.rows)&&doc.rows.length===p.rows,"Clinical shard contract");
 const by=new Set(dirs.filter(r=>r.state===group).map(r=>r.ccn)),used=new Set();let prev=0;
 const rows=doc.rows.map(row=>{need(Array.isArray(row)&&row.length===spec.fields.length+1&&Number.isSafeInteger(row[0])&&row[0]>prev&&row[0]<=spec.rows&&row.slice(1).every(i=>Number.isInteger(i)&&i>=0&&i<d.length),"Clinical row");prev=row[0];row.slice(1).forEach(i=>used.add(i));const v=row.slice(1).map(i=>d[i]);if(clinicalIsHospital(kind))need(clinicalGet(kind,v,"State").trim().toUpperCase()===group&&by.has(clinicalGet(kind,v,"Facility ID").trim().toUpperCase()),"Clinical provider candidate mismatch");return [row[0],v]});
 need(used.size===d.length,"Clinical unused dictionary entries");return rows
}
function clinicalExport(kind,rows){
 const s=clinicalSpecs[kind];csv("facilitysignal-"+kind+"-clinical.csv",[["Source edition","Dataset ID","Source SHA-256","Source ordinal",...s.fields],...rows.map(([o,v])=>["2026-11-12",s.id,s.sha,o,...v])])
}
async function clinicalRefs(m,kind,state,signal){
 const family=kind.split("-")[0],sk=family+"-state",nk=family+"-national",hm=await hcahpsManifest(signal);
 const [st,na,foot]=await Promise.all([clinicalRows(m,sk,"all",signal),clinicalRows(m,nk,"all",signal),hcahpsRows(hm,"footnote","all",signal)]);
 return {footnotes:footnoteIndex(foot),benchmarks:[[sk,st.filter(x=>clinicalGet(sk,x[1],"State")===state)],[nk,na]]}
}
async function clinicalFootnotes(signal){return footnoteIndex(await hcahpsRows(await hcahpsManifest(signal),"footnote","all",signal))}
function clinicalDetails(m,kind,row,refs){
 const [o,v]=row,s=clinicalSpecs[kind],source=m.sources[kind],sec=add(node("section","panel"),node("h3",null,"Clinical source record "+o),facts([["Source edition",source.edition],["Dataset ID",s.id],["Source SHA-256",s.sha],["Reporting grain",source.grain]]));
 const fields=table(["Original source field","Published value","Source field unit / semantics","Footnote definition"],source.fields.map((f,i)=>[f.field,generalValue(v[i]),f.unit,f.field==="Footnote"?footnoteMeaning(v[i],refs.footnotes):""]));
 // Preserve native table semantics and layout; expose its existing scroll container to keyboard users.
 fields.tabIndex=0;fields.setAttribute("role","region");fields.setAttribute("aria-label","Clinical original source fields");sec.append(fields);
 if(clinicalIsHospital(kind)){
  const keys=["Measure ID","Start Date","End Date"];for(const [bk,rows] of refs.benchmarks){const matched=rows.filter(x=>keys.every(f=>clinicalGet(bk,x[1],f)===clinicalGet(kind,v,f))&&(!clinicalSpecs[bk].fields.includes("Condition")||!s.fields.includes("Condition")||clinicalGet(bk,x[1],"Condition")===clinicalGet(kind,v,"Condition")));
   sec.append(panel(clinicalLabel(bk),node("p","small",matched.length?matched.length+" exact measure/period reference row(s). Values retain the publisher's benchmark grain and are not treated as directly comparable hospital scores.":"No exact measure/period reference row in this edition."),...(matched.length?[table(["Source row",...clinicalSpecs[bk].fields],matched.map(([id,vals])=>[id,...vals.map(generalValue)])),button("Export exact reference records",()=>clinicalExport(bk,matched),"secondary")]:[])))
  }
 }
 return sec
}
function clinicalTable(sec,m,kind,rows,options){
 const s=clinicalSpecs[kind],search=field("Search measures or published values","clinical_q",options.query||""),sort=field("Sort","clinical_sort","ordinal",[["ordinal","Publisher row order"],["measure","Measure ID"],["name","Measure name"]]),form=add(node("form","filterbar"),search,sort,node("button",null,"Apply clinical filters")),results=node("div","panel"),details=node("div","panel clinical-row-details");results.id=options.dossier?"clinical-dossier-results":"clinical-research-results";let page=1;
 function draw(){
  const q=search.querySelector("input").value.trim().toLowerCase(),mode=sort.querySelector("select").value;
  let match=rows.filter(x=>(!q||String(x[0])===q||x[1].some(v=>v.toLowerCase().includes(q)))&&(!options.measure||clinicalGet(kind,x[1],"Measure ID")===options.measure));
  if(mode!=="ordinal"){const key=mode==="measure"?"Measure ID":"Measure Name";match=match.slice().sort((a,b)=>clinicalGet(kind,a[1],key).localeCompare(clinicalGet(kind,b[1],key))||a[0]-b[0])}
  const pages=Math.max(1,Math.ceil(match.length/25));page=Math.min(page,pages);const subset=match.slice((page-1)*25,page*25),out=button("Export matching clinical source records",()=>clinicalExport(kind,match),"secondary");out.disabled=!match.length;
  const hospital=clinicalIsHospital(kind),short=s.fields.filter(f=>!["Facility ID","Facility Name","Address","City/Town","State","ZIP Code","County/Parish"].includes(f)),fields=hospital?short:s.fields;
  const headers=["Source row",...(hospital&&!options.dossier?["Hospital"]:[]),...fields,"Details"];
  const body=subset.map(x=>{const [o,v]=x,open=button("View clinical source row "+o,()=>{details.replaceChildren(clinicalDetails(m,kind,x,options.refs));results.append(details);details.scrollIntoView({block:"nearest"})},"secondary compact"),r=hospital?options.by?.get(clinicalGet(kind,v,"State").trim().toUpperCase()+":"+clinicalGet(kind,v,"Facility ID").trim().toUpperCase()):null;return [o,...(hospital&&!options.dossier?[r?providerLink(r):clinicalGet(kind,v,"Facility Name")]:[]),...fields.map(f=>generalValue(clinicalGet(kind,v,f))),open]});
  const pager=add(node("div","pager"),node("span","page-count","Page "+page+" of "+pages));if(page>1)pager.append(button("Previous",()=>{page--;draw()},"secondary"));if(page<pages)pager.append(button("Next",()=>{page++;draw()},"secondary"));
  results.replaceChildren(node("p","small",n(match.length)+" matching clinical source records of "+n(rows.length)+"."),add(controls(),out),match.length?table(headers,body):node("p","notice","No matching clinical source rows in this selected scope."),pager);details.replaceChildren()
 }
 form.addEventListener("submit",e=>{e.preventDefault();page=1;draw()});sec.append(form,results);draw()
}
async function appendHospitalClinical(r,signal,epoch){
 if(r.source!=="hospital")return;
 const sec=panel("CMS hospital clinical quality and outcomes",node("p","loading","Checking clinical source editions…"));sec.id="hospital-clinical";app.append(sec);
 try{
  const m=await clinicalManifest(signal),dirs=await directory("hospital",signal);if(epoch!==serial||signal.aborted)return;
  const kinds=Object.keys(clinicalFamilies).map(k=>k+"-hospital"),choice=field("Clinical measure category","clinical_category","complications-hospital",kinds.map(k=>[k,clinicalLabel(k)])),content=node("div","panel");content.id="clinical-dossier-content";let request=0;
  sec.replaceChildren(node("h2",null,"CMS hospital clinical quality and outcomes"),node("p","small",clinicalScope),link("Research clinical measures and benchmarks",route("hospital-clinical",{kind:"complications-hospital",state:r.state}),"button secondary"),choice,content);
  async function load(){const token=++request,kind=choice.querySelector("select").value;content.dataset.ready="loading";content.replaceChildren(node("p","loading","Checking selected clinical measures…"));
   try{const [all,refs]=await Promise.all([clinicalRows(m,kind,r.state,signal,dirs),clinicalRefs(m,kind,r.state,signal)]);if(epoch!==serial||signal.aborted||token!==request)return;const rows=all.filter(x=>clinicalGet(kind,x[1],"Facility ID").trim().toUpperCase()===r.ccn);
    content.replaceChildren(node("h3",null,clinicalLabel(kind)),facts([["Matching published measure rows",n(rows.length)],["Source edition","2026-11-12"],["Dataset ID",clinicalSpecs[kind].id]]));clinicalTable(content,m,kind,rows,{dossier:true,refs});content.dataset.kind=kind;content.dataset.ready="true";sec.dataset.ready="true";
   }catch(e){if(epoch!==serial||signal.aborted||token!==request)return;content.replaceChildren(node("p","notice","Selected clinical source could not be verified. No measure value is inferred."));content.dataset.kind=kind;content.dataset.ready="error";sec.dataset.ready="error"}
  }
  choice.querySelector("select").addEventListener("change",load);await load()
 }catch(e){if(epoch!==serial||signal.aborted)return;sec.replaceChildren(node("h2",null,"CMS hospital clinical quality and outcomes"),node("p","notice","Verified clinical source unavailable. No measure value is inferred."));sec.dataset.ready="error"}
}
async function hospitalClinicalResearch(p,signal,epoch){
 const kind=p.kind||"complications-hospital",state=p.state||"",q=p.q||"",measure=p.measure||"";need(Object.hasOwn(clinicalSpecs,kind)&&(!state||baseline.manifest.jurisdictions.includes(state))&&q.length<=100&&measure.length<=100,"Invalid clinical research scope");
 app.append(pagehead("Discover / CMS clinical quality","Research hospital clinical measures and benchmarks",clinicalScope));
 const choices=Object.keys(clinicalFamilies).flatMap(k=>["hospital","state","national"].map(g=>[k+"-"+g,clinicalLabel(k+"-"+g)])),form=add(node("form","filterbar"),field("Publisher dataset","kind",kind,choices),field("Jurisdiction","state",state,stateOpts()),node("button",null,"Open clinical dataset"));form.addEventListener("submit",e=>{e.preventDefault();set("hospital-clinical",Object.fromEntries(new FormData(form)))});
 app.append(panel("Choose clinical dataset",form,node("p","small","Choose a jurisdiction for complete hospital-grain research. State and national benchmark datasets are available at their original reporting grain.")));
 const m=await clinicalManifest(signal);if(epoch!==serial||signal.aborted)return;
 const sec=panel(clinicalLabel(kind),facts([["Complete published source population",n(clinicalSpecs[kind].rows)],["Source edition","2026-11-12"],["Dataset ID",clinicalSpecs[kind].id],["Original permitted fields",clinicalSpecs[kind].fields.length]]));app.append(sec);
 if(clinicalIsHospital(kind)&&!state){sec.append(node("p","notice","Select a jurisdiction to search and export the complete hospital measure records for that jurisdiction."));return}
 const dirs=clinicalIsHospital(kind)?await directory("hospital",signal):[],all=await clinicalRows(m,kind,clinicalIsHospital(kind)?state:"all",signal,dirs),refs=clinicalIsHospital(kind)?await clinicalRefs(m,kind,state,signal):{footnotes:await clinicalFootnotes(signal),benchmarks:[]};if(epoch!==serial||signal.aborted)return;
 const rows=kind.endsWith("-state")&&state?all.filter(x=>clinicalGet(kind,x[1],"State")===state):all;clinicalTable(sec,m,kind,rows,{query:q,measure,refs,by:new Map(dirs.map(r=>[r.state+":"+r.ccn,r]))})
}


/* Exact OAS CAHPS source populations. Hospital and ASC identifiers remain separate. */
const oasPin="d507e43671276c2bd0c29ae813bccfc20c30ffaaace516a196e09c122fd18945",oasRoot="cms-hospital-oas/",oasSpecs={"oas-asc-facility":{"id":"48nr-hqxx","sha":"8086677f9fee021ba84112e6571c3e0f1fbc8af78b707273d9e64cc1e59c3f56","fields":["Facility ID","Facility Name","Address","City/Town","State","ZIP Code","County/Parish","OAS CAHPS Measure ID","OAS CAHPS Question","OAS CAHPS Answer Description","OAS CAHPS Answer Percent","OAS CAHPS Answer Percent Footnote","OAS CAHPS Linear Mean Value","Number of Completed Surveys","Number of Completed Surveys Footnote","Survey Response Rate Percent","Survey Response Rate Percent Footnote","Start Date","End Date"],"rows":169700,"providers":0,"reported":8485,"literal":"820de3684ea483e9c42b695870bf9574e2b7e018fd9c10f9b36fc8452add44bf","association":{"asc_directory_not_qualified":169700}},"oas-asc-national":{"id":"tf3h-mrrs","sha":"d3e48d0adc4cad359f4146b8e6a6b79b8fe720983c986445fd6ebed856221a82","fields":["OAS CAHPS Measure ID","OAS CAHPS Question","OAS CAHPS Answer Description","OAS CAHPS Answer Percent","OAS CAHPS Answer Percent Footnote","Start Date","End Date"],"rows":15,"providers":0,"reported":0,"literal":"05dabf0e3cc24506f2fe335fb3979ad07292779e3a3362e130d8ead6c24260d6","association":{"not_provider_grain":15}},"oas-asc-state":{"id":"x663-bwbj","sha":"884404c4e5a7a09e48f7690e153a62bdaaf9dbb9458105a912cd3b29e02b7fdc","fields":["State","OAS CAHPS Measure ID","OAS CAHPS Question","OAS CAHPS Answer Description","OAS CAHPS Answer Percent","OAS CAHPS Answer Percent Footnote","Start Date","End Date"],"rows":840,"providers":0,"reported":0,"literal":"7c77631be6aa7e1524783a2ef69dc2df9ece286a8c2e21b8fd06030c6c1de1a7","association":{"not_provider_grain":840}},"oas-hopd-hospital":{"id":"yizn-abxn","sha":"034e48a936a0fbafdae3ae7525486b9d6a3c617face2128b481da6c331219699","fields":["Facility ID","Facility Name","Address","City/Town","State","ZIP Code","County/Parish","OAS CAHPS Measure ID","OAS CAHPS Question","OAS CAHPS Answer Description","OAS CAHPS Answer Percent","OAS CAHPS Answer Percent Footnote","OAS CAHPS Linear Mean Value","Number of Completed Surveys","Number of Completed Surveys Footnote","Survey Response Rate Percent","Survey Response Rate Percent Footnote","Start Date","End Date"],"rows":92460,"providers":4623,"reported":4623,"literal":"0ba9edc9c049df731d563cb051d306de3c06cba04436213017b0939823401109","association":{"one_exact_ccn_state_candidate":92460}},"oas-hopd-national":{"id":"s5pj-hua3","sha":"d7fa818269a8ccd7c292573cba33a27b52406a934f9397743988c65acd431fb4","fields":["OAS CAHPS Measure ID","OAS CAHPS Question","OAS CAHPS Answer Description","OAS CAHPS Answer Percent","OAS CAHPS Answer Percent Footnote","Start Date","End Date"],"rows":15,"providers":0,"reported":0,"literal":"ad18f8a03dd5e0323389e77123e187eb5a4d4338c78c4208d53d08c3d86a6866","association":{"not_provider_grain":15}},"oas-hopd-state":{"id":"6pfg-whmx","sha":"75b9f0604e681c65f761f6273a0a981f2f21ff4e5d60248dcf035e8aab4510ab","fields":["State","OAS CAHPS Measure ID","OAS CAHPS Question","OAS CAHPS Answer Description","OAS CAHPS Answer Percent","OAS CAHPS Answer Percent Footnote","Start Date","End Date"],"rows":840,"providers":0,"reported":0,"literal":"356f104a471bf23e6230fb282bb216134e0a169d62e48e85762ad63c0bed6134","association":{"not_provider_grain":840}}};
const oasLabels={"oas-hopd-hospital":"Hospital outpatient departments — Facility measures","oas-hopd-state":"Hospital outpatient departments — State benchmark","oas-hopd-national":"Hospital outpatient departments — National benchmark","oas-asc-facility":"Ambulatory surgical centers — Facility measures","oas-asc-state":"Ambulatory surgical centers — State benchmark","oas-asc-national":"Ambulatory surgical centers — National benchmark"};
const oasScope="CMS November 12, 2026 edition. Published aggregate outpatient surgery patient-experience measures, not individual reviews. Hospital outpatient departments and ambulatory surgical centers have separate source populations and identifiers. ASC identifiers are unlinked source-native records, not hospital CCNs or confirmed properties. Do not sum repeated survey counts or infer quality from missing values. Telephone withheld. Reporting periods and units remain publisher-specific.";
const oasProvider=k=>k==="oas-hopd-hospital"||k==="oas-asc-facility",oasGet=(k,v,f)=>{const i=oasSpecs[k].fields.indexOf(f);return i<0?"":v[i]};
async function oasManifest(signal){
 const m=await exact(oasRoot+"manifest.json",oasPin,signal);
 need(m.format_version===1&&Object.keys(m.sources).sort().join("|")===Object.keys(oasSpecs).sort().join("|")&&Object.keys(m.summary).sort().join("|")===Object.keys(oasSpecs).sort().join("|")&&Object.keys(m.shards).length===114,"OAS manifest scope");
 for(const [k,s] of Object.entries(oasSpecs)){
  const x=m.sources[k],q=m.summary[k];need(x.dataset_id===s.id&&x.source_sha256===s.sha&&x.edition==="2026-11-12"&&x.fields.map(f=>f.field).join("|")===s.fields.join("|")&&q.rows===s.rows&&q.public_fields===s.fields.length&&q.literal_sha256===s.literal&&q.distinct_exact_directory_candidates===s.providers&&q.distinct_reported_provider_keys===s.reported&&JSON.stringify(q.association_states)===JSON.stringify(s.association)&&Object.values(m.shards).filter(p=>p.dataset===k).reduce((a,p)=>a+p.rows,0)===s.rows,"OAS source scope");
 }
 need(Object.entries(m.shards).every(([k,p])=>Object.hasOwn(oasSpecs,p.dataset)&&k===p.dataset+"-"+p.group&&(oasProvider(p.dataset)?baseline.manifest.jurisdictions.includes(p.group):p.group==="all")),"OAS shard scope");return m
}
async function oasRows(m,kind,group,signal,dirs=[]){
 const spec=oasSpecs[kind],pin=m.shards[kind+"-"+group];if(!pin&&oasProvider(kind))return [];
 need(pin&&pin.dataset===kind&&pin.group===group,"OAS source shard unavailable");
 const doc=await exact(oasRoot+"shards/"+kind+"-"+group+".json",pin.sha256,signal),d=doc.dictionary;
 need(doc.format_version===1&&doc.dataset===kind&&doc.group===group&&doc.source_sha256===spec.sha&&Array.isArray(d)&&d.every(v=>typeof v==="string")&&new Set(d).size===d.length&&Array.isArray(doc.rows)&&doc.rows.length===pin.rows,"OAS shard contract");
 const by=new Set(dirs.filter(r=>r.state===group).map(r=>r.ccn)),used=new Set();let prev=0;
 const rows=doc.rows.map(row=>{need(Array.isArray(row)&&row.length===spec.fields.length+1&&Number.isSafeInteger(row[0])&&row[0]>prev&&row[0]<=spec.rows&&row.slice(1).every(i=>Number.isInteger(i)&&i>=0&&i<d.length),"OAS source row");prev=row[0];row.slice(1).forEach(i=>used.add(i));const v=row.slice(1).map(i=>d[i]);
 if(oasProvider(kind)){const key=oasGet(kind,v,"Facility ID").trim().toUpperCase();need(oasGet(kind,v,"State").trim().toUpperCase()===group,"OAS jurisdiction mismatch");if(kind==="oas-hopd-hospital")need(by.has(key),"OAS hospital candidate mismatch");else need(/^[A-Z0-9]{10}$/.test(key),"OAS ASC identifier scope")}
 return [row[0],v]});need(used.size===d.length,"OAS unused dictionary entries");return rows
}
function oasExport(kind,rows){
 const s=oasSpecs[kind];csv("facilitysignal-"+kind+".csv",[["Source edition","Dataset ID","Source SHA-256","Source ordinal",...s.fields],...rows.map(([o,v])=>["2026-11-12",s.id,s.sha,o,...v])])
}
async function oasRefs(m,kind,state,signal){
 const family=kind.startsWith("oas-hopd-")?"oas-hopd":"oas-asc",sk=family+"-state",nk=family+"-national";
 const [st,na,foot]=await Promise.all([oasRows(m,sk,"all",signal),oasRows(m,nk,"all",signal),clinicalFootnotes(signal)]);
 return {footnotes:foot,benchmarks:[[sk,st.filter(x=>oasGet(sk,x[1],"State")===state)],[nk,na]]}
}
function oasDetails(m,kind,row,refs){
 const [o,v]=row,s=oasSpecs[kind],source=m.sources[kind],sec=add(node("section","panel"),node("h3",null,"OAS source record "+o),facts([["Source edition",source.edition],["Dataset ID",s.id],["Source SHA-256",s.sha],["Reporting grain",source.grain],["Identity scope",kind==="oas-hopd-hospital"?"Exact reported CCN/state candidate":kind==="oas-asc-facility"?"ASC source-native ID; directory linkage not qualified":"Benchmark; not facility-linked"]]));
 sec.append(table(["Original source field","Published value","Source field unit / semantics","Footnote definition"],source.fields.map((f,i)=>[f.field,generalValue(v[i]),f.unit,f.field.includes("Footnote")?footnoteMeaning(v[i],refs.footnotes):""])));
 if(oasProvider(kind)){const keys=["OAS CAHPS Measure ID","OAS CAHPS Question","OAS CAHPS Answer Description","Start Date","End Date"];for(const [bk,rows] of refs.benchmarks){const match=rows.filter(x=>keys.every(f=>oasGet(bk,x[1],f)===oasGet(kind,v,f)));sec.append(panel(oasLabels[bk],node("p","small",match.length?match.length+" exact measure/answer/period reference row(s). Separate publisher benchmark grain.":"No exact measure/answer/period reference row."),...(match.length?[table(["Source row",...oasSpecs[bk].fields],match.map(([id,vals])=>[id,...vals.map(generalValue)])),button("Export exact OAS reference records",()=>oasExport(bk,match),"secondary")]:[])))}}
 return sec
}
function oasTable(sec,m,kind,rows,options={}){
 const s=oasSpecs[kind],search=field("Search OAS measures, names, identifiers or values","oas_q",options.query||""),sort=field("Sort","oas_sort","ordinal",[["ordinal","Publisher row order"],["measure","Measure ID"],["question","Question"]]),form=add(node("form","filterbar"),search,sort,node("button",null,"Apply OAS filters")),result=node("div","panel"),details=node("div","panel oas-row-details");result.id=options.dossier?"oas-dossier-results":"oas-research-results";let page=1;
 function draw(){
  const q=search.querySelector("input").value.trim().toLowerCase(),mode=sort.querySelector("select").value;
  let match=rows.filter(x=>!q||String(x[0])===q||x[1].some(v=>v.toLowerCase().includes(q)));if(mode!=="ordinal"){const f=mode==="measure"?"OAS CAHPS Measure ID":"OAS CAHPS Question";match=match.slice().sort((a,b)=>oasGet(kind,a[1],f).localeCompare(oasGet(kind,b[1],f))||a[0]-b[0])}
  const pages=Math.max(1,Math.ceil(match.length/25));page=Math.min(page,pages);const subset=match.slice((page-1)*25,page*25),out=button("Export matching OAS source records",()=>oasExport(kind,match),"secondary");out.disabled=!match.length;
  const provider=oasProvider(kind),fields=provider?["OAS CAHPS Measure ID","OAS CAHPS Question","OAS CAHPS Answer Description","OAS CAHPS Answer Percent","OAS CAHPS Linear Mean Value","Number of Completed Surveys","Survey Response Rate Percent","Start Date","End Date"]:s.fields;
  const headers=["Source row",...(provider&&!options.dossier?[kind==="oas-asc-facility"?"ASC source identity":"Hospital"]:[]),...fields,"Details"];
  const body=subset.map(x=>{const [o,v]=x,open=button("View OAS source row "+o,()=>{details.replaceChildren(oasDetails(m,kind,x,options.refs));result.append(details);details.scrollIntoView({block:"nearest"})},"secondary compact"),r=kind==="oas-hopd-hospital"?options.by?.get(oasGet(kind,v,"State").trim().toUpperCase()+":"+oasGet(kind,v,"Facility ID").trim().toUpperCase()):null,identity=r?providerLink(r):oasGet(kind,v,"Facility Name")+" · "+oasGet(kind,v,"Facility ID");return [o,...(provider&&!options.dossier?[identity]:[]),...fields.map(f=>generalValue(oasGet(kind,v,f))),open]});
  const pager=add(node("div","pager"),node("span","page-count","Page "+page+" of "+pages));if(page>1)pager.append(button("Previous",()=>{page--;draw()},"secondary"));if(page<pages)pager.append(button("Next",()=>{page++;draw()},"secondary"));
  result.replaceChildren(node("p","small",n(match.length)+" matching OAS source records of "+n(rows.length)+"."),add(controls(),out),match.length?table(headers,body):node("p","notice","No matching OAS source rows in this selected scope."),pager);details.replaceChildren()
 }
 form.addEventListener("submit",e=>{e.preventDefault();page=1;draw()});sec.append(form,result);draw()
}
async function appendHospitalOas(r,signal,epoch){
 if(r.source!=="hospital")return;
 const sec=panel("CMS outpatient surgery patient experience (OAS CAHPS)",node("p","loading","Checking exact hospital outpatient source edition…"));sec.id="hospital-oas";app.append(sec);
 try{const kind="oas-hopd-hospital",m=await oasManifest(signal),dirs=await directory("hospital",signal),all=await oasRows(m,kind,r.state,signal,dirs),rows=all.filter(x=>oasGet(kind,x[1],"Facility ID").trim().toUpperCase()===r.ccn);
  if(epoch!==serial||signal.aborted)return;sec.replaceChildren(node("h2",null,"CMS outpatient surgery patient experience (OAS CAHPS)"),node("p","small",oasScope),link("Research outpatient surgery patient experience",route("hospital-outpatient-experience",{kind,state:r.state}),"button secondary"));
  if(!rows.length){sec.append(node("p","notice","No matching OAS hospital outpatient source rows in this edition. No rating or survey value is inferred."));sec.dataset.ready="true";return}
  const refs=await oasRefs(m,kind,r.state,signal);if(epoch!==serial||signal.aborted)return;oasTable(sec,m,kind,rows,{dossier:true,refs});sec.dataset.ready="true"
 }catch(e){if(epoch!==serial||signal.aborted)return;sec.replaceChildren(node("h2",null,"CMS outpatient surgery patient experience (OAS CAHPS)"),node("p","notice","Verified OAS source unavailable; no patient-experience value is inferred."));sec.dataset.ready="error"}
}
async function hospitalOasResearch(p,signal,epoch){
 const kind=p.kind||"oas-hopd-hospital",state=p.state||"",q=p.q||"";need(Object.hasOwn(oasSpecs,kind)&&(!state||baseline.manifest.jurisdictions.includes(state))&&q.length<=100,"Invalid OAS research scope");
 app.append(pagehead("Discover / CMS outpatient surgery experience","Research outpatient surgery patient experience",oasScope));
 const form=add(node("form","filterbar"),field("Publisher dataset","kind",kind,Object.entries(oasLabels)),field("Jurisdiction","state",state,stateOpts()),node("button",null,"Open OAS dataset"));form.addEventListener("submit",e=>{e.preventDefault();set("hospital-outpatient-experience",Object.fromEntries(new FormData(form)))});
 app.append(panel("Choose OAS dataset",form,node("p","small","Select a jurisdiction for complete facility-grain research. Hospital outpatient departments and ASC records are never merged; state and national references retain their publisher grain.")));
 const m=await oasManifest(signal);if(epoch!==serial||signal.aborted)return;
 const s=oasSpecs[kind],sec=panel(oasLabels[kind],facts([["Complete published source population",n(s.rows)],["Source edition","2026-11-12"],["Dataset ID",s.id],["Original permitted fields",s.fields.length],["Source identity",kind==="oas-asc-facility"?"ASC source-native identifier; no qualified directory link":kind==="oas-hopd-hospital"?"Exact reported CCN/state candidate":"Separate benchmark grain"]]));app.append(sec);
 if(oasProvider(kind)&&!state){sec.append(node("p","notice","Select a jurisdiction to inspect and export its complete facility source rows."));return}
 const dirs=kind==="oas-hopd-hospital"?await directory("hospital",signal):[],all=await oasRows(m,kind,oasProvider(kind)?state:"all",signal,dirs),refs=oasProvider(kind)?await oasRefs(m,kind,state,signal):{footnotes:await clinicalFootnotes(signal),benchmarks:[]};if(epoch!==serial||signal.aborted)return;
 const rows=kind.endsWith("-state")&&state?all.filter(x=>oasGet(kind,x[1],"State")===state):all;oasTable(sec,m,kind,rows,{query:q,refs,by:new Map(dirs.map(r=>[r.state+":"+r.ccn,r]))})
}


/* Exact CMS payment and performance records. Preserve provider and aggregate grains. */
const paymentPin="a3f2fb6f552f007a154b8e60dfeefa8541aec87db1b33a7c6279d4b2bd5344bc",paymentRoot="cms-hospital-payment/";
const paymentSpecs={"payment-mspb-hospital":{"id":"rrqw-56er","sha":"f4eb06c2b80f55a31d6e6f45525dc0e866e6ee571ab013bdcab720beda19a45e","fields":["Facility ID","Facility Name","Address","City/Town","State","ZIP Code","County/Parish","Measure ID","Measure Name","Score","Footnote","Start Date","End Date"],"rows":4623,"providers":4623,"reported":4623,"literal":"d3424d0f2c38bb045ec18db278ec7c2f8cf0404b0332bfd0e3837d35b04ffea4","association":{"one_exact_ccn_state_candidate":4623}},"payment-mspb-state":{"id":"rs6n-9qwg","sha":"56a0a6061b28dff6002646a7e8ddf58864d52ff7a01f1e7939e6e9b25cd6b3c6","fields":["State","Measure ID","Measure Name","Score","Footnote","Start Date","End Date"],"rows":56,"providers":0,"reported":0,"literal":"b17db1c912ebccf9961e0f67f2d75323980be01614e6a5cef1c23ba47c22b567","association":{"not_provider_grain":56}},"payment-mspb-national":{"id":"3n5g-6b7f","sha":"6881d498fab29602894c75d007993c6c4902f2134a233e43f2dfe6c3d67b4143","fields":["Measure ID","Measure Name","Score","Footnote - Score","National Median","Footnote - National Median","Start Date","End Date"],"rows":1,"providers":0,"reported":0,"literal":"1b68cf177948b3fcad92434831dff08c43844a137006affc49951d63eb209150","association":{"not_provider_grain":1}},"payment-mspb-precision":{"id":"5hk7-b79m","sha":"f0ab62003a8be6cfcf55b7dd8e1d24112ebfb26a09cb0649cb36892d30144380","fields":["Facility ID","Measure ID","Value","Footnote","Start Date","End Date"],"rows":2974,"providers":0,"reported":2974,"literal":"697cf48c30f747f40e235a8ad3af90afb0bda150921205976bb582e7d84fa2a2","association":{"reported_ccn_only_no_state":2974}},"payment-hrrp":{"id":"9n3s-kdb3","sha":"7e7915dd2751a1e59ac46dbc9194fb781e820962a04d47c31344ea2bb30c91f6","fields":["Facility Name","Facility ID","State","Measure Name","Number of Discharges","Footnote","Excess Readmission Ratio","Predicted Readmission Rate","Expected Readmission Rate","Number of Readmissions","Start Date","End Date"],"rows":18330,"providers":3018,"reported":3055,"literal":"4b4a94ca20de7c3e37a6b33694bd676d5e190a0968d51c1be5f988895f999fe2","association":{"no_exact_ccn_state_candidate":222,"one_exact_ccn_state_candidate":18108}},"payment-hac":{"id":"yq43-i98g","sha":"5e152d9872e6f3a012eafe312b1f9916c1cc0a830aed0752aa1aef1925a4e5c4","fields":["Facility Name","Facility ID","State","Fiscal Year","PSI 90 Composite Value","PSI 90 Composite Value Footnote","PSI 90 W Z Score","PSI 90 W Z Footnote","PSI 90 Start Date","PSI 90 End Date","CLABSI SIR","CLABSI SIR Footnote","CLABSI W Z Score","CLABSI W Z Footnote","CAUTI SIR","CAUTI SIR Footnote","CAUTI W Z Score","CAUTI W Z Footnote","SSI SIR","SSI SIR Footnote","SSI W Z Score","SSI W Z Footnote","CDI SIR","CDI SIR Footnote","CDI W Z Score","CDI W Z Footnote","MRSA SIR","MRSA SIR Footnote","MRSA W Z Score","MRSA W Z Footnote","HAI Measures Start Date","HAI Measures End Date","Total HAC Score","Total HAC Score Footnote","Payment Reduction","Payment Reduction Footnote"],"rows":3055,"providers":3018,"reported":3055,"literal":"560114ebc471c79382c0146490c6886a8c285500d49331d06455afca08749ef4","association":{"no_exact_ccn_state_candidate":37,"one_exact_ccn_state_candidate":3018}},"payment-vbp-total":{"id":"ypbt-wvdk","sha":"68263e795e5cd228b63e9632f50b1613e409f3ff20d85fd0c114aed4085ee103","fields":["Fiscal Year","Facility ID","Facility Name","Address","City/Town","State","ZIP Code","County/Parish","Unweighted Normalized Clinical Outcomes Domain Score","Weighted Normalized Clinical Outcomes Domain Score","Unweighted Person And Community Engagement Domain Score","Weighted Person And Community Engagement Domain Score","Unweighted Normalized Safety Domain Score","Weighted Safety Domain Score","Unweighted Normalized Efficiency And Cost Reduction Domain Score","Weighted Efficiency And Cost Reduction Domain Score","Total Performance Score"],"rows":2455,"providers":2439,"reported":2455,"literal":"945f9819289a14d6292302473508897fd0982c6f13fdef2a9b5361c78632807b","association":{"no_exact_ccn_state_candidate":16,"one_exact_ccn_state_candidate":2439}},"payment-vbp-clinical":{"id":"pudb-wetr","sha":"942cdee5da3d87f726cf44603c47845f660ff608bf85e3b34341751f8c4f97db","fields":["Fiscal Year","Facility ID","Facility Name","Address","City/Town","State","ZIP Code","County/Parish","MORT-30-AMI Achievement Threshold","MORT-30-AMI Benchmark","MORT-30-AMI Baseline Rate","MORT-30-AMI Performance Rate","MORT-30-AMI Achievement Points","MORT-30-AMI Improvement Points","MORT-30-AMI Measure Score","MORT-30-HF Achievement Threshold","MORT-30-HF Benchmark","MORT-30-HF Baseline Rate","MORT-30-HF Performance Rate","MORT-30-HF Achievement Points","MORT-30-HF Improvement Points","MORT-30-HF Measure Score","MORT-30-PN Achievement Threshold","MORT-30-PN Benchmark","MORT-30-PN Baseline Rate","MORT-30-PN Performance Rate","MORT-30-PN Achievement Points","MORT-30-PN Improvement Points","MORT-30-PN Measure Score","MORT-30-COPD Achievement Threshold","MORT-30-COPD Benchmark","MORT-30-COPD Baseline Rate","MORT-30-COPD Performance Rate","MORT-30-COPD Achievement Points","MORT-30-COPD Improvement Points","MORT-30-COPD Measure Score","MORT-30-CABG Achievement Threshold","MORT-30-CABG Benchmark","MORT-30-CABG Baseline Rate","MORT-30-CABG Performance Rate","MORT-30-CABG Achievement Points","MORT-30-CABG Improvement Points","MORT-30-CABG Measure Score","COMP-HIP-KNEE Achievement Threshold","COMP-HIP-KNEE Benchmark","COMP-HIP-KNEE Baseline Rate","COMP-HIP-KNEE Performance Rate","COMP-HIP-KNEE Achievement Points","COMP-HIP-KNEE Improvement Points","COMP-HIP-KNEE Measure Score"],"rows":2455,"providers":2439,"reported":2455,"literal":"530ae75f21dcd56106c51fa1afcdda05b3b0c4e2fcec2b61669f35e5de708f01","association":{"no_exact_ccn_state_candidate":16,"one_exact_ccn_state_candidate":2439}},"payment-vbp-safety":{"id":"dgmq-aat3","sha":"acbdef525848cb588e96f4a17b14dc32ce44ed8913b5129dba3599837df7f6f8","fields":["Fiscal Year","Facility ID","Facility Name","Address","City/Town","State","ZIP Code","County/Parish","HAI-1 Achievement Threshold","HAI-1 Benchmark","HAI-1 Baseline Rate","HAI-1 Performance Rate","HAI-1 Achievement Points","HAI-1 Improvement Points","HAI-1 Measure Score","HAI-2 Achievement Threshold","HAI-2 Benchmark","HAI-2 Baseline Rate","HAI-2 Performance Rate","HAI-2 Achievement Points","HAI-2 Improvement Points","HAI-2 Measure Score","Combined SSI Measure Score","HAI-3 Achievement Threshold","HAI-3 Benchmark","HAI-3 Baseline Rate","HAI-3 Performance Rate","HAI-3 Achievement Points","HAI-3 Improvement Points","HAI-3 Measure Score","HAI-4 Achievement Threshold","HAI-4 Benchmark","HAI-4 Baseline Rate","HAI-4 Performance Rate","HAI-4 Achievement Points","HAI-4 Improvement Points","HAI-4 Measure Score","HAI-5 Achievement Threshold","HAI-5 Benchmark","HAI-5 Baseline Rate","HAI-5 Performance Rate","HAI-5 Achievement Points","HAI-5 Improvement Points","HAI-5 Measure Score","HAI-6 Achievement Threshold","HAI-6 Benchmark","HAI-6 Baseline Rate","HAI-6 Performance Rate","HAI-6 Achievement Points","HAI-6 Improvement Points","HAI-6 Measure Score","SEP-1 Achievement Threshold","SEP-1 Benchmark","SEP-1 Baseline Rate","SEP-1 Performance Rate","SEP-1 Achievement Points","SEP-1 Improvement Points","SEP-1 Measure Score"],"rows":2455,"providers":2439,"reported":2455,"literal":"cb6b225418ab84066e4606b6002649845ced3b763b3632c7abe3114b4d4b423b","association":{"no_exact_ccn_state_candidate":16,"one_exact_ccn_state_candidate":2439}},"payment-vbp-engagement":{"id":"avtz-f2ge","sha":"75bde896382e6998565692a3af89c9aa5e959aa3b7d738cb659e297d6043f87d","fields":["Fiscal Year","Facility ID","Facility Name","Address","City/Town","State","ZIP Code","County/Parish","Communication With Nurses Floor","Communication With Nurses Achievement Threshold","Communication With Nurses Benchmark","Communication With Nurses Baseline Rate","Communication With Nurses Performance Rate","Communication With Nurses Achievement Points","Communication With Nurses Improvement Points","Communication With Nurses Dimension Score","Communication With Doctors Floor","Communication With Doctors Achievement Threshold","Communication With Doctors Benchmark","Communication With Doctors Baseline Rate","Communication With Doctors Performance Rate","Communication With Doctors Achievement Points","Communication With Doctors Improvement Points","Communication With Doctors Dimension Score","Responsiveness Of Hospital Staff Floor","Responsiveness Of Hospital Staff Achievement Threshold","Responsiveness Of Hospital Staff Benchmark","Responsiveness Of Hospital Staff Baseline Rate","Responsiveness Of Hospital Staff Performance Rate","Responsiveness Of Hospital Staff Achievement Points","Responsiveness Of Hospital Staff Improvement Points","Responsiveness Of Hospital Staff Dimension Score","Care Transition Floor","Care Transition Achievement Threshold","Care Transition Benchmark","Care Transition Baseline Rate","Care Transition Performance Rate","Care Transition Achievement Points","Care Transition Improvement Points","Care Transition Dimension Score","Communication About Medicines Floor","Communication About Medicines Achievement Threshold","Communication About Medicines Benchmark","Communication About Medicines Baseline Rate","Communication About Medicines Performance Rate","Communication About Medicines Achievement Points","Communication About Medicines Improvement Points","Communication About Medicines Dimension Score","Cleanliness And Quietness Of Hospital Environment Floor","Cleanliness And Quietness Of Hospital Environment Achievement Threshold","Cleanliness And Quietness Of Hospital Environment Benchmark","Cleanliness And Quietness Of Hospital Environment Baseline Rate","Cleanliness And Quietness Of Hospital Environment Performance Rate","Cleanliness And Quietness Of Hospital Environment Achievement Points","Cleanliness And Quietness Of Hospital Environment Improvement Points","Cleanliness And Quietness Of Hospital Environment Dimension Score","Discharge Information Floor","Discharge Information Achievement Threshold","Discharge Information Benchmark","Discharge Information Baseline Rate","Discharge Information Performance Rate","Discharge Information Achievement Points","Discharge Information Improvement Points","Discharge Information Dimension Score","Overall Rating Of Hospital Floor","Overall Rating Of Hospital Achievement Threshold","Overall Rating Of Hospital Benchmark","Overall Rating Of Hospital Baseline Rate","Overall Rating Of Hospital Performance Rate","Overall Rating Of Hospital Achievement Points","Overall Rating Of Hospital Improvement Points","Overall Rating Of Hospital Dimension Score","Hcahps Base Score","Hcahps Consistency Score"],"rows":2455,"providers":2439,"reported":2455,"literal":"e71e745a1e99517f20a5b49e1ff57ce12290e753df31947c95d1fd7cd5c60ec4","association":{"no_exact_ccn_state_candidate":16,"one_exact_ccn_state_candidate":2439}},"payment-vbp-efficiency":{"id":"su9h-3pvj","sha":"73a73ebc03d1530ffcbb9d97270093f2afd6be5becddda50f91b702c87e6324f","fields":["Fiscal Year","Facility ID","Facility Name","Address","City/Town","State","ZIP Code","County/Parish","MSPB-1 Achievement Threshold","MSPB-1 Benchmark","MSPB-1 Baseline Rate","MSPB-1 Performance Rate","MSPB-1 Achievement Points","MSPB-1 Improvement Points","MSPB-1 Measure Score"],"rows":2455,"providers":2439,"reported":2455,"literal":"07266983119160add1c83ba1cc5c7471c214368e4f140c5604a97268ba16f234","association":{"no_exact_ccn_state_candidate":16,"one_exact_ccn_state_candidate":2439}},"payment-vbp-table1":{"id":"5gv4-jwyv","sha":"18f177f40ad2f96c9853f9abe85c13dccfa84350c45771bf722e2a76e14abb02","fields":["Net Change in Base Operating DRG Payment Amount","Number of Hospitals Receiving this Range"],"rows":33,"providers":0,"reported":0,"literal":"cccc281144f3df9162aab5cde3081a0e3c61ec3ec6cfc0997052d4f3367fab14","association":{"not_provider_grain":33}},"payment-vbp-table2":{"id":"xrgf-x36b","sha":"2e0a3a1d24042b7b9622affc62421f220a1460c4f69c9c250d14346234a1ff24","fields":["Percentile","Net Change in Base Operating DRG Payment Amount"],"rows":13,"providers":0,"reported":0,"literal":"7241dd154857c0b22c96ad079bdd01b5b6e9ade8e08f65758bbad4ef6f9c1583","association":{"not_provider_grain":13}},"payment-vbp-table3":{"id":"u625-zae7","sha":"a84ac8ded425c8c370d679e0d7fd11f64cf05a42aac3ccc798f6b44cf85e86b4","fields":["% Change in Base Operating DRG Payment Amount","Number of Hospitals Receiving this % Change"],"rows":23,"providers":0,"reported":0,"literal":"38f7049d30db4934c007b4b33328a2d0628a3f0a97791ac138b63c4c5982b3f1","association":{"not_provider_grain":23}},"payment-vbp-table4":{"id":"vtqa-m4zn","sha":"2fce4f43e1119b677848c312edeb898f23843674fa5c4e2228fb121724042b1a","fields":["Incentive Payment Range","Number of Hospitals Receiving this Range"],"rows":25,"providers":0,"reported":0,"literal":"b00c2f05936e4135c758764e6a55dc5e1db9563cbab3d514a800dc39b186b121","association":{"not_provider_grain":25}}},paymentLabels={"payment-mspb-hospital":"Medicare spending per beneficiary — Hospital","payment-mspb-state":"Medicare spending per beneficiary — State","payment-mspb-national":"Medicare spending per beneficiary — National","payment-mspb-precision":"Medicare spending per beneficiary — Additional decimal places","payment-hrrp":"Hospital Readmissions Reduction Program","payment-hac":"Hospital-Acquired Condition Reduction Program","payment-vbp-total":"Hospital VBP — Total performance score","payment-vbp-clinical":"Hospital VBP — Clinical outcomes","payment-vbp-safety":"Hospital VBP — Safety","payment-vbp-engagement":"Hospital VBP — Person and community engagement","payment-vbp-efficiency":"Hospital VBP — Efficiency","payment-vbp-table1":"FY2024 VBP — Net DRG payment change ranges","payment-vbp-table2":"FY2024 VBP — Net DRG payment change percentiles","payment-vbp-table3":"FY2024 VBP — Percentage payment change","payment-vbp-table4":"FY2024 VBP — Incentive payment ranges"};
const paymentScope="CMS November 12, 2026 source edition. Published Medicare spending ratios, quality-program performance and payment adjustments retain their original reporting periods and units. These are not hospital revenue, invoices, civil monetary penalties or current compliance. No risk or payment estimate is inferred. Telephone withheld. Unmatched and CCN-only records remain unlinked.";
const paymentProvider=k=>paymentSpecs[k].fields.includes("Facility ID")&&paymentSpecs[k].fields.includes("State");
const paymentGet=(k,v,f)=>{const i=paymentSpecs[k].fields.indexOf(f);return i<0?"":v[i]};
const paymentKey=(k,v)=>paymentGet(k,v,"State").trim().toUpperCase()+":"+paymentGet(k,v,"Facility ID").trim().toUpperCase();
const paymentStatus=g=>g.startsWith("matched-")?"one_exact_ccn_state_candidate":g.startsWith("unmatched-")?"no_exact_ccn_state_candidate":g==="ccn-only"?"reported_ccn_only_no_state":"not_provider_grain";
const paymentStatusLabel={"one_exact_ccn_state_candidate":"Exact reported CCN/state candidate","no_exact_ccn_state_candidate":"Reported CCN/state; no exact directory candidate","reported_ccn_only_no_state":"CCN only; no reported state or qualified directory association","not_provider_grain":"Aggregate reference; not facility-linked"};
function paymentGroups(m,k){return Object.values(m.shards).filter(p=>p.dataset===k).map(p=>p.group)}
async function paymentManifest(signal){
 const m=await exact(paymentRoot+"manifest.json",paymentPin,signal),names=Object.keys(paymentSpecs).sort().join("|");
 need(m.format_version===1&&Object.keys(m.sources).sort().join("|")===names&&Object.keys(m.summary).sort().join("|")===names&&Object.keys(m.shards).length===504,"Payment manifest scope");
 for(const [k,s] of Object.entries(paymentSpecs)){
  const x=m.sources[k],q=m.summary[k],counts={};
  need(x.dataset_id===s.id&&x.source_sha256===s.sha&&x.edition==="2026-11-12"&&x.fields.map(f=>f.field).join("|")===s.fields.join("|")&&q.rows===s.rows&&q.public_fields===s.fields.length&&q.literal_sha256===s.literal&&q.distinct_exact_directory_candidates===s.providers&&q.distinct_reported_provider_keys===s.reported,"Payment source scope");
  for(const [name,p] of Object.entries(m.shards).filter(([_,p])=>p.dataset===k)){
   need(name===k+"-"+p.group&&Number.isSafeInteger(p.rows)&&p.rows>0&&/^[a-f0-9]{64}$/.test(p.sha256),"Payment shard pin");
   need(paymentProvider(k)?/^(matched|unmatched)-[A-Z]{2}$/.test(p.group)&&baseline.manifest.jurisdictions.includes(p.group.slice(-2)):p.group===(k==="payment-mspb-precision"?"ccn-only":"all"),"Payment grain");
   const st=paymentStatus(p.group);counts[st]=(counts[st]||0)+p.rows;
  }
  need(Object.values(counts).reduce((a,b)=>a+b,0)===s.rows&&Object.keys(counts).length===Object.keys(s.association).length&&Object.entries(s.association).every(([st,n])=>counts[st]===n&&q.association_states[st]===n),"Payment population");
 }
 need(Object.values(m.shards).every(p=>Object.hasOwn(paymentSpecs,p.dataset)),"Unknown payment shard");return m
}
async function paymentRows(m,k,g,signal,by=new Map()){
 const s=paymentSpecs[k],p=m.shards[k+"-"+g];if(!p&&paymentProvider(k))return [];
 need(p&&p.dataset===k&&p.group===g,"Payment shard unavailable");
 const x=await exact(paymentRoot+"shards/"+k+"-"+g+".json",p.sha256,signal),d=x.dictionary;
 need(x.format_version===1&&x.dataset===k&&x.group===g&&x.source_sha256===s.sha&&Array.isArray(d)&&d.every(v=>typeof v==="string")&&new Set(d).size===d.length&&Array.isArray(x.rows)&&x.rows.length===p.rows,"Payment shard contract");
 const used=new Set();let prev=0;
 const rows=x.rows.map(row=>{need(Array.isArray(row)&&row.length===s.fields.length+1&&Number.isSafeInteger(row[0])&&row[0]>prev&&row[0]<=s.rows&&row.slice(1).every(i=>Number.isInteger(i)&&i>=0&&i<d.length),"Payment source row");prev=row[0];row.slice(1).forEach(i=>used.add(i));const v=row.slice(1).map(i=>d[i]);
 if(paymentProvider(k)){need(paymentGet(k,v,"State").trim().toUpperCase()===g.slice(-2)&&/^[A-Z0-9]{6}$/.test(paymentGet(k,v,"Facility ID").trim().toUpperCase()),"Payment identity");need(by.has(paymentKey(k,v))===g.startsWith("matched-"),"Payment association mismatch")}else if(g==="ccn-only")need(/^[A-Z0-9]{6}$/.test(paymentGet(k,v,"Facility ID").trim().toUpperCase()),"Payment CCN-only identity");return [row[0],v,g]});
 need(used.size===d.length,"Unused payment dictionary literal");return rows
}
function paymentExport(k,rows){const s=paymentSpecs[k];csv("facilitysignal-"+k+".csv",[["Source edition","Dataset ID","Source SHA-256","Source ordinal","Association status",...s.fields],...rows.map(([o,v,g])=>["2026-11-12",s.id,s.sha,o,paymentStatus(g),...v])])}
async function paymentReferences(m,k,signal){
 let footnotes;try{footnotes=await clinicalFootnotes(signal)}catch(e){footnotes=new Map()}
 const benchmarks=k==="payment-mspb-hospital"?await Promise.all(["payment-mspb-state","payment-mspb-national"].map(async kind=>[kind,await paymentRows(m,kind,"all",signal)])):[];return {footnotes,benchmarks}
}
function paymentDetails(m,k,row,refs){
 const [o,v,g]=row,s=paymentSpecs[k],src=m.sources[k],sec=add(node("section","panel"),node("h3",null,"Payment source record "+o),facts([["Source edition",src.edition],["Dataset ID",s.id],["Source SHA-256",s.sha],["Reporting grain",src.grain],["Identity scope",paymentStatusLabel[paymentStatus(g)]]]));
 sec.append(table(["Original source field","Published value","Source field unit / semantics","Footnote definition"],src.fields.map((f,i)=>[f.field,generalValue(v[i]),f.unit,f.field.toLowerCase().includes("footnote")?footnoteMeaning(v[i],refs.footnotes):""])));
 for(const [bk,rows] of refs.benchmarks){const match=rows.filter(x=>["Measure ID","Measure Name","Start Date","End Date"].every(f=>paymentGet(k,v,f)===paymentGet(bk,x[1],f))&&(bk!=="payment-mspb-state"||paymentGet(k,v,"State")===paymentGet(bk,x[1],"State")));sec.append(panel(paymentLabels[bk],node("p","small",match.length?match.length+" exact measure/period reference rows. Separate publisher grain.":"No exact measure/period reference row."),...(match.length?[table(["Source row",...paymentSpecs[bk].fields],match.map(([id,vals])=>[id,...vals.map(generalValue)])),button("Export exact payment reference records",()=>paymentExport(bk,match),"secondary")]:[])))}
 return sec
}
function paymentTable(sec,m,k,rows,options={}){
 const s=paymentSpecs[k],search=field("Search payment records and original values","payment_q",options.query||""),sort=field("Sort by original field (literal order)","payment_sort","ordinal",[["ordinal","Publisher row order"],...s.fields.map((f,i)=>["field:"+i,f])]),filter=field("Association status","payment_association","all",[["all","All source rows"],...Object.keys(s.association).map(st=>[st,paymentStatusLabel[st]])]),form=add(node("form","filterbar"),search,sort,...(options.dossier?[]:[filter]),node("button",null,"Apply payment filters")),result=node("div","panel"),details=node("div","panel payment-row-details");result.id=options.dossier?"payment-dossier-results":"payment-research-results";let page=1;
 function draw(){
  const q=search.querySelector("input").value.trim().toLowerCase(),mode=sort.querySelector("select").value,st=options.dossier?"one_exact_ccn_state_candidate":filter.querySelector("select").value;
  let match=rows.filter(x=>(st==="all"||paymentStatus(x[2])===st)&&(!q||String(x[0])===q||x[1].some(v=>v.toLowerCase().includes(q))));
  if(mode!=="ordinal"){const i=Number(mode.slice(6));need(Number.isInteger(i)&&i>=0&&i<s.fields.length,"Payment sort field");match=match.slice().sort((a,b)=>a[1][i].localeCompare(b[1][i])||a[0]-b[0])}
  const pages=Math.max(1,Math.ceil(match.length/25));page=Math.min(page,pages);const out=button("Export matching payment source records",()=>paymentExport(k,match),"secondary");out.disabled=!match.length;
  const provider=paymentProvider(k)||k==="payment-mspb-precision",identity=new Set(["Facility ID","Facility Name","Address","City/Town","State","ZIP Code","County/Parish"]),preferred=["Fiscal Year","Measure ID","Measure Name","Score","Value","Total HAC Score","Payment Reduction","Excess Readmission Ratio","Number of Discharges","Number of Readmissions","Total Performance Score","Start Date","End Date"],others=s.fields.filter(f=>!identity.has(f)&&!f.toLowerCase().includes("footnote")),cols=provider?[...new Set([...preferred.filter(f=>s.fields.includes(f)),...others])].slice(0,8):s.fields;
  const headers=["Source row",...(provider&&!options.dossier?["Source identity"]:[]),"Association status",...cols,"Details"];
  const body=match.slice((page-1)*25,page*25).map(row=>{const [o,v,g]=row,r=g.startsWith("matched-")?options.by?.get(paymentKey(k,v)):null,ident=r?providerLink(r):[paymentGet(k,v,"Facility Name"),paymentGet(k,v,"Facility ID"),paymentGet(k,v,"State")].filter(Boolean).join(" · "),open=button("View payment source row "+o,()=>{details.replaceChildren(paymentDetails(m,k,row,options.refs));result.append(details);details.scrollIntoView({block:"nearest"})},"secondary compact");return [o,...(provider&&!options.dossier?[ident]:[]),paymentStatusLabel[paymentStatus(g)],...cols.map(f=>generalValue(paymentGet(k,v,f))),open]});
  const pager=add(node("div","pager"),node("span","page-count","Page "+page+" of "+pages));if(page>1)pager.append(button("Previous",()=>{page--;draw()},"secondary"));if(page<pages)pager.append(button("Next",()=>{page++;draw()},"secondary"));
  result.replaceChildren(node("p","small",n(match.length)+" matching payment source records of "+n(rows.length)+"."),add(controls(),out),match.length?table(headers,body):node("p","notice","No matching payment source rows in this selected scope."),pager);details.replaceChildren()
 }
 form.addEventListener("submit",e=>{e.preventDefault();page=1;draw()});sec.append(form,result);draw()
}
async function appendHospitalPayment(r,signal,epoch){
 if(r.source!=="hospital")return;const sec=panel("CMS hospital payment and performance",node("p","loading","Checking verified payment source edition…"));sec.id="hospital-payment";app.append(sec);
 try{const m=await paymentManifest(signal),dirs=await directory("hospital",signal),by=new Map(dirs.map(x=>[x.state+":"+x.ccn,x]));if(epoch!==serial||signal.aborted)return;
 const kinds=Object.keys(paymentLabels).filter(paymentProvider),choice=field("Payment program or measure","payment_category","payment-mspb-hospital",kinds.map(k=>[k,paymentLabels[k]])),content=node("div","panel");content.id="payment-dossier-content";let request=0;
 sec.replaceChildren(node("h2",null,"CMS hospital payment and performance"),node("p","small",paymentScope),link("Research CMS payment and performance",route("hospital-payment",{kind:"payment-mspb-hospital",state:r.state}),"button secondary"),choice,content);
 async function load(){const token=++request,k=choice.querySelector("select").value;content.dataset.ready="loading";content.replaceChildren(node("p","loading","Checking selected payment records…"));
 try{const [all,refs]=await Promise.all([paymentRows(m,k,"matched-"+r.state,signal,by),paymentReferences(m,k,signal)]);if(epoch!==serial||signal.aborted||token!==request)return;const rows=all.filter(x=>paymentKey(k,x[1])===r.state+":"+r.ccn);content.replaceChildren(node("h3",null,paymentLabels[k]),facts([["Exact matched source rows",n(rows.length)],["Source edition","2026-11-12"],["Dataset ID",paymentSpecs[k].id]]));if(!rows.length)content.append(node("p","notice","No matching payment source rows for this hospital in this edition. No financial or performance value is inferred."));else paymentTable(content,m,k,rows,{dossier:true,refs});content.dataset.kind=k;content.dataset.ready="true";sec.dataset.ready="true"}catch(e){if(epoch!==serial||signal.aborted||token!==request)return;content.replaceChildren(node("p","notice","Selected payment source could not be verified. No value is inferred."));content.dataset.kind=k;content.dataset.ready="error";sec.dataset.ready="error"}}
 choice.querySelector("select").addEventListener("change",load);await load()
 }catch(e){if(epoch!==serial||signal.aborted)return;sec.replaceChildren(node("h2",null,"CMS hospital payment and performance"),node("p","notice","Verified payment source unavailable; no value is inferred."));sec.dataset.ready="error"}
}
async function hospitalPaymentResearch(p,signal,epoch){
 const k=p.kind||"payment-mspb-hospital",state=p.state||"",q=p.q||"";need(Object.hasOwn(paymentSpecs,k)&&(!state||baseline.manifest.jurisdictions.includes(state))&&q.length<=100,"Invalid payment research scope");
 app.append(pagehead("Discover / CMS payment and performance","Research hospital payment and performance",paymentScope));
 const form=add(node("form","filterbar"),field("Publisher dataset","kind",k,Object.entries(paymentLabels)),field("Jurisdiction","state",state,stateOpts()),node("button",null,"Open payment dataset"));form.addEventListener("submit",e=>{e.preventDefault();set("hospital-payment",Object.fromEntries(new FormData(form)))});app.append(panel("Choose payment dataset",form,node("p","small","Select a jurisdiction for complete reported hospital records, including unmatched rows. CCN-only and aggregate records remain unlinked.")));
 const m=await paymentManifest(signal);if(epoch!==serial||signal.aborted)return;const s=paymentSpecs[k],sec=panel(paymentLabels[k],facts([["Complete published source population",n(s.rows)],["Source edition","2026-11-12"],["Dataset ID",s.id],["Original permitted fields",s.fields.length],...Object.entries(s.association).map(([st,count])=>[paymentStatusLabel[st],n(count)])]));app.append(sec);
 if(paymentProvider(k)&&!state){sec.append(node("p","notice","Select a jurisdiction to inspect and export the complete reported hospital records."));return}
 const dirs=paymentProvider(k)?await directory("hospital",signal):[],by=new Map(dirs.map(x=>[x.state+":"+x.ccn,x])),groups=paymentProvider(k)?["matched-"+state,"unmatched-"+state]:paymentGroups(m,k);
 const [sets,refs]=await Promise.all([Promise.all(groups.map(g=>paymentRows(m,k,g,signal,by))),paymentReferences(m,k,signal)]);if(epoch!==serial||signal.aborted)return;
 const all=sets.flat().sort((a,b)=>a[0]-b[0]),rows=k==="payment-mspb-state"&&state?all.filter(x=>paymentGet(k,x[1],"State").trim().toUpperCase()===state):all;paymentTable(sec,m,k,rows,{query:q,by,refs})
}


/* Current PCHQR and supplemental clinical source-native data; separate publisher populations. */
const additionalQualityPins={"pch":"91195ba4c1c52f94a75304cb0cfe6ee85814b357a6d0ef0cff29e351946df330","supplemental":"80d1869940431c4ec4b08e2c0bddb5cca5b156abc57a6a693aceb305eb457973"},additionalQualityRoots={pch:"cms-hospital-pch/",supplemental:"cms-hospital-supplemental/"};
const additionalQualitySpecs={"pch-hcahps-hospital":{"family":"pch","id":"iy27-wz37","sha":"49d687f1a61b19a80a4be89239d8574c2e152a40779ecca0a097832bc22a1208","fields":["Facility ID","Facility Name","Address","City/Town","State","ZIP Code","County/Parish","HCAHPS Measure ID","HCAHPS Question","HCAHPS Answer Description","Patient Survey Star Rating","Patient Survey Star Rating Footnote","HCAHPS Answer Percent","HCAHPS Answer Percent Footnote","HCAHPS Linear Mean Value","Number of Completed Surveys","Number of Completed Surveys Footnote","Survey Response Rate Percent","Survey Response Rate Percent Footnote","Start Date","End Date"],"rows":1177,"providers":11,"reported":11,"literal":"67b970e5e5b3d6f073308133b53f01e080b84a0310ec96f485c34846025286f7","association":{"one_exact_ccn_state_candidate":1177}},"pch-hcahps-state":{"family":"pch","id":"qatj-nmws","sha":"396a94280b598dfc53a18b4929619d112c390a641c3be0c4809b7483ca782887","fields":["State","Measure ID","HCAHPS Question","HCAHPS Answer Description","HCAHPS Answer Percent","Start Date","End Date"],"rows":4704,"providers":0,"reported":0,"literal":"37535dd883d59aa5bb3715f8698953bbba8cf9fb143dcfabc0959e2824f81b67","association":{"not_provider_grain":4704}},"pch-hcahps-national":{"family":"pch","id":"9g7e-btyt","sha":"308a03a101ad3290b2383bad577608e6b8f70d14492a9808d7e272549773c554","fields":["Measure ID","HCAHPS Question","HCAHPS Answer Description","HCAHPS Answer Percent","Start Date","End Date"],"rows":84,"providers":0,"reported":0,"literal":"fcd4a9fbaff2e1f23d36456330d12f83b20d1b936012f35b4dfb321a9dd644b2","association":{"not_provider_grain":84}},"pch-engagement-hospital":{"family":"pch","id":"1su6-zfft","sha":"fc010fdcec6c850f43742f1e5d28b279708bf5c5adc3ddb02661c8194fa9ccf8","fields":["Facility ID","Facility Name","Hospital Type","Address","City/Town","State","ZIP Code","County/Parish","Measure ID","Measure Description","Total Cases","Rate","Footnote","Start Date","End Date"],"rows":11,"providers":11,"reported":11,"literal":"65cf8b45bdf03417524426972affc367d11aec9d7d72fae3498c163454bd8f3b","association":{"one_exact_ccn_state_candidate":11}},"pch-engagement-national":{"family":"pch","id":"4dyz-5kt1","sha":"107cf46213fa763d43483ec58a8e8e3f3a0fa5f226e043544e4285e80da66411","fields":["Measure ID","Measure Description","National Rate","Start Date","End Date"],"rows":1,"providers":0,"reported":0,"literal":"0b9f567d1d3fe2cb8e399fbff89140e1af18e04159c08199d8c08b913a9cf426","association":{"not_provider_grain":1}},"pch-complications-hospital":{"family":"pch","id":"z8ax-x9j1","sha":"8de9025f6be83962e7849437abafea51736114391870de27ed7f864ced8004aa","fields":["Facility ID","Facility Name","Hospital Type","Address","City/Town","State","ZIP Code","County/Parish","Measure ID","Measure Description","Total Cases","Performance Category","Rate","Interval Lower Limit","Interval Upper Limit","Footnote","Start Date","End Date"],"rows":44,"providers":11,"reported":11,"literal":"93a692840a8d8b5d9ebcaacb262d8e430c5f0c366968b9323ac7c1537146a0cb","association":{"one_exact_ccn_state_candidate":44}},"pch-complications-national":{"family":"pch","id":"jfnd-nl7s","sha":"26f511db1800e0c41157f869e82e45c3f9fa97a684abfd9de9dc1903ac7ae12e","fields":["Measure ID","Measure Description","National Rate","Better","No Different","Worse","Too Small","Start Date","End Date"],"rows":4,"providers":0,"reported":0,"literal":"09ad7f854312c68d1cf77aba841d8bca835ea75f0e3d4c40a5cec11bb92b9976","association":{"not_provider_grain":4}},"pch-safety-hospital":{"family":"pch","id":"k653-4ka8","sha":"a45b63269010338fe0085791a65e7fd53fb4d176793f01033f470f1a34ce5902","fields":["Facility ID","Facility Name","Hospital Type","Address","City/Town","State","ZIP Code","County/Parish","Measure ID","Measure Name","Score","Footnote","Start Date","End Date"],"rows":319,"providers":11,"reported":11,"literal":"513ecf048fb850a61a4ec8a2e2aec920bf8d69329a610aa784987e01aa1bd837","association":{"one_exact_ccn_state_candidate":319}},"pch-palliative-hospital":{"family":"pch","id":"qoeg-w7ck","sha":"182cf8e0227742148c42d5b0c2f44e8d2455b0e71daf85d207e9baf8fa05ced2","fields":["Facility ID","Facility Name","Hospital Type","Address","City/Town","State","ZIP Code","County/Parish","Measure ID","Measure Description","Total Cases","Rate","Footnote","Start Date","End Date"],"rows":44,"providers":11,"reported":11,"literal":"5237bd1b78a825c40f0be6311643f7288a3aee65cbd7d6d013ea55f4d6c103f4","association":{"one_exact_ccn_state_candidate":44}},"pch-palliative-national":{"family":"pch","id":"qigt-w5cx","sha":"6cb9eb7db7c37c3040ddbf8607c4755cfb908682b60255bfe769673d2a8a0519","fields":["Measure ID","Measure Description","National Rate","Start Date","End Date"],"rows":4,"providers":0,"reported":0,"literal":"e7efcfe31ee340873fde6ee62d11a8f5477fa0c0f4d8844c9331be0b1db39946","association":{"not_provider_grain":4}},"supplemental-maternal-hospital":{"family":"supplemental","id":"nrdb-3fcy","sha":"bdb6a60ede8f1d25c08bad267dbf4076468fcc112a0480cb56f8a56018143918","fields":["Facility ID","Facility Name","Address","City/Town","State","ZIP Code","County/Parish","Measure ID","Measure Name","Category","Score","Sample","Footnote","Start Date","End Date"],"rows":17945,"providers":4655,"reported":4655,"literal":"0759addfa4b95fecf4c1395fe8d4251eb78a98f4ea0e71df4494e79a73621a54","association":{"one_exact_ccn_state_candidate":17945}},"supplemental-patient-reported-hospital":{"family":"supplemental","id":"mxtu-43qs","sha":"4d648a8c257ef0ae978192c7cae6b1d5c06d6365cd3f6cf50e021d3515ac6d51","fields":["Facility ID","Facility Name","Address","City/Town","State","ZIP Code","County/Parish","Measure ID","Measure Name","Voluntary_Reporting","Score","Footnote","Start Date","End Date"],"rows":4623,"providers":4623,"reported":4623,"literal":"6c52d2da7d1ba9d92f7172716e306b69c9bc39d19cd1584db96c4fe189df9abf","association":{"one_exact_ccn_state_candidate":4623}},"supplemental-interoperability-hospital":{"family":"supplemental","id":"f4ga-b9gx","sha":"4909adab27c886686b2f98be1a8f4f260cc00976f00de2f948d7e129b7a68313","fields":["Facility ID","Facility Name","Address","City/Town","State","ZIP Code","County/Parish","CEHRT ID","Meets criteria for promoting interoperability of EHRs","Start Date","End Date"],"rows":4623,"providers":4623,"reported":4623,"literal":"9435828a46fc6fa945c68f1feae570e66633992913ffd0a683cf0ee8488993a0","association":{"one_exact_ccn_state_candidate":4623}},"supplemental-reh-timely-hospital":{"family":"supplemental","id":"97xg-v3wv","sha":"c7eaf7eb30d476b6595177e7e76b3b0c457477d8d44a0fbd811a813d6e91a6a3","fields":["Facility ID","Facility Name","Address","City/Town","State","ZIP Code","County/Parish","Condition","Measure ID","Measure Name","Score","Sample","Footnote","Start Date","End Date"],"rows":196,"providers":49,"reported":49,"literal":"92df40dc542a4fdae2ab25f17ffd0b31c9310984ba552ed5aba89238b7ce40e7","association":{"one_exact_ccn_state_candidate":196}},"supplemental-reh-timely-national":{"family":"supplemental","id":"d2k3-k3ac","sha":"5674e55601919fa13ed7f2ae89e17eaf2c9b0a6eed8e4b4242cfe7042df5ce6a","fields":["Measure ID","Measure Name","Condition","Category","Score","Footnote","Start Date","End Date"],"rows":8,"providers":0,"reported":0,"literal":"0d7933c1d9d8be058287a76122346646142d640af7aa11cb6d2385b643ee3c46","association":{"not_provider_grain":8}},"supplemental-reh-unplanned-hospital":{"family":"supplemental","id":"zez1-ka2w","sha":"08ef87fe8c8b116e2f32ba53fbdf0c2c79abf38334bb1a750190749a2ff138d4","fields":["Facility ID","Facility Name","Address","City/Town","State","ZIP Code","County/Parish","Measure ID","Measure Name","Compared to National","Denominator","Score","Lower Estimate","Higher Estimate","Footnote","Start Date","End Date"],"rows":49,"providers":49,"reported":49,"literal":"dec15f2d3930f3f820522b983285ba5497522c6d859bed851c9dded5d8e3178f","association":{"one_exact_ccn_state_candidate":49}},"supplemental-reh-unplanned-national":{"family":"supplemental","id":"uk3n-au7a","sha":"f296d65d98bfa2fe71d58054d30c74f197a9db02213d968a032373ffb6bbdb08","fields":["Measure ID","Measure Name","National Rate","Number of Hospitals Worse","Number of Hospitals Same","Number of Hospitals Better","Number of Hospitals Too Few","Footnote","Start Date","End Date"],"rows":1,"providers":0,"reported":0,"literal":"0cdf82e5e5fa0d840220782a866d8720a1d3b2fc399566cb53456e0a411b21fc","association":{"not_provider_grain":1}},"supplemental-reh-imaging-hospital":{"family":"supplemental","id":"7peb-i4pi","sha":"a268db0ded46e5f2ce2f2166b2b68a12203d471509933d7505ba38f351983d2e","fields":["Facility ID","Facility Name","Address","City/Town","State","ZIP Code","County/Parish","Measure ID","Measure Name","Score","Footnote","Start Date","End Date"],"rows":49,"providers":49,"reported":49,"literal":"49c1ed11cad006eb920e19562d874343a0059f8112290a79831dbe82ebe5491b","association":{"one_exact_ccn_state_candidate":49}}},additionalQualityLabels={"pch-hcahps-hospital":"PPS-exempt cancer hospital patient experience — Hospital","pch-hcahps-state":"PPS-exempt cancer hospital patient experience — State","pch-hcahps-national":"PPS-exempt cancer hospital patient experience — National","pch-engagement-hospital":"PPS-exempt cancer hospital patient engagement — Hospital","pch-engagement-national":"PPS-exempt cancer hospital patient engagement — National","pch-complications-hospital":"PPS-exempt cancer hospital complications — Hospital","pch-complications-national":"PPS-exempt cancer hospital complications — National","pch-safety-hospital":"PPS-exempt cancer hospital healthcare-associated infections","pch-palliative-hospital":"PPS-exempt cancer hospital palliative care — Hospital","pch-palliative-national":"PPS-exempt cancer hospital palliative care — National","supplemental-maternal-hospital":"Maternal health — Hospital measures","supplemental-patient-reported-hospital":"Patient-reported outcomes — Hospital measures","supplemental-interoperability-hospital":"Reported EHR interoperability — Hospital","supplemental-reh-timely-hospital":"Rural emergency hospital timely care — Hospital","supplemental-reh-timely-national":"Rural emergency hospital timely care — National","supplemental-reh-unplanned-hospital":"Rural emergency hospital unplanned visits — Hospital","supplemental-reh-unplanned-national":"Rural emergency hospital unplanned visits — National","supplemental-reh-imaging-hospital":"Rural emergency hospital outpatient imaging"};
const additionalQualityScope="CMS November 12, 2026 edition. Separate PPS-exempt cancer hospital and supplemental maternal health, patient-reported outcomes, interoperability and rural emergency hospital program populations. Preserve original measure values, reporting dates, units, suppression and footnotes. Aggregate observations are not individual patient reviews, current compliance, unique patients or property identity. CEHRT is a reported certification identifier, not evidence of installed technology. Telephone withheld.";
const additionalQualityHospital=k=>additionalQualitySpecs[k].fields.includes("Facility ID"),additionalQualityGet=(k,v,f)=>{const i=additionalQualitySpecs[k].fields.indexOf(f);return i<0?"":v[i]};
const additionalQualityKey=(k,v)=>additionalQualityGet(k,v,"State").trim().toUpperCase()+":"+additionalQualityGet(k,v,"Facility ID").trim().toUpperCase();
const additionalQualityChoices=family=>Object.keys(additionalQualityLabels).filter(k=>!family||additionalQualitySpecs[k].family===family);
async function additionalQualityManifest(family,signal){
 need(Object.hasOwn(additionalQualityPins,family),"Unknown additional quality family");const m=await exact(additionalQualityRoots[family]+"manifest.json",additionalQualityPins[family],signal),ks=additionalQualityChoices(family).sort(),count=family==="pch"?45:233;
 need(m.format_version===1&&Object.keys(m.sources).sort().join("|")===ks.join("|")&&Object.keys(m.summary).sort().join("|")===ks.join("|")&&Object.keys(m.shards).length===count,"Additional quality manifest scope");
 for(const k of ks){const s=additionalQualitySpecs[k],x=m.sources[k],q=m.summary[k];need(x.dataset_id===s.id&&x.source_sha256===s.sha&&x.edition==="2026-11-12"&&x.fields.map(f=>f.field).join("|")===s.fields.join("|")&&q.rows===s.rows&&q.public_fields===s.fields.length&&q.literal_sha256===s.literal&&q.distinct_exact_directory_candidates===s.providers&&q.distinct_reported_provider_keys===s.reported&&JSON.stringify(q.association_states)===JSON.stringify(s.association),"Additional quality source contract");need(Object.values(m.shards).filter(p=>p.dataset===k).reduce((a,p)=>a+p.rows,0)===s.rows,"Additional quality population")}
 need(Object.entries(m.shards).every(([key,p])=>ks.includes(p.dataset)&&key===p.dataset+"-"+p.group&&Number.isSafeInteger(p.rows)&&p.rows>0&&/^[a-f0-9]{64}$/.test(p.sha256)&&(additionalQualityHospital(p.dataset)?p.group.startsWith("matched-")&&baseline.manifest.jurisdictions.includes(p.group.slice(8)):p.group==="all")),"Additional quality shard grain");return m
}
async function additionalQualityRows(m,k,state,signal,by=new Map()){
 const s=additionalQualitySpecs[k],g=additionalQualityHospital(k)?"matched-"+state:"all",p=m.shards[k+"-"+g];if(!p&&additionalQualityHospital(k))return [];
 need(p&&p.dataset===k&&p.group===g,"Additional quality shard unavailable");const x=await exact(additionalQualityRoots[s.family]+"shards/"+k+"-"+g+".json",p.sha256,signal),d=x.dictionary;
 need(x.format_version===1&&x.dataset===k&&x.group===g&&x.source_sha256===s.sha&&Array.isArray(d)&&d.every(v=>typeof v==="string")&&new Set(d).size===d.length&&Array.isArray(x.rows)&&x.rows.length===p.rows,"Additional quality shard contract");
 const used=new Set();let previous=0;const rows=x.rows.map(row=>{need(Array.isArray(row)&&row.length===s.fields.length+1&&Number.isSafeInteger(row[0])&&row[0]>previous&&row[0]<=s.rows&&row.slice(1).every(i=>Number.isInteger(i)&&i>=0&&i<d.length),"Additional quality source row");previous=row[0];row.slice(1).forEach(i=>used.add(i));const v=row.slice(1).map(i=>d[i]);if(additionalQualityHospital(k))need(additionalQualityGet(k,v,"State").trim().toUpperCase()===state&&by.has(additionalQualityKey(k,v)),"Additional quality exact directory candidate");return [row[0],v]});need(used.size===d.length,"Unused additional quality dictionary literal");return rows
}
function additionalQualityExport(k,rows){const s=additionalQualitySpecs[k];csv("facilitysignal-"+k+".csv",[["Source edition","Dataset ID","Source SHA-256","Source ordinal",...s.fields],...rows.map(([o,v])=>["2026-11-12",s.id,s.sha,o,...v])])}
async function additionalQualityRefs(m,k,signal){let footnotes;try{footnotes=await clinicalFootnotes(signal)}catch(e){footnotes=new Map()}
 const refs=additionalQualityHospital(k)?[k.replace(/-hospital$/,"-state"),k.replace(/-hospital$/,"-national")].filter(b=>Object.hasOwn(additionalQualitySpecs,b)):[];
 return {footnotes,benchmarks:await Promise.all(refs.map(async b=>[b,await additionalQualityRows(m,b,"",signal)]))}
}
function additionalQualityDetails(m,k,row,refs){
 const [o,v]=row,s=additionalQualitySpecs[k],src=m.sources[k],sec=add(node("section","panel"),node("h3",null,"Additional quality source record "+o));
 sec.append(table(["Source metadata","Publisher context"],[["Source edition",src.edition],["Dataset ID",s.id],["Source SHA-256",s.sha],["Reporting grain",src.grain],["Association",additionalQualityHospital(k)?"Exact reported CCN/state candidate":"Separate benchmark population"]]));
 const fields=table(["Original source field","Published value","Source field unit / semantics","Footnote definition"],src.fields.map((f,i)=>[f.field,generalValue(v[i]),f.unit,f.field.toLowerCase().includes("footnote")?footnoteMeaning(v[i],refs.footnotes):""]));fields.classList.add("additional-quality-fields");sec.append(fields);
 for(const [bk,rs] of refs.benchmarks){const survey=k==="pch-hcahps-hospital",measureField=survey?"HCAHPS Measure ID":"Measure ID",same=(x)=>additionalQualityGet(k,v,measureField)===additionalQualityGet(bk,x[1],"Measure ID")&&["Start Date","End Date",...(survey?["HCAHPS Question","HCAHPS Answer Description"]:[]),...(s.fields.includes("Condition")&&additionalQualitySpecs[bk].fields.includes("Condition")?["Condition"]:[])].every(f=>additionalQualityGet(k,v,f)===additionalQualityGet(bk,x[1],f))&&(!bk.endsWith("-state")||additionalQualityGet(k,v,"State")===additionalQualityGet(bk,x[1],"State"));
 const matches=rs.filter(same);sec.append(panel(additionalQualityLabels[bk],node("p","small",matches.length?matches.length+" exact publisher measure/period reference rows. Separate reporting grain; no derived comparison is inferred.":"No exact measure/period reference in this edition."),...(matches.length?[table(["Source row",...additionalQualitySpecs[bk].fields],matches.map(([id,vals])=>[id,...vals.map(generalValue)])),button("Export exact additional quality reference records",()=>additionalQualityExport(bk,matches),"secondary")]:[])))}
 return sec
}
function additionalQualityTable(sec,m,k,rows,options={}){
 const s=additionalQualitySpecs[k],search=field("Search source records and published values","additional_quality_q",options.query||""),sort=field("Sort by original field (literal order)","additional_quality_sort","ordinal",[["ordinal","Publisher row order"],...s.fields.map((f,i)=>["field:"+i,f])]),form=add(node("form","filterbar"),search,sort,node("button",null,"Apply additional quality filters")),result=node("div","panel"),details=node("div","panel additional-quality-row-details");result.id=options.dossier?"additional-quality-dossier-results":"additional-quality-research-results";let page=1;
 function draw(){const q=search.querySelector("input").value.trim().toLowerCase(),mode=sort.querySelector("select").value;let match=rows.filter(x=>!q||String(x[0])===q||x[1].some(v=>v.toLowerCase().includes(q)));if(mode!=="ordinal"){const i=Number(mode.slice(6));need(Number.isInteger(i)&&i>=0&&i<s.fields.length,"Additional quality sort field");match=match.slice().sort((a,b)=>a[1][i].localeCompare(b[1][i])||a[0]-b[0])}
 const pages=Math.max(1,Math.ceil(match.length/25));page=Math.min(page,pages);const out=button("Export matching additional quality source records",()=>additionalQualityExport(k,match),"secondary");out.disabled=!match.length;
 const provider=additionalQualityHospital(k),identity=new Set(["Facility ID","Facility Name","Hospital Type","Address","City/Town","State","ZIP Code","County/Parish"]),preferred=["Measure ID","HCAHPS Measure ID","Measure Name","Measure Description","HCAHPS Question","HCAHPS Answer Description","Score","Rate","HCAHPS Answer Percent","Patient Survey Star Rating","Category","CEHRT ID","Meets criteria for promoting interoperability of EHRs","Start Date","End Date"],other=s.fields.filter(f=>!identity.has(f)&&!f.toLowerCase().includes("footnote")),cols=provider?[...new Set([...preferred.filter(f=>s.fields.includes(f)),...other])].slice(0,8):s.fields;
 const headers=["Source row",...(provider&&!options.dossier?["Hospital source identity"]:[]),...cols,"Details"],body=match.slice((page-1)*25,page*25).map(x=>{const [o,v]=x,r=provider?options.by?.get(additionalQualityKey(k,v)):null,open=button("View additional quality source row "+o,()=>{details.replaceChildren(additionalQualityDetails(m,k,x,options.refs));result.append(details);details.scrollIntoView({block:"nearest"})},"secondary compact");return [o,...(provider&&!options.dossier?[r?providerLink(r):additionalQualityGet(k,v,"Facility Name")]:[]),...cols.map(f=>generalValue(additionalQualityGet(k,v,f))),open]});
 const pager=add(node("div","pager"),node("span","page-count","Page "+page+" of "+pages));if(page>1)pager.append(button("Previous",()=>{page--;draw()},"secondary"));if(page<pages)pager.append(button("Next",()=>{page++;draw()},"secondary"));
 result.replaceChildren(node("p","small",n(match.length)+" matching additional quality source records of "+n(rows.length)+"."),add(controls(),out),match.length?table(headers,body):node("p","notice","No matching additional quality source rows in this selected scope."),pager);details.replaceChildren()}
 form.addEventListener("submit",e=>{e.preventDefault();page=1;draw()});sec.append(form,result);draw()
}
async function appendHospitalAdditionalQuality(r,signal,epoch){
 if(r.source!=="hospital")return;const sec=panel("CMS cancer-hospital and additional clinical quality",node("p","loading","Checking additional clinical source editions…"));sec.id="hospital-additional-quality";app.append(sec);
 try{const dirs=await directory("hospital",signal),by=new Map(dirs.map(x=>[x.state+":"+x.ccn,x]));if(epoch!==serial||signal.aborted)return;const kinds=additionalQualityChoices().filter(additionalQualityHospital),choice=field("Additional clinical dataset","additional_quality_category","supplemental-maternal-hospital",kinds.map(k=>[k,additionalQualityLabels[k]])),content=node("div","panel");content.id="additional-quality-dossier-content";let request=0;
 sec.replaceChildren(node("h2",null,"CMS cancer-hospital and additional clinical quality"),node("p","small",additionalQualityScope),link("Research cancer-hospital and additional clinical measures",route("hospital-additional-quality",{kind:"supplemental-maternal-hospital",state:r.state}),"button secondary"),choice,content);
 async function load(){const token=++request,k=choice.querySelector("select").value;content.dataset.ready="loading";content.replaceChildren(node("p","loading","Checking selected additional clinical source…"));
 try{const m=await additionalQualityManifest(additionalQualitySpecs[k].family,signal),[all,refs]=await Promise.all([additionalQualityRows(m,k,r.state,signal,by),additionalQualityRefs(m,k,signal)]);if(epoch!==serial||signal.aborted||token!==request)return;const rows=all.filter(x=>additionalQualityKey(k,x[1])===r.state+":"+r.ccn);content.replaceChildren(node("h3",null,additionalQualityLabels[k]),facts([["Exact matched source rows",n(rows.length)],["Source edition","2026-11-12"],["Dataset ID",additionalQualitySpecs[k].id]]));if(!rows.length)content.append(node("p","notice","No matching source rows for this hospital in this selected edition. No value or eligibility is inferred."));else additionalQualityTable(content,m,k,rows,{dossier:true,refs});content.dataset.kind=k;content.dataset.ready="true";sec.dataset.ready="true"}
 catch(e){if(epoch!==serial||signal.aborted||token!==request)return;content.replaceChildren(node("p","notice","Selected additional clinical source could not be verified. No value is inferred."));content.dataset.kind=k;content.dataset.ready="error";sec.dataset.ready="error"}}
 choice.querySelector("select").addEventListener("change",load);await load()
 }catch(e){if(epoch!==serial||signal.aborted)return;sec.replaceChildren(node("h2",null,"CMS cancer-hospital and additional clinical quality"),node("p","notice","Verified additional clinical source unavailable."));sec.dataset.ready="error"}
}

/* Verified ASC/IPF catalog and separate ASC factual pack: source-native wide rows; no ASC/hospital association. */
const catalogRoot="cms-hospital-catalog/",catalogPin="82edece9f03c1d5164ca1a9788799059cd4c7a16c94b196ec5303f8e521812f3";
const catalogASCKey="catalog-asc-quality-facility",catalogASCRoot="cms-held-factual-asc/",catalogASCPin="7b38e0a261edb626708270843e3caf36e1ff0cacf7215d08f1d62ce7c75c0dba";
const catalogLabels={"catalog-asc-quality-facility":"Ambulatory surgical center quality — Facility","catalog-ipf-facility":"Inpatient psychiatric facility quality — Facility","catalog-ipf-state":"Inpatient psychiatric facility quality — State benchmarks","catalog-asc-quality-state":"Ambulatory surgical center quality — State benchmarks","catalog-asc-quality-national":"Ambulatory surgical center quality — National benchmarks"};
const catalogScope="CMS November 12, 2026 edition. Separate psychiatric facility and ASC program and benchmark populations. Original measure-specific reporting periods, values and missingness are retained. Source rows are not unique physical sites, current compliance findings or individual patient records. ASC facility records retain source-native identities only; NPI is withheld. National IPF benchmarks are available as a separate source population in the hospital catalog workspace.";
const catalogCounts={"catalog-ipf-facility":[1411,78],"catalog-ipf-state":[52,44],"catalog-asc-quality-state":[54,34],"catalog-asc-quality-national":[1,37]};
const catalogProvider=k=>k==="catalog-ipf-facility";
const catalogASC=k=>k===catalogASCKey;
const catalogFacility=k=>catalogProvider(k)||catalogASC(k);
const catalogValue=(m,k,v,f)=>{const i=m.sources[k].fields.findIndex(x=>x.field===f);return i<0?"":v[i]};
const catalogKey=(m,k,v)=>catalogValue(m,k,v,"State").trim().toUpperCase()+":"+catalogValue(m,k,v,"Facility ID").trim().toUpperCase();
async function catalogManifest(signal){
 const m=await exact(catalogRoot+"manifest.json",catalogPin,signal),ks=Object.keys(catalogCounts).sort();
 need(m.format_version===1&&Object.keys(m.sources).sort().join("|")===ks.join("|")&&Object.keys(m.summary).sort().join("|")===ks.join("|")&&Object.keys(m.shards).length===56,"ASC/IPF manifest scope");
 for(const k of ks){const x=m.sources[k],q=m.summary[k],[rows,fields]=catalogCounts[k];need(x.edition==="2026-11-12"&&x.fields.length===fields&&x.withheld_fields.length===0&&new Set(x.fields.map(f=>f.field)).size===fields&&q.rows===rows&&q.public_fields===fields&&Object.values(m.shards).filter(p=>p.dataset===k).reduce((n,p)=>n+p.rows,0)===rows,"ASC/IPF source population")}
 need(Object.entries(m.shards).every(([name,p])=>ks.includes(p.dataset)&&name===p.dataset+"-"+p.group&&Number.isSafeInteger(p.rows)&&p.rows>0&&/^[a-f0-9]{64}$/.test(p.sha256)&&(catalogProvider(p.dataset)?/^(matched|unmatched)-[A-Z]{2}$/.test(p.group):p.group==="all")),"ASC/IPF shard grain");return m
}
async function catalogASCManifest(signal){
 const m=await exact(catalogASCRoot+"manifest.json",catalogASCPin,signal),k=catalogASCKey,x=m.sources[k],q=m.summary[k];
 need(m.format_version===1&&Object.keys(m.sources).join("|")===k&&Object.keys(m.summary).join("|")===k&&Object.keys(m.shards).length===54,"ASC facility manifest scope");
 need(x.dataset_id==="4jcv-atw7"&&x.edition==="2026-11-12"&&x.source_sha256==="1b3dd72de9e291b7b73845119499b62a8dfb09d8bc4243a6d6c78568a7635b14"&&x.fields.length===46&&x.fields.every((f,i)=>f.ordinal===(i<2?i+1:i+2)&&typeof f.field==="string"&&f.field!=="NPI")&&new Set(x.fields.map(f=>f.field)).size===46&&x.withheld_fields.join("|")==="NPI"&&q.rows===5786&&q.public_fields===46&&q.distinct_reported_provider_keys===5686&&q.association_states.asc_directory_not_qualified===5784&&q.association_states.unqualified_reported_key===2&&q.public_projection_sha256==="78e815f88e123e7fc9a6cc980ae392f5c1b21cbd6502ed40b31dd1d6ecb23cd0","ASC facility source population");
 need(Object.entries(m.shards).every(([name,p])=>p.dataset===k&&name===k+"-"+p.group&&/^unmatched-(?:[A-Z]{2}|unqualified)$/.test(p.group)&&Number.isSafeInteger(p.rows)&&p.rows>0&&/^[a-f0-9]{64}$/.test(p.sha256))&&Object.values(m.shards).reduce((n,p)=>n+p.rows,0)===5786,"ASC facility shard grain");return m
}
async function catalogRows(m,k,state,signal,by=new Map(),matchedOnly=false,onProgress=null){
 const src=m.sources[k],fields=src.fields.length,pop=m.summary[k].rows,pins=Object.entries(m.shards).filter(([,p])=>p.dataset===k&&(!catalogFacility(k)||((!state||p.group.endsWith("-"+state))&&(!matchedOnly||p.group.startsWith("matched-")))));
 const readShard=async([name,p])=>{
 const x=await exact((catalogASC(k)?catalogASCRoot:catalogRoot)+"shards/"+name+".json",p.sha256,signal),d=x.dictionary;
 need(x.format_version===1&&x.dataset===k&&x.group===p.group&&x.source_sha256===src.source_sha256&&Array.isArray(d)&&d.every(v=>typeof v==="string")&&new Set(d).size===d.length&&Array.isArray(x.rows)&&x.rows.length===p.rows,"ASC/IPF shard contract");
 let previous=0;const used=new Set(),rows=x.rows.map(row=>{need(Array.isArray(row)&&row.length===fields+1&&Number.isSafeInteger(row[0])&&row[0]>previous&&row[0]<=pop&&row.slice(1).every(i=>Number.isInteger(i)&&i>=0&&i<d.length),"ASC/IPF source row");previous=row[0];row.slice(1).forEach(i=>used.add(i));const v=row.slice(1).map(i=>d[i]);if(catalogProvider(k))need(catalogValue(m,k,v,"State").trim().toUpperCase()===p.group.slice(-2)&&by.has(catalogKey(m,k,v))===p.group.startsWith("matched-") ,"ASC/IPF association contract");if(catalogASC(k)){const st=catalogValue(m,k,v,"State").trim().toUpperCase();need(p.group==="unmatched-"+(/^[A-Z]{2}$/.test(st)?st:"unqualified"),"ASC source-only jurisdiction contract")}return [row[0],v,p.group]});need(used.size===d.length,"ASC/IPF dictionary parity");return rows
 };
 const pieces=[];
 // The national ASC projection contains 54 separately pinned assets. Bound
 // fan-out independently of the browser's connection scheduling; validate all
 // shards before exposing a complete population, search or export.
 const width=catalogASC(k)?8:Math.max(1,pins.length);
 for(let i=0;i<pins.length;i+=width){
  signal.throwIfAborted();
  const batch=await Promise.all(pins.slice(i,i+width).map(readShard));
  signal.throwIfAborted();pieces.push(...batch);
  if(onProgress)onProgress(pieces.length,pins.length);
 }
 const all=pieces.flat().sort((a,b)=>a[0]-b[0]);need(new Set(all.map(x=>x[0])).size===all.length,"Duplicate ASC/IPF source ordinal");if(catalogASC(k)&&!state&&!matchedOnly)need(all.length===pop&&all.every((x,i)=>x[0]===i+1),"ASC facility full source ordinal parity");return !catalogFacility(k)&&state&&src.fields.some(f=>f.field==="State")?all.filter(x=>catalogValue(m,k,x[1],"State")===state):all
}
function catalogExport(m,k,rows){const s=m.sources[k];csv("facilitysignal-"+k+".csv",[["Source edition","Dataset ID","Source SHA-256","Source ordinal",...s.fields.map(f=>f.field)],...rows.map(([o,v])=>[s.edition,s.dataset_id,s.source_sha256,o,...v])])}
function catalogDetails(m,k,row){
 const [o,v,g]=row,s=m.sources[k],sec=panel("ASC/IPF source record "+o,facts([["Source edition",s.edition],["Dataset ID",s.dataset_id],["Reporting grain",s.grain],["Association",catalogASC(k)?(/^[A-Z0-9]{10}$/.test(catalogValue(m,k,v,"Facility ID").trim().toUpperCase())?"ASC source identity only; unlinked":"Unqualified reported ASC key; unlinked"):catalogProvider(k)?(g.startsWith("matched-")?"Exact reported CCN/state candidate":"No exact CCN/state candidate; unlinked"):"Separate benchmark population"],...(catalogASC(k)?[["Withheld field","NPI — organizational identity not qualified"]]:[])]),facts([["Source SHA-256",s.source_sha256]]));
 const fields=table(["Original source field","Published value","Source unit / semantics"],s.fields.map((f,i)=>[f.field,generalValue(v[i]),f.unit]));fields.classList.add("catalog-fields");sec.append(fields,node("p","small","Field definitions retain publisher column semantics; detailed measure interpretation remains separate. No cross-measure or cross-period comparison is inferred."),button("Export this ASC/IPF source record",()=>catalogExport(m,k,[row]),"secondary"));return sec
}
function catalogSortMode(value,len){return /^field:\d{1,3}$/.test(value||"")&&Number(value.slice(6))<len?value:"ordinal"}
function catalogPageNumber(value){return /^\d{1,5}$/.test(value||"")?Math.max(1,Number(value)):1}
function catalogResearchOrigin(k,state,q,sort,page){return route("hospital-catalog-quality",{kind:k,state,q,sort:sort==="ordinal"?"":sort,page:page>1?page:""})}
function catalogTable(sec,m,k,rows,opts={}){
 const src=m.sources[k],provider=catalogFacility(k),search=field("Search all original source fields","catalog_q",opts.query||""),sort=field("Sort by original field (literal order)","catalog_sort",catalogSortMode(opts.sort,src.fields.length),[["ordinal","Publisher row order"],...src.fields.map((f,i)=>["field:"+i,f.field])]),form=add(node("form","filterbar"),search,sort,node("button",null,"Apply ASC/IPF filters")),result=node("div","panel"),details=node("div","panel");result.id=opts.dossier?"catalog-dossier-results":"catalog-research-results";details.classList.add("catalog-row-details");const input=search.querySelector("input");input.maxLength=100;let page=catalogPageNumber(opts.page);
 function draw(remember=false){const query=input.value.trim().slice(0,100),q=query.toLowerCase(),mode=catalogSortMode(sort.querySelector("select").value,src.fields.length);let match=rows.filter(([o,v])=>!q||String(o)===q||v.some(x=>x.toLowerCase().includes(q)));if(mode!=="ordinal"){const i=Number(mode.slice(6));need(Number.isInteger(i)&&i>=0&&i<src.fields.length,"Invalid ASC/IPF sort");match=match.slice().sort((a,b)=>a[1][i].localeCompare(b[1][i])||a[0]-b[0])}const pages=Math.max(1,Math.ceil(match.length/25));page=Math.min(page,pages);
 const origin=opts.dossier?undefined:catalogResearchOrigin(k,opts.state,query,mode,page);
 if(origin&&remember&&origin!==location.hash)history.replaceState(history.state,"",origin);
 const out=button("Export matching ASC/IPF source records",()=>catalogExport(m,k,match),"secondary");out.disabled=!match.length;
 const cols=src.fields.map(f=>f.field).filter(f=>!["Facility ID","Facility Name","Address","City/Town","ZIP Code","County/Parish"].includes(f)).slice(0,provider?3:5);
 const body=match.slice((page-1)*25,page*25).map(row=>{const [o,v,g]=row,r=provider&&g.startsWith("matched-")?opts.by?.get(catalogKey(m,k,v)):null;return [o,...(provider&&!opts.dossier?[r?providerLink(r,origin):catalogValue(m,k,v,"Facility Name"),g.startsWith("matched-")?"Exact candidate":"Unlinked"]:[]),...cols.map(f=>generalValue(catalogValue(m,k,v,f))),button("View ASC/IPF source row "+o,()=>{details.replaceChildren(catalogDetails(m,k,row));result.append(details);details.scrollIntoView({block:"nearest"})},"secondary compact")]});
 const pager=add(node("div","pager"),node("span","page-count","Page "+page+" of "+pages));if(page>1)pager.append(button("Previous",()=>{page--;draw(true)},"secondary"));if(page<pages)pager.append(button("Next",()=>{page++;draw(true)},"secondary"));
 result.replaceChildren(node("p","small",n(match.length)+" matching ASC/IPF source records of "+n(rows.length)+"."),out,match.length?table(["Source row",...(provider&&!opts.dossier?["Facility source identity","Association"]:[]),...cols,"Details"],body):node("p","notice","No matching source rows in this selected scope."),pager);details.replaceChildren()}
 form.addEventListener("submit",e=>{e.preventDefault();page=1;draw(true)});sec.append(form,result);draw()
}
async function catalogResearch(p,signal,epoch){
 const k=p.kind||"catalog-ipf-facility",state=p.state||"",q=p.q||"";need(Object.hasOwn(catalogLabels,k)&&(!state||baseline.manifest.jurisdictions.includes(state))&&q.length<=100,"Invalid ASC/IPF scope");
 app.append(pagehead("Discover / CMS ASC and psychiatric quality","Research ASC and psychiatric quality",catalogScope));
 const form=add(node("form","filterbar"),field("Publisher dataset","kind",k,Object.entries(catalogLabels)),field("Jurisdiction","state",state,stateOpts()),node("button",null,"Open ASC/IPF dataset"));form.addEventListener("submit",e=>{e.preventDefault();set("hospital-catalog-quality",Object.fromEntries(new FormData(form)))});app.append(panel("Choose source dataset",form,node("p","small","National ASC benchmarks are not jurisdiction-filtered; facility and benchmark records remain separate.")));
 const progress=catalogASC(k)?node("p","notice","Checking the pinned CMS source edition…"):null;
 if(progress){progress.id="catalog-asc-loading";progress.setAttribute("role","status");app.append(progress);}
 const m=await (catalogASC(k)?catalogASCManifest(signal):catalogManifest(signal)),dirs=catalogProvider(k)?await directory("hospital",signal):[],by=new Map(dirs.map(x=>[x.state+":"+x.ccn,x])),rows=await catalogRows(m,k,state,signal,by,false,progress?(done,total)=>{if(epoch===serial&&!signal.aborted)progress.textContent="Verified "+done+" of "+total+" CMS source files."}:null);if(epoch!==serial||signal.aborted)return;
 if(progress)progress.remove();
 const sec=panel(catalogLabels[k],facts([["Complete source population",n(m.summary[k].rows)],[catalogASC(k)?"Qualified source fields":"Original source fields",m.sources[k].fields.length],...(catalogASC(k)?[["Withheld fields","1 — NPI"],["Directory associations","None — ASC identity not qualified"]]:[]),["Source edition",m.sources[k].edition],["Dataset ID",m.sources[k].dataset_id]]));app.append(sec);catalogTable(sec,m,k,rows,{query:q,state,sort:p.sort,page:p.page,by});sec.dataset.catalogKind=k
}
/* Final current CMS hospital catalog — exact independent delivery candidates, separate source grains. */
const finalCatalogPacks={"structured":["cms-hospital-remaining-structured/","29cc4cce39e7a4f1a10c07d00b58473cf9e208f2ba6b787f927134b3fff93c0c",128],"vha":["cms-hospital-remaining-vha/","000c5443bbf2af551f2eb8b44b09d804b65a89bb46e20827f5287643ef1c85f3",147],"updates":["cms-update-cells/","fffb459ebdd90f0846f2f787e47cf1701dc797b3a8399461cc92fdf2d573ee0d",1]};
const finalCatalogSpecs={"remaining-birthing-map":{"family":"structured","label":"Birthing-friendly hospital map — reported locations","association":"reported-geocode","id":"hbf-map","sha":"e0c82788a826d5f4f6a1df7d97b96178af3a01c878cc9acfa844eb57943e01ae","rows":2242,"fields":["name","addr","city","state","zip","lat","lon"],"ordinals":[1,2,3,4,5,6,7],"withheld":[],"states":{"not_provider_grain":2242},"projection":"193423ece18d944b5760c9694d35c7ca854af0509ddcdee253fb4acd4b4c54b4"},"remaining-cjr-provider":{"family":"structured","label":"Comprehensive Care for Joint Replacement — provider records","association":"ccn-only","id":"tqkv-mgxq","sha":"fedebc2d26b7affca6c13eb3adabe3b8aa7baf96d034f748214a12567876da08","rows":320,"fields":["Facility ID","Facility Name","MSA","MSA Title","HCAHPS HLMR","HCAHPS HLMR Percentile","HCAHPS Start Date","HCAHPS End Date","HCAHPS Footnote","COMP-HIP-KNEE","COMP-HIP-KNEE Percentile","COMP Start Date","COMP End Date","COMP Footnote","PRO","PRO Start Date","PRO End Date","Reconciliation Footnote"],"ordinals":[1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18],"withheld":[],"states":{"reported_ccn_only_no_state":320},"projection":"6af3854118530bccf514c38ce5f5a06e3a8475b949dd129e35394ea05150d9f4"},"remaining-ipf-national":{"family":"structured","label":"Inpatient psychiatric facility quality — national benchmarks","association":"benchmark","id":"s5xg-sys6","sha":"c7f5614ccf5bf5458fd7dffb4b2e6deebc1184b7a941df0c088f508a92ed4204","rows":1,"fields":["HBIPS-2 Measure Description","N HBIPS-2 Overall Rate Per 1000","N HBIPS-2 Overall Num","N HBIPS-2 Overall Den","HBIPS-3 Measure Description","N HBIPS-3 Overall Rate Per 1000","N HBIPS-3 Overall Num","N HBIPS-3 Overall Den","SMD Measure Description","N SMD %","SMD Top 10%","SUB-2/-2a Measure Description","N SUB-2 %","SUB-2 Top 10%","N SUB-2a %","SUB-2a Top 10%","SUB-3/-3a Measure Description","N SUB-3 %","SUB-3 Top 10%","N SUB-3a %","SUB-3a Top 10%","TOB-3/-3a Measure Description","N TOB-3 %","TOB-3 Top 10%","N TOB-3a %","TOB-3a Top 10%","TR-1 Measure Description","N TR-1 %","TR-1 Top 10%","Start Date","End Date","FAPH Measure Description","N FAPH-30 %","FAPH-30 Top 10%","N FAPH-7 %","FAPH-7 Top 10%","FAPH Measure Start Date","FAPH Measure End Date","MedCont Measure Description","MedCont %","MedCont Top 10%","N MedCont Measure Start Date","N MedCont Measure End Date","READM-30-IPF Measure Desc","READM-30-IPF National Rate","N READM-30-IPF # IPFs Worse","N READM-30-IPF # IPFs Same","N READM-30-IPF # IPFs Better","N READM-30-IPF # IPFs Too Few","READM-30-IPF Start Date","READM-30-IPF End Date","IMM-2 Measure Description","N IMM-2 %","IMM-2 Top 10%","Flu Season Start Date","Flu Season End Date"],"ordinals":[1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50,51,52,53,54,55,56],"withheld":[],"states":{"not_provider_grain":1},"projection":"11b01337d5dce9c8864c4781dad6f3b3e2079a19a10cad08a48c85401c42bf87"},"remaining-maternal-national":{"family":"structured","label":"Maternal health — national benchmarks","association":"benchmark","id":"anxg-51lp","sha":"e71ac92e9b5e74cd998449176704fbe9eacd038b77e25dc8272148799a5c98d3","rows":10,"fields":["Measure ID","Measure Name","Score","Footnote","Start Date","End Date"],"ordinals":[1,2,3,4,5,6],"withheld":[],"states":{"not_provider_grain":10},"projection":"ed582038c3777e47b63240b4230bde6a5b96d0703dbe8abe0dfb2c9a9459fd4b"},"remaining-maternal-state":{"family":"structured","label":"Maternal health — state benchmarks","association":"benchmark","id":"by6q-6tc4","sha":"dd27ef490f8a8f773abd6b6462fe68bd67cf5870bf2bc60f9c67d8ee090f05f0","rows":504,"fields":["State","Measure ID","Measure Name","Score","Footnote","Start Date","End Date"],"ordinals":[1,2,3,4,5,6,7],"withheld":[],"states":{"not_provider_grain":504},"projection":"f8841d9a98519614d7b04323844c8f0384e52ae0c2700351c85805918371eb99"},"remaining-psi-precision":{"family":"structured","label":"Patient safety indicators — precision","association":"hospital","id":"muwa-iene","sha":"238b483415f7d947d111ef8b6e82ad337863c3623908de589aef63da2eecd7d6","rows":52305,"fields":["Facility ID","Facility Name","Address","City/Town","State","ZIP Code","County/Parish","Measure ID","Measure Name","Rate","Footnote","Start Date","End Date"],"ordinals":[1,2,3,4,5,6,7,8,9,10,11,12,13],"withheld":[],"states":{"one_exact_ccn_state_candidate":52305},"projection":"5c8cc6a95cd480ad204dda97973b9104d3d83f2d66400654bbb36fafbd0540e8"},"remaining-reh-imaging-national":{"family":"structured","label":"Rural emergency hospital imaging — national benchmarks","association":"benchmark","id":"zt3q-3e1z","sha":"a786d125bc74a699c6bfa362a250a57c777ed208e24cb7b4165affb3cee13357","rows":1,"fields":["Measure ID","Measure Name","Score","Footnote","Start Date","End Date"],"ordinals":[1,2,3,4,5,6],"withheld":[],"states":{"not_provider_grain":1},"projection":"2018ede725f4824076eac16869c014f55e1a8b3102b05505cf131c76f1f37308"},"remaining-spending-claim":{"family":"structured","label":"Medicare spending per episode — claim type","association":"hospital","id":"nrth-mfg3","sha":"b48954a77373199480e5c1cc1b160f7f92ad90a934316e3099b75dd23b13ee52","rows":63646,"fields":["Facility Name","Facility ID","State","Period","Claim Type","Avg Spndg Per EP Hospital","Avg Spndg Per EP State","Avg Spndg Per EP National","Percent of Spndg Hospital","Percent of Spndg State","Percent of Spndg National","Start Date","End Date"],"ordinals":[1,2,3,4,5,6,7,8,9,10,11,12,13],"withheld":[],"states":{"no_exact_ccn_state_candidate":704,"one_exact_ccn_state_candidate":62942},"projection":"9f790e67a2480dc75d2708c52fe184d7284cdba8841ff83fb6ae9b02d184a341"},"remaining-vha-behavioral":{"family":"vha","label":"Veterans Health Administration — behavioral health","association":"vha","id":"6qxe-iqz8","sha":"a6e0c64a4c9c66be76e84ea84c5ddd99e4f1ee713f12bde5a06a1197ac604f42","rows":660,"fields":["Facility ID","Facility Name","Address","City/Town","State","ZIP Code","County/Parish","Condition","Measure ID","Measure Name","Score","Sample","Footnote","Start Date","End Date"],"ordinals":[1,2,3,4,5,6,7,9,10,11,12,13,14,15,16],"withheld":["Telephone Number"],"states":{"vha_directory_not_qualified":660},"projection":"54ee9644096ba0ff352e7594a8474409ae10f20b4ba64756f97a9dee88537458"},"remaining-vha-provider":{"family":"vha","label":"Veterans Health Administration — provider records","association":"vha","id":"uyx4-5s7f","sha":"38f66d4778899952199796835fb747d8aaab2ae15ff00d8dbed66894718a2dcd","rows":132,"fields":["Facility ID","Facility Name","Address","City/Town","State","ZIP Code","County/Parish","Hospital Type","Hospital Ownership","Emergency Services","Hospital overall rating","Hospital overall rating footnote"],"ordinals":[1,2,3,4,5,6,7,9,10,11,12,13],"withheld":["Telephone Number"],"states":{"vha_directory_not_qualified":132},"projection":"e7beb5a367320823a59f1f95da4c8cac134cfdce823d69cd0401fa705b825251"},"remaining-vha-timely":{"family":"vha","label":"Veterans Health Administration — timely and effective care","association":"vha","id":"ptds-r8im","sha":"37994d190cfabb4a9b6bff6f787a25c7d5e8e30273bb6734aaf72a9aaef74408","rows":2112,"fields":["Facility ID","Facility Name","Address","City/Town","State","ZIP Code","County/Parish","Condition","Measure ID","Measure Name","STTag","Score","Sample","Footnote","Start Date","End Date"],"ordinals":[1,2,3,4,5,6,7,9,10,11,12,13,14,15,16,17],"withheld":["Telephone Number"],"states":{"vha_directory_not_qualified":2112},"projection":"ebb8e9e7d01b4e02bd58a5fbe3cbf841a327b7ee79a0a962fb36d97dcf5f8d2e"},"catalog-data-updates":{"family":"updates","label":"CMS dataset update register","association":"update","id":"bzsr-4my4","sha":"7c5d19a3fe5c3b4c77aa790e70e555b369e40b88b31214243050c71869b493d0","rows":1305,"fields":["https://data.cms.gov/provider-data/ location affected","Downloadable CSV revised file affected","Data Last Updated"],"ordinals":[1,2,3],"withheld":["Data Last Updated Details"],"states":null,"projection":"270d38d978fda19056cd8f121be88fca35f9aa33ff4b23ed3bcdcbb390a9d8e1"}};
const finalCatalogScope="CMS November 12, 2026 edition. Publisher-specific measure, benchmark, reported location and metadata rows retain their exact source values, units and dates. Only exact reported hospital CCN/state candidates link to hospital dossiers. VHA, CJR CCN-only records, reported geocodes and aggregate or update records remain unlinked. Withheld values are not zero, missing publisher values or evidence of noncompliance.";
const finalCatalogValue=(m,k,v,f)=>{const i=m.sources[k].fields.findIndex(x=>x.field===f);return i<0?"":v[i]};
const finalCatalogState=(m,k,v)=>String(finalCatalogValue(m,k,v,"State")||finalCatalogValue(m,k,v,"state")).trim().toUpperCase();
const finalCatalogKey=(m,k,v)=>finalCatalogState(m,k,v)+":"+String(finalCatalogValue(m,k,v,"Facility ID")).trim().toUpperCase();
const finalCatalogGrouped=k=>["hospital","vha"].includes(finalCatalogSpecs[k].association);
const finalCatalogCell=v=>v===null?"Withheld — publication guard":generalValue(v);
async function finalCatalogManifest(f,signal){
 const [dir,pin,count]=finalCatalogPacks[f],m=await exact(dir+"manifest.json",pin,signal),ks=Object.keys(finalCatalogSpecs).filter(k=>finalCatalogSpecs[k].family===f).sort();
 need(m.format_version===1&&Object.keys(m.sources).sort().join("|")===ks.join("|")&&Object.keys(m.summary).sort().join("|")===ks.join("|")&&Object.keys(m.shards).length===count,"Final CMS catalog manifest scope");
 for(const k of ks){const x=m.sources[k],q=m.summary[k],s=finalCatalogSpecs[k];need(x.edition==="2026-11-12"&&x.dataset_id===s.id&&x.source_sha256===s.sha&&x.fields.map(v=>v.field).join("|")===s.fields.join("|")&&x.fields.map(v=>v.ordinal).join("|")===s.ordinals.join("|")&&x.withheld_fields.join("|")===s.withheld.join("|")&&q.rows===s.rows&&q.public_fields===s.fields.length&&(q.literal_sha256||q.public_projection_sha256)===s.projection&&Object.values(m.shards).filter(p=>p.dataset===k).reduce((n,p)=>n+p.rows,0)===s.rows,"Final CMS catalog source contract");
 if(s.states)need(Object.keys(s.states).sort().join("|")===Object.keys(q.association_states).sort().join("|")&&Object.entries(s.states).every(([a,b])=>q.association_states[a]===b),"Final CMS catalog association summary");
 else need(q.field_guard_counts.location.fail===18&&q.field_guard_counts.filename.fail===72&&q.field_guard_counts.date.fail===0&&q.published_blank_counts.location===1&&q.withheld_narrative_rows===1305,"CMS update publication guard summary");
 }
 need(Object.entries(m.shards).every(([name,p])=>{if(!ks.includes(p.dataset)||!Number.isSafeInteger(p.rows)||p.rows<=0||!/^[a-f0-9]{64}$/.test(p.sha256))return false;const k=p.dataset,s=finalCatalogSpecs[k];return (s.association==="update"?name==="update-metadata-all"&&p.group==="all":name===k+"-"+p.group&&(s.association==="hospital"?/^(matched|unmatched)-[A-Z]{2}$/.test(p.group):s.association==="vha"?/^vha-unlinked-[A-Z]{2}$/.test(p.group):s.association==="ccn-only"?p.group==="ccn-only":p.group==="all"))}),"Final CMS catalog shard scope");return m
}
async function finalCatalogRows(m,k,state,signal,by=new Map(),matchedOnly=false){
 const s=finalCatalogSpecs[k],src=m.sources[k],pins=Object.entries(m.shards).filter(([,p])=>p.dataset===k&&(!finalCatalogGrouped(k)||((!state||p.group.endsWith("-"+state))&&(!matchedOnly||p.group.startsWith("matched-")))));
 const pieces=await Promise.all(pins.map(async([name,p])=>{const x=await exact(finalCatalogPacks[s.family][0]+"shards/"+name+".json",p.sha256,signal),d=x.dictionary;need(x.format_version===1&&x.dataset===k&&x.group===p.group&&x.source_sha256===s.sha&&Array.isArray(x.rows)&&x.rows.length===p.rows,"Final CMS catalog shard contract");
 const update=s.association==="update";if(!update)need(Array.isArray(d)&&d.every(v=>typeof v==="string")&&new Set(d).size===d.length,"Final CMS catalog dictionary contract");
 let previous=0;const used=new Set(),rows=x.rows.map(row=>{need(Array.isArray(row)&&row.length===src.fields.length+1&&Number.isSafeInteger(row[0])&&row[0]>previous&&row[0]<=s.rows,"Final CMS catalog row ordinal");previous=row[0];
 let v;if(update){v=row.slice(1);need(v.every((x,i)=>typeof x==="string"||(i<2&&x===null)),"CMS update publication cell contract")}else{need(row.slice(1).every(i=>Number.isSafeInteger(i)&&i>=0&&i<d.length),"Final CMS catalog source field");row.slice(1).forEach(i=>used.add(i));v=row.slice(1).map(i=>d[i])}
 if(s.association==="hospital")need(finalCatalogState(m,k,v)===p.group.slice(-2)&&by.has(finalCatalogKey(m,k,v))===p.group.startsWith("matched-"),"Final CMS catalog hospital association");
 if(s.association==="vha")need(finalCatalogState(m,k,v)===p.group.slice(-2),"VHA source jurisdiction");
 return [row[0],v,p.group]});if(!update)need(used.size===d.length,"Final CMS catalog dictionary parity");return rows}));
 const all=pieces.flat().sort((a,b)=>a[0]-b[0]);need(new Set(all.map(r=>r[0])).size===all.length,"Duplicate final CMS catalog ordinal");
 if(!finalCatalogGrouped(k)||(!state&&!matchedOnly))need(all.length===s.rows&&all.every((r,i)=>r[0]===i+1),"Final CMS catalog population parity");
 if(s.association==="update")need(all.filter(r=>r[1][0]===null).length===18&&all.filter(r=>r[1][1]===null).length===72&&all.filter(r=>r[1][0]==="").length===1&&all.every(r=>r[1][2]!==null),"CMS update publication cell parity");
 return !finalCatalogGrouped(k)&&state&&s.fields.some(f=>f==="State"||f==="state")?all.filter(r=>finalCatalogState(m,k,r[1])===state):all
}
function finalCatalogAssociation(k,g){const a=finalCatalogSpecs[k].association;return a==="hospital"?(g.startsWith("matched-")?"Exact reported CCN/state candidate":"No exact CCN/state candidate; unlinked"):a==="vha"?"VHA source-native identity; unlinked":a==="ccn-only"?"Reported CCN only; no qualified state association":a==="reported-geocode"?"Publisher-reported coordinates; not a verified property or provider link":a==="update"?"Publisher metadata; not facility evidence":"Separate benchmark population"}
function finalCatalogExport(m,k,rows){const s=m.sources[k],update=finalCatalogSpecs[k].association==="update";csv("facilitysignal-"+k+".csv",[["Source edition","Dataset ID","Source SHA-256","Source ordinal",...s.fields.map(f=>f.field),...(update?s.fields.map(f=>f.field+" — cell disposition"):[])],...rows.map(([o,v])=>[s.edition,s.dataset_id,s.source_sha256,o,...v,...(update?v.map(x=>x===null?"guard_withheld":x===""?"publisher_blank":"published_literal"):[])])])}
function finalCatalogDetails(m,k,row){const [o,v,g]=row,s=m.sources[k],sec=panel("CMS source record "+o,facts([["Source edition",s.edition],["Dataset ID",s.dataset_id],["Reporting grain",s.grain],["Association",finalCatalogAssociation(k,g)],...(s.withheld_fields.length?[["Withheld original fields",s.withheld_fields.join("; ")]]:[])]),facts([["Source SHA-256",s.source_sha256]]));const fields=table(["Original source field","Published value","Source unit / semantics"],s.fields.map((f,i)=>[f.field,finalCatalogCell(v[i]),f.unit]));fields.classList.add("final-catalog-fields");sec.append(fields,node("p","small","Values and source semantics are reported literals; missing and withheld cells are distinct. No cross-measure or cross-period interpretation is inferred."),button("Export this CMS source record",()=>finalCatalogExport(m,k,[row]),"secondary"));return sec}
function finalCatalogTable(sec,m,k,rows,opts={}){
 const s=finalCatalogSpecs[k],src=m.sources[k],identity=s.fields.includes("Facility Name"),search=field("Search all published source fields","final_catalog_q",opts.query||""),sort=field("Sort by original field (literal order)","final_catalog_sort","ordinal",[["ordinal","Publisher row order"],...s.fields.map((f,i)=>["field:"+i,f])]),form=add(node("form","filterbar"),search,sort,node("button",null,"Apply final catalog filters")),result=node("div","panel"),details=node("div","panel");result.id=opts.dossier?"final-catalog-dossier-results-"+k:"final-catalog-research-results";details.classList.add("catalog-row-details","final-catalog-row-details");let page=1;
 function draw(){const q=search.querySelector("input").value.trim().toLowerCase(),mode=sort.querySelector("select").value;let match=rows.filter(([o,v])=>!q||String(o)===q||v.some(x=>x!==null&&x.toLowerCase().includes(q)));if(mode!=="ordinal"){const i=Number(mode.slice(6));need(Number.isInteger(i)&&i>=0&&i<s.fields.length,"Invalid final catalog sort");match=match.slice().sort((a,b)=>String(a[1][i]??"").localeCompare(String(b[1][i]??""))||a[0]-b[0])}
 const pages=Math.max(1,Math.ceil(match.length/25));page=Math.min(page,pages);const out=button("Export matching final catalog source records",()=>finalCatalogExport(m,k,match),"secondary");out.disabled=!match.length;
 const cols=s.fields.filter(f=>!identity||!["Facility ID","Facility Name","Address","City/Town","ZIP Code","County/Parish"].includes(f)).slice(0,identity?3:5),body=match.slice((page-1)*25,page*25).map(row=>{const [o,v,g]=row,r=s.association==="hospital"&&g.startsWith("matched-")?opts.by?.get(finalCatalogKey(m,k,v)):null;return [o,...(identity&&!opts.dossier?[r?providerLink(r):finalCatalogValue(m,k,v,"Facility Name"),finalCatalogAssociation(k,g)]:[]),...cols.map(f=>finalCatalogCell(finalCatalogValue(m,k,v,f))),button("View final catalog source row "+o,()=>{details.replaceChildren(finalCatalogDetails(m,k,row));result.append(details);details.scrollIntoView({block:"nearest"})},"secondary compact")]});
 const pager=add(node("div","pager"),node("span","page-count","Page "+page+" of "+pages));if(page>1)pager.append(button("Previous",()=>{page--;draw()},"secondary"));if(page<pages)pager.append(button("Next",()=>{page++;draw()},"secondary"));
 result.replaceChildren(node("p","small",n(match.length)+" matching final catalog source records of "+n(rows.length)+"."),out,match.length?table(["Source row",...(identity&&!opts.dossier?["Facility source identity","Association"]:[]),...cols,"Details"],body):node("p","notice","No matching source rows in this selected scope."),pager);details.replaceChildren()}
 form.addEventListener("submit",e=>{e.preventDefault();page=1;draw()});sec.append(form,result);draw()
}
async function finalCatalogResearch(p,signal,epoch){
 const k=p.kind||"remaining-psi-precision",state=p.state||"",q=p.q||"";need(Object.hasOwn(finalCatalogSpecs,k)&&(!state||baseline.manifest.jurisdictions.includes(state))&&q.length<=100,"Invalid final CMS catalog scope");const s=finalCatalogSpecs[k];
 app.append(pagehead("Discover / CMS hospital catalog","Research hospital catalog sources",finalCatalogScope));
 const form=add(node("form","filterbar"),field("Publisher dataset","kind",k,Object.entries(finalCatalogSpecs).map(([k,v])=>[k,v.label])),field("Jurisdiction","state",state,stateOpts()),node("button",null,"Open CMS catalog dataset"));form.addEventListener("submit",e=>{e.preventDefault();set("hospital-final-catalog",Object.fromEntries(new FormData(form)))});app.append(panel("Choose source dataset",form,node("p","small","Jurisdiction filtering is applied only to source records reporting a state. National benchmarks, CCN-only and update metadata retain their full publisher population.")));
 const m=await finalCatalogManifest(s.family,signal),dirs=s.association==="hospital"?await directory("hospital",signal):[],by=new Map(dirs.map(x=>[x.state+":"+x.ccn,x])),rows=await finalCatalogRows(m,k,state,signal,by);if(epoch!==serial||signal.aborted)return;
 const sec=panel(s.label,facts([["Complete source population",n(s.rows)],["Published source fields",s.fields.length],["Source edition",m.sources[k].edition],["Dataset ID",s.id],["Reporting grain",m.sources[k].grain],...(s.withheld.length?[["Withheld original fields",s.withheld.join("; ")]]:[]),...(s.association==="update"?[["Guard-withheld metadata cells","90 (18 location, 72 filename)"],["Source blank locations",1]]:[])]));app.append(sec);finalCatalogTable(sec,m,k,rows,{query:q,by})
}
async function appendFinalCatalog(r,signal,epoch){
 if(r.source!=="hospital")return;const sec=panel("CMS patient safety precision and episode spending",node("p","loading","Checking verified source rows…"));sec.id="hospital-final-catalog";app.append(sec);
 try{const m=await finalCatalogManifest("structured",signal),dirs=await directory("hospital",signal),by=new Map(dirs.map(x=>[x.state+":"+x.ccn,x]));if(epoch!==serial||signal.aborted)return;sec.replaceChildren(node("h2",null,"CMS patient safety precision and episode spending"),node("p","small",finalCatalogScope));
 for(const k of ["remaining-psi-precision","remaining-spending-claim"]){const s=finalCatalogSpecs[k],sub=panel(s.label,link("Research "+s.label,route("hospital-final-catalog",{kind:k,state:r.state}),"button secondary"));sub.id="final-catalog-dossier-"+k;sec.append(sub);
 try{const all=await finalCatalogRows(m,k,r.state,signal,by,true);if(epoch!==serial||signal.aborted)return;const rows=all.filter(x=>finalCatalogKey(m,k,x[1])===r.state+":"+r.ccn);sub.append(facts([["Exact matched source rows",n(rows.length)],["Source edition",m.sources[k].edition]]));if(rows.length)finalCatalogTable(sub,m,k,rows,{dossier:true,by});else sub.append(node("p","notice","No matching source rows in this edition; no eligibility or value inferred."));sub.dataset.ready="true"}catch(e){if(epoch!==serial||signal.aborted)return;sub.append(node("p","notice","Verified source unavailable; no value inferred."));sub.dataset.ready="error"}}
 sec.dataset.ready="true"
 }catch(e){if(epoch!==serial||signal.aborted)return;sec.replaceChildren(node("h2",null,"CMS patient safety precision and episode spending"),node("p","notice","Verified source manifest unavailable; no value inferred."));sec.dataset.ready="error"}
}

async function appendHospitalCatalog(r,signal,epoch){
 if(r.source!=="hospital")return;const sec=panel("CMS inpatient psychiatric facility quality",node("p","loading","Checking verified psychiatric quality source…"));sec.id="hospital-catalog-quality";app.append(sec);
 try{const k="catalog-ipf-facility",m=await catalogManifest(signal),dirs=await directory("hospital",signal),by=new Map(dirs.map(x=>[x.state+":"+x.ccn,x])),all=await catalogRows(m,k,r.state,signal,by,true);if(epoch!==serial||signal.aborted)return;const rows=all.filter(x=>catalogKey(m,k,x[1])===r.state+":"+r.ccn);
 sec.replaceChildren(node("h2",null,"CMS inpatient psychiatric facility quality"),node("p","small",catalogScope),facts([["Exact matched source rows",n(rows.length)],["Source edition",m.sources[k].edition]]),link("Research psychiatric facility quality",route("hospital-catalog-quality",{kind:k,state:r.state}),"button secondary"),link("Research psychiatric state benchmarks",route("hospital-catalog-quality",{kind:"catalog-ipf-state",state:r.state}),"button secondary"));
 if(rows.length)catalogTable(sec,m,k,rows,{dossier:true,by});else sec.append(node("p","notice","No matching psychiatric program source row in this edition. No eligibility or value is inferred."));sec.dataset.ready="true"
 }catch(e){if(epoch!==serial||signal.aborted)return;sec.replaceChildren(node("h2",null,"CMS inpatient psychiatric facility quality"),node("p","notice","Verified psychiatric quality source unavailable; no value inferred."));sec.dataset.ready="error"}
}

async function hospitalAdditionalQualityResearch(p,signal,epoch){
 const k=p.kind||"supplemental-maternal-hospital",state=p.state||"",q=p.q||"";need(Object.hasOwn(additionalQualitySpecs,k)&&(!state||baseline.manifest.jurisdictions.includes(state))&&q.length<=100,"Invalid additional quality research scope");
 app.append(pagehead("Discover / CMS additional clinical quality","Research cancer-hospital and additional clinical measures",additionalQualityScope));
 const form=add(node("form","filterbar"),field("Publisher dataset","kind",k,Object.entries(additionalQualityLabels)),field("Jurisdiction","state",state,stateOpts()),node("button",null,"Open additional quality dataset"));form.addEventListener("submit",e=>{e.preventDefault();set("hospital-additional-quality",Object.fromEntries(new FormData(form)))});app.append(panel("Choose additional clinical dataset",form,node("p","small","Choose a jurisdiction for full hospital-grain research. Benchmark populations remain separate.")));
 const s=additionalQualitySpecs[k],m=await additionalQualityManifest(s.family,signal);if(epoch!==serial||signal.aborted)return;const sec=panel(additionalQualityLabels[k],facts([["Complete published source population",n(s.rows)],["Source edition","2026-11-12"],["Dataset ID",s.id],["Original permitted fields",s.fields.length]]));app.append(sec);
 if(additionalQualityHospital(k)&&!state){sec.append(node("p","notice","Select a jurisdiction to inspect and export its complete hospital source records."));return}
 const dirs=additionalQualityHospital(k)?await directory("hospital",signal):[],by=new Map(dirs.map(x=>[x.state+":"+x.ccn,x])),[all,refs]=await Promise.all([additionalQualityRows(m,k,state,signal,by),additionalQualityRefs(m,k,signal)]);if(epoch!==serial||signal.aborted)return;const rows=k.endsWith("-state")&&state?all.filter(x=>additionalQualityGet(k,x[1],"State")===state):all;additionalQualityTable(sec,m,k,rows,{query:q,by,refs})
}


/* Single client experience: native views over the existing verified sources. */
function clientTask(k,title,description,href){
 return add(link("",href,"client-task"),node("span","eyebrow",k),node("h3",null,title),node("p",null,description),node("span","task-go","Explore →"))
}
function clientTasks(items){return add(node("div","client-task-grid"),items.map(x=>clientTask(...x)))}
function directoryOverview(){
 const m=baseline.manifest;
 const list=node("div","category-list");
 for(const key of keys){
  const count=m.sources[key].published_records;
  const bar=node("meter");bar.max=m.provider_rows;bar.value=count;bar.setAttribute("aria-hidden","true");
  list.append(add(link("",route("directory",{source:key})),node("span",null,sourceLabel(key)),bar,node("strong",null,n(count)),node("small",null,sourcePins[key][1])))
 }
 return panel("Provider records by category",
  add(node("p","small"),"Select a category to see the records behind its count. Dates show the source edition. ",link("Explore the national map",route("landscape"))),
  list,node("p","small",n(m.provider_rows)+" provider records across "+n(m.jurisdictions.length)+" jurisdictions. Multiple providers can share one building."))
}
function issueTopics(){
 need(nationalTopics.pin===nursingRegulatoryPin&&Object.keys(systemTopics).every(k=>JSON.stringify(nationalTopics.topics[k])===JSON.stringify(systemTopics[k][1])),"Issue summary needs a matching source edition");
 const box=panel("Find a reported problem",node("p","small","Counts show historical nursing home citations by state, provider and CMS tag. Select a topic to see the breakdown. A citation does not establish a current problem."));
 const list=node("div","topic-list");
 for(const [topic,[name]] of Object.entries(systemTopics))list.append(link(name+" · "+n(Object.values(nationalTopics.states[topic]).reduce((sum,v)=>sum+v[0],0))+" rows",route("commercial",{context:"nursing-systems",topic}),"button secondary"));
 box.append(list,add(node("details"),node("summary",null,"How topics are defined"),table(["Topic","Included CMS tags"],Object.values(systemTopics).map(([name,tags])=>[name,tags.join(", ")]))));
 return box
}
function financialCenter(){
 app.append(pagehead("Financials","Compare reported costs and assets","Choose a provider category, then filter by location and reporting period. Compare like periods and check missing amounts before drawing conclusions."),
 panel("FY2024 reports",clientTasks([
 ["Hospitals","Costs and property balances","Review maintenance, depreciation and other reported amounts. Export the filtered reports.",route("historical-reports",{source:"hospital",finance:"maintenance"})],
 ["Nursing homes","Plant and operating expenses","Compare plant costs and inspect missing or split categories.",route("historical-reports",{source:"nursing",snf_cost:"plant"})],
 ["Saved providers","Review your portfolio","Open individual reports or compare saved providers.",route("portfolio")]
 ])))
}
const searchKey="facilitysignal.public.searches.v1";
const searchRoute=/^#(?:directory|commercial|historical-reports|regulatory|hospital-regulatory|landscape)\?[^#]{1,1500}$/;
function savedQueries(){
 const raw=localStorage.getItem(searchKey);
 const rows=raw===null?[]:JSON.parse(raw);
 need(Array.isArray(rows)&&rows.length<=50&&rows.every(x=>x&&typeof x.name==="string"&&x.name.length<=80&&typeof x.href==="string"&&searchRoute.test(x.href)),"Invalid saved searches");
 return rows
}
function queryTools(view,hash){
 if(view==="portfolio"){
  const box=panel("Saved searches",node("p","small","Saved in this browser. Reopening a search uses the available source editions."));
  app.append(box);
  function refresh(){
   box.querySelector("ul")?.remove();
   const rows=savedQueries(),list=node("ul");
   if(!rows.length)list.append(node("li",null,"No searches saved yet."));
   for(const row of rows){
    const remove=button("Remove",()=>{
     try{
      localStorage.setItem(searchKey,JSON.stringify(savedQueries().filter(x=>x.href!==row.href)));
      refresh()
     }catch{box.append(node("p","notice","Could not remove the search."))}
    },"secondary");
    remove.setAttribute("aria-label","Remove search "+row.name);
    list.append(add(node("li","toolbar"),link(row.name,row.href),remove))
   }
   box.append(list)
  }
  try{refresh()}catch{box.append(node("p","notice","Saved searches are unavailable. Check browser storage."))}
 }else if(searchRoute.test(hash)){
  const input=field("Search name","searchName"),status=node("p","small","Stores these filters in this browser only.");
  input.querySelector("input").maxLength=80;
  status.setAttribute("role","status");
  const save=button("Save search",()=>{
   const name=input.querySelector("input").value.trim();
   if(!name){status.textContent="Enter a name for this search.";return}
   try{
    const rows=savedQueries().filter(x=>x.href!==hash);
    if(rows.length>=50){status.textContent="Remove a saved search in My portfolio first.";return}
    localStorage.setItem(searchKey,JSON.stringify([...rows,{name,href:hash}]));
    status.textContent="Saved in My portfolio."
   }catch{status.textContent="Could not save. Check browser storage."}
  });
  const box=add(node("details","panel"),node("summary",null,"Save these filters"),add(controls(),input,save,link("My portfolio","#portfolio")),status);
  app.querySelector("form")?.closest("section")?.after(box)
 }
}
const nationalTopics={"pin":"509b708992019d429e4006c91a63e8e535715d1020a72a686b65cbcecdb2d948","topics":{"infection_control":["F0880"],"sprinkler":["K0351","K0352","K0353","K0354"],"fire_alarm":["K0341","K0342","K0343","K0345","K0346"],"heating_and_ventilation":["K0521","F0923"],"backup_water_supply":["F0922"],"essential_equipment":["F0908"],"electrical":["K0911","K0919"],"emergency_power":["E0041","K0918"],"medical_gas":["K0907","K0922","K0923"],"fire_protection":["K0344","K0347","K0355","K0400"],"smoke_barriers":["K0362","K0363","K0371","K0372","K0374","K0379","K0761","K0771"],"mechanical":["K0522","K0523","K0781","K0900","K0901"],"elevators":["K0531","K0532"],"electrical_testing":["K0511","K0912","K0914","K0917","K0920","K0921"],"critical_power":["F0906","K0915","K0916"],"medical_supply":["K0902","K0904","K0905","K0906","K0908","K0909","K0910","K0926","K0927","K0929","K0930"],"medical_equipment":["F0907","F0909","F0919","K0924","K0928"],"construction":["K0311","K0321","K0324","K0541","K0791"]},"states":{"infection_control":{"AK":[24,15,"2023-02-02","2026-08-14"],"AL":[274,175,"2018-01-04","2026-08-27"],"AR":[294,174,"2022-09-09","2026-08-06"],"AZ":[134,94,"2021-08-06","2026-09-04"],"CA":[3381,1120,"2018-05-18","2026-09-03"],"CO":[359,188,"2019-01-10","2026-08-27"],"CT":[310,171,"2019-05-17","2026-08-31"],"DC":[39,16,"2019-03-26","2026-03-12"],"DE":[50,33,"2023-01-26","2026-06-26"],"FL":[702,462,"2020-01-24","2026-09-03"],"GA":[451,273,"2020-02-06","2026-08-25"],"GU":[2,1,"2024-08-09","2025-08-22"],"HI":[91,41,"2022-06-30","2026-07-02"],"IA":[533,277,"2020-03-05","2026-08-26"],"ID":[130,73,"2018-07-27","2026-09-03"],"IL":[1381,606,"2021-12-17","2026-08-28"],"IN":[647,357,"2022-05-16","2026-08-26"],"KS":[461,255,"2021-02-04","2026-08-12"],"KY":[315,192,"2018-05-17","2026-08-14"],"LA":[395,209,"2023-04-06","2026-08-26"],"MA":[480,269,"2022-07-19","2026-07-10"],"MD":[421,200,"2018-05-14","2026-08-26"],"ME":[126,65,"2021-03-19","2026-07-01"],"MI":[727,360,"2022-12-22","2026-08-27"],"MN":[611,289,"2023-02-02","2026-09-17"],"MO":[968,456,"2019-05-02","2026-07-30"],"MS":[264,156,"2019-07-19","2026-08-20"],"MT":[103,52,"2022-08-18","2026-08-27"],"NC":[294,204,"2022-09-09","2026-09-17"],"ND":[140,67,"2023-05-09","2026-07-30"],"NE":[371,164,"2023-02-14","2026-08-27"],"NH":[105,62,"2023-05-12","2026-08-12"],"NJ":[532,304,"2020-10-07","2026-08-21"],"NM":[129,62,"2020-10-28","2026-07-27"],"NV":[97,54,"2023-03-09","2026-07-24"],"NY":[656,425,"2018-07-25","2026-08-21"],"OH":[1691,791,"2018-12-13","2026-08-31"],"OK":[387,221,"2019-02-13","2026-08-28"],"OR":[163,100,"2019-04-05","2026-09-04"],"PA":[807,447,"2022-12-02","2026-09-17"],"PR":[14,8,"2023-04-05","2026-05-21"],"RI":[123,63,"2023-03-30","2026-08-14"],"SC":[166,119,"2022-01-19","2026-08-13"],"SD":[139,78,"2023-01-26","2026-08-28"],"TN":[397,245,"2018-05-03","2026-09-10"],"TX":[2579,1082,"2021-10-08","2026-09-17"],"UT":[139,80,"2020-01-09","2026-08-06"],"VA":[384,222,"2018-02-14","2026-08-20"],"VT":[42,27,"2023-11-01","2026-06-17"],"WA":[427,177,"2022-09-23","2026-08-20"],"WI":[658,290,"2022-05-16","2026-08-26"],"WV":[239,111,"2019-09-26","2026-08-26"],"WY":[61,29,"2022-09-22","2026-07-30"]},"sprinkler":{"AK":[49,20,"2021-07-23","2026-05-15"],"AL":[366,178,"2017-08-17","2026-08-29"],"AR":[97,84,"2022-09-29","2026-08-20"],"AZ":[90,65,"2019-10-10","2026-09-04"],"CA":[2729,1096,"2018-05-18","2026-09-02"],"CO":[388,159,"2018-11-29","2026-09-01"],"CT":[262,135,"2019-01-14","2026-08-31"],"DC":[14,9,"2019-06-28","2024-12-06"],"DE":[15,13,"2021-09-23","2026-01-30"],"FL":[615,426,"2019-09-27","2026-08-27"],"GA":[553,282,"2019-06-13","2026-08-21"],"GU":[4,1,"2023-09-29","2026-06-06"],"HI":[24,17,"2022-02-23","2026-07-17"],"IA":[557,292,"2020-03-05","2026-08-27"],"ID":[68,46,"2018-06-29","2026-08-21"],"IL":[1275,442,"2021-10-07","2026-08-12"],"IN":[910,402,"2019-03-29","2026-07-09"],"KS":[789,287,"2020-01-28","2026-08-27"],"KY":[261,169,"2018-12-06","2026-07-30"],"LA":[92,72,"2022-12-08","2026-07-29"],"MA":[438,237,"2022-06-07","2026-08-05"],"MD":[490,210,"2018-06-25","2026-07-31"],"ME":[106,54,"2020-01-09","2026-08-20"],"MI":[677,326,"2022-12-22","2026-08-14"],"MN":[552,272,"2023-02-02","2026-09-17"],"MO":[977,421,"2019-05-03","2026-07-08"],"MS":[18,17,"2019-11-07","2026-06-11"],"MT":[114,50,"2022-07-07","2026-08-13"],"NC":[509,298,"2018-07-03","2026-08-06"],"ND":[29,21,"2023-05-10","2026-07-23"],"NE":[237,134,"2022-03-29","2026-08-26"],"NH":[53,42,"2023-05-02","2026-07-24"],"NJ":[630,295,"2021-04-08","2026-08-20"],"NM":[128,55,"2021-11-23","2026-03-30"],"NV":[170,62,"2019-11-01","2026-07-24"],"NY":[1043,477,"2017-01-09","2026-08-24"],"OH":[1848,812,"2018-08-02","2026-08-20"],"OK":[187,139,"2019-04-01","2026-08-27"],"OR":[142,90,"2019-04-05","2026-09-04"],"PA":[836,432,"2022-09-22","2026-09-04"],"PR":[24,8,"2022-04-12","2026-05-21"],"RI":[60,39,"2023-06-19","2026-07-27"],"SC":[47,41,"2021-05-14","2026-07-23"],"SD":[24,18,"2023-03-08","2026-08-28"],"TN":[320,195,"2018-03-14","2026-08-21"],"TX":[1236,745,"2022-09-23","2026-09-17"],"UT":[26,22,"2021-07-15","2026-06-04"],"VA":[324,196,"2017-07-13","2026-07-23"],"VT":[15,11,"2019-11-20","2026-05-20"],"WA":[483,186,"2019-06-21","2026-08-31"],"WI":[730,286,"2022-03-30","2026-08-26"],"WV":[148,91,"2019-09-26","2026-08-20"],"WY":[61,26,"2022-09-15","2026-07-30"]},"fire_alarm":{"AK":[6,6,"2023-06-30","2026-08-28"],"AL":[177,120,"2017-10-19","2026-08-29"],"AR":[99,80,"2022-09-29","2026-07-23"],"AZ":[66,43,"2021-07-16","2026-09-04"],"CA":[1868,907,"2018-12-14","2026-09-02"],"CO":[271,142,"2018-11-15","2026-09-01"],"CT":[118,92,"2019-05-17","2026-08-18"],"DC":[1,1,"2024-12-06","2024-12-06"],"DE":[2,2,"2022-10-27","2023-01-09"],"FL":[374,289,"2020-01-24","2026-08-20"],"GA":[278,189,"2019-04-18","2026-07-30"],"GU":[4,1,"2023-09-29","2026-06-06"],"HI":[17,15,"2022-06-30","2026-07-17"],"IA":[348,204,"2022-07-09","2026-08-27"],"ID":[57,44,"2019-05-09","2026-08-21"],"IL":[714,370,"2022-03-30","2026-08-13"],"IN":[412,259,"2022-03-30","2026-07-02"],"KS":[528,262,"2020-02-26","2026-08-12"],"KY":[41,37,"2018-12-06","2026-07-31"],"LA":[75,64,"2022-12-08","2026-08-05"],"MA":[242,177,"2022-06-07","2026-07-10"],"MD":[322,181,"2018-08-22","2026-08-26"],"ME":[37,26,"2020-01-09","2026-09-02"],"MI":[485,273,"2022-12-22","2026-08-14"],"MN":[255,173,"2023-01-26","2026-09-16"],"MO":[564,309,"2019-05-22","2026-06-18"],"MS":[32,28,"2019-10-24","2026-08-20"],"MT":[27,19,"2023-08-17","2026-06-18"],"NC":[261,191,"2017-07-21","2026-07-01"],"ND":[23,19,"2023-05-10","2026-08-19"],"NE":[119,87,"2023-02-02","2026-08-26"],"NH":[24,21,"2023-10-26","2026-07-24"],"NJ":[421,247,"2020-12-23","2026-08-20"],"NM":[59,34,"2020-10-28","2026-03-30"],"NV":[127,55,"2019-11-01","2026-07-20"],"NY":[416,291,"2018-12-03","2026-08-24"],"OH":[1420,722,"2018-10-04","2026-08-20"],"OK":[40,37,"2019-04-03","2026-07-31"],"OR":[93,70,"2019-10-01","2026-09-04"],"PA":[354,241,"2022-10-27","2026-09-04"],"PR":[17,9,"2024-04-09","2026-05-21"],"RI":[37,27,"2023-06-19","2026-07-27"],"SC":[37,33,"2021-06-16","2026-07-15"],"SD":[7,7,"2023-04-05","2026-04-15"],"TN":[155,117,"2018-03-14","2026-08-05"],"TX":[650,462,"2023-01-20","2026-09-17"],"UT":[19,15,"2022-02-09","2026-02-12"],"VA":[184,139,"2017-07-13","2026-07-22"],"VT":[8,7,"2019-12-03","2025-06-25"],"WA":[378,173,"2022-10-28","2026-09-14"],"WI":[409,223,"2022-05-16","2026-08-12"],"WV":[56,52,"2022-02-16","2026-06-25"],"WY":[53,28,"2022-10-06","2026-07-30"]},"heating_and_ventilation":{"AK":[1,1,"2024-12-12","2024-12-12"],"AL":[75,48,"2017-12-14","2026-02-20"],"AR":[58,22,"2022-12-30","2026-08-20"],"AZ":[22,21,"2022-02-17","2025-02-28"],"CA":[263,223,"2019-03-07","2026-08-20"],"CO":[199,127,"2018-11-29","2026-08-13"],"CT":[34,32,"2019-11-27","2026-08-31"],"DE":[1,1,"2023-08-10","2023-08-10"],"FL":[206,174,"2020-01-24","2026-08-13"],"GA":[12,12,"2019-08-01","2026-01-22"],"HI":[1,1,"2022-10-13","2022-10-13"],"IA":[18,18,"2023-06-22","2026-05-11"],"ID":[11,11,"2018-03-23","2026-07-22"],"IL":[107,91,"2022-02-09","2026-08-06"],"IN":[94,71,"2022-12-05","2026-05-21"],"KS":[64,54,"2020-07-30","2026-06-24"],"KY":[11,11,"2024-08-23","2026-07-10"],"LA":[115,49,"2022-09-21","2026-08-05"],"MA":[100,84,"2022-08-04","2026-06-09"],"MD":[44,36,"2019-04-16","2026-06-15"],"ME":[6,6,"2025-02-20","2026-06-02"],"MI":[115,104,"2023-05-22","2026-07-22"],"MN":[96,77,"2023-01-26","2026-08-19"],"MO":[102,86,"2019-08-22","2026-07-31"],"MS":[2,1,"2022-01-06","2025-08-07"],"MT":[2,2,"2024-12-19","2026-08-11"],"NC":[342,247,"2019-11-21","2026-06-17"],"ND":[5,5,"2024-02-01","2025-08-21"],"NE":[37,34,"2023-03-13","2026-08-31"],"NH":[4,4,"2024-05-01","2026-07-24"],"NJ":[163,128,"2021-05-11","2026-07-28"],"NM":[29,23,"2022-04-07","2025-07-25"],"NV":[38,29,"2019-11-01","2026-07-20"],"NY":[136,119,"2018-07-25","2026-06-26"],"OH":[518,408,"2018-08-02","2026-07-30"],"OK":[47,44,"2019-09-16","2025-09-05"],"PA":[171,134,"2022-10-13","2026-08-28"],"PR":[1,1,"2024-05-15","2024-05-15"],"SC":[2,2,"2021-07-14","2022-05-06"],"TN":[61,56,"2019-01-09","2026-08-05"],"TX":[863,345,"2021-10-08","2026-09-04"],"UT":[17,16,"2021-12-16","2025-05-15"],"VA":[98,87,"2017-07-13","2026-02-05"],"VT":[1,1,"2026-01-14","2026-01-14"],"WA":[102,80,"2019-11-27","2026-07-30"],"WI":[255,173,"2022-11-03","2026-08-06"],"WV":[31,29,"2021-07-14","2026-03-11"],"WY":[11,10,"2022-11-17","2026-07-16"]},"backup_water_supply":{"CA":[2,2,"2020-02-20","2026-03-12"],"CT":[2,2,"2023-06-22","2025-06-24"],"IA":[1,1,"2023-07-13","2023-07-13"],"KY":[2,2,"2024-08-02","2025-03-21"],"MD":[5,5,"2018-12-21","2026-02-25"],"MO":[5,5,"2023-04-07","2026-04-17"],"NJ":[6,6,"2023-01-11","2024-12-05"],"OH":[4,4,"2021-09-24","2025-01-14"],"PA":[6,6,"2024-02-08","2025-12-19"],"TN":[1,1,"2025-09-04","2025-09-04"],"TX":[5,5,"2023-03-24","2025-12-06"],"VA":[1,1,"2025-04-24","2025-04-24"],"WI":[1,1,"2023-11-08","2023-11-08"]},"essential_equipment":{"AK":[8,6,"2023-03-24","2026-04-09"],"AL":[16,15,"2019-04-18","2026-08-01"],"AR":[9,9,"2023-01-13","2024-06-05"],"AZ":[3,3,"2024-05-01","2025-07-11"],"CA":[490,384,"2018-08-31","2026-08-27"],"CO":[24,24,"2023-03-30","2026-07-07"],"CT":[26,23,"2021-08-31","2026-08-25"],"DC":[26,15,"2019-03-26","2026-03-27"],"DE":[9,7,"2023-08-07","2026-05-23"],"FL":[97,88,"2020-01-24","2026-08-19"],"GA":[26,24,"2022-10-13","2026-05-07"],"HI":[12,10,"2022-12-22","2026-02-27"],"IA":[9,9,"2024-03-15","2026-07-22"],"ID":[4,4,"2024-07-26","2025-06-26"],"IL":[87,79,"2022-05-27","2026-08-26"],"IN":[17,16,"2023-01-30","2026-08-04"],"KS":[25,24,"2021-11-19","2026-07-22"],"KY":[10,9,"2019-03-01","2026-07-10"],"LA":[43,40,"2023-09-13","2026-08-26"],"MA":[36,31,"2022-09-01","2026-06-23"],"MD":[84,65,"2018-08-03","2026-08-12"],"ME":[12,11,"2022-08-17","2025-08-14"],"MI":[39,37,"2023-04-20","2026-06-24"],"MN":[17,17,"2023-08-30","2026-08-20"],"MO":[42,39,"2020-03-09","2026-08-04"],"MS":[3,3,"2021-03-04","2024-09-25"],"MT":[3,3,"2023-08-30","2025-05-08"],"NC":[13,13,"2018-07-03","2026-08-21"],"ND":[2,2,"2026-07-09","2026-07-09"],"NE":[5,5,"2025-05-22","2026-08-18"],"NH":[11,9,"2023-05-02","2026-07-16"],"NJ":[20,19,"2020-10-20","2026-06-10"],"NM":[11,8,"2023-06-15","2025-11-18"],"NV":[11,10,"2024-02-02","2026-07-20"],"NY":[63,56,"2019-02-13","2026-07-28"],"OH":[99,90,"2019-04-11","2026-08-27"],"OK":[13,13,"2023-05-05","2026-07-31"],"OR":[5,5,"2024-01-25","2026-05-11"],"PA":[139,105,"2023-03-06","2026-09-11"],"PR":[12,7,"2023-04-05","2026-05-21"],"RI":[5,5,"2023-12-21","2025-12-02"],"SC":[19,19,"2022-06-02","2026-07-22"],"SD":[2,2,"2024-12-05","2025-02-27"],"TN":[19,18,"2018-04-11","2026-07-15"],"TX":[181,159,"2023-03-30","2026-09-12"],"UT":[4,4,"2022-02-28","2026-03-16"],"VA":[46,43,"2019-02-25","2026-07-23"],"WA":[35,32,"2023-03-16","2026-05-28"],"WI":[18,18,"2022-09-12","2026-05-13"],"WV":[23,22,"2023-01-10","2026-05-05"],"WY":[1,1,"2024-06-13","2024-06-13"]},"electrical":{"AK":[4,4,"2023-06-30","2026-05-15"],"AL":[1,1,"2018-09-06","2018-09-06"],"AR":[2,2,"2026-04-16","2026-07-15"],"AZ":[3,3,"2024-06-26","2026-04-16"],"CA":[619,442,"2018-11-29","2026-08-21"],"CO":[48,42,"2019-08-29","2026-07-30"],"CT":[84,66,"2019-12-20","2026-08-31"],"DC":[1,1,"2020-02-20","2020-02-20"],"DE":[1,1,"2024-02-26","2024-02-26"],"FL":[58,52,"2019-09-27","2026-04-30"],"GA":[25,24,"2023-08-24","2026-04-16"],"HI":[2,2,"2022-10-24","2023-10-17"],"IA":[17,17,"2023-06-29","2026-07-09"],"ID":[9,9,"2018-05-04","2025-08-28"],"IL":[80,73,"2022-06-09","2026-08-12"],"IN":[27,26,"2023-07-20","2026-05-13"],"KS":[8,8,"2021-09-08","2026-03-17"],"KY":[19,19,"2019-06-28","2024-09-12"],"LA":[7,7,"2023-10-04","2026-03-04"],"MA":[77,70,"2022-08-16","2026-05-28"],"MD":[78,69,"2018-09-11","2026-04-20"],"ME":[62,42,"2022-02-09","2026-07-22"],"MI":[30,26,"2023-05-24","2026-07-29"],"MN":[20,17,"2024-02-28","2026-08-27"],"MO":[168,131,"2019-06-11","2026-05-06"],"MS":[5,4,"2023-08-17","2026-06-10"],"MT":[34,29,"2023-06-22","2026-07-30"],"NC":[102,92,"2022-05-12","2026-07-27"],"ND":[1,1,"2024-02-08","2024-02-08"],"NE":[66,50,"2022-03-29","2026-08-06"],"NH":[10,10,"2023-06-29","2026-07-24"],"NJ":[131,115,"2021-05-11","2026-07-16"],"NM":[25,23,"2022-11-18","2026-03-30"],"NV":[6,6,"2019-11-01","2025-11-24"],"NY":[141,125,"2019-05-09","2026-08-10"],"OH":[48,45,"2018-10-04","2026-03-26"],"OK":[31,30,"2024-02-06","2026-08-15"],"OR":[19,18,"2022-01-27","2026-04-10"],"PA":[213,163,"2022-12-06","2026-08-21"],"PR":[2,1,"2024-05-15","2025-03-26"],"RI":[1,1,"2024-10-10","2024-10-10"],"SC":[4,4,"2021-05-21","2025-08-28"],"SD":[5,5,"2024-08-08","2026-07-09"],"TN":[23,21,"2018-05-16","2026-05-28"],"TX":[25,24,"2023-02-18","2026-06-23"],"UT":[4,4,"2021-09-15","2021-10-28"],"VA":[56,49,"2017-07-13","2026-06-12"],"WI":[178,140,"2022-03-30","2026-08-26"],"WV":[3,3,"2023-03-16","2025-04-02"],"WY":[12,10,"2022-10-06","2026-06-18"]},"emergency_power":{"AK":[13,9,"2023-02-02","2026-01-20"],"AL":[111,96,"2017-08-24","2026-05-21"],"AR":[59,51,"2022-11-17","2026-08-31"],"AZ":[64,49,"2019-10-10","2026-08-14"],"CA":[1955,952,"2018-05-18","2026-09-03"],"CO":[216,130,"2018-11-29","2026-09-01"],"CT":[157,111,"2020-09-18","2026-08-18"],"DC":[14,9,"2019-09-03","2025-06-25"],"DE":[2,2,"2022-10-27","2024-08-09"],"FL":[385,292,"2019-11-15","2026-08-27"],"GA":[45,41,"2019-08-01","2026-07-23"],"GU":[1,1,"2026-06-06","2026-06-06"],"HI":[13,11,"2022-10-06","2026-07-17"],"IA":[345,225,"2022-06-23","2026-08-20"],"ID":[71,46,"2018-11-09","2026-09-03"],"IL":[685,375,"2021-11-18","2026-07-30"],"IN":[635,276,"2022-11-22","2026-06-10"],"KS":[428,223,"2020-02-26","2026-08-12"],"KY":[115,99,"2019-02-06","2026-07-30"],"LA":[37,34,"2023-08-02","2026-08-06"],"MA":[557,252,"2022-06-07","2026-07-10"],"MD":[345,201,"2018-04-18","2026-08-12"],"ME":[62,42,"2020-01-09","2026-05-28"],"MI":[371,244,"2023-01-11","2026-08-05"],"MN":[329,201,"2023-01-26","2026-09-17"],"MO":[460,288,"2019-05-03","2026-06-11"],"MS":[35,30,"2019-11-07","2026-06-11"],"MT":[54,37,"2023-10-26","2026-08-13"],"NC":[474,295,"2019-12-19","2026-07-23"],"ND":[33,23,"2023-06-21","2026-07-30"],"NE":[305,115,"2022-03-29","2026-08-18"],"NH":[64,45,"2023-05-02","2026-07-16"],"NJ":[374,236,"2021-07-23","2026-08-07"],"NM":[54,42,"2022-03-24","2026-03-30"],"NV":[108,54,"2022-06-21","2026-07-24"],"NY":[622,401,"2018-01-16","2026-08-24"],"OH":[920,611,"2018-12-28","2026-08-20"],"OK":[40,39,"2019-04-01","2026-07-31"],"OR":[116,78,"2019-07-16","2026-09-04"],"PA":[448,293,"2022-10-13","2026-08-28"],"PR":[11,7,"2022-04-12","2026-05-21"],"RI":[45,33,"2022-09-01","2026-08-11"],"SC":[35,24,"2022-05-06","2026-07-23"],"SD":[12,12,"2023-03-09","2026-06-04"],"TN":[173,134,"2018-06-27","2026-08-06"],"TX":[671,472,"2022-12-01","2026-09-17"],"UT":[34,24,"2021-07-21","2026-02-12"],"VA":[151,121,"2017-07-13","2026-07-23"],"VT":[2,2,"2023-07-26","2026-04-15"],"WA":[249,148,"2022-10-28","2026-08-06"],"WI":[311,195,"2022-03-30","2026-08-26"],"WV":[72,55,"2022-02-23","2026-07-30"],"WY":[64,29,"2022-08-18","2026-07-16"]},"medical_gas":{"AK":[10,8,"2021-07-23","2026-06-12"],"AL":[74,67,"2018-03-01","2026-08-29"],"AR":[26,24,"2022-10-27","2026-08-14"],"AZ":[48,38,"2021-08-06","2026-09-04"],"CA":[708,572,"2018-11-29","2026-08-27"],"CO":[88,72,"2019-12-10","2026-07-23"],"CT":[24,22,"2019-12-20","2026-07-29"],"DE":[8,7,"2023-07-14","2026-02-18"],"FL":[147,136,"2019-09-27","2026-07-09"],"GA":[112,95,"2022-06-10","2026-07-19"],"GU":[2,1,"2026-06-06","2026-06-06"],"HI":[15,14,"2022-02-23","2026-04-02"],"IA":[162,123,"2022-02-21","2026-08-27"],"ID":[26,24,"2018-10-26","2026-05-21"],"IL":[253,188,"2022-01-11","2026-07-30"],"IN":[124,105,"2022-03-30","2026-05-01"],"KS":[175,141,"2020-09-17","2026-08-05"],"KY":[94,80,"2019-01-24","2026-06-04"],"LA":[5,5,"2023-08-02","2026-06-17"],"MA":[20,19,"2023-01-30","2026-03-26"],"MD":[274,168,"2018-05-14","2026-07-31"],"ME":[43,36,"2022-02-09","2026-06-04"],"MI":[157,132,"2023-02-28","2026-08-13"],"MN":[129,108,"2023-05-11","2026-08-19"],"MO":[363,273,"2019-05-17","2026-06-26"],"MS":[3,3,"2022-02-24","2026-03-26"],"MT":[16,14,"2023-08-30","2026-04-23"],"NC":[211,174,"2022-05-12","2026-07-27"],"ND":[2,2,"2024-07-24","2026-07-16"],"NE":[187,114,"2022-03-29","2026-08-18"],"NH":[14,14,"2023-12-01","2026-07-24"],"NJ":[110,99,"2021-04-13","2026-07-09"],"NM":[26,24,"2022-09-26","2026-03-30"],"NV":[54,40,"2023-09-22","2026-07-20"],"NY":[252,203,"2018-05-14","2026-07-31"],"OH":[450,359,"2018-12-28","2026-08-11"],"OK":[95,82,"2019-04-01","2026-07-02"],"OR":[48,38,"2019-08-30","2026-08-10"],"PA":[211,163,"2022-11-04","2026-09-03"],"PR":[5,4,"2022-04-12","2026-05-21"],"RI":[15,15,"2023-09-13","2026-05-29"],"SC":[19,17,"2020-10-01","2026-05-08"],"SD":[10,10,"2023-06-01","2026-09-03"],"TN":[63,57,"2018-04-11","2026-05-28"],"TX":[226,209,"2023-03-02","2026-08-27"],"UT":[21,16,"2021-07-15","2026-05-11"],"VA":[45,42,"2017-09-08","2026-04-23"],"WA":[86,70,"2019-11-27","2026-08-18"],"WI":[172,134,"2023-01-12","2026-08-19"],"WV":[31,30,"2022-08-30","2026-07-30"],"WY":[16,12,"2022-10-13","2026-07-30"]},"fire_protection":{"AK":[11,9,"2021-07-23","2026-04-09"],"AL":[64,54,"2017-10-12","2026-07-28"],"AR":[312,163,"2022-09-15","2026-08-27"],"AZ":[40,36,"2021-11-12","2025-09-16"],"CA":[1350,791,"2018-08-01","2026-09-02"],"CO":[91,72,"2018-11-29","2026-08-13"],"CT":[115,81,"2020-02-27","2026-08-18"],"DC":[1,1,"2022-02-25","2022-02-25"],"DE":[5,5,"2021-07-09","2024-03-01"],"FL":[126,117,"2020-02-28","2026-08-20"],"GA":[97,83,"2022-07-07","2026-08-06"],"GU":[1,1,"2024-08-09","2024-08-09"],"HI":[2,2,"2022-10-13","2026-02-20"],"IA":[137,115,"2022-02-21","2026-07-23"],"ID":[7,7,"2019-03-29","2026-07-22"],"IL":[232,166,"2021-12-17","2026-06-04"],"IN":[181,149,"2022-06-10","2026-06-17"],"KS":[212,143,"2020-01-28","2026-08-05"],"KY":[29,28,"2019-02-28","2026-07-10"],"LA":[7,7,"2023-11-30","2026-07-15"],"MA":[33,28,"2023-04-05","2026-04-28"],"MD":[165,115,"2018-05-14","2026-08-26"],"ME":[29,25,"2022-02-09","2026-04-03"],"MI":[164,132,"2023-05-10","2026-08-06"],"MN":[149,113,"2023-05-11","2026-09-17"],"MO":[234,181,"2019-07-22","2026-07-08"],"MS":[8,7,"2019-11-07","2024-06-27"],"MT":[62,42,"2022-07-07","2026-08-13"],"NC":[53,51,"2021-09-03","2026-06-23"],"ND":[11,7,"2024-02-01","2026-07-23"],"NE":[31,28,"2023-02-14","2026-07-09"],"NH":[31,21,"2023-07-26","2026-07-24"],"NJ":[271,200,"2021-05-11","2026-07-17"],"NM":[29,26,"2022-08-10","2026-03-30"],"NV":[49,35,"2023-06-08","2026-07-20"],"NY":[209,162,"2019-02-27","2026-07-24"],"OH":[241,203,"2018-11-20","2026-08-26"],"OK":[105,89,"2019-10-08","2026-08-21"],"OR":[70,53,"2019-12-13","2026-09-04"],"PA":[258,201,"2022-10-27","2026-09-11"],"PR":[8,6,"2024-04-09","2026-05-21"],"RI":[10,10,"2023-03-30","2026-03-26"],"SC":[5,5,"2022-09-02","2025-04-15"],"SD":[8,8,"2023-06-15","2026-07-30"],"TN":[57,52,"2019-04-16","2026-07-29"],"TX":[397,332,"2021-01-15","2026-09-17"],"UT":[14,13,"2021-06-17","2026-03-19"],"VA":[73,64,"2017-07-13","2026-06-12"],"VT":[1,1,"2019-11-20","2019-11-20"],"WA":[176,122,"2022-10-28","2026-08-07"],"WI":[107,87,"2023-02-13","2026-07-21"],"WV":[15,14,"2022-12-07","2026-06-18"],"WY":[11,11,"2022-12-08","2026-07-16"]},"smoke_barriers":{"AK":[18,9,"2021-07-23","2026-08-28"],"AL":[342,147,"2017-11-16","2026-08-29"],"AR":[113,91,"2022-09-02","2026-08-20"],"AZ":[276,112,"2019-10-10","2026-09-04"],"CA":[2406,1021,"2018-05-18","2026-09-02"],"CO":[327,145,"2018-11-29","2026-08-13"],"CT":[334,136,"2019-09-26","2026-08-31"],"DC":[19,11,"2020-02-20","2024-12-06"],"DE":[27,17,"2021-07-09","2026-02-18"],"FL":[652,374,"2019-09-27","2026-09-03"],"GA":[499,248,"2018-11-29","2026-08-23"],"GU":[4,1,"2023-09-29","2026-06-06"],"HI":[42,25,"2022-07-22","2026-04-09"],"IA":[543,267,"2020-03-05","2026-08-13"],"ID":[27,22,"2018-05-04","2026-05-21"],"IL":[1215,401,"2021-12-17","2026-08-12"],"IN":[888,385,"2022-05-16","2026-07-01"],"KS":[1174,282,"2020-01-28","2026-08-12"],"KY":[413,194,"2019-01-24","2026-07-31"],"LA":[86,59,"2023-05-17","2026-08-26"],"MA":[360,192,"2022-06-07","2026-06-10"],"MD":[655,207,"2017-10-19","2026-07-31"],"ME":[180,66,"2020-01-09","2026-07-16"],"MI":[681,294,"2022-12-22","2026-08-25"],"MN":[694,273,"2023-02-02","2026-09-17"],"MO":[1232,400,"2019-05-02","2026-06-26"],"MS":[74,56,"2019-10-24","2026-07-30"],"MT":[111,40,"2022-08-18","2026-07-16"],"NC":[522,271,"2017-07-21","2026-07-02"],"ND":[9,7,"2023-07-13","2026-03-18"],"NE":[329,143,"2022-03-29","2026-08-27"],"NH":[59,41,"2023-06-15","2026-08-06"],"NJ":[717,284,"2021-05-11","2026-08-20"],"NM":[157,57,"2022-01-06","2026-03-30"],"NV":[136,55,"2019-11-01","2026-07-20"],"NY":[1026,440,"2017-01-09","2026-08-10"],"OH":[2107,777,"2018-12-06","2026-08-20"],"OK":[537,215,"2019-06-24","2026-08-07"],"OR":[147,84,"2019-07-16","2026-09-04"],"PA":[1065,430,"2022-11-04","2026-09-03"],"PR":[15,6,"2022-04-12","2026-05-21"],"RI":[14,13,"2023-08-11","2025-09-18"],"SC":[34,28,"2020-09-16","2026-07-23"],"SD":[24,17,"2023-03-23","2026-08-13"],"TN":[249,159,"2018-08-01","2026-08-05"],"TX":[1378,722,"2022-07-14","2026-09-12"],"UT":[27,20,"2021-03-25","2026-06-29"],"VA":[505,210,"2017-07-13","2026-05-20"],"VT":[18,12,"2019-10-23","2026-07-08"],"WA":[575,175,"2020-01-30","2026-08-06"],"WI":[628,259,"2022-03-30","2026-08-26"],"WV":[160,86,"2022-02-23","2026-08-06"],"WY":[35,23,"2022-10-13","2026-07-30"]},"mechanical":{"AL":[31,29,"2018-06-07","2025-12-11"],"AR":[4,4,"2023-04-13","2026-02-12"],"AZ":[1,1,"2024-08-30","2024-08-30"],"CA":[74,69,"2019-09-06","2026-08-21"],"CO":[32,30,"2021-09-16","2026-07-23"],"CT":[9,8,"2021-04-19","2025-09-29"],"DC":[4,3,"2021-09-16","2025-05-05"],"FL":[19,18,"2022-11-18","2026-06-18"],"GA":[84,79,"2022-09-08","2026-08-06"],"GU":[1,1,"2026-06-06","2026-06-06"],"IA":[21,19,"2023-08-10","2026-01-29"],"ID":[4,4,"2022-01-24","2024-07-11"],"IL":[75,69,"2022-05-25","2026-07-30"],"IN":[79,69,"2022-05-23","2026-05-13"],"KS":[72,68,"2020-01-28","2026-06-03"],"KY":[109,89,"2019-02-06","2026-06-04"],"LA":[1,1,"2025-01-12","2025-01-12"],"MA":[22,22,"2022-08-16","2026-04-23"],"MD":[93,80,"2018-11-13","2026-06-15"],"ME":[3,3,"2023-09-21","2026-02-06"],"MI":[93,84,"2023-01-11","2026-08-14"],"MN":[75,69,"2023-01-26","2026-08-20"],"MO":[102,88,"2019-05-22","2026-07-10"],"NC":[33,32,"2022-12-09","2026-04-10"],"NE":[56,46,"2023-02-14","2026-08-18"],"NJ":[32,28,"2022-08-12","2026-07-17"],"NM":[10,10,"2022-03-04","2026-01-28"],"NV":[5,5,"2022-11-18","2026-07-09"],"NY":[152,134,"2018-01-16","2026-07-24"],"OH":[181,163,"2019-01-31","2026-08-04"],"OK":[17,17,"2019-09-16","2023-08-09"],"OR":[7,5,"2023-01-30","2026-01-28"],"PA":[7,7,"2024-07-03","2026-07-23"],"PR":[1,1,"2024-05-15","2024-05-15"],"RI":[4,4,"2023-06-19","2024-10-11"],"SC":[10,10,"2020-10-01","2026-02-25"],"SD":[6,6,"2023-11-16","2026-01-08"],"TN":[87,84,"2018-10-25","2026-08-19"],"TX":[74,66,"2023-03-02","2026-09-17"],"UT":[6,5,"2021-10-19","2026-05-28"],"VA":[11,11,"2018-08-23","2026-01-15"],"VT":[1,1,"2026-07-08","2026-07-08"],"WA":[41,32,"2023-02-28","2026-08-06"],"WI":[75,66,"2022-09-12","2026-07-20"],"WV":[6,6,"2024-07-11","2026-03-11"],"WY":[13,10,"2023-02-02","2025-11-18"]},"elevators":{"AK":[3,2,"2025-07-03","2026-03-16"],"AL":[5,5,"2018-09-26","2022-12-02"],"AZ":[2,2,"2022-12-15","2023-04-05"],"CA":[48,41,"2020-01-17","2026-06-25"],"CO":[15,15,"2019-11-25","2026-07-28"],"DC":[2,2,"2023-03-10","2024-03-20"],"FL":[15,13,"2022-10-20","2026-05-06"],"GA":[3,3,"2022-06-10","2024-03-03"],"HI":[7,5,"2022-09-09","2026-02-27"],"IA":[1,1,"2026-04-15","2026-04-15"],"ID":[1,1,"2025-05-01","2025-05-01"],"IL":[111,82,"2022-07-01","2026-06-04"],"IN":[27,24,"2023-04-21","2026-04-23"],"KS":[12,11,"2022-01-10","2026-07-08"],"KY":[2,2,"2023-06-11","2023-08-07"],"MA":[53,47,"2022-08-16","2026-04-23"],"MD":[22,20,"2022-08-08","2026-04-24"],"MI":[49,39,"2023-01-17","2026-06-05"],"MN":[1,1,"2023-12-07","2023-12-07"],"MO":[47,40,"2021-06-07","2026-05-07"],"NC":[5,4,"2021-10-07","2026-02-27"],"NJ":[154,119,"2021-02-26","2026-07-17"],"NM":[4,3,"2023-01-13","2025-08-11"],"NV":[3,2,"2023-08-17","2026-03-13"],"NY":[170,136,"2019-05-02","2026-08-12"],"OH":[17,17,"2019-04-18","2026-06-30"],"PA":[16,15,"2023-02-09","2025-11-20"],"SC":[1,1,"2024-01-26","2024-01-26"],"SD":[1,1,"2025-09-11","2025-09-11"],"TN":[6,4,"2019-03-20","2026-01-14"],"TX":[3,3,"2024-06-18","2026-06-04"],"UT":[1,1,"2021-10-28","2021-10-28"],"VA":[30,28,"2019-04-30","2024-11-13"],"VT":[1,1,"2021-10-20","2021-10-20"],"WA":[35,33,"2023-01-12","2026-05-05"],"WI":[17,15,"2023-07-13","2026-03-10"],"WV":[4,4,"2022-10-05","2026-02-19"],"WY":[2,2,"2023-05-25","2026-03-13"]},"electrical_testing":{"AK":[39,17,"2021-07-23","2026-06-12"],"AL":[206,129,"2017-08-24","2026-05-21"],"AR":[76,69,"2022-12-21","2026-07-30"],"AZ":[151,79,"2019-10-10","2026-09-04"],"CA":[2507,1034,"2018-05-18","2026-08-28"],"CO":[264,136,"2018-11-15","2026-07-30"],"CT":[125,79,"2019-07-02","2026-08-31"],"DC":[6,5,"2023-03-10","2025-05-05"],"DE":[15,8,"2023-01-09","2025-03-12"],"FL":[533,349,"2020-02-07","2026-08-20"],"GA":[439,260,"2019-06-13","2026-08-21"],"GU":[2,1,"2026-06-06","2026-06-06"],"HI":[32,22,"2022-10-24","2026-07-17"],"IA":[614,274,"2020-03-05","2026-08-20"],"ID":[67,43,"2018-05-04","2026-08-21"],"IL":[655,326,"2021-10-07","2026-08-12"],"IN":[1099,412,"2022-03-30","2026-08-13"],"KS":[1217,286,"2020-01-28","2026-08-12"],"KY":[426,194,"2019-02-06","2026-07-31"],"LA":[46,39,"2023-05-17","2026-08-05"],"MA":[119,92,"2022-06-07","2026-06-10"],"MD":[422,193,"2017-10-19","2026-07-31"],"ME":[86,48,"2021-12-08","2026-08-20"],"MI":[645,299,"2022-05-19","2026-08-25"],"MN":[498,240,"2023-06-29","2026-09-23"],"MO":[870,389,"2019-05-22","2026-07-10"],"MS":[1,1,"2023-07-13","2023-07-13"],"MT":[75,40,"2022-08-18","2026-08-13"],"NC":[476,281,"2017-07-21","2026-07-27"],"ND":[41,31,"2023-05-10","2026-07-30"],"NE":[471,154,"2022-03-29","2026-08-27"],"NH":[33,27,"2023-08-02","2026-07-16"],"NJ":[372,204,"2021-07-23","2026-08-20"],"NM":[69,40,"2021-11-23","2026-03-30"],"NV":[268,66,"2019-11-01","2026-07-20"],"NY":[838,371,"2017-01-09","2026-08-24"],"OH":[1672,713,"2018-12-06","2026-08-20"],"OK":[85,72,"2019-09-12","2026-08-07"],"OR":[111,76,"2019-04-05","2026-09-04"],"PA":[592,333,"2022-11-04","2026-08-28"],"PR":[13,8,"2024-04-09","2026-05-21"],"RI":[17,12,"2023-03-30","2026-07-28"],"SC":[13,13,"2022-05-06","2026-03-26"],"SD":[4,4,"2023-06-15","2026-08-13"],"TN":[317,181,"2018-03-14","2026-07-29"],"TX":[688,494,"2021-10-08","2026-09-17"],"UT":[100,43,"2021-08-19","2026-07-15"],"VA":[330,176,"2017-07-13","2026-06-12"],"VT":[3,3,"2019-11-20","2021-10-20"],"WA":[923,191,"2019-06-21","2026-08-27"],"WI":[512,241,"2022-09-15","2026-07-21"],"WV":[168,83,"2019-09-26","2026-08-13"],"WY":[48,23,"2022-09-22","2026-07-30"]},"critical_power":{"AL":[8,8,"2017-12-14","2026-04-13"],"AZ":[12,9,"2021-08-06","2026-09-04"],"CA":[55,52,"2020-01-24","2026-08-14"],"CO":[12,10,"2019-11-21","2026-07-23"],"CT":[1,1,"2021-10-01","2021-10-01"],"FL":[43,39,"2021-03-18","2026-09-03"],"GA":[2,2,"2022-11-10","2023-10-04"],"GU":[2,1,"2024-08-09","2026-06-06"],"HI":[3,3,"2026-02-20","2026-07-17"],"IA":[2,2,"2026-02-18","2026-02-19"],"ID":[3,3,"2018-05-04","2026-05-08"],"IL":[81,66,"2022-05-25","2026-03-29"],"IN":[32,29,"2019-03-29","2026-04-16"],"KS":[6,6,"2021-12-21","2025-07-23"],"KY":[51,49,"2023-06-10","2026-07-16"],"LA":[15,15,"2023-05-17","2025-12-17"],"MA":[8,8,"2024-02-20","2026-04-22"],"MD":[51,50,"2017-10-19","2026-08-12"],"ME":[13,12,"2019-11-21","2025-01-29"],"MI":[21,20,"2023-02-15","2026-08-05"],"MN":[4,4,"2024-10-31","2026-04-30"],"MO":[15,13,"2019-12-06","2025-01-10"],"MS":[12,12,"2019-10-24","2026-06-30"],"MT":[6,5,"2023-08-30","2025-01-30"],"NC":[57,51,"2017-07-21","2026-04-16"],"ND":[1,1,"2024-06-13","2024-06-13"],"NE":[9,9,"2023-09-06","2026-06-04"],"NH":[1,1,"2024-01-31","2024-01-31"],"NJ":[41,37,"2021-03-22","2026-01-23"],"NV":[7,6,"2024-02-06","2025-09-26"],"NY":[183,157,"2018-04-26","2026-06-02"],"OH":[209,171,"2019-03-28","2026-08-14"],"OK":[1,1,"2021-07-15","2021-07-15"],"OR":[5,5,"2026-03-12","2026-08-07"],"PA":[24,23,"2024-01-11","2026-08-21"],"PR":[1,1,"2024-05-15","2024-05-15"],"SD":[2,2,"2022-12-07","2023-11-16"],"TX":[73,70,"2022-09-23","2026-07-30"],"UT":[1,1,"2022-06-23","2022-06-23"],"VA":[94,82,"2019-10-03","2026-05-01"],"WA":[25,20,"2023-05-21","2026-06-03"],"WI":[30,29,"2022-10-24","2026-06-29"]},"medical_supply":{"AK":[4,4,"2023-06-30","2026-04-30"],"AL":[20,19,"2018-01-04","2023-02-12"],"AZ":[14,14,"2020-10-30","2024-03-01"],"CA":[183,164,"2019-01-18","2026-08-20"],"CO":[61,57,"2019-11-18","2026-06-02"],"CT":[46,38,"2019-12-20","2026-08-18"],"DC":[2,2,"2023-12-08","2025-05-05"],"FL":[57,52,"2020-11-06","2026-05-20"],"GA":[3,3,"2024-12-05","2025-04-13"],"GU":[1,1,"2023-09-29","2023-09-29"],"HI":[5,5,"2023-12-08","2026-04-02"],"IA":[22,21,"2023-02-03","2026-06-18"],"ID":[21,18,"2018-03-23","2026-07-22"],"IL":[183,134,"2022-01-06","2026-07-02"],"IN":[157,133,"2022-03-30","2026-05-21"],"KS":[47,40,"2020-07-30","2025-12-03"],"KY":[23,23,"2019-03-29","2026-03-20"],"MA":[11,11,"2023-10-04","2026-04-15"],"MD":[23,20,"2019-02-05","2026-05-28"],"ME":[4,3,"2023-03-16","2025-08-14"],"MI":[10,10,"2023-12-19","2026-04-15"],"MN":[50,45,"2023-11-22","2026-09-16"],"MO":[71,57,"2019-08-22","2026-05-15"],"MT":[6,6,"2025-06-19","2026-06-18"],"NC":[3,3,"2025-01-16","2026-05-13"],"ND":[1,1,"2024-05-02","2024-05-02"],"NE":[3,3,"2023-07-25","2024-08-20"],"NJ":[36,31,"2021-11-05","2026-06-05"],"NM":[24,23,"2022-04-14","2026-02-27"],"NV":[14,11,"2023-07-13","2026-04-23"],"NY":[78,60,"2017-10-24","2026-06-12"],"OH":[38,34,"2019-06-06","2026-08-13"],"PA":[32,29,"2022-12-08","2026-05-01"],"PR":[2,2,"2024-05-17","2024-12-06"],"SC":[2,2,"2024-01-26","2026-03-18"],"TN":[21,19,"2019-09-11","2026-07-22"],"TX":[153,143,"2022-11-09","2026-07-15"],"UT":[11,9,"2021-10-18","2026-05-28"],"VA":[4,3,"2019-09-05","2023-01-26"],"WA":[123,88,"2022-11-08","2026-08-06"],"WI":[53,46,"2022-03-30","2026-07-21"],"WV":[11,10,"2022-02-16","2025-08-14"],"WY":[7,7,"2023-02-02","2025-09-11"]},"medical_equipment":{"AL":[3,3,"2019-10-03","2025-06-27"],"AR":[20,19,"2023-03-10","2025-01-16"],"AZ":[7,7,"2022-04-01","2026-05-15"],"CA":[486,362,"2018-05-18","2026-08-28"],"CO":[10,8,"2020-03-10","2026-07-14"],"CT":[19,19,"2021-09-22","2026-05-22"],"DC":[12,8,"2019-09-03","2026-02-13"],"DE":[10,10,"2024-01-08","2026-06-26"],"FL":[85,79,"2019-11-15","2026-08-06"],"GA":[35,33,"2022-07-08","2026-06-08"],"GU":[1,1,"2026-06-06","2026-06-06"],"HI":[5,4,"2023-09-15","2026-05-01"],"IA":[25,23,"2023-08-03","2026-08-03"],"ID":[12,10,"2019-11-01","2026-08-21"],"IL":[124,103,"2022-05-17","2026-08-27"],"IN":[20,19,"2023-10-12","2026-05-18"],"KS":[17,17,"2023-02-28","2026-08-12"],"KY":[16,16,"2019-09-06","2025-12-10"],"LA":[23,20,"2023-12-06","2026-08-20"],"MA":[49,42,"2023-02-07","2026-04-28"],"MD":[110,86,"2018-08-03","2026-08-10"],"ME":[13,12,"2023-03-16","2026-08-07"],"MI":[65,56,"2023-03-16","2026-07-23"],"MN":[43,38,"2023-07-27","2026-06-17"],"MO":[195,156,"2019-10-11","2026-07-27"],"MS":[14,14,"2021-04-02","2026-06-18"],"MT":[7,7,"2024-03-14","2025-10-22"],"NC":[20,19,"2022-07-15","2026-08-06"],"NE":[3,3,"2023-10-18","2024-09-24"],"NH":[1,1,"2024-04-26","2024-04-26"],"NJ":[58,49,"2021-11-09","2026-06-26"],"NM":[34,24,"2022-12-15","2026-05-21"],"NV":[5,5,"2025-01-28","2026-06-25"],"NY":[70,65,"2019-08-09","2026-07-17"],"OH":[140,122,"2019-03-07","2026-08-31"],"OK":[79,68,"2020-01-14","2026-07-10"],"OR":[18,16,"2023-02-24","2026-06-26"],"PA":[97,73,"2022-11-16","2026-08-25"],"PR":[1,1,"2024-05-15","2024-05-15"],"RI":[14,14,"2023-05-22","2025-09-18"],"SC":[15,13,"2021-10-28","2026-04-22"],"SD":[18,16,"2023-12-20","2026-07-16"],"TN":[16,15,"2021-07-08","2026-08-19"],"TX":[213,181,"2023-02-16","2026-08-13"],"UT":[10,10,"2021-05-28","2026-02-12"],"VA":[71,58,"2019-09-17","2026-07-10"],"VT":[4,4,"2024-06-20","2026-01-07"],"WA":[34,32,"2023-02-03","2026-06-09"],"WI":[15,15,"2023-08-17","2026-06-02"],"WV":[27,23,"2022-07-21","2026-08-06"],"WY":[3,3,"2023-08-10","2023-10-05"]},"construction":{"AK":[27,12,"2021-07-23","2026-05-15"],"AL":[186,121,"2017-08-24","2026-08-29"],"AR":[206,131,"2022-09-09","2026-08-20"],"AZ":[63,45,"2022-04-08","2026-08-14"],"CA":[1351,819,"2018-11-29","2026-09-02"],"CO":[385,149,"2019-02-21","2026-07-23"],"CT":[159,93,"2019-05-17","2026-08-31"],"DC":[9,8,"2023-03-10","2025-05-05"],"DE":[8,8,"2021-07-09","2025-03-27"],"FL":[332,269,"2019-09-27","2026-08-06"],"GA":[333,197,"2021-08-26","2026-08-10"],"GU":[1,1,"2023-09-29","2023-09-29"],"HI":[11,8,"2022-09-09","2026-02-27"],"IA":[402,234,"2022-02-21","2026-08-06"],"ID":[78,44,"2018-01-26","2026-07-23"],"IL":[1191,400,"2022-01-06","2026-08-13"],"IN":[728,367,"2022-05-23","2026-08-13"],"KS":[610,252,"2020-01-28","2026-08-17"],"KY":[263,163,"2019-03-08","2026-07-31"],"LA":[91,69,"2023-05-10","2026-09-10"],"MA":[488,227,"2022-06-07","2026-06-02"],"MD":[420,178,"2017-10-19","2026-07-17"],"ME":[118,59,"2021-06-03","2026-09-02"],"MI":[719,329,"2022-12-22","2026-09-11"],"MN":[505,265,"2023-05-11","2026-09-23"],"MO":[827,359,"2019-05-02","2026-06-26"],"MS":[19,19,"2019-10-24","2026-04-30"],"MT":[83,39,"2022-08-18","2026-08-13"],"NC":[570,296,"2017-07-21","2026-07-27"],"ND":[26,18,"2023-05-25","2026-07-09"],"NE":[337,146,"2022-03-29","2026-08-27"],"NH":[90,49,"2023-04-19","2026-07-30"],"NJ":[631,286,"2020-11-19","2026-08-20"],"NM":[133,57,"2021-11-23","2026-03-30"],"NV":[46,31,"2023-03-09","2026-06-29"],"NY":[915,428,"2018-04-26","2026-08-24"],"OH":[1265,667,"2018-08-02","2026-08-20"],"OK":[384,203,"2019-04-01","2026-07-31"],"OR":[109,72,"2019-07-16","2026-09-04"],"PA":[793,387,"2022-12-08","2026-09-11"],"PR":[14,8,"2024-04-09","2026-05-21"],"RI":[31,21,"2022-12-15","2026-07-27"],"SC":[35,26,"2020-10-01","2026-07-23"],"SD":[45,34,"2023-01-26","2026-09-03"],"TN":[302,170,"2017-08-02","2026-08-12"],"TX":[1168,692,"2021-10-28","2026-09-10"],"UT":[81,43,"2021-09-16","2026-07-15"],"VA":[161,117,"2017-08-17","2026-05-20"],"VT":[10,8,"2019-10-23","2026-02-25"],"WA":[378,161,"2022-01-13","2026-08-18"],"WI":[561,249,"2022-03-30","2026-08-07"],"WV":[105,67,"2019-09-26","2026-08-26"],"WY":[62,32,"2022-09-15","2026-07-30"]}}};
function lazyEvidence(title,build){
 const box=add(node("details","evidence-breakdown"),node("summary",null,title));
 box.addEventListener("toggle",()=>{
  if(box.open&&box.childElementCount===1)box.append(...build())
 });
 return box
}
function fiscalDistribution(hits,p,label,value){
 return lazyEvidence("Compare reported amounts by fiscal period",()=>{
  const groups=new Map();
  for(const item of hits){
   const period=item.report.period_begin+"/"+item.report.period_end;
   if(!groups.has(period))groups.set(period,{values:[],count:0});
   const g=groups.get(period),amount=value(item);
   g.count++;
   if(Number.isFinite(amount))g.values.push(amount)
  }
  const rows=[...groups].sort(([a,x],[b,y])=>y.count-x.count||a.localeCompare(b)).map(([period,g])=>{
   const a=g.values.sort((x,y)=>x-y),m=a.length;
   const median=m<2?null:m%2?a[(m-1)/2]:a[m/2-1]/2+a[m/2]/2;
   return [period,g.count,m,g.count-m,median,route("historical-reports",{...p,period,page:""})]
  });
  const currency=new Intl.NumberFormat("en-US",{style:"currency",currency:"USD"});
  return [node("p","small",label+" · Each report counts once within its exact fiscal dates and current filters. The median includes zeros and losses. It excludes missing and withheld amounts and requires two reported values. Provider size and services may differ."),
   button("Export period comparison",()=>csv("facilitysignal-period-comparison.csv",[
    ["provider_category","measure","period","reports","reported","missing_or_withheld","median_usd","filtered_reports"],
    ...rows.map(([period,count,m,excluded,median,href])=>[p.source,label,period,count,m,excluded,median??"",new URL(href,location.origin+location.pathname).href])
   ]),"secondary"),
   namedTable("fiscal-periods","Amounts by fiscal period",["Fiscal period","Reports","Reported","Missing or withheld","Median USD"],rows.map(([period,count,m,excluded,median,href])=>[link(period.replace("/"," to "),href),n(count),n(m),n(excluded),median===null?"Insufficient values":currency.format(median)]))]
 })
}

function citationTrends(rows,hits,p){
 const years=new Map(),tags=new Map();
 for(const provider of rows){
  const record=hits.get(key(provider));
  for(const {row} of record){
   for(const [map,label] of [[years,row[0].slice(0,4)],[tags,row[2]]]){
    if(!map.has(label))map.set(label,{count:0,providers:new Set(),dates:new Map()});
    const bucket=map.get(label);
    bucket.count++;
    bucket.providers.add(provider.ccn);
    if(!bucket.dates.has(provider.ccn))bucket.dates.set(provider.ccn,new Set());
    bucket.dates.get(provider.ccn).add(row[0])
   }
  }
 }
 const breakdown=(map,byYear)=>{
  const items=[...map].sort(([a,x],[b,y])=>byYear?b.localeCompare(a):y.count-x.count||a.localeCompare(b));
  return namedTable(byYear?"survey-years":"survey-tags",byYear?"Findings by year":"Findings by tag",[byYear?"Survey year":"CMS tag","Citation rows","Provider records","Providers on multiple survey dates"],items.map(([label,b])=>{
   const next={...p,page:"",period_page:"",review:""};
   if(byYear){
    next.from=p.from&&p.from>label+"-01-01"?p.from:label+"-01-01";
    next.to=p.to&&p.to<label+"-12-31"?p.to:label+"-12-31"
   }else next.tag=label;
   const title=byYear?label:label+" · "+systemTagLabels[label];
   return [link(title,route("commercial",next)),n(b.count),n(b.providers.size),n([...b.dates.values()].filter(x=>x.size>1).length)]
  }))
 };
 return lazyEvidence("Compare survey years and reported tags",()=>[
  node("p","small","Counts use all filtered rows. Years can be partial. A provider on several dates may have different findings. This does not establish a continuing violation."),
  breakdown(years,true),breakdown(tags,false)])
}

function issueSummary(topic){
 const [name,tags]=systemTopics[topic];
 need(nationalTopics.pin===nursingRegulatoryPin&&JSON.stringify(nationalTopics.topics[topic])===JSON.stringify(tags),"Topic edition changed");
 const states=Object.entries(nationalTopics.states[topic]).sort((a,b)=>b[1][0]-a[1][0]);
 const rows=states.reduce((sum,[,v])=>sum+v[0],0),providers=states.reduce((sum,[,v])=>sum+v[1],0);
 const scope=state=>route("commercial",{context:"nursing-systems",topic,state});
 const box=panel(name+" across the United States",node("p",null,n(rows)+" citation rows across "+n(providers)+" of "+n(baseline.manifest.sources.nursing.published_records)+" nursing home provider records."),
 node("p","small","CMS edition "+sourcePins.nursing[1]+" · "+tags.join(", ")+". Only jurisdictions with matching rows appear below. Dates are the first and last matching surveys. Multiple rows can come from one survey. No match does not establish compliance."),
 add(node("details"),node("summary",null,"Review findings by jurisdiction ("+states.length+")"),
 namedTable("topic-states","Topic by jurisdiction",["Jurisdiction","Citation rows","Provider records","First survey","Last survey"],states.map(([state,[count,sites,start,end]])=>[link(state,scope(state)),n(count),n(sites),start,end]))),
 add(controls(),link("All issue topics","#inspections","button secondary"),button("Export jurisdiction summary",()=>csv("facilitysignal-"+topic+"-summary.csv",[
 ["topic","state","citation_rows","provider_records","earliest_survey","latest_survey","tags","edition","source_sha256","findings_url"],
 ...states.map(([state,values])=>[name,state,...values,tags.join(" "),sourcePins.nursing[1],nursingRegulatoryPin,new URL(scope(state),location.origin+location.pathname).href])
 ]),"secondary")));
 return box
}

function clientHome(){
 const form=node("form","client-search"),q=field("Search for a healthcare facility","q");
 q.querySelector("input").placeholder="Facility name, address, city, ZIP or provider ID";q.querySelector("input").required=true;
 form.append(q,node("button",null,"Find facilities"));form.addEventListener("submit",e=>{e.preventDefault();set("directory",{q:String(new FormData(form).get("q")||"").trim()})});
 const hero=add(node("section","client-hero"),add(node("div","client-hero-intro"),node("p","eyebrow","National healthcare facility intelligence"),node("h1",null,"Know the facility. Understand the evidence."),node("p",null,"Investigate healthcare providers, their inspection history, reported deficiencies, quality, capacity and organizations — all in one research workspace.")),
 add(node("div","client-search-panel"),form,add(node("div","client-quick-links"),link("Browse all facilities",route("directory")),link("Explore the national map",route("landscape"))),node("p","small","Search published provider records. A reported address or provider ID is not proof of a distinct building.")));
 hero.id="client-home";app.append(hero);
 app.append(directoryOverview());
 app.append(panel("What would you like to research?",clientTasks([
 ["01 / Facilities","Find and investigate a facility","Find a provider, open its profile, see key facts and drill into original evidence.",route("directory")],
 ["02 / Inspections","Inspect deficiencies and enforcement","Search findings, safety records, penalties, certification and notices.",route("inspections")],
 ["03 / Markets","Find relevant service markets","Research provider characteristics, regions, capacity and commercial cohorts.",route("markets")],
 ["04 / Operators","Research organizations","Explore reported nursing chain affiliations and qualified organization evidence.",route("organizations")],
 ["05 / Your research","Build and compare a facility list","Save exact provider records, compare them and export evidence.",route("portfolio")],
 ["06 / Data","Explore the data library","Find every delivered research dataset, original fields, periods and coverage limits.",route("evidence")]
 ])),panel("Start with a client question",clientTasks([
 ["Property management","Review fire safety and facility size","Browse dated fire safety research and open the corresponding facility evidence.",route("regulatory",{min_fire:1})],
 ["Insurance underwriting","Review inspection history","Read source findings, enforcement and reported corrections without invented risk scores.",route("inspections")],
 ["Service provider","Find relevant facilities","Start with a service context or region; qualify evidence before outreach.",route("commercial")]
 ])),node("p","small","FacilitySignal reports published and qualified historical evidence. It does not assign risk ratings, verify property ownership or determine current compliance."));
}
function inspectionCenter(){
 app.append(pagehead("Inspections & risk","Investigate inspections and deficiencies","Start with a provider type or regulatory question. Drill into qualified native records, source details and exports."),
 issueTopics(),...(snfPublic()?[panel("Water and infection prevention",clientTasks([
 ["NYC property evidence","Cooling tower registrations","Review registered systems, reported test dates and inspection rows. Test results are not in the registry.",waterRoute({family:"FS-094"})],
 ["Water systems","Medical water records","Review reported water-system evidence. Check which facilities, if any, the source identifies.",route("commercial",{context:"medical-water"})],
 ["Population context","Legionnaires’ disease rates","Review public health rates separately from facility findings.",waterRoute({view:"rates"})],
 ["Outbreak context","Waterborne outbreak reports","Explore reported exposure areas and settings. Do not assign outbreaks to individual providers.",waterRoute({view:"outbreaks"})],
 ["NYC distribution","City water measurements","Explore samples by date. A distribution sample is not a test of a healthcare building.",waterRoute({view:"supply"})],
 ["Historical records","Cooling tower inspections","See properties with inspection evidence and open the original rows.",waterRoute({family:"FS-095"})]
 ]))]:[]),panel("Research by provider type",clientTasks([
 ["Nursing homes","Health and fire safety findings","Find providers by historical citations; read findings and reported correction details.",route("regulatory")],
 ["Hospitals","Hospital surveys and findings","Search exact reported provider ID and state, including unlinked historical records.",route("hospital-regulatory")],
 ["Critical access hospitals","Critical access survey history","Review state, date and tag records from the enriched source.",route("cah-regulatory")],
 ["Laboratories","Laboratory survey records","Search jurisdiction, identifier, survey event, tag and date; inspect historical registry context.",route("clia-regulatory")],
 ["Home health","Home health survey records","Review historical deficiency tags, immediate jeopardy and reported survey details.",route("hha-regulatory")],
 ["Hospice","Hospice survey records","Search historical factual findings, authority, survey dates and qualified provider associations.",route("hospice-regulatory")],
 ["Other provider types","Additional survey sources","Research ten additional survey families. Some original fields remain unavailable.",route("additional-regulatory")],
 ["Organ procurement","Organ procurement surveys","Review historical source records and reported registry candidates.",route("opo-regulatory")]
 ])),panel("Research by regulatory subject",clientTasks([
 ["Emergency care","EMTALA survey records","Review retained emergency-care findings, which may overlap hospital QCOR.",route("emtala-regulatory")],
 ["Pricing","Hospital price transparency","Review historical enforcement action observations.",route("hpt-enforcement")],
 ["Penalties","Civil monetary penalty notices","Inspect historical notice records and related action candidates.",route("cmp-notice")],
 ["Certification","Certification and registration","Look up dated QIES, iQIES and CLIA registry records.",route("certification-registry")],
 ["Public notices","Certification notices","Search public notices and qualified reported associations.",route("public-notices")],
 ["Saved research","Review your saved facilities","Investigate qualified evidence for your saved provider records.",route("portfolio-evidence")]
 ])),node("p","notice","Historical findings are not necessarily outstanding violations. Reported corrections are not independently verified. No matching records is not proof of compliance."));
}
function marketCenter(){
 app.append(pagehead("Markets & services","Find facilities relevant to your work","Explore locations, reported services and comparable capacity. Research markets, not inferred purchasing intent."),
 panel("Property and equipment",clientTasks([
 ...(snfPublic()?[["New York City","Buildings and water systems","Review building and lot pairs, permits, registrations and inspection records.",waterRoute()]]:[]),
 ["Nursing homes","Equipment findings","Find historical citations by system and provider.",route("commercial",{context:"nursing-systems",topic:"essential_equipment"})],
 ["Hospitals","Property balances","Review reported maintenance and property amounts.",route("historical-reports",{source:"hospital",finance:"maintenance"})]
 ])),panel("Market research",clientTasks([
 ["Geography","National market map","Choose a state or provider category and drill into its source records.",route("landscape")],
 ["Services","Commercial market research","Build provider cohorts for fire protection, dialysis water, engineering, property or other service contexts.",route("commercial")],
 ["Scale","Facility capacity","Compare nursing beds, dialysis stations or long-term hospital beds within one category.",route("capacity")],
 ["Community care","Home health and hospice","Explore reported services and historical ZIP coverage.",route("community-services",{source:"home-health"})],
 ["Dialysis","Dialysis services","Research qualified treatment and home dialysis evidence.",route("dialysis-services")],
 ["Groups","Organizations and affiliations","Investigate reported nursing group membership and footprint.",route("organizations")],
 ...(snfPublic()?[["Water & infrastructure","Water and building research","Review city property filings, water records and population trends.",waterRoute()]]:[]),
 ])),panel("Supporting evidence",clientTasks([
 ["Financial","Historical cost-report capacity",snfPublic()?"Research historical capacity and filter nursing reports by contract personnel expense in USD.":"Browse published hospital and nursing report periods and selected measures.",route("historical-reports",{source:"hospital"})],
 ["Environment","County natural hazard context","Investigate published county ratings, not verified facility exposure.",route("counties")],
 ["Data library","Infrastructure, ownership and procurement evidence","Review national aggregate evidence and coverage boundaries.",route("evidence")]
 ])));
}
async function capacityResearch(p,signal,epoch){
 const eligible=keys.filter(s=>sourcePins[s][5]),source=p.source||"nursing";
 need(eligible.includes(source),"Choose a provider category with a comparable capacity unit");
 const filters={source,state:p.state||"",reported:p.reported||"all",sort:p.sort||"capacity_desc",min:p.min||"",max:p.max||""};
 const args=parameters(filters),unit=sourcePins[source][5];
 app.append(pagehead("Markets / facility size","Facility capacity","Compare one reported capacity unit at a time. Capacity is not occupancy or installed equipment."));
 const form=add(node("form","filterbar"),field("Provider category","source",source,eligible.map(s=>[s,sourceLabel(s)])),field("State or territory","state",filters.state,stateOpts()),field("Capacity evidence","reported",filters.reported,[["all","All records"],["known","Numeric capacity"],["unknown","Missing / nonnumeric"]]),numberField("Minimum capacity","min",filters.min),numberField("Maximum capacity","max",filters.max),field("Order","sort",filters.sort,[["capacity_desc","Largest first"],["capacity_asc","Smallest first"],["name","Name A–Z"]]),node("button",null,"Apply capacity filters"));
 form.addEventListener("submit",e=>{e.preventDefault();set("capacity",Object.fromEntries(new FormData(form)))});form.querySelector("select[name=source]").addEventListener("change",e=>set("capacity",{source:e.target.value,state:filters.state}));
 app.append(panel("Capacity filters",form,link("Explore historical hospital cost reports",route("historical-reports",{source:"hospital",state:filters.state}))));
 const dir=await directory(source,signal);if(epoch!==serial||signal.aborted)return;
 const rows=filteredRows(dir,args),known=rows.filter(r=>cap(r)!==null),total=known.reduce((s,r)=>s+cap(r),0),byState=new Map();
 for(const r of rows){if(!byState.has(r.state))byState.set(r.state,{all:0,known:0,total:0});const z=byState.get(r.state);z.all++;if(cap(r)!==null){z.known++;z.total+=cap(r)}}
 const summary=panel("Reported capacity in this search",facts([["Matching provider records",n(rows.length)],["With numeric capacity",n(known.length)],["Not reported / nonnumeric",n(rows.length-known.length)],["Total reported "+unit.toLowerCase(),known.length?n(total):"Not available"],["Source edition",sourcePins[source][1]],["Capacity unit",unit]]),node("p","small","Total includes only numeric values in the selected category and edition; missing values are not zero."),table(["State or territory","Matching providers","Numeric capacity reported",unit],[...byState].sort((a,b)=>b[1].total-a[1].total||a[0].localeCompare(b[0])).map(([st,x])=>[link(st,route("capacity",{...filters,state:st})),n(x.all),n(x.known),x.known?n(x.total):"Not reported"])));
 summary.id="client-capacity-summary";app.append(summary);
 app.append(researchTable("capacity",{...filters,page:p.page},rows,[unit,"Source edition"],r=>[cap(r)===null?"Not reported":n(cap(r)),r.release],["source","state","ccn","provider","capacity","capacity_unit","source_edition"],r=>[source,r.state,r.ccn,r.name,cap(r),unit,r.release],"facilitysignal-capacity-research.csv"));
}
function topicJump(label,target){
 return button(label,()=>{const el=document.getElementById(target);if(!el)return;const h=el.querySelector("h2")||el;h.tabIndex=-1;h.focus({preventScroll:true});el.scrollIntoView({block:"start"})},"secondary")
}
function frequentTags(rows,tagIndex,descIndex,href){
 const groups=new Map();for(const row of rows){if(!row[tagIndex])continue;const k=JSON.stringify([row[tagIndex],row[descIndex]]),v=groups.get(k)||{tag:row[tagIndex],desc:row[descIndex],count:0};v.count++;groups.set(k,v)}
 const chosen=[...groups.values()].sort((a,b)=>b.count-a.count||String(a.tag).localeCompare(String(b.tag))||String(a.desc).localeCompare(String(b.desc))).slice(0,5);
 return table(["Frequently reported tag","Published description (not individual narrative)","Historical source rows"],chosen.map(x=>[link(x.tag,href(x.tag)),x.desc,n(x.count)]))
}
// The selected panel changes the executive brief only. Original sections stay mounted.
function dossierTopics(sec,r,p,counts,notes,shortcuts,sections,clinical){
 const tabs=node("div","dossier-topics"),panels=node("div","dossier-answers"),items=[];
 tabs.setAttribute("role","tablist");tabs.setAttribute("aria-label","Facility topics");
 const core={source:r.source,state:r.state,ccn:r.ccn};
 function addTopic(id,label,description,...parts){
  const tab=button(label,()=>select(id,true),"secondary");
  tab.id="topic-"+id;tab.setAttribute("role","tab");tab.setAttribute("aria-controls","answer-"+id);
  const body=add(node("div","dossier-answer"),node("h3",null,label),description?node("p",null,description):null,...parts);
  body.id="answer-"+id;body.tabIndex=0;body.setAttribute("role","tabpanel");body.setAttribute("aria-labelledby",tab.id);
  items.push({id,tab,body});tabs.append(tab);panels.append(body)
 }
 function select(id,write){
  for(const item of items){
   const on=item.id===id;
   item.tab.setAttribute("aria-selected",String(on));item.tab.tabIndex=on?0:-1;item.body.hidden=!on;
   if(on&&write)item.tab.focus()
  }
  if(write)history.replaceState(history.state,"",route("facility",{...parse().p,section:id==="overview"?"":id}))
 }
 tabs.addEventListener("keydown",e=>{
  const i=items.findIndex(x=>x.tab===e.target);if(i<0)return;
  const next={ArrowLeft:i-1,ArrowRight:i+1,Home:0,End:items.length-1}[e.key];
  if(next===undefined)return;
  e.preventDefault();select(items[(next+items.length)%items.length].id,true)
 });
 function destinations(ids,titles=[]){
  const targets=[...ids.map(id=>document.getElementById(id)),...sections.filter(el=>titles.includes(el.querySelector("h2")?.textContent))].filter(Boolean);
  return [...new Set(targets)].map(el=>topicJump(el.querySelector("h2").textContent,el.id))
 }
 const reports="Historical FY2024 cost-report capacity",capacity="Infrastructure and capacity";
 const city=r.state==="NY"&&snfPublic()?()=>link("Check New York City address candidates",waterRoute({source:r.source,ccn:r.ccn})):()=>null;
 const available=parts=>parts.some(Boolean)?add(controls(),...parts):node("p","notice","No dedicated evidence is linked in this profile. Coverage is incomplete.");
 addTopic("overview","Overview","",counts,notes,node("h3",null,"Explore the detailed evidence"),shortcuts);
 addTopic("inspections","Inspections and enforcement","Review what was reported and when. One survey can have multiple findings.",
  available(destinations(["nursing-regulatory-history","hospital-qcor-history","emtala-qcor-history","hpt-enforcement-history","cmp-notice-history","cah-history","extension-qcor-history","hospice-regulatory-history","hha-regulatory-history","certification-history","public-notice-history","nursing-cycle1-fire-summary"],["Historical health citation evidence","Historical fire citation evidence"])));
 addTopic("water","Water and infection control","Infection-control citations alone do not establish a water issue, a Legionella finding or an outbreak.",
  clinical||node("p","notice","No verified infection-control summary is available for this record."),city());
 addTopic("property","Property and equipment","Capacity and survey findings do not confirm installed equipment. Check each building association separately.",
  available([...destinations([], [capacity,reports]),city(),r.source==="nursing"?link("Review reported fire safety findings",route("facility",{...core,regulatory_source:"fire_citations",regulatory_focus:1})):null]));
 addTopic("financial","Financials","Open the report for its fiscal period, amounts and reporting limits. Payments and expenses measure different things.",
  available(destinations(["snf-financial-evidence","hospital-payment"],[reports])));
 addTopic("operations","Operations and staffing","Reported capacity is not occupancy. Contract costs do not measure staffing levels.",
  available(destinations(["hospital-general-information","hospital-clinical","hospital-hcahps","hospital-oas","hospital-additional-quality","hospital-catalog-quality","hospital-final-catalog","snf-financial-evidence"],[capacity,reports,"Reported institutional characteristics"])));
 addTopic("ownership","Ownership and organizations","Affiliation, management and property ownership are separate relationships.",
  available(destinations(["provider-organization-roles"],["Organization affiliation"])));
 addTopic("timeline","Historical timeline","Use the dates on the original observations to distinguish surveys, certifications and notices.",
  available([r.source==="nursing"?link("Open nursing history by date",route("facility",{...core,nursing_chronology:1,regulatory_focus:1})):null,...destinations(["hospital-observation-timeline","hha-regulatory-history","hospice-regulatory-history","certification-history","public-notice-history"])]));
 addTopic("sources","Original sources","Use the provider ID, jurisdiction and edition to check the exact record.",
  available([...destinations([],["Source identity","Evidence scope"]),link("Source coverage and dates",route("sources"))]));
 select(items.some(x=>x.id===p.section)?p.section:"overview",false);
 sec.replaceChildren(node("p","eyebrow","Facility at a glance"),node("h2",null,"Key facts and historical findings"),tabs,panels)
}
async function fillFacilitySummary(sec,r,p,signal,epoch,hhaRows=null){
 let clinical=null;
 const counts=node("div","client-snapshot-grid"),notes=node("div","client-summary-notes"),shortcuts=node("div","client-section-links");
 const tile=(id,label,val,caption)=>{const x=add(node("div","client-snapshot"),node("span",null,label),node("strong",null,val),node("small",null,caption));x.dataset.metric=id;counts.append(x)};
 tile("category","Facility category",sourceLabel(r.source),"Published provider record");
 if(sourcePins[r.source][5])tile("capacity",sourcePins[r.source][5],cap(r)===null?"Not reported":n(cap(r)),"Directory edition "+r.release);
 if(r.source==="hospital"){try{const m=await hospitalGeneralManifest(signal),dirs=await directory("hospital",signal),rows=await hospitalGeneralState(m,r.state,signal,dirs),x=rows.find(x=>x[1]===r.ccn);need(x,"No exact CMS record");const rating=generalRating(x);tile("cms-rating","Official hospital quality rating",rating==="Not Available"?"Not available":rating+" of 5 stars","CMS edition "+m.source.release)}catch(e){if(signal.aborted||epoch!==serial)return;tile("cms-rating","Official hospital quality rating","Unavailable","No rating inferred")}}
 if(r.source==="nursing"){try{
  const {records,manifest}=await loadNursingRegulatory(r,signal);if(signal.aborted||epoch!==serial)return;
  for(const [key,label] of [["health_citations","Health finding records"],["fire_citations","Fire safety finding records"],["penalties","Reported penalty records"]])tile(key,label,n(records[key].length),"Historical source rows · "+manifest.release);
  const rows=records.health_citations.flatMap((row,i)=>row[2]==="F0880"?[[row[0],link("F0880",systemFindingHref(r,{family:"health_citations",position:i+1,row},{},route("facility",{source:r.source,state:r.state,ccn:r.ccn,section:"water"}))),row[4]]]:[]);
  clinical=add(node("div"),node("p",null,"Historical infection-control rows under F0880 · "+n(rows.length)+". Other tags are outside this count."),
   rows.length?table(["Survey date","Open finding","CMS description"],rows):null);
  const dates=[...records.health_citations,...records.fire_citations].map(x=>x[0]).filter(fiscalDate).sort();
  tile("latest-finding-date","Most recent retained finding date",dates.at(-1)||"Not available","Not a current inspection status");
  for(const [family,title] of [["health_citations","Most frequent retained health tags"],["fire_citations","Most frequent retained fire safety tags"]]){const rows=records[family];if(rows.length)notes.append(add(node("section","client-summary-detail"),node("h3",null,title),frequentTags(rows,2,4,tag=>route("facility",{source:r.source,state:r.state,ccn:r.ccn,return:p.return,regulatory_source:family,regulatory_q:tag,regulatory_focus:1}))))}
  notes.append(node("p","small","Counts are retained source observations. Zero retained rows is not proof of no deficiencies. Tag descriptions are generic publisher wording; review actual correction evidence and scope/severity below."));
 }catch(e){if(signal.aborted||epoch!==serial)return;tile("nursing-history","Inspection and deficiency history","Unavailable","Verified records could not be loaded")}}
 else if(hospitalQcorCategories.includes(r.source)){try{
  const {record}=await hospitalQcor(r.ccn,r.state,signal);if(signal.aborted||epoch!==serial)return;
  if(record&&record.directory_sources.length===1&&record.directory_sources[0]===r.source){
   const tags=record.rows.filter(x=>x[7]==="tag"),memos=record.rows.filter(x=>x[7]==="memo"),dates=record.rows.map(x=>x[2]).filter(fiscalDate).sort();
   tile("hospital-tag-rows","Deficiency-tag records",n(tags.length),"Historical QCOR source rows");tile("hospital-memo-rows","Survey memo records",n(memos.length),"Memos are not deficiency citations");tile("hospital-latest-date","Most recent retained survey date",dates.at(-1)||"Not available","Historical source date");
   if(r.source==="hospital"){
    const rows=tags.filter(row=>row[4]==="A0750"&&row[6]==="Standard"&&row[8]==="Short Term").map(row=>[row[2],link("A0750",route("hospital-finding",{state:r.state,ccn:r.ccn,ordinal:row[0]})),row[5]]);
    clinical=add(node("div"),node("p",null,"Short-term hospitals · Historical A0750 standard-tag records · "+n(rows.length)+". Other tags are outside this count."),
     rows.length?table(["Survey date","Open finding","Reported description"],rows):null)
   }
   if(tags.length)notes.append(add(node("section","client-summary-detail"),node("h3",null,"Most frequent retained hospital finding tags"),frequentTags(tags,4,5,tag=>route("hospital-regulatory",{state:r.state,ccn:r.ccn,kind:"tag",q:tag}))));
  }else tile("hospital-tag-rows","Hospital finding records","Not linked","No unique exact source association; inspect source-native evidence");
  notes.append(node("p","small","Hospital QCOR records may overlap other sources. No current compliance or correction conclusion."));
 }catch(e){if(signal.aborted||epoch!==serial)return;tile("hospital-tag-rows","Hospital finding records","Unavailable","Verified records could not be loaded")}}
 else if(r.source==="home-health"){
  if(hhaRows===null)tile("hha-history","Historical home health findings","Unavailable","Verified records could not be loaded");
  else{
   const nonmemo=hhaRows.filter(x=>x[24]==="nonmemo_tag"),unresolved=hhaRows.filter(x=>x[24]==="unresolved_tag_kind"),dates=hhaRows.map(x=>x[9]).sort();
   tile("hha-tag-rows","Non-memo deficiency-tag observations",n(nonmemo.length),"Retained historical source rows");
   tile("hha-unresolved-rows","Unresolved finding-type observations",n(unresolved.length),"Not counted as confirmed deficiency tags");
   tile("hha-ij-rows","Reported immediate jeopardy observations",n(hhaRows.filter(x=>String(x[16]).toLowerCase()==="yes").length),"Reported yes only; not unique surveys");
   tile("hha-latest-date","Most recent retained survey date",dates.at(-1)||"Not reported","Historical source date, not present compliance");
   const tags=new Map();for(const row of nonmemo){if(row[12])tags.set(row[12],(tags.get(row[12])||0)+1)}
   if(tags.size)notes.append(add(node("section","client-summary-detail"),node("h3",null,"Most frequent retained home health deficiency tags"),table(["Reported tag","Historical source observations"],[...tags].sort((a,b)=>b[1]-a[1]||a[0].localeCompare(b[0])).slice(0,5).map(([tag,count])=>[link(tag,route("hha-regulatory",{state:r.state,provider:r.ccn,tag,edition:hhaSurveySource})),n(count)]))));
   notes.append(node("p","small","These historical records may overlap the earlier QCOR edition. No matched observations is not evidence of compliance. Inspect source rows and qualification states below."));
  }
 }
 else notes.append(node("p","small","Available services, certification and other source evidence are listed below. An unavailable summary does not establish compliance."));
 if(epoch!==serial||signal.aborted)return;
 const groups=[["Overview & services",["client-facility-overview","provider-organization-roles"]],["Inspection findings & enforcement",["nursing-regulatory-history","hospital-qcor-history","hospital-observation-timeline","emtala-qcor-history","hpt-enforcement-history","cmp-notice-history","cah-history","extension-qcor-history","hospice-regulatory-history","hha-regulatory-history"]],["Quality & outcomes",["hospital-general-information","hospital-clinical","hospital-additional-quality","hospital-catalog-quality","hospital-final-catalog"]],["Patient experience",["hospital-hcahps","hospital-oas"]],["Payment & performance",["hospital-payment"]],["Certification & notices",["certification-history","public-notice-history"]]];
 const sections=[...document.querySelectorAll("#client-facility-overview > section")];
 const extra=add(node("section","client-jump-group"),node("h3",null,"Property, finances and source details"));
 sections.forEach((section,i)=>{
  const title=section.querySelector("h2")?.textContent;
  if(!title)return;
  if(!section.id)section.id="provider-detail-"+i;
  extra.append(topicJump(title,section.id))
 });
 if(sections.length)shortcuts.append(extra);
 for(const [label,ids] of groups){const items=ids.map(id=>document.getElementById(id)).filter(Boolean);if(!items.length)continue;const group=add(node("section","client-jump-group"),node("h3",null,label));for(const el of items)group.append(topicJump(el.id==="client-facility-overview"?"Identity, services, capacity and affiliations":el.querySelector("h2")?.textContent||label,el.id));shortcuts.append(group)}
 dossierTopics(sec,r,p,counts,notes,shortcuts,sections,clinical);sec.dataset.ready="true"
}


/* Read-only nursing due diligence brief. Reuses three pinned evidence loaders and one exact provider identity. */
const nursingBriefStates={split_category:"Withheld · split category",exact_historical_group:"Exact retained survey group",exact_historical_row:"Exact retained notice row",exact_historical_registry_observation:"Exact retained registry row",jurisdiction_absent:"Jurisdiction not present in retained source",no_record:"No matching retained observations",no_exact_group:"No qualified exact survey group",no_match:"No matched row in this retained edition",registry_unverified:"Notice association could not be verified",unverified:"No qualified single same-state registry match",association_unresolved:"Ambiguous or unresolved source association",reported:"Reported",reported_zero:"Reported zero",retained:"Retained source evidence",no_retained_rows:"No rows in the retained edition",date_not_reported:"No usable calendar date",not_reported:"Not reported",no_report_in_published_cohort:"No exact report in the published cohort",not_assigned_in_edition:"No assignment in the published edition",source_unavailable:"Source unavailable or not verified"};
function nursingBriefHref(r,view,p={}){return route(view,{source:r.source,state:r.state,ccn:r.ccn,...p})}
function nursingExpenseBriefRows(r,reports,data){
 if(!snfPublic()||!reports?.length)return [];
 const pin=nursingStatementPin,meta=pin.header,section="Nursing costs and charges (USD)";
 return reports.flatMap(x=>{
  const base={section,period:x.period_begin+" to "+x.period_end,reference:x.report_key,href:nursingBriefHref(r,"historical-report",{report:x.report_key}),unit:"USD",sha:pin.sha,association:nursingStatementNote+" "+nursingCostReason};
  if(!data)return [{...base,source:meta.form+" · Cost statement",metric:"Cost statement",value:null,state:"source_unavailable"}];
  const a=nursingCostRow(data,{provider:r,report:x});
  return meta.labels.map((metric,i)=>{
   const status=nursingCostState(a,i);
   return {...base,metric,value:status==="split"?null:a.values[i],state:status==="split"?"split_category":status==="missing"?"not_reported":status==="zero"?"reported_zero":"reported",source:meta.form+" · "+meta.coordinates[i].join("/")}
  })
 })
}
function nursingBriefRows(r,reg,affiliation,reports,cycle,financial,includePrivateFinancial=true){
 need(r.source==="nursing"&&r.release===sourcePins.nursing[1],"Unqualified nursing brief identity");
 const rows=[],put=(section,metric,value,unit,state,period,source,sha,association,reference,href)=>rows.push({section,metric,value,unit,state,period,source,sha,association,reference,href});
 const dossier=nursingBriefHref(r,"facility"),[,,,_directory,dataset,unit]=sourcePins.nursing,value=cap(r);
 put("Published provider","Certified beds",value,unit,value===null?"not_reported":"reported",r.release,dataset,_directory,"Published directory record",r.ccn,dossier);
 for(const family of nursingRegulatoryOrder){
  const [source,sha,association,,fields]=nursingRegulatorySources[family],familyLabel=nursingRegulatoryLabels[family],records=reg?.records[family]??null;
  const options={regulatory_source:family,regulatory_focus:1,return:nursingBriefHref(r,"facility-brief")},href=nursingBriefHref(r,"facility",options);
  put("Historical regulatory evidence",familyLabel,records===null?null:records.length,"source rows",records===null?"source_unavailable":records.length?"retained":"no_retained_rows",reg?.manifest.release??sourcePins.nursing[1],source,sha,nursingRegulatoryLinks[association],family,href);
  for(const axis of nursingDateAxes.filter(([f])=>f===family)){
   const [_,field,label]=axis,index=fields.indexOf(field),latest=records?.reduce((best,row)=>fiscalDate(row[index])&&(!best||row[index]>best)?row[index]:best,null)??null;
   const dateLink=nursingBriefHref(r,"facility",{...options,nursing_chronology:1,nc_axis:nursingDateAxisKey(axis),nc_from:latest,nc_to:latest});
   put("Historical regulatory evidence","Most recent retained: "+label.toLowerCase(),latest,"source date",records===null?"source_unavailable":!records.length?"no_retained_rows":latest?"reported":"date_not_reported",reg?.manifest.release??sourcePins.nursing[1],source,sha,nursingRegulatoryLinks[association],field,dateLink);
  }
 }
 // The cycle loader validates the pinned source and its exact directory association.
 const cycleOk=cycle===null||Number.isSafeInteger(cycle)&&cycle>=0;
 const cycleDataset="CMS Survey Summary · "+cyclePin.dataset;
 const cycleHref=nursingBriefHref(r,"facility",{cycle1_focus:1,return:nursingBriefHref(r,"facility-brief")});
 const cycleAssociation="Exact source CCN and jurisdiction; newest cycle in this retained edition, not a current compliance finding or a multi-cycle citation count";
 put("Cycle 1 fire safety summary","Reported fire safety deficiencies",cycleOk?cycle:null,"cycle 1 deficiencies",!cycleOk?"source_unavailable":cycle===null?"not_reported":cycle===0?"reported_zero":"reported",cyclePin.release,cycleDataset,cyclePin.source,cycleAssociation,cyclePin.field,cycleHref);
 put("Cycle 1 fire safety summary","Publisher processing date",cycleOk?cyclePin.processing:null,"processing date, not inspection date",cycleOk?"reported":"source_unavailable",cyclePin.release,cycleDataset,cyclePin.source,cycleAssociation,"Processing date",cycleHref);
 const affState=affiliation===undefined?"source_unavailable":affiliation===null?"not_assigned_in_edition":"reported";
 put("Reported affiliation","CMS nursing group",affiliation?.name??null,"reported group",affState,r.release,dataset,pins["nursing-chain-evidence.json"],"Reported chain assignment; not legal or property ownership",affiliation?.id??null,affiliation?route("organizations",{id:affiliation.id,state:r.state}):dossier);
 const pin=historicalPins.nursing;
 if(!reports?.length){
  put("Historical cost-report capacity","Selected CMS-2540-10 reports",null,"reports",reports===undefined?"source_unavailable":"no_report_in_published_cohort","FY2024 published cohort","CMS-2540-10",pin.payload,"Exact CCN/state within the published cohort",null,nursingBriefHref(r,"historical-reports"));
 }else for(const x of reports){
  for(const f of pin.fields){
   const v=x.measures[f];
   put("Historical cost-report capacity",historicalFieldLabels[f],v,f==="available_bed_days"?"bed days":"beds",v===null?"not_reported":"reported",x.period_begin+" to "+x.period_end,"CMS-2540-10",pin.payload,"Exact CCN/state within the published cohort",x.report_key,nursingBriefHref(r,"historical-report",{report:x.report_key,return:nursingBriefHref(r,"facility-brief")}));
  }
 }
 if(includePrivateFinancial&&snfFinancialActive()){
  const section="Historical contract personnel expense",form="CMS-2540-10 · S3-Part2-Line-14-Column-3",association=snfFinancialPin.limit;
  if(!financial||reports===undefined||!reports.length)put(section,snfFinancialPin.label,null,"USD",!financial||reports===undefined?"source_unavailable":"no_report_in_published_cohort","FY2024 published cohort",form,snfFinancialPin.sha,association,null,nursingBriefHref(r,"historical-reports"));
  else for(const x of reports){const v=snfFinancialRow(financial,r,x).contract_labor_usd;put(section,snfFinancialPin.label,v,"USD",v===null?"not_reported":"reported",x.period_begin+" to "+x.period_end,form,snfFinancialPin.sha,association,x.report_key,nursingBriefHref(r,"historical-report",{report:x.report_key,return:nursingBriefHref(r,"facility-brief")}));}
 }
 return rows;
}
function nursingBriefExportRows(r,rows,base){
 const headers=["directory_source","directory_edition","directory_ccn","directory_state","published_provider","evidence_section","metric","value","unit","evidence_state","source_edition_or_fiscal_period","source_dataset_or_form","source_or_qualified_pack_sha256","association","source_reference","facilitysignal_url"];
 return [headers,...rows.map(x=>[r.source,r.release,r.ccn,r.state,r.name,x.section,x.metric,x.value,x.unit,x.state,x.period,x.source,x.sha,x.association,x.reference,new URL(x.href,base).href])];
}
async function nursingFacilityBrief(p,signal,epoch){
 need(p.source==="nursing"&&baseline.manifest.jurisdictions.includes(p.state)&&/^[A-Z0-9]{6}$/.test(p.ccn||""),"Invalid exact nursing brief identity");
 const dir=await directory("nursing",signal),r=dir.find(x=>x.state===p.state&&x.ccn===p.ccn);
 need(r,"Exact nursing provider not in the published directory");if(epoch!==serial||signal.aborted)return;
 const reportReturns=new URLSearchParams(location.hash.slice(1).split("?").slice(1).join("?")).getAll("return");
 const reportBack=reportReturns.length===1?publicEvidenceBriefReturn(r,reportReturns[0]):null;
 app.append(reportBack?link("Back to combined evidence report",reportBack):link("Back to provider dossier",nursingBriefHref(r,"facility")),pagehead("Discover / due diligence","Nursing facility evidence brief",r.name+" · "+r.state+" · CMS "+r.ccn));
 const loading=node("p","loading","Checking exact CMS regulatory, cycle 1, affiliation and capacity evidence…");app.append(loading);
 const [reg,affiliation,reports,cycle,financial,statement]=await Promise.allSettled([
  loadNursingRegulatory(r,signal),
  chains(signal).then(c=>{const k=evidenceKey(r);need(c.membership.has(k),"Exact affiliation record unavailable");const id=c.membership.get(k);return id===null?null:c.groups.get(id)}),
  historicalReports("nursing",signal).then(by=>reportRows(by,r)),
  cycleEvidence(signal).then(by=>{const k=evidenceKey(r);need(by.has(k),"Exact cycle 1 source record unavailable");return by.get(k)}),snfFinancialReports(signal),snfPublic()?nursingStatement(signal):undefined
 ]);
 if(epoch!==serial||signal.aborted)return;
 const rows=nursingBriefRows(r,reg.value,affiliation.value,reports.value,cycle.value,financial.value);
 rows.push(...nursingExpenseBriefRows(r,reports.value,statement.value));
 loading.remove();
 const notice=panel("Evidence and export",node("p","small","Historical CMS rows are not distinct inspections, current violations or verified remediation. Cycle 1 is the newest cycle in the retained edition; its processing date is not the inspection date. Do not combine that count with historical citation rows. A group is a reported affiliation, not ownership. Directory beds and fiscal-period capacity are different measures; do not add them. No score or current compliance is inferred."),add(controls(),button("Download evidence brief CSV",()=>csv("facilitysignal-nursing-brief-"+r.state+"-"+r.ccn+".csv",nursingBriefExportRows(r,rows,location.href)),"secondary")));
 notice.append(node("p","small","Opening in Excel? Import using Data → From Text/CSV and set directory_ccn and source_reference to Text before loading. That keeps IDs like 035070 intact."),provenance("Microsoft Excel import help","https://support.microsoft.com/en-us/excel/keeping-leading-zeros-and-large-numbers"));
 if(snfPublic())notice.append(node("p","small",snfFinancialPin.limit));
 if(snfPublic()&&reports.value?.length)notice.append(node("p","small",nursingStatementNote+" "+nursingCostReason));
 notice.id="nursing-brief-export";app.append(notice);
 for(const section of [...new Set(rows.map(x=>x.section))]){
  const displayRows=rows.filter(x=>x.section===section).map(x=>[x.metric,x.value===null?nursingBriefStates[x.state]:typeof x.value==="number"?n(x.value):x.value,nursingBriefStates[x.state],x.period,x.source,link(x.reference===null?"Open evidence":"Open "+x.reference,x.href)]);
  const id=section.toLowerCase().replaceAll(" ","-");
  app.append(panel(section,namedTable("nursing-brief-"+id,section,["Evidence","Reported value","Evidence status","Edition / period","Source","Drill-down"],displayRows)));
 }
}

function woodhullProcurementPanel(r){
 if(!snfPublic()||r.source!=="hospital"||r.state!=="NY"||r.ccn!=="330396"||r.release!=="2026-11-12"||
    String(r.address||"").trim().toUpperCase()!=="760 BROADWAY"||String(r.city||"").trim().toUpperCase()!=="BROOKLYN"||r.zip!=="11206")return null;
 const openNotice=(label,href)=>{
  const el=node("a",null,label);el.href=href;el.target="_blank";el.rel="noopener noreferrer";return el
 };
 const base="https://a856-cityrecord.nyc.gov/RequestDetail/";
 const addendum="https://a856-cityrecord.nyc.gov/Search/GetFile?documentId=44371&requestId=20260618001&requestStatus=Archived&sectionId=6#page=1";
 const proof="https://www.nyc.gov/assets/finance/downloads/pdf/20pdf/annual-municipal-report-2020.pdf#page=45";
 const identity=add(node("div","small"),openNotice("City benchmark (2020)",proof),node("p",null,"Historically reported building 3048341 and tax lot 3017230001. This is not a current title, equipment or operator verification."));
 const out=panel("Historical cooling-tower solicitation",
  node("p",null,"NYC Health + Hospitals advertised exterior and lower cooling-tower work and a separate upper cooling-tower scope at the hospital. The archived early-work deadline was August 27, 2026 at 11:00 a.m. New York time."),
  add(controls(),openNotice("Official early-work notice",base+"20260618001"),openNotice("Early-work Addendum 1",addendum)),
  node("p","small","Related records: March exterior-work notice and main construction due October 15, 2026. The main notice is a different scope and does not change the early-work deadline."),
  add(controls(),openNotice("March exterior-work notice",base+"20260309026"),openNotice("Separate main construction notice",base+"20260624027")),
  node("p","notice","Historical solicitation, not an open opportunity. No award or installation verified. This notice is not evidence of a treatment contract, an inspection outcome or a health finding."),
  identity,link("Review city property candidates for this address",waterRoute({source:r.source,ccn:r.ccn})));
 out.id="woodhull-historical-procurement";
 return out
}
async function facility(p,signal,epoch){need(keys.includes(p.source)&&baseline.manifest.jurisdictions.includes(p.state)&&/^[A-Z0-9]{6}$/.test(p.ccn||""),"Invalid exact source key");const rows=await directory(p.source,signal),r=rows.find(x=>x.ccn===p.ccn&&x.state===p.state);need(r,"Record not found in pinned source edition");if(epoch!==serial)return;const status=node("small",null,"Stored only in this browser."),save=button("Save to portfolio",()=>{try{status.textContent=saveRows([r])?"Record saved.":"Already saved."}catch(e){status.textContent=e.message}});const back=typeof p.return==="string"&&/^#(?:home|inspections|markets|capacity|directory|organizations|portfolio|portfolio-evidence|facility-brief|community-services|dialysis-services|historical-reports|historical-report|fiscal-evidence|compare|regulatory|hospital-regulatory|hospital-quality|hospital-patient-experience|hospital-clinical|hospital-outpatient-experience|hospital-payment|hospital-additional-quality|hospital-catalog-quality|hospital-final-catalog|emtala-regulatory|hpt-enforcement|cmp-notice|public-notices|cah-regulatory|hospice-regulatory|hha-regulatory|additional-regulatory|certification-registry|commercial)(?:\?|$)/.test(p.return)&&p.return.length<1000?p.return:route("directory",{source:r.source,state:r.state});
 app.append(link("Back to research",back),add(node("section","dossier-header"),node("p","eyebrow",sourceLabel(r.source)+" / "+r.state+" / "+r.ccn),node("h1",null,r.name),node("p",null,[r.address,r.city,r.state,r.zip].filter(Boolean).join(", ")),add(controls(),save,r.source==="nursing"?link("Open due diligence brief",nursingBriefHref(r,"facility-brief"),"button secondary"):r.source==="hospital"?link("Open hospital evidence brief",nursingBriefHref(r,"hospital-brief",{return:route("facility",p)}),"button secondary"):null,["home-health","hospice"].includes(r.source)?link("Open historical regulatory brief",route("home-care-brief",{source:r.source,state:r.state,ccn:r.ccn}),"button secondary"):null,link("Explore related providers",route("directory",{source:r.source,state:r.state}),"button"),status)));
 const snapshot=panel("Facility at a glance",node("p","loading","Preparing verified facility summary…"));snapshot.id="client-facility-summary";app.append(snapshot);const grid=node("div","dossier-grid");grid.id="client-facility-overview";app.append(grid);grid.append(panel("Source identity",facts([["CMS certification number",r.ccn],["Source category",sourceLabel(r.source)],["Reported location",r.state],["Source edition",r.release]]),snfPublic()?link("Check for other records at this address",sharedAddressRoute(r)):null,
  snfPublic()&&r.state==="NY"?add(node("p","small"),link("Check city property records by address",waterRoute({source:r.source,ccn:r.ccn}))):null),panel("Infrastructure and capacity",facts([[sourcePins[r.source][5]||"Source-specific capacity",sourcePins[r.source][5]?cap(r):"Not applicable"]]),node("p","muted","Reported source capacity is not occupancy or verified installed equipment.")));
 const historicalProcurement=woodhullProcurementPanel(r);if(historicalProcurement)grid.append(historicalProcurement);
 if(institution[r.source]){const sec=panel("Reported institutional characteristics",node("p","loading","Checking evidence…"));grid.append(sec);try{const data=await institutional(r,signal);if(epoch!==serial)return;sec.replaceChildren(node("h2",null,"Reported institutional characteristics"),facts(data),node("small",null,"Historical CMS flags; not current operation, legal ownership or risk."))}catch(e){if(epoch!==serial)return;sec.replaceChildren(node("h2",null,"Reported institutional characteristics"),node("p","notice","Qualified evidence unavailable; no yes/no value inferred."))}}
 if(r.source==="nursing"){const sec=panel("Organization affiliation",node("p","loading","Checking membership…"));grid.append(sec);try{const c=await chains(signal);if(epoch!==serial)return;const id=c.membership.get(r.state+":"+r.ccn);sec.replaceChildren(node("h2",null,"Organization affiliation"),id?link(c.groups.get(id).name,route("organizations",{id})):node("p",null,"No group assignment reported in this edition."),node("small",null,"Reported chain membership does not establish legal or property ownership."))}catch(e){if(epoch!==serial)return;sec.append(node("p","notice","Chain evidence unavailable; no affiliation inferred."))}}
 if(r.source==="nursing"){
 const sec=panel("Historical fire citation evidence",node("p","loading","Checking source groups…"));grid.append(sec);
 try{const by=await fireGroups(signal);if(epoch!==serial)return;sec.replaceChildren(node("h2",null,"Historical fire citation evidence"),facts([["Matched historical source rows",by.has(evidenceKey(r))?n(by.get(evidenceKey(r))):"No matching group — unknown"],["Source edition",firePin.release]]),node("p","small","Historical source rows, not distinct incidents, current outstanding violations or property risk. A missing group is not zero."),provenance("Official CMS fire citation source","https://data.cms.gov/provider-data/dataset/ifjz-ge4w"),link("Search historical fire evidence",route("directory",{source:"nursing",state:r.state,fire:1})))}catch(e){if(epoch!==serial)return;sec.replaceChildren(node("h2",null,"Historical fire citation evidence"),node("p","notice","Qualified fire evidence unavailable; no count inferred."))}
 }
 if(r.source==="nursing"){
 const sec=panel("Historical health citation evidence",node("p","loading","Checking source groups…"));grid.append(sec);
 try{const by=await healthGroups(signal);if(epoch!==serial)return;sec.replaceChildren(node("h2",null,"Historical health citation evidence"),facts([["Matched historical source rows",by.has(evidenceKey(r))?n(by.get(evidenceKey(r))):"No matching group — unknown"],["Source edition",healthPin.release]]),node("p","small","Historical source rows, not current outstanding violations or property risk. A missing group is not zero."),provenance("Official CMS health citation source","https://data.cms.gov/provider-data/dataset/r5ix-sfxw"),link("Search historical health evidence",route("directory",{source:"nursing",state:r.state,health:1})))}catch(e){if(epoch!==serial)return;sec.replaceChildren(node("h2",null,"Historical health citation evidence"),node("p","notice","Qualified health evidence unavailable; no count inferred."))}
 }
 if(r.source==="nursing"&&snfFinancialActive()){
  const results=await Promise.allSettled([historicalReports("nursing",signal).then(by=>reportRows(by,r)),snfFinancialReports(signal)]);
  if(epoch!==serial||signal.aborted)return;
  grid.append(snfFinancialPanel(r,results[0].value,results[1].value));
 }
 if(historicalPins[r.source]){
 const pin=historicalPins[r.source],sec=panel("Historical FY2024 cost-report capacity",node("p","loading","Checking report periods…"));grid.append(sec);
 try{const by=await historicalReports(r.source,signal);if(epoch!==serial)return;const rows=reportRows(by,r);sec.replaceChildren(node("h2",null,"Historical FY2024 cost-report capacity"),rows.length?table(["Report key","Fiscal period","Available beds at period end",...(r.source==="nursing"?["Available bed days"]:[])],rows.map(x=>[reportLink(r,x),x.period_begin+" to "+x.period_end,x.measures.available_beds_at_period_end===null?"Not reported":n(x.measures.available_beds_at_period_end),...(r.source==="nursing"?[x.measures.available_bed_days===null?"Not reported":n(x.measures.available_bed_days)]:[])])):node("p","notice","No exact matched report in this published cohort."),node("p","small","Historical reported capacity; not present-day certified capacity. No aggregation across reporting periods."),provenance("CMS cost-report source",pin.official),link("Search historical reports",route("historical-reports",{source:r.source,state:r.state,ccn:r.ccn})));
  if(r.source==="nursing"&&snfPublic()&&rows.length){
   const show=button("Show nursing costs and property expenses",async()=>{
    show.disabled=true;
    await addNursingStatement(sec,rows.map(report=>({provider:r,report})),signal,epoch)
   },"secondary");
   sec.append(add(controls(),show,link("Review nursing expenses by period",route("historical-reports",{source:"nursing",state:r.state,ccn:r.ccn,snf_cost:"plant"}))))
  }
  if(r.source==="hospital"&&snfPublic()&&rows.length){
   const show=button("Show hospital costs and property balances",async()=>{
    show.disabled=true;
    await addHospitalAmountPanel(sec,rows.map(report=>({provider:r,report})),signal,epoch);
   },"secondary");
   sec.append(add(controls(),show,link("Review hospital expenses by period",route("historical-reports",{source:"hospital",state:r.state,ccn:r.ccn,finance:"maintenance"}),"button secondary")))
  }
 }catch(e){if(epoch!==serial)return;sec.replaceChildren(node("h2",null,"Historical FY2024 cost-report capacity"),node("p","notice","Exact historical report evidence unavailable or ambiguous. No substitute values shown."))}
 }
 await appendSurveySummary(grid,r,signal,epoch);if(epoch!==serial)return;
 await appendCommunityServiceEvidence(grid,r,signal,epoch);if(epoch!==serial)return;
 await appendDialysisEvidence(grid,r,signal,epoch);if(epoch!==serial)return;
 grid.append(panel("Evidence scope",node("p",null,"This is an exact published provider-source dossier. Unlinked archived evidence, current compliance and property identity are not represented as established facts."),provenance("CMS source catalog",official(r.source)),link("Explore qualified national evidence",route("evidence")),link("Research county ratings in this jurisdiction",route("counties",{state:r.state})),node("small",null,"County selection is independent; no county or hazard rating is assigned to this provider.")));
 await appendHospitalGeneral(r,signal,epoch);if(epoch!==serial)return;
 await appendHospitalHcahps(r,signal,epoch);if(epoch!==serial)return;
 await appendHospitalOas(r,signal,epoch);if(epoch!==serial)return;
 await appendHospitalClinical(r,signal,epoch);if(epoch!==serial)return;
 await appendHospitalPayment(r,signal,epoch);if(epoch!==serial)return;
 await appendHospitalAdditionalQuality(r,signal,epoch);if(epoch!==serial)return;
 await appendHospitalCatalog(r,signal,epoch);if(epoch!==serial)return;
 await appendFinalCatalog(r,signal,epoch);if(epoch!==serial)return;
 await appendNursingRegulatoryDossier(r,signal,epoch,p);if(epoch!==serial)return;
 await appendHospitalQcor(r,signal,epoch);if(epoch!==serial)return;
 await appendEmtala(r,signal,epoch);if(epoch!==serial)return;
 await appendHpt(r,signal,epoch);if(epoch!==serial)return;
 await appendCmp(r,signal,epoch);if(epoch!==serial)return;
 if(r.source==="hospital")await appendCah(r,signal,epoch);else await appendExtensionQcor(r,signal,epoch);if(epoch!==serial)return;
 await appendCertification(r,signal,epoch);if(epoch!==serial)return;
 await appendPublicNotices(r,signal,epoch);if(epoch!==serial)return;
 await appendHospitalObservationTimeline(r,signal,epoch,p);if(epoch!==serial||signal.aborted)return;
 await appendHospiceSurvey(r,signal,epoch);if(epoch!==serial||signal.aborted)return;
 const hhaRows=await appendHhaSurvey(r,signal,epoch);if(epoch!==serial||signal.aborted)return;
 if(r.source==="nursing"&&snfPublic())appendProviderRoles(r,rows,signal,epoch);
 if(epoch!==serial||signal.aborted)return;
 await fillFacilitySummary(snapshot,r,p,signal,epoch,hhaRows);
 if(epoch===serial&&!signal.aborted&&r.source==="nursing"&&p.cycle1_focus==="1")document.getElementById("nursing-cycle1-fire-summary")?.scrollIntoView();
 else if(epoch===serial&&!signal.aborted&&r.source==="nursing"&&p.regulatory_focus==="1")document.getElementById(p.nursing_chronology==="1"?"nursing-chronology":"nursing-regulatory-history")?.scrollIntoView();
 if(epoch===serial&&!signal.aborted&&p.timeline_focus==="1")document.getElementById("hospital-observation-timeline")?.scrollIntoView();
}
function portfolioScope(p){
 const source=p.source||"",state=p.state||"";
 need(!source||keys.includes(source),"Invalid portfolio category");
 need(!state||baseline.manifest.jurisdictions.includes(state),"Invalid portfolio jurisdiction");
 return {source,state}
}
function portfolioOrigin(p){return portfolioScope({source:p.portfolio_source,state:p.portfolio_state})}
async function portfolio(p,signal,epoch){
 const scope=portfolioScope(p);
 if(p.opo_evidence==="1"){app.append(pagehead("Portfolio / browser-local evidence","OPO survey bookmarks","Return to an exact saved CMS-reported organ procurement organization survey."));await savedOpoPanel(scope,signal,epoch);return}
 if(p.nursing_evidence==="1"){app.append(pagehead("Portfolio / browser-local evidence","Nursing evidence bookmarks","Return to the exact saved CMS finding or two-row comparison."),savedNursingEvidencePanel(scope));return}
 const all=saved(),rows=all.filter(r=>(!scope.source||r.source===scope.source)&&(!scope.state||r.state===scope.state)),scoped=Boolean(scope.source||scope.state);
 const origin={portfolio_source:scope.source,portfolio_state:scope.state};
 app.append(pagehead("Portfolio / browser-local research","Your research universe","Save published source records from discovery and organization research. No private accounts, notes or server synchronization."));
 const form=add(node("form","filterbar"),field("Provider category","source",scope.source,srcOpts()),field("Reported jurisdiction","state",scope.state,stateOpts()),node("button",null,"Filter portfolio"),link("Reset portfolio filters",route("portfolio")));
 form.addEventListener("submit",e=>{e.preventDefault();set("portfolio",Object.fromEntries(new FormData(form)))});
 const picked=new Set(),go=button("Compare selected",()=>set("compare",{records:Array.from(picked).join("|"),...origin}));go.disabled=true;
 const status=node("small",null,"Select 2–4 saved records to compare.");
 const data=rows.map(r=>{const check=node("input");check.type="checkbox";check.setAttribute("aria-label","Compare "+r.name);check.addEventListener("change",()=>{if(check.checked&&picked.size===4){check.checked=false;return}if(check.checked)picked.add(key(r));else picked.delete(key(r));go.disabled=picked.size<2;status.textContent=picked.size+" selected"});return [check,providerLink(r),r.state,r.release,button("Remove",()=>{try{localStorage.setItem(storeKey,JSON.stringify(saved().filter(x=>key(x)!==key(r))));render()}catch(e){status.textContent=e.message}},"secondary compact")]});
 const exportCompat=button("Export filtered portfolio CSV",()=>csv("facilitysignal-saved-portfolio.csv",[["source","source_identifier","reported_name_at_save","reported_state","saved_source_release","current_published_release","evidence_scope"],...rows.map(r=>[r.source,r.ccn,r.name,r.state,r.release,sourcePins[r.source][1],"Saved public source record; not a unique property or an inferred ownership relationship"])]),"secondary");
 const box=panel(scoped?n(rows.length)+" of "+n(all.length)+" saved records":n(all.length)+" saved records",form,add(controls(),go,status,link("Saved nursing evidence",route("portfolio",{...scope,nursing_evidence:1}),"button secondary"),link("Saved OPO surveys",route("portfolio",{...scope,opo_evidence:1}),"button secondary"),link("Investigate portfolio evidence",route("portfolio-evidence",{...scope,...origin}),"button secondary"),button("Export saved list",()=>csv("facilitysignal-saved-list.csv",[["source","state","ccn","reported_name","saved_release"],...rows.map(r=>[r.source,r.state,r.ccn,r.name,r.release])]),"secondary"),exportCompat,link("Discover facilities",route("directory"),"button secondary")),rows.length?table(["Select","Provider","Reported state","Saved edition","Action"],data):node("p","notice",all.length?"No saved records match these filters.":"No saved provider records. Start in Discover."));
 box.id="portfolio-list";app.append(box)
}
async function resolvePortfolioEvidence(chosen,signal){
 const dirs=new Map(),citations=new Map(),sources=[...new Set(chosen.map(r=>r.source))];let survey=null;
 await Promise.all([...sources.map(async source=>{try{dirs.set(source,{available:true,records:new Map((await directory(source,signal)).map(r=>[key(r),r]))})}catch(e){dirs.set(source,{available:false})}}),...(sources.includes("nursing")?[...["health","fire"].map(async kind=>{try{citations.set(kind,{available:true,groups:await citationGroups(kind,signal)})}catch(e){citations.set(kind,{available:false})}}),(async()=>{try{survey=await cycleEvidence(signal)}catch(e){survey=null}})()]:[])]);
 return chosen.map(s=>{
 const d=dirs.get(s.source),r=d?.available?d.records.get(key(s)):null,resolution=!d?.available?"Source unavailable":r?"Exact source record":"No matching record",unit=sourcePins[s.source][5]||"",capacity=r&&unit?cap(r):null,capacityStatus=!unit?"Not applicable":!r?"Provider unresolved":capacity===null?"Not reported / nonnumeric":"Reported";
 const lookup=kind=>{const pin=kind==="health"?healthPin:firePin,pack=citations.get(kind);if(s.source!=="nursing")return {value:null,status:"Not applicable",release:""};if(!r)return {value:null,status:"Provider unresolved",release:pin.release};if(!pack?.available)return {value:null,status:"Source unavailable",release:pin.release};const value=pack.groups.get(evidenceKey(r));return {value:value===undefined?null:value,status:value===undefined?"No matching historical group":"Matched historical group",release:pin.release}};
 const cv=s.source!=="nursing"?{value:null,status:"Not applicable",release:"",processing:""}:!r?{value:null,status:"Provider unresolved",release:cyclePin.release,processing:cyclePin.processing}:!survey?{value:null,status:"Source unavailable",release:cyclePin.release,processing:cyclePin.processing}:{value:survey.get(evidenceKey(r)),status:cycleState(survey.get(evidenceKey(r))),release:cyclePin.release,processing:cyclePin.processing};
 return {saved:s,record:r,resolution,unit,capacity,capacityStatus,health:lookup("health"),fire:lookup("fire"),cycle:cv}
 })
}
const citationDisplay=x=>x.value===null?x.status:n(x.value);
// Opt-in, scoped enforcement report. Read only the already-admitted exact nursing buckets.
function nursingEnforcementCounts(rows){
 const out={fine:0,denial:0,other:0,latest:null};
 for(const row of rows){
  if(row[2]==="Fine")out.fine++;else if(row[2]==="Payment Denial")out.denial++;else out.other++;
  if(fiscalDate(row[1])&&(!out.latest||row[1]>out.latest))out.latest=row[1];
 }
 return out;
}
async function loadPortfolioEnforcement(nursing,signal){
 const entries=nursing.map(x=>({saved:x.saved,record:x.record,scope:x.record?"Source unavailable":x.resolution==="Source unavailable"?"Directory source unavailable":"No matching directory record",rows:null}));
 const buckets=new Map();
 for(const e of entries){
  if(!e.record)continue;
  const r=e.record,b=nursingRegulatoryBucket(r.ccn,r.state);
  if(!buckets.has(b))buckets.set(b,[]);
  buckets.get(b).push(e);
 }
 const work=[...buckets.values()];let next=0;
 async function worker(){
  while(next<work.length){
   signal.throwIfAborted();
   const group=work[next++];
   let loaded;
   try{loaded=await loadNursingRegulatory(group[0].record,signal)}catch(e){signal.throwIfAborted();continue}
   const {verifiedBucketRecords:records}=loaded;
   for(const item of group){
    const record=item.record;
    need(nursingRegulatoryBucket(record.ccn,record.state)===nursingRegulatoryBucket(group[0].record.ccn,group[0].record.state)&&Object.hasOwn(records,record.ccn),"Exact portfolio enforcement association mismatch");
    item.rows=records[record.ccn].penalties;
    item.scope=item.rows.length?"Matched historical source rows":"No matching historical rows";
   }
  }
 }
 await Promise.all(Array.from({length:Math.min(4,work.length)},()=>worker()));
 signal.throwIfAborted();return entries;
}
async function appendPortfolioEnforcement(nursing,p,signal,epoch){
 const context={source:p.source||"",state:p.state||"",portfolio_source:p.portfolio_source||"",portfolio_state:p.portfolio_state||"",enforcement:1};
 const title="Historical nursing enforcement";
 const limits=node("p","small","CMS nursing penalty source edition October 28, 2026. Counts describe source rows, not distinct events, outstanding fines, served denial periods or current compliance. A missing match does not establish that there was no enforcement.");
 const sec=panel(title,limits);sec.id="portfolio-nursing-enforcement";app.append(sec);
 if(p.enforcement!=="1"){sec.append(link("Review saved nursing enforcement",route("portfolio-evidence",context),"button secondary"));return}
 const status=node("p","loading","Verifying enforcement records for the saved nursing facilities…");sec.append(status);
 let entries;
 try{entries=await loadPortfolioEnforcement(nursing,signal)}catch(e){
  if(epoch!==serial||signal.aborted)return;
  status.replaceWith(node("p","notice","Nursing enforcement evidence could not be verified. No counts were inferred."));sec.dataset.ready="unavailable";return;
 }
 if(epoch!==serial||signal.aborted)return;
 const matched=entries.filter(e=>e.rows?.length),unavailable=entries.filter(e=>e.rows===null),reportBack=route("portfolio-evidence",context);
 status.replaceWith(node("p","notice",n(matched.length)+" of "+n(entries.length)+" saved nursing records have matching historical penalty rows; "+n(unavailable.length)+" could not be checked."));
 const source=nursingRegulatorySources.penalties,edition="2026-10-28",grain="exact_ccn_state";
 const meta=["ccn","reported_state","provider_name","coverage_status","source_edition","dataset_id","source_sha256","pack_manifest_sha256","association"];
 const base=e=>[e.saved.ccn,e.saved.state,e.record?.name||e.saved.name,e.scope,edition,source[0],source[1],nursingRegulatoryPin,grain];
 const details=entries.map(e=>({...e,summary:e.rows?.length?nursingEnforcementCounts(e.rows):null}));
 const summary=[meta.concat(["fine_source_rows","payment_denial_source_rows","other_source_rows","latest_reported_penalty_date"]),...details.map(e=>[...base(e),e.summary?.fine,e.summary?.denial,e.summary?.other,e.summary?.latest])];
 const raw=[meta.concat(source[4]),...matched.flatMap(e=>e.rows.map(row=>[...base(e),...row]))];
 const downloads=add(controls(),button("Export nursing enforcement summary",()=>csv("facilitysignal-portfolio-nursing-enforcement.csv",summary),"secondary"));
 if(matched.length)downloads.append(button("Export matched penalty source rows",()=>csv("facilitysignal-portfolio-nursing-penalty-rows.csv",raw),"secondary"));
 const t=table(["Provider","Evidence coverage","Fine rows","Payment denial rows","Other rows","Latest reported penalty date"],details.map(e=>{
  const r=e.record,x=e.summary;
  const identifier=node("small",null,e.saved.ccn+" · "+e.saved.state);
  const provider=add(node("div"),r?link(r.name,route("facility",{source:"nursing",state:r.state,ccn:r.ccn,regulatory_source:"penalties",regulatory_focus:1,return:reportBack})):node("span",null,e.saved.name),identifier);
  return [provider,e.scope,x?n(x.fine):"—",x?n(x.denial):"—",x?n(x.other):"—",x?(x.latest||"Not reported / unparseable"):"—"];
 }));
 t.id="portfolio-nursing-enforcement-records";t.setAttribute("role","region");t.setAttribute("aria-label","Historical nursing enforcement records");t.tabIndex=0;
 sec.append(downloads,t);sec.dataset.ready="true";
}

async function portfolioEvidence(p,signal,epoch){
 need(!p.source||keys.includes(p.source),"Invalid portfolio category");need(!p.state||baseline.manifest.jurisdictions.includes(p.state),"Invalid portfolio jurisdiction");
 const origin=portfolioOrigin(p),list=saved().filter(r=>(!p.source||r.source===p.source)&&(!p.state||r.state===p.state));
 app.append(pagehead("Portfolio / source evidence","Portfolio evidence report","Investigate exact saved source records, reported capacity and dated citation coverage. Missing or unavailable evidence is not zero or a risk conclusion."));
 const form=add(node("form","filterbar"),field("Provider category","source",p.source||"",srcOpts()),field("Reported jurisdiction","state",p.state||"",stateOpts()),node("button",null,"Apply scope"));
 form.addEventListener("submit",e=>{e.preventDefault();set("portfolio-evidence",{...Object.fromEntries(new FormData(form)),portfolio_source:origin.source,portfolio_state:origin.state})});
 app.append(panel("Report scope",form,link("Back to saved portfolio",route("portfolio",origin),"button secondary"),node("p","small",n(list.length)+" saved source records in this scope.")));
 if(!list.length){app.append(node("p","notice","No saved records match this report scope."));return}
 const status=node("p","loading","Resolving exact source records and qualified citation groups…");app.append(status);
 const rows=await resolvePortfolioEvidence(list,signal);if(epoch!==serial)return;
 const exact=rows.filter(x=>x.record).length,unavailable=rows.filter(x=>x.resolution==="Source unavailable").length;status.replaceWith(node("p","notice",n(exact)+" of "+n(rows.length)+" exact published source records resolved; "+n(unavailable)+" source unavailable."));
 const groups=new Map(),geo=new Map();for(const x of rows){if(!groups.has(x.saved.source))groups.set(x.saved.source,[]);groups.get(x.saved.source).push(x);const g=geo.get(x.saved.state)||[0,0];g[0]++;if(x.record)g[1]++;geo.set(x.saved.state,g)}
 const summary=table(["Category","Saved","Exact matches","Numeric capacity coverage","Reported capacity sum"],[...groups].map(([source,items])=>{const unit=sourcePins[source][5],known=items.filter(x=>x.capacity!==null),sum=known.reduce((a,x)=>a+x.capacity,0);return [sourceLabel(source),n(items.length),n(items.filter(x=>x.record).length),unit?n(known.length)+" of "+n(items.length):"Not applicable",unit&&known.length&&Number.isSafeInteger(sum)?n(sum)+" "+unit:unit?"Unavailable":"Not applicable"]}));summary.classList.add("portfolio-evidence-summary");
 app.append(panel("Coverage and capacity",summary,node("p","small","Each source-specific capacity unit is reported separately. These sums are not distinct buildings or verified installed equipment.")));
 app.append(panel("Geographic concentration",table(["Reported jurisdiction","Saved records","Exact matches"],[...geo].sort(([a],[b])=>a.localeCompare(b)).map(([st,g])=>[st,...g.map(n)]))));
 const nursing=rows.filter(x=>x.saved.source==="nursing");
 if(nursing.length){const ct=table(["Historical evidence","Source edition","Matched groups","Unresolved / missing","Matched citation rows"],["health","fire"].map(kind=>{const known=nursing.filter(x=>x[kind].value!==null);return [kind==="health"?"Nursing health citations":"Nursing fire citations",kind==="health"?healthPin.release:firePin.release,n(known.length)+" of "+n(nursing.length),n(nursing.length-known.length),known.length?n(known.reduce((s,x)=>s+x[kind].value,0)):"Unavailable"]}));ct.classList.add("portfolio-evidence-citations");app.append(panel("Historical nursing citation coverage",ct,node("p","small","Only exact matched historical groups contribute to counts. Missing groups are unknown, not zero. Counts are not outstanding violations."),add(controls(),provenance("CMS health citation source","https://data.cms.gov/provider-data/dataset/r5ix-sfxw"),provenance("CMS fire citation source","https://data.cms.gov/provider-data/dataset/ifjz-ge4w"))))}
 if(nursing.length){const c=nursing.map(x=>x.cycle),known=c.filter(x=>x.value!==null);app.append(panel("Dated fire survey summary coverage",facts([["Numeric cycle 1 counts",n(known.length)+" of "+n(nursing.length)],["Reported zero",n(known.filter(x=>x.value===0).length)],["Reported positive",n(known.filter(x=>x.value>0).length)],["Unresolved / missing",n(c.length-known.length)],["Reported cycle 1 count sum",known.length?n(known.reduce((s,x)=>s+x.value,0)):"Unavailable"],["Survey processing date",cyclePin.processing]]),node("small",null,"Separate survey-summary measure, not added to historical citation rows or interpreted as current compliance."),link("Investigate saved nursing regulatory records",route("regulatory",{scope:"portfolio",state:p.state||""}),"button secondary")))}
 const headers=["Source","CCN","State","Saved name","Saved release","Current source release","Provider resolution","Published name","Capacity","Capacity unit","Capacity evidence","Health citation rows","Health evidence","Health release","Fire citation rows","Fire evidence","Fire release","Cycle 1 deficiencies","Cycle 1 evidence","Survey release","Survey processing date"];
 const values=rows.map(x=>[x.saved.source,x.saved.ccn,x.saved.state,x.saved.name,x.saved.release,sourcePins[x.saved.source][1],x.resolution,x.record?.name||"",x.capacity,x.unit,x.capacityStatus,x.health.value,x.health.status,x.health.release,x.fire.value,x.fire.status,x.fire.release,x.cycle.value,x.cycle.status,x.cycle.release,x.cycle.processing]);
 const evidenceTable=table(["Provider","Saved edition","Current resolution","Reported capacity","Health citation rows","Fire citation rows","Cycle 1 fire deficiencies"],rows.map(x=>[providerLink(x.saved),x.saved.release,x.resolution,x.capacity===null?x.capacityStatus:n(x.capacity)+" "+x.unit,citationDisplay(x.health),citationDisplay(x.fire),x.cycle.value===null?x.cycle.status:cycleDisplay(x.cycle.value)]));evidenceTable.classList.add("portfolio-evidence-records");
 app.append(panel("Exact record evidence",add(controls(),button("Export portfolio evidence",()=>csv("facilitysignal-portfolio-evidence.csv",[headers,...values]))),evidenceTable,node("p","small","CSV includes saved and published names, releases, resolution and missingness. No private data or inferred property identities.")))
 if(nursing.length)await appendPortfolioEnforcement(nursing,p,signal,epoch);
}
// Scoped comparison for arbitrary saved nursing records, not an ownership or group match.
function savedComparisonDatesScope(p){
 return nursingChronologyFilter({nc_axis:p.cd_axis,nc_from:p.cd_from,nc_to:p.cd_to,nc_mode:p.cd_mode});
}
function savedComparisonDateRows(details){
 return details.map(({saved,record,resolution})=>({saved,record,date:null,status:saved.source!=="nursing"?"not_applicable":!record?(resolution==="Source unavailable"?"directory_unavailable":"no_directory_match"):"regulatory_unavailable"}));
}
async function loadSavedComparisonDates(details,scope,signal){
 need(details.length>=2&&details.length<=4&&new Set(details.map(x=>key(x.saved))).size===details.length&&!!scope.axis,"Invalid saved chronology scope");
 const rows=savedComparisonDateRows(details),buckets=new Map();
 for(const item of rows){
  if(item.saved.source!=="nursing"||!item.record)continue;
  const r=item.record;
  need(key(r)===key(item.saved)&&r.release===sourcePins.nursing[1],"Invalid saved comparison provider association");
  const b=nursingRegulatoryBucket(r.ccn,r.state);
  if(!buckets.has(b))buckets.set(b,[]);
  buckets.get(b).push(item);
 }
 // A comparison is at most four records, with one verified read per distinct exact bucket.
 await Promise.all([...buckets.values()].map(async group=>{
  signal.throwIfAborted();
  try{
   const {verifiedBucketRecords:records}=await loadNursingRegulatory(group[0].record,signal);
   // Stage the entire bucket before it can emit a count; an unavailable bucket never becomes zero.
   const counts=group.map(({record:r})=>{
    need(Object.hasOwn(records,r.ccn),"Missing exact nursing comparison record");
    return organizationDateCounts(records[r.ccn],scope);
   });
   signal.throwIfAborted();
   group.forEach((item,i)=>{item.date=counts[i];item.status=counts[i].retained?"verified_rows":"verified_empty_family"});
  }catch(e){signal.throwIfAborted()}
 }));
 signal.throwIfAborted();
 return rows;
}
const savedComparisonDateStatus={
 not_applicable:"Not applicable to this provider category",directory_unavailable:"Directory source unavailable",
 no_directory_match:"No matching directory record",regulatory_unavailable:"Regulatory source unavailable or could not be verified",
 verified_rows:"Verified source family",verified_empty_family:"No retained rows in this source family"
};
function savedComparisonDateExport(rows,scope){
 const [family,field]=nursingChronologyAxes.find(a=>nursingDateAxisKey(a)===scope.axis),[dataset,pin,association]=nursingRegulatorySources[family];
 const header=["directory_source","directory_ccn","directory_state","provider_name","saved_source_edition","result_status","qualified_family","qualified_date_field","qualified_source_edition","qualified_dataset_id","qualified_source_sha256","qualified_pack_manifest_sha256","exact_association","date_qualification","inclusive_from","inclusive_through","matching_date_references","missing_or_uninterpreted_references","retained_family_rows"];
 return [header,...rows.map(({saved,record,status,date})=>[saved.source,saved.ccn,saved.state,record?.name||saved.name,saved.release,status,
  ...(date?[family,field,sourcePins.nursing[1],dataset,pin,nursingRegulatoryPin,association]:["","","","","","",""]),
  scope.mode==="undated"?"missing_or_uninterpreted":"calendar_date",scope.from,scope.to,date?.matching??"",date?.missing??"",date?.retained??""])];
}
async function appendSavedComparisonDateCoverage(details,p,signal,epoch){
 if(details.filter(x=>x.saved.source==="nursing").length<2)return;
 const knownReturn=typeof p.directory_return==="string"&&p.directory_return.length<=2048&&/^#directory(?:\?[^#]*)?$/.test(p.directory_return)?p.directory_return:"";
 const safePeriod=v=>typeof v==="string"&&/^\d{4}-\d{2}-\d{2}\/\d{4}-\d{2}-\d{2}$/.test(v)?v:"";
 const returnParams={records:details.map(x=>key(x.saved)).join("|"),portfolio_source:p.portfolio_source||"",portfolio_state:p.portfolio_state||"",directory_return:knownReturn,regulatory_return:regulatoryComparisonReturn(p.regulatory_return),nursing_period:safePeriod(p.nursing_period),hospital_period:safePeriod(p.hospital_period)};
 const here={...returnParams,cmp_dates:"1"},title="Compare reported nursing dates";
 const sec=panel(title,node("p","small","Compare a single historical CMS date type across the selected saved records. These references are not unique inspections, verified remediations or current compliance."));sec.id="saved-comparison-nursing-dates";app.append(sec);
 if(p.cmp_dates!=="1"){sec.append(link("Compare dates across saved nursing facilities",route("compare",here),"button secondary"));return}
 const scope=savedComparisonDatesScope(p),fields=[["","Choose a reported date type"],...nursingChronologyAxes.map(a=>[nursingDateAxisKey(a),a[2]])];
 const bounds=[field("Reported date from","cd_from",scope?.from||""),field("Reported date through","cd_to",scope?.to||"")];
 for(const el of bounds)el.querySelector("input").type="date";
 const form=add(node("form","filterbar"),field("Source date reference","cd_axis",scope?.axis||"",fields),field("Date qualification","cd_mode",scope?.mode||"",[["","Reported calendar dates"],["undated","Missing or uninterpreted dates"]]),bounds,node("button",null,"Apply saved chronology filters"));
 const mode=form.elements.namedItem("cd_mode"),sync=()=>{for(const el of bounds){if(mode.value==="undated")el.remove();else form.insertBefore(el,form.lastElementChild)}};
 sync();mode.addEventListener("change",sync);
 form.addEventListener("submit",e=>{e.preventDefault();set("compare",{...here,...Object.fromEntries(new FormData(form))})});sec.append(form);
 if(!scope){sec.append(node("p","notice","Invalid comparison dates. Choose a known date type and compatible date bounds."));return}
 if(!scope.axis){sec.append(node("p","notice","Choose one CMS source date type to compare."));return}
 const busy=node("p","loading","Verifying date references for the selected nursing facilities…");sec.append(busy);
 const rows=await loadSavedComparisonDates(details,scope,signal);if(epoch!==serial||signal.aborted)return;
 const matched=rows.filter(x=>x.date?.matching>0),verified=rows.filter(x=>x.date),unknown=rows.filter(x=>x.saved.source==="nursing"&&!x.date);
 const refs=matched.reduce((a,x)=>a+x.date.matching,0);
 const forReturn={...here,cd_axis:scope.axis,cd_mode:scope.mode,cd_from:scope.from,cd_to:scope.to};
 let returnHash=route("compare",forReturn);
 if(returnHash.length>=1000)returnHash=route("compare",{...forReturn,directory_return:"",regulatory_return:""});
 const cell=({saved,record,date})=>add(node("div"),date?link(record.name,route("facility",{source:"nursing",state:record.state,ccn:record.ccn,nursing_chronology:"1",regulatory_focus:"1",nc_axis:scope.axis,nc_mode:scope.mode,nc_from:scope.from,nc_to:scope.to,return:returnHash})):node("span",null,saved.name),node("small",null,saved.state+" · "+saved.ccn));
 const grid=namedTable("saved-comparison-date-rows","Saved nursing date-reference coverage",["Saved record","Evidence coverage","Matching references","Missing or uninterpreted","Retained source rows"],rows.map(x=>[cell(x),savedComparisonDateStatus[x.status],x.date?n(x.date.matching):"—",x.date?n(x.date.missing):"—",x.date?n(x.date.retained):"—"]));
 busy.replaceWith(node("p","notice",n(refs)+" matching source references across "+n(matched.length)+" of "+n(verified.length)+" verified nursing records. "+n(unknown.length)+" nursing records could not be verified; no counts were inferred."));
 const exportBtn=button("Export saved chronology comparison (CSV)",()=>csv("facilitysignal-saved-nursing-chronology-comparison.csv",savedComparisonDateExport(rows,scope)),"secondary");
 exportBtn.disabled=!verified.length;
 sec.append(exportBtn,grid);sec.dataset.ready="true";
}
// Opt-in combined report. Preserve the exact selected provider identities and evidence grain.
/* Existing admitted hospital sources only; retain form, edition, association and unknowns. */
function hospitalBriefHptRows(r,hpt){
 const section="Historical price transparency enforcement",source="FS-169 · CMS hospital price transparency enforcement";
 const period=hpt?.manifest.source.period??"2026-07-01/2026-07-31";
 const href=route("hpt-enforcement",{state:r.state}),timeline=nursingBriefHref(r,"facility",{timeline_source:"hpt-enforcement",timeline_focus:1});
 const state=!hpt?"source_unavailable":hpt.assigned.length?"retained":hpt.unresolved.length?"association_unresolved":"no_retained_rows";
 const association=state==="source_unavailable"?"Source unavailable; no action count inferred":state==="association_unresolved"?"Only unresolved multiple directory candidates; no action attributed":state==="no_retained_rows"?"No retained exact directory candidate; no compliance inference":"Exact reported name, address, city and state directory candidate; not a confirmed physical site, unique fine, or current compliance determination";
 const assigned=hpt?.assigned??[],known=state==="retained"||state==="no_retained_rows";
 const latest=assigned.reduce((best,x)=>fiscalDate(x[10])&&(!best||x[10]>best[10]||x[10]===best[10]&&x[0]<best[0])?x:best,null);
 const row=(metric,value,unit,evidence,ref,url,assoc=association)=>({section,metric,value,unit,state:evidence,period,source,sha:hptSource,association:assoc,reference:ref,href:url});
 return [
  row("Exact candidate historical action rows",known?assigned.length:null,"source action rows",state,"single_exact_candidate",known?timeline:href),
  row("Civil monetary penalty notice rows",known?assigned.filter(x=>x[9]==="CMP Notice").length:null,"source action rows",state,"action_category=CMP Notice",known?nursingBriefHref(r,"facility",{timeline_source:"hpt-enforcement",timeline_q:"CMP Notice",timeline_focus:1}):href),
  row("Assigned action rows without a normalized date",known?assigned.filter(x=>!fiscalDate(x[10])).length:null,"source action rows",state,"date_unavailable",known?nursingBriefHref(r,"facility",{timeline_source:"hpt-enforcement",timeline_dates:"unknown",timeline_focus:1}):href),
  row("Unresolved source rows (not attributed)",hpt?hpt.unresolved.length:null,"source candidate rows",!hpt?"source_unavailable":hpt.unresolved.length?"retained":"no_retained_rows","multiple_exact_candidates",href,hpt?"Multiple exact directory candidates remain source-native; not included in facility counts":"Source unavailable; no candidate count inferred"),
  row("Most recent qualified historical action date",latest?.[10]??null,"source date",latest?"reported":state==="retained"?"date_not_reported":state,latest?"source_ordinal:"+latest[0]+";case_id:"+latest[2]:null,latest?hptExactActionHref(latest):href)
 ];
}
async function loadHospitalNoticeEvidence(r,signal){
 need(r.source==="hospital"&&r.release===sourcePins.hospital[1],"Unqualified hospital notice identity");
 let pack;
 try{pack=await publicNoticeIndex(signal)}catch(e){signal.throwIfAborted();return {state:"source_unavailable",rows:[]}}
 signal.throwIfAborted();
 const rows=pack.rows.filter(x=>x[6]==="registry_and_directory_candidate"&&x[8]?.[0]===r.source&&x[8][1]===r.state&&x[8][2]===r.ccn);
 const manifest=pack.m;
 if(!rows.length)return {manifest,state:"no_match",rows:[]};
 try{
  const {item}=await loadCertification(certificationScopes.hospital[0],r.ccn,signal);
  signal.throwIfAborted();
  if(verifiedSavedNoticeRows(r,rows,item))return {manifest,state:"qualified",rows:rows.sort((a,b)=>b[1].localeCompare(a[1])||a[0]-b[0])};
 }catch(e){signal.throwIfAborted()}
 return {manifest,state:"registry_unverified",rows:[]};
}
function hospitalBriefNoticeRows(r,scope){
 const section="Historical CMS legal notices",source="FS-181 · CMS historical legal notices";
 const period=scope?.manifest?.source?.source_capture??"";
 const href=route("public-notices",{state:r.state});
 const association="One verified historical registry and exact typed directory candidate; no effective termination, current certification or compliance inference";
 const make=(metric,value,unit,state,reference,path,note)=>({section,metric,value,unit,state,period,source,sha:publicNoticeSource,association:note,reference,href:path});
 if(scope?.state==="qualified")return scope.rows.map(row=>make(row[4],row[1],"reported notice date","reported",
  "source row "+row[0],noticeEditionPath(row,scope.manifest.source.source_sha256),association));
 const state=scope?.state==="registry_unverified"?"association_unresolved":scope?.state==="no_match"?"no_retained_rows":"source_unavailable";
 const note=state==="association_unresolved"?"Matched pointer failed independent registry verification; no notice attributed":
  state==="no_retained_rows"?"No matching row in the pinned notice edition; not a compliance determination":"Notice edition could not be verified; no count inferred";
 return [make("Historical notice observations",null,"source rows",state,null,href,note)];
}
function hospitalBriefRows(r,qcor,emtala,general,reports,hpt,notices,balances){
 need(r.source==="hospital"&&r.release===sourcePins.hospital[1],"Unqualified hospital brief identity");
 const rows=[],put=(section,metric,value,unit,state,period,source,sha,association,reference,href)=>rows.push({section,metric,value,unit,state,period,source,sha,association,reference,href});
 const dossier=nursingBriefHref(r,"facility");
 for(const [e,label,source,sha,capture,view] of [[qcor,"Hospital QCOR","FS-020 · CMS QCOR Hospital 2567",hospitalQcorSource,"Captured 2026-11-25T19:05:37.859410+00:00; publisher edition not reported","hospital-regulatory"],[emtala,"EMTALA (overlaps hospital QCOR)","CMS QCOR EMTALA 2567s",emtalaSource,"Captured 2026-12-01T19:40:25.097541+00:00; publisher edition not reported","emtala-regulatory"]]){
  const record=e?.record,raw=record?.directory_sources.length===1&&record.directory_sources[0]===r.source?record.rows:null;
  const state=!e?"source_unavailable":record&&!raw?"association_unresolved":!record?"no_retained_rows":"retained";
  const association=state==="association_unresolved"?"Ambiguous directory association; no facility count inferred":state==="source_unavailable"?"Source unavailable; no association inferred":state==="no_retained_rows"?"No retained exact CCN/state observation; no compliance inference":"Exact reported CCN and state; source-scoped historical evidence, not a compliance determination";
  const params={ccn:r.ccn,state:r.state},href=route(view,params),hospital=view==="hospital-regulatory";
  const groupHref=kind=>route(view,{...params,kind,qcor_view:"survey"});
  put("Historical regulatory evidence",label+" deficiency-tag rows",raw?raw.filter(x=>x[7]==="tag").length:state==="no_retained_rows"?0:null,"source rows",state,capture,source,sha,association,"row_kind=tag",hospital&&raw?groupHref("tag"):href);
  if(hospital){
   put("Historical regulatory evidence",label+" memo rows",raw?raw.filter(x=>x[7]==="memo").length:state==="no_retained_rows"?0:null,"source rows",state,capture,source,sha,association,"row_kind=memo",raw?groupHref("memo"):href);
   const latest=raw?.reduce((best,x)=>fiscalDate(x[2])&&(!best||x[2]>best[2]||x[2]===best[2]&&x[0]<best[0])?x:best,null)??null;
   const latestHref=latest?route("hospital-finding",{...params,ordinal:latest[0],qcor_view:"survey"}):href;
   put("Historical regulatory evidence","Most recent retained hospital QCOR survey date",latest?.[2]??null,"source date",raw?(latest?"reported":"date_not_reported"):state,capture,source,sha,association,"survey_date",latestHref);
  }
 }
 for(const [i,label,unit] of [[7,"Hospital type","reported classification"],[8,"Reported hospital ownership","reported institutional classification"],[9,"Emergency services","reported service"],[10,"Birthing-Friendly designation","reported designation"],[11,"CMS overall hospital quality rating","CMS stars"],[12,"CMS rating footnote","publisher code"]]){
  const value=general?.row[3][i]??null;
  put("CMS hospital general information",label,value,unit,!general?"source_unavailable":value===""||value==="Not Available"?"not_reported":"reported",hospitalGeneralPin.release,"CMS Hospital General Information · xubh-q36u",hospitalGeneralPin.source,"Exact hospital CCN/state and original source field; reported ownership is not property ownership; edition is not a measurement period",general?String(general.row[0])+":"+general.manifest.source.fields[i].field:label,dossier);
 }
 rows.push(...hospitalBriefHptRows(r,hpt),...hospitalBriefNoticeRows(r,notices));
 const pin=historicalPins.hospital;
 if(!reports?.length)put("Historical cost-report capacity","Selected hospital cost reports",null,"reports",reports===undefined?"source_unavailable":"no_report_in_published_cohort","FY2024 published cohort","CMS hospital cost report",pin.payload,"Exact CCN/state within the published cohort",null,nursingBriefHref(r,"historical-reports"));
 else for(const x of reports){
  const v=x.measures.available_beds_at_period_end;
  put("Historical cost-report capacity",historicalFieldLabels.available_beds_at_period_end,v,"beds",v===null?"not_reported":"reported",x.period_begin+" to "+x.period_end,"CMS hospital cost report",pin.payload,"Exact CCN/state within the published cohort; fiscal-period capacity is not current certified capacity",x.report_key,nursingBriefHref(r,"historical-report",{report:x.report_key}));
  if(snfPublic()){
   const label="Historical hospital costs and balances (USD)",when=x.period_begin+" to "+x.period_end,href=nursingBriefHref(r,"historical-report",{report:x.report_key});
   if(!balances)put(label,"Hospital accounting records",null,"USD","source_unavailable",when,"CMS FY2024",hospitalFiscalPin.sha,hospitalLimit,x.report_key,href);
   else hospitalAmountsFor(balances,r,x).forEach((value,i)=>{
    const {pin:origin,native,scope}=fiscalSource(i);
    put(i<16?label:fiscalSections[i<23?0:1],fiscalMeasures[i][1],value??null,"USD",value===undefined?"source_unavailable":value===null?"not_reported":value===0?"reported_zero":"reported",when,(native?"CMS HCRIS":"CMS hospital cost report")+" · "+hospitalCoordinate(i),native?i<16?origin.header.archive:origin.header.numeric_source:origin.header.puf,fiscalMeasures[i][2]+". "+scope,x.report_key,href)
   });
  }
 }
 return rows;
}
async function loadHospitalBrief(r,signal){
 const [qcor,emtala,general,reports,hpt,notices,balances]=await Promise.allSettled([hospitalQcor(r.ccn,r.state,signal),loadEmtala(r.ccn,r.state,signal),(async()=>{
  const manifest=await hospitalGeneralManifest(signal),dirs=await directory("hospital",signal),rows=await hospitalGeneralState(manifest,r.state,signal,dirs),row=rows.find(x=>x[1]===r.ccn);
  need(row,"Exact hospital general record unavailable");return {manifest,row}
 })(),historicalReports("hospital",signal).then(by=>reportRows(by,r)),loadHptForProvider(r,signal),loadHospitalNoticeEvidence(r,signal),snfPublic()?hospitalAmountsForReports(signal):undefined]);
 signal.throwIfAborted();return hospitalBriefRows(r,qcor.value,emtala.value,general.value,reports.value,hpt.value,notices.value,balances.value);
}


function hospitalBriefReturn(r,raw){
 const fallback=nursingBriefHref(r,"facility");
 if(typeof raw!=="string"||raw.length>=1000||!/^#(?:facility|compare)\?[^#]+$/.test(raw))return ["Back to provider dossier",fallback];
 const [view,query]=raw.slice(1).split(/\?(.*)/s),p=new URLSearchParams(query);
 if([...p.keys()].length!==new Set(p.keys()).size)return ["Back to provider dossier",fallback];
 if(view==="facility"&&p.get("source")==="hospital"&&p.get("state")===r.state&&p.get("ccn")===r.ccn)return ["Back to provider dossier",raw];
 if(view==="compare"&&p.get("briefs")==="providers"&&(p.get("records")||"").split("|").includes(key(r)))return ["Back to combined evidence report",raw];
 if(view==="compare"&&p.has("providers"))try{
  if(sharedFacilityEvidenceSelection(p).some(x=>key(x)===key(r)))return ["Back to combined evidence report",raw]
 }catch{/* Invalid or retired public links return to the provider. */}
 return ["Back to provider dossier",fallback];
}
function hospitalPropertyRows(r,d,sites){
 const href=waterRoute({source:"hospital",ccn:r.ccn}),section="NYC address candidates";
 const association="Street and ZIP match only. Verify facility identity, equipment use, ownership and current conditions independently. Source rows may repeat visits.";
 const base={section,href,association,sha:waterPin.sha,reference:null,source:"FS-182 · NYC care sites",metric:"Matching city site rows",unit:"source rows"};
 if(!d)return [{...base,value:null,state:"source_unavailable",period:"Edition unavailable"}];
 const matches=waterFilters(sites,{source:"hospital",ccn:r.ccn});
 const result=[{...base,value:matches.length||null,state:matches.length?"retained":"no_match",period:d.sources["FS-182"].rows_updated_utc}];
 const pairs=new Map(matches.filter(s=>s.bin_bbl).map(s=>[s.bin_bbl,s]));
 for(const [pair,site] of pairs){
  for(const family of ["FS-094","FS-095","FS-183","FS-185","FS-186","FS-191","FS-192","FS-193"]){
   const records=site.records[family];
   if(!records?.length)continue;
   const src=d.sources[family],row={...base,reference:pair,href:waterRoute({site:site.row,family}),source:family+" · "+src.dataset,period:src.rows_updated_utc,state:"retained"};
   result.push({...row,metric:pair+" · "+waterFamilies[family]+" (rows)",value:records.length});
   if(family==="FS-094"){
    const ids=waterTowerReview(d,[site]).filter(x=>x[1]&&x[2]).length;
    result.push({...row,metric:pair+" · Distinct registered system IDs",value:ids||null,state:ids?"retained":"not_reported",unit:"system IDs"})
   }
  }
 }
 return result
}
async function loadHospitalPropertyRows(r,signal){
 if(r.state!=="NY"||!snfPublic())return [];
 let d,sites;
 try{
  d=await exact(waterPin.file,waterPin.sha,signal);
  sites=waterIndex(d)
 }catch(error){signal.throwIfAborted();return hospitalPropertyRows(r,null,[])}
 return hospitalPropertyRows(r,d,sites)
}
async function hospitalFacilityBrief(p,signal,epoch){
 need(p.source==="hospital"&&baseline.manifest.jurisdictions.includes(p.state)&&/^[A-Z0-9]{6}$/.test(p.ccn||""),"Invalid exact hospital brief identity");
 const dir=await directory("hospital",signal);signal.throwIfAborted();if(epoch!==serial)return;
 const r=dir.find(x=>x.state===p.state&&x.ccn===p.ccn);need(r,"Exact hospital provider not in the published directory");
 const [label,href]=hospitalBriefReturn(r,p.return),loading=node("p","loading","Checking exact CMS regulatory, hospital quality and cost-report evidence…");
 app.append(link(label,href),pagehead("Discover / due diligence","Hospital evidence brief",r.name+" · "+r.state+" · CMS "+r.ccn),loading);
 const [rows,propertyRows]=await Promise.all([loadHospitalBrief(r,signal),loadHospitalPropertyRows(r,signal)]);
 if(epoch!==serial||signal.aborted)return;
 rows.push(...propertyRows);
 loading.remove();
 app.append(panel("Evidence and export",node("p","small","QCOR and EMTALA rows may overlap. Tag and memo rows are not distinct inspections or current violations. Price transparency rows are historical actions, not distinct fines, dollar amounts or current compliance. Legal notices and rescissions are separate dated observations, not proof of an effective termination. Reported hospital ownership is not property ownership. Fiscal-period beds are not current certified capacity."),add(controls(),button("Download hospital evidence brief CSV",()=>csv("facilitysignal-hospital-brief-"+r.state+"-"+r.ccn+".csv",nursingBriefExportRows(r,rows,location.href)),"secondary"),link("Open provider dossier",nursingBriefHref(r,"facility"),"button secondary")),node("p","small","Import directory_ccn and source_reference as text in spreadsheets to preserve leading zeros.")));
 for(const section of [...new Set(rows.map(x=>x.section))]){
  const displayRows=rows.filter(x=>x.section===section).map(x=>[x.metric,x.value===null?nursingBriefStates[x.state]:typeof x.value==="number"?n(x.value):x.value,nursingBriefStates[x.state],x.period,x.source,link(x.reference===null?"Open evidence":"Open "+x.reference,x.href)]);
  if(section==="NYC address candidates")app.append(node("p","small",propertyRows[0].association));
  app.append(panel(section,namedTable("hospital-brief-"+section.toLowerCase().replaceAll(" ","-"),section,["Evidence","Reported value","Evidence status","Edition / period","Source","Drill-down"],displayRows)));
 }
}

const facilityEvidenceKinds=Object.freeze(["hospital","nursing","home-health","hospice"]);
const homeCareEvidenceKinds=Object.freeze(["home-health","hospice"]);
function sharedFacilityEvidenceSelection(q){
 need(q.size===1&&q.getAll("providers").length===1,"Invalid shareable evidence report link");
 const entries=q.get("providers").split("|"),seen=new Set();
 need(entries.length>=2&&entries.length<=4,"Select two to four public provider records");
 return entries.map(s=>{
  const fields=s.split(":"),[source,state,ccn,pin]=fields,identity=fields.slice(0,3).join(":");
  need(fields.length===4&&facilityEvidenceKinds.includes(source)&&baseline.manifest.jurisdictions.includes(state)&&/^[A-Z0-9]{6}$/.test(ccn)&&/^[a-f0-9]{64}$/.test(pin)&&!seen.has(identity),"Invalid or duplicate exact public provider key");
  need(pin===sourcePins[source][3],"A directory edition in this link is no longer published; reopen the comparison to create a new link");
  seen.add(identity);
  return {source,state,ccn}
 });
}
function publicEvidenceBriefReturn(r,raw){
 if(typeof raw!=="string"||raw.length>=1000||!/^#compare\?[^#]+$/.test(raw))return null;
 try{
  const q=new URLSearchParams(raw.slice("#compare?".length));
  if(!sharedFacilityEvidenceSelection(q).some(x=>key(x)===key(r)))return null;
  return route("compare",{providers:q.get("providers")});
 }catch{return null}
}
function sharedFacilityEvidenceHref(records){
 need(records.length>=2&&records.length<=4&&records.every(r=>facilityEvidenceKinds.includes(r.source)&&r.release===sourcePins[r.source][1]),"The report requires exact public directory records");
 return route("compare",{providers:records.map(r=>[r.source,r.state,r.ccn,sourcePins[r.source][3]].join(":")).join("|")});
}
async function sharedFacilityEvidenceDetails(selected,signal){
 const byType=new Map();
 await Promise.all([...new Set(selected.map(x=>x.source))].map(async source=>{
  try{byType.set(source,new Map((await directory(source,signal)).map(r=>[key(r),r])))}
  catch{signal.throwIfAborted()}
 }));
 signal.throwIfAborted();
 return selected.map(x=>{
  const index=byType.get(x.source),record=index?.get(key(x))??null;
  return {saved:{...x,name:record?.name??sourceLabel(x.source)+" "+x.ccn,release:sourcePins[x.source][1]},record,resolution:!index?"Source unavailable":record?"Exact source record":"No matching record"}
 });
}
function homeCareRowsForCombinedReport(r,rows){
 need(homeCareEvidenceKinds.includes(r.source)&&r.release===sourcePins[r.source][1],"Unqualified home-care report identity");
 return rows.map(([source,state,ccn,kind,status,dataset,edition,period,date,reference,detail,href])=>{
  need(source===r.source&&state===r.state&&ccn===r.ccn,"Mixed home-care evidence identity mismatch");
  const exact=["exact_historical_group","exact_historical_row","exact_historical_registry_observation"].includes(status);
  return {section:"Historical home-care evidence",metric:kind,value:exact?detail:null,unit:"",
   state:status,period,source:dataset,sha:edition,association:exact?"Exact published provider key; independent historical source":"No exact source link established",reference:reference||null,href,reported_date:date};
 })
}
async function portfolioNursingBrief(p,details,signal,epoch,mixed=false,shared=false){
 need(details.every(x=>mixed?facilityEvidenceKinds.includes(x.saved.source):x.saved.source==="nursing"),mixed?"Combined facility evidence requires saved hospital, nursing, home-health or hospice records":"Combined nursing evidence requires only saved nursing records");
 const back={...p};delete back.briefs;const href=route("compare",p),includesHomeCare=details.some(x=>homeCareEvidenceKinds.includes(x.saved.source));
 app.append(shared?link("Find facilities",route("directory")):link("Back to comparison",route("compare",back)),pagehead(shared?"Public research / due diligence":"Portfolio / due diligence",mixed?"Combined facility evidence report":"Combined nursing evidence report",shared?"Public directory records and published evidence for each provider. No portfolio is needed.":mixed?(includesHomeCare?"Selected saved hospital, nursing, home-health or hospice records, with separate source-backed evidence for each provider.":"Selected saved hospital and nursing records, with separate source-backed evidence for each provider."):"Selected saved nursing records, with separate source-backed evidence for each provider."));
 const notice=panel("Evidence scope",node("p","small","Historical source rows are not distinct inspections or current violations. Cycle 1 counts and historical citations are separate. Group membership is reported affiliation, not ownership. Fiscal-period capacity is not current certified capacity. No combined risk score or cross-provider totals."));
 if(mixed)notice.append(node("p","small","Hospital QCOR and EMTALA overlap: do not add their counts. Memo rows are not citations. Price transparency rows are historical actions, not distinct fines or current compliance. Legal notices and rescissions do not establish effective termination or current certification. CMS quality stars and reported ownership classifications are source literals, not property risk or legal title. This is a scoped evidence brief, not a complete regulatory or financial statement."));
 if(includesHomeCare)notice.append(node("p","small","Home-health and hospice surveys, notices and registry entries are independent historical observations. A shared provider or reported date does not link a notice to an inspection or establish present-day certification or compliance."));
 const loading=node("p","loading","Checking exact regulatory, affiliation and historical capacity evidence…");app.append(notice,loading);
 const [aff,history,cycles,financial,statement]=details.some(x=>x.saved.source==="nursing")?await Promise.allSettled([chains(signal),historicalReports("nursing",signal),cycleEvidence(signal),shared&&!snfPublic()?undefined:snfFinancialReports(signal),snfPublic()?nursingStatement(signal):undefined]):[];
 if(snfPublic()&&details.some(x=>x.saved.source==="nursing"))notice.append(node("p","small",snfFinancialPin.limit),node("p","small",nursingStatementNote+" "+nursingCostReason));
 const sections=[];
 for(const x of details){
  signal.throwIfAborted();const r=x.record;
  if(!r){sections.push({x,rows:null});continue}
  need(key(r)===key(x.saved)&&r.release===sourcePins[r.source][1],"Combined report identity mismatch");
  if(r.source==="hospital"){
   const [brief,property]=await Promise.all([loadHospitalBrief(r,signal),loadHospitalPropertyRows(r,signal)]);
   sections.push({x,rows:[...brief,...property]});continue
  }
  if(homeCareEvidenceKinds.includes(r.source)){
   const evidence=await homeCareEvidenceInputs(r,signal);
   sections.push({x,rows:homeCareRowsForCombinedReport(r,homeCareEvidenceRows(r,evidence))});continue
  }
  let reg,affiliation,reports,cycle;
  try{reg=await loadNursingRegulatory(r,signal)}catch(e){signal.throwIfAborted()}
  try{const c=aff.value,k=evidenceKey(r);need(c?.membership.has(k),"Exact affiliation unavailable");const id=c.membership.get(k);affiliation=id===null?null:c.groups.get(id);need(affiliation!==undefined,"Reported group unavailable")}catch(e){affiliation=undefined}
  try{if(history.status==="fulfilled")reports=reportRows(history.value,r)}catch(e){reports=undefined}
  if(cycles.status==="fulfilled"&&cycles.value.has(evidenceKey(r)))cycle=cycles.value.get(evidenceKey(r));
  sections.push({x,rows:[...nursingBriefRows(r,reg,affiliation,reports,cycle,financial?.value,!shared||snfPublic()),...nursingExpenseBriefRows(r,reports,statement?.value)]});
 }
 if(epoch!==serial||signal.aborted)return;loading.remove();
 const [header]=nursingBriefExportRows(null,[],location.href);
 const savedColumns=shared?[]:["saved_name","saved_edition"];
 const exported=[[...header,...savedColumns,"provider_resolution",...(includesHomeCare?["reported_event_date"]:[])]];
 for(const {x,rows} of sections){
  const s=x.saved,r=x.record;
  if(!rows){
   exported.push([s.source,"",s.ccn,s.state,"","Provider resolution","Exact published directory record","","","provider_unresolved","",sourcePins[s.source][4],sourcePins[s.source][3],x.resolution,s.ccn,new URL(href,location.href).href,...(shared?[]:[s.name,s.release]),x.resolution,...(includesHomeCare?[""]:[])]);
   app.append(panel(s.name+" · "+s.state+" · "+s.ccn,node("p","notice",x.resolution+"; no facility evidence inferred.")));continue
  }
  exported.push(...nursingBriefExportRows(r,rows,location.href).slice(1).map((row,i)=>[...row,...(shared?[]:[s.name,s.release]),x.resolution,...(includesHomeCare?[rows[i].reported_date??""]:[])]));
  app.append(panel(r.name+" · "+r.state+" · "+r.ccn,add(controls(),link("Open provider dossier",nursingBriefHref(r,"facility",href.length<1000?{return:href}:{}),"button secondary"),r.source==="nursing"?link("Open individual evidence brief",nursingBriefHref(r,"facility-brief",shared?{return:href}:{}),"button secondary"):homeCareEvidenceKinds.includes(r.source)?link("Open individual home-care evidence brief",nursingBriefHref(r,"home-care-brief",shared?{return:href}:{}),"button secondary"):mixed?link("Open individual hospital evidence brief",nursingBriefHref(r,"hospital-brief",{return:href.length<1000?href:""}),"button secondary"):null),namedTable("portfolio-brief-"+(mixed?r.source+"-":"")+r.state+"-"+r.ccn,"Evidence for "+(mixed?sourceLabel(r.source)+" ":"")+r.state+" "+r.ccn,["Evidence section","Metric","Reported value","Evidence status","Edition / period","Source","Drill-down"],rows.map(v=>[v.section,v.metric,v.value===null?nursingBriefStates[v.state]:typeof v.value==="number"?n(v.value):v.value,nursingBriefStates[v.state],v.reported_date?[v.period,"Reported "+v.reported_date].filter(Boolean).join(" · "):v.period,v.source,link(v.reference===null?"Open evidence":"Open "+v.reference,v.href)]))));
 }
 const summary=includesHomeCare||shared?panel("Report actions"):notice;
 if(includesHomeCare||shared)notice.before(summary);
 summary.append(node("p","small",n(details.length)+(shared?" selected public facility records; ":includesHomeCare?" selected saved facility records; ":mixed?" selected saved hospital or nursing records; ":" selected saved nursing records; ")+n(sections.filter(s=>s.rows!==null).length)+" exact published records resolved."),button("Download combined evidence CSV",()=>csv(mixed?"facilitysignal-combined-facility-evidence.csv":"facilitysignal-combined-nursing-evidence.csv",exported),"secondary"),node("p","small","Import directory_ccn and source_reference as text in spreadsheets to preserve leading zeros."));
 if(shared)summary.append(node("p","small","You can share this address. It identifies only public provider keys and their directory editions. Evidence shows the currently published editions listed below; download the CSV to keep a dated copy."));
 else if(sections.every(x=>x.x.record))summary.append(link("Open shareable public report",sharedFacilityEvidenceHref(sections.map(x=>x.x.record)),"button secondary"));
}

// Cross-category survey comparison is opt-in and uses the established source-specific admission and exact selectors.
const savedSurveyKinds=Object.freeze({
 "home-health":{view:"hha-regulatory",source:"FS-032",label:"CMS home health (FS-032)",edition:hhaSurveySource,match:(x,r)=>x[27]===true&&x[4]===r.ccn&&x[1]===r.state,ref:hhaSurveyRowRef,manifest:hhaSurveyManifest,load:hhaSurveyShard},
 "hospice":{view:"hospice-regulatory",source:"FS-021",label:"CMS hospice (FS-021)",edition:hospiceSurveySource,match:(x,r)=>x[28]===true&&x[4]===r.ccn&&x[1]===r.state,ref:hospiceSurveyRowRef,manifest:hospiceSurveyManifest,load:hospiceSurveyShard},
 "hospital":{view:"cah-regulatory",source:"FS-023",label:"CMS critical access hospital (FS-023)",edition:cahSource,match:(x,r)=>x[1]===r.ccn&&x[4]===r.state&&x[12]==="one_exact_ccn_state_candidate"&&x[13]===r.state,ref:cahSurveyRowRef,manifest:cahManifest,load:(m,st,signal)=>cahLoadRows(m,[st],signal)}
});
const savedSurveyStatus={
 not_applicable:"Not covered by these historical source packs",
 directory_unavailable:"Provider directory unavailable",
 directory_no_match:"No exact current provider-directory match",
 source_unavailable:"Historical survey source unavailable",
 jurisdiction_absent:"Jurisdiction not present in retained survey source",
 no_record:"No matching retained observations",
 no_exact_group:"Matching observations, but no qualified exact survey key",
 qualified:"Exact historical survey groups"
};
function savedSurveyResult(record,rows,spec){
 const matched=rows.filter(x=>spec.match(x,record)),groups=new Map();
 for(const row of matched){
  const p=spec.ref(row);
  if(!p||p.state!==record.state||p.ccn!==record.ccn||p.edition!==spec.edition)continue;
  const k=JSON.stringify([p.state,p.ccn,p.event,p.date,p.reporter??"",p.edition]);
  if(!groups.has(k))groups.set(k,p);
 }
 const ordered=[...groups.values()].sort((a,b)=>b.date.localeCompare(a.date)||a.event.localeCompare(b.event)||(a.reporter??"").localeCompare(b.reporter??""));
 return {state:ordered.length?"qualified":matched.length?"no_exact_group":"no_record",
         count:ordered.length||null,latest:ordered.length?ordered.filter(q=>q.date===ordered[0].date):[]};
}
async function loadSavedSurveyComparison(chosen,signal){
 need(chosen.length>=2&&chosen.length<=4&&new Set(chosen.map(key)).size===chosen.length,"Invalid saved survey comparison scope");
 const dirs=new Map(),manifests=new Map(),shards=new Map();
 const once=(cache,k,load)=>{if(!cache.has(k))cache.set(k,Promise.resolve().then(load));return cache.get(k)};
 return Promise.all(chosen.map(async saved=>{
  const spec=Object.hasOwn(savedSurveyKinds,saved.source)?savedSurveyKinds[saved.source]:null,empty=(state)=>({saved,spec,state,count:null,latest:[]});
  if(!spec)return empty("not_applicable");
  let exactRecord;
  try{
   const records=await once(dirs,saved.source,()=>directory(saved.source,signal));
   signal.throwIfAborted();
   exactRecord=records.find(r=>key(r)===key(saved)&&r.release===sourcePins[saved.source][1]);
  }catch{signal.throwIfAborted();return empty("directory_unavailable")}
  if(!exactRecord)return empty("directory_no_match");
  try{
   const m=await once(manifests,spec.source,()=>spec.manifest(signal));
   signal.throwIfAborted();
   if(!Object.hasOwn(m.shards,exactRecord.state))return empty("jurisdiction_absent");
   const rows=await once(shards,JSON.stringify([spec.source,exactRecord.state]),()=>spec.load(m,exactRecord.state,signal));
   signal.throwIfAborted();
   return {saved,spec,...savedSurveyResult(exactRecord,rows,spec)};
  }catch{signal.throwIfAborted();return empty("source_unavailable")}
 }));
}
async function savedSurveyComparisonPage(p,chosen,signal,epoch){
 const back=Object.fromEntries(Object.entries(p).filter(([k])=>k!=="survey_review"));
 app.append(pagehead("Portfolio / compare surveys","Compare reported survey evidence","Review exact retained home health, hospice and critical access hospital survey groups for up to four saved records. Historical source coverage is not a current inspection or compliance finding."));
 const wait=node("p","loading","Checking source editions, jurisdictions and exact survey keys…");app.append(wait);
 const rows=await loadSavedSurveyComparison(chosen,signal);
 if(epoch!==serial||signal.aborted)return;
 const mklink=(x,q)=>link(q.event+(q.reporter?" · "+q.reporter:""),route(x.spec.view,q));
 const records=table(["Saved provider","Reported state","Source","Evidence status","Exact source groups","Latest qualified reported date","Open every group on that date"],rows.map(x=>[
  providerLink(x.saved),x.saved.state,x.spec?.label??"Not applicable",savedSurveyStatus[x.state],
  x.count===null?"Unavailable":n(x.count),x.latest[0]?.date??"Unavailable",
  x.latest.length?add(controls(),...x.latest.map(q=>mklink(x,q))):"Unavailable"
 ]));records.setAttribute("role","region");records.setAttribute("aria-label","Historical survey comparison");records.tabIndex=0;
 const fields=["directory_source","directory_ccn","reported_state","survey_source","survey_source_sha256","source_evidence_status","qualified_source_groups","latest_qualified_reported_date","survey_event","reported_authority","evidence_path"];
 const values=rows.flatMap(x=>x.latest.length?x.latest.map(q=>[x.saved.source,x.saved.ccn,x.saved.state,x.spec.source,x.spec.edition,x.state,x.count,q.date,q.event,q.reporter||"",route(x.spec.view,q)]):
  [[x.saved.source,x.saved.ccn,x.saved.state,x.spec?.source||"",x.spec?.edition||"",x.state,null,"","","",""]]);
 const section=panel("Exact published survey evidence",node("p","small","On a narrow screen, scroll within the table to reach the survey links."),records,add(controls(),
  button("Export historical survey comparison",()=>csv("facilitysignal-historical-survey-comparison.csv",[fields,...values]),"secondary"),
  link("Back to saved-record comparison",route("compare",back),"button secondary")),
  node("p","small","Counts refer to distinct exact keys within each source edition. Do not add them across programs or read missing matches as zero findings. Tied dates retain every qualified group and published authority."));
 section.id="saved-survey-comparison";section.dataset.ready="true";wait.replaceWith(section)
}

const savedNoticeStatus=Object.freeze({
 qualified:"Matched historical source rows",no_match:"No matched row in this retained edition",
 not_applicable:"No supported registry directory pairing for this category",directory_unavailable:"Provider directory unavailable",
 directory_no_match:"No exact current provider-directory match",source_unavailable:"Historical legal notice source unavailable",
 registry_unverified:"Matched notice pointer could not be independently verified"
});
function verifiedSavedNoticeRows(record,rows,item){
 if(!rows.length||!item||item.directory_candidates.length!==1)return false;
 const [family,state,association]=item.directory_candidates[0],providerType=certificationScopes[record.source]?.[1];
 return family===record.source&&state===record.state&&association==="same_state"&&item.record[1]===record.state
  &&String(Number(item.record[2]))===providerType&&rows.every(x=>x[6]==="registry_and_directory_candidate"&&x[7]
   &&x[7][0]===certificationScopes[record.source]?.[0]&&x[7][1]===item.record[0]&&x[7][2]===record.ccn&&x[7][3]===record.state)
}
async function loadSavedNoticeReview(chosen,signal){
 need(chosen.length>=2&&chosen.length<=4&&new Set(chosen.map(key)).size===chosen.length,"Invalid saved notice review scope");
 signal.throwIfAborted();
 const supported=chosen.some(r=>Object.hasOwn(certificationScopes,r.source));
 let pack;
 if(supported){try{pack=await publicNoticeIndex(signal)}catch{signal.throwIfAborted()}}
 const dirs=new Map();
 const providers=await Promise.all(chosen.map(async saved=>{
  const miss=(state,record=null)=>({saved,record,state,rows:[]});
  if(!Object.hasOwn(certificationScopes,saved.source))return miss("not_applicable");
  let record;
  try{
   if(!dirs.has(saved.source))dirs.set(saved.source,directory(saved.source,signal));
   const records=await dirs.get(saved.source);signal.throwIfAborted();
   record=records.find(r=>key(r)===key(saved)&&r.release===sourcePins[saved.source][1]);
  }catch{signal.throwIfAborted();return miss("directory_unavailable")}
  if(!record)return miss("directory_no_match");
  if(!pack)return miss("source_unavailable",record);
  const rows=pack.rows.filter(x=>x[6]==="registry_and_directory_candidate"&&x[8]?.[0]===record.source&&x[8][1]===record.state&&x[8][2]===record.ccn);
  if(!rows.length)return miss("no_match",record);
  try{
   const {item}=await loadCertification(certificationScopes[record.source][0],record.ccn,signal);signal.throwIfAborted();
   if(!verifiedSavedNoticeRows(record,rows,item))return miss("registry_unverified",record);
   return {saved,record,state:"qualified",rows:rows.sort((a,b)=>b[1].localeCompare(a[1])||a[0]-b[0])}
  }catch{signal.throwIfAborted();return miss("registry_unverified",record)}
 }));
 return {manifest:pack?.m??null,providers}
}
async function savedNoticeReviewPage(p,chosen,signal,epoch){
 const back=Object.fromEntries(Object.entries(p).filter(([k])=>k!=="notice_review"));
 app.append(pagehead("Portfolio / legal notices","Review historical CMS legal notices","See exact retained notice rows for two to four saved records. A termination notice is not an effective termination, and a rescission is a separate source observation."));
 const wait=node("p","loading","Checking the retained notice edition and exact provider associations…");app.append(wait);
 const {manifest,providers}=await loadSavedNoticeReview(chosen,signal);
 if(epoch!==serial||signal.aborted)return;
 const reviewOrigin=savedNoticeRouteOrigin(p),edition=manifest?.source?.source_sha256;
 const rowPath=x=>noticeEditionPath(x,edition);
 const fields=["directory_source","directory_ccn","reported_state","source_id","source_sha256","evidence_status","matched_notice_rows","source_row","reported_notice_date","reported_provider_type","reported_action","registry_source_row","evidence_path"];
 const version=manifest?["FS-181",manifest.source.source_sha256]:["",""];
 const rows=providers.flatMap(x=>{
  const meta=[x.saved.source,x.saved.ccn,x.saved.state,...version,x.state,x.state==="qualified"?x.rows.length:x.state==="no_match"?0:""];
  return x.rows.length?x.rows.map(n=>[...meta,n[0],n[1],n[2],n[4],n[7][1],rowPath(n)]):[[...meta,"","","","","",""]]
 });
 const summaries=providers.map(x=>{
  const identity=x.record?providerLink(x.record):node("span",null,x.saved.name);
  const card=panel(sourceLabel(x.saved.source)+" · "+x.saved.state+" · "+x.saved.ccn,identity,
    node("p","notice",savedNoticeStatus[x.state]+(x.rows.length?" · "+n(x.rows.length)+" retained rows":"")));
  card.classList.add("saved-notice-card");card.dataset.state=x.state;
  if(x.rows.length){
   const list=node("ul");
   for(const row of x.rows){const li=node("li");li.append(link(row[1]+" · "+row[4]+" · source row "+row[0],noticeEditionPath(row,edition,reviewOrigin)));list.append(li)}
   card.append(list)
  }
  return card
 });
 const exact=panel("Retained historical notice edition",publicNoticeLimit(),
  manifest?facts([["Retained notice dates",manifest.summary.notice_date_min+" to "+manifest.summary.notice_date_max],["Edition source rows",n(manifest.summary.source_observations)]]):null,
  ...summaries,add(controls(),button("Export historical notice review",()=>csv("facilitysignal-historical-notice-review.csv",[fields,...rows]),"secondary"),link("Back to saved-record comparison",route("compare",back),"button secondary")));
 exact.id="saved-notice-review";exact.dataset.ready="true";wait.replaceWith(exact)
}


// This provider-only brief keeps the three native evidence grains separate and does not use saved browser state.
const homeCareBriefKinds=Object.freeze(["Reported survey group","Historical legal notice","Historical registry observation"]);
const homeCareBriefFields=Object.freeze(["directory_source","directory_state","directory_ccn","evidence_kind","evidence_status","source_id","source_sha256","source_period_or_capture","reported_event_date","source_reference","reported_detail","evidence_path"]);
function homeCareSurveyGroups(record,manifest,rows){
 const spec=savedSurveyKinds[record.source],by=new Map();let matched=0;
 for(const row of rows){
  if(!spec.match(row,record))continue;
  matched++;const ref=spec.ref(row);
  if(!ref||ref.state!==record.state||ref.ccn!==record.ccn||ref.edition!==spec.edition)continue;
  const k=JSON.stringify([ref.state,ref.ccn,ref.event,ref.date,ref.reporter,ref.edition]);
  if(!by.has(k))by.set(k,{ref,rows:[]});
  by.get(k).rows.push(row)
 }
 const groups=[...by.values()].sort((a,b)=>b.ref.date.localeCompare(a.ref.date)||a.ref.event.localeCompare(b.ref.event)||a.ref.reporter.localeCompare(b.ref.reporter));
 return {state:groups.length?"qualified":matched?"no_exact_group":"no_record",manifest,groups}
}
async function homeCareEvidenceInputs(record,signal){
 const spec=savedSurveyKinds[record.source];
 const [survey,notice,registry]=await Promise.all([
  (async()=>{try{
   const m=await spec.manifest(signal);
   if(!Object.hasOwn(m.shards,record.state))return {state:"jurisdiction_absent",manifest:m};
   return homeCareSurveyGroups(record,m,await spec.load(m,record.state,signal))
  }catch{signal.throwIfAborted();return {state:"source_unavailable"}}})(),
  (async()=>{try{const {m,rows}=await publicNoticeIndex(signal);return {state:"loaded",manifest:m,
   rows:rows.filter(x=>x[6]==="registry_and_directory_candidate"&&x[8]?.[0]===record.source&&x[8][1]===record.state&&x[8][2]===record.ccn)}
  }catch{signal.throwIfAborted();return {state:"source_unavailable"}}})(),
  (async()=>{try{const {item,source}=await loadCertification("iqies",record.ccn,signal);
   return {state:item&&verifiedSurveyRegistryItem(surveyRegistryScopes[spec.view],record,item.record[0],item)?"qualified":"unverified",item,source}
  }catch{signal.throwIfAborted();return {state:"source_unavailable"}}})()
 ]);
 signal.throwIfAborted();
 if(notice.state==="loaded"){
  notice.state=!notice.rows.length?"no_match":registry.state==="qualified"&&verifiedSavedNoticeRows(record,notice.rows,registry.item)?"qualified":"registry_unverified";
  if(notice.state!=="qualified")notice.rows=[];
  else notice.rows.sort((a,b)=>b[1].localeCompare(a[1])||a[0]-b[0])
 }
 return {survey,notice,registry}
}
function homeCareEvidenceRows(record,{survey,notice,registry}){
 const spec=savedSurveyKinds[record.source],scope=surveyRegistryScopes[spec.view];
 const [surveyKind,noticeKind,registryKind]=homeCareBriefKinds;
 const base=[record.source,record.state,record.ccn],out=[];
 const row=(kind,state,source,sha,period,date,ref,detail,path)=>[...base,kind,state,source,sha,period,date,ref,detail,path];
 if(survey.state==="qualified"){
  for(const {ref,rows} of survey.groups){
   const ordinal=exactSurveyRegistryOrdinal(scope,survey.manifest.source,rows);
   const match=registry.state==="qualified"&&ordinal!==null&&verifiedSurveyRegistryItem(scope,ref,ordinal,registry.item);
   out.push(row(surveyKind,"exact_historical_group",spec.source,ref.edition,survey.manifest.source.report_period,ref.date,ref.event,
    ref.reporter+" · "+n(rows.length)+" retained observations"+(match?" · same separately retained iQIES row "+ordinal:""),route(spec.view,ref)))
  }
 }else out.push(row(surveyKind,survey.state,spec.source,spec.edition,survey.manifest?.source?.report_period??"","","",
  savedSurveyStatus[survey.state],route(spec.view,{state:record.state})));
 if(notice.state==="qualified"){
  const s=notice.manifest.source;
  for(const x of notice.rows)out.push(row(noticeKind,"exact_historical_row","FS-181",s.source_sha256,s.source_capture.slice(0,10),x[1],String(x[0]),x[4],noticeEditionPath(x,s.source_sha256)))
 }else out.push(row(noticeKind,notice.state,"FS-181",notice.manifest?.source?.source_sha256??"",notice.manifest?.source?.source_capture?.slice(0,10)??"","","",
  savedNoticeStatus[notice.state],route("public-notices")));
 if(registry.state==="qualified"){
  const rr=registry.item.record;
  const href=route("certification-registry",{registry:"iqies",key:record.ccn,edition:registry.source.source_sha256,ordinal:rr[0],provider:record.source,state:record.state});
  out.push(row(registryKind,"exact_historical_registry_observation","CMS iQIES POS",registry.source.source_sha256,registry.source.period,"",String(rr[0]),
   "Reported registry status code: "+(rr[6]??"unavailable"),href))
 }else out.push(row(registryKind,registry.state,"CMS iQIES POS",registry.source?.source_sha256??"",registry.source?.period??"","","",
  registry.state==="source_unavailable"?"Historical registry unavailable":"No qualified single same-state registry match",route("certification-registry",{registry:"iqies"})));
 return out
}
async function homeCareBrief(p,signal,epoch){
 const q=new URLSearchParams(location.hash.slice(1).split("?").slice(1).join("?"));
 const returnCount=q.getAll("return").length;
 need(returnCount<=1&&q.size===3+returnCount&&["source","state","ccn"].every(k=>q.getAll(k).length===1),"Ambiguous exact home care provider key");
 need(["home-health","hospice"].includes(p.source)&&baseline.manifest.jurisdictions.includes(p.state)&&/^[A-Z0-9]{6}$/.test(p.ccn||""),
  "Invalid exact home care provider key");
 const record=(await directory(p.source,signal)).find(r=>r.ccn===p.ccn&&r.state===p.state&&r.release===sourcePins[p.source][1]);
 if(epoch!==serial||signal.aborted)return;
 need(record,"Record not found in pinned provider edition");
 const reportBack=publicEvidenceBriefReturn(record,p.return);
 app.append(pagehead("Facility / regulatory brief",record.name,sourceLabel(p.source)+" · "+p.state+" · "+p.ccn),
  reportBack?link("Back to combined evidence report",reportBack,"button secondary"):
   link("Back to exact provider dossier",route("facility",{source:p.source,state:p.state,ccn:p.ccn}),"button secondary"));
 const loading=node("p","loading","Checking distinct survey, notice and registry evidence…");app.append(loading);
 const evidence=await homeCareEvidenceInputs(record,signal);
 if(epoch!==serial||signal.aborted)return;
 const rows=homeCareEvidenceRows(record,evidence);
 const result=panel("Historical regulatory evidence",node("p","small","These sources are independent historical observations. A shared provider or date does not link a survey to a notice or establish its cause, current certification, compliance, or a property identity."),
  add(controls(),button("Download source-linked regulatory brief",()=>csv("facilitysignal-home-care-regulatory-brief-"+p.state+"-"+p.ccn+".csv",[homeCareBriefFields,...rows]),"secondary")));
 result.id="home-care-regulatory-brief";
 for(const kind of homeCareBriefKinds){
  const data=rows.filter(r=>r[3]===kind);
  const records=node("ul","distribution");
  records.id="home-care-"+kind.toLowerCase().replaceAll(" ","-");
  for(const r of data){
   const label=!r[9]?"Research this source":kind===homeCareBriefKinds[0]?"Open reported survey "+r[9]:
    kind===homeCareBriefKinds[1]?"Open CMS notice row "+r[9]:"Open iQIES registry row "+r[9];
   const meta=[r[8]?"Reported "+r[8]:"",r[7]?"Edition / capture "+r[7]:""].filter(Boolean).join(" · ");
   records.append(add(node("li"),node("p",null,r[10]),meta?node("p","small",meta):null,
    add(controls(),link(label,r[11],"button secondary"))))
  }
  result.append(panel(kind,records))
 }
 result.dataset.ready="true";loading.replaceWith(result)
}

async function compare(p,signal,epoch){if(Object.hasOwn(p,"providers")){
 const query=new URLSearchParams(location.hash.slice(1).split("?").slice(1).join("?"));
 const selected=sharedFacilityEvidenceSelection(query),publicAddress=new URL(location.href);
 if(publicAddress.searchParams.has("snf-financial-candidate")){
  publicAddress.searchParams.delete("snf-financial-candidate");
  history.replaceState(history.state,"",publicAddress);
 }
 const details=await sharedFacilityEvidenceDetails(selected,signal);
 if(epoch!==serial||signal.aborted)return;
 await portfolioNursingBrief(p,details,signal,epoch,true,true);return
 }const selected=String(p.records||"").split("|"),list=saved();need(selected.length>=2&&selected.length<=4&&new Set(selected).size===selected.length&&selected.every(k=>list.some(r=>key(r)===k)),"Select two to four exact saved records");const chosen=selected.map(k=>list.find(r=>key(r)===k));if(p.notice_review!==undefined){const q=new URLSearchParams(location.hash.split("?").slice(1).join("?"));need(p.notice_review==="1"&&q.getAll("notice_review").length===1&&q.getAll("records").length===1&&p.survey_review===undefined&&p.briefs===undefined,"Invalid saved notice review");await savedNoticeReviewPage(p,chosen,signal,epoch);return}if(p.survey_review==="1"){await savedSurveyComparisonPage(p,chosen,signal,epoch);return}const details=await resolvePortfolioEvidence(chosen,signal);if(epoch!==serial)return;if(p.briefs==="1"||p.briefs==="providers"){await portfolioNursingBrief(p,details,signal,epoch,p.briefs==="providers");return}const rows=details.map(x=>x.record);const matrix=[["Provider",...chosen.map(r=>r.name)],["Source category",...chosen.map(r=>sourceLabel(r.source))],["CCN",...chosen.map(r=>r.ccn)],["Published record resolution",...details.map(x=>x.resolution)],["Reported jurisdiction",...chosen.map(r=>r.state)],["Reported capacity",...rows.map(r=>r?sourcePins[r.source][5]?display(cap(r))+" "+sourcePins[r.source][5]:"Not applicable":"Unavailable")],["Edition",...rows.map(r=>r?r.release:"Unavailable")],["Historical health citation rows",...details.map(x=>citationDisplay(x.health))],["Health source edition",...details.map(x=>x.health.release||"Not applicable")],["Historical fire citation rows",...details.map(x=>citationDisplay(x.fire))],["Fire source edition",...details.map(x=>x.fire.release||"Not applicable")],["Cycle 1 fire deficiencies",...details.map(x=>x.cycle.value===null?x.cycle.status:cycleDisplay(x.cycle.value))],["Survey processing date",...details.map(x=>x.cycle.processing||"Not applicable")]];app.append(pagehead("Portfolio / compare","Compare exact source records","Different provider categories may use different units; no combined risk score or cross-category capacity sum."),panel("Comparison",table(["Evidence",...chosen.map(r=>r.ccn)],matrix),add(controls(),button("Export comparison",()=>csv("facilitysignal-comparison.csv",[["Evidence",...chosen.map(r=>r.ccn)],...matrix])),link("Back to portfolio",route("portfolio",portfolioOrigin(p)),"button secondary"),chosen.some(r=>Object.hasOwn(savedSurveyKinds,r.source))?link("Compare historical survey evidence",route("compare",{...p,survey_review:1}),"button secondary"):null,chosen.some(r=>Object.hasOwn(certificationScopes,r.source))?link("Review historical CMS notices",route("compare",{...p,notice_review:1}),"button secondary"):null,chosen.every(r=>r.source==="nursing")?link("Open combined nursing evidence report",route("compare",{...p,briefs:1}),"button secondary"):chosen.every(r=>facilityEvidenceKinds.includes(r.source))?link("Open combined facility evidence report",route("compare",{...p,briefs:"providers"}),"button secondary"):null,typeof p.directory_return==="string"&&p.directory_return.length<=2048&&/^#directory(?:\?[^#]*)?$/.test(p.directory_return)?link("Back to directory results",p.directory_return,"button secondary"):null,regulatoryComparisonReturn(p.regulatory_return)?link("Back to nursing regulatory results",regulatoryComparisonReturn(p.regulatory_return),"button secondary"):null)));await appendHistoricalComparison(p,details,signal,epoch);if(epoch===serial&&!signal.aborted)await appendSavedComparisonDateCoverage(details,p,signal,epoch)}

// Source register is an immutable metadata projection, never a private row fetch.
const registerPin="80013fecb65173073613ee6480d42dc07b685e3df1a25e7f395ce14eef0d685e";
const readable=s=>String(s).replaceAll("_"," ");
async function sourceRegister(p,signal,epoch){
 const d=await exact("product-source-register-20261201.json",registerPin,signal);if(epoch!==serial)return;
 need(d.format_version===1&&d.as_of==="2026-12-02"&&d.sources.length===181&&new Set(d.sources.map(x=>x.id)).size===181&&d.counts.original===176&&d.counts.supplemental===5,"Source-register metadata scope mismatch");
 need(d.sources.filter(x=>x.storage!=="no_pinned_source_projection").length===d.counts.pinned_projection&&d.sources.filter(x=>x.storage==="no_pinned_source_projection").length===d.counts.no_pinned_projection&&d.sources.filter(x=>x.blocked).length===d.counts.blocked_historical,"Source-register counts mismatch");
 const fields=["ID","Source","Publisher","Jurisdiction","Category","Priority","Register scope","Qualification","Archive evidence","Reuse review","Historical access/key block","Historical discovery note","Current pinned evidence limit"];
 const values=x=>[x.id,x.name,x.publisher,x.jurisdiction,x.category,x.priority,x.scope,x.qualification,x.storage,x.reuse,x.blocked?"yes":"no",x.discovery_note,x.current_evidence_limit];
 const matchesStatus=(x,s)=>!s||(s==="blocked"&&x.blocked)||(s==="no_projection"&&x.storage==="no_pinned_source_projection")||(s==="pinned"&&x.storage!=="no_pinned_source_projection");
 const backParams={q:p.q||"",status:p.status||"",priority:p.priority||"",jurisdiction:p.jurisdiction||"",scope:p.scope||"",page:p.page||""};
 if(p.id){
  const x=d.sources.find(s=>s.id===p.id);need(x,"Source ID absent from pinned register");
  app.append(pagehead("Evidence / source register",x.id+" · "+x.name,"Publisher metadata and exact pinned qualification. This is not a facility record or publication grant."),
   ...(snfPublic()&&["FS-094","FS-095"].includes(x.id)?[panel("Available in property research",node("p","small","The metadata below describes the "+d.as_of+" archive checkpoint. A later public edition is available for review."),link("Review "+waterFamilies[x.id],waterRoute({family:x.id})))]:[]),
   panel("Source metadata",facts([["Publisher",x.publisher],["Jurisdiction",x.jurisdiction],["Category",readable(x.category)],["Priority",x.priority],["Register scope",x.scope],["Discovery",readable(x.discovery)],["Qualification",readable(x.qualification)],["Private storage evidence",readable(x.storage)],["Reuse review",readable(x.reuse)],["Historical access or key block",x.blocked?"Recorded":"Not recorded"]])),
   panel("Pinned receipt evidence",x.evidence.length?table(["Source key","Grain","Retained observations","Screened observations","Verification run"],x.evidence.map(e=>[e.key,readable(e.kind),n(e.observations),e.screened_observations===null?"Not applicable":n(e.screened_observations),String(e.receipt_run)])):node("p","notice","No pinned source projection in this checkpoint. This is not proof that a dataset does not exist."),node("p","small","Receipt references may overlap across source families. Counts are not unique facilities or properties.")),
   panel("Qualification limits",node("h3",null,"Current pinned evidence limit"),node("p","muted",x.current_evidence_limit||"Further source-specific qualification required."),node("h3",null,"Original discovery note (historical)"),node("p","small",x.discovery_note||"No discovery note recorded."),node("p","small","Private archive evidence does not grant public row redistribution."),add(controls(),link("Back to source register",route("sources",backParams),"button secondary"),button("Export source metadata",()=>csv("facilitysignal-source-metadata.csv",[fields,values(x)])))));
  return;
 }
 const jurisdictions=[...new Set(d.sources.map(x=>x.jurisdiction))].sort();
 need(!p.priority||["P0","P1","P2"].includes(p.priority),"Invalid source priority");
 need(!p.status||["blocked","no_projection","pinned"].includes(p.status),"Invalid source status");
 need(!p.scope||["original","supplemental"].includes(p.scope),"Invalid source register scope");
 need(!p.jurisdiction||jurisdictions.includes(p.jurisdiction),"Invalid source jurisdiction");
 const q=(p.q||"").toLowerCase().trim();const matches=d.sources.filter(x=>(!q||[x.id,x.name,x.publisher,x.category,x.jurisdiction].some(v=>String(v).toLowerCase().includes(q)))&&(!p.priority||x.priority===p.priority)&&matchesStatus(x,p.status)&&(!p.scope||x.scope===p.scope)&&(!p.jurisdiction||x.jurisdiction===p.jurisdiction));
 const form=add(node("form","filterbar"),field("Source name, ID or publisher","q",p.q||""),field("Archive/access evidence","status",p.status||"",[["","All evidence states"],["pinned","Pinned projection"],["no_projection","No pinned projection"],["blocked","Historical access/key block"]]),field("Priority","priority",p.priority||"",[["","All priorities"],["P0","P0"],["P1","P1"],["P2","P2"]]),field("Jurisdiction","jurisdiction",p.jurisdiction||"",[["","All jurisdictions"],...jurisdictions.map(x=>[x,x])]),field("Register scope","scope",p.scope||"",[["","All sources"],["original","Original register"],["supplemental","Supplemental discovery"]]),node("button",null,"Filter sources"));form.addEventListener("submit",e=>{e.preventDefault();set("sources",Object.fromEntries(new FormData(form)))});
 const limit=25,page=Math.max(1,Math.min(Math.ceil(matches.length/limit)||1,/^\d{1,5}$/.test(p.page||"")?Number(p.page):1)),subset=matches.slice((page-1)*limit,page*limit),pager=add(node("div","pager"),node("span","page-count","Page "+page+" of "+Math.max(1,Math.ceil(matches.length/limit))));if(page>1)pager.append(link("Previous",route("sources",{...backParams,page:page-1}),"button secondary"));if(page*limit<matches.length)pager.append(link("Next",route("sources",{...backParams,page:page+1}),"button secondary"));
 app.append(pagehead("Evidence / source traceability","Source register","Search original and supplemental source families without leaving FacilitySignal. Metadata checkpoint "+d.as_of+"; not a live publisher-access check."),panel("Coverage checkpoint",facts([["Original entries",n(d.counts.original)],["Supplemental entries",n(d.counts.supplemental)],["Entries with a pinned projection",n(d.counts.pinned_projection)],["Entries without a pinned projection",n(d.counts.no_pinned_projection)],["Pinned publisher releases",n(d.archive_checkpoint.publisher_releases)],["Pinned retained observations",n(d.archive_checkpoint.observations)],["Pinned payload files",n(d.archive_checkpoint.payloads)]]),node("p","small",d.archive_checkpoint.scope)),
 panel("Scheduled refresh hold",node("p","muted","Care Compare "+d.scheduled_access_hold.source+" · HTTP "+d.scheduled_access_hold.http_status+" · "+readable(d.scheduled_access_hold.state)),node("p","small","Recorded "+d.scheduled_access_hold.checked_at+" · run "+d.scheduled_access_hold.run+". "+d.scheduled_access_hold.release_gate)),
 panel(n(matches.length)+" matching source entries",form,add(controls(),button("Export matching source metadata",()=>csv("facilitysignal-source-register.csv",[fields,...matches.map(values)]),"secondary")),subset.length?table(["Source","Publisher","Jurisdiction","Priority","Qualification","Archive evidence","Reuse review"],subset.map(x=>[link(x.id+" · "+x.name,route("sources",{...backParams,page,id:x.id})),x.publisher,x.jurisdiction,x.priority,readable(x.qualification),readable(x.storage),readable(x.reuse)])):node("p","notice","No matching source entries."),pager));
}

/* Shared national research coverage, including all qualified clinical candidate grains. */
async function researchCoverage(signal){
 const manifests={
  nursing:["cms-nursing-regulatory/",nursingRegulatoryPin],
  hospital:["cms-qcor-hospital/",hospitalQcorPin],
  additional:["cms-qcor-extension/",extensionQcorPin],
  certification:["cms-certification/",certificationPin],
  emtala:["cms-qcor-emtala/",emtalaPin],
  hpt:["cms-hpt-enforcement/",hptPin],
  cmp:["cms-cmp-notice-index/",cmpPin],
  notices:["cms-public-certification-notices/",publicNoticePin],
  opo:["cms-qcor-opo/",opoPin],
  cliaSurvey:[cliaSurveyRoot,cliaSurveyPin],
  hospiceSurvey:[hospiceSurveyRoot,hospiceSurveyPin],
  hhaSurvey:[hhaSurveyRoot,hhaSurveyPin],
  cah:["cms-qcor-cah/",cahPin],
  general:[hospitalGeneralRoot,hospitalGeneralPin.manifest],
  hcahps:[hcahpsRoot,hcahpsPin],
  clinical:[clinicalRoot,clinicalPin],
  oas:[oasRoot,oasPin],
  payment:[paymentRoot,paymentPin],
  pch:[additionalQualityRoots.pch,additionalQualityPins.pch],
  supplemental:[additionalQualityRoots.supplemental,additionalQualityPins.supplemental],
  catalog:[catalogRoot,catalogPin],
  ascFactual:[catalogASCRoot,catalogASCPin],
  finalStructured:finalCatalogPacks.structured.slice(0,2),
  finalVha:finalCatalogPacks.vha.slice(0,2),
  finalUpdates:finalCatalogPacks.updates.slice(0,2),
  chains:["nursing-chain-evidence.json",pins["nursing-chain-evidence.json"]],
  register:["product-source-register-20261201.json",registerPin]
 };
 const verified=Object.fromEntries(await Promise.all(Object.entries(manifests).map(async([k,[path,hash]])=>{
  try{return [k,await exact(path.endsWith("/")?path+"manifest.json":path,hash,signal)]}catch(e){return [k,null]}
 })));
 const value=(k,read)=>{try{const v=read(verified[k]);return Number.isSafeInteger(v)&&v>=0?v:null}catch(e){return null}};
 const sum=xs=>xs.reduce((a,b)=>a+b,0);
 const summary=(k,f)=>value(k,m=>m.summary[f]);
 const nursing=k=>value("nursing",m=>m.sources[k].source_rows);
 const registry=k=>value("certification",m=>m.sources[k].source_rows);
 const item=(name,count,unit,view,p={})=>[name,count,unit,route(view,p)];
 const clinicalItem=k=>item(clinicalLabel(k),value("clinical",m=>m.summary[k].rows),clinicalIsHospital(k)?"Hospital-level measure observations":k.endsWith("-state")?"State benchmark observations":"National benchmark observations","hospital-clinical",{kind:k});
 const clinicalRowsFor=families=>families.flatMap(f=>["hospital","state","national"].map(grain=>clinicalItem(f+"-"+grain)));
 const groups=[
  ["Hospital quality & patient experience","CMS quality and survey measures are distinct; aggregate responses are not patient reviews.",[
   item("Research hospital quality ratings",summary("general","source_rows"),"Hospital source rows, including unavailable ratings","hospital-quality"),
   item("Hospital patient experience",value("hcahps",m=>m.summary.hospital.rows),"Aggregate measure/response observations","hospital-patient-experience"),
   item("State patient-experience benchmarks",value("hcahps",m=>m.summary.state.rows),"State measure/response observations","hospital-patient-experience",{kind:"state"}),
   item("National patient-experience benchmarks",value("hcahps",m=>m.summary.national.rows),"National measure/response observations","hospital-patient-experience",{kind:"national"}),
   item("CMS measure dates",value("hcahps",m=>m.summary.dates.rows),"Measure reporting-period definitions","hospital-patient-experience",{kind:"dates"}),
   item("CMS footnote definitions",value("hcahps",m=>m.summary.footnote.rows),"Publisher footnote definitions","hospital-patient-experience",{kind:"footnote"})
  ]],
  ["Outpatient surgery patient experience","Separate hospital outpatient and ASC aggregate survey populations; state/national benchmarks are not facility observations.",["oas-hopd-hospital","oas-hopd-state","oas-hopd-national","oas-asc-facility","oas-asc-state","oas-asc-national"].map(k=>item(oasLabels[k],value("oas",m=>m.summary[k].rows),oasProvider(k)?"Aggregate measure/response observations":"Benchmark observations","hospital-outpatient-experience",{kind:k}))],
  ["Hospital payment & performance","Published spending and quality-payment observations, not civil monetary penalties or revenue.",Object.keys(paymentLabels).map(k=>item(paymentLabels[k],value("payment",m=>m.summary[k].rows),paymentProvider(k)?"Reported hospital program rows":k==="payment-mspb-precision"?"CCN-only source rows; unlinked":"Aggregate reference rows","hospital-payment",{kind:k}))],
  ["PPS-exempt cancer hospital quality","Separate PCHQR measure and benchmark populations; survey counts are not individual reviews.",additionalQualityChoices("pch").map(k=>item(additionalQualityLabels[k],value("pch",m=>m.summary[k].rows),additionalQualityHospital(k)?"Hospital measure observations":"Benchmark observations","hospital-additional-quality",{kind:k}))],
  ["Maternal health, outcomes, interoperability & rural emergency hospitals","Publisher-specific measure grains; no inferred equipment, risk or current compliance.",additionalQualityChoices("supplemental").map(k=>item(additionalQualityLabels[k],value("supplemental",m=>m.summary[k].rows),additionalQualityHospital(k)?"Hospital measure observations":"Benchmark observations","hospital-additional-quality",{kind:k}))],
  ["Psychiatric facility and ASC quality","Separate program-specific provider and benchmark populations; not current compliance.",Object.keys(catalogLabels).map(k=>item(catalogLabels[k],value(catalogASC(k)?"ascFactual":"catalog",m=>m.summary[k].rows),catalogASC(k)?"ASC facility-year source observations; unlinked":catalogProvider(k)?"Psychiatric facility program observations":"Aggregate benchmark observations","hospital-catalog-quality",{kind:k}))],
  ["Additional CMS hospital catalog sources","Separate provider, benchmark, reported-location and publisher metadata populations; no inferred association.",Object.keys(finalCatalogSpecs).map(k=>{const s=finalCatalogSpecs[k],family=s.family==="structured"?"finalStructured":s.family==="vha"?"finalVha":"finalUpdates";return item(s.label,value(family,m=>m.summary[k].rows),s.association==="hospital"?"Hospital source observations; exact candidates only":s.association==="vha"?"VHA source observations; unlinked":s.association==="ccn-only"?"CCN-only source rows; unlinked":s.association==="reported-geocode"?"Reported location rows; unlinked":s.association==="update"?"Publisher update records; guarded metadata":"Separate benchmark observations","hospital-final-catalog",{kind:k})})],
  ["Hospital clinical outcomes","Published measure observations and benchmarks, not numbers of patients or unique adverse events.",clinicalRowsFor(["complications","unplanned"])],
  ["Hospital safety, care & imaging","Measure-specific units and reporting periods; no cross-measure comparisons or inferred risk scores.",clinicalRowsFor(["infections","timely","imaging"])],
  ["Nursing inspections & enforcement","Historical CMS records; survey dates, citations, summaries and penalties have different meanings.",[
   item("Health deficiency citations",nursing("health_citations"),"Historical source rows","directory",{source:"nursing",health:1}),
   item("Fire safety citations",nursing("fire_citations"),"Historical source rows","directory",{source:"nursing",fire:1}),
   item("Survey dates",nursing("survey_dates"),"Historical date observations; see provider dossiers","directory",{source:"nursing"}),
   item("Survey summaries",nursing("survey_summary"),"Historical summary observations; see provider dossiers","directory",{source:"nursing"}),
   item("Penalty records",nursing("penalties"),"Historical source rows; not outstanding liabilities","directory",{source:"nursing"}),
   item("Browse regulatory evidence",cyclePin.rows,"Cycle-one nursing survey summary source records","regulatory")
  ]],
  ["Hospital & other regulatory history","Source observations may overlap. Memo rows are not deficiency citations; none establish current noncompliance.",[
   item("Hospital QCOR surveys and tags",summary("hospital","rows"),"Historical survey/tag/memo observations","hospital-regulatory"),
   item("Additional QCOR source families",value("additional",m=>sum(Object.values(m.summaries).map(x=>x.rows))),"Ten source families, includes the prior reduced CAH edition","additional-regulatory"),
   item("Critical access hospital surveys",summary("cah","stored_rows"),"Enriched observations overlap the reduced CAH edition","cah-regulatory"),
   item("EMTALA survey observations",summary("emtala","source_rows"),"Historical observations may overlap hospital QCOR","emtala-regulatory"),
   item("OPO surveys",summary("opo","source_observations"),"Historical survey observations","opo-regulatory"),
   item("CLIA laboratory surveys",summary("cliaSurvey","source_observations"),"Historical laboratory survey observations","clia-regulatory"),
   item("Hospice surveys",summary("hospiceSurvey","source_observations"),"Historical factual source observations; held rows excluded","hospice-regulatory"),
   item("Home health surveys",summary("hhaSurvey","source_observations"),"Historical factual observations; may overlap earlier QCOR","hha-regulatory"),
   item("Hospital price transparency actions",summary("hpt","source_observations"),"Historical action observations, not distinct penalties","hpt-enforcement"),
   item("Civil monetary penalty notice index",summary("cmp","notice_index_rows"),"Notice index entries, not distinct penalties","cmp-notice")
  ]],
  ["Certification & registration","Registry source rows are not verified physical sites; notices do not establish current status.",[
   item("QIES registry",registry("qies"),"Historical registry rows","certification-registry",{registry:"qies"}),
   item("iQIES registry",registry("iqies"),"Historical registry rows","certification-registry",{registry:"iqies"}),
   item("CLIA laboratory registry",registry("clia"),"Historical registry rows","certification-registry",{registry:"clia"}),
   item("Public certification notices",summary("notices","source_observations"),"Historical notice observations","public-notices")
  ]],
  ["Services, capacity & financial context","Reported service coverage and historical report periods are not current physical capacity.",[
   item("Browse home health data",communityZipPins["home-health"].matched,"Provider records with historical ZIP coverage","community-services",{source:"home-health"}),
   item("Browse hospice data",communityZipPins.hospice.matched,"Matched provider records with historical ZIP coverage","community-services",{source:"hospice"}),
   item("Browse dialysis data",dialysisPin.qualified,"Corroborated source records","dialysis-services"),
   item("Browse hospital reports",historicalPins.hospital.rows,"FY2024 individual selected capacity reports","historical-reports",{source:"hospital"}),
   item("Browse nursing reports",historicalPins.nursing.rows,"FY2024 individual selected capacity reports","historical-reports",{source:"nursing"})
  ]],
  ["Organizations, environment & source research","Reported affiliations and geographic context are distinct from site identity, exposure or procurement intent.",[
   item("Browse organizations",value("chains",m=>m.groups.length),"Reported nursing chain groups","organizations"),
   item("Browse county ratings",countyPin.counties,"FEMA counties and equivalents","counties"),
   item("Research commercial markets",null,"Qualified provider characteristics and research cohorts","commercial"),
   item("Browse source register",value("register",m=>m.sources.length),"Pinned source metadata entries; not a count of public datasets","sources")
  ]]
 ];
 const coverage=add(node("section","panel"),node("p","eyebrow","National source coverage"),node("h2",null,"Research datasets in FacilitySignal"),node("p","small","National published research scope, not filtered by the atlas selection. Counts are source-specific and must not be added as unique facilities, inspections, violations or reviews. Private archives and unpublished candidates are excluded. Select a dataset to open its native research workspace."));
 coverage.id="research-coverage";
 const metricCell=([name,count,unit,url],short=null)=>{
  const a=link(short||name,url);if(short)a.setAttribute("aria-label",name);
  return add(node("div"),add(node("dt"),a),add(node("dd"),count===null?(url==="#commercial"?null:node("strong",null,"Manifest unavailable")):node("strong",null,n(count)),node("small",null,unit)));
 };
 const tiles=groups.map(([title,scope,rows])=>{
  if(rows.every(r=>r[3].startsWith("#hospital-clinical?"))){
   const familyGrid=node("div","clinical-coverage-families");
   for(let i=0;i<rows.length;i+=3){
    const family=rows.slice(i,i+3),familyName=family[0][0].split(" — ")[0];
    familyGrid.append(add(node("section","clinical-coverage-family"),node("h3",null,familyName),add(node("dl","facts"),family.map((r,j)=>metricCell([r[0],r[1],j===0?"Measure observations":"Benchmark observations",r[3]],["Hospital","State","National"][j])))));
   }
   return panel(title,node("p","small",scope),familyGrid);
  }
  return panel(title,node("p","small",scope),add(node("dl","facts"),rows.map(r=>metricCell(r))));
 });
 coverage.append(add(node("div","dossier-grid"),tiles));
 return coverage
}

async function evidence(p,signal,epoch){app.append(pagehead("Evidence / source traceability","Understand the evidence","Published data and qualified aggregate research are separate from private archived material. No individual facility association is inferred from aggregate counts."));const doc=await exact("public-intelligence.json",pins["public-intelligence.json"],signal);if(epoch!==serial)return;need(doc.version===1&&doc.scope==="historical national aggregate qualification"&&Array.isArray(doc.sections),"Invalid public research scope");const coverage=await researchCoverage(signal);if(epoch!==serial||signal.aborted)return;const sec=doc.sections.find(s=>s.id===p.topic)||doc.sections[0];const select=field("Research domain","topic",sec.id,doc.sections.map(s=>[s.id,s.title]));select.querySelector("select").addEventListener("change",e=>set("evidence",{topic:e.target.value}));app.append(panel("Public source editions",table(["Provider category","Pinned edition","Records","Publisher"],keys.map(k=>[link(sourceLabel(k),route("directory",{source:k})),sourcePins[k][1],n(sourcePins[k][2]),provenance("CMS catalog",official(k))]))),coverage,panel("Qualified aggregate research",select,node("h3",null,sec.title),node("p","muted",sec.intro)));for(const g of sec.groups){app.append(panel(g.title,node("p","muted",g.note),table(g.columns,g.rows.map(row=>row.map(v=>v===null?"Not reported":typeof v==="number"?n(v):v))),provenance("Official source",g.source)))}
 if(sec.id==="compliance-research")await appendVhaCoverage(signal,epoch);
}
async function render(){if(serial===0)bindDossierSkipLink();const epoch=++serial;if(controller)controller.abort();controller=new AbortController();const signal=controller.signal,routeHash=location.hash,{view,p}=parse();app.replaceChildren(node("p","loading","Loading verified source editions…"));for(const a of document.querySelectorAll("#primary a")){const active=view.startsWith("historical-report")?"financials":view==="commercial"&&p.context==="nursing-systems"?"inspections":["regulatory","hospital-regulatory","hospital-finding","nursing-finding","emtala-regulatory","hpt-enforcement","cmp-notice","public-notices","opo-regulatory","clia-regulatory","hospice-regulatory","hha-regulatory","cah-regulatory","additional-regulatory","certification-registry"].includes(view)?"inspections":["landscape","capacity","commercial","community-services","dialysis-services","historical-reports","historical-report","counties"].includes(view)?"markets":["compare","portfolio-evidence"].includes(view)?"portfolio":view==="sources"?"evidence":(view==="facility"||view==="facility-brief"||view==="home-care-brief"||view.startsWith("hospital-"))?"directory":view;if(a.getAttribute("href")==="#"+active)a.setAttribute("aria-current","page");else a.removeAttribute("aria-current")}try{if(!baseline)baseline=await start(signal);if(epoch!==serial)return;app.replaceChildren();if(view==="advanced"){await legacyAdvancedBookmark(p,signal,epoch);return}else if(view==="home")clientHome();else if(view==="financials")financialCenter();else if(view==="inspections")inspectionCenter();else if(view==="markets")marketCenter();else if(view==="capacity")await capacityResearch(p,signal,epoch);else if(view==="landscape")await landscape(p,signal,epoch);else if(view==="directory")await discover(p,signal,epoch);else if(view==="community-services")await communityResearch(p,signal,epoch);else if(view==="dialysis-services")await dialysisResearch(p,signal,epoch);else if(view==="historical-reports")await historicalResearch(p,signal,epoch,routeHash);else if(view==="fiscal-evidence")await publicFiscalEvidence(signal,epoch,routeHash);else if(view==="historical-report"){if(location.hash!==routeHash)return;await historicalReport(p,signal,epoch,routeHash)}else if(view==="regulatory")await regulatoryResearch(p,signal,epoch);else if(view==="hospital-regulatory")await hospitalRegulatoryResearch(p,signal,epoch);else if(view==="hospital-finding")await hospitalFindingDetail(p,signal,epoch);else if(view==="nursing-finding"){if(location.hash!==routeHash)return;await nursingFindingDetail(p,signal,epoch,routeHash)}else if(view==="hospital-quality")await hospitalQualityResearch(p,signal,epoch);else if(view==="hospital-patient-experience")await hospitalHcahpsResearch(p,signal,epoch);else if(view==="hospital-clinical")await hospitalClinicalResearch(p,signal,epoch);else if(view==="hospital-outpatient-experience")await hospitalOasResearch(p,signal,epoch);else if(view==="hospital-payment")await hospitalPaymentResearch(p,signal,epoch);else if(view==="hospital-additional-quality")await hospitalAdditionalQualityResearch(p,signal,epoch);else if(view==="hospital-catalog-quality")await catalogResearch(p,signal,epoch);else if(view==="hospital-final-catalog")await finalCatalogResearch(p,signal,epoch);else if(view==="emtala-regulatory")await emtalaResearch(p,signal,epoch);else if(view==="hpt-enforcement")await hptResearch(p,signal,epoch);else if(view==="cmp-notice")await cmpResearch(p,signal,epoch);else if(view==="public-notices")await publicNoticeResearch(p,signal,epoch);else if(view==="opo-regulatory")await opoResearch(p,signal,epoch);else if(view==="clia-regulatory")await cliaSurveyResearch(p,signal,epoch);else if(view==="hospice-regulatory")await hospiceSurveyResearch(p,signal,epoch);else if(view==="hha-regulatory")await hhaSurveyResearch(p,signal,epoch);else if(view==="cah-regulatory")await cahResearch(p,signal,epoch);else if(view==="additional-regulatory")await additionalRegulatoryResearch(p,signal,epoch);else if(view==="certification-registry")await certificationResearch(p,signal,epoch);else if(view==="counties")await countyResearch(p,signal,epoch);else if(view==="commercial")await commercialResearch(p,signal,epoch);else if(view==="organizations")await organizations(p,signal,epoch);else if(view==="facility")await facility(p,signal,epoch);else if(view==="home-care-brief")await homeCareBrief(p,signal,epoch);else if(view==="facility-brief")await nursingFacilityBrief(p,signal,epoch);else if(view==="hospital-brief")await hospitalFacilityBrief(p,signal,epoch);else if(view==="portfolio")await portfolio(p,signal,epoch);else if(view==="portfolio-evidence")await portfolioEvidence(p,signal,epoch);else if(view==="compare")await compare(p,signal,epoch);else if(view==="evidence")await evidence(p,signal,epoch);else if(view==="sources")await sourceRegister(p,signal,epoch);else throw Error("Unknown workspace");if(epoch===serial)queryTools(view,routeHash);if(epoch===serial)app.dataset.ready=view}catch(e){if(epoch!==serial||signal.aborted)return;app.replaceChildren(pagehead("FacilitySignal / source validation","Research unavailable","The requested workspace could not be verified."),node("p","error",e.message),link("Return to landscape",route("landscape"),"button secondary"));app.dataset.ready="error"}}
// Bind once on the first render; keep the browser boot delimiter unchanged.
function bindDossierSkipLink(){
 document.querySelector?.('a.skip[href="#content"]')?.addEventListener("click",event=>{
  event.preventDefault();
  app.focus();
 });
}
document.querySelector?.("#global-search")?.addEventListener("submit",event=>{
 event.preventDefault();
 const q=String(new FormData(event.currentTarget).get("globalQuery")||"").trim();
 if(q)set("directory",{q})
});
window.addEventListener("hashchange",()=>{delete app.dataset.ready;render();window.scrollTo(0,0)});render();
