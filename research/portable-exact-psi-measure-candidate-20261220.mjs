import {patchFinalCatalogNavigation} from './final-catalog-navigation-candidate-20261220.mjs';
import {patchPsiExactMeasure} from './exact-psi-measure-filter-candidate-20261220.mjs';
export function patchPortablePsiMeasure(text) {
 text=patchPsiExactMeasure(patchFinalCatalogNavigation(text));
 const start=text.indexOf('function finalCatalogPsiMeasureOptions('),end=text.indexOf('async function appendFinalCatalog(',start);
 if(start<0||end<0)throw Error("Missing exact catalog scope");
 let s=text.slice(start,end);
 function edit(a,b){if(s.split(a).length!==2)throw Error("Unexpected catalog source: "+a);s=s.replace(a,()=>b);}
 edit('field("Exact published patient-safety measure ID","final_catalog_measure","",measureOptions)',
      'field("Exact published patient-safety measure ID","final_catalog_measure",opts.measure||"",measureOptions)');
 edit('if(measure)form.insertBefore(measure,form.lastElementChild);',
      'need(!opts.measure||measureOptions?.some(([id])=>id===opts.measure),"Exact patient-safety measure is not available in this selected scope");if(measure)form.insertBefore(measure,form.lastElementChild);');
 edit('{kind:k,state:opts.state,q:query,sort:', '{kind:k,state:opts.state,q:query,measure:selectedMeasure,sort:');
 edit('q=p.q||"";need(Object.hasOwn(finalCatalogSpecs,k)', 'q=p.q||"",measure=p.measure||"";need(!measure||(k==="remaining-psi-precision"&&measure.length<=60),"Invalid exact patient-safety route");need(Object.hasOwn(finalCatalogSpecs,k)');
 edit('{query:q,state,sort:p.sort,page:p.page,by}', '{query:q,state,measure,sort:p.sort,page:p.page,by}');
 return text.slice(0,start)+s+text.slice(end);
}
