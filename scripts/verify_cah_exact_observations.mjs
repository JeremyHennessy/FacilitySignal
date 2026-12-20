import fs from 'node:fs';
import {createHash} from 'node:crypto';
const [filename,root]=process.argv.slice(2), read=(p,pin)=>{
 const b=fs.readFileSync(root+'/'+p);
 if(createHash('sha256').update(b).digest('hex')!==pin)throw Error('Unpinned '+p);
 return JSON.parse(b);
};
const pin='ee1bbc91c01ead95af58838a1d6c4733fdbd0aff5e91e5662441618cd8a3dd38';
const source='3155a2152874f5b89767de4834b6e500dcaeed78020a6350b6078c824089c386';
const dirpin='222096b1bf7cfbfcb37c4c6375d6ba686c6e3ccdd7af47c542bfb91ad34d621a';
const M=read('cms-qcor-cah/manifest.json',pin);
const dir=read('public-directory/hospital.json',dirpin).records;
const dirm=read('public-directory/manifest.json','fa392edb9108636fd4c2293147c7832fc5734759a6524bc2cdb321c8958c343b');
const states=Object.keys(M.shards).sort();
const byState=Object.fromEntries(states.map(st=>[st,read('cms-qcor-cah/shards/'+st+'.json',M.shards[st].sha256)]));
const patched=fs.readFileSync(filename,'utf8');new Function(patched);
const routeAt=patched.indexOf('function route(view'),route=patched.slice(routeAt,patched.indexOf('\n',routeAt));
const code=patched.slice(patched.indexOf('const cahPin='),patched.indexOf('async function appendCah('));
const q=x=>Object.fromEntries(new URLSearchParams(x.slice(x.indexOf('?')+1)));
const getParams=x=>new URLSearchParams(x.slice(x.indexOf('?')+1));
const tags=(v,t)=>Array.isArray(v)?v.flatMap(w=>tags(w,t)):!v||typeof v!=='object'?[]:[...(v.tag===t?[v]:[]),...tags(v.children??v.rows??[],t)];
let checks=0,rows=0,unmatched=0,memo=0; const keys=new Set(), ordinals=new Set(), links=new Set();
function eq(a,b){if(JSON.stringify(a)!==JSON.stringify(b))throw Error(JSON.stringify([a,b]).slice(0,410));checks++}
const boot=(hash='#cah-regulatory')=>{
 const node=(tag,cls,value)=>({tag,cls,value,children:[],dataset:{},style:{},append(...v){this.children.push(...v)},replaceChildren(...v){this.children=v},setAttribute(k,v){this[k]=v},addEventListener(k,v){this[k]=v}});
 const add=(x,...v)=>{x.append(...v);return x},app=node('main'),out=[],calls=[];
 const location={hash,origin:'https://jeremyhennessy.github.io',pathname:'/FacilitySignal/product/',search:'?utm_source=test'};
 const ctx={app,location,URL,URLSearchParams,n:String,node,add,controls:()=>node('controls'),need:(x,e)=>{if(!x)throw Error(e)},
  button:(value,fn)=>({tag:'button',value,fn}),link:(value,href)=>({...node('a',null,value),href}),
  pagehead:(...a)=>a,panel:(title,...a)=>add(node('section',null,title),...a),facts:x=>x,table:(header,rows)=>({tag:'table',header,rows}),
  provenance:(label,href)=>({tag:'source',label,href}),baseline:{manifest:dirm},sourcePins:{hospital:[null,null,null,dirpin]},
  extensionQcorPin:M.source.prior_reduced_manifest_sha256,extensionQcorSources:{'FS-023':[null,M.source.prior_reduced_source_sha256]},
  exactObjectKeys:(x,y)=>JSON.stringify(Object.keys(x).sort())===JSON.stringify([...y].sort()),
  extensionQcorKey:(sid,c)=>sid==='FS-023'&&/^[A-Z0-9]{6}$/.test(c),
  fiscalDate:s=>/^\d{4}-\d{2}-\d{2}$/.test(s)&&new Date(s).toISOString().slice(0,10)===s,
  directory:async()=>dir, serial:1, history:{state:null},csv:(filename,rows)=>out.push({filename,rows}),
  field:(label,_,value)=>{const v=node('input',null,value);return {tag:'label',value,querySelector:()=>v}},
  exact:async(path,digest)=>{calls.push(path);if(path==='cms-qcor-cah/manifest.json'&&digest===pin)return M;
    const st=path.split('/').at(-1).slice(0,2);if(digest===M.shards[st]?.sha256&&byState[st])return byState[st];throw Error('Unavailable verified fixture')}
 };
 return {...new Function(...Object.keys(ctx),route+'\n'+code+'\nreturn {cahResearch,cahObservationRef,cahObservationHref,cahExportObservations,cahSurveyRowRef,cahManifest,cahLoadRows}')(...Object.values(ctx)),app,out,calls};
};
const A=boot(),m=await A.cahManifest({}),sample=await A.cahLoadRows(m,states,{});
for(const x of sample){
 const href=A.cahObservationHref(x);
 eq(keys.has(x[4]+":"+x[0]),false);keys.add(x[4]+":"+x[0]);
 eq(ordinals.has(x[0]),false);ordinals.add(x[0]);
 eq(links.has(href),false);links.add(href);
 const exact=A.cahObservationRef(getParams(href));
 eq(exact,{shard:x[4],row:x[0]});
 eq(q(href),{shard:x[4],row:String(x[0]),edition:'FS-023',sha:source});
 if(x[12]==='no_ccn_candidate')unmatched++;if(x[11]==='memo')memo++;rows++;
}
eq(rows,56226);eq(states.length,45);eq(Math.min(...ordinals),2);eq(Math.max(...ordinals),56227);
A.cahExportObservations(m,sample);
eq(A.out[0].rows[0].slice(4,-1),M.source.fields);
for(const [i,x] of sample.entries()){
 const r=A.out[0].rows[i+1];
 eq(r.slice(4,-1),x);eq(r.at(-1),'https://jeremyhennessy.github.io/FacilitySignal/product/'+A.cahObservationHref(x));
}
const controls=[
 sample.find(x=>x[12]==='one_exact_ccn_state_candidate'&&x[11]==='nonmemo_tag'),
 sample.find(x=>x[12]==='no_ccn_candidate'&&x[11]==='nonmemo_tag'),
 sample.find(x=>x[11]==='memo'),sample.find(x=>x[6]===null)
];
for(const x of controls){
 if(!x)throw Error('Required scope missing');
 const href=A.cahObservationHref(x),t=boot(href);
 await t.cahResearch(q(href),{},1);
 const pane=t.app.children.find(x=>x.id==='cah-history');
 eq(pane.dataset.ready,'true');
 eq(t.calls,['cms-qcor-cah/manifest.json','cms-qcor-cah/shards/'+x[4]+'.json']);
 eq(tags(pane,'table')[0].rows.map(row=>row[1]),x.map(v=>v===null?'Not retained':String(v)));
 eq(tags(pane,'a').filter(a=>a.href.startsWith('#facility')).length,x[12]==='no_ccn_candidate'?0:1);
 const group=tags(pane,'a').find(a=>a.value==='Open containing CAH survey group');
 eq(q(group.href),A.cahSurveyRowRef(x));
 tags(pane,'button').find(a=>a.value==='Export this CAH observation').fn();
 eq(t.out[0].rows.length,2);eq(t.out[0].rows[1].slice(4,-1),x);
}
const ref=A.cahObservationHref(controls[0]);
for(const href of [ref+'&row=2',ref.replace('edition=FS-023','edition=FS-024'),ref.replace(source,'00'),ref.replace(/row=\d+/,'row=1'),ref.replace(/shard=[A-Z]{2}/,'shard=ZZ'),ref.replace(/shard=[A-Z]{2}/,'shard=IL'),ref+'&ccn=abcdef']){
 const t=boot(href);await t.cahResearch(q(href),{},1);
 const pane=t.app.children.find(x=>x.id==='cah-history');
 eq(pane.dataset.ready,'invalid');eq(tags(pane,'table').length,0);
}
const oldGroup=routeFromGroup(A.cahSurveyRowRef(controls[0]));
function routeFromGroup(g){return '#cah-regulatory?'+new URLSearchParams(g)}
const old=boot(oldGroup);await old.cahResearch(q(oldGroup),{},1);
eq(old.app.children.find(x=>x.id==='cah-history').dataset.ready,'true');
eq(tags(old.app,'a').some(x=>x['aria-label']?.startsWith('Open exact CAH observation ')),true);
console.log(JSON.stringify({checks,rows,jurisdictions:states.length,unmatched,memo,exactDetails:controls.length}));
