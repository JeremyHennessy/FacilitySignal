import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import vm from "node:vm";
const src=readFileSync(process.argv[2]||"product/product.js","utf8"),cut=(a,b)=>src.slice(src.indexOf(a),src.indexOf(b,src.indexOf(a)+1));
const registry=["AZ","NY"],clickedRoutes=[],writes=[],exports=[],inputs=[];
function node(tag,cls=null,str=""){return{tag,cls,textContent:str,children:[],disabled:false,setAttribute(k,v){this[k]=v},addEventListener(k,v){this[k]=v},append(...els){this.children.push(...els.flat())}}}
const add=(n,...els)=>{n.append(...els);return n};
const button=(text,click)=>{const el=node("button",null,text);el.click=()=>{if(!el.disabled)click()};return el};
const table=(head,rows)=>{for(const r of rows)if(r[0]?.tag==="input")inputs.push(r[0]);return{head,rows}};
const key=r=>[r.source,r.state,r.ccn].join(":");
const need=(ok,msg)=>{if(!ok)throw Error(msg);};
const env={URLSearchParams,node,add,button,table,key,need,n:n=>String(n),controls:()=>node("controls"),panel:(label,...e)=>add(node("panel",null,label),...e),providerLink:r=>r.name,link:(name,href)=>({name,href}),set:(view,params)=>clickedRoutes.push({view,params}),
baseline:{manifest:{jurisdictions:registry}},firePin:{rows:200387},healthPin:{rows:418682},
saveRows:rows=>{writes.push(rows.map(key));return rows.length},csv:(name,rows)=>exports.push({name,rows})};
const prog=cut("function route(","function set(")+cut("function boundedInteger(","async function regulatoryResearch")+"; this.app={local:regulatoryComparisonReturn,pick:selectedNursingComparison,view:researchTable}";
vm.runInNewContext(prog,env);const {local,pick,view}=env.app;
const q="#regulatory?state=AZ&q=Rock+%26+River&scope=portfolio&cycle=positive&min_cycle=1&min_health=2&min_fire=3&page=2";
assert.equal(local(q),q);
for(const value of [null,{},false,"","https://bad.example","#directory?state=AZ","#regulatory#bad","#regulatory?state=QQ","#regulatory?q=%0A","#regulatory?state=AZ&state=NY","#regulatory?scope=foreign","#regulatory?cycle=missing&min_cycle=0","#regulatory?min_fire=0","#regulatory?min_health=418683","#regulatory?page=0","#regulatory?page=-1","#regulatory?unknown=yes","#regulatory?q="+"A".repeat(101),"#regulatory?q="+"%F0".repeat(700)])assert.equal(local(value),"",JSON.stringify(value));
const rows=Array.from({length:30},(_,i)=>({ccn:String(10000+i).padStart(6,"0"),state:"AZ",name:"Synthetic "+i,city:"Test",source:"nursing"}));
for(const [selected,pattern] of [
[new Set(),/two to four/],[new Set(rows.slice(0,1).map(key)),/two to four/],[new Set(rows.slice(0,5).map(key)),/two to four/],[new Set([key(rows[25]),key(rows[0]),"nursing:AZ:999999"]),/two to four/],
])assert.throws(()=>pick(rows,selected,q),pattern);
assert.equal(pick(rows,new Set([key(rows[3]),key(rows[0])]),q).params.records,[key(rows[0]),key(rows[3])].join("|"));
assert.throws(()=>pick([rows[0],{...rows[1],source:"hospital"}],new Set([key(rows[0]),"hospital:AZ:"+rows[1].ccn]),q));
const render=(source,p,rs=rows)=>view(source,p,rs,["Field"],()=>["Shown"],["Source"],r=>[r.source],"legacy.csv");
const fromTree=(x,label)=>x?.textContent===label?x:(x?.children??[]).filter(Boolean).map(c=>fromTree(c,label)).find(Boolean);
const buttonLabel="Save & compare selected nursing records";
let panel=render("regulatory",{state:"AZ",cycle:"positive",min_cycle:"1",page:"2"});
const go=fromTree(panel,buttonLabel);
assert(go&&go.disabled);go.click();assert.equal(writes.length,0);
const click=(i,v)=>{inputs[i].checked=v;inputs[i].change()};
click(0,true);assert(go.disabled);
click(1,true);assert(!go.disabled);click(2,true);click(3,true);assert(!go.disabled);click(4,true);assert(go.disabled);
for(let i=2;i<5;i++)click(i,false);
go.click();
assert.deepEqual(Array.from(writes[0]),rows.slice(25,27).map(key));
assert.deepEqual(JSON.parse(JSON.stringify(clickedRoutes[0])),{view:"compare",params:{records:rows.slice(25,27).map(key).join("|"),regulatory_return:"#regulatory?state=AZ&cycle=positive&min_cycle=1&page=2",portfolio_source:"nursing"}});
const rowCount=writes.length;env.saveRows=()=>{throw Error("Portfolio limit reached; no records saved")};
go.click();assert.equal(clickedRoutes.length,1);assert.equal(writes.length,rowCount);
fromTree(panel,"Export matching evidence").click();assert.equal(exports[0].name,"legacy.csv");assert.equal(exports[0].rows.length,31);
assert.equal(fromTree(render("commercial",{}),buttonLabel),undefined);
assert(fromTree(render("regulatory",{},[]),buttonLabel).disabled);
assert(src.includes('regulatory_return:regulatoryComparisonReturn(p.regulatory_return)'));
assert(src.includes('link("Back to nursing regulatory results",regulatoryComparisonReturn(p.regulatory_return)'));
console.log("REGULATORY_COMPARE_HANDOFF_PASS");
