// Execute exact route-validation helpers from the checked-out product, without a browser or portfolio storage.
import { readFileSync } from "node:fs";
const js=readFileSync(new URL("../product/product.js",import.meta.url),"utf8");
function between(start,end){
 const i=js.indexOf(start),j=js.indexOf(end,i);
 if(i<0||j<=i)throw Error("Missing exact product helper: "+start);
 return js.slice(i,j);
}
const pins=between("const sourcePins=","const pins=");
const helpers=between("const facilityEvidenceKinds=","async function sharedFacilityEvidenceDetails(");
const route=between("function route(view","function set(view");
const checks="const data=[\n {source:\"nursing\",state:\"AZ\",ccn:\"035171\",release:\"2026-10-28\"},\n {source:\"hospital\",state:\"AZ\",ccn:\"030094\",release:\"2026-11-12\"},\n {source:\"home-health\",state:\"MI\",ccn:\"239074\",release:\"2026-10-21\"},\n {source:\"hospice\",state:\"AK\",ccn:\"021500\",release:\"2026-11-20\"},\n];const p=sharedFacilityEvidenceHref(data), p2=sharedFacilityEvidenceHref([data[1],data[3]]), field=new URLSearchParams(p.split(\"?\")[1]).get(\"providers\").split(\"|\"),got=publicEvidenceBriefReturn;\nconst mk=x=>\"#compare?\"+new URLSearchParams({providers:x}).toString();\nlet n=0;function test(x,y){if(x!==y)throw Error(\"unexpected \"+x+\" / \"+y);n++;}\nfor(const x of data){test(got(x,p),p);test(got(x,undefined),null);}\nfor(const x of [data[0],data[2]])test(got(x,p2),null);\nfor(const x of [mk([...field,field[0]].join(\"|\")),mk(field[0]),p+\"&providers=x\",p+\"&save=1\",p+\"#other\",\"https://example.invalid/\"+p,\"#compare?records=nursing%3AAZ%3A035171&briefs=providers\",p.replace(sourcePins.nursing[3],\"0\".repeat(64)),p.replace(\"035171\",\"35171\"),p.replace(\"AZ%3A035171\",\"MI%3A035171\"),p.replace(\"#compare?\",\"#directory?\")])test(got(data[0],x),null);\ntest(got({...data[0],source:\"hospice\"},p),null);test(got({...data[0],state:\"MI\"},p),null);\ntest(got(data[0],p.replaceAll(\"%3A\",\"%3a\")),p);test(got(data[3],p2),p2);test(got(data[1],p2),p2);\nconsole.log(\"exact candidate return controls\",n);";
new Function(pins+`const baseline={manifest:{jurisdictions:["AZ","MI","AK"]}}, need=(y,s)=>{if(!y)throw Error(s)},key=r=>[r.source,r.state,r.ccn].join(":");`+route+helpers+checks)();
