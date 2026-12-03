"""Review the exact official hospice data dictionary, not provider record values.

Only the already-qualified public static reference document is fetched.
No workbook request, data rows, images, embedded files, links or Blob writes.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import tempfile
import xml.etree.ElementTree as ET

from build_combined import require
from scripts import qualify_qcor_hospice_workbook as q

DIGEST = "0d47d1ee2032b470e9c037917478981bc1db442fe9fd4dace7a8285ed2657616"
SIZE = 211881
XML_DIGEST = "7a8fc42f32ac09024f207b87416071049f59844d99b9571a0d6413b7effe79f0"
QUALIFICATION_RUN = 47167328014
SENSITIVE_SHAPE = re.compile(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}|\b\d{3}-\d{2}-\d{4}\b|"
                             r"\b(?:\+?1[-. ]?)?\(?\d{3}\)?[-. ]\d{3}[-. ]\d{4}\b")


def extract(path):
    raw = q.safe_zip(path, "word/document.xml", 30_000_000)
    require(len(raw) <= 5_000_000 and b"<!DOCTYPE" not in raw.upper()
            and b"<!ENTITY" not in raw.upper(), "dictionary XML bound")
    root = ET.fromstring(raw)
    require(root.tag == q.W+"document", "dictionary XML root")
    paragraphs = []
    withheld = 0
    for ordinal,p in enumerate(root.iter(q.W+"p"),1):
        text = "".join((x.text or "") if x.tag == q.W+"t" else
                       "\t" if x.tag == q.W+"tab" else
                       "\n" if x.tag in (q.W+"br",q.W+"cr") else ""
                       for x in p.iter()).strip()
        if not text:
            continue
        require(len(text)<=5000 and not any(ord(ch)<32 and ch not in "\t\n\r" for ch in text),
                "dictionary paragraph bound")
        # This is public dictionary metadata, not a general redaction tool.
        # Exclude obvious contact or personal identifier-shaped examples.
        blocked = bool(SENSITIVE_SHAPE.search(text))
        withheld += int(blocked)
        paragraphs.append({"paragraph_ordinal":ordinal,"text":None if blocked else text,
                           "withheld_contact_or_identifier_shape":blocked})
    require(0 < len(paragraphs) <= 100 and sum(len(p["text"] or "") for p in paragraphs)<=50000,
            "dictionary metadata bound")
    return {"document_xml_sha256":hashlib.sha256(raw).hexdigest(),
            "paragraph_count":len(paragraphs),"withheld_paragraphs":withheld,
            "paragraphs":paragraphs,"scope":"Official static public data-dictionary metadata only. "
            "Not a qualification of row values, code domains or patient-level data."}


def review(path):
    require(path.stat().st_size==SIZE and hashlib.file_digest(path.open("rb"),"sha256").hexdigest()==DIGEST,
            "exact dictionary edition required")
    result=extract(path)
    require(result["document_xml_sha256"]==XML_DIGEST and result["paragraph_count"]==37,
            "exact prior dictionary XML profile")
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--audit",type=Path,required=True)
    args=p.parse_args()
    require(not args.audit.exists() and not args.audit.resolve().is_relative_to(q.ROOT),
            "fresh external audit path")
    stage="dictionary_transport"
    try:
        with tempfile.TemporaryDirectory(prefix="hospice-dictionary-") as tmp:
            path=Path(tmp)/"dictionary.docx"
            meta=q.download(q.DICTIONARY,path,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
            require(meta["sha256"]==DIGEST and meta["bytes"]==SIZE,"dictionary drift")
            stage="exact_dictionary_review"
            result=review(path)
        result.update(status="PUBLIC_DICTIONARY_METADATA_REVIEW",publisher=meta,
                      qualification_run=QUALIFICATION_RUN,publisher_dictionary_downloads=1,
                      publisher_workbook_downloads=0,retained_row_level_records=0,
                      azure_writes=0,public_promotion=False)
        with args.audit.open("x",encoding="utf-8") as f:
            json.dump(result,f,sort_keys=True,indent=2)
            f.write("\n")
        # Log only fixed aggregate metadata; definitions are in the audit.
        print("FACILITYSIGNAL_HOSPICE_DICTIONARY_REVIEW",json.dumps({
            "status":result["status"],"paragraph_count":result["paragraph_count"],
            "withheld_paragraphs":result["withheld_paragraphs"],"document_xml_sha256":result["document_xml_sha256"],
            "publisher_sha256":meta["sha256"],"publisher_workbook_downloads":0,
            "azure_writes":0,"public_promotion":False},sort_keys=True),flush=True)
    except Exception:
        p.exit(1,"Hospice dictionary metadata review stopped at "+stage+"; no raw record values emitted.\n")


if __name__=="__main__":
    main()
