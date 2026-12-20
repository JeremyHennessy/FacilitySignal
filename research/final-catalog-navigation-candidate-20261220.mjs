export function patchFinalCatalogNavigation(text){
 const begin=text.indexOf('function finalCatalogTable('),end=text.indexOf('async function appendFinalCatalog(',begin);
 if(begin<0||end<0)throw Error('Exact final catalog renderer not found');
 let s=text.slice(begin,end);
 const replace=(a,b)=>{
  if(s.split(a).length!==2)throw Error('Unexpected final catalog source: '+a);
  s=s.replace(a,b);
 };
 replace('"final_catalog_sort","ordinal"','"final_catalog_sort",catalogSortMode(opts.sort,s.fields.length)');
 replace('let page=1;','const input=search.querySelector("input");input.maxLength=100;let page=catalogPageNumber(opts.page);');
 replace('function draw(){const q=search.querySelector("input").value.trim().toLowerCase(),mode=sort.querySelector("select").value;', 'function draw(remember=false){const query=input.value.trim().slice(0,100),q=query.toLowerCase(),mode=catalogSortMode(sort.querySelector("select").value,s.fields.length);');
 replace('page=Math.min(page,pages);const out=', 'page=Math.min(page,pages);const origin=opts.dossier?undefined:route("hospital-final-catalog",{kind:k,state:opts.state,q:query,sort:mode==="ordinal"?"":mode,page:page>1?page:""});if(origin&&remember&&origin!==location.hash)history.replaceState(history.state,"",origin);const out=');
 replace('r?providerLink(r):finalCatalogValue','r?providerLink(r,origin):finalCatalogValue');
 replace('page--;draw()','page--;draw(true)');
 replace('page++;draw()','page++;draw(true)');
 replace('page=1;draw()','page=1;draw(true)');
 replace('finalCatalogTable(sec,m,k,rows,{query:q,by})','finalCatalogTable(sec,m,k,rows,{query:q,state,sort:p.sort,page:p.page,by})');
 return text.slice(0,begin)+s+text.slice(end);
}
