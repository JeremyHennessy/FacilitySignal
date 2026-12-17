// Run from repository root with node --test tests/water-tower-review.cjs
const test=require("node:test"),assert=require("node:assert/strict");
const source=require("node:fs").readFileSync("product/product.js","utf8");
const get=name=>source.match(new RegExp("function "+name+"\\([^]*?\\n}"))[0];
const coverage=Function(get("waterTowerCoverage")+"\nreturn waterTowerCoverage")();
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
 assert.deepEqual(coverage(result),{properties:2,registered:4,registeredWithInspections:1,inspectionOnly:1,registrationRows:12,inspectionRows:4,unlinkedRows:2});
 assert.deepEqual(coverage(review(d,sites.slice(0,2))),{properties:1,registered:3,registeredWithInspections:1,inspectionOnly:1,registrationRows:10,inspectionRows:4,unlinkedRows:1});
 assert.deepEqual(coverage(review(d,[sites[2]])),{properties:0,registered:0,registeredWithInspections:0,inspectionOnly:0,registrationRows:0,inspectionRows:0,unlinkedRows:0});
});
test("Hospital brief retains distinct pairs and separates missing sources from unmatched addresses",()=>{
 const brief=Function("waterTowerReview","waterPin","waterFamilies","waterRoute",get("waterFilters")+"\n"+get("hospitalPropertyRows")+"\nreturn hospitalPropertyRows")(review,{sha:"abc"},{"FS-094":"Registrations"},JSON.stringify);
 const r={ccn:"330204"},pair="1086515/1009620100",records={"FS-094":[["r1","1"],["r2","1"]]};
 const d={sources:{"FS-182":{rows_updated_utc:"date"},"FS-094":{rows_updated_utc:"date",dataset:"registry"}},properties:{[pair]:records},columns:{"FS-094":["row","system_id"]}};
 const site={row:"one",bin_bbl:pair,address_candidates:[["hospital",r.ccn]],records};
 const rows=brief(r,d,[site,{...site,row:"two"},{...site,row:"third",address_candidates:[["nursing",r.ccn]]}]);
 assert.deepEqual(rows.map(x=>x.value),[2,2,1]);
 assert.equal(rows[2].reference,pair);
 assert.equal(brief(r,d,[])[0].state,"no_match");
 assert.equal(brief(r,null,[])[0].state,"source_unavailable");
});
