import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import vm from "node:vm";
const src=readFileSync(new URL("../product/product.js",import.meta.url),"utf8");
const a=src.indexOf("function verifiedSavedNoticeRows("),b=src.indexOf("async function savedNoticeReviewPage(",a);
assert.ok(a>=0&&b>a);
const r={source:"hospital",state:"CA",ccn:"051331",release:"2026-11-12"},s={source:"hospital",state:"CA",ccn:"051001",release:r.release},t={source:"hospice",state:"TX",ccn:"T01100",release:r.release},x={source:"asc",state:"CA",ccn:"051000",release:r.release};
const one=[204,"2026-02-09","Critical Access Hospital (CAH)","CA","Rescission of Termination Notice","numeric_6","registry_and_directory_candidate",["qies",1510,"051331","CA"],["hospital","CA","051331"]];
const two=[210,"2026-01-28","Critical Access Hospital (CAH)","CA","Termination Notice","numeric_6","registry_and_directory_candidate",["qies",1510,"051331","CA"],["hospital","CA","051331"]];
const other=[6,"2026-11-01","Hospice","CA","Termination Notice","numeric_6","registry_and_directory_candidate",["iqies",4,"051331","CA"],["hospice","CA","051331"]];
const wrong=[7,"2026-11-01","Hospital","TX","Termination Notice","numeric_6","registry_and_directory_candidate",["qies",4,"051331","TX"],["hospital","TX","051331"]];
const g=vm.runInNewContext(src.slice(a,b)+"\n({verifiedSavedNoticeRows,loadSavedNoticeReview})",{
 need:(okay,msg)=>{if(!okay)throw Error(msg)},
 key:v=>[v.source,v.state,v.ccn].join(":"),
 certificationScopes:{hospital:["qies","1"],hospice:["iqies","12"]},
 sourcePins:{hospital:[0,r.release],hospice:[0,r.release]},
 directory:async name=>name==="hospital"?[r,s]:[t],
 publicNoticeIndex:async()=>({m:{},rows:[other,two,wrong,one]}),
 loadCertification:async()=>({item:{record:[1510,"CA","01"],directory_candidates:[["hospital","CA","same_state"]]}})
});
const out=await g.loadSavedNoticeReview([r,s,t,x],new AbortController().signal);
assert.deepEqual(Array.from(out.providers,e=>e.state),["qualified","no_match","no_match","not_applicable"]);
assert.deepEqual(Array.from(out.providers[0].rows,e=>e[0]),[204,210]);
assert.equal(g.verifiedSavedNoticeRows(r,[one],{record:[1510,"CA","12"],directory_candidates:[["hospital","CA","same_state"]]}),false);
assert.equal(g.verifiedSavedNoticeRows(r,[{...one,7:["qies",5,"051331","CA"]}],{record:[1510,"CA","1"],directory_candidates:[["hospital","CA","same_state"]]}),false);
await assert.rejects(g.loadSavedNoticeReview([r,r],new AbortController().signal),/Invalid saved notice review scope/);
const c=new AbortController();c.abort();
await assert.rejects(g.loadSavedNoticeReview([r,s],c.signal),{name:"AbortError"});

const v0=src.indexOf("function selectPublicNoticeScope("),v1=src.indexOf("function renderPublicNotices(",v0);
assert.ok(v0>=0&&v1>v0);
const edition="2".repeat(64),route=(view,p)=>"#"+view+"?"+new URLSearchParams(Object.fromEntries(Object.entries(p).filter(([,v])=>v!==""&&v!==undefined&&v!==null)));
let bag=[r,s,t];
const selector=vm.runInNewContext(src.slice(v0,v1)+"\n({selectPublicNoticeScope,noticeEditionPath,verifiedSavedNoticeReturn})",{
 URLSearchParams,publicNoticeSource:edition,route,saved:()=>bag,key:p=>[p.source,p.state,p.ccn].join(":"),
 portfolioOrigin:p=>{if(p.portfolio_state&&p.portfolio_state!=="CA")throw Error("scope");return {source:p.portfolio_source,state:p.portfolio_state}}
});
const rows=Array(204).fill(null);rows[203]=one;
const eq=(q)=>selector.selectPublicNoticeScope(rows,Object.fromEntries(new URLSearchParams(q)),new URLSearchParams(q));
assert.equal(eq("row=204&state=CA")[0],one);
assert.equal(eq("row=204&state=CA&edition="+edition)[0],one);
for(const q of ["row=204&state=TX","row=204&edition="+"0".repeat(64),"row=204&edition="+edition+"&edition="+edition,"edition="+edition,"row=204&row=203","row=204&state=CA&state=CA"])assert.equal(eq(q),null);
const savedOrigin=route("compare",{records:"hospital:CA:051331|hospital:CA:051001",notice_review:1,portfolio_state:"CA"});
assert.deepEqual([...new URLSearchParams(selector.noticeEditionPath(one,edition).split("?")[1]).keys()],["row","state","edition"]);
assert.equal(selector.verifiedSavedNoticeReturn(savedOrigin,one),savedOrigin);
for(const value of ["https://example.invalid/","//evil.invalid/","#compare?notice_review=1",savedOrigin+"&notice_review=1",savedOrigin+"&unknown=1",savedOrigin.replace("051331","051333"),savedOrigin.replace("hospital%3ACA%3A051331","hospital%3ATX%3A051331"),savedOrigin.replace("portfolio_state=CA","portfolio_state=TX")])assert.equal(selector.verifiedSavedNoticeReturn(value,one),null);
assert.equal(selector.verifiedSavedNoticeReturn(savedOrigin,{...one,8:null}),null);
bag=[r];assert.equal(selector.verifiedSavedNoticeReturn(savedOrigin,one),null);

console.log("PASS: portable edition-bound evidence, verified saved return; retained notices and rescissions stay separate; exact program, state, ordinal, and positive/empty/refused states");
