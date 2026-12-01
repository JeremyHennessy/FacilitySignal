"""Local-only, read-only browser research over the already-qualified unified dossier.

No private data is embedded in the public application or stored as a browser cache.
Interactive serving is forbidden in CI. The trusted readback renders a bounded
representative set in memory, verifies exact scalar parity and emits aggregates only.
"""
from __future__ import annotations

import argparse
import hashlib
import html
from html.parser import HTMLParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import tempfile
from urllib.parse import parse_qs, urlencode, urlsplit

from scripts import private_facility_dossier as dossier

ROOT = Path(__file__).resolve().parents[1]
CSS_SHA256 = "7bc21da460eb4b917aff8fb875f810f18b8a8c6ba7b402fd6248787847d3dd14"
DATASETS = ("hospital", "nursing", "dialysis", "home-health", "hospice",
            "rehabilitation", "long-term-hospital")
LABELS = {"hospital": "Hospitals", "nursing": "Nursing homes", "dialysis": "Dialysis",
          "home-health": "Home health", "hospice": "Hospice",
          "rehabilitation": "Inpatient rehabilitation", "long-term-hospital": "Long-term care hospitals"}
LANES = tuple(dossier.LANES) + (dossier.HRSA_FIXED_LANE,)
EVIDENCE = ("all", "institutional", "candidates", "geography", *LANES)
LIMIT = 25
PROFILE_KEYS = {"provider_directory_record", "identity_status", "institutional",
                "candidate_evidence", "geography", "property_identity",
                "legal_ownership", "current_compliance", "public_promotion"}
CSP = "default-src 'none'; style-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'"

def require(ok, message):
    if not ok:
        raise ValueError(message)

def esc(value):
    return html.escape(str(value), quote=True)

def style_bytes():
    data = (ROOT / "product/product.css").read_bytes()
    require(hashlib.sha256(data).hexdigest() == CSS_SHA256, "Private view style pin requires requalification")
    return data

def literal(value):
    if value is None:
        return "Not reported (null)"
    if value == "":
        return "Blank source value"
    if isinstance(value, bool):
        return "true" if value else "false"
    require(isinstance(value, (str, int, float)), "Unsupported observation scalar")
    return str(value)

def pointer(path, key):
    return path + "/" + str(key).replace("~", "~0").replace("/", "~1")

def render_value(value, path):
    """All qualified nested observations retained; no raw archive files served."""
    if isinstance(value, dict):
        if not value:
            return '<p class="small">No fields in this source selection.</p>'
        return '<dl class="facts">' + "".join(
            '<div><dt>' + esc(k) + '</dt><dd>' + render_value(v, pointer(path,k)) +
            '</dd></div>' for k,v in value.items()) + '</dl>'
    if isinstance(value, list):
        if not value:
            return '<p class="small">No observations in this source selection.</p>'
        if all(isinstance(r, dict) and tuple(r) == tuple(value[0]) for r in value) and value[0]:
            keys = tuple(value[0])
            return table(keys, [[render_value(r[k],pointer(pointer(path,i),k)) for k in keys]
                                for i,r in enumerate(value)])
        return '<ol>' + "".join('<li>' + render_value(v,pointer(path,i)) + '</li>'
                               for i,v in enumerate(value)) + '</ol>'
    return '<span data-evidence-path="' + esc(path) + '">' + esc(literal(value)) + '</span>'

def table(headers, rows):
    return ('<div class="table-scroll"><table><thead><tr>' +
            "".join("<th>"+esc(h)+"</th>" for h in headers) +
            '</tr></thead><tbody>' +
            "".join("<tr>"+"".join("<td>"+v+"</td>" for v in r)+"</tr>" for r in rows) +
            '</tbody></table></div>')

def panel(title, body):
    return '<section class="panel"><h2>'+esc(title)+'</h2>'+body+'</section>'

def note(text):
    return '<p class="small">'+esc(text)+'</p>'

def anchor(text, href, css=""):
    # Only server-built relative, token-scoped paths are accepted.
    require(href.startswith("/") and not href.startswith("//"), "Invalid local research link")
    return '<a'+(' class="'+esc(css)+'"' if css else '')+' href="'+esc(href)+'">'+esc(text)+'</a>'

def route(prefix, endpoint="", params=None):
    require(endpoint in ("", "facility", "coverage", "style.css"), "Unknown workspace route")
    return prefix + endpoint + ("?"+urlencode(params) if params else "")

