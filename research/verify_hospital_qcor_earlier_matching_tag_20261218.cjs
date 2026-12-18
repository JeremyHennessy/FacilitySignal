const fs=require("node:fs"), vm=require("node:vm"), crypto=require("node:crypto"), assert=require("node:assert/strict");
const [js,manifest,shard]=process.argv.slice(2); if(!js||!manifest||!shard) throw Error("Usage: node verifier.cjs PRODUCT_JS MANIFEST_JSON AR-4_JSON");
const prod=fs.readFileSync(js,"utf8"), manifestBytes=fs.readFileSync(manifest), shardBytes=fs.readFileSync(shard);
const h=x=>crypto.createHash("sha256").update(x).digest("hex");
assert.equal(h(manifestBytes),prod.match(/const hospitalQcorPin="([0-9a-f]+)"/)[1]);
const m=JSON.parse(manifestBytes), s=JSON.parse(shardBytes);assert.equal(h(shardBytes),m.shards["AR-4"].sha256);
const x=vm.runInNewContext(prod.slice(prod.indexOf("function fiscalDate"),prod.indexOf("async function historicalReports(source"))+prod.slice(prod.indexOf("function hospitalTagHistoryEligible"),prod.indexOf("function hospitalEarlierTagPanel"))+";({hospitalTagHistoryEligible,hospitalEarlierTagRows})");
const t=v=> typeof v==="string"&&/^\d{4}-\d{2}-\d{2}$/.test(v)&&!isNaN(Date.parse(v))&&new Date(v).toISOString().slice(0,10)===v;
let a=0,p=0,excluded=0,invalid=0;
for(const rec of Object.values(s.records)) {
 const by=new Map();for(const r of rec.rows)if(r[7]==="tag"&&[4,6,8].every(i=>typeof r[i]==="string"&&r[i].trim())&&t(r[2])){const key=JSON.stringify([r[4],r[6],r[8]]);by.set(key,(by.get(key)||[]).concat([r]));}
 for(const anchor of rec.rows){
  if(!x.hospitalTagHistoryEligible(anchor)){excluded++;continue} ++a;
  const oracle=t(anchor[2])?(by.get(JSON.stringify([anchor[4],anchor[6],anchor[8]]))||[]).filter(r=>r[2]<anchor[2]&&r[0]!==anchor[0]).sort((a,b)=>a[2]===b[2]?a[0]-b[0]:a[2]<b[2]?1:-1):[];
  const actual=Array.from(x.hospitalEarlierTagRows(rec.rows,anchor),r=>r[0]);
  assert.deepEqual(actual,oracle.map(r=>r[0]));p+=actual.length;if(!t(anchor[2]))invalid++;
 }
}
const a70=s.records["040071"].rows.find(r=>r[0]===12824);
const r=(id,date,tag="A0701",type="Standard",kind="tag",sub="Short Term")=>[id,"AABB11",date,"Standard",tag,"Description",type,kind,sub,"6 (Dallas)"];
assert.deepEqual(Array.from(x.hospitalEarlierTagRows([r(1,"2024-09-12"),r(2,"2024-09-13"),r(3,"2024-09-14"),r(4,"2024-02-30"),r(5,"2024-09-11","A0144"),r(6,"2024-09-11","A0701","Condition"),r(7,"2024-09-11","A0701","Standard","memo"),r(8,"2024-09-11","A0701","Standard","tag","Rehab"),r(9,"2024-09-12")],a70),v=>v[0]),[1,9]);
assert.equal(x.hospitalTagHistoryEligible(r(1,"2024-09-12","A0701","Standard","tag","  ")),false);
console.log(JSON.stringify({keys:Object.keys(s.records).length,eligible:a,observations:p,excluded,invalid}));
