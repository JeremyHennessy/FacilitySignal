
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert=require('node:assert/strict'),{createHash}=require('node:crypto');
const ref="f931027710fd491eba95809b7e04a07434636872", pins={"product/index.html":"e02a07a319c520a03ca881c2e2016b3d4932f9ec","product/product.js":"e4c4fd5d194cbc66ae1b4b04580d0f41e0e637a8","product/client.css":"ff33e9ef7ff978d8e445a7191137f0c66f81f95d","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0"};
const base='http://localhost:8120/FacilitySignal/', raw='https://raw.githubusercontent.com/JeremyHennessy/FacilitySignal/'+ref+'/', live='https://jeremyhennessy.github.io/FacilitySignal/';
const sha=b=>createHash('sha256').update(b).digest('hex'), git=b=>createHash('sha1').update(Buffer.from('blob '+b.length+'\0')).update(b).digest('hex');
const em='web/cms-qcor-emtala/', manifestSha='3f031da1b74a89b68b8c234f8833fe80f9010e4ed21cc60d96f2288778757713';
const cached=new Map(), file=(u)=>{if(!cached.has(u))cached.set(u,(async()=>{const r=await fetch(u,{signal:AbortSignal.timeout(20000)});return {status:r.status,body:Buffer.from(await r.arrayBuffer())}})());return cached.get(u)};
function parse(s){let out=[],row=[],v='',inQ=false;for(let i=0;i<s.length;i++){const c=s[i];if(c==='"'){if(inQ&&s[i+1]==='"'){v+='"';i++}else inQ=!inQ}else if(!inQ&&c===','){row.push(v);v=''}else if(!inQ&&c==='\n'){row.push(v.replace(/\r$/,''));out.push(row);row=[];v=''}else if(!inQ&&c==='\r'&&s[i+1]==='\n'){}else v+=c}assert(!inQ&&row.length===0&&!v);return out}


