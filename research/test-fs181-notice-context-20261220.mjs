import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {noticeContext, expectedNoticeShardDigest as sha} from './fs181-notice-context-20261220.mjs';
const manifest=JSON.parse(readFileSync(new URL('../web/cms-public-certification-notices/manifest.json',import.meta.url),'utf8'));
const cases = [["Termination Notice","medicare-notice",201],["Rescission of Termination Notice","medicare-rescission",15],["Cancellation of Approval to receive Medicare","medicare-cancellation",3],["Limitation of CLIA cert","clia-limitation",125],["Limitation of CLIA cert Lifted","clia-limitation-lifted",5],["Revocation of CLIA cert","clia-revocation",15],["Suspension of CLIA cert","clia-suspension",17]];
let checks=0;
function check(a,b){assert.equal(a,b);checks++;}
for(const [action,kind,count] of cases){
  const lab=kind.startsWith('clia-'), cat=lab?'Clinical Lab':'Hospital';
  const got=noticeContext(sha,cat,action);
  check(got.kind,kind);check(got.contextOnly,true);check(got.dateLabel,'Reported notice date');
  for(const field of ['effectiveDate','currentStanding','pairedAction'])check(got[field],null);
  check(/^https:\/\/(www\.cms\.gov|www\.ecfr\.gov)\//.test(got.contextUrl),true);
  check(manifest.summary.action_counts[action],count);
  check(noticeContext(sha,lab?'Hospital':'Clinical Lab',action).kind,'unresolved');
  check(noticeContext('wrong-edition',cat,action),null);
}
check(sha,manifest.shards.notices.sha256);
check(cases.reduce((sum, entry)=>sum+entry[2],0)+manifest.summary.unresolved_action_rows,382);
for(const t of [null,'','Invented provider',{},'Clinical Lab '])check(noticeContext(sha,t,'Termination Notice').kind,'unresolved');
for(const a of [null,'__proto__','termination notice','Limitation of CLIA cert Lifted '])check(noticeContext(sha,'Clinical Lab',a).kind,'unresolved');
console.log(checks+' assertions passed');
