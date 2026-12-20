import fs from 'node:fs';
import {createHash} from 'node:crypto';
import {patchPortablePsiMeasure} from './portable-exact-psi-measure-candidate-20261220.mjs';
const [js,root]=process.argv.slice(2);
const data={};
for(const [p,pin] of Object.entries({
 'cms-hospital-remaining-structured/manifest.json':'29cc4cce39e7a4f1a10c07d00b58473cf9e208f2ba6b787f927134b3fff93c0c',
 'cms-hospital-remaining-structured/shards/remaining-psi-precision-matched-IL.json':'50e2b8ad9490288e51a7e55cb41f7b766e7e1f998f1590f4dedaf96b2a0866e8',
 'public-directory/hospital.json':'222096b1bf7cfbfcb37c4c6375d6ba686c6e3ccdd7af47c542bfb91ad34d621a'
})){
 const b=fs.readFileSync(root+'/'+p);
 if(createHash('sha256').update(b).digest('hex')!==pin)throw Error('Wrong exact source '+p);
 data[p]=JSON.parse(b)
}
await verify(fs.readFileSync(js,'utf8'),data,patchPortablePsiMeasure,URLSearchParams,console);
async function verify(orig,data,patch,URLSearchParams,console){
 const k='remaining-psi-precision',path='cms-hospital-remaining-structured/shards/remaining-psi-precision-matched-IL.json';
 const rows=data[path].rows.map(([o,...inds])=>[o,inds.map(i=>data[path].dictionary[i])]);
 const dirs=data['public-directory/hospital.json'].records.map(x=>({...x,source:'hospital'}));
 const text=patch(orig),pick=(a,b)=>text.slice(text.indexOf(a),text.indexOf(b,text.indexOf(a)));
 const code=pick('function route(view','\n')+'\n'+pick('function providerLink(','\n')+'\n'+pick('function catalogSortMode','function catalogResearchOrigin')+pick('const finalCatalogPacks=','async function appendFinalCatalog(');
 let count=0;const eq=(a,b)=>{if(JSON.stringify(a)!==JSON.stringify(b))throw Error(JSON.stringify([a,b]).slice(0,450));count++};
 const arg=async(hash)=>{
  const location={hash},hist=[],exports=[];
  const history={state:null,replaceState:(_,unused,x)=>{hist.push(x);location.hash=x}};
  const node=(tag,css,value)=>({tag,value,children:[],classList:{add(){}},append(...x){this.children.push(...x)},replaceChildren(...x){this.children=x},get lastElementChild(){return this.children.at(-1)},insertBefore(x,y){this.children.splice(this.children.indexOf(y),0,x)},addEventListener(k,fn){this[k]=fn},scrollIntoView(){}});
  const field=(label,name,v,choices)=>{const input={value:v,choices};return {input,querySelector:()=>input}};
  const add=(first,...x)=>{first.append(...x);return first};
  const app=node('main'),a={URLSearchParams,history,location,node,field,add,app,serial:1,baseline:{manifest:{jurisdictions:['IL','IN']}},stateOpts:()=>[],button:(value,fn)=>({value,fn}),need:(ok,msg)=>{if(!ok)throw Error(msg)},n:String,sourceLabel:String,generalValue:String,panel:(title,...x)=>add(node('section',null,title),...x),facts:x=>x,link:(label,href)=>({label,href}),pagehead:(...x)=>x,table:(headers,rows)=>({headers,rows}),csv:(name,cells)=>exports.push([name,cells]),directory:async()=>dirs,exact:async(p,pin)=>{if(!data[p])throw Error('Unreplayed path '+p);return data[p]}};
  const research=new Function(...Object.keys(a),code+';return finalCatalogResearch')(...Object.values(a));
  const p=Object.fromEntries(new URLSearchParams(hash.split('?')[1]));
  await research(p,{aborted:false},1);
  const [form,result]=app.children.at(-1).children.slice(-2);
  return {location,hist,export:()=>{result.children[1].fn();return exports.at(-1)},rows:()=>result.children[2].rows,
   submit:(q,s,m)=>{form.children[0].input.value=q;form.children[1].input.value=s;form.children[2].input.value=m;form.submit({preventDefault(){}})},
   page:t=>result.children[3].children.find(x=>x.value===t)?.fn()};
 };
 const base='#hospital-final-catalog?kind='+k+'&state=IL';
 const w=await arg(base);eq(w.hist,[]);
 w.submit('HOSPITAL','field:1','PSI_03');w.page('Next');
 const exp=rows.filter(([o,v])=>v[7]==='PSI_03'&&v.some(x=>x.toLowerCase().includes('hospital'))).sort((a,b)=>a[1][1].localeCompare(b[1][1])||a[0]-b[0]);
 eq(w.rows().map(r=>r[0]),exp.slice(25,50).map(r=>r[0]));
 const provider=Object.fromEntries(new URLSearchParams(w.rows()[0][1].children[0].href.split('?')[1]));
 eq(provider.state,'IL');eq(provider.ccn,exp[25][1][0]);eq(provider.return,w.location.hash);
 const back=Object.fromEntries(new URLSearchParams(provider.return.split('?')[1]));
 eq(back,{kind:k,state:'IL',q:'HOSPITAL',measure:'PSI_03',sort:'field:1',page:'2'});
 const line=orig.split('\n').find(l=>l.startsWith('async function facility('));
 const safeBack=new Function('p','r','route','return '+line.slice(line.indexOf('const back=')+11,-1));
 eq(safeBack(provider,{},()=>{throw Error('Unexpected fallback')}),provider.return);
 const re=await arg(provider.return);
 eq(re.hist,[]);eq(re.rows().map(r=>r[0]),w.rows().map(r=>r[0]));eq(re.export(),w.export());
 eq(re.export()[1].slice(1).map(r=>[r[3],r.slice(4)]),exp);
 w.submit('','ordinal','');eq(new URLSearchParams(w.location.hash.split('?')[1]).has('measure'),false);
 for(const [url,msg] of [[base+'&measure=PSI_0','Exact patient-safety measure is not available in this selected scope'],['#hospital-final-catalog?kind=remaining-reh-imaging-national&measure=PSI_03','Invalid exact patient-safety route']]){
  let actual='';try{await arg(url)}catch(e){actual=e.message}eq(actual,msg);
 }
 console.log(JSON.stringify({checks:count,exactFilteredRows:exp.length,ordinal:exp[25][0],ccn:provider.ccn}));
}
