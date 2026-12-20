export function patchPsiExactMeasure(text) {
 const start=text.indexOf("function finalCatalogTable(sec,m,k,rows,opts={}){"), end=text.indexOf("async function finalCatalogResearch",start);
 if(start<0||end<0) throw Error("Missing final-catalog table");
 const prefix=text.slice(0,start), suffix=text.slice(end); text=text.slice(start,end);
 function once(from,to) {
  if(text.split(from).length!==2) throw new Error("PSI candidate anchor missing or duplicated");
  text=text.replace(from,()=>to);
 }
 once('function finalCatalogTable(sec,m,k,rows,opts={}){',
 `function finalCatalogPsiMeasureOptions(m,k,rows){
 if(k!=="remaining-psi-precision")return null;
 const ids=[...new Set(rows.map(([,v])=>finalCatalogValue(m,k,v,"Measure ID")).filter(Boolean))].sort();
 return [["","All published measure IDs"],...ids.map(id=>[id,id])]
}
function finalCatalogTable(sec,m,k,rows,opts={}){`);
 once('result=node("div","panel"),details=node("div","panel");result.id=opts.dossier?',
 `result=node("div","panel"),details=node("div","panel");const measureOptions=finalCatalogPsiMeasureOptions(m,k,rows),measure=measureOptions?field("Exact published patient-safety measure ID","final_catalog_measure","",measureOptions):null;if(measure)form.insertBefore(measure,form.lastElementChild);result.id=opts.dossier?`);
 once('let match=rows.filter(([o,v])=>!q||String(o)===q||v.some(x=>x!==null&&x.toLowerCase().includes(q)));',
 `const selectedMeasure=measure?.querySelector("select").value||"";need(!selectedMeasure||measureOptions?.some(([id])=>id===selectedMeasure),"Invalid exact patient-safety measure");let match=rows.filter(([o,v])=>(!selectedMeasure||finalCatalogValue(m,k,v,"Measure ID")===selectedMeasure)&&(!q||String(o)===q||v.some(x=>x!==null&&x.toLowerCase().includes(q))));`);
 return prefix+text+suffix;
}
