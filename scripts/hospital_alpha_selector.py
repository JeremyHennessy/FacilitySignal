from collections import Counter, defaultdict
import re
STANDARD = {f'{i:03}00' for i in range(6,11)}
HEADER = {('S200001','00300','00200'):'ccn',('S200001','00200','00200'):'state',('S200001','02000','00100'):'begin',('S200001','02000','00200'):'end'}
def profile(headers, rows, expected_rows):
    labels, fields = defaultdict(list), defaultdict(list)
    n=0
    for n,row in enumerate(rows,1):
        if len(row)!=5 or row[0] not in headers: raise ValueError('invalid alpha width or parent')
        key,w,l,c,v=row
        if (w,l,c) in HEADER: fields[key,HEADER[w,l,c]].append(v)
        if w=='A000000' and c=='00000' and re.fullmatch('[0-9]{5}',l) and l[:3] in {'006','007','008','009','010'}:
            labels[key,l].append(v)
    if n!=expected_rows: raise ValueError('alpha row count mismatch')
    out=defaultdict(Counter)
    for (key,l),vals in labels.items():
        if len(vals)!=1: state='multiple'
        elif not vals[0].strip(): state='blank'
        elif not re.fullmatch(r'[0-9]{5}.+',vals[0]) or not vals[0][5:].strip(): state='unqualified_shape'
        elif vals[0][:5]==l[:3]+'00': state='matching_standard_code_candidate'
        elif vals[0][:5] in STANDARD: state='different_target_standard_code_candidate'
        else: state='other_code_unqualified'
        out[l][state]+=1
    for l in set(out)|STANDARD:
        out[l]['absent']=len(headers)-sum(out[l].values())
    hf={f:Counter() for f in HEADER.values()}
    for key,header in headers.items():
        for f in hf:
            vals=fields.get((key,f),[])
            state=('absent' if not vals else 'multiple' if len(vals)!=1 else 'blank' if not vals[0].strip() else 'single_literal')
            if state=='single_literal' and f=='ccn': state='header_equal' if vals[0]==header[0] else 'header_conflict'
            hf[f][state]+=1
    return {'alpha_rows':n,'reports':len(headers),'label_observations':sum(map(len,labels.values())), 'labels_by_line':dict(out),'header_fields':hf,'raw_values_exported':False,'public_serving_allowed':False,'native_accepted':False}
