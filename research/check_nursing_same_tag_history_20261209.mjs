import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {createHash} from "node:crypto";
import {resolve} from "node:path";
const [jsFile,pack]=process.argv.slice(2);
assert(jsFile&&pack,"usage: node check_nursing_same_tag_history_20261209.mjs product/product.js web/cms-nursing-regulatory");
const sha=b=>createHash("sha256").update(b).digest("hex");
const code=readFileSync(jsFile,"utf8");
const lookup=/function fiscalDate[^\n]+/.exec(code)?.[0],pick=/function nursingRelatedCitationRows[\s\S]*?(?=\nfunction nursingRelatedCitationPanel)/.exec(code)?.[0];
assert(lookup&&pick,"expected the exact candidate functions");
const fn=new Function(lookup+"\n"+pick+"\nreturn nursingRelatedCitationRows;")();
const mb=readFileSync(resolve(pack,"manifest.json"));
assert.equal(sha(mb),"509b708992019d429e4006c91a63e8e535715d1020a72a686b65cbcecdb2d948");
const manifest=JSON.parse(mb);
const out={shards:0,providers:0,affectedProviders:0,providerFamilyHistories:0,repeatRows:0,exactRows:0,invalidLiteralRows:0,missingSurveyDatesInRepeatRows:0,paginatedGroups:0,largestGroup:0,twoReportedDateGroups:0};
let sample=null;
const valid=d=>typeof d==="string"&&/^\d{4}-\d{2}-\d{2}$/.test(d)&&Number.isFinite(Date.parse(d+"T00:00:00Z"))&&new Date(d+"T00:00:00Z").toISOString().startsWith(d+"T");
for(const [bucket, pin] of Object.entries(manifest.shards)){
 const raw=readFileSync(resolve(pack,"shards",bucket+".json"));
 assert.equal(raw.length,pin.bytes);assert.equal(sha(raw),pin.sha256);out.shards++;
 for(const [ccn,obs] of Object.entries(JSON.parse(raw).records)){
  out.providers++;let affected=false;
  for(const f of ["health_citations","fire_citations"]){
   const rows=obs[f],byTag=new Map;
   for(const [i,row] of rows.entries()){
    const tag=row[2];out.exactRows++;
    if(typeof tag!=="string"||!/^[A-Z][0-9]{4}$/.test(tag)){assert.deepEqual(fn(rows,i+1),[]);out.invalidLiteralRows++;continue}
    const list=byTag.get(tag)||[];list.push([i+1,row]);byTag.set(tag,list);
   }
   for(const [tag,group] of byTag){
    const ordered=group.slice().sort((a,b)=>{
     const t1=valid(a[1][0])?Date.parse(a[1][0]+"T00:00:00Z"):-Infinity;
     const t2=valid(b[1][0])?Date.parse(b[1][0]+"T00:00:00Z"):-Infinity;
     return (t1===t2?a[0]-b[0]:(t1<t2?1:-1));
    });
    for(const [i,row] of group){
     const related=fn(rows,i);
     assert.deepEqual(related.map(x=>x.position),ordered.filter(x=>x[0]!==i).map(x=>x[0]));
     for(const rel of related)assert.equal(rel.row,rows[rel.position-1]);
    }
    if(group.length>=2){
     affected=true;out.providerFamilyHistories++;out.repeatRows+=group.length;
     out.largestGroup=Math.max(out.largestGroup,group.length);
     if(group.length>9)out.paginatedGroups++;
     if(new Set(group.map(r=>r[1][0]).filter(valid)).size>1)out.twoReportedDateGroups++;
     out.missingSurveyDatesInRepeatRows+=group.filter(r=>!valid(r[1][0])).length;
    }
    if(bucket==="NY-0"&&ccn==="335148"&&f==="fire_citations"&&tag==="K0281"){
     sample=ordered.map(x=>[x[0],x[1][0],x[1][8]]);
    }
   }
  }
  if(affected)out.affectedProviders++;
 }
}
assert.equal(out.shards,415);assert.equal(out.providers,14686);assert.equal(out.exactRows,619069);
assert.equal(sample.length,2);
console.log(JSON.stringify({sourceEdition:manifest.release,...out,sample},null,2));
