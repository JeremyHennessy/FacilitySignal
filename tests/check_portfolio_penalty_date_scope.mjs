// Bounded no-network regression of the exact portfolio enforcement renderer.
import assert from "node:assert/strict";
import fs from "node:fs";
import vm from "node:vm";
const s=fs.readFileSync(new URL("../product/product.js",import.meta.url),"utf8");
const cut=(from,to)=>s.slice(s.indexOf(from),s.indexOf(to,s.indexOf(from)));
const proof=cut("function fiscalDate(","\nasync function historicalReports")
  +cut("function nursingEnforcementCounts(","\nasync function loadPortfolioEnforcement")
  +cut("function portfolioPenaltyWindow(","\nasync function portfolioEvidence");
const exports=[],links=[],queries=[];
class E{
 constructor(tag,text){this.tag=tag;this.text=text;this.children=[];this.dataset={};this.events={};}
 append(...children){for(const c of children){c.parent=this;this.children.push(c)}}
 replaceWith(c){this.parent.children.splice(this.parent.children.indexOf(this),1,c);c.parent=this.parent}
 remove(){if(this.parent){const x=this.parent.children.indexOf(this);if(x>=0)this.parent.children.splice(x,1);this.parent=null;}}
 insertBefore(x,b){x.remove();x.parent=this;this.children.splice(this.children.indexOf(b),0,x)}
 setAttribute(k,v){this[k]=v}
 addEventListener(k,f){this.events[k]=f}
 querySelector(tag){return this.children.find(x=>x.tag===tag)}
}
const mk=(tag,text)=>new E(tag,text);
const app=mk("main"),n=String,add=(e,...c)=>(e.append(...c),e);
const node=(tag,c,text)=>mk(tag,text);
const field=(label,name,val,opt)=>{const e=mk("label",label),i=mk(opt?"select":"input");i.name=name;i.value=val;e.append(i);return e;};
const button=(text,click)=>{const b=mk("button",text);b.events.click=click;return b};
const route=(v,p={})=>"#"+v+(Object.values(p).some(Boolean)?"?"+new URLSearchParams(Object.entries(p).filter(([,x])=>x)):"");
const link=(text,href)=>{links.push({text,href});return mk("a",text);};
const table=(header,rows)=>Object.assign(mk("table"),{header,rows});
const FormData=class {constructor(form){return form.children.flatMap(x=>x.children.filter(i=>i.name).map(i=>[i.name,i.value]))}};
const signal=new AbortController().signal;
const rows=[
 ["literal-a","2024-02-28","Fine",52],
 ["literal-b","2024-02-29","Fine",100],
 ["literal-c","2024-03-01","Payment Denial",null],
 ["literal-d","","Fine",900],
 ["literal-e","2025-02-29","Other",null],
 ["literal-f","2023-12-31","Fine",10],
];
const make=(state,ccn,rows,scope)=>({saved:{state,ccn,name:ccn},record:{state,ccn,name:ccn},rows,scope});
const entries=[make("NY","001234",rows,"Matched historical source rows"),make("AZ","000005",rows.slice(3,4),"Matched historical source rows"),make("IL","000006",[],"No matching historical rows"),make("ME","000007",null,"Source unavailable")];
const ctx=vm.createContext({app,n,add,node,field,button,link,route,table,FormData,serial:1,set:(...a)=>queries.push(a),controls:()=>mk("controls"),panel:(title,...c)=>add(mk("section",title),...c),csv:(name,rows)=>exports.push([name,rows]),nursingRegulatorySources:{penalties:["FS-TEST","sample",null,null,["ordinal","reported_penalty_date","reported_type","literal_amount"]]},nursingRegulatoryPin:"pinned",loadPortfolioEnforcement:async()=>{calls++;return entries;}});
vm.runInContext(proof+"\nthis.module={appendPortfolioEnforcement,portfolioPenaltyWindow,portfolioPenaltyScope};",ctx);
const {appendPortfolioEnforcement:render,portfolioPenaltyWindow:window,portfolioPenaltyScope:scope}=ctx.module;
let calls=0;
const eq=(actual,expected)=>assert.deepEqual(JSON.parse(JSON.stringify(actual)),expected);
for(const invalid of [ {enf_from:"2025-02-29"}, {enf_through:"2026-04-31"},{enf_dates:"other"},{enf_from:"2025-01-02",enf_through:"2025-01-01"},{enf_dates:"undated",enf_through:"2026-01-01"}]){
 assert.equal(window(invalid),null);app.children=[];
 await render([],{enforcement:"1",...invalid},signal,1);assert.equal(app.children[0].dataset.ready,"invalid");
}
assert.equal(calls,0);
const walk=(e)=>[e,...e.children.flatMap(walk)];
async function run(p){
 app.children=[];links.length=0;exports.length=0;
 await render([],{enforcement:"1",source:"nursing",state:"NY",portfolio_state:"VA",...p},signal,1);
 const sec=app.children[0];assert.equal(sec.dataset.ready,"true");
 walk(sec).filter(x=>x.tag==="button"&&x.events.click).forEach(x=>x.events.click());
 return {summary:exports[0]?.[1],raw:exports[1]?.[1],sec};
}
const full=await run({});
assert.equal(full.summary[0].length,13);
assert.equal(full.raw[0].length,13);
eq(full.raw.slice(1).map(r=>r[9]),["literal-a","literal-b","literal-c","literal-d","literal-e","literal-f","literal-d"]);
const bounded=await run({enf_from:"2024-02-29",enf_through:"2024-03-01"});
assert.equal(bounded.summary[0].length,16);
eq(bounded.raw.slice(1).map(r=>[r[0],r[9],r[10],r[11],r[12],r[15]]),[
 ["001234","2024-02-29","2024-03-01","inclusive_bounds","literal-b",100],["001234","2024-02-29","2024-03-01","inclusive_bounds","literal-c",null]]);
