"""One bounded, public EMTALA QCOR export schema qualification. No row publication."""
import argparse
import json
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from scripts import probe_qcor_hospital as probe

URL="https://qcor.cms.gov/downloadEMTALA2567"
REPORT="https://qcor.cms.gov/reportEMTALA.jsp"

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--audit",type=Path,required=True)
    a=p.parse_args()
    if a.audit.exists():raise ValueError("audit already exists")
    # Reuse existing bounded official-host-only single-download implementation;
    # no retries, authentication, new credentials or access-denial workaround.
    probe.URL=URL
    with tempfile.TemporaryDirectory(prefix="qcor-emtala-") as temp:
        path=Path(temp)/"emtala.xlsx"
        meta=probe.download(path)
        sheets=probe.inspect(path)
        audit={"publisher":"CMS QCOR","report_url":REPORT,"export_url":URL,
               "retrieved_at":datetime.now(timezone.utc).isoformat(),
               "download":meta,"sheets":sheets,"status":"downloaded_schema_probe",
               "limitations":["No raw workbook or individual records retained or published.",
                 "Source rows are not unique events, findings, properties or confirmed violations.",
                 "Source-specific field qualification, overlap reconciliation and permitted structured projection required before integration."]}
        a.audit.parent.mkdir(parents=True,exist_ok=True)
        a.audit.write_text(json.dumps(audit,indent=2)+"\n",encoding="utf-8")
        print("EMTALA_PROBE",json.dumps(audit),flush=True)
        if not any(s["recognized_header_row"] for s in sheets):raise ValueError("manual schema review required")

if __name__=="__main__":main()
