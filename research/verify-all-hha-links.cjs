const fs=require("node:fs"),vm=require("node:vm"),assert=require("node:assert/strict"),hash=x=>require("node:crypto").createHash("sha256").update(x).digest("hex");
const app=fs.readFileSync(process.argv[2],"utf8");
assert.equal(hash(app),"94bf2b2911f98d837c1e5cf06fb6ad74844002fc87b240733670be9c51a03f82");
const ctx=vm.createContext({hhaSurveySource:app.match(/hhaSurveySource="(.*?)"/)[1]});
vm.runInContext(app.slice(app.indexOf("function hhaObservationRef("),app.indexOf("function renderHhaSurveyRows(")),ctx);
function read(path,pin){const raw=fs.readFileSync("web/cms-qcor-hha-factual/"+path);assert.equal(hash(raw),pin);return JSON.parse(raw)}
const m=read("manifest.json",app.match(/hhaSurveyPin="(.*?)"/)[1]),seen=new Set();
for(const [state,pin] of Object.entries(m.shards)){
 const d=read("shards/"+state+".json",pin.sha256);
 assert.equal(d.rows.length,pin.rows);
 assert.equal(d.source_sha256,ctx.hhaSurveySource);
 for(const row of d.rows){
  assert.equal(row.length,30);assert(!seen.has(row[0]));seen.add(row[0]);
  const ref=ctx.hhaObservationRef(new URLSearchParams({state,row:row[0],edition:ctx.hhaSurveySource}));
  assert(ref && ctx.hhaObservationMatches(row,ref));
  assert(!ctx.hhaObservationMatches(row,{...ref,state:state==="NY"?"NC":"NY"}));
 }
}
assert.equal(seen.size,134770);console.log("NATIONAL_PASS",seen.size,Object.keys(m.shards).length)
