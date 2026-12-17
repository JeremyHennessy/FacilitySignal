// Verify every admitted FS-031 ordinal against the actual client route and sealed public edition.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {join} from "node:path";
import vm from "node:vm";
const root=process.argv[2];
const js=readFileSync(join(root,"product/product.js"),"utf8");
const read=p=>readFileSync(join(root,"web/cms-qcor-extension",p));
const sha=b=>createHash("sha256").update(b).digest("hex");
const literal=(a,b)=>{const i=js.indexOf(a),j=js.indexOf(b,i+1);assert(i>=0&&j>i);return js.slice(i,j);};
const mraw=read("manifest.json"),m=JSON.parse(mraw),sid="FS-031",edition=m.sources[sid].source_sha256;
assert.equal(sha(mraw),js.match(/const extensionQcorPin="([a-f0-9]+)"/)[1]);
const artifact=vm.runInNewContext(literal("const extensionQcorSources=","async function extensionQcorManifest(")+
 literal("function route(view,p=", "function set(view,p)")+
 literal("const icfReducedSid=", "function renderExtensionQcor(")+
 '({icfReducedGroupRef,icfReducedGroupRows,route,icfReducedGroup})',
 {URLSearchParams,fiscalDate(x){try{return /^\d{4}-\d{2}-\d{2}$/.test(x)&&new Date(x+"T00:00:00Z").toISOString().slice(0,10)===x;}catch{return false;}},
 n:String,controls:()=>element(),link:(text,href)=>element({text,href}),node:(tag,_cls,text)=>element({tag,text}),
 add:(el,...nodes)=>{el.children.push(...nodes);return el;},button:(text,cb)=>element({text,cb}),
 facts:rows=>element({rows,tag:"facts"}),table:(headers,rows)=>element({headers,rows,tag:"table"}),csv:(filename,rows)=>{exports.push({filename,rows});}});
function element(props={}){return {children:[],dataset:{},...props,replaceChildren(...xs){this.children=xs},prepend(x){this.children.unshift(x)},querySelector(){return element()},querySelectorAll(){return this.headers.map(()=>element())},setAttribute(k,v){this[k]=v}}}
const exports=[];
const {icfReducedGroupRef:parse,icfReducedGroupRows:select,icfReducedGroup:render,route}=artifact;
const records=new Map(),ordinals=new Set(),groups=new Set(),collisions=new Map();
let checked=0,shards=0,memos=0;
for(const [key,pin] of Object.entries(m.shards).filter(([k])=>k.startsWith(sid+"-"))){
  const raw=read("shards/"+key+".json");assert.equal(sha(raw),pin.sha256);
  if(pin.bytes!==undefined)assert.equal(raw.length,pin.bytes);
  shards++;
  for(const [ccn,rec] of Object.entries(JSON.parse(raw).records)){
    assert(!records.has(ccn));records.set(ccn,rec.rows);assert.equal(rec.directory_candidates.length,0);
    const grouped=new Map();
    for(const row of rec.rows){
      assert(!ordinals.has(row[0]));ordinals.add(row[0]);memos+=Number(row[3]==="memo");
      const key=JSON.stringify(row.slice(1,3)),g=grouped.get(key)??[];g.push(row);grouped.set(key,g);
    }
    for(const [key,g] of grouped){
      const base={sid,ccn,event:g[0][1],date:g[0][2],edition};
      const r=parse(new URLSearchParams(base));assert(r);
      assert.equal(select(g,r).length,g.length);
      groups.add(ccn+"|"+key);
      const peers=collisions.get(key)??[];peers.push({base,g});collisions.set(key,peers);
      for(const row of g){
        const href=route("additional-regulatory",{...base,observation:row[0]});
        const r=parse(new URLSearchParams(href.split("?")[1])); assert.equal(r?.observation,String(row[0]));
        const selected=select(g,r);assert.equal(selected.length,1);assert.equal(selected[0],row);
        checked++;
      }
    }
  }
}
assert.equal(shards,32);assert.equal(checked,385312);assert.equal(records.size,6239);assert.equal(groups.size,113034);assert.equal(memos,143667);
assert(ordinals.has(2)&&ordinals.has(385313));
let adverse=0,exactExports=0;
for(const peers of [...collisions.values()].filter(x=>x.length>1)){
  assert.equal(peers.length,2);
  for(let i=0;i<2;i++){
    const {base,g}=peers[i],other=peers[1-i];
    for(const row of g){
      const query=new URLSearchParams({...base,observation:String(row[0])});
      for(const [k,v] of [["observation","0"+row[0]],["observation","385314"],["edition","0".repeat(64)],["state","NY"],["sid","FS-032"],["date","2026-02-30"]]){
        const p=new URLSearchParams(query);p.set(k,v);assert.equal(parse(p),null);adverse++;
      }
      const repeated=new URLSearchParams(query);repeated.append("observation",String(row[0]));assert.equal(parse(repeated),null);adverse++;
      const cross=element(), f=parse(new URLSearchParams({...other.base,observation:String(row[0])}));
      render(cross,m.sources[sid],{rows:records.get(other.base.ccn)},f);
      assert(cross.children.some(n=>n.text?.includes("No other record was substituted")));
      assert(!cross.children.flatMap(n=>n.children).some(n=>n.cb));adverse++;
      const group=element();render(group,m.sources[sid],{rows:records.get(base.ccn)},parse(new URLSearchParams(base)));
      const link=group.children.find(n=>n.children.some(x=>x.tag==="table")).children[0].rows.find(x=>x[0].text===String(row[0]))[0];
      assert.equal(link.href,route("additional-regulatory",{...base,observation:row[0]}));
      const one=element();render(one,m.sources[sid],{rows:records.get(base.ccn)},parse(query));
      one.children.flatMap(n=>n.children).find(n=>n.text==="Export this exact ICF-IID observation").cb();
      const output=exports.pop(), want=[sid,edition,m.sources[sid].source_capture,base.ccn,"","No applicable directory family; source-native only",...row];
      assert(output.filename.endsWith("-row-"+row[0]+"-observation.csv"));
      assert.equal(output.rows.length,2);assert.equal(JSON.stringify(output.rows[1]),JSON.stringify(want));exactExports++;
    }
  }
}
console.log(JSON.stringify({shards,checked,groups:groups.size,memos,adverse,exactExports}));
