
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert=require('node:assert/strict'),{createHash}=require('node:crypto');
const ref="48e4df7c86dbd6b7d67321d00e1a9d4d82c07bea", pins={"product/index.html":"8704c86899e3a4ea303349bb105e1b7909222473","product/product.js":"e94c36d0c45f0240b7c7b84fab0bbf826965d13e","product/client.css":"ff33e9ef7ff978d8e445a7191137f0c66f81f95d","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0"};
const base='http://localhost:8120/FacilitySignal/', raw='https://raw.githubusercontent.com/JeremyHennessy/FacilitySignal/'+ref+'/', live='https://jeremyhennessy.github.io/FacilitySignal/';
const sha=b=>createHash('sha256').update(b).digest('hex'), git=b=>createHash('sha1').update(Buffer.from('blob '+b.length+'\0')).update(b).digest('hex');
const root="web/cms-qcor-extension/", manifestSha="4f056c74aee5d710400dda02cff06c3350f48fa571c883431c9249439d09afe5";
const cached=new Map(), file=(u)=>{if(!cached.has(u))cached.set(u,(async()=>{const r=await fetch(u,{signal:AbortSignal.timeout(20000)});return {status:r.status,body:Buffer.from(await r.arrayBuffer())}})());return cached.get(u)};
function parse(s){let out=[],row=[],v='',inQ=false;for(let i=0;i<s.length;i++){const c=s[i];if(c==='"'){if(inQ&&s[i+1]==='"'){v+='"';i++}else inQ=!inQ}else if(!inQ&&c===','){row.push(v);v=''}else if(!inQ&&c==='\n'){row.push(v.replace(/\r$/,''));out.push(row);row=[];v=''}else if(!inQ&&c==='\r'&&s[i+1]==='\n'){}else v+=c}assert(!inQ&&row.length===0&&!v);return out}
const fs=require("node:fs");
const rows=[
 ["FS-027","191856","34245B-H1","2026-08-26",279,3],
 ["FS-024","019801","BHEW11","2013-05-01",2,6],
 ["FS-026","013401","GS0K11","2023-03-01",2,5],
 ["FS-028","05X0010073","341FC4-H1","2026-02-03",100,4],
 ["FS-029","16L008","31CC84-H1","2026-08-13",791,3],
 ["FS-030","234509","4EQS-H2","2026-03-23",352,2],
];
const names={memo:"Memo (not a deficiency citation)",nonmemo_tag:"Non-memo tag row (tag text not retained)"};
const pathHash=(p)=>"#additional-regulatory?"+new URLSearchParams(p);
const clean=(link)=>{const u=new URL(link);assert.equal(u.origin,"https://jeremyhennessy.github.io");assert.equal(u.pathname,"/FacilitySignal/product/");assert.equal(u.search,"");assert.ok(u.hash.startsWith("#additional-regulatory?"));return new URLSearchParams(u.hash.split("?")[1]);};
const header=["source_id","source_sha256","source_capture","source_ccn","source_state","source_ordinal","survey_event_id","survey_date","retained_record_kind","exact_group_url","use_limit"];
(async()=>{
 const assets={};let html;
 for(const [p,id] of Object.entries(pins)){const x=await file(raw+p);assert.equal(x.status,200,p);assert.equal(git(x.body),id,p);assets[p]=sha(x.body);if(p==="product/index.html")html=x.body.toString("utf8")}
 assert.equal(assets["product/product.js"],"82334820fddbdbf6a893a21524294f8a641d99e036ab7c65c6fb5cc7e0aef757");
 assert.equal(assets["product/index.html"],"7b49704bc814dfa6158ceec410ac7faa3120d36d7fde2ec72b4f7124b4fd8d66");
 for(const v of ["client.css","product.css","product.js"])assert.ok(html.includes(v+"?v="+assets["product/"+v].slice(0,16)));
 const d=await file(live+root+"manifest.json");assert.equal(d.status,200);assert.equal(sha(d.body),manifestSha);
 const m=JSON.parse(d.body),cases=[];
 for(const [sid,ccn,survey_id,survey_day,start,count] of rows){
  const bucket=sid+"-"+String([...ccn].reduce((t,k)=>t+k.charCodeAt(0),0)%32).padStart(2,"0"), path=root+"shards/"+bucket+".json", c=await file(live+path);
  assert.equal(c.status,200);assert.equal(sha(c.body),m.shards[bucket].sha256);
  const source=m.sources[sid],rec=JSON.parse(c.body).records[ccn];assert.deepEqual(rec.directory_candidates,[]);
  const group=rec.rows.filter(r=>r[1]===survey_id&&r[2]===survey_day);
  assert.deepEqual(group.map(r=>r[0]),Array.from({length:count},(_,i)=>start+i));
  cases.push({sid,ccn,survey_id,survey_day,survey_pin:source.source_sha256,group,path,stamp:source.source_capture});
 }
 const b=await chromium.launch({headless:true,executablePath:process.env.BROWSER_EXECUTABLE,chromiumSandbox:true});const results=[];
 try {
 for(const width of [390,768,1024,1440,1920,2560,3440]){
  const ctx=await b.newContext({viewport:{width,height:950},acceptDownloads:true,serviceWorkers:"block"});
  try{
   const p=await ctx.newPage(), errors=[], failures=[];let forced=null;
   p.on("pageerror",e=>errors.push(String(e)));
   await ctx.route("**/*",async r=>{const u=new URL(r.request().url()),p=u.pathname.replace(/^\/FacilitySignal\//,"").replace(/^product\/$/,"product/index.html");
    if(u.origin!=="http://localhost:8120"||!u.pathname.startsWith("/FacilitySignal/")||(!pins[p]&&!p.startsWith("web/"))){await r.abort();return}
    try{if(p===forced){await r.fulfill({status:503,body:"Public test fixture unavailable"});return}
      const x=await file((pins[p]?raw:live)+p);if(x.status!==200)failures.push([p,x.status]);await r.fulfill({status:x.status,body:x.body,contentType:p.endsWith(".js")?"application/javascript":p.endsWith(".css")?"text/css":p.endsWith(".json")?"application/json":"text/html"});
    }catch(e){failures.push([p,String(e)]);await r.abort()}
   });
   const go=(params)=>p.goto(base+"product/?utm_source=observation_replay"+pathHash(params));
   async function dl(label){const w=p.waitForEvent("download",{timeout:10000});await p.getByRole("button",{name:label,exact:true}).click();return parse(fs.readFileSync(await (await w).path(),"utf8"))}
   const groupPane=p.locator("#survey-row-list tbody tr"), exact=p.locator("#exact-historical-survey-row tbody tr");
   function compare(line,k,r,withLink){
    const id={sid:k.sid,browse:"surveys",ccn:k.ccn,survey_id:r[1],survey_day:r[2],survey_pin:k.survey_pin};
    assert.deepEqual(line.slice(0,9),[k.sid,k.survey_pin,k.stamp,k.ccn,"",String(r[0]),r[1],r[2],r[3]]);
    const groupRef=clean(line[9]);assert.deepEqual(Object.fromEntries(groupRef),id);
    assert.match(line[10],/No current compliance/);
    if(withLink)assert.deepEqual(Object.fromEntries(clean(line[11])),{...id,survey_row:String(r[0])});
   }
   let linkRows=0;
   for(const [i,k] of cases.entries()){
    const {sid,ccn,survey_id,survey_day,survey_pin,group}=k, params={sid,browse:"surveys",ccn,survey_id,survey_day,survey_pin};
    const filters=i===0?{contains:ccn,from:survey_day,to:survey_day,kind:"mixed"}:{};
    await go({...params,...filters});await groupPane.first().waitFor({timeout:24000});assert.equal(await groupPane.count(),group.length);
    const raw=await dl("Export this survey group (CSV)");
    const linked=await dl("Export group with observation links");assert.equal(raw.length,group.length+1);
    // Validate existing header against immutable manifest field names, not presentation labels.
    const expected=["source_id","source_sha256","source_capture","source_ccn","source_state",...m.sources[sid].fields,"exact_group_url","use_limit"];
    assert.deepEqual(raw.shift(),expected);assert.deepEqual(linked.shift(),[...expected,"exact_observation_url"]);
    assert.equal(linked.length,group.length);
    for(const [j,r] of group.entries()){compare(raw[j],k,r,false);compare(linked[j],k,r,true);assert.deepEqual(linked[j].slice(0,-1),raw[j])}
    const ix=Math.min(i,group.length-1),row=group[ix],ordinal=String(row[0]);
    const action=groupPane.getByRole("link",{name:"Open historical survey observation "+ordinal,exact:true});
    await action.focus();await action.press("Enter");
    await exact.first().waitFor({timeout:16000});assert.equal(await exact.count(),1);
    assert.deepEqual(await exact.locator("td").allTextContents(),[ordinal,row[1],row[2],names[row[3]]]);
    const single=await dl("Export this survey observation (CSV)");assert.equal(single.length,2);assert.deepEqual(single[1],linked[ix]);
    await p.goBack();await groupPane.first().waitFor();assert.equal(new URLSearchParams(new URL(p.url()).hash.split("?")[1]).get("contains"),filters.contains??null);
    await p.goForward();await exact.first().waitFor();await p.reload();await exact.first().waitFor();
    await p.getByRole("link",{name:"Back to this survey group",exact:true}).click();await groupPane.first().waitFor();
    assert.equal(await exact.count(),0);assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
    linkRows+=group.length;
   }
   const {sid,ccn,survey_id,survey_day,survey_pin,path,group}=cases[0],exactBase={sid,browse:"surveys",ccn,survey_id,survey_day,survey_pin,survey_row:String(group[0][0])};
   await go({...exactBase,survey_row:String(group.at(-1)[0]+1)});await p.getByText("No exact observation matched this identifier, event, date, edition and source row. No substitute was opened.").waitFor();assert.equal(await exact.count(),0);
   await go({...exactBase,survey_pin:"0".repeat(64)});await p.getByRole("heading",{name:"Survey link unavailable"}).waitFor();assert.equal(await exact.count(),0);
   await p.goto(base+"product/"+pathHash(exactBase)+"&survey_row="+exactBase.survey_row);await p.getByRole("heading",{name:"Survey link unavailable"}).waitFor();
   await go({sid,survey_row:exactBase.survey_row});await p.getByRole("heading",{name:"Survey link unavailable"}).waitFor();
   forced=path;await go(exactBase);await p.reload();await p.getByText("This survey observation could not be verified. No substitute shown.").waitFor();assert.equal(await p.getByRole("button",{name:"Export this survey observation (CSV)",exact:true}).count(),0);
   assert.deepEqual(errors,[]);assert.deepEqual(failures,[]);
   const line={width,families:cases.length,linkedRows:linkRows,sourceOnly:true,history:true,reload:true,keyboard:true,refused:5};results.push(line);console.log(JSON.stringify(line));
  }finally{await ctx.close()}
 }
 console.log(JSON.stringify({results,assets,chrome:b.version(),manifestSha,groups:cases.map(k=>({sid:k.sid,ccn:k.ccn,event:k.survey_id,day:k.survey_day,count:k.group.length,ordinals:k.group.map(r=>r[0])}))}));
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
