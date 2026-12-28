#!/usr/bin/env python3
"""Synthetic Rock CDC corpus, inspired by Pebble's testfixture.Noise and Mixed."""
from pathlib import Path
from hashlib import sha256
import argparse, struct

MIB=1<<20
def noise(n):
    # Matches upstream testfixture.Noise: little-endian counter SHA256.
    return b"".join(sha256(struct.pack("<Q",i)).digest() for i in range((n+31)//32))[:n]

def generate(root):
    root.mkdir(parents=True,exist_ok=True)
    small=noise(131099)
    for size in (0,1,47,48,49,511,512,8191,8192,8193,65536,131099):
        (root/f"noise-{size}.bin").write_bytes(small[:size])
        (root/f"zeros-{size}.bin").write_bytes(bytes(size))
    # Known zero/nonzero transition at the 12-byte maximum with custom 4/12/2.
    x=bytearray([1]*37)
    x[9]=0
    x[11]=0
    x[21]=0
    x[33]=0
    (root/"lookahead.bin").write_bytes(x)
    # Same base altered in-place and by insertion: validates content-defined cuts.
    base=noise(256*1024)
    edited=bytearray(base)
    for i in range(len(base)//2,len(base)//2+32): edited[i]^=0xa5
    (root/"revision-base.bin").write_bytes(base)
    (root/"revision-edit.bin").write_bytes(edited)
    (root/"revision-insert.bin").write_bytes(base[:len(base)//2]+b"inserted revision block\n"+base[len(base)//2:])
    (root/"random-8m.bin").write_bytes(noise(8*MIB))
    (root/"zeros-4m.bin").write_bytes(bytes(4*MIB))
    text=bytearray()
    for i in range(95000):
        text.extend(f"record {i:06d} {{ name: \"café fixture {i%231}\", value: {i*i%1000000}, enabled: {'true' if i%2==0 else 'false'} }}\n".encode())
    text=bytes(text)
    text=(text*(8*MIB//len(text)+1))[:8*MIB]
    (root/"text-8m.bin").write_bytes(text)
    # Alternating high entropy, sparse zeros, repeated text, and byte ramps.
    rng=small[:32768]
    blocks=[]
    for i in range(64):
        blocks.extend([rng, bytes(32751)+bytes([i+1])*17, text[i*32768:(i+1)*32768], bytes(range(256))*128])
    (root/"mixed-8m.bin").write_bytes(b"".join(blocks))
if __name__=="__main__":
    p=argparse.ArgumentParser(); p.add_argument("--out",type=Path,default=Path(__file__).resolve().parent/"fixtures")
    generate(p.parse_args().out)
