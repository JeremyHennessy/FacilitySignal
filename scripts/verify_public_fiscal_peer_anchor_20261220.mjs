"use strict";
import assert from "node:assert/strict";
import fs from "node:fs";
import vm from "node:vm";
const full=fs.readFileSync(process.argv[2],"utf8");
const extract=name=>{const i=full.indexOf("function "+name+"("),end=full.indexOf("\n}",i);assert.ok(i>=0&&end>i,name);return full.slice(i,end+2)};
const names=["publicFiscalPeerLink","publicFiscalPeerAnchor","publicFiscalPeerSelection","nursingSharedPeriod"];
const route=full.split("\n").find(x=>x.startsWith("function route("));const scope={URLSearchParams,need:(a,m)=>{if(!a)throw Error(m)},key:r=>[r.source,r.state,r.ccn].join(":"),snfPublic:()=>true};
const m=vm.runInNewContext([route,...names.map(extract),";({"+names.join(",")+"})"].join("\n"),scope), item=(source,state,ccn,report_key,a,b)=>({provider:{source,state,ccn},report:{state,ccn,report_key,period_begin:a,period_end:b}});
const X=[item("hospital","AZ","030030","817892","2024-04-01","2025-03-31"),item("hospital","AZ","030094","817798","2024-04-01","2025-03-31"),item("nursing","AZ","035070","1421179","2024-01-01","2024-12-31"),item("nursing","AZ","035083","1421187","2024-01-01","2024-12-31")];
const Q=s=>new URLSearchParams(s.split("?")[1]);let n=0;
for(const a of X){const p=Q(m.publicFiscalPeerLink(a.provider,a.report)),f=a.provider.source,d=p.get("period"),k=p.get("peer"),peer=X.find(x=>x!==a&&x.provider.source===f);
 assert.equal(m.publicFiscalPeerAnchor(p,f,d,X),a);n++;
 assert.equal(m.publicFiscalPeerAnchor(new URLSearchParams({source:f,period:d}),f,d,X),null);n++;
 const x=m.publicFiscalPeerSelection([a,peer],new Set([a.report.report_key,peer.report.report_key]),a);assert.equal(x.length,2);assert.equal(x[0],a);assert.equal(x[1],peer);assert.equal(m.nursingSharedPeriod(x),d);n+=4;
 assert.equal(m.nursingSharedPeriod(m.publicFiscalPeerSelection([a,peer],new Set(),a)),null);n++;
 for(const variant of [q=>q.append("peer",k),q=>q.append("period",d),q=>q.append("source",f),q=>q.set("peer",k.replace("AZ","CA")),q=>q.set("peer",k.replace(/:\d+$/,":99999999")),q=>q.set("peer",""),q=>q.set("finance","maintenance"),q=>q.set("snf_cost","plant")]){
  const q=new URLSearchParams(p);variant(q);assert.throws(()=>m.publicFiscalPeerAnchor(q,f,d,X),/exact comparison anchor/i);n++;
 }
 assert.throws(()=>m.publicFiscalPeerAnchor(p,peer.provider.source==="hospital"?"nursing":"hospital",d,X));n++;
 assert.throws(()=>m.publicFiscalPeerAnchor(p,f,"2020-01-01/2020-12-31",X));n++;
 scope.snfPublic=()=>false;assert.throws(()=>m.publicFiscalPeerAnchor(p,f,d,X));n++;scope.snfPublic=()=>true;
}
console.log(JSON.stringify({cases:n,hospital:[817892,817798],nursing:[1421179,1421187]}));
