function transform(input){
const anchor='function publicFiscalEvidenceBrief(items,source,financial,regulatory,routeHash,affiliationPromise,selection){';
const extra=String.raw`function hospitalMaintenanceCapacityContext(rows,routeHash){
 const id="maintenance",denominator="available_beds_at_period_end",bp=historicalPins.hospital.payload;
 const limit="Adjusted maintenance and repairs cost for allocation divided by reported available beds at fiscal period end, rounded to the nearest whole US dollar. These are separate fields in the same CMS-2552-10 report. This is not spending per staffed, licensed or occupied bed, a measure of efficiency, or an estimate of current costs.";
 const fmt=v=>v===null?"Not calculable":"$"+v.toLocaleString("en-US");
 const data=rows.map(row=>{
  const {provider:r,report:x}=row,bed=x.measures[denominator];
  const amount=Number.isSafeInteger(row.value)&&row.pin===hospitalFiscalPin.sha?row.value:null;
  const beds=Number.isSafeInteger(bed)&&bed>=0?bed:null;
  const status=amount===null?"amount_unavailable":amount<0?"negative_amount_not_used":beds===null?"bed_count_not_reported":beds===0?"reported_zero_beds":"calculated";
  let ratio=null;
  if(status==="calculated"){const b=BigInt(beds);ratio=Number((2n*BigInt(amount)+b)/(2n*b));}
  return {r,x,amount,beds,status,ratio,coordinate:row.coordinate};
 });
 const labels={amount_unavailable:"Verified cost unavailable",negative_amount_not_used:"Reported negative cost; no quotient",bed_count_not_reported:"Bed count not reported",reported_zero_beds:"Reported zero beds; no quotient",calculated:"Calculated from this report"};
 const cost=({r,x})=>publicAccountingEvidenceHref(r,x,id);
 const report=({r,x})=>route("historical-report",{source:"hospital",state:r.state,ccn:r.ccn,report:x.report_key,return:routeHash});
 const box=panel("Maintenance cost and reported bed capacity",
  node("p","small",limit),
  namedTable("public-hospital-maintenance-capacity-rows","Maintenance cost and capacity by historical report",
   ["Provider","USD per reported bed","Report key","Adjusted cost (USD)","Beds at period end","Calculation status","Evidence"],
   data.map(z=>[providerLink(z.r,routeHash),fmt(z.ratio),z.x.report_key,z.amount===null?"Not established":showHospitalAmount(z.amount),z.beds===null?"Not reported":n(z.beds),labels[z.status],add(node("span"),z.amount!==null?link("Cost source",cost(z)):null,z.amount!==null?node("span",null," · "):null,link("Bed count report",report(z)))])));
 box.id="public-hospital-maintenance-capacity";
 box.append(add(controls(),button("Export maintenance and capacity context",()=>{
  if(!box.isConnected||location.hash!==routeHash)return;
  csv("facilitysignal-hospital-maintenance-capacity.csv",[
   ["cms_form","state","ccn","report_key","period_begin","period_end","measure_id","accounting_coordinate","accounting_projection_sha256","maintenance_usd_as_filed","capacity_field","capacity_projection_sha256","available_beds_at_period_end","usd_per_reported_bed_rounded","calculation_status","exact_accounting_url","exact_cost_report_url","exact_comparison_url","interpretation_limit"],
   ...data.map(z=>["CMS-2552-10",z.r.state,z.r.ccn,z.x.report_key,z.x.period_begin,z.x.period_end,id,z.coordinate,z.amount===null?"":hospitalFiscalPin.sha,z.amount,denominator,bp,z.beds,z.ratio,z.status,z.amount===null?"":publicFiscalAddress(cost(z)),publicFiscalAddress(report(z)),publicFiscalAddress(routeHash),limit])
  ]);
 },"secondary")));
 return box;
}
`;
const end='   add(controls(),download),publicFiscalMeasureDifferences(rows,source,{id,label,routeHash}));';
if(input.split(anchor).length!==2||input.split(end).length!==2)throw Error('baseline mismatch');
return input.replace(anchor,()=>extra+anchor).replace(end,()=>end+'\n  if(hospital&&id==="maintenance")summary.append(hospitalMaintenanceCapacityContext(rows,routeHash));');
}

