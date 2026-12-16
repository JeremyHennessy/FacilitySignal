import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import vm from "node:vm";
const text=readFileSync(new URL("../product/product.js",import.meta.url),"utf8");
const pick=(name)=>text.match(new RegExp("^function "+name+"\\([^\\n]+$","m"))?.[0];
const catalog=text.slice(text.indexOf("function catalogSortMode("),text.indexOf("async function catalogResearch("));
assert.ok(catalog.includes("function catalogTable("));
const facility=text.match(/^async function facility\([^\n]+$/m)?.[0];
const returnTest=facility?.match(/const back=(.+);$/)?.[1];assert.ok(returnTest);
class El {
 constructor(t,_,value){this.tag=t;this.children=[];this.value=value||"";this.handlers={};this.classList={add(){}};}
 append(...xs){this.children.push(...xs);}
 replaceChildren(...xs){this.children=xs;}
 querySelector(tag){return this.children.find(c=>c.tag===tag);}
 addEventListener(e,f){this.handlers[e]=f;}
 scrollIntoView(){}
}
const node=(...a)=>new El(...a), add=(x,...a)=>(x.append(...a),x);
const field=(l,k,v,options)=>add(node("label",null,l),node(options?"select":"input",null,v));
const link=(label,href)=>({tag:"link",label,href}),button=(label,click)=>({tag:"button",label,click});
const table=(cols,rows)=>({tag:"table",cols,rows});
const location={hash:"#hospital-catalog-quality?kind=catalog-ipf-facility&state=NC"}, writes=[];
const history={state:{current:1},replaceState:(state,title,url)=>{assert.equal(state,history.state);writes.push(url);location.hash=url;}};
const context=vm.createContext({URLSearchParams,location,history,node,add,field,link,button,table,
  sourceLabel:()=> "Hospitals",n:String,generalValue:x=>x,
  catalogFacility:k=>k.endsWith("-facility"),catalogValue:(m,k,v,f)=>f==="Facility Name"?v[0]:v[1],
  catalogKey:(m,k,v)=>v[0],catalogExport(){},catalogDetails(){return node("section")},
  need:(b,m)=>assert.ok(b,m)});
for(const name of ["route","providerLink"])assert.ok(pick(name),name);
const api=vm.runInContext(pick("route")+"\n"+pick("providerLink")+"\n"+catalog+
  ";({catalogTable,catalogSortMode,catalogPageNumber,catalogResearchOrigin,back:(p,r)=>"+returnTest+"})",context);
const K="catalog-ipf-facility", A="catalog-asc-quality-facility",
 source={fields:[{field:"Facility Name"},{field:"Observation"}]}, m={sources:{[K]:source,[A]:source}};
const by=new Map(),rows=[];
for(let i=1;i<=32;i++){
 const name="Exact "+String(i).padStart(2,"0");
 by.set(name,{name,source:"hospital",state:"NC",ccn:String(340000+i)});
 rows.push([i,[name,String(100-i)],"matched-NC"]);
}
rows.push([100,["Unlinked","1"],"unmatched-NC"]);
const read=(p)=>new URLSearchParams(p.split("?")[1]);
const traverse=(x,t)=>x?.tag===t?x:x?.children?.map(y=>traverse(y,t)).find(Boolean);
const getTable=(x)=>x.children[1].children.find(c=>c.tag==="table");
const hasBtn=(el,label)=>el.children.find(o=>o.label===label);
const sec=node("section");api.catalogTable(sec,m,K,rows,{state:"NC",by});
const form=sec.children[0], input=form.children[0].querySelector("input"), sort=form.children[1].querySelector("select");
assert.equal(writes.length,0);
input.value="Exact";sort.value="field:1";form.handlers.submit({preventDefault(){}});
assert.equal(read(location.hash).get("q"),"Exact");assert.equal(read(location.hash).get("sort"),"field:1");
assert.equal(getTable(sec).rows[0][0],32);
hasBtn(sec.children[1].children.at(-1),"Next").click();
const expected=location.hash;assert.equal(read(expected).get("page"),"2");
const first=getTable(sec).rows[0][1].children[0], target=read(first.href);
assert.equal(target.get("return"),expected);assert.equal(target.get("ccn"),"340007");
assert.equal(api.back({return:target.get("return")},{source:"hospital",state:"NC"}),expected);
const reload=node("section"), query=Object.fromEntries(read(expected));api.catalogTable(reload,m,K,rows,{...query,query:query.q,by});
assert.equal(getTable(reload).rows[0][0],7);assert.equal(writes.length,2);
const f=reload.children[0];f.children[0].querySelector("input").value="no results";f.handlers.submit({preventDefault(){}});
assert.equal(read(location.hash).has("page"),false);assert.equal(hasBtn(reload.children[1],"Export matching ASC/IPF source records").disabled,true);
const asc=node("section");api.catalogTable(asc,m,A,[[100,["Unlinked","1"],"unmatched-MD"]],{state:"MD",by});
assert.equal(getTable(asc).rows[0][1],"Unlinked");
const dossier=node("section");api.catalogTable(dossier,m,K,rows,{dossier:true,by});
dossier.children[0].handlers.submit({preventDefault(){}});assert.equal(writes.length,3);
assert.equal(api.catalogSortMode("field:2",2),"ordinal");assert.equal(api.catalogPageNumber("1e2"),1);
assert.equal(api.back({return:"https://outside.invalid/"},{source:"hospital",state:"NC"}),"#directory?source=hospital&state=NC");
const unicode=api.catalogResearchOrigin(K,"NC",String.fromCharCode(0x800).repeat(100),"field:1",2);
assert.equal(api.back({return:unicode},{source:"hospital",state:"NC"}),unicode);
console.log("Catalog context: filters, sort, paging, bookmark, exact return, unlinked/no-result and default controls passed");
