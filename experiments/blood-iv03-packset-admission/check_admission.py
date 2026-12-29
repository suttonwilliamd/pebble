#!/usr/bin/env python3
"""Independent physical-pack and exact IV01 range/inventory oracle; fixture only."""
import hashlib,json,os,pathlib,random,struct,subprocess,sys,tempfile,zlib
from iv01_oracle import sha,u32,u64,frame,address,leaf,rng,seg,rebuild,proof,proofwire,astr
P=pathlib.Path
exe=P(sys.argv[1]).resolve(); fixture=P(sys.argv[2]); out=P(sys.argv[3])
count=0; groups={}; actual=[]; demand_count=0
def seal(body):return body+sha(body)
def record(raw,codec=0,stored=None,ident=None,rawlen=None):
    stored=raw if codec==0 else zlib.compress(raw) if stored is None else stored
    return (ident or raw[4:5]+sha(raw))+bytes([codec])+u64(len(raw) if rawlen is None else rawlen)+u64(len(stored))+stored
def raw(payload):return b'PB2\0\1'+u64(len(payload))+payload
def pack(records):return seal(b'PBPACK\0\1'+u32(len(records))+b''.join(records))
def verify(data):
    assert data[:8]==b'PBPACK\0\1' and sha(data[:-32])==data[-32:]
    n=struct.unpack('>I',data[8:12])[0];at=12;rs=[];ls=[];prev=b''
    for _ in range(n):
        ident=data[at:at+33];codec=data[at+33];r,s=struct.unpack('>QQ',data[at+34:at+50]);at+=50
        stored=data[at:at+s];assert len(stored)==s and ident>prev;prev=ident
        if codec==0: decoded=stored
        else:
            d=zlib.decompressobj();decoded=d.decompress(stored)+d.flush();assert d.eof and not d.unused_data and not d.unconsumed_tail
        assert len(decoded)==r and decoded[:4]==b'PB2\0' and decoded[4:5]+sha(decoded)==ident and int.from_bytes(decoded[5:13],'big')==len(decoded)-13
        w=rng(ident,at,s,r,codec,sha(stored));rs.append(w);ls.append(leaf(5,ident,1,7,address(w)[1:]));at+=s
    assert at==len(data)-32
    root,nodes=rebuild(ls)
    return seg(sha(data),len(data),n,root),rs,set(nodes.values())
def run(path,digest):
    return subprocess.run([exe,str(path),digest.hex()],capture_output=True,timeout=90)