eq(bounded.summary.slice(1).map(r=>r.slice(12)),[[1,1,0,"2024-03-01"],[0,0,0,null],[null,null,null,null],[null,null,null,null]]);
assert.match(bounded.summary[2][3],/none in selected/);
assert.match(bounded.summary[3][3],/No matching historical/);
assert.match(bounded.summary[4][3],/Source unavailable/);
assert(walk(bounded.sec).some(x=>x.text?.includes("3 matched historical rows were excluded")));
const returns=links.filter(l=>l.href.startsWith("#facility?"));
for(const x of returns){
 const q=new URLSearchParams(x.href.split("?")[1]),href=q.get("return"),scope=new URLSearchParams(href.split("?")[1]);
 assert.equal(scope.get("enf_from"),"2024-02-29");assert.equal(scope.get("enf_through"),"2024-03-01");
 assert.equal(scope.get("state"),"NY");assert.equal(scope.get("portfolio_state"),"VA");
}
assert.equal(returns.length,4);
const clear=links.find(l=>l.text==="Clear penalty date scope");assert(clear&&!clear.href.includes("enf_"));
const form=walk(bounded.sec).find(x=>x.tag==="form");const pick=walk(form).find(x=>x.name==="enf_dates");
pick.value="undated";pick.events.change();assert(!walk(form).some(x=>x.name==="enf_from"));
form.events.submit({preventDefault(){}});eq(queries.at(-1),["portfolio-evidence",{source:"nursing",state:"NY",portfolio_source:"",portfolio_state:"VA",enforcement:1,enf_dates:"undated"}]);
pick.value="";pick.events.change();assert(walk(form).some(x=>x.name==="enf_from"));
const unknown=await run({enf_dates:"undated"});
eq(unknown.raw.slice(1).map(r=>[r[0],r[12]]),[["001234","literal-d"],["001234","literal-e"],["000005","literal-d"]]);
assert.equal(unknown.summary[1][15],null);
const none=await run({enf_from:"2028-01-01"});
assert.equal(none.raw,undefined);assert.equal(none.summary[1][12],0);
for(const [from,through,mode] of [["","2024-02-28",""],["2024-02-29","",""],["2024-03-01","2024-03-01",""],["","","undated"],["","",""]]){
 const win=window({enf_from:from,enf_through:through,enf_dates:mode});
 const want=mode?rows.filter(x=>["literal-d","literal-e"].includes(x[0])):!from&&!through?rows:rows.filter(x=>!["literal-d","literal-e"].includes(x[0])&&(!from||x[1]>=from)&&(!through||x[1]<=through));
 eq(scope(entries[0],win).rows,want);
}
console.log("PORTFOLIO_PENALTY_DATE_SCOPE_PASS: exact renderer, inclusive/one-sided/undated windows, CSV rows and stable return context");
