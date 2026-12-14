import assert from "node:assert/strict";
import fs from "node:fs";
import vm from "node:vm";

const code=fs.readFileSync(process.argv[2]||new URL("../product/product.js",import.meta.url),"utf8");
const take=(begin,end)=>{const i=code.indexOf(begin),j=code.indexOf(end,i+1);assert(i>=0&&j>i);return code.slice(i,j)};
const stop=new Error("Reached expected directory read");
const context={URLSearchParams,location:{hash:""},baseline:{manifest:{jurisdictions:["AZ","NY"]}},nursingRegulatoryPin:"a".repeat(64),
 need(ok,msg){if(!ok)throw new Error(msg)},readCount:0};
context.directory=()=>{context.readCount++;throw stop};
vm.createContext(context);
vm.runInContext(take("function parse(){","function set(")+take("function exactNursingFindingQuery("," const position=Number(p.position)")+
 " return directory('nursing',signal);\n}\n",context);
assert(code.indexOf("need(exactNursingFindingQuery(query)")<code.indexOf('dir=await directory("nursing",signal)',code.indexOf("async function nursingFindingDetail")));
const base="ccn=035070&state=AZ&family=fire_citations&position=3&edition=2026-10-28&pack="+context.nursingRegulatoryPin;
const prefix="#nursing-finding?";
const go=async (input,valid,changedHash)=>{
  const routeHash=prefix+input;context.location.hash=routeHash;
  const {p}=vm.runInContext("parse()",context);context.readCount=0;
  if(changedHash)context.location.hash=prefix+changedHash;
  await assert.rejects(context.nursingFindingDetail(p,null,0,routeHash),valid?(e=>e===stop):(/Invalid or ambiguous exact nursing finding link/));
  assert.equal(context.readCount,valid?1:0);
};
for(const x of [base,base+"&related_from=1&related_page=1&compare_position=1",base+"&saved_tag=K0521",base+"&date_mode=survey&date_ref=2024-03-28&date_page=2",base+"&q=a%3Fb&return=%23compare%3Fproviders%3Dx&utm_medium=chat"])await go(x,true);
let blocked=0;
for(const k of ['ccn','state','family','position','edition','pack']){
 const p=new URLSearchParams(base);p.delete(k);await go(p.toString(),false);blocked++;
 const raw=new URLSearchParams(base).get(k);await go(base+"&"+k+"="+raw,false);blocked++;
}
for(const s of ["position=1","pos%69tion=1","state=NY","family=health_citations","pack=","edition=2026-10-29","ccn=335148","compare_position=1&compare_position=2","related_from=1&related_from=2","related_page=1&related_page=2","return=x&return=y","date_mode=survey&date_mode=correction","saved_tag=K0521&saved_tag=K0324","q=x&q=y"]){await go(base+"&"+s,false);blocked++;}
await go(base+"&position=1",false,base);
await go(base,true,base+"&position=1");
assert(code.includes('routeHash=location.hash,{view,p}=parse()'));
assert(code.includes('if(location.hash!==routeHash)return;await nursingFindingDetail(p,signal,epoch,routeHash)'));
console.log("Exact nursing finding identity: five qualified inputs, "+blocked+" refusals before any directory read, and two hash drift checks.");
