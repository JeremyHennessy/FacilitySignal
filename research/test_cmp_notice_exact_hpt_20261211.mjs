import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';

const [before, after, fixturePath] = process.argv.slice(2);
const {cmp,hpt:hptSource,refs,shards,pointers,jurisdictions} = JSON.parse(readFileSync(fixturePath,'utf8'));
const cmpRefStates={pdf_path_qualified:'Official PDF path qualified; contents not retrieved',
                    unresolved_non_pdf_suffix:'Document reference unresolved'};
function extract(code, fn) {
 const x=code.indexOf('\nfunction '+fn+'(');
 assert.notEqual(x,-1,fn);
 const y=/\n(?:async )?function /.exec(code.slice(x+2));
 assert.ok(y,fn);
 return code.slice(x+1,x+2+y.index);
}
function replay(path, proposed) {
 const code=readFileSync(path,'utf8');
 const anchor=code.match(/const cmpActionPointers=Object\.freeze\(\{[\s\S]*?\}\);/);
 const names=['route','renderCmp',...(proposed?
   ['cmpReferenceLink','cmpReferencePath','cmpReferenceCsv','cmpExactHptHref','cmpActionCell','hptExactActionSelection','hptExactActionRow']:[])];
 const shell=()=>({append(){},addEventListener(){},setAttribute(){},replaceChildren(){},dataset:{}});
 let tableRows, exportRows, exportButton;
 const env={URLSearchParams,hptSource,cmpSource:cmp.source.source_sha256,cmpRefStates,
   cmpTitle:'Historical CMP',baseline:{manifest:{jurisdictions}},
   need(ok,msg){if(!ok)throw Error(msg);},
   node:shell,add:shell,field:shell,facts:shell,controls:shell,cmpLimit:shell,provenance:shell,
   sourceLabel:k=>k,n:x=>String(x),
   FormData:class {get(k){return k==='cmp_q'?'':'all';}},
   link:(label,href)=>({label,href,setAttribute(k,v){this[k]=v;}}),
   table:(_labels,rows)=>{tableRows=rows;return shell();},
   button:(_label,handler)=>{exportButton=handler;return shell();},
   csv:(_name,rows)=>{exportRows=rows;},
 };
 const start=proposed?code.match(/^const cmpCsvHeader=.*$/m)[0]+anchor[0]+'\n':'';
 const x=vm.runInNewContext(start+names.map(k=>extract(code,k)).join('\n')+'\n;({'+names.join(',')+
  (proposed?',cmpActionPointers':'')+'})',env);
 x.renderCmp(shell(),refs,cmp); exportButton();
 return {...x,tableRows,exportRows};
}
const a=replay(before,false), b=replay(after,true);
assert.equal(JSON.stringify(b.exportRows),JSON.stringify(a.exportRows));
assert.equal(JSON.stringify(b.cmpActionPointers),JSON.stringify(pointers));
assert.equal(b.tableRows.length,29); assert.equal(a.tableRows.length,29);
let linked=0, none=0, guards=0, indirect=0;
for(const [i,f] of refs.entries()){
 const x=a.tableRows[i], y=b.tableRows[i];
 const omit=(r)=>JSON.stringify(Array.from(r).filter((_,j)=>j!==7));
 assert.equal(y[1].label,String(x[1]));
 assert.equal(y[1]["aria-label"],"Open exact reference "+f.ordinal+"."+f.reference);
 assert.equal(y[1].href,"#cmp-notice?"+new URLSearchParams({row:f.ordinal,ref:f.reference,edition:cmp.source.source_sha256}));
 assert.equal(omit(x),omit(y.map((v,j)=>j===1?Number(v.label):v)));
 if(f.candidate){indirect++;assert.ok(y[8].href.startsWith('#facility?'));}
 if(!f.actions.length){
   assert.equal(y[7],'No exact action candidate');none++;continue;
 }
 const ordinal=f.actions[0],[state,caseId,date]=pointers[ordinal], row=y[7];
 assert.equal(String(ordinal),x[7]); assert.equal(row.label,'Action row '+ordinal);
 const link=b.hptExactActionSelection(row.href);
 assert.deepEqual({...link},{state,caseId,ordinal,edition:hptSource});
 const found=b.hptExactActionRow(shards[state],link);
 assert.equal(found[9],'CMP Notice');assert.equal(found[10],date);
 assert.equal(found[0],ordinal);assert.equal(date,f.day);
 assert.equal(b.cmpExactHptHref({...f,day:'1900-01-01'}),'');
 assert.equal(b.cmpExactHptHref({...f,actions:[String(ordinal)]}),'');
 assert.equal(b.cmpExactHptHref({...f,actions:[13355]}),'');
 assert.equal(b.cmpExactHptHref({...f,actions:[ordinal,ordinal]}),'');
 assert.equal(b.hptExactActionRow(shards[state],{...link,caseId:caseId==='1'?'2':'1'}),null);
 assert.throws(()=>b.hptExactActionSelection(row.href.replace(hptSource,'0'.repeat(64))),/No broader lookup/);
 const other=state==='AL'?'TX':'AL';
 assert.equal(b.hptExactActionRow(shards[other],{...link,state:other}),null);
 guards+=7;
 linked++;
}
assert.equal(linked,17);assert.equal(none,12);assert.equal(indirect,1);
assert.equal(b.exportRows.length,30);
console.log(JSON.stringify({actionLinks:linked,unmatched: none,indirect,guards,csvRecords:b.exportRows.length-1,browserCandidateVerified:false},null,2));
