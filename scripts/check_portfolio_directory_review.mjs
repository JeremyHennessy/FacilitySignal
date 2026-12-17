import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

const boot='window.addEventListener("hashchange"';
const full=readFileSync(process.argv[2]||'product/product.js','utf8');
assert.equal(full.split(boot).length,2);
const {key,comparePortfolioDirectoryRecords,portfolioDirectoryReviewExport}=new Function("document",
 full.split(boot)[0]+"\nreturn {key,comparePortfolioDirectoryRecords,portfolioDirectoryReviewExport};"
)({getElementById:()=>null});
const now={source:"hospital",state:"AZ",ccn:"030094",name:"Published name",release:"2026-11-12"};
const wrongJurisdiction={...now,state:"NY"};
const wrongCategory={...now,source:"nursing"};
const other={...now,ccn:"030095",name:"Different provider"};
const rows=[now,{...now,name:"Same-edition discrepancy"},{...now,release:"2026-01-01"},{...now,release:"2026-01-01",name:"Earlier report"},
 wrongJurisdiction,wrongCategory,other];
const pack=new Map([["hospital",{edition:now.release,records:new Map([[key(now),now],[key(other),other]])}]]);
const initial=JSON.stringify(rows);
const result=comparePortfolioDirectoryRecords(rows,pack);
assert.deepEqual(result.map(i=>i.status),["same","same_edition_mismatch","new_edition","different_name","unmatched","unavailable","same"]);
assert.equal(JSON.stringify(rows),initial);
assert.equal(result[4].record,null);
assert.equal(result[5].record,null);
assert.equal(result[6].record.name,"Different provider");
const out=portfolioDirectoryReviewExport(result);
assert.deepEqual(out[0],["source","reported_state","source_identifier","saved_directory_edition","saved_reported_name","verified_directory_edition","verified_reported_name","directory_status"]);
assert.deepEqual(out[5],["hospital","NY","030094","2026-11-12","Published name","2026-11-12","","No exact record in verified edition"]);
assert.deepEqual(out[6],["nursing","AZ","030094","2026-11-12","Published name","","","Directory source unavailable"]);
assert.equal(out[4][2],"030094");
assert.deepEqual(comparePortfolioDirectoryRecords([],pack),[]);
console.log("PASS: six directory states, exact cross-source and cross-state isolation, raw ID and blanks, no saved-record mutation");
