import assert from "node:assert/strict";
import fs from "node:fs";
import vm from "node:vm";
const source=fs.readFileSync(new URL("../product/product.js",import.meta.url),"utf8");
const pick=(begin,end)=>{const a=source.indexOf(begin),b=source.indexOf(end,a+1);assert(a>=0&&b>a);return source.slice(a,b)};
const location=pick("function waterSiteLocation(", "function waterFilters(");
const compare=pick("function waterComparison(", "const waterExactFamilies=");
const list=pick("function waterList(", "function waterComparison(");
const dossier=pick("function waterSite(", "function distributionSelection(");
assert(list.includes("waterSiteLocation(r),r.bin_bbl"));
assert(dossier.includes('["Reported address",waterSiteLocation(r)]'));
assert(list.includes("...columns.map(k=>r[k])"),"Raw site export remains unchanged");
const root=process.argv[2];
const cases=[{address:"100 EAST 77 STREET",boro:"MANHATTAN",zipcode:"10075",expect:"100 EAST 77 STREET, MANHATTAN, 10075"},
 {address:null,boro:"QUEENS",zipcode:"11355",expect:"Street address not reported · QUEENS, 11355"},
 {address:null,boro:"",zipcode:"",expect:"Street address not reported"},
 {address:"1 TEST ROAD",boro:"",zipcode:"",expect:"1 TEST ROAD"}];
let national=0,unknown=0;
if(root){
 for(const path of ["institutional-water","nyc-property-refresh"]){
  const d=JSON.parse(fs.readFileSync(root+"/web/"+path+"/evidence.json"));
  assert.equal(d.sites.length,239);
  for(const row of d.sites){
   const r=Object.fromEntries(d.columns["FS-182"].map((k,i)=>[k,row[i]]));national++;
   if(r.address===null){assert.equal(r.bin_bbl,"");assert.deepEqual(r.address_candidates,[]);unknown++;}
   const old=[r.address,r.boro,r.zipcode].filter(Boolean).join(", ");
   cases.push({...r,expect:r.address?old:"Street address not reported · "+[r.boro,r.zipcode].filter(Boolean).join(", ")});
  }
 }
 assert.equal(unknown,6);
}
assert(dossier.includes('waterSiteBoundary(k)'),"Boundary uses the reported building pair");
const fields=[];
const c=vm.createContext({field:(...args)=>(fields.push(args),args),waterForm:()=>null,panel:()=>({}),fields});
vm.runInContext('const waterBoundary="PAIR MATCH NOTICE";'+location+compare,c);
assert.equal(c.waterSiteBoundary(""),"This city site record has no usable building and tax lot pair. No equipment or inspection records can be linked by that identifier. Property title remains unverified.");
assert.equal(c.waterSiteBoundary("1082185/1014110001"),"PAIR MATCH NOTICE Property title remains unverified.");
for(const r of cases)assert.equal(c.waterSiteLocation(r),r.expect);
const subject={row:"row-current"},peer={row:"row-missing",facname:"FLUSHING HOSPITAL MEDICAL CENTER",uid:"b3939c6f4a4940039117bc7c49e997a9",address:null,boro:"QUEENS",zipcode:"11355"};
const proper={row:"row-present",facname:"LENOX HILL HOSPITAL",...cases[0]};
c.waterComparison({},[subject,peer,proper],subject,{});
assert.deepEqual(JSON.parse(JSON.stringify(fields[0][3])),[["","Select a site"],["row-missing","FLUSHING HOSPITAL MEDICAL CENTER · Street address not reported · QUEENS, 11355"],["row-present","LENOX HILL HOSPITAL · 100 EAST 77 STREET"]]);
console.log(JSON.stringify({fixtures:cases.length,exactEditionRows:national,missingAddressRows:unknown,identityPreserved:true}));
