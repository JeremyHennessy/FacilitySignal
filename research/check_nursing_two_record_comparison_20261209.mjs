// npm-free regression for exact comparison using real public, hash-verified source shards.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { createHash } from "node:crypto";
import vm from "node:vm";
const [appPath,regRoot]=process.argv.slice(2);
const s=readFileSync(appPath,"utf8"),h=x=>createHash("sha256").update(x).digest("hex");
const marker="const nursingRegulatoryPin=",regPin=/const nursingRegulatoryPin="([a-f0-9]{64})"/.exec(s)[1];
const rawManifest=readFileSync(join(regRoot,"manifest.json"));
assert.equal(h(rawManifest),regPin);
const manifest=JSON.parse(rawManifest),consts=s.slice(s.indexOf(marker),s.indexOf("const nursingCitationFamilies="));
const helper=s.slice(s.indexOf("function nursingFindingCarry("),s.indexOf("function nursingRelatedCitationPanel("));
const cell=s.slice(s.indexOf("function regulatoryCell("),s.indexOf("// Date context groups"));
const relate=s.slice(s.indexOf("function nursingRelatedCitationRows("),s.indexOf(helper));
assert.ok(consts.length>0 && helper.length>0 && cell.length>0 && relate.length>0);
function elem(tag,cls,txt){return {tag,cls,txt,attrs:{},kids:[],append(...x){this.kids.push(...x.flat())},setAttribute(k,v){this.attrs[k]=v},style:{}}}
const node=elem,add=(e,...k)=>{e.append(...k.filter(x=>x!==null&&x!==undefined));return e};
function link(label,href){if(label==="View saved nursing evidence")assert.equal(href,"#portfolio?nursing_evidence=1");else assert.ok(href.startsWith("#nursing-finding?"));return {tag:"a",label,href}}
function route(view,p){return "#"+view+"?"+new URLSearchParams(Object.entries(p).filter(([,v])=>v!==""&&v!=null))}
function children(root){return [root,...root.kids?.flatMap(children)??[]]}
function button(label,click){return {tag:"button",label,click}}
let download;const table=(headers,rows)=>({...elem("table"),headers,rows});
const c=vm.createContext({node,add,link,table,route,button,panel:(title,...ks)=>add(elem("section",null,title),...ks),facts:rows=>({...elem("dl"),rows}),controls:()=>elem("div"),n:String,csv:(name,rows)=>{download={name,rows}},fiscalDate:v=>/^\d{4}-\d{2}-\d{2}$/.test(v),Intl});
vm.runInContext(consts+helper+cell+relate+s.slice(s.indexOf("function nursingRelatedCitationPanel("),s.indexOf("async function nursingFindingDetail("))+";globalThis.api={nursingFindingComparison,nursingFindingComparisonPanel,nursingRelatedCitationPanel,nursingRegulatorySources};",c);
const {nursingFindingComparison:get,nursingFindingComparisonPanel:draw,nursingRelatedCitationPanel:related,nursingRegulatorySources:sources}=c.api;
const load=(state,ccn,family)=>{
 // Independent lookup by exact manifest identity rather than reusing the runtime's shard function.
 for(const k of Object.keys(manifest.shards).filter(k=>k.startsWith(state+"-"))){
  const bytes=readFileSync(join(regRoot,"shards",k+".json"));assert.equal(h(bytes),manifest.shards[k].sha256);
  const rows=JSON.parse(bytes).records[ccn]?.[family];if(rows)return rows;
 }
 throw Error("Missing provider "+ccn);
};
const copy=x=>JSON.parse(JSON.stringify(x));
const ex=[
 ["NY","335148","fire_citations",1,17,"K0281",["F","D"]],
 ["AZ","035250","health_citations",1,26,"F0600",null]
];
for(const [state,ccn,family,a,b,tag,expected] of ex){
 const raw=load(state,ccn,family),fields=sources[family][4],selected=get(raw,a,String(b));
 assert.ok(selected);assert.equal(selected.position,b);
 assert.deepEqual(copy(selected.values.map(v=>v[0])),raw[a-1]);
 assert.deepEqual(copy(selected.values.map(v=>v[1])),raw[b-1]);
 assert.deepEqual(copy(selected.values[2]),[tag,tag,"Same retained value"]);
 if(expected)assert.deepEqual(copy(selected.values[5]),[...expected,"Different retained values"]);
 const common={state,ccn,family,manifest,position:a,returnTo:"#nursing-finding?position="+a,recordHref:"#nursing-finding?position="+b};
 const pane=draw(selected,fields,common),kids=children(pane);
 const tbl=kids.find(i=>i.tag==="table");
 assert.equal(tbl.tabIndex,0);assert.equal(tbl.rows.length,10);
 assert.equal(tbl.attrs["aria-label"],"Side-by-side retained CMS findings");
 assert.equal(kids.filter(i=>i.label==="Save exact comparison").length,1);
 assert.equal(kids.filter(i=>i.label==="View saved nursing evidence").length,1);
 const exportBtn=kids.find(i=>i.label==="Export two-row comparison");
 exportBtn.click();assert.equal(download.rows.length,11);assert.equal(download.rows[1][0],sources[family][0]);
 assert.equal(download.rows[1][3],state);assert.equal(download.rows[1][6],regPin);
 assert.equal(download.rows[1][7],a);assert.equal(download.rows[1][8],b);
 assert.equal(download.rows[1][10],raw[a-1][0]);assert.equal(download.rows[1][11],raw[b-1][0]);
 const hist=related({related_page:state==="AZ"?"2":"1",date_mode:"correction",date_ref:"2026-04-24",date_page:"1",unsafe:"https://invalid.example"},raw,fields,a,family,state,ccn,manifest);
 const opts=children(hist).find(i=>i.tag==="table").rows;
 const comp=opts.flat().filter(i=>i?.label==="Compare row "+b)[0],p=new URLSearchParams(comp.href.split("?")[1]);
 assert.equal(p.get("position"),String(a));assert.equal(p.get("compare_position"),String(b));assert.equal(p.get("family"),family);assert.equal(p.get("pack"),regPin);assert.equal(p.get("date_ref"),"2026-04-24");assert.ok(!p.has("unsafe"));
 for(const bad of [a,"",null,"0","01","-1","1e1","1/17","NaN","1&related=1","999999999","99999999"]){const v=get(raw,a,bad);assert.equal(v,null);assert.ok(!children(draw(v,fields,common)).some(x=>x.tag==="button"))}
 const other=raw.findIndex(x=>x[2]!==tag)+1;assert.ok(other);assert.equal(get(raw,a,other),null);
}
const a=["2024-01-01","","F0600",null,"<script>",null,"",null,"","other"],b=["2024-01-01",null,"F0600","A","<script>","D","",null,"2025-03-01","other"];
const partial=get([a,b],1,"2");
assert.deepEqual(copy(partial.values[1]),["",null,"Not reported in either"]);
assert.deepEqual(copy(partial.values[3]),[null,"A","Reported in one"]);
assert.deepEqual(copy(partial.values[4]),["<script>","<script>","Same retained value"]);
assert.deepEqual(copy(partial.values[8]),["","2025-03-01","Reported in one"]);
console.log(JSON.stringify({matchedPublicPairs:ex.length,invalidKeysOrReportsChecked:26,exactSourceFieldsCompared:20,syntheticMissingnessAndLiteralChecks:4,scope:"runtime selection, DOM contract, route and actual CSV row values; not visual browser acceptance"}));

