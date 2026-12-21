const BASE="ef128332ac8251285d0ace7899b38260565b7688";
function transform(s){
const a=' const pairs=new Map(matches.filter(s=>s.bin_bbl).map(s=>[s.bin_bbl,s]));\n for(const [pair,site] of pairs){\n  for(const family of ["FS-094","FS-095","FS-183","FS-185","FS-186","FS-191","FS-192","FS-193"]){';
const b=' const pairs=new Map(matches.filter(s=>s.bin_bbl).map(s=>[s.bin_bbl,s]));\n for(const [pair,site] of pairs){\n  const checked=Boolean(site.records["FS-188"]?.length===1&&site.records["FS-189"]?.length===1);\n  result.push({...base,reference:pair,href:waterRoute({site:site.row}),source:"FS-182 · NYC care sites",period:d.sources["FS-182"].rows_updated_utc,metric:pair+" · Independent city building/lot check",value:checked?"City building and tax lot match":null,state:checked?"retained":"not_reported",unit:"source status",association:"City building and tax lot evidence only. This does not verify the hospital occupies, owns or operates the property."});\n  for(const family of ["FS-094","FS-095","FS-183","FS-185","FS-186","FS-188","FS-189","FS-190","FS-191","FS-192","FS-193"]){\n   if(["FS-188","FS-189","FS-190"].includes(family)&&!checked)continue;';
const c='   result.push({...row,metric:pair+" · "+waterFamilies[family]+" (rows)",value:records.length});';
const d='   const propertyScope=["FS-188","FS-189","FS-190"].includes(family)?buildingScopes[family]+" "+association:association;\n   result.push({...row,association:propertyScope,metric:pair+" · "+waterFamilies[family]+" (rows)",value:records.length});';
if(s.split(a).length!==2||s.split(c).length!==2)throw Error('anchor mismatch');
return s.replace(a,()=>b).replace(c,()=>d);
}
const {chromium}=require(process.env.PLAYWRIGHT_MODULE);
const assert=require('node:assert/strict'),{createHash}=require('node:crypto');
const pins={"product/client.css":"6ec2c98a0454dfa35c7701c5da40596e30de67ce","product/index.html":"e6b60822a3cafd31618aa26fa80232f0b3fc1b66","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0","product/product.js":"d7475dc2c37232660296168ac697bcc71e4b07b2"};
const raw='https://raw.githubusercontent.com/JeremyHennessy/FacilitySignal/'+BASE+'/',live='https://jeremyhennessy.github.io/FacilitySignal/', origin='http://localhost:8120/FacilitySignal/';
const sha=b=>createHash('sha256').update(b).digest('hex'), git=b=>createHash('sha1').update('blob '+b.length+'\0').update(b).digest('hex');
const cache=new Map(),get=u=>{if(!cache.has(u))cache.set(u,(async()=>{const r=await fetch(u,{signal:AbortSignal.timeout(25000)});return {status:r.status,body:Buffer.from(await r.arrayBuffer())}})());return cache.get(u)};
function csv(s){let out=[],row=[],v='',q=false;for(let i=0;i<s.length;i++){const c=s[i];if(c==='"'){if(q&&s[i+1]==='"'){v+=c;i++}else q=!q}else if(!q&&c===','){row.push(v);v=''}else if(!q&&c==='\n'){row.push(v.replace(/\r$/,''));out.push(row);row=[];v=''}else if(!q&&c==='\r'&&s[i+1]==='\n'){}else v+=c}assert(!q&&!row.length&&!v);return out}
(async()=>{
const assets={};for(const [p,pin] of Object.entries(pins)){const o=await get(raw+p);assert.equal(o.status,200);assert.equal(git(o.body),pin);assets[p]=o.body;}
const js='product/product.js',html='product/index.html';
const newJs=Buffer.from(transform(assets[js].toString())),newHtml=Buffer.from(assets[html].toString().replace('product.js?v='+sha(assets[js]).slice(0,16),'product.js?v='+sha(newJs).slice(0,16)));
assert(!newHtml.equals(assets[html]));new(require('node:vm').Script)(newJs.toString());
console.log('RESULT_PINS '+JSON.stringify({stamp:sha(newJs).slice(0,16),js:git(newJs),html:git(newHtml)}));

const wpath='web/nyc-property-refresh/evidence.json';
const water=await get(live+wpath), d=JSON.parse(water.body), srcPin='02a8d34a68d6fda12e92fd944c34364440a45d00046897bb6b7f402742427c5b';
assert.equal(water.status,200);assert.equal(sha(water.body),srcPin);
const wp=s=>Object.fromEntries(d.columns['FS-182'].map((c,i)=>[c,s[i]]));
const allowed=d.sites.map(wp).filter(s=>s.bin_bbl&&s.address_candidates.some(x=>x[0]==='hospital')&&d.properties[s.bin_bbl]?.['FS-188']?.length===1&&d.properties[s.bin_bbl]?.['FS-190']?.length>0&&d.parcels[s.bin_bbl.split('/')[1]]?.length===1);
assert(allowed.length);
const site=allowed[0], id=site.address_candidates.find(x=>x[0]==='hospital')[1], pair=site.bin_bbl;
const hp=await get(live+'web/public-directory/hospital.json');assert.equal(sha(hp.body),'222096b1bf7cfbfcb37c4c6375d6ba686c6e3ccdd7af47c542bfb91ad34d621a');
assert.equal(JSON.parse(hp.body).records.filter(r=>r.ccn===id&&r.state==='NY').length,1);
const expected={'FS-188':d.properties[pair]['FS-188'].length,'FS-189':d.parcels[pair.split('/')[1]].length,'FS-190':d.properties[pair]['FS-190'].length};
const labels={'FS-188':'Building and lot verification','FS-189':'Tax lot and flood map history','FS-190':'Energy, water and reported hospital resources'};
const addr=origin+'product/?utm_source=fixture#hospital-brief?source=hospital&state=NY&ccn='+id;
const browser=await chromium.launch({executablePath:process.env.BROWSER_EXECUTABLE,headless:true});
const checked=[];
try{
for(const width of [360,390,768,1024,1440,1920,2560,3440]){
 const bad=width===360;
 const ctx=await browser.newContext({viewport:{width,height:900}});const page=await ctx.newPage();const errs=[]; page.on('pageerror',e=>errs.push(e.message));
 await ctx.route(origin+'**',async route=>{
 const p=new URL(route.request().url()).pathname.slice('/FacilitySignal/'.length);const n=p==='product/'?html:p;
 const local=n===js?newJs:n===html?newHtml:assets[n];
 if(local)return route.fulfill({status:200,contentType:n.endsWith('.css')?'text/css':n.endsWith('.js')?'text/javascript':'text/html',body:local});
 if(bad&&n===wpath)return route.fulfill({status:503,body:'fixture only'});
 const response=await get(live+n);return route.fulfill({status:response.status,contentType:n.endsWith('.json')?'application/json':'application/octet-stream',body:response.body});
 });
 await page.goto(addr);const rows=page.locator('#hospital-brief-nyc-address-candidates');await rows.waitFor({timeout:60000});
 if(bad){
 assert.equal(await rows.getByText('Edition unavailable').count(),1);
 assert.equal(await rows.getByText('Independent city building/lot check',{exact:false}).count(),0);
 }else{
 assert.equal(await rows.getByText(pair+' · Independent city building/lot check',{exact:true}).count(),1);
 for(const [key,n] of Object.entries(expected)){
 const row=rows.getByRole('row').filter({hasText:pair+' · '+labels[key]+' (rows)'});
 assert.equal(await row.count(),1);
 assert.equal(await row.locator('td').nth(1).innerText(),n.toLocaleString('en-US'));
 const href=await row.locator('a').getAttribute('href');
 assert(href.includes('family='+key)&&href.includes('site='),href);
 }
 if(width===390||width===1440){
 const ds=page.waitForEvent('download');await page.getByRole('button',{name:'Download hospital evidence brief CSV'}).click();
 const dl=await ds;let bs='';for await (const c of await dl.createReadStream())bs+=c.toString();
 const rs=csv(bs),h=rs[0];for(const [key,n] of Object.entries(expected)){
 const rec=rs.slice(1).find(row=>row[6]===pair+' · '+labels[key]+' (rows)');
 assert.equal(rec[7],String(n));assert.equal(rec[12],srcPin);assert.equal(rec[14],pair);assert(rec[11].startsWith(key+' · '));assert(rec[13].includes('Street and ZIP match only'));
 }
 const first=rows.getByRole('row').filter({hasText:pair+' · '+labels['FS-190']+' (rows)'}).locator('a');
 await first.click();
 await page.getByText('Energy, water and reported hospital resources',{exact:false}).first().waitFor();
 assert(page.url().includes('family=FS-190'));
 await page.goBack();await rows.waitFor();
 }}
 const overflow=await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth+1);assert(!overflow,'overflow at '+width);
 assert.deepEqual(errs,[]);
 if(width===390){
 const b=await page.locator('#hospital-brief-nyc-address-candidates').screenshot({type:'jpeg',quality:42,timeout:10000});
 const p=b.toString('base64');for(let i=0;i<p.length;i+=1400)console.log('PX '+p.slice(i,i+1400)+' END');
 }
 checked.push(width);await ctx.close();
}
console.log('VERIFIED '+JSON.stringify({id,pair,site:site.row,expected,checked,fixture503:360}));
}finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
