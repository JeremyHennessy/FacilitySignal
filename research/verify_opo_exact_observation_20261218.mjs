import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import fs from 'node:fs';
import vm from 'node:vm';

const site=fs.readFileSync(process.argv[2]??'product/product.js','utf8');
const data=fs.readFileSync(process.argv[3]??'web/cms-qcor-opo/shards/observations.json');
assert.equal(createHash('sha256').update(data).digest('hex'),
 'b7213eccf433f5b797aa43ec6d8fbde4625010e951a05b7302dfa3c77f46fc31');
const {rows,source_sha256:opoSource}=JSON.parse(data);
assert.equal(rows.length,917);
const source=site.slice(site.indexOf('function opoSurveyRef('),site.indexOf('const opoBookmarkStore='));
const exportHelper=site.slice(site.indexOf('function opoObservationExport('),site.indexOf('function renderOpo('));
const fields=JSON.parse(data.toString()).rows[0].length;
const manifest = JSON.parse(fs.readFileSync(process.argv[4]??'web/cms-qcor-opo/manifest.json','utf8'));
const pin=manifest.shards.observations;
assert.equal(pin.sha256,createHash('sha256').update(data).digest('hex'));
assert.equal(pin.bytes,data.length);
assert.equal(manifest.source.source_sha256,opoSource);
const capture=manifest.source.source_capture;
assert.equal(manifest.source.fields.length,fields);

const context=vm.createContext({
 URLSearchParams,opoSource,opoFields:manifest.source.fields,opoSurveyKeys:['state','ccn','event','date','edition'],
 opoProvider:x=>/^[0-9]{2}P[0-9]{3}$/.test(x),
 fiscalDate:s=>/^\d{4}-\d{2}-\d{2}$/.test(s)&&new Date(s).toISOString().slice(0,10)===s
});
vm.runInContext(source+exportHelper,context);
const plain=x=>JSON.parse(JSON.stringify(x));
const header=['source_id','source_sha256','source_capture',...manifest.source.fields];
let rowExports=0,groupExports=0;
const params=(x,row=x[0])=>new URLSearchParams({state:x[6],ccn:x[1],event:x[2],date:x[3],edition:opoSource,row:String(row)});
let links=0,refusals=0,returns=0;
for(const x of rows){
 const p=params(x), ref=context.opoRowRequest(p);
 const expected=rows.filter(y=>y[6]===x[6]&&y[1]===x[1]&&y[2]===x[2]&&y[3]===x[3]);
 const resolved=rows.filter(y=>context.opoSurveyMatches(y,ref.ref));
 assert.deepEqual(resolved,expected);
 assert.equal(context.opoRequestedObservation(resolved,ref.ordinal),x);
 const exported=plain(context.opoObservationExport([x],capture));
 assert.deepEqual(exported,[header,['FS-021',opoSource,capture,...x]]);rowExports++;
 assert.deepEqual(plain(context.opoObservationExport(resolved,capture)),
    [header,...expected.map(row=>['FS-021',opoSource,capture,...row])]);groupExports++;

 const base='#opo-regulatory?';
 assert.equal(context.opoSurveyRegistryReturn(base+p,x[1],x[6],rows)?.row,String(x[0]));returns++;
 const other=rows.find(y=>!expected.includes(y));
 const reject=params(x,other[0]);
 assert.equal(context.opoRequestedObservation(resolved,context.opoRowRequest(reject).ordinal),null);
 assert.equal(context.opoSurveyRegistryReturn(base+reject,x[1],x[6],rows),null);refusals+=2;
 p.delete('row');
 assert.equal(context.opoRowRequest(p).ordinal,null);
 assert.equal(context.opoSurveyRegistryReturn(base+p,x[1],x[6],rows)?.row,undefined);
 links++;
}
for(const q of ['row=4','row=4&row=5','row=001','row=-1','row=0','row=1','row=1000','event=abc&row=4']){
 assert.equal(context.opoRowRequest(new URLSearchParams(q)),null);refusals++;
}
console.log(JSON.stringify({links,refusals,returns,stable_group_urls:links,rowExports,groupExports}));