def page(prefix, title, body):
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<meta name="referrer" content="no-referrer"><title>'+esc(title)+' · Private FacilitySignal</title>'
            '<link rel="stylesheet" href="'+esc(route(prefix,"style.css"))+'"></head><body>'
            '<a class="skip" href="#content">Skip to content</a>'
            '<header class="masthead"><div class="wordmark"><span class="mark" aria-hidden="true">FS</span>'
            '<span>FacilitySignal<small>PHARM3R / PRIVATE RESEARCH</small></span></div>'
            '<nav aria-label="Private workspaces">'+anchor("Find facilities",route(prefix))+
            anchor("Evidence coverage",route(prefix,"coverage"))+'</nav>'
            '<div class="edition">Local only<small>Verified archive editions</small></div></header>'
            '<div class="preview-strip"><strong>Authorized private research</strong>'
            '<span>Read-only local session. Never share the session URL or private observations.</span></div>'
            '<main id="content"><div class="pagehead"><p class="eyebrow">Private / verified evidence</p>'
            '<h1>'+esc(title)+'</h1></div>'+body+'</main>'
            '<footer>FacilitySignal / Pharm3r · Source records are not confirmed physical properties.</footer></body></html>')

def parse_params(query, allowed):
    require(len(query) <= 1800, "Query too long")
    parsed = parse_qs(query,keep_blank_values=True,strict_parsing=True,max_num_fields=9)
    require(set(parsed)<=set(allowed) and all(len(v)==1 for v in parsed.values()), "Invalid query parameters")
    return {k:v[0] for k,v in parsed.items()}

def search_params(params, states):
    dataset=params.get("dataset","");state=params.get("state","");q=params.get("q","").strip()
    evidence=params.get("evidence","all");p=params.get("page","1")
    require(dataset=="" or dataset in DATASETS, "Invalid source category")
    require(state=="" or state in states, "Invalid jurisdiction")
    require(len(q)<=100 and all(ord(c)>=32 for c in q), "Invalid research text")
    require(evidence in EVIDENCE and re.fullmatch(r"[1-9][0-9]{0,3}",p) is not None,
            "Invalid evidence or page filter")
    return {"dataset":dataset,"state":state,"q":q,"evidence":evidence,"page":p}

def query_records(data, params):
    providers,values,fields,observations,geo=data
    q=params["q"].casefold()
    def matches(key,row):
        dataset,state,ccn=key
        if params["dataset"] and dataset!=params["dataset"] or params["state"] and state!=params["state"]:
            return False
        if q and q!=ccn.casefold() and q not in str(row["name"]).casefold() and q not in str(row["city"]).casefold():
            return False
        e=params["evidence"]
        return (e=="all" or e=="institutional" and key in values or
                e=="candidates" and bool(observations.get(key)) or
                e=="geography" and key in geo or
                e in LANES and any(x["edition"]==e for x in observations.get(key,[])))
    return sorted((k for k,r in providers.items() if matches(k,r)),
                  key=lambda k:(str(providers[k]["name"]).casefold(),k))

def select_field(label,name,value,options):
    return ('<label>'+esc(label)+'<select name="'+esc(name)+'">'+
            "".join('<option value="'+esc(k)+'"'+(' selected' if k==value else '')+'>'+esc(v)+'</option>'
                    for k,v in options)+'</select></label>')

def text_field(label,name,value):
    return '<label>'+esc(label)+'<input type="search" name="'+esc(name)+'" maxlength="100" value="'+esc(value)+'"></label>'

