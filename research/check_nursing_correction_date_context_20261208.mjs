// Synthetic contract only: no real facility claims; run with node from any directory.
import fs from "node:fs";
const src=fs.readFileSync(new URL("../product/product.js",import.meta.url),"utf8");

const lines=src.split("\n");
const line=p=>{let l=lines.filter(x=>x.startsWith(p));if(l.length!==1)throw Error(p);return l[0]};
const helper=src.slice(src.indexOf("const nursingDateAxes=["),src.indexOf("function nursingDateContextPanel("));
const api=Function(["const need=(x,m)=>{if(!x)throw Error(m)};",line("function fiscalDate("),line("const exactObjectKeys="),line("const nursingRegulatoryPin="),line("const nursingRegulatorySources="),line("const nursingRegulatoryOrder="),helper,"return {nursingDateAxes,nursingCorrectionDateAxes,nursingDateContext,nursingDateReferences,nursingDateContextExportRows,nursingRegulatoryOrder,nursingRegulatorySources};"].join("\n"))();
const a=(v,m)=>{if(!v)throw Error(m)}, rows=Object.fromEntries(api.nursingRegulatoryOrder.map(k=>[k,[]]));
function row(f,date,word,tag){return api.nursingRegulatorySources[f][4].map(k=>({survey_date:"2026-10-01",reported_correction_date:date,reported_correction_wording:word,tag,correction_evidence:"unmapped",correction_date_evidence:date?"reported":"missing"})[k]??"")}
rows.health_citations=[row("health_citations","2026-09-30","original before","1"),row("health_citations","2026-11-02","original future","2"),row("health_citations","2026-11-02","original future","2"),row("health_citations","","missing","3"),row("health_citations","2026-02-30","invalid","4")];
rows.fire_citations=[row("fire_citations","2026-10-01","same day","5")];
const old=api.nursingDateContext(rows),c=api.nursingDateContext(rows,api.nursingCorrectionDateAxes),refs=(k,d)=>api.nursingDateReferences(c,k,d),key="health_citations:reported_correction_date";
a(old.axes.length===6&&old.order.join()==="2026-10-01","default survey axes changed");
a(c.axes.length===2&&c.order.join()==="2026-11-02,2026-10-01,2026-09-30","correction dates/order");
a(refs(key,"2026-11-02").map(x=>x.position).join()==="2,3","duplicate positions");
a(refs(key,"undated").map(x=>x.position).join()==="4,5","missing/invalid preservation");
a(refs(key,"2026-09-30")[0].row===rows.health_citations[0],"before survey");
a(refs("fire_citations:reported_correction_date","2026-10-01")[0].row===rows.fire_citations[0],"same day");
a(refs(key,"2026-10-01").length===0,"empty selection");
const out=api.nursingDateContextExportRows({ccn:"TEST",state:"DC"},{release:"2026-10-28"},api.nursingCorrectionDateAxes[0],"undated",refs(key,"undated"));
a(out.length===3&&out[1][7]==="reported_correction_date"&&out[1][9]===4&&JSON.stringify(out[2].slice(10))===JSON.stringify(rows.health_citations[4]),"CSV original fields and positions");
let rejected=false;try{refs("health_citations:survey_date","2026-10-01")}catch{rejected=true}a(rejected,"cross-mode axis rejected");
let empty=api.nursingDateContext(Object.fromEntries(api.nursingRegulatoryOrder.map(k=>[k,[]])),api.nursingCorrectionDateAxes);a(empty.order.length===0&&api.nursingDateReferences(empty,key,"undated").length===0,"empty provider");

console.log("PASS: ten correction-date helper assertions");
