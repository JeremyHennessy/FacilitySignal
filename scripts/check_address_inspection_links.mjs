import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {join} from "node:path";
import {createHash} from "node:crypto";
import vm from "node:vm";
const [candidate,web,baseline]=process.argv.slice(2);
const code=readFileSync(candidate,"utf8"),old=readFileSync(baseline,"utf8");
const cut=(s,l,r)=>{const i=s.indexOf(l),j=s.indexOf(r,i+1);assert(i>=0&&j>i);return s.slice(i,j)};
const constants=cut(code,"const sourcePins=","const keys=");
const route=cut(code,"function route(","function parse(");
const address=cut(code,"function addressKey(","async function addressResearch");
const oldAddress=cut(old,"function addressKey(","async function addressResearch");
const globals=`const key=r=>r.source+":"+r.state+":"+r.ccn;
const need=(condition,message)=>{if(!condition)throw Error(message)};
const addressLimit="association limit fixture";
const location={href:"https://example.invalid/FacilitySignal/product/",hash:""};
const node=(tag)=>({tag,children:[]});
const link=(text,href)=>({text,href,attrs:{},setAttribute(k,v){this.attrs[k]=v}});
const providerLink=(record,origin)=>({record,origin,children:[]});
const add=(element,...kids)=>{element.children.push(...kids);return element};
const sourceLabel=k=>sourcePins[k][0];
const button=(text,act,cls)=>({text,act,cls,attrs:{},setAttribute(k,v){this.attrs[k]=v}});
let captured=null;
const csv=(filename,rows)=>{captured={filename,rows}};
const single=()=>captured;`;
const context=s=>vm.runInNewContext(constants+route+globals+s+
"\n({sourcePins,reportedAddressGroups,addressMatches,addressExport,single,groupButton:typeof addressGroupExportButton==='undefined'?null:addressGroupExportButton,href:typeof addressInspectionHref==='undefined'?null:addressInspectionHref,node:typeof addressProviderEvidence==='undefined'?null:addressProviderEvidence,focus:typeof addressInspectionReturnFocus==='undefined'?null:addressInspectionReturnFocus,location})",{URL,URLSearchParams});
const cur=context(address),orig=context(oldAddress),records=[];
const pins=Object.entries(cur.sourcePins);
for(const [k,p] of pins){
 const bytes=readFileSync(join(web,"public-directory",k+".json"));
 assert.equal(createHash("sha256").update(bytes).digest("hex"),p[3]);
 const doc=JSON.parse(bytes);assert.equal(doc.source,k);assert.equal(doc.release,p[1]);assert.equal(doc.records.length,p[2]);
 records.push(...doc.records.map(r=>({...r,source:k,release:p[1]})));
}
assert.equal(records.length,48004);
const a=cur.reportedAddressGroups(records), b=orig.reportedAddressGroups(records);
assert.equal(JSON.stringify(a),JSON.stringify(b));
const oldCsv=orig.addressExport(b.shared),newCsv=cur.addressExport(a.shared);
assert.equal(newCsv[0].at(-1),"inspection_dossier_url");
if(orig.href) assert.equal(JSON.stringify(newCsv),JSON.stringify(oldCsv));
else assert.equal(JSON.stringify(newCsv.map(r=>r.slice(0,-1))),JSON.stringify(oldCsv));
const here=cur.location.href;
cur.location.href=here+"?utm_source=address-fixture&ref=nonshareable-fixture#commercial?context=reported-addresses";
const tracked=cur.addressExport(a.shared);
for(const row of tracked.slice(1))for(const i of [11,12,14])assert.equal(new URL(row[i]).search,"");
assert.equal(JSON.stringify(tracked),JSON.stringify(newCsv));
cur.location.href=here;
const groupFiles=new Set();
let csvRow=1;
let routed=0;const kinds={};let example;
for(const group of a.shared){
 const anchor=group[0];
 if(cur.groupButton){
  const title=[anchor.address,anchor.city,anchor.state,anchor.zip].join(", ");
  const action=cur.groupButton(group,title);
  assert.equal(action.text,"Export this address CSV");
  assert.equal(action.attrs["aria-label"],"Export this address CSV: "+title);
  action.act();
  const {filename,rows}=cur.single();
  cur.location.href=here+"?utm_source=address-fixture&ref=nonshareable-fixture#commercial";
  action.act();
  assert.equal(JSON.stringify(cur.single()),JSON.stringify({filename,rows}));
  cur.location.href=here;
  assert.equal(filename,"facilitysignal-address-"+[anchor.source,anchor.state,anchor.ccn].join("-")+".csv");
  assert(!groupFiles.has(filename)); groupFiles.add(filename);
  assert.equal(JSON.stringify(rows),JSON.stringify([newCsv[0],...newCsv.slice(csvRow,csvRow+group.length)]));
 }
 const q=new URLSearchParams({context:"reported-addresses",source:anchor.source,state:anchor.state,ccn:anchor.ccn});
 const direct="#commercial?"+q;
 const filtered="#commercial?"+new URLSearchParams({context:"reported-addresses",state:anchor.state,q:anchor.address,page:"2"});
 for(const r of group){
  const row=newCsv[csvRow++];
  const url=new URL(row.at(-1));
  assert.equal(url.origin,"https://example.invalid");
  assert.equal(url.pathname,"/FacilitySignal/product/");
  assert.equal(url.hash,"#facility?"+new URLSearchParams({source:r.source,state:r.state,ccn:r.ccn,section:"inspections",return:direct}));
  assert.equal(row[12],new URL(direct,cur.location.href).href);
  for(const origin of [direct,filtered]){
    const cell=cur.node(r,origin);
    assert.equal(cell.record,r);assert.equal(cell.origin,origin);
    const action=cell.children[0].children[0];
    const expected="#facility?"+new URLSearchParams({source:r.source,state:r.state,ccn:r.ccn,section:"inspections",return:origin});
    assert.equal(action.href,expected);
    assert.equal(action.text,"Review inspections");
    assert.equal(action.attrs["aria-label"],"Review inspections for "+r.name+" ("+cur.sourcePins[r.source][0]+", "+r.state+" "+r.ccn+")");
    assert.equal(cur.href(r,origin),expected);
    assert.equal(action.attrs["data-address-inspection-provider"],[r.source,r.state,r.ccn].join(":"));
    cur.location.hash=origin;
    const url=cur.location.href, event={oldURL:url+expected,newURL:url+origin};
    const restored=cur.focus(event);
    assert.equal(restored.key,[r.source,r.state,r.ccn].join(":"));
    assert.equal(restored.origin,origin);
    assert.equal(cur.focus({...event,oldURL:event.oldURL+"&section=inspections"}),null);
    assert.equal(cur.focus({...event,oldURL:event.oldURL.replace("section=inspections","section=overview")}),null);
    assert.equal(cur.focus({...event,newURL:event.newURL.replace("example.invalid","other.invalid")}),null);
    assert.equal(cur.focus({...event,newURL:url+"#commercial?context=nursing-systems"}),null);
    cur.location.hash="#directory";
    assert.equal(cur.focus(event),null);
    routed++;
  }
  kinds[r.source]=(kinds[r.source]??0)+1;
 }
 if(!example&&group.some(r=>r.source==="hospital")&&group.some(r=>r.source==="nursing"))example={direct,links:group.map(r=>({source:r.source,state:r.state,ccn:r.ccn,href:cur.href(r,direct)}))};
}
assert.equal(Object.keys(kinds).length,7);
assert.equal(csvRow,newCsv.length);
assert.equal(new Set(newCsv.slice(1).map(r=>r.at(-1))).size,csvRow-1);
assert(code.includes("group.map(r=>[addressProviderEvidence(r,origin),"));
assert(code.includes('select(items.some(x=>x.id===p.section)?p.section:"overview",false);'));
console.log(JSON.stringify({records:records.length,groups:a.shared.length,outside:a.skipped,routed,kinds,example,existingCsvColumnsUnchanged:true,inspectionDossierUrls:csvRow-1,individualAddressFiles:groupFiles.size}));
