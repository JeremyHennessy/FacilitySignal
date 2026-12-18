const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),crypto=require("node:crypto");
const [app,base]=process.argv.slice(2);
const j=fs.readFileSync(app,"utf8"),root=path.join(base,"web","cms-nursing-regulatory"),read=p=>fs.readFileSync(path.join(root,p));
const sha=b=>crypto.createHash("sha256").update(b).digest("hex"),pack="509b708992019d429e4006c91a63e8e535715d1020a72a686b65cbcecdb2d948";
const mb=read("manifest.json"),dir=fs.readFileSync(path.join(base,"web","public-directory","nursing.json"));assert.equal(sha(mb),pack);
const m=JSON.parse(mb);assert.equal(sha(dir),"36363899e56c97433686ce8617a7d4b557b272a155e8a8eba1822c6f7a36e3ce");
const providers=new Set(JSON.parse(dir).records.map(r=>r.state+":"+r.ccn));
const ns=Object.fromEntries(Object.entries(m.sources).map(([k,v])=>[k,[v.dataset,v.source_sha256,v.association,null,v.fields]]));
const exact=(a,b)=>Object.keys(a).length===b.length&&b.every(k=>Object.hasOwn(a,k));function code(start,end){const i=j.indexOf(start),k=j.indexOf(end,i+start.length);assert(i>=0&&k>i);return j.slice(i,k);}
const funcs=code("function nursingPenaltyQuery(","async function nursingPenaltyDetail(")+code("const nursingDateAxes=","function nursingDateReferences(")+code("const nursingChronologyAxes=","function nursingChronologyExportRows(");
const fiscalDate=x=>typeof x==="string"&&/^\d{4}-\d\d-\d\d$/.test(x)&&!Number.isNaN(Date.parse(x))&&new Date(x).toISOString().slice(0,10)===x;
const need=(x,msg)=>{if(!x)throw Error(msg);};
const first=j.indexOf("function route("),end=j.indexOf("\n",first);
assert(first>=0&&end>first&&j.slice(first,end).startsWith("function route(view,p={}"));
const node=(tag,css,text)=>({tag,css,text,attributes:{},children:[],setAttribute(k,v){this.attributes[k]=v;}});
const link=(label,href)=>Object.assign(node("a","",label),{href});
const add=(n,...children)=>Object.assign(n,{children});
const v=Function("nursingRegulatorySources","nursingRegulatoryOrder","sourcePins","nursingRegulatoryPin","exactObjectKeys","fiscalDate","need","node","add","link",j.slice(first,end)+"\n"+funcs+"\nreturn {nursingPenaltyQuery,nursingPenaltyChronologyReturn,exactNursingPenaltyRow,nursingPenaltyEvidenceAction,nursingPenaltyDateContextLink,nursingPenaltyDateContext};")(ns,Object.keys(ns),{nursing:[null,m.release]},pack,exact,fiscalDate,need,node,add,link);
let chronologyActions=0,dateActions=0,wrongDateRefs=0;
const origin="#facility?source=nursing&regulatory_focus=1";
function emitted(rendered,expected,item){
 assert(rendered&&rendered.tag==="div"&&rendered.children.length===2);
 const [a,pos]=rendered.children;
 assert.equal(a.tag,"a");assert.equal(a.text,"View penalty");
 assert.equal(a.attributes["aria-label"],"View penalty, exact CMS source row "+item.row[0]);
 assert.equal(pos.tag,"div");assert.equal(pos.text,"Position "+item.position);
 assert(a.href.startsWith("#nursing-penalty?"));
 const query=new URLSearchParams(a.href.split("?")[1]);
 assert.deepEqual(Object.fromEntries(query),expected);
 assert.equal(a.attributes["data-nursing-penalty-focus"],expected.chronology==="1"?item.row[0]+":"+expected.date_field:undefined);
 const p=v.nursingPenaltyQuery(query);assert(p);
 return p;
}
const axes=[["survey_dates","survey_date"],["health_citations","survey_date"],["fire_citations","survey_date"],["survey_summary","health_survey_date"],["survey_summary","fire_survey_date"],["penalties","penalty_date"],["health_citations","reported_correction_date"],["fire_citations","reported_correction_date"],["penalties","reported_payment_denial_start"]];
const akey=(f,k)=>f+":"+k;
let evaluated=0,blank=0,refused=0,matched=0,rows=0,maxPage=0,pastFirst=0,maxWitness;
for(const [bucket,pin] of Object.entries(m.shards)){
 const raw=read("shards/"+bucket+".json");assert.equal(sha(raw),pin.sha256);assert.equal(raw.length,pin.bytes);
 const st=bucket.split("-")[0],shard=JSON.parse(raw).records;
 for(const [ccn,rec] of Object.entries(shard)){
  assert(providers.delete(st+":"+ccn));if(!rec.penalties.length)continue;matched++;rows+=rec.penalties.length;
  // Independent flattened, stable sort of source references; it never calls the app's chronology selector.
  const all=axes.flatMap(([f,k],ai)=>rec[f].map((row,i)=>({f,k,ai,i,row,d:row[ns[f][4].indexOf(k)]})));
  const dated=all.filter(x=>fiscalDate(x.d)).sort((x,y)=>y.d.localeCompare(x.d)||x.ai-y.ai||x.i-y.i);
  const undated=all.filter(x=>!fiscalDate(x.d));
  for(const row of rec.penalties){
   assert.strictEqual(v.exactNursingPenaltyRow(rec.penalties,String(row[0])),row);
   for(const field of ["penalty_date","reported_payment_denial_start"]){
    const d=row[ns.penalties[4].indexOf(field)],known=fiscalDate(d),axis=akey("penalties",field),ref=known?d:"undated";
    if(!known)blank++;
    const identity={state:st,ccn,ordinal:String(row[0]),edition:m.release,pack,origin};
    const item={row,position:rec.penalties.indexOf(row)+1},provider={state:st,ccn};
    const rend=v.nursingPenaltyDateContextLink(provider,m,["penalties",field],item,ref,{return:origin});
    emitted(rend,{...identity,date_field:field,date_ref:ref},item);
    const flattened=all.filter(z=>z.f==="penalties"&&z.k===field&&((fiscalDate(z.d)?z.d:"undated")===ref));
    assert.equal(v.nursingPenaltyDateContext(rec.penalties,row,field,ref).nursing_context_page,1+Math.floor(flattened.findIndex(z=>z.row===row)/25));
    assert.equal(v.nursingPenaltyDateContextLink(provider,m,["penalties",field],item,known?"undated":"1900-01-01",{return:origin}),null);
    dateActions++;wrongDateRefs++;
    const order=known?dated:undated;
    const q={ccn,state:st,ordinal:String(row[0]),edition:m.release,pack,date_field:field,date_ref:ref,chronology:"1",...(!known?{nc_mode:"undated"}:{})};
    for(const opt of [{},{nc_axis:axis},known?{nc_axis:axis,nc_from:d,nc_to:d}:{nc_axis:axis,nc_mode:"undated"}]){
     const {ccn:qc,state:qs,ordinal:qo,edition:qe,pack:qp,...scope}={...q,...opt};
     const p=emitted(v.nursingPenaltyEvidenceAction(provider,item,m,origin,scope),{...identity,...scope},item);
     chronologyActions++;
     const items=order.filter(x=>(!opt.nc_axis||akey(x.f,x.k)===opt.nc_axis)&&(!opt.nc_from||x.d>=opt.nc_from)&&(!opt.nc_to||x.d<=opt.nc_to));
     const i=items.findIndex(x=>x.row===row&&x.f==="penalties"&&x.k===field);assert(i>=0);
     const page=1+Math.floor(i/25),got=v.nursingPenaltyChronologyReturn(rec,row,p);assert(got&&got.nc_page===page);
     if(page>1)pastFirst++;if(page>maxPage){maxPage=page;maxWitness={ccn,state:st,ordinal:row[0],field,ref,page};}
     assert.equal(got.nc_axis,opt.nc_axis||"");assert.equal(got.nc_focus,String(row[0])+":"+field);evaluated++;
    }
    const wrongAxis=v.nursingPenaltyQuery(new URLSearchParams({...q,nc_axis:"survey_dates:survey_date"}));
    assert(wrongAxis&&!v.nursingPenaltyChronologyReturn(rec,row,wrongAxis));refused++;
    const wrongMode=v.nursingPenaltyQuery(new URLSearchParams({...q,nc_mode:known?"undated":""}));
    assert(wrongMode&&!v.nursingPenaltyChronologyReturn(rec,row,wrongMode));refused++;
   }
  }
 }
}
assert.equal(providers.size,0);assert.equal(rows,15007);assert.equal(matched,6725);assert.equal(evaluated,90042);assert.equal(refused,60028);
assert.equal(chronologyActions,90042);assert.equal(dateActions,30014);assert.equal(wrongDateRefs,30014);
console.log(JSON.stringify({matched,rows,blank,evaluated,refused,maxPage,pastFirst,maxWitness,shards:Object.keys(m.shards).length,chronologyActions,dateActions,wrongDateRefs,checkedJSSHA:sha(j)}));
