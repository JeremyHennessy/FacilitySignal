"""ASC alternative CMS editions. Aggregate-only archive and column diagnostics.

Two public links from the CMS ASC listing. No credentials, redirects, retry,
extraction to disk, narrative output, event association or public admission.
A new archive is never substituted for FS-025. No publication rights inferred.
"""
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import tempfile
from urllib.error import HTTPError, URLError
from urllib.request import build_opener, HTTPRedirectHandler
from zipfile import ZipFile, BadZipFile

from scripts.audit_qcor_public_private_boundaries import ROOT, REGISTER, require

TARGETS = {
    "complaint": "https://www.cms.gov/medicare/provider-enrollment-and-certification/"
                 "certificationandcomplianc/downloads/asc-complaint-2567.zip",
    "survey_2023q2": "https://www.cms.gov/files/zip/full-text-statements-deficiencies-asc-surveys-2023q2.zip",
}
CAP = 100_000_000
LIMIT = 1_000_000_000
AUTH = {"agency", "surveyagency", "surveyingagency", "stateagency", "surveyingentity",
        "surveyagencytype", "surveyauthority", "authority", "accreditingorganization",
        "accreditationorganization", "surveyconductedby", "surveysource", "surveyagent",
        "conductedby", "surveyprovider", "ao", "aoid", "sa", "survagency"}
KNOWN = AUTH | {"ccn", "facilityid", "providernumber", "providernum", "provnum", "eventid",
                "surveyeventid", "surveyid", "state", "statecode", "surveydate", "surveytype",
                "surveyexitdate", "inspectiondate", "deficiencytag", "tag", "tagtype", "tagnum",
                "deficiencytagtype", "deficiencydescription", "statementofdeficiencytext",
                "statementofdeficiencies", "deficiencytext", "tagdescription", "cmps"}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def headers(rows):
    # Only the header is inspected. Unknown text, including possible non-header
    # cells, stays private. A missing match cannot establish agency absence.
    row = next(iter(rows), ())
    require(0 < len(row) <= 512, "header shape")
    keys = [re.sub("[^a-z0-9]", "", str(v).casefold()) for v in row]
    return dict(columns=len(keys), recognized=[k for k in keys if k in KNOWN],
                unknown=sum(k not in KNOWN for k in keys),
                potential_authority_headers=[k for k in keys if k in AUTH],
                header_sha256=hashlib.sha256(json.dumps(list(row), default=str).encode()).hexdigest())


def bounded(z, remaining, max_members):
    infos = z.infolist()
    require(0 < len(infos) <= max_members and len(set(z.namelist())) == len(infos), "inventory")
    remaining[0] -= sum(i.file_size for i in infos)
    require(remaining[0] >= 0 and all(not i.flag_bits & 1 for i in infos), "size or encryption")
    return [i for i in infos if not i.is_dir()]


def inspect_archive(file):
    budget = [LIMIT]
    result = []
    with ZipFile(file) as z:
        for item in bounded(z, budget, 80):
            ext = Path(item.filename).suffix.lower()
            if ext not in {".csv", ".txt", ".xlsx", ".xls", ".pdf", ".zip", ".docx", ".mdb"}:
                ext = "unknown"
            entry = dict(kind=ext, size=item.file_size, crc32=f"{item.CRC:08x}",
                         name_sha256=hashlib.sha256(item.filename.encode()).hexdigest())
            result.append(entry)
            if ext not in (".csv", ".txt", ".xlsx"):
                entry["schema"] = "uninspected"
                continue
            try:
                with z.open(item) as f:
                    if ext in (".csv", ".txt"):
                        line = f.readline(65537)
                        require(len(line) <= 65536 and b"\0" not in line, "bounded header")
                        text = line.decode("utf-8-sig")
                        delim = max([",", "\t", "|"], key=text.count)
                        entry["headers"] = [headers(csv.reader([text], delimiter=delim, strict=True))]
                    else:
                        import openpyxl
                        require(item.file_size <= CAP, "workbook cap")
                        stream = io.BytesIO(f.read(CAP + 1))
                        with ZipFile(stream) as book:
                            bounded(book, budget, 1000)
                        stream.seek(0)
                        wb = openpyxl.load_workbook(stream, read_only=True, data_only=True, keep_links=False)
                        try:
                            require(0 < len(wb.worksheets) <= 15, "sheet count")
                            entry["headers"] = [headers(ws.iter_rows(max_row=1, values_only=True))
                                                for ws in wb.worksheets]
                        finally:
                            wb.close()
            except Exception:
                entry["schema"] = "unverified"
    return result


def inspect_one(url):
    out = dict(url=url, authority_verified=False, rows_admitted=0)
    try:
        with build_opener(NoRedirect()).open(url, timeout=90) as response, tempfile.TemporaryFile() as f:
            require(response.status == 200 and response.url == url, "response")
            out["http"] = response.status
            digest = hashlib.sha256()
            while block := response.read(1024 * 1024):
                require(f.tell() + len(block) <= CAP, "byte cap")
                digest.update(block)
                f.write(block)
            out.update(bytes=f.tell(), sha256=digest.hexdigest())
            f.seek(0)
            out["members"] = inspect_archive(f)
            out["stage"] = "ARCHIVE_INSPECTED_AUTHORITY_HOLD"
    except HTTPError as e:
        out.update(stage="HTTP_HOLD", http=e.code)
    except (URLError, OSError):
        out.update(stage="TRANSPORT_HOLD")
    except (BadZipFile, ValueError):
        out.update(stage="CONTAINER_HOLD")
    return out


if __name__ == "__main__":
    reg = json.loads((ROOT / REGISTER).read_bytes())
    urls = reg["asc_alternate_publisher_exact_link_resolution_20261212"]["targets"]
    require([x["url"] for x in urls] == list(TARGETS.values()), "reviewed URLs")
    require(reg["families"]["asc"]["public_admission"] == "HOLD", "scope")
    print(json.dumps(dict(archives={k: inspect_one(u) for k, u in TARGETS.items()},
                          public_promotion=False, raw_records_emitted=0, azure_writes=0), sort_keys=True))
