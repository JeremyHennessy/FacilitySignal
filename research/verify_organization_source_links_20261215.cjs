// Run with candidate product.js and web/ of the accepted public runtime.
const assert=require("node:assert/strict"), fs=require("node:fs"), path=require("node:path"), h=require("node:crypto");
const [candidate,root]=process.argv.slice(2), src=fs.readFileSync(candidate,"utf8"), read=n=>fs.readFileSync(path.join(root,n)), json=n=>JSON.parse(read(n)), sha=b=>h.createHash("sha256").update(b).digest("hex");
const manifestName="cms-nursing-regulatory/manifest.json", man=json(manifestName), packPin=sha(read(manifestName));
const affiliation=json("nursing-chain-evidence.json"), directory=json("public-directory/nursing.json");
assert.equal(sha(read("public-directory/nursing.json")),affiliation.directory_sha256);
assert.equal(man.directory_sha256,affiliation.directory_sha256);
const header=src.split("\n").filter(x=>/^function route\(|^const nursingRegulatory(?:Order|Pin|Sources)=/.test(x)).join("\n");
const renderer=src.slice(src.indexOf("function organizationRegulatoryReturn"),src.indexOf("async function appendOrganizationRegulatory"));
const exportRows=new Function("sourcePins",header+"\n"+renderer+"\nreturn organizationRegulatorySourceLinkRows;")({nursing:[null,directory.release]});
const groups=new Map(affiliation.groups.map(([id,name,size])=>[id,{id,name,size,members:[]}]));
const providers=new Map(directory.records.map(x=>[x.state+"~"+x.ccn,x])), caches=new Map();
for(const [ccn,state,id] of affiliation.members){
 if(id===null)continue;
 const provider=providers.get(state+"~"+ccn); assert(provider&&groups.has(id));
 const name=state+"-"+([...ccn].reduce((a,k)=>a+k.charCodeAt(0),0)%8);
 if(!caches.has(name)){
   const bytes=read("cms-nursing-regulatory/shards/"+name+".json"), pin=man.shards[name];
   assert.equal(bytes.length,pin.bytes);assert.equal(sha(bytes),pin.sha256);
   caches.set(name,JSON.parse(bytes).records);
 }
 const obs=caches.get(name)[ccn];assert(obs);
 groups.get(id).members.push({provider,counts:Object.fromEntries(Object.keys(man.sources).map(s=>[s,obs[s].length]))});
}
let returned=0, links=0, scoped=0;
const canonical="https://example.invalid/FacilitySignal/product/";
for(const group of groups.values()){
 assert.equal(group.size,group.members.length);
 const ordered=group.members.slice().sort((a,b)=>a.provider.name.localeCompare(b.provider.name));
 for(const state of ["",...new Set(ordered.map(r=>r.provider.state))]){
   scoped++;
   const members=ordered.filter(r=>!state||state===r.provider.state);
   const map=new Map(members.map((r,i)=>[r.provider.state+"~"+r.provider.ccn,[r,i]]));
   const [head,...value]=exportRows(group,{state},members,25,null,canonical);
   const att=new Set();
   assert.equal(value.length,members.flatMap(r=>Object.values(r.counts).filter(n=>n>0)).length);
   for(const row of value){
     const o=Object.fromEntries(head.map((f,i)=>[f,row[i]])), u=new URL(o.record_family_url);
     assert.equal(u.origin+u.pathname,canonical);assert.equal(u.search,"");
     const a=new URLSearchParams(u.hash.split("?")[1]), b=new URLSearchParams(a.get("return").split("?")[1]);
     assert(u.hash.startsWith("#facility?"));assert.equal(a.get("source"),"nursing");assert.equal(a.get("regulatory_focus"),"1");
     const [record,i]=map.get(a.get("state")+"~"+a.get("ccn"));
     const fam=a.get("regulatory_source"), source=man.sources[fam];
     assert.equal(a.get("ccn"),o.directory_ccn);assert.equal(a.get("state"),o.directory_state);
     assert.equal(o.provider_name,record.provider.name);assert.equal(fam,o.regulatory_family);
     assert.equal(o.regulatory_manifest_sha256,packPin);assert.equal(o.dataset_id,source.dataset);
     assert.equal(o.association,source.linkage);assert.equal(o.source_sha256,source.source_sha256);
     assert(record.counts[fam]>0);assert.equal(o.historical_source_observations,record.counts[fam]);
     const tuple=o.directory_state+"~"+o.directory_ccn+"~"+fam; assert(!att.has(tuple));att.add(tuple);
     assert.equal(b.get("id"),group.id);assert.equal(b.get("state"),state||null);
     assert.equal(b.get("regulatory"),"1");assert.equal(Number(b.get("regpage")),Math.floor(i/25)+1);
     if(Number(b.get("regpage"))>1)returned++;
     links++;
   }
 }
}
assert.deepEqual(exportRows(groups.get("507"),{state:"AR"},[],25,null,canonical).length,1);
console.log({groups:groups.size,scoped,links,returned,sealedRegulatoryShards:caches.size});
