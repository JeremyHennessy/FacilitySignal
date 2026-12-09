import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import vm from "node:vm";
const [appPath,receiptPath]=process.argv.slice(2);
const file=readFileSync(appPath,"utf8");
const start=file.indexOf("function nursingScopeSeverityContext(");
const end=file.indexOf("function nursingFindingComparison(",start);
assert.ok(start>0&&end>start);
const api=vm.runInNewContext(file.slice(start,end)+";({nursingScopeSeverityContext,nursingScopeSeverityNote});",{node:(tag,cls,txt)=>({tag,cls,txt})});
const scopes={B:"pattern",C:"widespread",D:"isolated",E:"pattern",F:"widespread",G:"isolated",H:"pattern",I:"widespread",J:"isolated",K:"pattern",L:"widespread"};
const harm={
 B:"no actual harm; only minimal harm was possible",C:"no actual harm; only minimal harm was possible",
 D:"no actual harm; more than minimal harm was possible, below immediate jeopardy",E:"no actual harm; more than minimal harm was possible, below immediate jeopardy",F:"no actual harm; more than minimal harm was possible, below immediate jeopardy",
 G:"actual harm; below immediate jeopardy",H:"actual harm; below immediate jeopardy",I:"actual harm; below immediate jeopardy",
 J:"immediate jeopardy",K:"immediate jeopardy",L:"immediate jeopardy"};
const families=["health_citations","fire_citations"];
const receipt=JSON.parse(readFileSync(receiptPath,"utf8"));
let exact=0,rejected=0,checkedRows=0;
for(const family of families){
 for(const [literal,count] of Object.entries(receipt.literal_value_counts[family])){
  const code=JSON.parse(literal),r=api.nursingScopeSeverityContext(family,code);
  assert.deepEqual({...r},{code,scope:scopes[code],severity:harm[code]});
  const el=api.nursingScopeSeverityNote(family,code,"Reported code");
  assert.equal(el.txt,"Reported code "+code+": "+scopes[code]+"; "+harm[code]+".");
  ++exact;checkedRows+=count;
 }
}
for(const s of ["","A","M","F "," f","f","FF","F\n",null,undefined,0,{},"__proto__",new String("D")]){
 for(const f of families){assert.equal(api.nursingScopeSeverityContext(f,s),null);rejected++;}
}
for(const f of ["penalties","survey_summary","hospice",null]){assert.equal(api.nursingScopeSeverityContext(f,"D"),null);rejected++;}
assert.equal(api.nursingScopeSeverityContext("fire_citations","D").severity,api.nursingScopeSeverityContext("fire_citations","F").severity);
assert.notEqual(api.nursingScopeSeverityContext("fire_citations","D").scope,api.nursingScopeSeverityContext("fire_citations","F").scope);
assert.equal(checkedRows,619069);
console.log(JSON.stringify({exactCategoryCases:exact,rejected,coveredHistoricalObservations:checkedRows}));
