const assert=require('node:assert/strict'),fs=require('node:fs'),crypto=require('node:crypto');
const src=fs.readFileSync(process.argv[2],"utf8"),raw=fs.readFileSync(process.argv[3]),d=JSON.parse(raw);
assert.equal(crypto.createHash("sha256").update(src).digest("hex"),"70e7434cc5617fd27d4116370253fe139e90eef748e563d9946ca080b7a6964e");
const slice=(a,b)=>{const i=src.indexOf(a),j=src.indexOf(b,i+1);assert(i>=0&&j>i);return src.slice(i,j)};
const get=name=>{const a=src.indexOf("function "+name+"(");assert(a>=0);return src.slice(a,src.indexOf("\n}",a)+2)};
const {waterPin,waterTowerReview,waterFilters,hospitalPropertyRows}=Function("need",
 slice("const waterPin=","const originalWaterPin=")+slice("const waterFamilies=","const lotLimits=")+slice("function route(","\n")+slice("function waterRoute(","\n")+
 ["waterValues","waterTowerReview","waterFilters","hospitalPropertyRows"].map(get).join("\n")+"; return {waterPin,waterTowerReview,waterFilters,hospitalPropertyRows};"
)(assert.ok);
assert.equal(crypto.createHash('sha256').update(raw).digest('hex'),waterPin.sha);
const cc=d.columns['FS-182'], families=['FS-094','FS-095'];
const sites=d.sites.map(arr=>{
 const obj={...Object.fromEntries(cc.map((k,i)=>[k,arr[i]]))};
 return {...obj,records:d.properties[obj.bin_bbl]||{}};
});
const byPair=Map.groupBy(sites.filter(s=>s.bin_bbl),s=>s.bin_bbl), multiSites=Object.fromEntries([...byPair].filter(([,x])=>x.length>1).map(([p,x])=>[p,x.length]));
const cmp=(a,b)=>String(a).localeCompare(String(b));
const split=s=>s?s.split(' | ').sort(cmp):[];
function independent(scope){
 const city=new Map(); for(const o of scope) if(o.bin_bbl){if(!city.has(o.bin_bbl))city.set(o.bin_bbl,[]);city.get(o.bin_bbl).push(o.row);}
 const m=new Map(), uniqueRows=families.map(()=>new Set());
 let rowCounts=[0,0];
 for(const [p,siteRows] of city) families.forEach((name,i)=>{
   const columns=d.columns[name], sid=columns.indexOf('system_id'), rowID=columns.indexOf('row');
   for(const row of d.properties[p][name]||[]){
     const rawId=row[sid], id=rawId==null?'':String(rawId).trim(), key=JSON.stringify([p,id]);
     if(!m.has(key))m.set(key,{p,id,sites:siteRows.slice().sort(cmp),a:[],b:[]});
     m.get(key)[i?'b':'a'].push(String(row[rowID]));uniqueRows[i].add(row[rowID]);rowCounts[i]++;
   }
 });
 const actual=waterTowerReview(d,scope);
 assert.equal(actual.length,m.size);
 for(const [p,id,ac,bc,status,a,b,s] of actual){
   const other=m.get(JSON.stringify([p,id])); assert.ok(other);
   assert.equal(ac,other.a.length);assert.equal(bc,other.b.length);
   assert.deepEqual(split(a),other.a.sort(cmp));assert.deepEqual(split(b),other.b.sort(cmp));assert.deepEqual(split(s),other.sites);
   assert.match(status,!id?/cannot be linked/:ac&&bc?/Both sources/:ac?/Registration rows only/:/Inspection rows only/);
   m.delete(JSON.stringify([p,id]));
 }
 assert.equal(m.size,0); return {actual, rowCounts, unique:uniqueRows.map(s=>s.size)};
}
const whole=independent(sites), group=Map.groupBy(whole.actual.filter(r=>r[1]&&r[2]),r=>r[1]);
const all=[...new Set(sites.flatMap(s=>s.address_candidates.map(([type,key])=>type+'/'+key)))];
let briefs=0,scopeLinks=0;
for(const k of all){
 const [type,ccn]=k.split('/'), scoped=sites.filter(s=>s.address_candidates.some(([t,i])=>type===t&&ccn===i));
 assert.deepEqual(waterFilters(sites,{source:type,ccn}).map(s=>s.row),scoped.map(s=>s.row));
 independent(scoped);
 if(type!=='hospital')continue;
 briefs++;
 const b=hospitalPropertyRows({ccn},d,sites);
 assert.equal(b[0].value,scoped.length);
 for(const row of b.slice(1)){
   const p=new URLSearchParams(row.href.split('?')[1]);
   const site=scoped.find(s=>s.row===p.get('site'));assert.ok(site);
   assert.equal(site.bin_bbl,row.reference);assert.equal(row.sha,waterPin.sha);
   const id=p.get('family');assert.ok(site.records[id]?.length);
   if(row.unit==='system IDs')assert.equal(row.value,new Set(site.records[id].map(r=>String(r[d.columns[id].indexOf('system_id')]??'').trim()).filter(Boolean)).size||null);
   else assert.equal(row.value,site.records[id].length);
   scopeLinks++;
 }
}
const joined=whole.actual.filter(r=>r[1]&&r[2]&&r[3]).length;
const registered=whole.actual.filter(r=>r[1]&&r[2]).length;
const noId=whole.actual.filter(r=>!r[1]).map(x=>[x[2],x[3]]).reduce(([a,b],[c,d])=>[a+c,b+d],[0,0]);
assert.deepEqual(whole.rowCounts,[93,2492]);assert.deepEqual(whole.unique,[93,2492]);
console.log(JSON.stringify({sites:sites.length,pairs:byPair.size,sharedPairs:Object.keys(multiSites).length,rowsByFamily:whole.rowCounts,groups:whole.actual.length,registered,joined,missingIds:noId,idsAtSeveralPairs:[...group.values()].filter(g=>g.length>1).length,typedProviderScopes:all.length,hospitalBriefs:briefs,exactPropertyLinks:scopeLinks}));