def search_page(prefix, data, params, states):
    providers,values,fields,observations,geo=data
    p=search_params(params,states);keys=query_records(data,p)
    last=max(1,(len(keys)+LIMIT-1)//LIMIT);current=min(int(p["page"]),last);p["page"]=str(current)
    form=('<form class="search-form" action="'+esc(route(prefix))+'" method="get"><div class="filterbar">'+
          text_field("Provider name, exact CCN or city","q",p["q"])+
          select_field("Provider category","dataset",p["dataset"],[("","All categories"),*((x,LABELS[x]) for x in DATASETS)])+
          select_field("Reported jurisdiction","state",p["state"],[("","All jurisdictions"),*((s,s) for s in sorted(states))])+
          '<button type="submit">Search</button></div><div class="advanced-grid">'+
          select_field("Available evidence","evidence",p["evidence"],[(x,x.replace("-"," ").title()) for x in EVIDENCE])+
          '</div></form>')
    body=panel("Find exact provider records",form+note("Reported provider records and unconfirmed candidate relationships. Missing evidence is not absence."))
    results=[]
    for k in keys[(current-1)*LIMIT:current*LIMIT]:
        r=providers[k];o=observations.get(k,[])
        params={"dataset":k[0],"state":k[1],"ccn":k[2],"return":urlencode(p)}
        results.append([anchor(r["name"],route(prefix,"facility",params))+
                        '<small>'+esc(k[2])+'</small>',esc(LABELS[k[0]]),esc(r["city"])+", "+esc(k[1]),
                        esc(r["directory_release"]),str(len(values.get(k,{}))),
                        str(len(o)),"Range candidate outcome" if k in geo else "Not observed"])
    pager='<div class="pager"><span class="page-count">Page '+str(current)+' of '+str(last)+'</span>'
    for label,num in (("Previous",current-1),("Next",current+1)):
        if 1<=num<=last:
            pager+=anchor(label,route(prefix,params={**p,"page":str(num)}),"button secondary")
    pager+='</div>'
    body+=panel(f"{len(keys):,} matching source records",
                table(("Provider","Category","Reported location","Edition","Institutional fields",
                       "Candidate observations","Geography"),results) if results else '<p class="notice">No matching records.</p>')
    body+=pager
    return page(prefix,"Find facilities",body)

def profile_page(prefix,data,key,return_query="",states=None):
    providers,*_=data
    require(key in providers,"Exact provider record not found")
    states=states or {k[1] for k in providers}
    p=search_params(parse_params(return_query,("dataset","state","q","evidence","page")),states) if return_query else {"dataset":key[0],"state":key[1]}
    profile=dossier.build_profile(key,*data)
    require(set(profile)==PROFILE_KEYS and profile["provider_directory_record"]==providers[key] and
            profile["identity_status"]=="source_record_not_canonical_property" and
            profile["property_identity"]=="unresolved" and profile["public_promotion"] is False and
            profile["legal_ownership"]=="not_established_by_this_dossier" and
            profile["current_compliance"]=="not_established_by_this_dossier","Private dossier claim boundary")
    r=profile["provider_directory_record"]
    body=anchor("Back to research",route(prefix,params=p),"button secondary")
    body+=('<section class="dossier-header"><p class="eyebrow">'+esc(LABELS[key[0]])+" / "+esc(key[1])+" / "+esc(key[2])+
           '</p><h2>'+esc(r["name"])+'</h2><p>'+esc(r["city"])+', '+esc(key[1])+'</p></section>')
    body+='<div class="dossier-grid">'
    body+=panel("Source identity",render_value(profile["provider_directory_record"],"/provider_directory_record"))
    body+=panel("Institutional observations",render_value(profile["institutional"],"/institutional"))
    body+=panel("Reported geography",render_value(profile["geography"],"/geography"))
    bounds={k:profile[k] for k in ("identity_status","property_identity","legal_ownership","current_compliance","public_promotion")}
    body+=panel("Evidence boundaries",''.join('<p>'+esc(k)+": "+render_value(v,"/"+k)+'</p>' for k,v in bounds.items())+
                note("No confirmed ownership, physical site, equipment need, current compliance or property risk is established."))
    body+='</div>'
    c=profile["candidate_evidence"]
    require(set(c)=={"status","observations"} and isinstance(c["observations"],list),"Candidate section contract")
    blocks='<p>'+render_value(c["status"],"/candidate_evidence/status")+'</p>'
    for i,obs in enumerate(c["observations"]):
        require(obs.get("edition") in LANES and obs.get("relationship")=="unconfirmed_candidate","Unqualified relationship")
        blocks+='<details class="advanced-options"><summary>'+esc(obs["edition"])+" · "+esc(obs["section"])+'</summary>'+render_value(obs,pointer("/candidate_evidence/observations",i))+'</details>'
    if not c["observations"]:
        blocks+=note("No candidate observations in the selected archives; this is not evidence that a property or service is absent.")
    body+=panel("Candidate source evidence",blocks)
    return page(prefix,"Facility dossier",body)

def coverage_page(prefix,report):
    names=("dossiers_checked","institutional_field_observations","candidate_observations",
           "candidate_source_editions","with_institutional","with_candidate_evidence","with_geography_outcome")
    fields={k:report[k] for k in names if k in report}
    require(report.get("status")=="PASS" and all(type(v) is int and v>=0 for v in fields.values()),"Archive qualification unavailable")
    body=panel("Verified private research coverage",render_value(fields,"/coverage")+
               note("These are source-record and observation counts, not distinct properties. Source editions remain separate; private records are not cleared for public release."))
    body+=panel("Candidate edition coverage",render_value(report.get("candidate_observations_by_edition",{}),"/edition_counts"))
    return page(prefix,"Evidence coverage",body)

class ScalarReader(HTMLParser):
    """Independent DOM-text reconciliation for qualification; no private values logged."""
    def __init__(self):
        super().__init__(convert_charrefs=True);self.values={};self.path=None
    def handle_starttag(self,tag,attrs):
        path=dict(attrs).get("data-evidence-path")
        if path is not None:
            require(tag=="span" and self.path is None and path not in self.values,"Duplicate rendered evidence path")
            self.path=path;self.values[path]=""
    def handle_data(self,data):
        if self.path is not None:self.values[self.path]+=data
    def handle_endtag(self,tag):
        if tag=="span" and self.path is not None:self.path=None

def expected_scalars(value,path=""):
    if isinstance(value,dict):
        return {k:v for name,x in value.items() for k,v in expected_scalars(x,pointer(path,name)).items()}
    if isinstance(value,list):
        return {k:v for i,x in enumerate(value) for k,v in expected_scalars(x,pointer(path,i)).items()}
    return {path:literal(value)}

def verify_rendering(data,report):
    providers,values,fields,observations,geo=data
    require(report.get("status")=="PASS" and len(providers)==report["dossiers_checked"],"Private workspace directory parity")
    # One exact representative of each available directory category, each
    # candidate lane, institutional coverage, and geographic candidate outcome.
    fixtures=set()
    for source in DATASETS:
        matches=[k for k in providers if k[0]==source]
        if matches:fixtures.add(min(matches))
    for lane in LANES:
        matches=[k for k,rows in observations.items() if any(x["edition"]==lane for x in rows)]
        if matches:fixtures.add(min(matches))
    if values:fixtures.add(min(values))
    if geo:fixtures.add(min(geo))
    states={k[1] for k in providers};checked=0
    for key in sorted(fixtures):
        profile=dossier.build_profile(key,*data)
        parser=ScalarReader();parser.feed(profile_page("/verification/",data,key,states=states));parser.close()
        require(parser.values==expected_scalars(profile),"Private workspace rendered scalar parity")
        checked+=len(parser.values)
    p=search_params({},states)
    require(len(query_records(data,p))==len(providers),"Private workspace complete search parity")
    for source in DATASETS:
        p=search_params({"dataset":source},states)
        require(len(query_records(data,p))==sum(k[0]==source for k in providers),"Private workspace category parity")
    return {"status":"PASS","directory_source_records":len(providers),
            "representative_dossiers_rendered_in_memory":len(fixtures),
            "exact_scalar_cells_reconciled":checked,
            "directory_categories":len({k[0] for k in providers}),
            "candidate_lanes_represented":len({x["edition"] for rows in observations.values() for x in rows}),
            "private_html_artifacts":0,"private_row_artifacts":0,"public_promotion":False,
            "actual_local_operator_session_verified":False}

class PrivateServer(ThreadingHTTPServer):
    daemon_threads=True
    def handle_error(self,request,client_address):
        # Never print request paths or private exception details.
        pass

def make_handler(data,report,token,css):
    require(re.fullmatch(r"[A-Za-z0-9_-]{32,128}",token) is not None,"Invalid session token")
    states={k[1] for k in data[0]};prefix="/"+token+"/"
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def send_safe(self,status,body,content_type="text/plain; charset=utf-8"):
            raw=body if isinstance(body,bytes) else body.encode("utf-8")
            self.send_response(status)
            for k,v in {"Content-Type":content_type,"Content-Length":str(len(raw)),
                        "Cache-Control":"no-store, max-age=0","Pragma":"no-cache",
                        "Referrer-Policy":"no-referrer","Content-Security-Policy":CSP,
                        "X-Content-Type-Options":"nosniff","X-Frame-Options":"DENY",
                        "Cross-Origin-Resource-Policy":"same-origin","X-Robots-Tag":"noindex, nofollow, noarchive"}.items():
                self.send_header(k,v)
            self.end_headers()
            if self.command!="HEAD":self.wfile.write(raw)
        def send_error(self,code,message=None,explain=None):
            self.send_safe(code,"Request rejected.")
        def do_GET(self):
            host="127.0.0.1:"+str(self.server.server_port)
            if self.headers.get_all("Host")!=[host] or self.headers.get("Origin") not in (None,"http://"+host) or self.headers.get("Sec-Fetch-Site") not in (None,"none","same-origin"):
                return self.send_safe(403,"Request rejected.")
            if len(self.path)>2048:return self.send_safe(414,"Request rejected.")
            try:
                u=urlsplit(self.path)
                require(not u.scheme and not u.netloc and not u.fragment,"Invalid request target")
                parts=u.path.split("/",2)
                if len(parts)!=3 or not secrets.compare_digest(parts[1],token):
                    return self.send_safe(404,"Request rejected.")
                endpoint=parts[2]
                if endpoint=="style.css":
                    require(not u.query,"Invalid stylesheet request")
                    return self.send_safe(200,css,"text/css; charset=utf-8")
                if endpoint=="":
                    body=search_page(prefix,data,parse_params(u.query,("dataset","state","q","evidence","page")),states)
                elif endpoint=="facility":
                    p=parse_params(u.query,("dataset","state","ccn","return"))
                    require(set(p)>={"dataset","state","ccn"} and p["dataset"] in DATASETS and p["state"] in states and
                            re.fullmatch(r"[A-Z0-9]{6}",p["ccn"]) is not None,"Invalid exact provider key")
                    body=profile_page(prefix,data,(p["dataset"],p["state"],p["ccn"]),p.get("return",""),states)
                elif endpoint=="coverage":
                    require(not u.query,"Invalid coverage query");body=coverage_page(prefix,report)
                else:return self.send_safe(404,"Request rejected.")
                return self.send_safe(200,body,"text/html; charset=utf-8")
            except (ValueError,KeyError):
                return self.send_safe(400,"The requested exact research scope is invalid or unavailable.")
            except Exception:
                return self.send_safe(500,"Private research could not be rendered.")
        def do_HEAD(self):self.send_safe(405,"Request rejected.")
        def do_POST(self):self.send_safe(405,"Request rejected.")
    return Handler

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--authorized-private-session",action="store_true")
    parser.add_argument("--verify-only",action="store_true")
    parser.add_argument("--receipt",type=Path)
    parser.add_argument("--port",type=int,default=0)
    args=parser.parse_args()
    try:
        require(0<=args.port<=65535,"Invalid local port")
        require(args.verify_only or (args.authorized_private_session and os.environ.get("GITHUB_ACTIONS")!="true"),
                "Explicit authorized local session required; interactive CI disabled")
        require(args.verify_only or args.receipt is None,"Only aggregate verification may write a receipt")
        if args.receipt:
            require(not args.receipt.exists() and not args.receipt.is_symlink() and
                    not args.receipt.resolve().is_relative_to(ROOT),"Aggregate receipt must be new and outside repository")
        css=style_bytes()
        dossier.archive.run_key(os.environ);os.umask(0o077);store=dossier.inv.ReadOnlyAzure(os.environ)
        try:
            with tempfile.TemporaryDirectory(prefix="facilitysignal-local-workspace-") as tmp:
                report,data=dossier.qualify(store,Path(tmp),json.loads(dossier.inv.LEDGER.read_text()))
                result=verify_rendering(data,report)
                if args.verify_only:
                    if args.receipt:
                        with args.receipt.open("x",encoding="utf-8") as f:json.dump(result,f,sort_keys=True)
                    print("FACILITYSIGNAL_PRIVATE_WORKSPACE_VERIFIED "+json.dumps(result,sort_keys=True),flush=True)
                else:
                    token=secrets.token_urlsafe(32)
                    with PrivateServer(("127.0.0.1",args.port),make_handler(data,report,token,css)) as server:
                        print("Private read-only session (do not share): http://127.0.0.1:"+str(server.server_port)+"/"+token+"/",flush=True)
                        try:server.serve_forever()
                        except KeyboardInterrupt:pass
        finally:store.close()
    except Exception:
        parser.exit(1,"Private workspace authorization, archive verification or rendering failed. No private details emitted.\n")

if __name__=="__main__":main()
