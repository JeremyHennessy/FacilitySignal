import assert from "node:assert/strict";
import fs from "node:fs";
import vm from "node:vm";
const source=fs.readFileSync(new URL("../product/product.js",import.meta.url),"utf8");
const pick=(start,end)=>{const i=source.indexOf(start),j=source.indexOf(end,i+1);assert(i>=0&&j>i);return source.slice(i,j)};
const edition=source.match(/hhaSurveySource="([a-f0-9]{64})"/)?.[1];
assert(edition,"expected the actual retained edition pin");
const realFunctions=pick("function hhaObservationRef(","function renderHhaSurveyRows(")+pick("async function hhaSurveyResearch(","async function appendHhaSurvey(");
const results=[];
function test(hash,{expected,reads,wanted=null,broken=false,abort=false}){
 const calls=[],shown=[],page={dataset:{},isConnected:true,replaceChildren(...x){shown.push(x)},append(){}},signal={aborted:false};
 const c={URLSearchParams,location:{hash},serial:1,app:{append(){}},panel:()=>page,pagehead:()=>"",link:(...x)=>x,node:(...x)=>x,hhaSurveyLimit:()=>"",hhaSurveyTitle:"Home health historical evidence",facts:x=>x,route:(name,p)=>[name,p],provenance:()=>"",hhaSurveySource:edition,
  hhaSurveyRef:()=>{throw Error("Exact request must never fall back to broad or group results")},
  hhaSurveyUnavailable:(sec)=>{sec.dataset.ready="error"},
  hhaSurveyManifest:async()=>{calls.push("manifest");return {source:{report_period:"historical"},shards:{AL:{},NC:{}}}},
  hhaSurveyShard:async(_,state)=>{calls.push(state);if(broken)throw Error("unverified source");if(abort)signal.aborted=true;return state==="AL"?[[2,"AL"],[19,"AL"]]:[[200,"NC"]]},
  renderHhaSurveyRows:(_,m,rows,options)=>{assert.equal(options.exactObservation,true);assert.equal(rows.length,1);assert.equal(rows[0][0],wanted);calls.push("render:"+rows[0][0])}
 };
 vm.createContext(c);vm.runInContext(realFunctions,c);
 return c.hhaSurveyResearch({},signal,1).then(()=>{assert.deepEqual(calls,reads);assert.equal(page.dataset.ready,expected);if(expected==="invalid")assert.match(JSON.stringify(shown),/No broader results/);results.push(hash)});
}
const route=(state,row,pin=edition)=>"#hha-regulatory?state="+state+"&row="+row+"&edition="+pin;
await test(route("AL",2),{expected:"true",reads:["manifest","AL","render:2"],wanted:2});
await test(route("AL",19),{expected:"true",reads:["manifest","AL","render:19"],wanted:19});
await test(route("NC",2),{expected:"invalid",reads:["manifest","NC"]});
await test(route("ZZ",2),{expected:"invalid",reads:["manifest"]});
await test(route("AL",134771),{expected:"invalid",reads:["manifest","AL"]});
for(const hash of [route("AL",2,"0".repeat(64)),route("AL",2)+"&row=19",route("AL",2)+"&state=NC",route("AL",2)+"&q=2",route("AL","02"),route("AL",134772),route("AL",1),route("al",2),route("all",2),route("AL","2.0"),"#hha-regulatory?state=AL&row=2"]){
 await test(hash,{expected:"invalid",reads:[]});
}
await test(route("AL",2),{expected:"error",reads:["manifest","AL"],broken:true});
await test(route("AL",2),{expected:undefined,reads:["manifest","AL"],abort:true});
console.log(results.length+" edition-bound observation route fixtures passed");
