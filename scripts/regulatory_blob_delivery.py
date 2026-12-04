"""R00: immutable, qualified regulatory delivery packs in existing private Azure Blob.

No publisher access, pointer changes, private source publication, or UI changes.
Only the exact previously qualified public projections are admitted.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

import azure_national_archive as a
from build_combined import require, sha
from scripts.azure_inventory import verify_inventory
from scripts.azure_verified_extension import fetch_verified, read_small

ROOT = Path(__file__).resolve().parents[1]
PREFIX = a.PREFIX + "/delivery/regulatory/v1"
DOMAIN = "FACILITYSIGNAL_REGULATORY_DELIVERY"
# Explicit edition pins. Adding a new edition requires a new qualified adapter/pin.
PACKS = {
    "cms-nursing-regulatory": ("509b708992019d429e4006c91a63e8e535715d1020a72a686b65cbcecdb2d948", 826963, "build_cms_nursing_regulatory", "CMS_NURSING_REGULATORY_CANDIDATE_RECHECK", 415),
    "cms-qcor-hospital": ("abf49ff108e06e7444fe8184d7137586866ee6e8f75e9a91a8f418a8cdfb149d", 284391, "build_cms_qcor_hospital_regulatory", "CMS_QCOR_HOSPITAL_CANDIDATE_RECHECK", 420),
    "cms-qcor-extension": ("4f056c74aee5d710400dda02cff06c3350f48fa571c883431c9249439d09afe5", 628073, "build_cms_qcor_extension_regulatory", "CMS_QCOR_EXTENSION_CANDIDATE_RECHECK", 296),
    "cms-certification": ("08f95d8bd09de10ec3ddadae458892e91ffa4c5952e40ad68f0aa780c851cb6d", 799990, "build_cms_certification_regulatory", "CMS_CERTIFICATION_CANDIDATE_RECHECK", 222),
}
EMTALA_NAME = "cms-qcor-emtala"
EMTALA_SPEC = ("3f031da1b74a89b68b8c234f8833fe80f9010e4ed21cc60d96f2288778757713", 11772, "build_cms_emtala_regulatory", "EMTALA_RECORD_RECHECK", 390)
EMTALA_CANDIDATE = "d5bbcf1311c5e1f4e569d8a75d88a144727e7213"
EMTALA_SOURCE = "a7ce02e260fb2b2bcbb5838bb3dff97b34674347e2f1c21840386a82e3cb212b"


HPT_NAME = "cms-hpt-enforcement"
HPT_SPEC = ("75ca8a0f0a14998a4561424f10b9eb0c4cd24f2926bff39decf450ed9d545c2d", 13355, "qualify_cms_hpt_public_fields", "HPT_PUBLIC_CANDIDATE_RECHECK", 53)
HPT_CANDIDATE = "fc6def140f30afd9afdc2b803cf8835befc20748"
HPT_SOURCE = "3f221b9685ce5181bda5a61d28c79ba982c3071004f82787543a74272510cee9"


CMP_NAME = "cms-cmp-notice-index"
CMP_SPEC = ("a974759ad71c5e64ea3a448a63a6ea8eda6ad37b40d66acfcbb8e608704ca302", 28, "build_cms_cmp_notice_candidate", "CMP_NOTICE_CANDIDATE_RECHECK", 1)
CMP_CANDIDATE = "272a61edba050b5633c424649182c30055e6e301"
CMP_SOURCE = "0e5c00ba6b5ef1834cd41b12a02db2bb98a7be5a61bc5e1dabe0b53bf9b200e6"


PUBLIC_NOTICE_NAME = "cms-public-certification-notices"
PUBLIC_NOTICE_SPEC = ("ba5a4841dd413564b90a82e3d41377dd16b889e58a75dfcb7430803a47ee5b9a", 382, "build_cms_public_notice_candidate", "CMS_PUBLIC_NOTICE_CANDIDATE_RECHECK", 1)
PUBLIC_NOTICE_CANDIDATE = "f017e5e706d526f0e31712c6feca9ed92d1c90ed"
PUBLIC_NOTICE_SOURCE = "2b4e8264d90ce5c9cc3a13d32b37112b68cb1d64f0316661164d40dfa323f825"


def five_specs():
    return {**PACKS, EMTALA_NAME: EMTALA_SPEC}


def all_specs():
    """Historical six-family contract retained for existing serving consumers."""
    return {**five_specs(), HPT_NAME: HPT_SPEC}


def seven_specs():
    return {**all_specs(), CMP_NAME: CMP_SPEC}


def eight_specs():
    return {**seven_specs(), PUBLIC_NOTICE_NAME: PUBLIC_NOTICE_SPEC}


OPO_NAME = "cms-qcor-opo"
OPO_SPEC = ("b72d9c8849219baeda87b2afeabc70f1ec2102e87d04e5398c75300844b6ec7a", 917, "build_qcor_opo_candidate", "QCOR_OPO_CANDIDATE_RECHECK", 1)
OPO_CANDIDATE = "d91712db7d49442e2fef1df5003ce7972a28cfce"
OPO_SOURCE = "2e2d82fd5975de1ccd73034ef0a0fa1b3f113ea36c24822dfbf6be62e7ead880"


def nine_specs():
    return {**eight_specs(), OPO_NAME: OPO_SPEC}


CAH_NAME = "cms-qcor-cah"
CAH_SPEC = ("ee1bbc91c01ead95af58838a1d6c4733fdbd0aff5e91e5662441618cd8a3dd38", 56226, "build_qcor_cah_candidate", "QCOR_CAH_CANDIDATE_RECHECK", 45)
CAH_CANDIDATE = "2dfe3c10ba93254ed167542fe3384111a85412f7"
CAH_SOURCE = "3155a2152874f5b89767de4834b6e500dcaeed78020a6350b6078c824089c386"


def ten_specs():
    return {**nine_specs(), CAH_NAME: CAH_SPEC}

# The delivery archive also serves source-native clinical context. Its historical
# namespace and prior ten-family release contracts are unchanged. These hospital
# rows are provider information, NOT regulatory events or unique facilities.
GENERAL_NAME = "cms-hospital-general"
GENERAL_SPEC = ("f6f2d93bd0e8d22a595f2b0acd032df26050e8da897918a8c1af63c910bf0801", 5435, "build_cms_hospital_general_candidate", "CMS_HOSPITAL_GENERAL_CANDIDATE_RECHECK", 56)
GENERAL_SOURCE = "ff2a82a7149975fb86348e7f901aa3bcd9f3701e8b0ecd0ab34702df193ff559"
GENERAL_CANDIDATE = "c2cef413428e1e1dd541e5cdb2f64a9a70975145"
GENERAL_LITERAL_SHA = "f308ce8db78db3d8cb215473e3e74a5a08ffd544540e70af7b7b8e40fc528dea"


def eleven_specs():
    return {**ten_specs(), GENERAL_NAME: GENERAL_SPEC}

HCAHPS_NAME = "cms-hospital-reference-hcahps"
HCAHPS_SPEC = ("aafe3f9e3808966de4915b0b5969538f699e85bd4a3b2a7230c07c8d5ed08dc8", 517207, "build_cms_hospital_reference_hcahps_candidate", "CMS_HOSPITAL_REFERENCE_HCAHPS_CANDIDATE_RECHECK", 60)
HCAHPS_CANDIDATE = "d0441d708dc52c0392b0fb03621994b68e69f877"

def twelve_specs():
    return {**eleven_specs(), HCAHPS_NAME: HCAHPS_SPEC}

CLINICAL_NAME = "cms-hospital-clinical"
CLINICAL_SPEC = ("d391abe9c2b7a98e6d9b6f1cc0feb711885ec1437e13db40ace36ba9bc035c97", 511180, "build_cms_hospital_clinical_candidate", "CMS_HOSPITAL_CLINICAL_CANDIDATE_RECHECK", 290)
CLINICAL_CANDIDATE = "a272266346a8b93a07e2906f25d77b364ca68b10"

def thirteen_specs():
    return {**twelve_specs(), CLINICAL_NAME: CLINICAL_SPEC}

OAS_NAME = "cms-hospital-oas"
OAS_SPEC = ("d507e43671276c2bd0c29ae813bccfc20c30ffaaace516a196e09c122fd18945", 263870, "build_cms_hospital_oas_candidate", "CMS_HOSPITAL_OAS_CANDIDATE_RECHECK", 114)
OAS_CANDIDATE = "c7413072091ffdaa264ce4b5a236729828653de5"

def fourteen_specs():
    return {**thirteen_specs(), OAS_NAME: OAS_SPEC}


PAYMENT_NAME = "cms-hospital-payment"
PAYMENT_SPEC = ("a3f2fb6f552f007a154b8e60dfeefa8541aec87db1b33a7c6279d4b2bd5344bc", 41408, "build_cms_hospital_payment_candidate", "CMS_HOSPITAL_PAYMENT_CANDIDATE_RECHECK", 504)
PAYMENT_CANDIDATE = "30950542398c7ed047fd5946f6ac48bc770a573d"


def fifteen_specs():
    return {**fourteen_specs(), PAYMENT_NAME: PAYMENT_SPEC}

PCH_NAME = "cms-hospital-pch"
PCH_SPEC = ("91195ba4c1c52f94a75304cb0cfe6ee85814b357a6d0ef0cff29e351946df330", 6392, "build_cms_hospital_additional_quality_candidate", "CMS_HOSPITAL_ADDITIONAL_QUALITY_CANDIDATE_RECHECK", 45)
PCH_CANDIDATE = "4919e78972cc083b5910892fc0b95359c48542c6"
SUPPLEMENTAL_NAME = "cms-hospital-supplemental"
SUPPLEMENTAL_SPEC = ("80d1869940431c4ec4b08e2c0bddb5cca5b156abc57a6a693aceb305eb457973", 27494, "build_cms_hospital_additional_quality_candidate", "CMS_HOSPITAL_ADDITIONAL_QUALITY_CANDIDATE_RECHECK", 233)
SUPPLEMENTAL_CANDIDATE = "638dc1bf94896d23b0638684ab7586c9f4f1a0a0"


def seventeen_specs():
    return {**fifteen_specs(), PCH_NAME: PCH_SPEC, SUPPLEMENTAL_NAME: SUPPLEMENTAL_SPEC}

CATALOG_NAME = "cms-hospital-catalog"
CATALOG_SPEC = ("82edece9f03c1d5164ca1a9788799059cd4c7a16c94b196ec5303f8e521812f3", 1518, "build_cms_hospital_catalog_candidate", "CMS_HOSPITAL_CATALOG_SAFE_CANDIDATE_RECHECK", 56)
CATALOG_CANDIDATE = "5d8c2dc538793dd8398373ad11f0b9c7f153ee86"


def eighteen_specs():
    return {**seventeen_specs(), CATALOG_NAME: CATALOG_SPEC}


ASC_FACTUAL_NAME = "cms-held-factual-asc"
ASC_FACTUAL_SPEC = ("7b38e0a261edb626708270843e3caf36e1ff0cacf7215d08f1d62ce7c75c0dba", 5786, "build_cms_held_factual_candidate", "CMS_HELD_FACTUAL_CANDIDATE", 54)
ASC_FACTUAL_CANDIDATE = "3b8f81d64fcdaf961508c0dd723a8dde7cc94d58"
ASC_FACTUAL_PUBLIC_LITERAL = "78e815f88e123e7fc9a6cc980ae392f5c1b21cbd6502ed40b31dd1d6ecb23cd0"


def nineteen_specs():
    return {**eighteen_specs(), ASC_FACTUAL_NAME: ASC_FACTUAL_SPEC}


REMAINING_STRUCTURED_NAME = "cms-hospital-remaining-structured"
REMAINING_VHA_NAME = "cms-hospital-remaining-vha"
UPDATE_CELL_NAME = "cms-update-cells"
REMAINING_STRUCTURED_SPEC = ("29cc4cce39e7a4f1a10c07d00b58473cf9e208f2ba6b787f927134b3fff93c0c", 119029, "build_cms_hospital_remaining_candidate", "CMS_HOSPITAL_REMAINING_FACTUAL_RECHECK", 128)
REMAINING_VHA_SPEC = ("000c5443bbf2af551f2eb8b44b09d804b65a89bb46e20827f5287643ef1c85f3", 2904, "build_cms_hospital_remaining_candidate", "CMS_HOSPITAL_REMAINING_FACTUAL_RECHECK", 147)
UPDATE_CELL_SPEC = ("fffb459ebdd90f0846f2f787e47cf1701dc797b3a8399461cc92fdf2d573ee0d", 1305, "build_cms_update_cell_candidate", "CMS_UPDATE_CELL_CANDIDATE", 1)
FINAL_CANDIDATES = {
    REMAINING_STRUCTURED_NAME: "7f3b5594fda5b3580c1393810c31b9b7d0276a2b",
    REMAINING_VHA_NAME: "cf2eca60470f383c0efac8b239cc442a3ec08bcd",
    UPDATE_CELL_NAME: "004376267060d3b7347846f0e371dd7e2dad1e12",
}
UPDATE_CELL_PUBLIC_LITERAL = "270d38d978fda19056cd8f121be88fca35f9aa33ff4b23ed3bcdcbb390a9d8e1"


def twentytwo_specs():
    return {**nineteen_specs(), REMAINING_STRUCTURED_NAME: REMAINING_STRUCTURED_SPEC,
            REMAINING_VHA_NAME: REMAINING_VHA_SPEC, UPDATE_CELL_NAME: UPDATE_CELL_SPEC}


CLIA_NAME = "cms-qcor-clia"
CLIA_SPEC = ("805a4ef4baaadb6c48335a22717ba8a5813ed4d6d30e41f9ae59a4d8ab8b3cfb", 187643, "build_qcor_clia_candidate", "QCOR_CLIA_CANDIDATE_RECHECK", 56)
CLIA_CANDIDATE = "d767fe97325c81b903410b91c894fde36d9b1041"
CLIA_SOURCE = "38231292777ec333da8db8055a6b92dc7881cc4083d661564dc5b2f8ebd26d0f"


def twentythree_specs():
    return {**twentytwo_specs(), CLIA_NAME: CLIA_SPEC}


# Private delivery candidate only. Public Pages selectors and live manifest
# admission deliberately remain on the independently verified 23-pack set.
HOSPICE_NAME = "cms-qcor-hospice"
HOSPICE_SPEC = ("2c68f65cd425f22763d4ac5c652e702a12869124d00ca57058ac480e1dd895d3", 78509,
                "extend_hospice_private_delivery", "QCOR_HOSPICE_PRIVATE_DELIVERY_RECHECK", 54)

def twentyfour_private_specs():
    return {**twentythree_specs(), HOSPICE_NAME: HOSPICE_SPEC}

HHA_FACTUAL_NAME = "cms-qcor-hha-factual"
HHA_FACTUAL_SPEC = ("5f9b09fa60bec68d849215a0a2fd01cb89893220a4664b1e483079fa03cb2243", 134770,
                    "extend_hha_private_delivery", "QCOR_HHA_PRIVATE_DELIVERY_RECHECK", 55)

def twentyfive_private_specs():
    return {**twentyfour_private_specs(), HHA_FACTUAL_NAME: HHA_FACTUAL_SPEC}


# These exact factual candidates are private-only. Do not add to Pages admission.
ICF_2567_NAME = "cms-qcor-icf-factual"
ICF_2567_SPEC = ("edd2c7ba60a4d62c9f0ad00cdf09810bdbfd15c7a9be42753813d4cd0afd2303", 385707,
                 "extend_icf_asc_private_delivery", "QCOR_ICF_PRIVATE_DELIVERY_RECHECK", 59)
ASC_2567_NAME = "cms-qcor-asc-2567-factual"
ASC_2567_SPEC = ("fa74ff02dfba863306267b3abc1f52354c0d821f6a16ccf3710f232afae6bc54", 61524,
                 "extend_icf_asc_private_delivery", "QCOR_ASC_PRIVATE_DELIVERY_RECHECK", 52)

def twentyseven_private_specs():
    return {**twentyfive_private_specs(), ICF_2567_NAME: ICF_2567_SPEC, ASC_2567_NAME: ASC_2567_SPEC}

# These two native factual families have no public admission.
TRANSPLANT_2567_NAME = "cms-qcor-transplant-factual"
TRANSPLANT_2567_SPEC = ("1c63b130a12c850c30049e0f7980528ccb129741df1e9eb37c4c5ff8617e13da", 6634,
                        "extend_transplant_rhc_private_delivery", "QCOR_TRANSPLANT_PRIVATE_DELIVERY_RECHECK", 48)
RHC_2567_NAME = "cms-qcor-rhc-factual"
RHC_2567_SPEC = ("7fb96fea370508652b49db8296b418b0d99f10b5a40592fcfbf0981940af8638", 16481,
                 "extend_transplant_rhc_private_delivery", "QCOR_RHC_PRIVATE_DELIVERY_RECHECK", 43)

def twentynine_private_specs():
    return {**twentyseven_private_specs(), TRANSPLANT_2567_NAME: TRANSPLANT_2567_SPEC, RHC_2567_NAME: RHC_2567_SPEC}


FOUR_REMAINING_PRIVATE_SPECS = {
    "cms-qcor-fqhc-factual": ("96c191e187219c95f8e90b31e558f9d5690ea5e9cf6e44503436d4ae3b2e974e", 880, "extend_four_remaining_private_delivery", "QCOR_FQHC_PRIVATE_DELIVERY_RECHECK", 34),
    "cms-qcor-xray-factual": ("73fb480b9b57ca2931149d1c18542089e26208fc7c855b2d9e7a4ed7b9402f8b", 753, "extend_four_remaining_private_delivery", "QCOR_XRAY_PRIVATE_DELIVERY_RECHECK", 45),
    "cms-qcor-prtf-factual": ("bbaaaae1737ea266c1b91d5470429f717267133609abd715b97431a9ec199b5b", 3467, "extend_four_remaining_private_delivery", "QCOR_PRTF_PRIVATE_DELIVERY_RECHECK", 35),
    "cms-qcor-corf-factual": ("3742a479dec3b7e7f24995f7101a99ee4342dcb781bcd11693bf0a00e2b514a2", 1104, "extend_four_remaining_private_delivery", "QCOR_CORF_PRIVATE_DELIVERY_RECHECK", 24),
}

def thirtythree_private_specs():
    return {**twentynine_private_specs(), **FOUR_REMAINING_PRIVATE_SPECS}


MAX_MANIFEST = 1024 * 1024
MAX_SHARD = 64 * 1024 * 1024
MAX_ARCHIVE = 512 * 1024 * 1024
MAX_TOTAL = 1024 * 1024 * 1024
HASH = r"[0-9a-f]{64}"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def unique(pairs):
    out = {}
    for k, v in pairs:
        require(k not in out, "duplicate JSON key")
        out[k] = v
    return out


def decode(data):
    return json.loads(data, object_pairs_hook=unique)


def safe_name(name, directory=False):
    names = "|".join(re.escape(p + ".zip") for p in thirtythree_private_specs())
    suffix = r"/files" if directory else r"/(?:files/(?:index\.json|" + names + r")|complete\.json)"
    require(isinstance(name, str) and re.fullmatch(re.escape(PREFIX) + "/" + HASH + suffix, name) is not None, "regulatory delivery storage boundary")
    return name


class RegulatoryAzure(a.Azure):
    def blob(self, name):
        return self.container.get_blob_client(safe_name(name))

    def create(self, name, stream, size, kind):
        safe_name(name)
        return super().create(name, stream, size, kind)

    def delete_probe(self, name, etag):
        raise ValueError("regulatory delivery is create-only")

    def list(self, prefix):
        safe_name(prefix, directory=True)
        for p in self.container.list_blobs(name_starts_with=prefix + "/", include=["metadata"]):
            yield {"name": p.name, "bytes": p.size, "etag": str(p.etag),
                   "folder": str((p.metadata or {}).get("hdi_isfolder", "")).lower() == "true"}


def manifest_members(raw, name):
    pin, _, _, _, count = thirtythree_private_specs()[name]
    require(0 < len(raw) <= MAX_MANIFEST and digest(raw) == pin, "unapproved manifest")
    manifest = decode(raw)
    shards = manifest["shards"]
    require(type(shards) is dict and len(shards) == count, "shard inventory")
    members = {"manifest.json": {"bytes": len(raw), "sha256": pin}}
    for key, p in shards.items():
        require(re.fullmatch(r"[A-Za-z0-9-]{1,64}" if name in (PCH_NAME, SUPPLEMENTAL_NAME, ASC_FACTUAL_NAME, REMAINING_STRUCTURED_NAME, REMAINING_VHA_NAME, UPDATE_CELL_NAME) else r"[A-Za-z0-9-]{1,40}", key) is not None, "unsafe shard key")
        require(type(p["bytes"]) is int and 0 < p["bytes"] <= MAX_SHARD and re.fullmatch(HASH, p["sha256"]), "shard pin")
        members["shards/" + key + ".json"] = {"bytes": p["bytes"], "sha256": p["sha256"]}
    require(sum(p["bytes"] for p in members.values()) <= MAX_ARCHIVE, "pack size bound")
    return members


def members_on_disk(root, name):
    mp, sd = root / "manifest.json", root / "shards"
    require(root.is_dir() and not root.is_symlink() and {p.name for p in root.iterdir()} == {"manifest.json", "shards"}, "pack root")
    require(mp.is_file() and not mp.is_symlink() and 0 < mp.stat().st_size <= MAX_MANIFEST and sd.is_dir() and not sd.is_symlink(), "pack paths")
    members = manifest_members(mp.read_bytes(), name)
    require({str(p.relative_to(root)) for p in sd.iterdir()} == set(members) - {"manifest.json"}, "pack membership")
    for path, pin in members.items():
        p = root / path
        require(p.is_file() and not p.is_symlink() and p.stat().st_size == pin["bytes"] and sha(p) == pin["sha256"], "pack bytes")
    return members


def qualification(root, name):
    pin, rows, module, label, count = thirtythree_private_specs()[name]
    members_on_disk(root, name)
    if name in FOUR_REMAINING_PRIVATE_SPECS:
        from scripts.extend_four_remaining_private_delivery import qualify_pack
        return qualify_pack(root, name)
    if name in (TRANSPLANT_2567_NAME, RHC_2567_NAME):
        from scripts.extend_transplant_rhc_private_delivery import qualify_pack
        return qualify_pack(root, name)
    if name in (ICF_2567_NAME, ASC_2567_NAME):
        from scripts.extend_icf_asc_private_delivery import qualify_pack
        return qualify_pack(root, name)
    if name == HHA_FACTUAL_NAME:
        from scripts.extend_hha_private_delivery import qualify_pack
        return qualify_pack(root)
    if name == HOSPICE_NAME:
        from scripts.extend_hospice_private_delivery import qualify_pack
        return qualify_pack(root)
    if name == ASC_FACTUAL_NAME:
        from scripts.build_cms_held_factual_candidate import proof, verify_pack
        q = verify_pack("asc", root, proof("asc"))
    elif name in (REMAINING_STRUCTURED_NAME, REMAINING_VHA_NAME):
        from scripts.build_cms_hospital_remaining_candidate import proof, verify_pack, offline_keys
        family = "structured" if name == REMAINING_STRUCTURED_NAME else "vha"
        q = verify_pack(root, proof(family), offline_keys() if family == "structured" else set(), family)
    elif name == UPDATE_CELL_NAME:
        from scripts.build_cms_update_cell_candidate import proof, verify_pack
        p, g = proof()
        q = verify_pack(root, p, g)
    else:
        family_args = ["--family", "catalog"] if name == CATALOG_NAME else ["--family", "pch" if name == PCH_NAME else "supplemental"] if name in (PCH_NAME, SUPPLEMENTAL_NAME) else []
        result = subprocess.run([sys.executable, "-m", "scripts." + module, *family_args, "--verify" if name in (EMTALA_NAME, HPT_NAME, CMP_NAME, PUBLIC_NOTICE_NAME, OPO_NAME, CAH_NAME, GENERAL_NAME, HCAHPS_NAME, CLINICAL_NAME, OAS_NAME, PAYMENT_NAME, PCH_NAME, SUPPLEMENTAL_NAME, CATALOG_NAME, CLIA_NAME) else "--verify-candidate", str(root)],
                                cwd=ROOT, check=True, capture_output=True, text=True, timeout=300)
        lines = [x[len(label)+1:] for x in result.stdout.splitlines() if x.startswith(label + " ")]
        require(len(lines) == 1, "missing independent source qualification")
        q = decode(lines[0])
    require(q["status"] == "PASS" and q["manifest_sha256"] == pin and q["shards"] == count, "independent qualification pin")
    if name == "cms-nursing-regulatory":
        detail = {"provider_records": q["provider_records"], "source_rows": q["source_rows"]}
        n = q["total_source_rows"]
        require(sum(detail["source_rows"].values()) == n, "nursing summary reconciliation")
    elif name == "cms-qcor-hospital":
        detail = q["source_summary"]
        n = detail["rows"]
    elif name == "cms-qcor-extension":
        detail = q["sources"]
        n = q["source_rows"]
        require(sum(v["rows"] for v in detail.values()) == n, "extension summary reconciliation")
    elif name == "cms-certification":
        detail = {k: q[k] for k in ("registry_counts", "directory_candidate_pairs", "iqies_termination_date_states", "suppressed_field_values")}
        n = q["source_rows"]
        require(sum(detail["registry_counts"].values()) == n, "registry summary reconciliation")
    elif name == EMTALA_NAME:
        n = q["source_rows"]
        require(q["source_sha256"] == EMTALA_SOURCE and q["missing_survey_type_rows"] == 22 and q["narrative_fields"] == 0 and q["canonical_properties_confirmed"] == 0, "EMTALA source and missingness pin")
        require(q["hospital_overlap_rows"] == {"exact_hospital_event_key_rows": n, "exact_hospital_structured_finding_key_rows": n}, "EMTALA overlap reconciliation")
        require(q["directory_association_rows"] == {"single": 10880, "multiple": 4, "none": 888} and q["source_event_keys"] == 4822 and q["source_ccn_state_keys"] == 2665, "EMTALA association reconciliation")
        detail = {k: q[k] for k in ("source_sha256", "source_rows", "source_event_keys", "source_ccn_state_keys", "row_kinds", "directory_association_rows", "hospital_overlap_rows", "missing_survey_type_rows", "suppressed_unreviewed_description_rows", "narrative_fields", "canonical_properties_confirmed")}
        detail["qualified_candidate_commit"] = EMTALA_CANDIDATE
    elif name == HPT_NAME:
        n = q["source_rows"]
        detail = dict(q["summary"])
        require(q["source_sha256"] == HPT_SOURCE and detail["source_observations"] == detail["stored_rows"] == n, "HPT population/source pin")
        require(detail["distinct_nonblank_case_ids"] == 8038 and detail["case_ids_with_multiple_reported_location_tuples"] == 0 and detail["exact_duplicate_row_excess"] == 0 and detail["canonical_properties_confirmed"] == 0, "HPT case grain")
        require(detail["action_categories"] == {"Administrative Closure":84,"CAP Request":2107,"CMP Notice":29,"Closure Notice":3869,"Met Requirements":3620,"Warning Notice":3646}, "HPT action reconciliation")
        require(detail["action_date_states"] == {"ambiguous":4733,"both_same":425,"mdy_only":8197}, "HPT date reconciliation")
        require(detail["directory_association_rows"] == {"multiple_exact_candidates":3,"no_exact_candidate":10837,"single_exact_candidate":2515} and detail["candidate_relationships"] == 2521, "HPT candidate associations")
        require(detail["hospital_name_layout_control_rows"] == 3 and not detail["public_field_domain_exceptions"] and not detail["hospital_name_exception_reasons"], "HPT field qualification")
        detail["source_sha256"] = HPT_SOURCE
        detail["qualified_candidate_commit"] = HPT_CANDIDATE
    elif name == CMP_NAME:
        n = q["source_rows"]
        detail = dict(q["summary"])
        require(q["source_sha256"] == CMP_SOURCE and detail["notice_index_rows"] == n == 28
                and detail["action_date_mentions"] == 29 and detail["reference_states"] ==
                {"pdf_path_qualified":27,"unresolved_non_pdf_suffix":2}, "CMP notice/reference grain")
        require(detail["exact_hpt_action_candidate_mentions"] == {"multiple":0,"none":12,"single":17}
                and detail["exact_hpt_action_candidate_pairs"] == 17 and detail["distinct_matched_hpt_action_ordinals"] == 17
                and detail["indirect_directory_candidate_states"] == {"no_unique_action":12,
                "single_action_no_unique_directory_candidate":16,"single_action_single_directory_candidate":1}
                and detail["unmatched_mentions_with_ambiguous_date_name_only"] == 7
                and detail["confirmed_property_links"] == detail["pdfs_retrieved"] == detail["monetary_amounts_retained"] == 0,
                "CMP candidate and missingness reconciliation")
        detail["source_sha256"] = CMP_SOURCE
        detail["qualified_candidate_commit"] = CMP_CANDIDATE
    elif name == PUBLIC_NOTICE_NAME:
        n = q["source_rows"]
        detail = dict(q["summary"])
        require(q["source_sha256"] == PUBLIC_NOTICE_SOURCE and detail["source_observations"] == n == 382, "public notice source population")
        require(detail["association_states"] == {"clia_registry_candidate":145,"conflicting_notice_context":11,
                "missing_reported_state":1,"no_registry_candidate":7,"registry_and_directory_candidate":119,
                "registry_candidate_without_directory":70,"registry_state_mismatch":4,"registry_type_mismatch":4,
                "unresolved_action":1,"unresolved_identifier":2,"unsupported_provider_type":18}
                and detail["distinct_directory_candidates"] == 109 and detail["distinct_registry_candidate_ordinals"] == 313
                and detail["withheld_identifier_rows"] == 48 and detail["unresolved_action_rows"] == 1
                and detail["confirmed_property_links"] == detail["document_downloads"] == detail["provider_names_retained"] == 0
                and q["publisher_downloads"] == q["azure_writes"] == 0 and q["public_app_deployed"] is False,
                "public notice association and exclusion reconciliation")
        detail["source_sha256"] = PUBLIC_NOTICE_SOURCE
        detail["qualified_candidate_commit"] = PUBLIC_NOTICE_CANDIDATE
    elif name == OPO_NAME:
        n = q["source_rows"]
        detail = dict(q["summary"])
        require(q["source_sha256"] == OPO_SOURCE and detail["source_observations"] == n == 917,
                "OPO source population")
        require(detail["distinct_provider_keys"] == detail["distinct_registry_candidate_ordinals"] == 58
                and detail["distinct_survey_event_keys"] == 263
                and detail["events_with_nonmemo_tag"] == 154 and detail["events_without_nonmemo_tag"] == 109
                and detail["row_kinds"] == {"memo":342,"nonmemo_tag":575}
                and sum(detail["reported_state_counts"].values()) == n
                and detail["confirmed_property_links"] == detail["names_addresses_narratives_retained"] == 0
                and q["publisher_downloads"] == q["azure_writes"] == 0 and q["public_app_deployed"] is False,
                "OPO historical association and exclusion reconciliation")
        detail["source_sha256"] = OPO_SOURCE
        detail["qualified_candidate_commit"] = OPO_CANDIDATE
    elif name == CAH_NAME:
        n = q["source_rows"]
        detail = dict(q["summary"])
        h = detail["historical_reduced_comparison"]
        require(q["source_sha256"] == CAH_SOURCE and detail["stored_rows"] == n == 56226
                and detail["distinct_provider_keys"] == detail["distinct_reported_ccn_state_contexts"] == 1407
                and detail["source_scoped_event_keys"] == 10718
                and detail["row_kinds"] == {"memo":10667,"nonmemo_tag":45559}
                and detail["recognized_survey_types"] == {"complaint":7733,"standard":46144}
                and detail["survey_type_status"] == {"recognized_literal":53877,"unqualified_literal":2349}
                and sum(detail["reported_state_counts"].values()) == n,
                "CAH structured source population")
        require(h["exact_reduced_tuple_multiset_overlap"] == h["same_ordinal_reduced_tuple_matches"] == h["prior_observations"] == h["new_observations"] == n
                and h["prior_only_tuple_occurrences"] == h["new_only_tuple_occurrences"] == 0
                and h["same_raw_workbook"] is False and h["same_reduced_ordinal_population"] is True
                and detail["association_states"] == {"no_ccn_candidate":2205,"one_exact_ccn_state_candidate":54021}
                and detail["distinct_exact_directory_candidates"] == 1326
                and detail["confirmed_provider_links"] == detail["confirmed_property_links"] == detail["names_addresses_narratives_retained"] == 0
                and detail["correction_fields_present"] is False
                and q["publisher_downloads"] == q["azure_writes"] == 0 and q["public_app_deployed"] is False,
                "CAH historical overlap, association and exclusion reconciliation")
        detail["source_sha256"] = CAH_SOURCE
        detail["qualified_candidate_commit"] = CAH_CANDIDATE
    elif name == GENERAL_NAME:
        n = q["source_rows"]
        detail = dict(q["summary"])
        require(q["source_sha256"] == GENERAL_SOURCE and n == 5435
                and detail["source_rows"] == detail["exact_directory_source_keys"] == n
                and detail["unmatched_source_keys"] == 0 and detail["public_fields"] == 37
                and detail["withheld_fields"] == ["Telephone Number"]
                and detail["source_literal_parity"] is True
                and detail["projected_rows_sha256"] == GENERAL_LITERAL_SHA
                and detail["official_rating_literal_counts"] == {"1":198,"2":659,"3":981,"4":944,"5":384,"Not Available":2269}
                and q["publisher_downloads"] == q["azure_writes"] == 0
                and detail["public_promotion"] is False and q["public_app_deployed"] is False,
                "hospital general source and literal parity")
        detail["source_sha256"] = GENERAL_SOURCE
        detail["qualified_candidate_commit"] = GENERAL_CANDIDATE
        detail["grain"] = "hospital provider source row; not an inspection"
    elif name == HCAHPS_NAME:
        n = q["source_rows"]
        detail = dict(q["summary"])
        from scripts.build_cms_hospital_reference_hcahps_candidate import proof, public_fields
        expected = proof()
        require(n == 517207 and set(detail) == set(expected)
                and q["publisher_downloads"] == q["azure_writes"] == 0
                and q["public_app_deployed"] is False,"HCAHPS exact source scope")
        for key, p in expected.items():
            v = detail[key]
            require(v["rows"] == p["rows"] and v["literal_sha256"] == p["literal"]
                    and v["public_fields"] == len(public_fields(key))
                    and v["distinct_exact_directory_candidates"] == p["providers"]
                    and v["association_states"] == ({"one_exact_ccn_state_candidate":p["rows"]} if key=="hospital" else {"not_provider_grain":p["rows"]})
                    and "Telephone Number" not in v["field_value_states"], "HCAHPS literal and association parity")
        detail["qualified_candidate_commit"] = HCAHPS_CANDIDATE
        detail["grain"] = "five separate patient-experience and reference source populations; not individual patient reviews"
    elif name == CLINICAL_NAME:
        n = q["source_rows"]
        detail = dict(q["summary"])
        from scripts.build_cms_hospital_clinical_candidate import proof, public_fields
        expected = proof()
        require(n == 511180 and set(detail) == set(expected)
                and q["publisher_downloads"] == q["azure_writes"] == 0
                and q["public_app_deployed"] is False,"clinical exact source scope")
        for key, p in expected.items():
            v = detail[key]
            require(v["rows"] == p["rows"] and v["literal_sha256"] == p["literal"]
                    and v["public_fields"] == len(public_fields(key))
                    and v["distinct_exact_directory_candidates"] == p["providers"]
                    and v["association_states"] == ({"one_exact_ccn_state_candidate":p["rows"]} if key.endswith("-hospital") else {"not_provider_grain":p["rows"]})
                    and "Telephone Number" not in v["field_value_states"],"clinical literal and association parity")
        detail["qualified_candidate_commit"] = CLINICAL_CANDIDATE
        detail["grain"] = "fifteen separate clinical measure and benchmark source populations; not unique events or current compliance"
    elif name == OAS_NAME:
        n = q["source_rows"]
        detail = dict(q["summary"])
        from scripts.build_cms_hospital_oas_candidate import proof, public_fields
        expected = proof()
        require(n == 263870 and set(detail) == set(expected)
                and q["publisher_downloads"] == q["azure_writes"] == 0
                and q["public_app_deployed"] is False, "OAS CAHPS exact source scope")
        for key, p in expected.items():
            v = detail[key]
            require(v["rows"] == p["rows"] and v["literal_sha256"] == p["literal"]
                    and v["public_fields"] == len(public_fields(key))
                    and v["distinct_exact_directory_candidates"] == p["providers"]
                    and v["distinct_reported_provider_keys"] == p["reported_provider_keys"]
                    and v["association_states"] == p["association_states"]
                    and "Telephone Number" not in v["field_value_states"], "OAS literal and distinct source-grain parity")
        detail["qualified_candidate_commit"] = OAS_CANDIDATE
        detail["grain"] = "six separate hospital outpatient and ASC survey/benchmark populations; not individual reviews or confirmed properties"
    elif name == PAYMENT_NAME:
        n = q["source_rows"]
        detail = dict(q["summary"])
        from scripts.build_cms_hospital_payment_candidate import proof, public_fields
        expected = proof()
        require(n == 41408 and set(detail) == set(expected)
                and q["publisher_downloads"] == q["azure_writes"] == 0
                and q["public_app_deployed"] is False, "payment exact source scope")
        for key, p in expected.items():
            v = detail[key]
            require(v["rows"] == p["rows"] and v["literal_sha256"] == p["literal"]
                    and v["public_fields"] == len(public_fields(key))
                    and v["distinct_exact_directory_candidates"] == p["providers"]
                    and v["distinct_reported_provider_keys"] == p["reported_provider_keys"]
                    and v["association_states"] == p["association_states"]
                    and "Telephone Number" not in v["field_value_states"], "payment literal and distinct source-grain parity")
        detail["qualified_candidate_commit"] = PAYMENT_CANDIDATE
        detail["grain"] = "fifteen separate payment and performance source populations; source observations, not unique hospitals or patients; unmatched and CCN-only rows remain distinct"
    elif name in (PCH_NAME, SUPPLEMENTAL_NAME):
        n = q["source_rows"]
        detail = dict(q["summary"])
        from scripts.build_cms_hospital_additional_quality_candidate import proof, public_fields
        expected = proof("pch" if name == PCH_NAME else "supplemental")
        require(n == rows and set(detail) == set(expected)
                and q["publisher_downloads"] == q["azure_writes"] == 0
                and q["public_app_deployed"] is False, "additional quality exact source scope")
        for key, p in expected.items():
            v = detail[key]
            require(v["rows"] == p["rows"] and v["literal_sha256"] == p["literal"]
                    and v["public_fields"] == len(public_fields(key))
                    and v["distinct_exact_directory_candidates"] == p["providers"]
                    and v["distinct_reported_provider_keys"] == p["reported_provider_keys"]
                    and v["association_states"] == p["association_states"]
                    and "Telephone Number" not in v["field_value_states"], "additional quality literal and association parity")
        detail["qualified_candidate_commit"] = PCH_CANDIDATE if name == PCH_NAME else SUPPLEMENTAL_CANDIDATE
        detail["grain"] = "Separate source-native provider and benchmark populations; not unique patients, clinical risk or current compliance"
    elif name == CATALOG_NAME:
        n = q["source_rows"]
        detail = dict(q["summary"])
        from scripts.build_cms_hospital_catalog_candidate import proof, public_fields
        expected = proof("catalog")
        require(n == rows and set(detail) == set(expected)
                and q["publisher_downloads"] == q["azure_writes"] == 0
                and q["public_app_deployed"] is False, "catalog exact source scope")
        for key, p in expected.items():
            v = detail[key]
            require(v["rows"] == p["rows"] and v["literal_sha256"] == p["literal"]
                    and v["public_fields"] == len(public_fields(key))
                    and v["distinct_exact_directory_candidates"] == p["providers"]
                    and v["distinct_reported_provider_keys"] == p["reported_provider_keys"]
                    and v["association_states"] == p["association_states"]
                    and not ({"NPI", "Telephone Number"} & set(v["field_value_states"])), "catalog literal and association parity")
        detail["qualified_candidate_commit"] = CATALOG_CANDIDATE
        detail["grain"] = "Separate ASC state/national and IPF facility/state source populations; no inferred ASC-hospital identity or current compliance"
    elif name == ASC_FACTUAL_NAME:
        n = q["source_rows"]
        detail = dict(q["summary"])
        require(n == 5786 and q["source_fields"] == 47 and q["public_fields"] == 46
                and q["source_sha256"] == "1b3dd72de9e291b7b73845119499b62a8dfb09d8bc4243a6d6c78568a7635b14"
                and q["private_literal_sha256"] == "c7fb65d657fbac13af981a977e302b169465d9778c974540647b0bc8bdfcf292"
                and q["public_projection_sha256"] == ASC_FACTUAL_PUBLIC_LITERAL
                and q["withheld_fields"] == ["NPI"] and "NPI" not in detail["field_value_states"]
                and detail["association_states"] == {"asc_directory_not_qualified":5784,"unqualified_reported_key":2}
                and detail["distinct_reported_provider_keys"] == 5686
                and q["publisher_downloads"] == q["azure_writes"] == 0
                and q["public_promotion"] is False, "ASC factual source projection parity")
        detail["source_sha256"] = q["source_sha256"]
        detail["private_literal_sha256"] = q["private_literal_sha256"]
        detail["withheld_fields"] = ["NPI"]
        detail["qualified_candidate_commit"] = ASC_FACTUAL_CANDIDATE
        detail["grain"] = "ASC facility/year source-native quality; no hospital, property or organizational join"
    elif name in (REMAINING_STRUCTURED_NAME, REMAINING_VHA_NAME):
        from scripts.build_cms_hospital_remaining_candidate import proof, public_fields
        family = "structured" if name == REMAINING_STRUCTURED_NAME else "vha"
        expected = proof(family)
        n = q["source_rows"]
        detail = dict(q["summary"])
        require(n == rows and set(detail) == set(expected) and q["publisher_downloads"] == q["azure_writes"] == 0
                and q["public_app_deployed"] is False, "remaining exact source scope")
        for key, p in expected.items():
            v = detail[key]
            require(v["rows"] == p["rows"] and v["literal_sha256"] == p["literal"]
                    and v["public_fields"] == len(public_fields(key))
                    and v["distinct_exact_directory_candidates"] == p["providers"]
                    and v["distinct_reported_provider_keys"] == p["reported_provider_keys"]
                    and v["association_states"] == p["association_states"]
                    and not ({"NPI","Telephone Number"} & set(v["field_value_states"])),
                    "remaining literal and source association parity")
        detail["qualified_candidate_commit"] = FINAL_CANDIDATES[name]
        detail["grain"] = ("Separate exact source populations. VHA identities unlinked; CJR reported CCN-only; "
                           "reported geocodes do not confirm properties; no inferred current compliance.")
    elif name == UPDATE_CELL_NAME:
        n = q["source_rows"]
        detail = dict(q["summary"])
        require(n == 1305 and q["source_sha256"] == "7c5d19a3fe5c3b4c77aa790e70e555b369e40b88b31214243050c71869b493d0"
                and q["private_literal_sha256"] == "358bbb291b18349e749832f45e6877ff8131913a3fc5cc83ca0df0f6a84441bb"
                and q["public_projection_sha256"] == UPDATE_CELL_PUBLIC_LITERAL
                and detail["field_guard_counts"] == {"location":{"pass":1287,"fail":18},"filename":{"pass":1233,"fail":72},"date":{"pass":1305,"fail":0}}
                and detail["whole_guard_counts"] == {"pass":1215,"fail":90}
                and detail["withheld_narrative_rows"] == 1305 and detail["confirmed_facility_links"] == 0
                and detail["published_blank_counts"] == {"location":1,"filename":0,"date":0}
                and q["publisher_downloads"] == q["azure_writes"] == 0 and q["hold_lifted"] is False
                and q["candidate_guard_changed"] is False and q["public_promotion"] is False, "update field-level guard parity")
        detail["source_sha256"] = q["source_sha256"]
        detail["private_literal_sha256"] = q["private_literal_sha256"]
        detail["qualified_candidate_commit"] = FINAL_CANDIDATES[name]
        detail["grain"] = "Publisher update metadata; null guard-withheld, empty publisher blank; narrative entirely withheld."
    elif name == CLIA_NAME:
        n = q["source_rows"]
        detail = dict(q["summary"])
        require(n == rows and q["source_sha256"] == CLIA_SOURCE and q["shard_bytes"] == 38458958
                and detail["source_observations"] == rows
                and detail["source_scoped_event_keys"] == 82873
                and detail["distinct_clia_identifiers"] == 28843
                and detail["distinct_registry_candidate_ordinals"] == 28815
                and detail["association_states"] == {"clia_registry_candidate":187568,"no_clia_registry_candidate":46,"registry_state_mismatch":29}
                and detail["row_kinds"] == {"memo":62679,"nonmemo_tag":124964}
                and detail["confirmed_facility_associations"] == detail["confirmed_property_links"] == detail["names_addresses_narratives_retained"] == 0
                and q["publisher_downloads"] == q["azure_writes"] == 0
                and q["public_app_deployed"] is False, "CLIA exact qualification and association parity")
        detail["source_sha256"] = CLIA_SOURCE
        detail["qualified_candidate_commit"] = CLIA_CANDIDATE
        detail["grain"] = "Historical CLIA source observations; exact same-state registry candidates, not confirmed facilities/properties, CCNs or unique inspections. Memo is not a citation."
    else:
        raise ValueError("unqualified pack")
    require(n == rows, "source population")
    return {"manifest_sha256": pin, "source_observations": n, "shards": count, "summary": detail}


def pack(root, name, output):
    members = members_on_disk(root, name)
    require(not output.exists(), "new archive required")
    # Fixed member order, timestamps and permissions; exact compressed bytes are pinned.
    with zipfile.ZipFile(output, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for path, pin in sorted(members.items()):
            data = (root / path).read_bytes()
            require(len(data) == pin["bytes"] and digest(data) == pin["sha256"], "pack changed")
            info = zipfile.ZipInfo(path, (1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100600 << 16
            z.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)
    require(0 < output.stat().st_size <= MAX_ARCHIVE, "archive size bound")
    return a.rec(output.name, output)


def unpack(archive, name, output):
    require(not output.exists() and 0 < archive.stat().st_size <= MAX_ARCHIVE, "restore path or size")
    with zipfile.ZipFile(archive) as z:
        entries = z.infolist()
        names = [i.filename for i in entries]
        require(len(names) == len(set(names)) == thirtythree_private_specs()[name][4] + 1 and "manifest.json" in names, "archive member inventory")
        mi = z.getinfo("manifest.json")
        require(0 < mi.file_size <= MAX_MANIFEST, "archive manifest bound")
        members = manifest_members(z.read(mi), name)
        require(set(names) == set(members), "archive member scope")
        for i in entries:
            require(not i.is_dir() and i.file_size == members[i.filename]["bytes"] and i.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED) and not (i.flag_bits & 1), "archive member metadata")
        output.mkdir(mode=0o700)
        (output / "shards").mkdir(mode=0o700)
        for path, pin in sorted(members.items()):
            data = z.read(path)
            require(len(data) == pin["bytes"] and digest(data) == pin["sha256"], "archive member hash")
            with (output / path).open("xb") as f:
                f.write(data)
    members_on_disk(output, name)


def validate_index(index):
    require(set(index) == {"format_version", "domain", "scope", "packs", "source_observations", "shards"} and index["format_version"] == 1 and index["domain"] == DOMAIN and index["scope"] == "overlapping source observations; not unique inspections, facilities or current compliance", "release index schema")
    names = set(index["packs"])
    require(names in (set(PACKS), set(five_specs()), set(all_specs()), set(seven_specs()), set(eight_specs()), set(nine_specs()), set(ten_specs()), set(eleven_specs()), set(twelve_specs()), set(thirteen_specs()), set(fourteen_specs()), set(fifteen_specs()), set(seventeen_specs()), set(eighteen_specs()), set(nineteen_specs()), set(twentytwo_specs()), set(twentythree_specs()), set(twentyfour_private_specs()), set(twentyfive_private_specs()), set(twentyseven_private_specs()), set(twentynine_private_specs()), set(thirtythree_private_specs())), "release pack set")
    specs = {k: thirtythree_private_specs()[k] for k in names}
    for name, item in index["packs"].items():
        pin, rows, _, _, count = specs[name]
        require(set(item) == {"archive", "qualification"} and set(item["qualification"]) == {"manifest_sha256", "source_observations", "shards", "summary"}, "pack index schema")
        q, f = item["qualification"], item["archive"]
        require(q["manifest_sha256"] == pin and q["source_observations"] == rows and q["shards"] == count and type(q["summary"]) is dict, "qualification index pin")
        if name in (HOSPICE_NAME, HHA_FACTUAL_NAME, ICF_2567_NAME, ASC_2567_NAME, TRANSPLANT_2567_NAME, RHC_2567_NAME, *FOUR_REMAINING_PRIVATE_SPECS):
            require(q["summary"].get("publication_status") == "CANDIDATE_NOT_APPROVED", "factual private-only scope")
        require(set(f) == {"path", "bytes", "sha256"} and f["path"] == name + ".zip" and type(f["bytes"]) is int and 0 < f["bytes"] <= MAX_ARCHIVE and re.fullmatch(HASH, f["sha256"]), "archive file pin")
    require(index["source_observations"] == sum(p[1] for p in specs.values()) and index["shards"] == sum(p[4] for p in specs.values()), "index totals")
    require(sum(v["archive"]["bytes"] for v in index["packs"].values()) <= MAX_TOTAL, "release byte bound")


def build(root, stage, emtala_pack=None, hpt_pack=None, cmp_pack=None, public_notice_pack=None, opo_pack=None, cah_pack=None):
    require(hpt_pack is None or emtala_pack is not None, "HPT requires complete prior edition")
    require(cmp_pack is None or (hpt_pack is not None and emtala_pack is not None), "CMP requires complete prior edition")
    require(public_notice_pack is None or (cmp_pack is not None and hpt_pack is not None and emtala_pack is not None), "public notices require complete prior edition")
    require(opo_pack is None or public_notice_pack is not None, "OPO requires complete prior edition")
    require(cah_pack is None or opo_pack is not None, "CAH requires complete prior edition")
    stage.mkdir(mode=0o700)
    specs = PACKS if emtala_pack is None else five_specs() if hpt_pack is None else all_specs() if cmp_pack is None else seven_specs() if public_notice_pack is None else eight_specs() if opo_pack is None else nine_specs() if cah_pack is None else ten_specs()
    items = {}
    for name in sorted(specs):
        p = emtala_pack if name == EMTALA_NAME else hpt_pack if name == HPT_NAME else cmp_pack if name == CMP_NAME else public_notice_pack if name == PUBLIC_NOTICE_NAME else opo_pack if name == OPO_NAME else cah_pack if name == CAH_NAME else root / "web" / name
        q = qualification(p, name)
        f = pack(p, name, stage / (name + ".zip"))
        items[name] = {"archive": f, "qualification": q}
    index = {"format_version": 1, "domain": DOMAIN, "scope": "overlapping source observations; not unique inspections, facilities or current compliance",
             "packs": items, "source_observations": sum(p[1] for p in specs.values()), "shards": sum(p[4] for p in specs.values())}
    validate_index(index)
    raw = a.encode(index)
    require(len(raw) <= MAX_MANIFEST, "index size bound")
    (stage / "index.json").write_bytes(raw)
    return index, digest(raw)


def records(index, index_pin):
    return [index_pin] + [index["packs"][k]["archive"] for k in sorted(index["packs"])]


def restore_payloads(store, release, output):
    require(re.fullmatch(HASH, release) is not None and not output.exists(), "restore release or path")
    payload = PREFIX + "/" + release + "/files"
    store.private()
    index, checksum, head = read_small(store, payload + "/index.json", release)
    validate_index(index)
    index_pin = {"path": "index.json", "bytes": head["bytes"], "sha256": checksum}
    files = records(index, index_pin)
    etags = {payload + "/index.json": head["etag"]}
    output.parent.mkdir(parents=True, exist_ok=True)
    # Nothing becomes a serving tree until every pack has passed.
    with tempfile.TemporaryDirectory(prefix="regulatory-restore-", dir=output.parent) as td:
        temp = Path(td)
        restored = temp / "release"
        restored.mkdir()
        (restored / "web").mkdir()
        for name, item in sorted(index["packs"].items()):
            pin = item["archive"]
            remote = payload + "/" + pin["path"]
            before = store.head(remote)
            local = temp / pin["path"]
            fetch_verified(store, remote, pin, local)
            require(store.head(remote) == before, "restore ETag drift")
            etags[remote] = before["etag"]
            target = restored / "web" / name
            unpack(local, name, target)
            require(qualification(target, name) == item["qualification"], "restored summary reconciliation")
        (restored / "regulatory-release-index.json").write_bytes(a.encode(index))
        require(sha(restored / "regulatory-release-index.json") == release, "restored index bytes")
        inv = verify_inventory(store, payload, files, etags)
        store.private()
        restored.rename(output)
    return index, files, inv


def validate_receipt(rec, release, files):
    require(set(rec) == {"format_version", "domain", "status", "release", "payload_prefix", "files", "created_from", "inventory", "sha256_readback", "public_promotion"} and rec["format_version"] == 1 and rec["domain"] == DOMAIN and rec["status"] == "COMPLETE" and rec["release"] == release and rec["payload_prefix"] == PREFIX + "/" + release + "/files" and rec["files"] == files and rec["sha256_readback"] is True and rec["public_promotion"] is False, "release receipt contract")
    require(set(rec["created_from"]) == {"run", "commit"} and re.fullmatch(r"bootstrap-[0-9]+-[0-9]+", rec["created_from"]["run"]) and re.fullmatch(r"[a-f0-9]{40}", rec["created_from"]["commit"]), "receipt lineage")
    require(rec["inventory"]["files"] == len(files), "receipt inventory")


def publish(store, stage, index, release, output, run, commit):
    validate_index(index)
    require(re.fullmatch(HASH, release) and sha(stage / "index.json") == release, "release identity")
    prefix = PREFIX + "/" + release
    payload = prefix + "/files"
    files = records(index, a.rec("index.json", stage / "index.json"))
    store.private()
    completed = store.exists(prefix + "/complete.json")
    if not completed:
        for f in files:
            p = stage / f["path"]
            require(p.is_file() and not p.is_symlink() and p.stat().st_size == f["bytes"] and sha(p) == f["sha256"], "staged archive bytes")
            name = payload + "/" + f["path"]
            if not store.exists(name):
                with p.open("rb") as stream:
                    store.create(name, stream, f["bytes"], "application/json" if name.endswith(".json") else "application/zip")
            # Existing partial-release bytes may only be adopted when exact.
            a.verify(store, name, f)
    else:
        prior, _, _ = read_small(store, prefix + "/complete.json")
        validate_receipt(prior, release, files)
    restored, read_files, inv = restore_payloads(store, release, output)
    require(restored == index and read_files == files, "independent restore differs from qualification")
    if not completed:
        rec = {"format_version": 1, "domain": DOMAIN, "status": "COMPLETE", "release": release, "payload_prefix": payload,
               "files": files, "created_from": {"run": run, "commit": commit}, "inventory": inv, "sha256_readback": True, "public_promotion": False}
        a.put_bytes(store, prefix + "/complete.json", a.encode(rec))
    rec, receipt_sha, _ = read_small(store, prefix + "/complete.json")
    validate_receipt(rec, release, files)
    return {"status": "PASS", "release": release, "receipt_sha256": receipt_sha, "source_observations": index["source_observations"],
            "shards": index["shards"], "payload_files": len(files), "payload_bytes": sum(x["bytes"] for x in files),
            "replayed_existing_release": completed, "receipt": rec, "publisher_downloads": 0, "public_promotion": False}


def restore(store, release, output):
    require(re.fullmatch(HASH, release) is not None, "release identity")
    name = PREFIX + "/" + release + "/complete.json"
    rec, receipt_sha, before = read_small(store, name)
    # Check receipt and index before fetching any archives.
    idx, checksum, h = read_small(store, PREFIX + "/" + release + "/files/index.json", release)
    validate_index(idx)
    validate_receipt(rec, release, records(idx, {"path": "index.json", "bytes": h["bytes"], "sha256": checksum}))
    index, files, inv = restore_payloads(store, release, output)
    require(index == idx and store.head(name) == before, "release changed")
    validate_receipt(rec, release, files)
    return {"status": "PASS", "release": release, "receipt_sha256": receipt_sha,
            "source_observations": index["source_observations"], "shards": index["shards"], "inventory": inv, "public_promotion": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("check-local", "publish", "restore"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--release")
    parser.add_argument("--emtala-pack", type=Path, help="exact independently staged EMTALA candidate pack (new immutable edition)")
    parser.add_argument("--hpt-pack", type=Path, help="exact independently staged HPT candidate pack")
    parser.add_argument("--cmp-pack", type=Path, help="exact independently staged CMP notice-index candidate pack")
    parser.add_argument("--public-notice-pack", type=Path, help="exact independently staged public notice candidate pack")
    parser.add_argument("--opo-pack", type=Path, help="exact independently staged OPO candidate pack")
    parser.add_argument("--cah-pack", type=Path, help="exact independently staged CAH structured candidate pack")
    parser.add_argument("--expected-release", help="qualified same-run release pin for publication")
    args = parser.parse_args()
    require(args.expected_release is None or (args.mode == "publish" and re.fullmatch(HASH, args.expected_release)), "expected release option")
    require(args.mode != "publish" or (args.emtala_pack is None and args.hpt_pack is None and args.cmp_pack is None and args.public_notice_pack is None and args.opo_pack is None and args.cah_pack is None) or args.expected_release is not None, "extended edition requires prior candidate release pin")
    os.umask(0o077)
    require(not args.output.exists() and not args.receipt.exists() and not args.output.resolve().is_relative_to(ROOT) and not args.receipt.resolve().is_relative_to(ROOT), "external fresh stage required")
    try:
        if args.mode == "check-local":
            require(args.release is None, "no release argument")
            with tempfile.TemporaryDirectory(prefix="regulatory-local-") as td:
                temp = Path(td)
                index, release = build(ROOT, temp / "stage", args.emtala_pack, args.hpt_pack, args.cmp_pack, args.public_notice_pack, args.opo_pack, args.cah_pack)
                args.output.mkdir()
                (args.output / "web").mkdir()
                for name, item in sorted(index["packs"].items()):
                    p = args.output / "web" / name
                    unpack(temp / "stage" / item["archive"]["path"], name, p)
                    require(qualification(p, name) == item["qualification"], "local restored summary")
                result = {"status": "PASS", "release": release, "source_observations": index["source_observations"], "shards": index["shards"], "public_promotion": False}
        else:
            run, commit = a.run_key(os.environ)
            store = RegulatoryAzure(os.environ)
            try:
                if args.mode == "publish":
                    require(args.release is None, "no release argument")
                    with tempfile.TemporaryDirectory(prefix="regulatory-delivery-") as td:
                        stage = Path(td) / "stage"
                        index, release = build(ROOT, stage, args.emtala_pack, args.hpt_pack, args.cmp_pack, args.public_notice_pack, args.opo_pack, args.cah_pack)
                        require(args.expected_release is None or release == args.expected_release, "qualified release changed before publication")
                        result = publish(store, stage, index, release, args.output, run, commit)
                else:
                    require(args.release is not None and args.emtala_pack is None and args.hpt_pack is None and args.cmp_pack is None and args.public_notice_pack is None and args.opo_pack is None and args.cah_pack is None, "restore release only")
                    result = restore(store, args.release, args.output)
            finally:
                store.close()
        with args.receipt.open("xb") as f:
            f.write(a.encode(result))
        print("FACILITYSIGNAL_REGULATORY_BLOB", json.dumps(result, sort_keys=True), flush=True)
    except Exception:
        # Never emit payload values, environment, SDK exception URLs or credentials.
        parser.exit(1, "Regulatory Blob qualification stopped; no release acceptance. Inspect bounded fixture/step evidence.\n")


if __name__ == "__main__":
    main()
