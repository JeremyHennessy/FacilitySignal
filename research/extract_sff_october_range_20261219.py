#!/usr/bin/env python3
"""Verify two saved CMS ZIP ranges and reconstruct only the pinned October PDF."""
import argparse
import hashlib
from pathlib import Path
import struct
import zlib

TOTAL=109324437
TAIL_START=109193365
MEMBER_START=20369729
MEMBER_END=22141228
NAME="SFF Posting with Candidate List -  October 2026.pdf"
TAIL_SHA="dfc3edf2c8e3d2a8d3b9c2c4fd8c3efd0f445251c5bf9ad71740d2bd40205dd1"
MEMBER_SHA="05d3c9b00af40a4d7b527110da87e57641ac49705bf672e6ee1781f1a99a0cd9"
PDF_SHA="b2857bf3cda8ac86da7e97f3fd9b2f3c5bad8fcadb229f6dc8cbf923c0059370"

def require(condition, reason):
    if not condition:
        raise ValueError(reason)

def read_pin(path, count, digest):
    require(path.stat().st_size==count,"Wrong response window length")
    b=path.read_bytes()
    require(hashlib.sha256(b).hexdigest()==digest,"Wrong response window digest")
    return b

def recover(tail, member):
    e=tail.rfind(b"PK\x05\x06")
    require(e>=0,"Missing end of central directory")
    _,disk,cd_disk,d_entries,entries,size,offset,comment=struct.unpack_from("<4s4H2LH",tail,e)
    require(disk==cd_disk==0 and d_entries==entries==214 and offset+size==TAIL_START+e
            and offset>=TAIL_START and e+22+comment==len(tail),"Unexpected central directory")
    pos=offset-TAIL_START
    picked=[]
    for _ in range(entries):
        h=struct.unpack_from("<4s6H3L5H2L",tail,pos)
        require(h[0]==b"PK\x01\x02","Invalid directory entry")
        n,xl,cl=h[10:13]
        name=tail[pos+46:pos+46+n].decode("utf-8")
        if name==NAME:
            picked.append((h[3],h[4],h[7],h[8],h[9],h[-1]))
        pos+=46+n+xl+cl
    require(pos==e and len(picked)==1,"Nonunique October archive member")
    flags,method,crc,length,plain,offset=picked[0]
    require(flags&9==0 and (method,crc,length,plain,offset)==
            (8,1708552177,1771419,1851494,MEMBER_START),"Unexpected archive member contract")
    sig,_,fl,me,_,_,cr,comp,unc,n,xl=struct.unpack_from("<4s5H3L2H",member)
    require(sig==b"PK\x03\x04" and (fl,me,cr,comp,unc)==(flags,method,crc,length,plain),
            "Local header disagrees with directory")
    require(member[30:30+n].decode("utf-8")==NAME,"Local name does not match")
    raw=member[30+n+xl:30+n+xl+comp]
    require(len(raw)==length,"Truncated archive member")
    z=zlib.decompressobj(wbits=-15)
    out=z.decompress(raw,plain+1)
    require(z.eof and not z.unconsumed_tail and not z.unused_data and len(out)==plain
            and zlib.crc32(out)==crc and hashlib.sha256(out).hexdigest()==PDF_SHA,
            "CRC, length or PDF digest mismatch")
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ("archive_tail","member_window","output_pdf"):
        p.add_argument(arg,type=Path)
    a=p.parse_args()
    tail=read_pin(a.archive_tail,TOTAL-TAIL_START,TAIL_SHA)
    member=read_pin(a.member_window,MEMBER_END-MEMBER_START+1,MEMBER_SHA)
    out=recover(tail,member)
    with a.output_pdf.open("xb") as f:
        f.write(out)
    print(PDF_SHA,len(out))

if __name__=="__main__":
    main()
