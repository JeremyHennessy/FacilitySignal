// Run from the FacilitySignal checkout with node research/verify-cmp-exact-reference-20261213.mjs
import {readFileSync} from "node:fs";
import {createHash} from "node:crypto";
const manifest=readFileSync("web/cms-cmp-notice-index/manifest.json","utf8");
const rows=readFileSync("web/cms-cmp-notice-index/shards/notices.json","utf8");
const hash=x=>createHash("sha256").update(x).digest("hex");
if(hash(manifest)!=="a974759ad71c5e64ea3a448a63a6ea8eda6ad37b40d66acfcbb8e608704ca302"||hash(rows)!=="0d156629d19eda52b62117a0a89cf813bb8e7dd976a4e2eaeb7387d9ef55fa4d")throw Error("source bytes");
function verify(js,raw,manifest,URLSearchParams){
 const ok=(condition,message)=>{if(!condition)throw Error(message)};
 const corpus=JSON.parse(raw),m=JSON.parse(manifest),refs=corpus.rows.flatMap(([ordinal,label,effective,review,x])=>x.map(([day,state,actions,candidate],i)=>({ordinal,label,effective,review,reference:i+1,day,state,actions,candidate})));
 ok(refs.length===29&&m.shards.notices.rows===28&&corpus.source_sha256===m.source.source_sha256,"pinned corpus summaries");
 const a=js.indexOf("const cmpReferenceParams="),b=js.indexOf("function renderCmp(sec,refs,m,r=null){",a);
 ok(a>=0&&b>a,"actual candidate helpers");
 class El{constructor(tag,cls,txt){this.tag=tag;this.cls=cls;this.txt=txt;this.k=[];this.dataset={};this.attr={}} append(...v){this.k.push(...v)}replaceChildren(...v){this.k=v}setAttribute(k,v){this.attr[k]=v}}
 const node=(tag,cls,txt)=>new El(tag,cls,txt), add=(e,...k)=>(e.append(...k),e), route=(v,x={})=>"#"+v+(Object.keys(x).length?"?"+new URLSearchParams(x):"");
 let downloads=[];
 const ui={URLSearchParams,cmpSource:corpus.source_sha256,route,link:(t,h,c)=>Object.assign(node("a",c,t),{href:h}),node,add,
  facts:x=>Object.assign(node("dl"),{facts:x}),button:(t,cb)=>Object.assign(node("button",null,t),{cb}),controls:()=>node("controls"),
  provenance:(t,url)=>Object.assign(node("provenance",null,t),{url}),cmpLimit:()=>node("p",null,"historical only"),
  cmpRefStates:{pdf_path_qualified:"Qualified PDF metadata only",unresolved_non_pdf_suffix:"Unresolved document"},
  csv:(n,rows)=>downloads.push([n,rows])};
 const cap=new Function(...Object.keys(ui),js.slice(a,b)+"\nreturn {cmpReferencePath,cmpReferenceLink,cmpReferenceRequest,cmpReferenceCsv,cmpExactUnavailable,renderCmpExact}")(...Object.values(ui));
 const flat=e=>[e,...e.k.flatMap(flat)];
 let accepted=0,refusals=0,inspected=0;
 for(const x of refs){
  const h=cap.cmpReferencePath(x),k=cap.cmpReferenceRequest(h),a=cap.cmpReferenceLink(x);
  ok(k.row===x.ordinal&&k.ref===x.reference&&a.href===h&&a.attr["aria-label"]==="Open exact reference "+x.ordinal+"."+x.reference,"exact reference anchor");
  for(const invalid of [h+"&ref=1",h+"&extra=1",h.replace(corpus.source_sha256,"f".repeat(64)),h.replace("row="+x.ordinal,"row=01"),h.replace(/&edition=[a-f0-9]+/,"")]){
   ok(cap.cmpReferenceRequest(invalid)===null,"strict refusal");refusals++;
  }
  const out=node("main");cap.renderCmpExact(out,x,refs,m);
  ok(out.dataset.ready==="true","exact renderer ready");
  const s=flat(out).find(e=>e.id==="cmp-exact-reference");
  const facts=Object.fromEntries(flat(s).find(e=>e.facts).facts);
  ok(facts["Action date"]===x.day&&facts["Reported effective date"]===x.effective&&facts["Source row / reference"]===x.ordinal+" / "+x.reference,"show exact figure");
  const sibling=refs.find(y=>y!==x&&y.ordinal===x.ordinal),other=flat(s).filter(y=>y.tag==="a"&&y.txt.startsWith("Other reference"));
  ok(other.length===+(!!sibling)&&(!sibling||other[0].href===cap.cmpReferencePath(sibling)),"bounded sibling");
  const cand=flat(s).filter(e=>e.txt==="Open indirect directory candidate");
  ok(cand.length===+(!!x.candidate)&&(!x.candidate||new URLSearchParams(cand[0].href.split("?")[1]).get("return")===h),"candidate-only linkage and exact return");
  flat(out).find(e=>e.cb).cb();const [filename,csv]=downloads.at(-1);
  ok(filename==="facilitysignal-cmp-notice-"+x.ordinal+"-"+x.reference+".csv"&&JSON.stringify(csv)===JSON.stringify(cap.cmpReferenceCsv([x]))&&csv[1][7]===x.day&&csv.length===2,"single-reference exact CSV");
  accepted++;inspected++;
 }
 ok(cap.cmpReferenceRequest("#cmp-notice")===undefined&&cap.cmpReferenceCsv(refs).length===30,"original broad route and export intact");
 let unavailable=node("main");cap.cmpExactUnavailable(unavailable);
 ok(unavailable.dataset.ready==="error"&&flat(unavailable).every(e=>e.id!=="cmp-exact-reference"&&!e.cb),"no substitute on failure");
 return {accepted,inspected,refusals,source:corpus.source_sha256,sourceRows:corpus.rows.length};
}
console.log(JSON.stringify(verify(readFileSync("product/product.js","utf8"),rows,manifest,URLSearchParams)));