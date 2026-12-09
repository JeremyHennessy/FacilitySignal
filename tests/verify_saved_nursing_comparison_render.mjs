import assert from "node:assert/strict";
import fs from "node:fs";
const product=fs.readFileSync(process.argv[2]||"product/product.js","utf8");
const boot='window.addEventListener("hashchange",()=>{delete app.dataset.ready;render();window.scrollTo(0,0)});render();';
assert.equal(product.split(boot).length,2,"exact module boot delimiter");

class Element {
 constructor(tag){this.tag=tag;this.children=[];this.attrs={};this.dataset={};this.elements={namedItem:name=>this.find(x=>x.name===name)};}
 append(...nodes){for(const n of nodes){if(n.parent)n.remove();n.parent=this;this.children.push(n);}}
 insertBefore(n,ref){if(n.parent)n.remove();const i=this.children.indexOf(ref);assert.ok(i>=0);n.parent=this;this.children.splice(i,0,n);}
 remove(){if(this.parent){const p=this.parent;p.children.splice(p.children.indexOf(this),1);delete this.parent;}}
 replaceWith(n){const p=this.parent;assert.ok(p);p.insertBefore(n,this);this.remove();}
 setAttribute(k,v){this.attrs[k]=v;}
 querySelector(tag){return this.find(n=>n.tag===tag);}
 addEventListener(){}
 find(predicate){for(const c of this.children){if(predicate(c))return c;const recurse=c.find(predicate);if(recurse)return recurse;}}
 get lastElementChild(){return this.children.at(-1);}
}
const root=new Element("main");const doc={getElementById:()=>root,createElement:tag=>new Element(tag),createTextNode:s=>Object.assign(new Element("#text"),{textContent:s})};
const out=(new Function("document","Node", product.replace(boot,`
loadSavedComparisonDates=async details=>details.map((d,i)=>({...d,date:{matching:2+i,missing:0,retained:4},status:"verified_rows"}));
return appendSavedComparisonDateCoverage;
`)))(doc,Element);
const records=["035070","335148","335023"].map((ccn,i)=>{
 const record={source:"nursing",state:i===0?"AZ":"NY",ccn,name:"Fixture "+ccn,release:"2026-10-28"};
 return {record,saved:record,resolution:"Exact source record"};
});
await out(records,{cmp_dates:"1",cd_axis:"fire_citations:survey_date",cd_from:"2026-03-13",cd_to:"2026-03-13"},new AbortController().signal,0);
const region=root.find(n=>n.attrs["aria-label"]==="Saved nursing date-reference coverage");
assert.ok(region);
assert.equal(region.attrs.role,"region");
assert.equal(region.querySelector("tbody").children.length,3);
assert.ok(root.find(n=>n.textContent==="Export saved chronology comparison (CSV)"));
assert.equal(root.find(n=>n.id==="saved-comparison-nursing-dates").dataset.ready,"true");
console.log("SAVED_NURSING_COMPARISON_RENDER_PASS");
