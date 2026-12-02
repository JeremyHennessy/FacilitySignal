"""Exact-edition sparse worksheet structural qualification, no row values retained.

The publisher declares 184 rows and 15,024 columns; never allocate a dense
worksheet or broaden the original 64-column field-admission gate.
"""
import collections
import hashlib
import io
import json
import re
import urllib.error
import xml.etree.ElementTree as ET
import zipfile
from openpyxl.utils.cell import coordinate_to_tuple
from scripts import probe_wa_nursing_capital_workbook as p
from scripts.diagnose_wa_capital_dimensions import inventory, dimension, SUFFIX

ROWS=184
COLS=15024
N="{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
COORD=re.compile(r"[A-Z]{1,3}[1-9][0-9]{0,6}")
KINDS={"n","s","str","inlineStr","b","e","d"}

def sparse(stream, rows=ROWS, cols=COLS):
    declared=None
    row_no=last_row=last_col=cell_count=0
    rows_with_values=set()
    columns=collections.Counter()
    types=collections.Counter()
    blank=0
    stack=[]
    for event,el in ET.iterparse(stream,events=("start","end")):
        if event=="start":
            stack.append(el)
            if el.tag==N+"row":
                literal=el.get("r","")
                if not literal.isdecimal() or not last_row<int(literal)<=rows:
                    raise p.ContractError("row_coordinate")
                row_no=last_row=int(literal)
                last_col=0
            continue
        if el.tag==N+"dimension":
            if declared is not None:
                raise p.ContractError("duplicate_dimension")
            literal=el.get("ref","")
            if not re.fullmatch(r"[A-Z]{1,3}[1-9][0-9]{0,6}(?::[A-Z]{1,3}[1-9][0-9]{0,6})?",literal):
                raise p.ContractError("dimension_domain")
            declared=dimension(('<dimension ref="'+literal+'"/>').encode("ascii"))
            if (declared["min_row"],declared["min_column"],declared["max_row"],declared["max_column"])!=(1,1,rows,cols):
                raise p.ContractError("exact_dimension_drift")
        elif el.tag==N+"c":
            literal=el.get("r","")
            if not COORD.fullmatch(literal) or row_no==0:
                raise p.ContractError("cell_coordinate")
            rr,cc=coordinate_to_tuple(literal)
            if rr!=row_no or not last_col<cc<=cols:
                raise p.ContractError("cell_order_or_bound")
            last_col=cc
            cell_count+=1
            if cell_count>rows*cols:
                raise p.ContractError("cell_count_bound")
            kind=el.get("t","n")
            if kind not in KINDS:
                raise p.ContractError("cell_kind")
            has_formula=el.find(N+"f") is not None
            value=el.find(N+"v")
            inline=el.find(N+"is")
            populated=has_formula or (value is not None and value.text is not None) or (inline is not None and any(t.text for t in inline.iter(N+"t")))
            if populated:
                rows_with_values.add(rr)
                columns[cc]+=1
                types["formula" if has_formula else kind]+=1
            else:
                blank+=1
            if len(stack)<2 or stack[-2].tag!=N+"row":
                raise p.ContractError("cell_parent")
            stack[-2].remove(el)
            el.clear()
        elif el.tag==N+"row":
            if len(stack)<2 or stack[-2].tag!=N+"sheetData":
                raise p.ContractError("row_parent")
            stack[-2].remove(el)
            el.clear()
            row_no=0
        stack.pop()
    if declared is None or not columns or cell_count!=blank+sum(columns.values()) or sum(types.values())!=sum(columns.values()):
        raise p.ContractError("structural_reconciliation")
    beyond=sum(n for c,n in columns.items() if c>p.MAX_COLS)
    return {"declared_rows":rows,"declared_columns":cols,"serialized_cells":cell_count,
            "blank_or_style_only_cells":blank,"populated_or_formula_cells":sum(columns.values()),
            "populated_rows":len(rows_with_values),"populated_column_count":len(columns),
            "min_populated_column":min(columns),"max_populated_column":max(columns),
            "populated_cells_beyond_original_column_bound":beyond,
            "populated_cells_by_first_64_columns":{str(c):n for c,n in sorted(columns.items()) if c<=p.MAX_COLS},
            "populated_cell_types":dict(types),"field_admission_permitted":False}

def inspect(raw):
    if len(raw)!=p.MAX_BYTES:
        raise p.ContractError("exact_length")
    sheets=inventory(raw[-SUFFIX:],len(raw))
    if len(sheets)!=1:
        raise p.ContractError("exact_sheet_count")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        with archive.open(sheets[0].filename) as stream:
            result=sparse(stream)
    return {"status":"PASS_SPARSE_STRUCTURE_ONLY","source_bytes":len(raw),
            "source_sha256":hashlib.sha256(raw).hexdigest(),**result,
            "retained_source_rows":0,"retained_source_values":0,"confirmed_property_links":0,
            "azure_writes":0,"public_promotion":False,
            "scope":"Sparse XML structure and cell-type counts, not qualified facility records or property measurements."}

def main():
    try:
        print(json.dumps(inspect(p.retrieve()),sort_keys=True))
    except urllib.error.HTTPError as exc:
        print(json.dumps({"status":"STOP","http_status":exc.code}))
        return 1
    except Exception as exc:
        print(json.dumps({"status":"STOP","reason":str(exc) if isinstance(exc,p.ContractError) else "transport_or_parse"}))
        return 1
    return 0

if __name__=="__main__":
    raise SystemExit(main())
