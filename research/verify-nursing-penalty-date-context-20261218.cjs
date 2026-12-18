const fs=require("node:fs"),assert=require("node:assert/strict"),crypto=require("node:crypto"),vm=require("node:vm"),path=require("node:path");
const root=process.argv[3],j=fs.readFileSync(process.argv[2],"utf8");
const hash=b=>crypto.createHash("sha256").update(b).digest("hex");
const pack="509b708992019d429e4006c91a63e8e535715d1020a72a686b65cbcecdb2d948",dirpin="36363899e56c97433686ce8617a7d4b557b272a155e8a8eba1822c6f7a36e3ce";
const read=(p)=>fs.readFileSync(path.join(root,"web",p));
const manifest0=read("cms-nursing-regulatory/manifest.json"),dir0=read("public-directory/nursing.json");
assert.equal(hash(manifest0),pack);assert.equal(hash(dir0),dirpin);
const m=JSON.parse(manifest0),d=JSON.parse(dir0),src=m.sources.penalties;
assert.equal(m.directory_sha256,dirpin);assert.equal(m.provider_records,d.records.length);
const dir=new Set(d.records.map(r=>r.state+":"+r.ccn));assert.equal(dir.size,d.records.length);
const jurisd=[...new Set(d.records.map(r=>r.state))];
const srcHash="5b2be235e7cfbba04d3a6fb6441b2634aa43d309f4cb61cd247410211207cd01";
assert.equal(src.source_sha256,srcHash);assert.equal(src.dataset,"g6vv-u9sr");
const route=(view,params)=>"#"+view+"?"+new URLSearchParams(Object.fromEntries(Object.entries(params).filter(([,v])=>v!==null&&v!==undefined&&v!=="")));
let rows,scope,output,download;
const node=(...args)=>({args}),same=x=>x;
const start=j.indexOf("function nursingRegulatoryRowMatches"),end=j.indexOf("// Date context groups literal projected date references",start);
assert(start>=0&&end>start);
const env={URLSearchParams,route,fiscalDate:s=>typeof s==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(s)&&Number.isFinite(Date.parse(s)),sourcePins:{nursing:[null,m.release]},nursingRegulatoryPin:pack,baseline:{manifest:{jurisdictions:jurisd}},serial:1,
 need:(value,message)=>{if(!value)throw new Error(message);},
 regulatoryCell:(key,val)=>val===null?"Not reported":typeof val==="number"&&key==="reported_fine_usd"?new Intl.NumberFormat("en-US",{style:"currency",currency:"USD",maximumFractionDigits:0}).format(val):String(val),
 nursingRegulatorySources:{penalties:[src.dataset,srcHash,src.linkage,null,src.fields]},nursingRegulatoryLinks:{[src.linkage]:src.linkage},nursingRegulatoryFields:{},
 loadNursingRegulatory:async k=>{assert.deepEqual([k.state,k.ccn],scope);return {records:{penalties:rows},manifest:m};},
 app:{append(...a){output=a;}},pagehead:node,link:node,panel:node,facts:same,node,controls:()=>null,add:(_,button)=>button,
 button:(title,click)=>({title,click}),provenance:node,csv:(name,data)=>{download={name,data};}
};
const fn=vm.runInNewContext(j.slice(start,end)+"\n;({nursingPenaltyQuery,exactNursingPenaltyRow,nursingPenaltyPath,nursingPenaltyDetail})",env);
const clean=x=>JSON.parse(JSON.stringify(x));
const seen=new Set(), keys=new Set(), states=new Set(),types={},missing=[0,0,0,0,0,0,0,0],sizes={};
let total=0,refusals=0,providersWithPenalties=0,pageBeyond1=0,unfilteredBeyond1=0,resetTests=0,dateRefs=0,undatedRefs=0,dateRefusals=0;
(async()=>{
 for(const [bucket,pin] of Object.entries(m.shards)){
  const raw=read("cms-nursing-regulatory/shards/"+bucket+".json");assert.equal(raw.length,pin.bytes);assert.equal(hash(raw),pin.sha256);
  const shard=JSON.parse(raw);assert.equal(shard.bucket,bucket);
  for(const [ccn,rec] of Object.entries(shard.records)){
   const state=bucket.split("-")[0],id=state+":"+ccn;
   assert(dir.has(id)&&!keys.has(id));keys.add(id);
   assert.equal(Number(bucket.split("-")[1]),[...ccn].reduce((s,x)=>s+x.charCodeAt(0),0)%8);
   rows=rec.penalties;scope=[state,ccn];if(rows.length){providersWithPenalties++;states.add(state);}
   for(const [k,row] of rows.entries()){
    const [ord,,type]=row;assert.equal(row.length,src.fields.length);assert(!seen.has(ord));seen.add(ord);total++;types[type]=(types[type]||0)+1;
    row.forEach((v,i)=>{if(v===null||v==="")missing[i]++;});
    const q=type.toLowerCase(), origin="#portfolio-evidence?source=nursing&enforcement=1";
    const href=fn.nursingPenaltyPath({state,ccn},row,m,q,origin), qp=new URLSearchParams(href.split("?")[1]);const got=fn.nursingPenaltyQuery(qp);
    assert.deepEqual([got.state,got.ccn,got.ordinal,got.edition,got.pack,got.q,got.origin],[state,ccn,String(ord),m.release,pack,q,origin]);
    assert.equal(fn.exactNursingPenaltyRow(rows,ord),row);
    for(const nm of ["ccn","state","ordinal","edition","pack","origin","q"]){const x=new URLSearchParams(qp);x.append(nm,x.get(nm));assert.equal(fn.nursingPenaltyQuery(x),null);refusals++;}
    const bogus=new URLSearchParams(qp);bogus.set("pack","0".repeat(64));assert.equal(fn.nursingPenaltyQuery(bogus),null);refusals++;
    assert.equal(fn.exactNursingPenaltyRow(rows,99999999),null);assert.equal(fn.exactNursingPenaltyRow([...rows,row],ord),null);refusals+=2;
    output=null;download=null;await fn.nursingPenaltyDetail({aborted:false},1,href);
    assert.equal(output[2].id,"nursing-penalty-source");output[2].args.at(-1).click();
    assert.equal(download.name,"facilitysignal-nursing-penalty-"+state+"-"+ccn+"-"+ord+".csv");
    assert.deepEqual(clean(download.data),[["dataset_id","source_sha256","source_edition","pack_manifest_sha256","reported_state","ccn","association",...src.fields],[src.dataset,srcHash,m.release,pack,state,ccn,src.linkage,...row]]);
    const back=new URLSearchParams(output[1].args[1].split("?")[1]);
    const page=1+Math.floor(rows.slice(0,k).filter(x=>x[2]===type).length/25);
    assert.deepEqual([...["source","state","ccn","regulatory_source","regulatory_q","regulatory_page","return"].map(z=>back.get(z))],["nursing",state,ccn,"penalties",q,String(page),origin]);
    for(const [axis,i] of [["penalty_date",1],["reported_payment_denial_start",5]]){
     const literal=x=>x[i]||"undated",ref=literal(row);
     const dh=fn.nursingPenaltyPath({state,ccn},row,m,"",origin,{date_field:axis,date_ref:ref});
     await fn.nursingPenaltyDetail({aborted:false},1,dh);
     const ret=new URLSearchParams(output[1].args[1].split("?")[1]);
     assert.deepEqual([ret.get("nursing_date_context"),ret.get("nursing_context_axis"),ret.get("nursing_context_date"),ret.get("nursing_context_denials"),ret.get("return")],["1","penalties:"+axis,ref,axis==="reported_payment_denial_start"?"1":null,origin]);
     assert.equal(ret.get("nursing_context_page"),String(1+Math.floor(rows.slice(0,k).filter(x=>literal(x)===ref).length/25)));
     assert.equal(output[1].args[0],"Back to penalty date context");
     dateRefs++;if(ref==="undated")undatedRefs++;
     const b=new URLSearchParams(dh.split("?")[1]);b.set("date_ref","1999-01-01");
     await assert.rejects(fn.nursingPenaltyDetail({aborted:false},1,"#nursing-penalty?"+b),/does not match the requested date reference/);dateRefusals++;
     b.delete("date_ref");assert.equal(fn.nursingPenaltyQuery(b),null);dateRefusals++;
    }
    if(page>1)pageBeyond1++;
    const noQ=fn.nursingPenaltyPath({state,ccn},row,m,"","");await fn.nursingPenaltyDetail({aborted:false},1,noQ);const unfiltered=new URLSearchParams(output[1].args[1].split("?")[1]);assert(!unfiltered.has("regulatory_q")&&!unfiltered.has("return"));assert.equal(unfiltered.get("regulatory_page"),String(1+Math.floor(k/25)));if(k>=25)unfilteredBeyond1++;
    if(k===0){const x=new URLSearchParams(qp);x.set("q","definitely-unmatched-penalty-query");await fn.nursingPenaltyDetail({aborted:false},1,"#nursing-penalty?"+x);const y=new URLSearchParams(output[1].args[1].split("?")[1]);assert(!y.has("regulatory_q"));resetTests++;}
   }
  }
 }
 assert.equal(total,src.source_rows);assert.equal(keys.size,dir.size);
 console.log(JSON.stringify({shards:Object.keys(m.shards).length,total,providers:keys.size,providersWithPenalties,jurisdictionsWithPenalties:states.size,types,missing,refusals,pageBeyond1,unfilteredBeyond1,resetTests,dateRefs,undatedRefs,dateRefusals}));
})().catch(x=>{console.error(x);process.exitCode=1;});
