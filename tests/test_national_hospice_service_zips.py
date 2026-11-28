from copy import deepcopy
import csv
from hashlib import sha256
import io
import json
from unittest import TestCase

from scripts import qualify_national_hospice_service_zips as q

ZIPS = [["AZ","001500",f"0{1000+i}"] for i in range(96)]  # Synthetic formats, no geographical relationship.
ROWS = ZIPS + [["CA","001501","90000"],["CA","001501","90000"],["CA","001501",""],
               ["TX","001501"," 8999"],["CA","001501","XYZ"],["PA","001502","12345"],
               ["PA","001502","12345"],["WA","001503","01234"],["OR","001503","00000"],
               ["ZZ","001503","00001"],["CA","01501","90222"],["NY","001504","", "extra"],
               ["NY","001504",""],["NY","009999",""]]
DIR = {"source":"hospice","row_count":6,"release":q.RELEASE,
       "records":[{"ccn":f"00150{i}","state":state} for i,state in enumerate(("AZ","CA","FL","WA","NY","ME"))]}
RAW_PROOF = {"kind":"hospice_service_zip_offline_complete_scope_only","catalog_id":"95rg-2usp","publisher_release":q.RELEASE,
             "publisher_modified":q.MODIFIED,"publisher_national_rows":q.NATIONAL_ROWS,"public_hospice_directory_sha256":q.DIRECTORY_SHA,
             "exact_provider_and_main_office_state":True,"source_response_sha256":q.PROBE_RESPONSE_SHA,"publisher_filtered_count":96,
             "unique_literal_service_zip_count":96,"retained_provider_rows":0,"retained_zip_values":0}


def make(rows=None,header=q.HEADERS,dir_obj=None,proof=None,legacy_trailer=True):
    data=deepcopy(ROWS if rows is None else rows)
    stream=io.StringIO(newline="")
    writer=csv.writer(stream)
    writer.writerow(header)
    writer.writerows(data)
    source=stream.getvalue().encode()
    directory=json.dumps(DIR if dir_obj is None else dir_obj).encode()
    receipt=json.dumps(RAW_PROOF if proof is None else proof).encode()+ (bytes((92,110)) if legacy_trailer else b"\n")
    pins=q.Pins(len(source),len(data),6,len(directory),sha256(directory).hexdigest(),sha256(receipt).hexdigest())
    admission={x:q.edition(pins) for x in ("before","after")}
    return source,directory,receipt,admission,pins


class OneRead:
    def __init__(self,data):
        self.data=data
        self.calls=[]
    def read(self,n):
        self.calls.append(n)
        if len(self.calls)>1:
            raise AssertionError("unexpected probe/retry")
        return self.data[:n]


