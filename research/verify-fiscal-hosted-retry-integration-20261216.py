"""Combined standalone fixture of the exact #741 wrapper and pinned public oracle reader.

Source head: 472a7691544339f3eeb32765ec9c02814d9cf3fc. No network calls.
"""
from hashlib import sha256
from urllib.error import HTTPError
from unittest.mock import Mock
from types import SimpleNamespace

"""One same-file retry for the hosted fiscal verification read on HTTP 503."""
from time import sleep
from urllib.error import HTTPError

HOST = "https://jeremyhennessy.github.io/FacilitySignal/"
FILES = {"web/cms-hospital-fy2024/property-periods.json",
         "web/cms-hospital-fiscal-detail/statement.json"}


def read_fiscal(read, base, entry):
    path, pin, size = entry["path"], entry["sha256"], entry["bytes"]
    try:
        return read(base, path, pin, size)
    except HTTPError as error:
        if (error.code != 503 or base != HOST or path not in FILES
                or error.geturl() != base + path):
            raise
        error.close()
    print(f"Hosted fiscal read returned HTTP 503 for {path}. Retrying once.", flush=True)
    sleep(1)
    return read(base, path, pin, size)

def read(base,path,pin,size):
    with urlopen(base+path,timeout=40) as response:
        require(response.status == 200 and response.geturl() == base+path, "public response")
        raw = response.read(size+1)
    require(len(raw)==size and sha256(raw).hexdigest()==pin,"exact response bytes")
    return raw

pause = Mock()
sleep=pause
def require(p,label):
    if not p: raise ValueError(label)
body=b"oracle fixture"
pin=sha256(body).hexdigest()
checks=0
class Response:
    def __init__(self,url,data,status=200):
        self.url,self.data,self.status=url,data,status
        self.closed=False
    def __enter__(self): return self
    def __exit__(self,*a): self.closed=True
    def geturl(self): return self.url
    def read(self,n): return self.data[:n]
def denial(u,status=503):
    e=HTTPError(u,status,"unavailable",{},None)
    e.close=Mock()
    return e
for path in sorted(FILES):
    exact=HOST+path
    for mode in ("ok","bad-digest","short","long","wrong-location","wrong-status","second-503"):
        pause.reset_mock()
        first=denial(exact)
        second={"ok":Response(exact,body),"bad-digest":Response(exact,b"."*len(body)),"short":Response(exact,body[:-1]),"long":Response(exact,body+b"x"),"wrong-location":Response(HOST+"elsewhere",body),"wrong-status":Response(exact,body,206),"second-503":denial(exact)}[mode]
        urlopen=Mock(side_effect=[first,second])
        try:
            result=read_fiscal(read,HOST,dict(path=path,sha256=pin,bytes=len(body)))
            assert mode=="ok" and result==body
        except (ValueError,HTTPError):
            assert mode!="ok"
        assert [x.args for x in urlopen.call_args_list]==[(exact,)]*2
        assert [x.kwargs for x in urlopen.call_args_list]==[{"timeout":40}]*2
        first.close.assert_called_once()
        pause.assert_called_once_with(1)
        if isinstance(second,Response): assert second.closed
        checks+=1
for host,path,status,final in (
    (HOST, "web/hcris-capacity/hospital.json",503,HOST+"web/hcris-capacity/hospital.json"),
    (HOST,sorted(FILES)[0],503,HOST+"other"),
    (HOST,sorted(FILES)[0],429,HOST+sorted(FILES)[0]),
    ("http://localhost/",sorted(FILES)[0],503,"http://localhost/"+sorted(FILES)[0]),
):
    pause.reset_mock()
    err=denial(final,status)
    urlopen=Mock(side_effect=[err])
    try: read_fiscal(read,host,dict(path=path,sha256=pin,bytes=len(body)))
    except HTTPError as e: assert e is err
    else: raise AssertionError("unexpected fallback")
    pause.assert_not_called()
    urlopen.assert_called_once_with(host+path,timeout=40)
    checks+=1
print(f"{checks} integrated cases passed")
