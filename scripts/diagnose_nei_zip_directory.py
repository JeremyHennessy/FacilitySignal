"""Read only the publisher ZIP suffix (max 65557 bytes), not member payloads."""
import io,json,struct,urllib.request,unittest,zipfile
from pathlib import PurePosixPath
URL="https://gaftp.epa.gov/air/nei/2023/data_summaries/eis_report_38234_2023NEI_facility_summary_21jul2026.zip"
CAP=65557
MAX_COMPRESSED=40*1024*1024
def require(ok,message):
    if not ok: raise ValueError(message)
def directory(raw,start,total):
    require(len(raw)==total-start and len(raw)<=CAP,"NEI suffix length")
    offsets=[i for i in range(max(0,len(raw)-CAP),len(raw)-21) if raw[i:i+4]==b"PK\x05\x06" and i+22+struct.unpack_from("<H",raw,i+20)[0]==len(raw)]
    require(len(offsets)==1,"NEI EOCD missing or ambiguous")
    i=offsets[0]
    _,disk,cd_disk,on_disk,num,size,offset,comment=struct.unpack_from("<4s4H2IH",raw,i)
    require(disk==cd_disk==0 and on_disk==num and 0<num<=16,"NEI classic single-disk ZIP required")
    require(offset>=start and offset+size==start+i,"NEI central directory outside bounded suffix or nonclassic")
    pos=offset-start; end=pos+size; members=[]
    for _ in range(num):
        require(pos+46<=end,"NEI truncated directory")
        sig,vmade,vneed,flags,method,mtime,mdate,crc,compressed,expanded,nlen,xlen,clen,mdisk,internal,external,local=struct.unpack_from("<4s6H3I5H2I",raw,pos)
        require(sig==b"PK\x01\x02" and mdisk==0 and not flags&1 and compressed!=0xffffffff and expanded!=0xffffffff and local!=0xffffffff,"NEI unsupported directory entry")
        require(0<nlen<=512 and pos+46+nlen+xlen+clen<=end and local<offset and compressed<=total,"NEI directory entry bounds")
        name=raw[pos+46:pos+46+nlen].decode("utf-8" if flags&2048 else "cp437")
        path=PurePosixPath(name)
        safe=not path.is_absolute() and ".." not in path.parts and "\\" not in name and name.isprintable()
        # Diagnostic only: classify unexpected member types without extracting or approving them.
        members.append({"member":name if safe else None,"safe_member_name":safe,"csv_member":safe and path.suffix.lower()==".csv","directory_entry":name.endswith("/"),"compressed_bytes":compressed,"declared_expanded_bytes":expanded,"crc32":format(crc,"08x"),"compression_method":method})
        pos+=46+nlen+xlen+clen
    require(pos==end and len({m["member"] for m in members})==num,"NEI central directory membership")
    return {"members":members,"declared_total_expanded_bytes":sum(m["declared_expanded_bytes"] for m in members),"suffix_bytes":len(raw),"compressed_archive_declared_bytes":total,"payloads_decompressed":0,"retained_rows":0,"azure_writes":0}
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*a,**kw): raise ValueError("NEI redirect forbidden")
def fetch():
    opener=urllib.request.build_opener(NoRedirect())
    def req(method,extra=None):
        return opener.open(urllib.request.Request(URL,method=method,headers={"Accept-Encoding":"identity","User-Agent":"FacilitySignal bounded public ZIP directory diagnostic",**(extra or {})}),timeout=45)
    def common(r):
        require(r.geturl()==URL and r.headers.get("Content-Encoding","identity")=="identity","NEI transport identity")
        return {k:r.headers.get(k) for k in ("ETag","Last-Modified")}
    def head():
        with req("HEAD") as r:
            require(r.status==200,"NEI HEAD status")
            validators=common(r); length=r.headers.get("Content-Length","")
            require(any(validators.values()) and length.isdigit() and 0<int(length)<=MAX_COMPRESSED,"NEI HEAD bound")
            require("bytes" in r.headers.get("Accept-Ranges","").lower().split(","),"NEI publisher byte range not advertised")
            return validators,int(length)
    before,total=head(); start=max(0,total-CAP)
    with req("GET",{"Range":f"bytes={start}-{total-1}"}) as r:
        require(r.status==206,"NEI range not honored; body not read")
        require(common(r)==before and r.headers.get("Content-Range")==f"bytes {start}-{total-1}/{total}","NEI range identity")
        require(r.headers.get("Content-Length") in (None,str(total-start)),"NEI range length")
        raw=r.read(CAP+1)
    require(head()==(before,total),"NEI edition drift")
    return {**directory(raw,start,total),"publisher_url":URL,"validators":before,"status":"DIRECTORY_ONLY_PASS","structural_csv_qualification":"not performed"}
class Fixture(unittest.TestCase):
    def test_exact_sizes(self):
        b=io.BytesIO()
        with zipfile.ZipFile(b,"w",zipfile.ZIP_DEFLATED) as z:
            z.writestr("fixture.csv","ID,Unit\n001,tons\n")
        raw=b.getvalue()
        result=directory(raw,0,len(raw))
        self.assertEqual(result["declared_total_expanded_bytes"],17)
        self.assertEqual(result["payloads_decompressed"],0)
    def test_unexpected_member_is_classified_not_approved(self):
        b=io.BytesIO()
        with zipfile.ZipFile(b,"w",zipfile.ZIP_DEFLATED) as z:
            z.writestr("readme.txt","metadata only")
        raw=b.getvalue()
        member=directory(raw,0,len(raw))["members"][0]
        self.assertFalse(member["csv_member"])
        self.assertTrue(member["safe_member_name"])
    def test_reject_truncated(self):
        with self.assertRaises(ValueError): directory(b"PK",0,2)
if __name__=="__main__":
    print("FACILITYSIGNAL_NEI_DIRECTORY_DIAGNOSTIC",json.dumps(fetch(),sort_keys=True))
