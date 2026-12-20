export function patchCountyEvidenceLinks(text){
 const from=text.indexOf("async function countyResearch("),to=text.indexOf("// Market contexts",from);
 if(from<0||to<0)throw Error("Missing county research scope");
 let s=text.slice(from,to);
 function once(a,b){if(s.split(a).length!==2)throw Error("Unexpected county source: "+a);s=s.replace(a,()=>b);}
 once('async function countyResearch(p,signal,epoch){',
 `function exactCountyEvidenceRoute(r){
 return route("counties",{state:r[1],fips:r[0],pin:countyPin.payload});
}
function exactCountyEvidenceUrl(r){
 return location.origin+location.pathname+exactCountyEvidenceRoute(r);
}
function selectedCountyEvidence(p,d,state){
 need(!Object.hasOwn(p,"pin")||(p.pin===countyPin.payload&&/^\\d{5}$/.test(p.fips||"")),"Exact county reference edition or FIPS does not match");
 if(!Object.hasOwn(p,"fips"))return null;
 need(/^\\d{5}$/.test(p.fips||""),"Invalid county FIPS; use five digits");
 const row=d.counties.find(x=>x[0]===p.fips);
 need(row&&(!state||row[1]===state),"County not in the selected jurisdiction or pinned reference");
 return row;
}
async function countyResearch(p,signal,epoch){`);
 once('if(p.fips){const r=d.counties.find(x=>x[0]===p.fips);need(r,"County not in pinned reference");',
      'const exactRow=selectedCountyEvidence(p,d,state);if(exactRow){const r=exactRow;');
 once('link("Back to county results",back,"button secondary"),link("Explore jurisdiction providers"',
      'link("Back to county results",back,"button secondary"),link("Link to this exact county edition",exactCountyEvidenceRoute(r),"button secondary"),link("Explore jurisdiction providers"');
 once('"Hazard","Publisher rating","Rating code"],...d.hazards.map((x,i)=>[r[0],r[1],r[2],d.edition,x[1],d.rating_literals[d.rating_alphabet.indexOf(r[4][i])],r[4][i]])',
      '"Hazard","Publisher rating","Rating code","Exact county evidence URL"],...d.hazards.map((x,i)=>[r[0],r[1],r[2],d.edition,x[1],d.rating_literals[d.rating_alphabet.indexOf(r[4][i])],r[4][i],exactCountyEvidenceUrl(r)])');
 once('"Hazard","Publisher rating","Rating code"],...rows.map(r=>[r[0],r[1],r[2],r[3],d.edition,d.hazards[idx][1],d.rating_literals[d.rating_alphabet.indexOf(r[4][idx])],r[4][idx]])',
      '"Hazard","Publisher rating","Rating code","Exact county evidence URL"],...rows.map(r=>[r[0],r[1],r[2],r[3],d.edition,d.hazards[idx][1],d.rating_literals[d.rating_alphabet.indexOf(r[4][idx])],r[4][idx],exactCountyEvidenceUrl(r)])');
 once('q,rating,page,fips:r[0]})),r[1]', 'q,rating,page,fips:r[0],pin:countyPin.payload})),r[1]');
 return text.slice(0,from)+s+text.slice(to);
}
