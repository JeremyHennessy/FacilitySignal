from copy import deepcopy
from hashlib import sha256
import csv
import io
import json
import unittest

from scripts import qualify_nursing_cycle1_fire_summary as q


D = "2026-10-01"
A, B, C = ("000001", "AA"), ("000002", "BB"), ("000003", "AA")
ROWS = [[*A,"1",D,"0"],[*B,"1",D,"4"],[*C,"1",D,""],[*B,"2",D,"2.000"],[*A,"3",D,"0.0"]]


class ReadSpy:
    def __init__(self, raw):
        self.raw = raw
        self.calls = []

    def read(self, amount):
        self.calls.append(amount)
        if len(self.calls) > 1:
            raise AssertionError("Unexpected follow-up read")
        return self.raw[:amount]


def build(rows=None, header=q.FIELDS, raw_directory=None, directory_entries=None):
    if rows is None:
        rows = deepcopy(ROWS)
    if raw_directory is None:
        entries = directory_entries or [A,B,C]
        raw_directory = json.dumps({"source":"nursing", "release":q.RELEASE, "row_count":len(entries),
                                    "records":[{"ccn":ccn,"state":state} for ccn,state in entries]}).encode()
    buf = io.StringIO(newline="")
    out = csv.writer(buf)
    out.writerow(header)
    out.writerows(rows)
    raw = buf.getvalue().encode()
    pins = q.Pins(len(raw),sha256(raw).hexdigest(),len(raw_directory),sha256(raw_directory).hexdigest(),
                  sha256("\n".join(q.FIELDS).encode()).hexdigest(),len(q.FIELDS),3,
                  {"1":3,"2":1,"3":1},{"blank":1,"reported_zero":2,"reported_positive":2})
    admission=q.plan()["source"]|{"count":pins.row_count}
    return raw,raw_directory,{"before":dict(admission),"after":dict(admission)},pins


class CycleOneFireTest(unittest.TestCase):
    def test_exact_cycle_1_states_without_provider_or_individual_value(self):
        obj=q.qualify(*build())
        self.assertEqual(obj["cycle_1_exact_ccn_state_rows"],3)
        self.assertEqual(obj["cycle_1_count_states"],{"blank":1,"reported_zero":1,"reported_positive":1})
        self.assertEqual(obj["source_all_cycle_count_states"],{"blank":1,"reported_zero":2,"reported_positive":2})
        self.assertEqual(obj["retained_provider_rows"],0)
        self.assertEqual(obj["publication_clearance"],"pending")
        self.assertNotIn(A[0],json.dumps(obj))

    def test_no_transport_required_for_plan_and_exact_existing_directory(self):
        p=q.plan()
        self.assertEqual(p["source"]["count"],43931)
        self.assertEqual(p["separate_transport_requirements"]["bounded_source_read_bytes"],9_971_573)
        self.assertLess(p["separate_transport_requirements"]["bounded_source_read_bytes"],10*1024**2)
        self.assertEqual(p["separate_transport_requirements"]["max_catalog_and_count_requests"],4)
        self.assertEqual(p["separate_transport_requirements"]["max_publisher_response_body_bytes_all_requests"],10_102_645)
        audit=json.loads((q.ROOT/"research/coverage_status.json").read_bytes())["nursing_survey_qualified_baselines"]["summary"]["audit"]
        self.assertEqual((audit["source_sha256"],audit["bytes"],audit["columns"],audit["input_rows"]),
                         (q.SOURCE_SHA,q.SOURCE_SIZE,q.EXACT.columns,q.EXACT.row_count))
        self.assertEqual(audit["cycle_counts"],q.EXACT.cycle_rows)
        self.assertEqual(len(q.directory_ids((q.ROOT/"web/public-directory/nursing.json").read_bytes(),q.EXACT)),14686)

    def test_unsigned_december_or_mutable_edition_held_before_qualifier_looks_at_bytes(self):
        raw,directory,meta,pins=build()
        for phase in ("before","after"):
            for change in ({"released":"2026-12-02"},{"access_level":"restricted"},{"count":43932},{"distribution_url":q.URL+"?latest"}):
                x=deepcopy(meta);x[phase].update(change)
                with self.subTest(phase=phase,change=change), self.assertRaisesRegex(ValueError,"Edition/count hold"):
                    q.qualify(None,None,x,pins)
        with self.assertRaisesRegex(ValueError,"two edition"):
            q.qualify(raw,directory,{"after":meta["after"]},pins)

    def test_one_exact_bounded_read_and_transport_predicates(self):
        q.preflight_http(200,q.URL,str(q.SOURCE_SIZE),"identity")
        q.preflight_http(200,q.URL,None,None)
        for args in ((302,q.URL,None,None),(403,q.URL,None,None),(200,q.URL+"/",None,None),
                     (200,q.URL,str(q.SOURCE_SIZE+1),None),(200,q.URL,None,"gzip"),(206,q.URL,None,None)):
            with self.subTest(args=args),self.assertRaises(ValueError):
                q.preflight_http(*args)
        ok=ReadSpy(b"abc")
        self.assertEqual(q.read_exact(ok,3,8),b"abc")
        self.assertEqual(ok.calls,[4])
        for raw in (b"ab",b"abcd",b"abcdefghijk"):
            bad=ReadSpy(raw)
            with self.assertRaisesRegex(ValueError,"byte length"):
                q.read_exact(bad,3,8)
            self.assertEqual(bad.calls,[4])

    def test_source_and_directory_body_pins_fail_closed(self):
        raw,directory,meta,pins=build()
        with self.assertRaisesRegex(ValueError,"Publisher CSV digest"):
            q.qualify(raw.replace(b"4",b"9"),directory,meta,pins)
        with self.assertRaisesRegex(ValueError,"directory pin"):
            q.qualify(raw,directory.replace(b"AA",b"ZZ"),meta,pins)
        with self.assertRaisesRegex(ValueError,"header/reorder"):
            q.qualify(*build(header=tuple(reversed(q.FIELDS))))

    def test_exact_identity_no_normalization_and_duplicates_held(self):
        for invalid in [[A[0],B[1],"1",D,"0"],[" "+A[0],A[1],"1",D,"0"],["000004",A[1],"1",D,"0"], ROWS[1]]:
            rows=deepcopy(ROWS);rows[0]=invalid
            with self.subTest(),self.assertRaises(ValueError):
                q.qualify(*build(rows=rows))
        with self.assertRaisesRegex(ValueError,"malformed or nonunique"):
            q.qualify(*build(directory_entries=[A,A,C]))

    def test_cycles_processing_count_domain_and_completeness(self):
        for column,value in [(2,"4"), (2,"01"), (3,"2026-12-01"), (4,"Not available"),
                             (4,"-1"), (4,"0.25"), (4,"-"), (4,"١")]:
            rows=deepcopy(ROWS);rows[0][column]=value
            with self.subTest(),self.assertRaises(ValueError):
                q.qualify(*build(rows=rows))
        with self.assertRaisesRegex(ValueError,"Row count or cycle totals"):
            q.qualify(*build(rows=ROWS[:-1]))
        rows=deepcopy(ROWS);rows[0][-1]="2"
        with self.assertRaisesRegex(ValueError,"All-cycle"):
            q.qualify(*build(rows=rows))