const affiliationPath='web/nursing-chain-evidence.json', affiliationPin='93c9c581f78511e79a22255524c14f2b34a62545598a8633eea6bb6efab22322';
const rawSets=[
 {kind:'hospital', pin:'48691c4574b372eed3dd50b17b75b04cbeb48b4c1e03f4789d57c4ce8554e3d5', amount:'b4aa66f4d1d3022a2edef36ef2c971ca6b5f042f04166fd405e9b59f3faf11d4', third:'6a4aacb73dfd4fb9e1e4c7036869fc4e56b7981206c2ab7bafc38a98993a1b36', key:'817892', peer:'VA', measure:'salaries', index:5, cap:'hospital', projection:'cms-hospital-fy2024/property-periods.json', rp:'cms-qcor-hospital', countFields:['hospital_tag_rows','hospital_memo_rows']},
 {kind:'nursing', pin:'fb710c1ad8d8bdc94f0d42717c91b2a5ad7285bcb1cb6e2de9055faf5de3035f', amount:'f3d7547a84713553d25f863c07eb4e00ac8561d8e84a69b83c1762794ca4ffc7',key:'1421179', peer:'VA', measure:'plant', index:2, cap:'snf', projection:'cms-snf-expenses/statement.json', rp:'cms-nursing-regulatory', countFields:['nursing_health_citation_rows','nursing_fire_citation_rows']}
];
async function source(p,hash){
 const a=await file(live+'web/'+p);assert.equal(a.status,200,p); if(hash)assert.equal(sha(a.body),hash,p);return JSON.parse(a.body);
}
async function fixture(f){
 const roster=(await source('hcris-capacity/'+f.cap+'.json',f.pin)).records, amounts=(await source(f.projection,f.amount)).records;
 const by=new Map(amounts.map(x=>[x[0][0],x]));
 const home=roster.find(r=>r.report_key===f.key);assert(home);
 const mf=await source(f.rp+'/manifest.json',f.rp==='cms-qcor-hospital'?'abf49ff108e06e7444fe8184d7137586866ee6e8f75e9a91a8f418a8cdfb149d':'509b708992019d429e4006c91a63e8e535715d1020a72a686b65cbcecdb2d948'); 
 const shard=r=>r.state+'-'+([...r.ccn].reduce((sum,x)=>sum+x.charCodeAt(0),0)%8);
 const count=async r=>{
  const key=shard(r),path=f.rp+'/shards/'+key+'.json', x=(await source(path,mf.shards[key].sha256)).records[r.ccn];
  if(!x)return null;
  const date=s=>typeof s==='string'&&/^\d{4}-\d\d-\d\d$/.test(s)&&s>=r.period_begin&&s<=r.period_end;
  const rows=f.kind==='hospital'?x.rows.filter(y=>date(y[2])):[...x.health_citations.filter(y=>date(y[0])),...x.fire_citations.filter(y=>date(y[0]))];
  if(f.kind==='hospital')assert.deepEqual(x.directory_sources,['hospital']);
  if(!rows.length)return null;
  const nums=f.kind==='hospital'?[rows.filter(y=>y[7]!=='memo').length,rows.filter(y=>y[7]==='memo').length]:[x.health_citations.filter(y=>date(y[0])).length,x.fire_citations.filter(y=>date(y[0])).length];
  return {...r,nums,path:'web/'+path,latest:rows.map(y=>f.kind==='hospital'?y[2]:y[0]).sort().at(-1)};
 };
 const candidates=roster.filter(r=>r.state!==home.state&&r.period_begin===home.period_begin&&r.period_end===home.period_end&&by.has(r.report_key));
 candidates.sort((a,b)=>(a.state===f.peer?-1:0)-(b.state===f.peer?-1:0)||a.state.localeCompare(b.state));
 const testedHome=await count(home);assert(testedHome);
 let peer=null;
 for(const c of candidates.slice(0,70)){peer=await count(c);if(peer)break;}
 assert(peer,'first seventy eligible peers must contain a positive source-backed row');
 const observations=[testedHome,peer].map(r=>{const d=by.get(r.report_key);assert(d);assert.deepEqual(d[0],[r.report_key,r.ccn,r.state,r.period_begin,r.period_end]);const k=d[1][f.index],withheld=f.kind==='nursing'&&(d[2]&(1<<f.index))!==0;return {...r,amount:withheld||k===null?'':String(Number(k)),amountState:withheld?'split_category_withheld':k===null?'not_reported':Number(k)===0?'reported_zero':Number(k)>0?'reported_positive':'reported_negative'}});
 return {...f,observations,ed:[f.pin,f.amount,f.third].filter(Boolean).join('.'),refs:observations.map(v=>v.state+':'+v.ccn+':'+v.report_key)};
}
(async()=>{
 const digests={};for(const [p,h] of Object.entries(pins)){const a=await file(raw+p);assert.equal(a.status,200);assert.equal(git(a.body),h);digests[p]=sha(a.body);const l=await file(live+p);assert.equal(l.status,200);console.log(JSON.stringify({asset:p,candidate:h,sha256:digests[p],live:git(l.body)}));}
 const html=(await file(raw+'product/index.html')).body.toString('utf8');
 for(const asset of ['client.css','product.css','product.js'])assert(html.includes(asset+'?v='+digests['product/'+asset].slice(0,16)));
 const chain=await source(affiliationPath.slice(4),affiliationPin),groups=new Map(chain.groups.map(g=>[g[0],g[1]])),byAff=new Map(chain.members.map(([ccn,state,id])=>[state+':'+ccn,id]));
 assert.equal(chain.members.length,14686);assert.equal(groups.size,612);assert.equal(byAff.size,14686);assert.equal(chain.release,'2026-10-28');assert.equal(chain.members.filter(m=>m[2]!==null).length,10227);
 const fixtures=await Promise.all(rawSets.map(fixture));
 const snf=await source('hcris-capacity/snf.json',rawSets[1].pin);
 const local=snf.records.find(r=>r.ccn==='495096'&&r.state==='VA'&&r.report_key==='1404701');assert(local);
 const peers=snf.records.filter(r=>r.ccn!==local.ccn&&r.period_begin===local.period_begin&&r.period_end===local.period_end&&byAff.get(r.state+':'+r.ccn)===null);
 const nulls=[local,peers.find(r=>r.state==='VA'&&r.ccn==='495395')||peers.find(r=>r.state==='VA')||peers[0]];
 for(const row of nulls){assert(row,'exact-date unassigned peer');assert.equal(byAff.get(row.state+':'+row.ccn),null);}const b=await chromium.launch({executablePath:process.env.BROWSER_EXECUTABLE,chromiumSandbox:true});
 try{
 for(const width of [390,768,1024,1440,1920,2560,3440])for(const f of fixtures){
  const context=await b.newContext({viewport:{width,height:900},acceptDownloads:true});let fail='';
  try{
   const p=await context.newPage(),errors=[];p.on('pageerror',e=>errors.push(String(e)));
   await context.route('**/*',async route=>{
    const u=new URL(route.request().url()),path=u.pathname.replace(/^\/FacilitySignal\//,'').replace(/^product\/$/,'product/index.html');
    if(u.origin!=='http://localhost:8120'||!u.pathname.startsWith('/FacilitySignal/')||(!pins[path]&&!path.startsWith('web/'))){await route.abort();return}
    try{const a=path===fail?{status:503,body:Buffer.from('Injected failure')}:await file((pins[path]?raw:live)+path);await route.fulfill({status:a.status,body:a.body,contentType:path.endsWith('.js')?'application/javascript':path.endsWith('.css')?'text/css':path.endsWith('.json')?'application/json':'text/html'});}
    catch{await route.abort();}
   });
   const hash=(refs=f.refs)=>'#fiscal-evidence?'+new URLSearchParams({source:f.kind,edition:f.ed,reports:refs.join('|')});
   const ready=s=>p.locator('main[data-ready="'+s+'"]').waitFor({state:'visible',timeout:20000});
   const sec=p.locator('#public-fiscal-evidence-brief'), input=sec.getByRole('combobox');
   const run=async (off,affUnavailable=false)=>{
    await ready('fiscal-evidence');
    if(f.kind==='nursing')await p.locator('#public-fiscal-evidence-brief[data-affiliation="'+(affUnavailable?'unavailable':'verified')+'"]').waitFor({timeout:20000});
    await input.selectOption(f.measure,{timeout:20000});
    const event=p.waitForEvent('download');await sec.getByRole('button',{name:'Download evidence brief CSV',exact:true}).click();
    const rows=parse(require('node:fs').readFileSync(await (await event).path(),'utf8')), names=rows.shift();assert.equal(rows.length,2);
    const values=rows.map(row=>Object.fromEntries(names.map((n,i)=>[n,row[i]])));
    for(const [i,v] of values.entries()){
     const a=f.observations[i];for(const [k,val] of Object.entries({state:a.state,ccn:a.ccn,report_key:a.report_key,period_begin:a.period_begin,period_end:a.period_end,measure_id:f.measure,amount_usd:a.amount,amount_state:a.amountState,regulatory_coverage:i===off?'unavailable':'rows_in_period',latest_regulatory_source_date:i===off?'':a.latest}))assert.equal(v[k],val,k);
     for(let j=0;j<a.nums.length;j++)assert.equal(v[f.countFields[j]],i===off?'':String(a.nums[j]));
     if(i===off)assert.equal(v.latest_exact_source_row_url,'');else{
      const u=new URL(v.latest_exact_source_row_url);assert.equal(u.search,'');const args=new URLSearchParams(u.hash.split('?')[1]);assert.equal(args.get('state'),a.state);assert.equal(args.get('ccn'),a.ccn);assert.equal(args.get('fiscal_report'),a.report_key);assert.equal(args.get('fiscal_return'),hash());
     }
     const comp=new URL(v.exact_comparison_url);assert.equal(comp.search,'');assert.equal(comp.hash,hash());
     if(f.kind==='hospital')assert(!Object.hasOwn(v,'affiliation_status'));
     else {
      const id=byAff.get(a.state+':'+a.ccn);assert(id);
      for(const [key,value] of Object.entries(affUnavailable?{affiliation_status:'source_unavailable',affiliation_directory_edition:'',affiliation_projection_sha256:'',cms_reported_group_id:'',cms_reported_group_label:'',group_chronology_url:''}:{affiliation_status:'reported',affiliation_directory_edition:chain.release,affiliation_projection_sha256:affiliationPin,cms_reported_group_id:id,cms_reported_group_label:groups.get(id)}))assert.equal(v[key],value,key);
      if(!affUnavailable){const link=new URL(v.group_chronology_url), [view,query]=link.hash.split('?'), q=new URLSearchParams(query);assert.equal(link.search,'');assert.equal(view,'#organizations');for(const [key,value] of Object.entries({id,state:a.state,regulatory:'1',orgdates:'1',od_axis:'health_citations:survey_date',od_from:a.period_begin,od_to:a.period_end}))assert.equal(q.get(key),value);}
      assert.match(v.affiliation_limit,/Not ownership or historical affiliation/);
     }
    }
    return values;
   };
   await p.goto(base+'product/'+(width===390?'?utm_source=qa_cross_state':'')+hash());
   const vals=await run(-1);
   if(width===390||width===1440){
    await p.goto(vals[1].latest_exact_source_row_url);await ready(f.kind==='hospital'?'hospital-finding':'nursing-finding');
    await p.goBack();await run(-1);
    fail=f.observations[1].path;await p.reload();await run(1);
    fail='';
    if(f.kind==='nursing'){
     await p.goto(vals[1].group_chronology_url);await ready('organizations');
     assert.match(await p.locator('main').innerText(),new RegExp(vals[1].cms_reported_group_label,'i'));
     await p.goBack();await run(-1);
     fail=affiliationPath;await p.reload();await run(-1,true);
     assert.match(await sec.innerText(),/Affiliation source unavailable/);
     fail='';
     await p.goto(base+'product/'+hash(nulls.map(r=>r.state+':'+r.ccn+':'+r.report_key)));
     await p.locator('#public-fiscal-evidence-brief[data-affiliation="verified"]').waitFor({timeout:20000});await input.selectOption(f.measure);
     const nullEvent=p.waitForEvent('download');await sec.getByRole('button',{name:'Download evidence brief CSV',exact:true}).click();
     const nullRows=parse(require('node:fs').readFileSync(await (await nullEvent).path(),'utf8')), cols=nullRows.shift();
     assert.equal(nullRows.length,2);
     for(const [i,row] of nullRows.entries()){
      const v=Object.fromEntries(cols.map((col,j)=>[col,row[j]]));
      assert.equal(v.ccn,nulls[i].ccn);assert.equal(v.affiliation_status,'not_assigned_in_edition');assert.equal(v.affiliation_directory_edition,chain.release);
      assert.equal(v.affiliation_projection_sha256,affiliationPin);assert.equal(v.group_chronology_url,'');assert.equal(v.cms_reported_group_id,'');
     }
    }
    const wrong=[f.refs[0],f.refs[1].replace(/^[A-Z]{2}:/,f.observations[1].state==='MD'?'NJ:':'MD:')];
    await p.goto(base+'product/'+hash(wrong));await p.getByText(/Exact fiscal provider not found/).waitFor({timeout:20000});
    assert.equal(await sec.count(),0);
   }
   assert.deepEqual(errors,[]);
   console.log(JSON.stringify({kind:f.kind,width,refs:f.refs,reportDates:f.observations.map(x=>[x.period_begin,x.period_end]),amounts:vals.map(x=>[x.amount_usd,x.amount_state]),retained:f.observations.map(x=>x.nums),affiliations:vals.map(x=>[x.cms_reported_group_id,x.cms_reported_group_label]),affiliationDrillAndLossTest:f.kind==='nursing'&&(width===390||width===1440),failureAndWrongStateChecked:width===390||width===1440}));
  }finally{await context.close();}
 }
 }finally{await b.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
