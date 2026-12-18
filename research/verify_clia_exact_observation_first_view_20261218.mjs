import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {runInNewContext} from 'node:vm';
const program=readFileSync(process.argv[2],'utf8');
const take=(a,b)=>program.slice(program.indexOf(a),program.indexOf(b,program.indexOf(a)));
const start=program.indexOf('const cliaSurveyRoot='),end=program.indexOf('function cliaSurveyUnavailable',start);
const edition=program.match(/cliaSurveySource="([a-f0-9]+)"/)[1];
const exact={state:"LA",clia:"19D0461975",event:"EFXF11",date:"2018-08-23",edition};
const row=[65267,exact.clia,exact.event,exact.date,'D6054','nonmemo_tag','LA','qualified_postal_code','clia_registry_candidate',274628];
const other=[65268,exact.clia,'ABC123','2019-01-01','D6054','nonmemo_tag','LA','qualified_postal_code','clia_registry_candidate',274628];
class E{
 constructor(name,text){Object.assign(this,{name,text,children:[],dataset:{},attrs:{},isConnected:true});}
 append(...kids){for(const k of kids){this.children.push(k);k.parent=this;}}
 insertBefore(x,y){const i=this.children.indexOf(y);assert.ok(i>=0);this.children.splice(i,0,x);x.parent=this;}
 replaceChildren(...x){this.children.length=0;this.append(...x);}
 setAttribute(k,v){this.attrs[k]=v;}
 get firstElementChild(){return this.children[0];}
 addEventListener(){}
 focus(){focused=this;}
 scrollIntoView(){scrolled=this;}
 remove(){this.parent.children=this.parent.children.filter(x=>x!==this);}
}
const node=(a,_b,c)=>new E(a,c), add=(e,...x)=>(e.append(...x),e), app=new E('main');
let focused,scrolled,mode,output=[];
const location={},sandbox={URLSearchParams,app,location,history:{},serial:9,node,add,need:v=>assert.ok(v),
 pagehead:(_a,b)=>new E('h1',b),panel:(title,...kids)=>add(new E('section',title),...kids),
 button:(_a)=>new E('button'),link:(a)=>new E('a',a),facts:()=>new E('dl'),n:String,
 table:()=>new E('table'),field:()=>add(new E('field'),new E('input')),
 provenance:()=>new E('provenance'), appendExactCliaRegistry:async()=>{output.push('registry');},
 cliaSurveyManifest:async()=>{if(mode==='fail')throw Error('unavailable'); return {shards:{LA:{}},summary:{survey_date_min:'2010-01-01',survey_date_max:'2025-01-01'},source:{source_capture:'2026-12-03T00:00:00Z',certification_period:'2026-07-01/2026-09-30',source_url:'example'}};},
 cliaSurveyShard:async()=>{if(mode==='stale')sandbox.serial++;return [row,other];}};
const code=program.split('\n').filter(x=>x.startsWith('function route(')||x.startsWith('function fiscalDate(')).join('\n')+'\n'
 +program.slice(start,program.indexOf('async function cliaSurveyManifest',start))+
 take('function cliaExactObservation(rows','function cliaEarlierTagRows')+
 take('function cliaSurveyUnavailable','async function cliaSurveyResearch')+
 take('async function cliaSurveyResearch','async function appendCliaSurvey');
const endRoute=code.indexOf('async function cliaSurveyResearch');
const startOfNextFunction=code.indexOf('\nasync function ',endRoute+1);
const readyCode=startOfNextFunction>=0?code.slice(0,startOfNextFunction):code;
const render=runInNewContext(readyCode.replace('cliaEarlierTagPanel(m,exactGroup,rows,stateRows)','node("section",null,"Earlier tags")')+
 '\nfunction renderCliaSurveyRows(sec){sec.append(node("section",null,"Matching rows and export"))}\ncliaSurveyResearch',sandbox);
const query=(ordinal)=>new URLSearchParams(ordinal===undefined?exact:{...exact,source_row:String(ordinal)});
for(const [kind,ord,expected] of [['normal',row[0],true],['normal',undefined,false],['normal',other[0],false],['stale',row[0],false],['fail',row[0],false]]){
 mode=kind;sandbox.serial=9;focused=scrolled=null;output=[];app.replaceChildren();
 const q=query(ord);location.hash='#clia-regulatory?'+q;
 await render(Object.fromEntries(q),{aborted:false},9);
 const card=app.children.find(e=>e.id==='clia-exact-source-observation');
 assert.equal(Boolean(card),expected);
 if(expected){
  assert.deepEqual(app.children.map(e=>e.text??e.id??null),['CLIA laboratory survey research','clia-exact-source-observation','Related research','Historical CMS CLIA laboratory survey evidence']);
  assert.equal(card.attrs['aria-labelledby'],focused.id);assert.equal(focused.tabIndex,-1);assert.equal(focused.text,'Requested CLIA source observation');assert.equal(scrolled,focused);
 }else{assert.equal(focused,null);assert.equal(scrolled,null);}
 const renderedParent=app.children.find(e=>e.id==='clia-history');
 if(kind==='normal'&&ord!==other[0]){assert.equal(renderedParent.dataset.ready,'true');assert.deepEqual(output,['registry']);}
 if(kind==='normal'&&ord===other[0])assert.equal(renderedParent.dataset.ready,'invalid');
 if(kind==='fail')assert.equal(renderedParent.dataset.ready,'error');
}
console.log('Five route/focus cases passed');
