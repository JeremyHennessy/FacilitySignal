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
console.log("PASS: retained notices and rescissions stay separate; exact program, state, ordinal, and positive/empty/refused states");
