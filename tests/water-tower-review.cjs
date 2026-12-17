// Run from repository root with node --test tests/water-tower-review.cjs
const test=require("node:test"),assert=require("node:assert/strict");
const source=require("node:fs").readFileSync("product/product.js","utf8");
const get=name=>source.match(new RegExp("function "+name+"\\([^]*?\\n}"))[0];
const review=Function("need",get("waterValues")+"\n"+get("waterTowerReview")+"\nreturn waterTowerReview")(assert.ok);
test("Shared sites, separate buildings, unmatched and missing identifiers",()=>{
 const cols=["row","system_id"],a="1086515/1009620100",b="1086516/1009620100";
 const d={columns:{"FS-094":cols,"FS-095":cols},properties:{
  [a]:{"FS-094":Array.from({length:10},(_,i)=>["r"+i,["2000012401","2000010118"][i]||"2000015655"]),
       "FS-095":[["i1","2000015655"],["i2","2000015655"],["i3",""],["i4","other"]]},
  [b]:{"FS-094":[["r11","2000015655"],["r12",null]]}}};
 const sites=[{row:"one",bin_bbl:a},{row:"two",bin_bbl:a},{row:"unlinked"},{row:"three",bin_bbl:b}];
 const result=review(d,sites);
 assert.deepEqual(result.map(x=>x.slice(0,4)),[[a,"2000012401",1,0],[a,"2000010118",1,0],[a,"2000015655",8,2],[a,"",0,1],[a,"other",0,1],[b,"2000015655",1,0],[b,"",1,0]]);
 assert.deepEqual(result[2].slice(6),["i1 | i2","one | two"]);
 assert.equal(review(d,sites.slice(0,1)).length,5);
 assert.deepEqual(review(d,[sites[2]]),[]);
 assert.match(result[3][4],/cannot be linked/);
});