const {chromium}=require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert=require('node:assert/strict'),{createHash}=require('node:crypto');
const ref="32c16e42ae1173e1c9782669a32fa663fe0adb18",pins={"product/client.css":"6ec2c98a0454dfa35c7701c5da40596e30de67ce","product/index.html":"600b9e37d25ee27bf9c7a54ecfc0d3393b3794fb","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0","product/product.js":"b82de703dfc1e7fe418ab66a31f3f648c92a8b5f"};
const base='http://localhost:8120/FacilitySignal/', raw='https://raw.githubusercontent.com/JeremyHennessy/FacilitySignal/'+ref+'/', live='https://jeremyhennessy.github.io/FacilitySignal/';
const sha=b=>createHash('sha256').update(b).digest('hex'), git=b=>createHash('sha1').update(Buffer.from('blob '+b.length+'\0')).update(b).digest('hex');
const cache=new Map(), file=u=>{if(!cache.has(u))cache.set(u,(async()=>{const r=await fetch(u,{signal:AbortSignal.timeout(20000)});return {status:r.status,body:Buffer.from(await r.arrayBuffer())}})());return cache.get(u)};
function parse(s){let out=[],row=[],v='',inQ=false;for(let i=0;i<s.length;i++){const c=s[i];if(c==='"'){if(inQ&&s[i+1]==='"'){v+='"';i++}else inQ=!inQ}else if(!inQ&&c===','){row.push(v);v=''}else if(!inQ&&c==='\n'){row.push(v.replace(/\r$/,''));out.push(row);row=[];v=''}else if(!inQ&&c==='\r'&&s[i+1]==='\n'){}else v+=c}assert(!inQ&&row.length===0&&!v);return out}
async function get(path,hash){const a=await file(live+path);assert.equal(a.status,200,path);assert.equal(sha(a.body),hash,path);return JSON.parse(a.body)}
(async()=>{
const hn='web/cms-hospital-fy2024/property-periods.json',hs='b4aa66f4d1d3022a2edef36ef2c971ca6b5f042f04166fd405e9b59f3faf11d4';
const hd='6a4aacb73dfd4fb9e1e4c7036869fc4e56b7981206c2ab7bafc38a98993a1b36', hp='48691c4574b372eed3dd50b17b75b04cbeb48b4c1e03f4789d57c4ce8554e3d5';
const cohort=await get('web/hcris-capacity/hospital.json',hp), amounts=await get(hn,hs), dir=await get('web/public-directory/hospital.json','222096b1bf7cfbfcb37c4c6375d6ba686c6e3ccdd7af47c542bfb91ad34d621a');
const matched=amounts.records.map(([ident,v])=>{
 const [report,ccn,st,s,e]=ident;
 const x=cohort.records.find(a=>a.report_key===report), r=dir.records.find(a=>a.state===st&&a.ccn===ccn);
 assert(x&&r); assert.deepEqual([x.ccn,x.state,x.period_begin,x.period_end],[ccn,st,s,e]);
 return {report,ccn,st,s,e,v:v[0]===null?null:Number(v[0]),b:x.measures.available_beds_at_period_end}
});
const groups=new Map();for(const x of matched){const k=x.s+'|'+x.e;if(!groups.has(k))groups.set(k,[]);groups.get(k).push(x);}
const valid=x=>x.v>0&&x.b>0, zero=x=>x.v>=0&&x.b===0, blank=x=>x.v===null, negative=x=>x.v<0&&x.b>0;
const group=[...groups.values()].find(g=>[valid,blank,negative].every(f=>g.some(f)));assert(group);
const picks=[valid,blank,negative].map(f=>group.find(f));assert.equal(new Set(picks.map(x=>x.ccn)).size,3);
const href=(measure='maintenance')=>base+'product/?utm_campaign=qa#fiscal-evidence?'+new URLSearchParams({source:'hospital',edition:[hp,hs,hd].join('.'),reports:picks.map(x=>[x.st,x.ccn,x.report].join(':')).join('|'),brief_measure:measure});
const assets={};for(const [p,h] of Object.entries(pins)){const a=await file(raw+p);assert.equal(a.status,200,p);assert.equal(git(a.body),h,p);assets[p]=a.body;}
const js='product/product.js',html='product/index.html';const candidate=Buffer.from(transform(assets[js].toString()));new(require('node:vm').Script)(candidate.toString());
const newHtml=Buffer.from(assets[html].toString().replace('product.js?v='+sha(assets[js]).slice(0,16),'product.js?v='+sha(candidate).slice(0,16)));
assert(!newHtml.equals(assets[html]));console.log('PINS '+JSON.stringify({js:git(candidate),html:git(newHtml),oldStamp:sha(assets[js]).slice(0,16),stamp:sha(candidate).slice(0,16)}));
assets[js]=candidate;assets[html]=newHtml;
const browser=await chromium.launch({executablePath:process.env.BROWSER_EXECUTABLE,headless:true});
const outputs=[];
try{
for(const width of [360,390,768,1024,1440,1920,2560,3440]){
 const fail=width===360, ctx=await browser.newContext({viewport:{width,height:900},acceptDownloads:true}), page=await ctx.newPage(), errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 await ctx.route(base+'**',async route=>{
 const p=new URL(route.request().url()).pathname.replace('/FacilitySignal/','').replace(/^product\/$/,'product/index.html');
 if(fail&&p===hn)return route.fulfill({status:503,body:'public fixture only'});
 const a=Object.hasOwn(assets,p)?{status:200,body:assets[p]}:p.startsWith('web/')?await file(live+p):{status:404,body:''};
 return route.fulfill({status:a.status,body:a.body,contentType:p.endsWith('.html')?'text/html':p.endsWith('.js')?'text/javascript':p.endsWith('.css')?'text/css':'application/json'});
 });
 await page.goto(href());const panel=page.locator('#public-hospital-maintenance-capacity');await panel.waitFor({timeout:60000});
 const display=await panel.locator('tbody tr').evaluateAll(rs=>rs.map(row=>row.cells[1].innerText.trim()));
 const expected=picks.map(x=>fail||!valid(x)?null:Math.floor(x.v/x.b+.5));
 assert.deepEqual(display,expected.map(x=>x===null?'Not calculable':'$'+x.toLocaleString('en-US')));
 if(fail||width===390||width===1440){
 const next=page.waitForEvent('download');await panel.getByRole('button',{name:'Export maintenance and capacity context'}).click();
 const dd=await next;let s='';for await(const c of await dd.createReadStream())s+=c.toString();const [head,...data]=parse(s);
 assert.equal(data.length,3);
 for(let i=0;i<3;i++){const z=Object.fromEntries(head.map((k,j)=>[k,data[i][j]])),x=picks[i];
 assert.equal(z.ccn,x.ccn);assert.equal(z.report_key,x.report);assert.equal(z.accounting_coordinate,'A line 6 column 7');assert.equal(z.capacity_projection_sha256,hp);
 assert.equal(z.accounting_projection_sha256,fail||x.v===null?'':hs);
 assert.equal(z.cms_form,'CMS-2552-10');assert.equal(z.period_begin,x.s);assert.equal(z.period_end,x.e);
 assert.equal(z.maintenance_usd_as_filed,fail?'':String(x.v??''));assert.equal(z.available_beds_at_period_end,String(x.b??''));assert.equal(z.usd_per_reported_bed_rounded,String(expected[i]??''));
 assert.equal(z.calculation_status,fail?'amount_unavailable':['calculated','amount_unavailable','negative_amount_not_used'][i]);
 for(const key of ['exact_cost_report_url','exact_comparison_url','exact_accounting_url']){
   if(!z[key]){assert.equal(key,'exact_accounting_url');continue}
   assert.equal(new URL(z[key]).search,'');
   if(key!=='exact_comparison_url')assert.equal(new URLSearchParams(new URL(z[key]).hash.split('?')[1]).get('report'),x.report);
 }
 }
 }
 if(width===390){
  await panel.getByRole('link',{name:'Cost source'}).first().click();await page.locator('#content[data-ready="cost-evidence"]').waitFor();await page.goBack();await panel.waitFor();
  await panel.scrollIntoViewIfNeeded();const b=(await page.screenshot({type:'jpeg',quality:39,clip:{x:0,y:0,width,height:580}})).toString('base64');
  for(let i=0;i<b.length;i+=1400)console.log('PX '+b.slice(i,i+1400)+' END');
  await page.goto(href('plant'));await page.locator('#public-fiscal-measure-differences').waitFor();assert.equal(await panel.count(),0);
 }
 assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'overflow '+width);
 assert.deepEqual(errors,[]);outputs.push(width);await ctx.close();
}
console.log('VERIFIED '+JSON.stringify({widths:outputs,picks,fixture503:360,baselineCount:matched.length}));
}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
