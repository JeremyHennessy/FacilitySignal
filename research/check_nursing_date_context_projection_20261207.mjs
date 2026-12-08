// Read-only, source-grain model for the future native nursing date-context dossier.
// Run: node research/check_nursing_date_context_projection_20261207.mjs
// Uses the current product's exact five-family schema; no acquisition or event joins.
import {readFileSync} from "node:fs";
import {fileURLToPath} from "node:url";
function validDate(value) {
  if(typeof value!=="string"||!/^\d{4}-\d{2}-\d{2}$/.test(value)||value.startsWith("0000"))return false;
  const [y,m,d]=value.split("-").map(Number);
  if(m<1||m>12||d<1)return false;
  const leap=y%4===0&&(y%100!==0||y%400===0);
  return d<=[31,leap?29:28,31,30,31,30,31,31,30,31,30,31][m-1];
}
function projectDateContext(records, schema) {
  const roles={survey_dates:["survey_date"],health_citations:["survey_date"],fire_citations:["survey_date"],survey_summary:["health_survey_date","fire_survey_date"],penalties:["penalty_date"]};
  const types={health_citations:["Health Standard","Health Complaint","Infection Control"],fire_citations:["Fire Safety Standard","Fire Safety Complaint"]};
  const keys=Object.keys(roles);
  const assert=(ok,msg)=>{if(!ok)throw Error(msg)};
  assert(Object.keys(records).length===keys.length&&keys.every(k=>Object.hasOwn(records,k)),"family inventory");
  const index={},dated=new Map(),undated=[],rowCounts={},projectionCounts={};
  for(const family of keys){
    const fields=schema[family]?.[4];
    assert(Array.isArray(fields)&&new Set(fields).size===fields.length&&roles[family].every(f=>fields.includes(f)),"source field contract "+family);
    index[family]=Object.fromEntries(fields.map((f,i)=>[f,i]));
    const rows=records[family];assert(Array.isArray(rows),"source array "+family);
    rowCounts[family]=rows.length;projectionCounts[family]=0;
    rows.forEach((row,i)=>{
      assert(Array.isArray(row)&&row.length===fields.length&&row.every(v=>v===null||typeof v==="string"||Number.isSafeInteger(v)),"source row shape "+family);
      for(const dateField of roles[family]){
        const literal=row[index[family][dateField]], ref={family,position:i+1,dateField,literal};
        if(Object.hasOwn(index[family],"source_ordinal"))ref.sourceOrdinal=row[index[family].source_ordinal];
        projectionCounts[family]++;
        if(!validDate(literal)){undated.push({...ref,dateState:literal===null||literal===""?"not_reported":"invalid_or_uninterpreted"});continue}
        if(!dated.has(literal))dated.set(literal,[]);
        dated.get(literal).push(ref);
      }
    });
  }
  const groups=[...dated.entries()].sort(([a],[b])=>b.localeCompare(a)).map(([date,refs])=>{
    const survey=refs.filter(x=>x.family==="survey_dates");
    const findingContext={};
    for(const [family,compatible] of Object.entries(types)){
      if(!refs.some(x=>x.family===family))continue;
      const candidates=survey.filter(x=>compatible.includes(records.survey_dates[x.position-1][index.survey_dates.survey_type]));
      findingContext[family]={candidateCount:candidates.length,state:candidates.length===0?"none":candidates.length===1?"one":"multiple"};
    }
    return {date,refs,findingContext};
  });
  return {groups,undated,rowCounts,projectionCounts};
}
function checkSynthetic(schema){
  const assert=(ok,msg)=>{if(!ok)throw Error(msg)};
  const eq=(a,b,msg)=>assert(JSON.stringify(a)===JSON.stringify(b),msg);
  const record=(family,data)=>schema[family][4].map(k=>Object.hasOwn(data,k)?data[k]:null);
  const fixture={
    survey_dates:[
      record("survey_dates",{source_ordinal:100,survey_date:"2024-02-29",survey_type:"Health Standard",cycle:1}),
      record("survey_dates",{source_ordinal:101,survey_date:"2024-02-29",survey_type:"Health Complaint",cycle:1}),
      record("survey_dates",{source_ordinal:102,survey_date:"2024-03-01",survey_type:"Fire Safety Standard"}),
      record("survey_dates",{source_ordinal:103,survey_date:"2024-03-02",survey_type:"Health Standard"}),
      record("survey_dates",{source_ordinal:104,survey_date:"2023-02-29",survey_type:"Fire Safety Complaint"})],
    health_citations:[record("health_citations",{survey_date:"2024-02-29",tag:"F001",reported_correction_date:"2024-04-01"}),record("health_citations",{survey_date:"2024-02-29",tag:"F001",reported_correction_date:"2024-04-01"}),record("health_citations",{survey_date:"2024-03-03",tag:"F002"})],
    fire_citations:[record("fire_citations",{survey_date:"2024-03-01",tag:"K001"}),record("fire_citations",{survey_date:"2024-03-02",tag:"K002"}),record("fire_citations",{survey_date:null,tag:"K003"})],
    survey_summary:[record("survey_summary",{source_ordinal:201,health_survey_date:"2024-02-29",fire_survey_date:"2024-02-29",reported_health_count:0}),record("survey_summary",{source_ordinal:202,health_survey_date:"",fire_survey_date:"2024-03-01"})],
    penalties:[record("penalties",{source_ordinal:301,penalty_date:"2024-02-29",reported_payment_denial_start:"2024-04-02",reported_fine_usd:0}),record("penalties",{source_ordinal:302,penalty_date:"not a date"})]
  };
  const before=JSON.stringify(fixture), result=projectDateContext(fixture,schema), tests=[];
  const test=(name,fn)=>{fn();tests.push(name)};
  const group=d=>result.groups.find(g=>g.date===d);
  test("date ordering and strict Gregorian validation",()=>{eq(result.groups.map(g=>g.date),["2024-03-03","2024-03-02","2024-03-01","2024-02-29"],"date groups");assert(validDate("2000-02-29")&&!validDate("1900-02-29")&&!validDate("0000-01-01")&&!validDate("2024-2-29"),"calendar")});
  test("zero one multiple compatible date candidates",()=>{eq(group("2024-02-29").findingContext.health_citations,{candidateCount:2,state:"multiple"},"multiple");eq(group("2024-03-01").findingContext.fire_citations,{candidateCount:1,state:"one"},"one");eq(group("2024-03-02").findingContext.fire_citations,{candidateCount:0,state:"none"},"other type not compatible");eq(group("2024-03-03").findingContext.health_citations,{candidateCount:0,state:"none"},"none")});
  test("repeated finding rows preserve distinct immutable positions",()=>{eq(group("2024-02-29").refs.filter(x=>x.family==="health_citations").map(x=>x.position),[1,2],"duplicate observations")});
  test("summary two date roles remain one source row with two references",()=>{eq(group("2024-02-29").refs.filter(x=>x.family==="survey_summary").map(x=>[x.position,x.sourceOrdinal,x.dateField]),[[1,201,"health_survey_date"],[1,201,"fire_survey_date"]],"summary roles")});
  test("missing and invalid dates are distinct and preserved literally",()=>{eq(result.undated.map(x=>[x.family,x.position,x.literal,x.dateState]),[["survey_dates",5,"2023-02-29","invalid_or_uninterpreted"],["fire_citations",3,null,"not_reported"],["survey_summary",2,"","not_reported"],["penalties",2,"not a date","invalid_or_uninterpreted"]],"undated")});
  test("penalty and correction dates never become linked survey events",()=>{assert(group("2024-02-29").refs.some(x=>x.family==="penalties"&&x.sourceOrdinal===301),"penalty reference");assert(!group("2024-04-01")&&!group("2024-04-02"),"unqualified date roles");assert(!Object.hasOwn(group("2024-02-29"),"eventId"),"no event identity")});
  test("lossless projection reference partition and no source mutation",()=>{const all=[...result.groups.flatMap(g=>g.refs),...result.undated];eq(result.rowCounts,{survey_dates:5,health_citations:3,fire_citations:3,survey_summary:2,penalties:2},"source counts");eq(result.projectionCounts,{survey_dates:5,health_citations:3,fire_citations:3,survey_summary:4,penalties:2},"projection counts");assert(all.length===17&&new Set(all.map(x=>[x.family,x.position,x.dateField].join("|"))).size===17,"reference coverage");eq(JSON.stringify(fixture),before,"mutated source");for(const ref of all){const row=fixture[ref.family][ref.position-1];eq(row[schema[ref.family][4].indexOf(ref.dateField)],ref.literal,"literal roundtrip")}});
  test("empty facility and malformed inputs fail closed",()=>{const empty=Object.fromEntries(Object.keys(fixture).map(k=>[k,[]]));eq(projectDateContext(empty,schema).groups,[],"empty groups");let rejected=0;for(const input of [{...fixture,health_citations:[[]]},{...fixture,extra:[]},{...fixture,fire_citations:null}])try{projectDateContext(input,schema)}catch{rejected++}eq(rejected,3,"invalid inputs")});
  return {status:"PASS_SYNTHETIC_DATE_CONTEXT_CONTRACT",tests,fixtureSourceRows:15,dateReferences:17,datedReferences:13,undatedReferences:4,groups:4};
}
const product=readFileSync(new URL("../product/product.js",import.meta.url),"utf8");
const match=product.match(/^const nursingRegulatorySources=(\{[^\n]+\});$/m);
if(!match)throw Error("No exact source contract");
const schema=JSON.parse(match[1]);
export {projectDateContext};
if(process.argv[1]===fileURLToPath(import.meta.url))console.log(JSON.stringify(checkSynthetic(schema),null,2));
