// Input JSON: [{pr, entries:[{path,patch,old:{content}|{error_code:"NOT_FOUND"},new:{content}}]}].
// Pass the exact pinned base product.css and stamp_greenfield_assets.py separately for restamping.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path");
function parse(patch){
 const hs=[];
 for(const line of patch.split("\n")){
  const m=line.match(/^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@/);
  if(m){hs.push({at:+m[1]?(+m[1]-1):0,ol:m[2]===undefined?1:+m[2],nl:m[4]===undefined?1:+m[4],rows:[]});continue;}
  if(hs.length&&/^[ +\-]/.test(line))hs.at(-1).rows.push(line);
 }
 return hs.map(h=>{const old=h.rows.filter(r=>r[0]!=="+").map(r=>r.slice(1)),next=h.rows.filter(r=>r[0]!=="-").map(r=>r.slice(1));assert.equal(old.length,h.ol);assert.equal(next.length,h.nl);return {...h,old,next};});
}
function validate(e){
 assert(e.old?.content!==undefined||e.old.error_code==="NOT_FOUND");assert.equal(typeof e.new.content,"string");
 const base=e.old.content===undefined?[]:e.old.content.split("\n"),parts=[];let i=0;
 const hs=parse(e.patch);assert(hs.length);
 for(const h of hs){assert(h.at>=i);assert.deepEqual(base.slice(h.at,h.at+h.ol),h.old);parts.push(...base.slice(i,h.at),...h.next);i=h.at+h.ol;}
 parts.push(...base.slice(i));
 assert.equal(parts.join("\n")+(e.old.content===undefined&&e.new.content.endsWith("\n")?"\n":""),e.new.content);
 return {...e,hs};
}
function atom(h){
 const out=[];let i=h.at,z=null;
 for(const r of h.rows){if(r[0]===" "){if(z)out.push(z);z=null;i++;continue;}if(!z)z={i,old:[],next:[]};
 if(r[0]==="-"){z.old.push(r.slice(1));i++;}else z.next.push(r.slice(1));}
 if(z)out.push(z);return out;
}
function stripStamps(s){return s.replaceAll(/(product\.css|client\.css|product\.js)\?v=[a-f0-9]{16}/g,"$1?v=STAMP");}
function compose(raw){
 assert.deepEqual(raw.map(x=>x.pr),[771,772,773,774,775,776,777,778,779,780,781]);
 const p=raw.map(o=>({pr:o.pr,entries:o.entries.map(validate)})),base=p.slice(0,7),out={},exceptions=[];
 const idx=p.flatMap(x=>x.entries.filter(e=>e.path==="product/index.html"));assert.equal(idx.length,11);assert(idx.every(e=>stripStamps(e.old.content)===stripStamps(e.new.content)));
 for(const f of new Set(base.flatMap(o=>o.entries.map(e=>e.path)))){
  const rows=base.flatMap(p=>p.entries.filter(e=>e.path===f).map(e=>({...e,pr:p.pr}))),src=rows[0].old.content;
  assert(rows.every(e=>e.old.content===src));
  if(src===undefined){assert.equal(rows.length,1);out[f]=rows[0].new.content;continue}
  if(f==="product/index.html"){out[f]=src;continue}
  const as=rows.flatMap(e=>e.hs.flatMap(atom).map(x=>({...x,pr:e.pr}))).sort((a,b)=>a.i-b.i||a.pr-b.pr),ls=src.split("\n"),next=[];
  let i=0,last;
  for(const x of as){assert(x.i>=i,"Overlapping main-based change: "+f);
   assert.deepEqual(x.old,ls.slice(x.i,x.i+x.old.length));
   if(last?.i===x.i&&!last.old.length&&!x.old.length){
    assert.deepEqual([f,x.i+1,last.pr,x.pr],["scripts/test_greenfield_product.py",197,776,777]);exceptions.push("Preserve both distinct Python helpers at the same point in PR order.");
   }
   next.push(...ls.slice(i,x.i),...x.next);i=x.i+x.old.length;last=x;
  }
  next.push(...ls.slice(i));out[f]=next.join("\n");
 }
 for(const v of p.slice(7))for(const e of v.entries){
  if(e.path==="product/index.html")continue;
  assert(out[e.path]!==undefined);
  if(e.path===".github/workflows/greenfield-product.yml"){
   assert.equal(v.pr,779);const s=out[e.path];
   assert(s.includes("pull_request' && 50 || 40"));assert(e.new.content.includes("pull_request' && 48 || 40"));
   const orig="    timeout-minutes: 40";
   assert.equal(e.new.content.replace("    timeout-minutes: ${{ github.event_name == 'pull_request' && 48 || 40 }}",orig),e.old.content);
   assert.equal(s.replace("    # PR qualification can finish the full seven-width report near minute 40.\n    # Keep main and manual-run budgets unchanged, including all release gates.\n    timeout-minutes: ${{ github.event_name == 'pull_request' && 50 || 40 }}",orig),e.old.content);
   exceptions.push("Offline PR-only timeout conflict 50/48: preserve exact #773 50; 40 for other events. No release workflow edits outside this offline reconstruction.");
   continue;
  }
  for(const h of e.hs){
   const old=h.old.join("\n"),next=h.next.join("\n");assert.equal(out[e.path].split(old).length,2,"Nonunique stacked hunk: "+v.pr+" "+e.path);
   out[e.path]=out[e.path].replace(old,()=>next);
  }
 }
 return {out,exceptions,patchedFiles:p.flatMap(v=>v.entries).length,hunks:p.flatMap(v=>v.entries).reduce((s,e)=>s+e.hs.length,0)};
}
module.exports={compose};
if(require.main===module){
 const [input,target]=process.argv.slice(2);
 const result=compose(JSON.parse(fs.readFileSync(input,"utf8")));
 for(const [name,text] of Object.entries(result.out)){
  assert(!path.isAbsolute(name)&&!name.split("/").includes(".."));
  const here=path.join(target,name);fs.mkdirSync(path.dirname(here),{recursive:true});fs.writeFileSync(here,text);
 }
 console.log(JSON.stringify({paths:Object.keys(result.out),exceptions:result.exceptions,patchedFiles:result.patchedFiles,hunks:result.hunks}));
}
