"""Allowlist aggregate counts from the hospital replay. Never emit source rows."""
import json
from pathlib import Path
import sys
from scripts import audit_hospital_alpha_recovery as h
from scripts.qualify_hospital_cost import MEASURES

STATES = {"absent","multiple_cells","negative","zero","positive","blank"}
GATES = {"no_base_label","blank_label","multiple_labels","other_or_unresolved",
         "standard_code_candidate","separate_wage_index_coordinate"}
TEXT_GATES = {"no_base_label","multiple_labels","standard_text_candidate",
              "unresolved_code_or_text","separate_wage_index_coordinate"}
EQUATIONS = {"incomplete_absent","incomplete_blank","ambiguous_multiple_cells","equal","different"}


def counts(block, allowed, total):
    h.require(type(block) is dict and block and set(block) <= allowed and
              all(type(v) is int and 0 <= v <= total for v in block.values()) and
              sum(block.values()) == total, "aggregate domain")
    return dict(block)


def joined(block, gates):
    h.require(block["corroborated_reports"] == 3561 and block["reports_outside_scope"] == 2552
              and block["amounts_released"] == 0 and block["subscript_values_included"] is False
              and block["unit_or_description_admission"] is False, "coverage scope")
    source = block["base_coordinate_coverage"]
    h.require(set(source) == set(h.cells.COORDS.values()), "unexpected base line")
    out = {}
    for name in h.cells.COORDS.values():
        buckets = source[name]
        h.require(set(buckets) <= gates, "unexpected label")
        out[name] = {gate:counts(values, STATES, sum(values.values())) for gate,values in buckets.items()}
        h.require(sum(sum(v.values()) for v in out[name].values()) == 3561, "period scope")
    return out


def seal_direct(block, measures):
    names = set(h.cells.direct_cells().values())
    h.require(type(block) is dict and set(block) == names, "direct measure allowlist")
    out = {}
    for name in sorted(names):
        expected = measures[name]
        states = block[name]
        h.require(type(states) is dict and set(states) == set(expected), "direct PUF state reconciliation")
        out[name] = {}
        for state, total in expected.items():
            allowed = {"archive_absent","archive_blank","multiple_cells"}
            allowed |= ({"archive_zero","archive_nonzero"} if state=="stored_null_unresolved"
                        else {"equal_decimal","different_decimal"})
            out[name][state] = counts(states[state],allowed,total)
    return out


def seal(result):
    h.require(result["status"] == "PRIVATE_AGGREGATE_PROFILE_ONLY" and result["archive_sha256"] == h.SOURCE
              and result["common_report_keys"] == 4339 and result["capacity_period_matches"] == 3561
              and result["index_replayed"] is result["extension_replayed"] is result["alpha_member_replayed"] is True
              and result["alpha_rows"] == h.ALPHA and result["reports"] == 6113 and result["azure_writes"] == 0
              and all(result[k] is False for k in ("monetary_scale_qualified","facility_financial_attribution",
                  "numeric_member_opened","raw_values_exported","native_accepted","public_serving_allowed")),
              "hospital profile guard")
    a = result["archive_profile"]
    h.require(a["report_period_rechecked"] is True and a["numeric_rows"] == h.TOTAL
              and a["report_keys"] == 6113 and a["shards"] == 7 and a["row_values_exported"] is False
              and a["source_sha256"] == h.SOURCE and a["public_promotion"] is False, "archived scope")
    equations = {f"A:{i}:1+2=3":counts(a["worksheet_a_accounting"][f"A:{i}:1+2=3"],EQUATIONS,6113)
                 for i in range(6,11)}
    measures = {k:counts(result["retained_puf_measure_states"][k],
                         {"zero","positive","negative","stored_null_unresolved"},3561) for k in MEASURES}
    by_code = joined(a["period_and_code_coverage"],GATES)
    by_text = joined(a["period_code_and_text_coverage"],TEXT_GATES)
    for k in by_code:
        for state in STATES:
            h.require(sum(v.get(state,0) for v in by_code[k].values()) ==
                      sum(v.get(state,0) for v in by_text[k].values()), "description count mismatch")
            h.require(by_text[k].get("standard_text_candidate",{}).get(state,0) <=
                      by_code[k].get("standard_code_candidate",{}).get(state,0), "description exceeds code")
    return dict(status="PINNED_PRIVATE_AGGREGATE_ONLY", archive_sha256=h.SOURCE, extension_sha256=h.EXTENSION,
                numeric_rows=h.TOTAL,shards=7,reports=6113,alpha_rows=h.ALPHA,common_keys=4339,cohort_reports=3561,
                puf_state_counts=measures,base_code_states=by_code,base_code_and_text_states=by_text,
                matched_report_parity=seal_direct(a["matched_report_parity"],measures),
                worksheet_a_accounting_all_reports=equations,amounts_released=0,public_serving_allowed=False,
                numeric_zip_member_opened=False,azure_writes=0,monetary_scale_qualified=False,native_accepted=False)


if __name__ == "__main__":
    source, dest = map(Path,sys.argv[1:])
    aggregate = seal(json.loads(source.read_bytes()))
    with dest.open("x") as f:
        json.dump(aggregate,f,sort_keys=True,indent=2)
        f.write("\n")
