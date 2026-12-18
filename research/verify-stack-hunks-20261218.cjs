const fs=require("node:fs"),assert=require("node:assert/strict");
const [branchParent,branchTip,combinedBase,patch778,patch779,out]=process.argv.slice(2);
assert(out,"Usage: node script parent exact-tip prior-composition hunk778 hunk779 composed-output");
function apply(source,patch){
 const dst=source.split("\n"),ls=patch.split("\n");let i=0,count=0;
 while(i<ls.length){
  if(i===ls.length-1&&ls[i]==="")break;
  const header=ls[i++];assert(header.startsWith("@@"),header);
  const before=[],after=[];
  while(i<ls.length&&!ls[i].startsWith("@@")){
   const line=ls[i++];if((i===ls.length&&line==="")||line.startsWith("\\"))continue;
   assert([" ","+","-"].includes(line[0]),line);if(line[0]!=="+")before.push(line.slice(1));if(line[0]!=="-")after.push(line.slice(1));
  }
  let exact=-1;
  for(let j=0;j<=dst.length-before.length;j++)if(dst[j]===before[0]&&before.every((l,k)=>dst[j+k]===l)){
   assert.equal(exact,-1,"ambiguous hunk: "+header);exact=j;
  }
  assert(exact>=0,"missing exact context: "+header);dst.splice(exact,before.length,...after);count++;
 }
 return {source:dst.join("\n"),count};
}
const get=p=>fs.readFileSync(p,"utf8"), patches=[get(patch778),get(patch779)];
const run=s=>{let hunks=0;for(const p of patches){const x=apply(s,p);s=x.source;hunks+=x.count;}return {s,hunks};};
assert.equal(run(get(branchParent)).s,get(branchTip),"stacked exact branch must first reconstruct byte-for-byte");
const z=run(get(combinedBase));fs.writeFileSync(out,z.s);console.log(JSON.stringify({hunks:z.hunks,bytes:Buffer.byteLength(z.s)}));
