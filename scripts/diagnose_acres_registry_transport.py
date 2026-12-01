"""One bounded, public-only transport discriminator after HTTP 404.
No private input, no archive reads/writes, no retry, no retained feature values.
"""
import json, urllib.error
from scripts.archive_acres_registry_membership import get,metadata,membership,WHERE,FIELDS
from build_combined import require

def diagnose():
    evidence={"status":"FAIL","completed_stages":[],"retained_feature_rows":0,"private_inputs":0,"azure_writes":0}
    stage="initial"
    def traced(path,params):
        nonlocal stage
        if path=="":stage="root_metadata"
        elif path=="/0":stage="layer_metadata"
        elif params.get("returnCountOnly")=="true":stage="public_count"
        elif params.get("returnIdsOnly")=="true":stage="public_object_id_membership"
        else:stage="object_id_page_"+str(len(params["objectIds"].split(",")))
        obj=get(path,params)
        evidence["completed_stages"].append(stage)
        return obj
    try:
        before=metadata(traced);ids=membership(traced)
        evidence["explicit_public_y_count"]=len(ids)
        require(len(ids)>=2,"ACRES diagnostic sample not available")
        for size in sorted({2,min(before["page_size"],len(ids))}):
            batch=ids[:size]
            p={"where":WHERE,"objectIds":",".join(map(str,batch)),"outFields":",".join(FIELDS),"returnGeometry":"false","f":"json"}
            obj=traced("/0/query",p);rows=obj.get("features")
            require(isinstance(rows,list) and len(rows)==size and not obj.get("exceededTransferLimit"),"ACRES diagnostic page incomplete")
            require(all(set(r)=={"attributes"} and set(r["attributes"])==set(FIELDS) and r["attributes"]["PUBLIC_IND"]=="Y" for r in rows),"ACRES diagnostic field scope")
            require({r["attributes"]["OBJECTID"] for r in rows}==set(batch),"ACRES diagnostic membership")
        require(metadata(traced)==before,"ACRES diagnostic edition drift")
        evidence["status"]="PASS"
    except urllib.error.HTTPError as e:
        evidence.update(failure_stage=stage,http_status=e.code)
    except Exception as e:
        evidence.update(failure_stage=stage,error_type=type(e).__name__)
    print("FACILITYSIGNAL_ACRES_TRANSPORT_DIAGNOSTIC",json.dumps(evidence,sort_keys=True))
    return evidence["status"]=="PASS"

if __name__=="__main__":
    raise SystemExit(0 if diagnose() else 1)
