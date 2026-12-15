import assert from "node:assert/strict";
import fs from "node:fs";
import vm from "node:vm";
const source=fs.readFileSync(new URL("../product/product.js",import.meta.url),"utf8");
const defs=source.slice(source.indexOf("function hospitalEarlierWaterRows("),source.indexOf("/* A source-native reading view"));
const fiscal=source.split("\n").find(s=>s.startsWith("function fiscalDate(v)"));
const captured=[];const elem=(tag,cls,msg)=>({tag,cls,msg,children:[],append(...v){this.children.push(...v)},replaceChildren(...v){this.children=v}});
const c={node:elem,panel:(title,...children)=>Object.assign(elem("panel"),{title,children}),add:(x,...children)=>{x.append(...children);return x},
 n:String,button:(name,run)=>({name,run}),link:(name,href)=>({name,href}),route:(name,q)=>({name,q}),
 namedTable:(id,label,cols,items)=>({id,label,cols,items}),csv:(name,rows)=>captured.push({name,rows}),
 hospitalQcorSource:"known-source-sha",hospitalQcorFields:["ordinal","event","date","survey_type","tag","description","tag_type","kind","subtype"]};
vm.createContext(c);vm.runInContext(fiscal+"\n"+defs,c);
const row=(i,d,e="A0750",t="Standard",k="tag",b="Short Term",event="SOURCE")=>[i,event,d,"Complaint",e,"source-only description",t,k,b];
const anchor=row(70,"2026-05-14");
const pool=[row(2,"2024-02-29"),row(5,"2025-04-02"),row(1,"2024-02-29",undefined,undefined,undefined,undefined,""),row(4,"2026-05-14"),anchor,row(6,"2026-06-22"),row(7,"2025-04-02","A0751"),row(8,"2025-04-02","A0750","Condition"),row(9,"2025-04-02","A0750","Standard","memo"),row(10,"2025-04-02","A0750","Standard","tag","Rehab"),row(11,"2025-02-29"),row(12,"")];
const ords=x=>Array.from(x,r=>r[0]);
assert.deepEqual(ords(c.hospitalEarlierWaterRows(pool,anchor)),[5,1,2]);
assert.deepEqual(ords(c.hospitalEarlierWaterRows(pool,row(70,"invalid"))),[]);
const m={source:{source_capture:"verified-capture"}},back={state:"NY",ccn:"330204",page:"2"},scope={source:"hospital",timeline_focus:"1"};
const panel=c.hospitalEarlierWaterPanel({rows:pool},anchor,m,back,scope,"exact candidate");
const exportButton=panel.children.find(x=>x.name==="Export earlier A0750 rows (CSV)");
assert.ok(exportButton);exportButton.run();
assert.equal(captured[0].name,"facilitysignal-qcor-a0750-history-NY-330204-70.csv");
const body=Array.from(captured[0].rows).slice(1);assert.deepEqual(body.map(r=>r[8]),[5,1,2]);
assert.deepEqual(Array.from(body[0].slice(0,8)),["FS-020","known-source-sha","verified-capture","330204","NY","exact candidate",70,"2026-05-14"]);
const table=panel.children.at(-1).children[0];assert.equal(table.items[1][1],"Not reported");
assert.deepEqual(JSON.parse(JSON.stringify(table.items[0][2].href.q)),{...back,...scope,ordinal:5});
assert.equal(c.hospitalEarlierWaterPanel({rows:[anchor]},anchor,m,back,scope,"exact").children.some(x=>x.name),false);
console.log("Hospital A0750 history source rows, refusals, exact links and export pass");