def check(label,path,valid,digest=None,group='synthetic'):
    global count
    data=path.read_bytes();r=run(path,digest if digest is not None else data[-32:])
    if valid:
        assert r.returncode==0,(label,r.stderr.decode())
        exp,ranges,nodes=verify(data);lines=[(k,bytes.fromhex(h)) for k,h in (l.split() for l in r.stdout.decode().splitlines())]
        assert lines[0]==('segment',exp) and [w for k,w in lines if k=='range']==ranges and {w for k,w in lines if k=='node'}==nodes and len(lines)==1+len(ranges)+len(nodes),label
        global demand_count
        # Independent full Patricia reconstruction and demand proofs, matching
        # exact canonical envelopes from the existing packed fixture.
        with tempfile.TemporaryDirectory(prefix='iv03-demand-') as td:
            td=P(td);desc=td/'desc';rr=td/'range';pr=td/'proof';desc.write_bytes(exp)
            leaves=[leaf(5,w[10:43],1,7,address(w)[1:]) for w in ranges]
            root,oracle_nodes=rebuild(leaves)
            positions=sorted({0,len(ranges)//2,len(ranges)-1})
            for pos in positions:
                rw=ranges[pos];rr.write_bytes(rw);pr.write_bytes(proofwire(proof(root,oracle_nodes,leaves[pos])))
                offset,stored,rawlen=struct.unpack('>QQQ',rw[43:67]);codec=rw[67];stored_bytes=data[offset:offset+stored]
                expected=stored_bytes if codec==0 else zlib.decompress(stored_bytes)
                assert len(expected)==rawlen
                command=[exe,'demand',path,astr(address(exp)),desc,rr,pr]
                got=subprocess.run(command,capture_output=True,timeout=90)
                assert got.returncode==0 and got.stdout==expected,(label,pos,got.stderr)
                demand_count+=1
                if label=='mixed' and pos==0:
                    def reject(cmd=command):
                        global demand_count
                        q=subprocess.run(cmd,capture_output=True,timeout=90)
                        assert q.returncode==1 and not q.stdout,(q.returncode,q.stderr)
                        demand_count+=1
                    reject([exe,'demand',path,astr(b'\1'+bytes([8])*32),desc,rr,pr])
                    desc.write_bytes(exp[:-1]+bytes([exp[-1]^1]));reject();desc.write_bytes(exp)
                    rr.write_bytes(ranges[1]);reject();rr.write_bytes(rw)
                    pr.write_bytes(proofwire([]));reject()
                    pr.write_bytes(proofwire(proof(root,oracle_nodes,leaves[1])));reject()
                    pr.write_bytes(proofwire(proof(root,oracle_nodes,leaves[pos])))
                    changed=td/'changed';body=bytearray(data[:-32]);body[offset]^=1;changed.write_bytes(seal(bytes(body)))
                    reject([exe,'demand',changed,astr(address(exp)),desc,rr,pr])
                    # Self-consistent forged range/map/descriptor still
                    # cannot turn a nonrecord range into a valid envelope.
                    forged=bytearray(rw);forged[43:51]=u64(offset+1);fr=frame(7,bytes(forged[10:-32]))
                    fl=leaf(5,fr[10:43],1,7,address(fr)[1:]);froot,fnodes=rebuild([fl])
                    fs=seg(sha(data),len(data),len(ranges),froot)
                    desc.write_bytes(fs);rr.write_bytes(fr);pr.write_bytes(proofwire(proof(froot,fnodes,fl)))
                    reject([exe,'demand',path,astr(address(fs)),desc,rr,pr])
                    desc.write_bytes(exp)

        if group=='actual':actual.append({'pack':path.name,'bytes':len(data),'ranges':len(ranges),'nodes':len(nodes),'descriptor':address(exp).hex(),'sha256':sha(data).hex()})
    else:assert r.returncode==1 and not r.stdout,(label,r.returncode,r.stdout[:200],r.stderr)
    count+=1;groups[group]=groups.get(group,0)+1
with tempfile.TemporaryDirectory(prefix='iv03a-fixtures-') as d:
    d=P(d);i=0
    def test(label,w,valid=True,digest=None):
        global i
        i+=1;p=d/f'{i}.pack';p.write_bytes(w);check(label,p,valid,digest)
    a=raw(b'hello');b=raw(b'a'*8192);c=raw(b'other')
    e=sorted([record(a),record(b,1),record(c)])
    test('one raw',pack([record(a)]));test('one compressed',pack([record(b,1)]));test('mixed',pack(e))
    rng0=random.Random(827)
    for n in [2,3,7,31,65,128]:
        rs=[record(raw(rng0.randbytes(12+i)+bytes([i%255])*1000),i%2) for i in range(n)]
        test(f'random n={n}',pack(sorted(rs)))
    good=pack(e)
    test('foreign expected digest',good,False,bytes(32))
    test('bad checksum',good[:-1]+bytes([good[-1]^1]),False)
    test('magic',seal(b'OTHER!!!'+good[8:-32]),False)
    test('zero count',seal(good[:8]+u32(0)+good[12:-32]),False)
    test('huge count',seal(good[:8]+u32(100001)+good[12:-32]),False)
    test('count mismatch',seal(good[:8]+u32(4)+good[12:-32]),False)
    test('duplicate exact bytes',pack([record(a),record(a)]),False)
    test('duplicate raw and compressed',pack([record(a),record(a,1)]),False)
    test('out of order',pack(list(reversed(e))),False)
    test('wrong address with valid pack hash',pack([record(a,ident=b'\1'+sha(b))]),False)
    test('wrong type',pack([record(a,ident=b'\2'+sha(a))]),False)
    test('raw length mismatch',pack([record(a,rawlen=len(a)+1)]),False)
    test('invalid codec',pack([record(a,codec=2)]),False)
    test('zlib truncated',pack([record(b,1,zlib.compress(b)[:-2])]),False)
    test('zlib trailing',pack([record(b,1,zlib.compress(b)+b'junk')]),False)
    test('zlib wrong hash',pack([record(b,1,zlib.compress(a))]),False)
    test('zlib wrong inflated length',pack([record(b,1,rawlen=len(b)-1)]),False)
    test('declared excessive raw',pack([record(b,1,rawlen=1<<35)]),False)
    test('extra bytes before footer',seal(good[:-32]+b'x'),False)
    test('truncated record',seal(good[:-40]),False)
    test('invalid PB2 frame',pack([record(b'BAD!'+a[4:])]),False)
    for p in sorted(fixture.glob('pack-*.pack')):check(p.name,p,True,bytes.fromhex(p.stem[5:]),'actual')
    assert actual,'no actual fixture packs'
result={'scope':'IV03a experimental physical admission, all exact stored bytes and typed IDs, no semantic closure/authority/writes','passed':count,'demand_checks':demand_count,'groups':groups,'actual':actual}
out.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:v for k,v in result.items() if k!='actual'}))
