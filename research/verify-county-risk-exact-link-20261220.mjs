import fs from 'node:fs';
import {createHash} from 'node:crypto';
import {patchCountyEvidenceLinks} from './county-risk-exact-link-candidate-20261220.mjs';
const [js,county,directory]=process.argv.slice(2);
const read=(file,hash)=>{const b=fs.readFileSync(file);if(createHash('sha256').update(b).digest('hex')!==hash)throw Error('Wrong source pin');return JSON.parse(b)};
await verify(fs.readFileSync(js,'utf8'),read(county,'0b765490a5f106b66920c58a4de3a923441ff686f32b82c0ec097b31f06e117c'),read(directory,'fa392edb9108636fd4c2293147c7832fc5734759a6524bc2cdb321c8958c343b'),patchCountyEvidenceLinks,URLSearchParams,console);
async function verify(original,source,directory,patch,URLSearchParams,console){
 const pin='0b765490a5f106b66920c58a4de3a923441ff686f32b82c0ec097b31f06e117c';
 function env(text){
  const start=text.indexOf('const countyPin='),end=text.indexOf('// Market contexts',start),route=text.slice(text.indexOf('function route(view'),text.indexOf('\n',text.indexOf('function route(view')));
  const node=(tag,cls,value)=>({tag,cls,value,children:[],append(...v){this.children.push(...v)},addEventListener(k,fn){this[k]=fn}});
  const add=(first,...v)=>{first.append(...v);return first};
  const app=node('main'),out=[];
  const location={origin:'https://jeremyhennessy.github.io',pathname:'/FacilitySignal/product/',search:'?utm_source=example'};
  const ctx={app,location,URLSearchParams,node,add,need:(x,m)=>{if(!x)throw Error(m)},exact:async(path,hash)=>{if(path!=='fema-county-reference.json'||hash!==pin)throw Error('Unpinned source');return source},baseline:{manifest:directory},serial:1,panel:(name,...v)=>add(node('panel',null,name),...v),pagehead:(...v)=>v,table:(h,r)=>({tag:'table',h,r}),facts:x=>x,button:(value,fn)=>({tag:'button',value,fn}),link:(value,href)=>({tag:'a',value,href}),controls:()=>node('controls'),n:String,field:x=>x,stateOpts:()=>[],csv:(name,rows)=>out.push({name,rows})};
  const a=new Function(...Object.keys(ctx),route+'\n'+text.slice(start,end)+';return {countyEvidence,countyResearch'+(text.includes('function exactCountyEvidenceRoute')?',exactCountyEvidenceRoute,selectedCountyEvidence':'')+'}')(...Object.values(ctx));
  return {...a,out,app};
 }
 let checks=0;const eq=(a,b)=>{if(JSON.stringify(a)!==JSON.stringify(b))throw Error(JSON.stringify([a,b]).slice(0,450));checks++};
 const get=(u)=>Object.fromEntries(new URLSearchParams(u.split('?')[1]||''));
 const collect=(v,tag)=>v?.tag===tag?[v]:[...(v?.children??[])].flatMap(x=>collect(x,tag));
 const before=env(original);await before.countyResearch({state:'CA',fips:'36061'},{},1);
 eq(before.app.children[1].value,'New York County · NY');
 const a=env(patch(original)),d=await a.countyEvidence({});eq(d.counties.length,3232);eq(d.hazards.length,19);
 for(const row of d.counties){
  const p=get(a.exactCountyEvidenceRoute(row));eq(p,{state:row[1],fips:row[0],pin});
  eq(a.selectedCountyEvidence(p,d,p.state),row);
 }
 for(const [p,m] of [[{state:'CA',fips:'36061'},'County not in the selected jurisdiction or pinned reference'],[{state:'AL',fips:'1001'},'Invalid county FIPS; use five digits'],[{state:'AL',fips:'01001',pin:'bad'},'Exact county reference edition or FIPS does not match'],[{pin},'Exact county reference edition or FIPS does not match']]){
  let error;try{await env(patch(original)).countyResearch(p,{},1)}catch(e){error=e.message}eq(error,m);
 }
 const detail=env(patch(original));await detail.countyResearch({state:'AL',fips:'01001',pin},{},1);
 const controls=collect(detail.app,'a');const exact=controls.find(x=>x.value==='Link to this exact county edition');
 eq(get(exact.href),{state:'AL',fips:'01001',pin});
 const county=d.counties.find(x=>x[0]==='01001');
 collect(detail.app,'button').find(x=>x.value==='Export county ratings').fn();
 eq(detail.out[0].rows.slice(1).map(r=>r.slice(4,7)),d.hazards.map((x,i)=>[x[1],d.rating_literals[d.rating_alphabet.indexOf(county[4][i])],county[4][i]]));
 eq(detail.out[0].rows.slice(1).every(r=>r[0]==='01001'&&r.at(-1)==='https://jeremyhennessy.github.io/FacilitySignal/product/'+exact.href),true);
 const list=env(patch(original));await list.countyResearch({state:'CA',hazard:'CFLD'},{},1);
 collect(list.app,'button').find(x=>x.value==='Export matching county evidence').fn();
 const rows=list.out[0].rows.slice(1),expected=d.counties.filter(r=>r[1]==='CA'),idx=d.hazards.findIndex(x=>x[0]==='CFLD');
 eq(rows.length,58);eq(rows.map(x=>x.slice(0,8)),expected.map(r=>[r[0],r[1],r[2],r[3],d.edition,d.hazards[idx][1],d.rating_literals[d.rating_alphabet.indexOf(r[4][idx])],r[4][idx]]));
 eq(rows.every(r=>!r.at(-1).includes('utm_source')&&get(r.at(-1).split('#')[1]).fips===r[0]),true);
 eq(controls.some(x=>x.value==='Explore jurisdiction providers'&&get(x.href).state==='AL'&&!get(x.href).fips),true);
 console.log(JSON.stringify({checks,exactRecords:d.counties.length,detailHazards:d.hazards.length,californiaExport:rows.length}));
}