class NationalHospiceTest(TestCase):
    def test_pinned_directory_and_national_plan_use_only_existing_bytes(self):
        from pathlib import Path
        file=Path(__file__).resolve().parents[1]/"web/public-directory/hospice.json"
        self.assertEqual(len(q.directory_rows(file.read_bytes(),q.EXACT)),6470)
        p=q.plan()
        net=p["network_if_separately_approved"]
        self.assertEqual((net["csv_request_limit"],net["raw_csv_read_including_sentinel"]),(1,4730706))
        self.assertEqual(net["max_response_body_bytes_all"],4_927_314)
        self.assertIsNone(p["source"]["publisher_sha256"])
        self.assertFalse(p["publication_approved"])

    def test_exact_disjoint_counts_and_independent_diagnostics_are_not_conflated(self):
        r=q.qualify(*make())
        self.assertEqual(r["source_row_dispositions_identity_first"],
            {"malformed_row_width":1,"malformed_ccn":1,"malformed_main_office_state":1,"unmatched_ccn":1,"wrong_main_office_state":4,
             "blank_zip":2,"malformed_zip":1,"duplicate_eligible_literal_triple":1,"eligible_unique_literal_triple":98})
        self.assertEqual(r["source_duplicate_literal_rows_all_scopes"],2) # eligible duplicate and two wrong-state copies.
        self.assertEqual(r["zip_shape_diagnostics_well_formed_width"],{"blank_zip":3,"malformed_zip":2,"valid_literal_zip5":104})
        self.assertEqual(r["public_directory_providers_with_eligible_zip"],3)
        self.assertEqual(r["public_directory_clean_matched_providers"],1)
        self.assertEqual(r["public_directory_clean_provider_unique_zip_rows"],96)
        self.assertEqual(r["public_directory_with_match_but_contested"],2)
        self.assertEqual(r["public_directory_seen_but_without_eligible_zip"],2)
        self.assertEqual(r["public_directory_never_seen"],1)
        self.assertEqual(r["prior_exact_public_fixture_unique_zip_count"],96)
        self.assertTrue(r["first_observed_digest_only"])
        self.assertEqual(r["publication_clearance"],"pending_first_observed_source_digest_review")
        self.assertEqual((r["retained_provider_rows"],r["retained_zip_values"]),(0,0))
        self.assertNotIn("01000",json.dumps(r))

    def test_publisher_hash_separate_from_observed_and_never_authorizes_release(self):
        raw,d,p,admission,pins=make()
        for x in admission.values(): x["publisher_sha256"]="f"*64
        with self.assertRaisesRegex(ValueError,"digest mismatch"):
            q.qualify(raw,d,p,admission,pins)
        for x in admission.values(): x["publisher_sha256"]=sha256(raw).hexdigest()
        out=q.qualify(raw,d,p,admission,pins)
        self.assertFalse(out["first_observed_digest_only"])
        self.assertEqual(out["publication_clearance"],"pending_independent_release_review")

    def test_hold_if_catalog_headers_size_or_edition_disagree(self):
        raw,d,p,admission,pins=make()
        for phase in ("before","after"):
            for k,v in (("release","2027-02-01"),("modified","2026-11-06"),("rows",q.NATIONAL_ROWS),
                        ("wire_content_length",pins.size+1),("wire_content_type","application/zip"),
                        ("wire_last_modified","2026-11-06"),("url",q.SOURCE+"?latest"),
                        ("catalog_response_sha256","0"*64),("publisher_sha256","short")):
                invalid=deepcopy(admission);invalid[phase][k]=v
                with self.subTest(phase=phase,k=k),self.assertRaises(ValueError):
                    q.qualify(raw,d,p,invalid,pins)
        with self.assertRaisesRegex(ValueError,"header drift"):
            q.qualify(*make(header=tuple(reversed(q.HEADERS))))

    def test_literal_target_reconciliation_and_bound_remain_mandatory(self):
        for bad in (["AZ","001500","1001"],["AZ","001500"," 01001"],["AZ","001500","01000"],
                    ["CA","001500","01001"],["az","001500","01001"],["AZ","001500","01001","extra"]):
            invalid=deepcopy(ROWS);invalid[1]=bad
            with self.subTest(bad=bad),self.assertRaisesRegex(ValueError,"prior proof"):
                q.qualify(*make(rows=invalid))
        raw,d,p,a,pins=make()
        with self.assertRaisesRegex(ValueError,"byte size"): q.qualify(raw+b" ",d,p,a,pins)
        with self.assertRaisesRegex(ValueError,"directory pin"): q.qualify(raw,d+b" ",p,a,pins)

    def test_exact_prior_aggregate_legacy_rendering_pinned_before_parse(self):
        raw,d,p,a,pins=make()
        with self.assertRaisesRegex(ValueError,"receipt missing or changed"):
            q.qualify(raw,d,p[:-2]+b"\n",a,pins)
        self.assertEqual(q.qualify(*make(legacy_trailer=False))["prior_exact_public_fixture_unique_zip_count"],96)
        altered={**RAW_PROOF,"retained_zip_values":96}
        with self.assertRaisesRegex(ValueError,"proof drift"):
            q.qualify(*make(proof=altered))

    def test_transport_guard_rejects_redirect_partial_encoding_and_size_drift(self):
        q.admit_wire(200,q.SOURCE,"identity",str(q.SIZE),"text/csv",q.LAST_MODIFIED)
        for status,uri,encoding,length,media_type,modified in (
            (302,q.SOURCE,None,str(q.SIZE),"text/csv",q.LAST_MODIFIED),
            (206,q.SOURCE,None,str(q.SIZE),"text/csv",q.LAST_MODIFIED),
            (200,q.SOURCE+"?latest",None,str(q.SIZE),"text/csv",q.LAST_MODIFIED),
            (200,q.SOURCE,"gzip",str(q.SIZE),"text/csv",q.LAST_MODIFIED),
            (200,q.SOURCE,None,None,"text/csv",q.LAST_MODIFIED),
            (200,q.SOURCE,None,str(q.SIZE),"application/zip",q.LAST_MODIFIED),
            (200,q.SOURCE,None,str(q.SIZE),"text/csv","2026-11-06")):
            with self.subTest(status=status,uri=uri,encoding=encoding,length=length,media=media_type),self.assertRaises(ValueError):
                q.admit_wire(status,uri,encoding,length,media_type,modified)
        raw,_,_,_,pins=make()
        reader=OneRead(raw)
        self.assertEqual(q.read_one_body(reader,pins),raw)
        self.assertEqual(reader.calls,[pins.size+1])
        for body in (raw+b"x",raw[:-1]):
            probe=OneRead(body)
            with self.assertRaisesRegex(ValueError,"oversized"):q.read_one_body(probe,pins)
            self.assertEqual(probe.calls,[pins.size+1])
