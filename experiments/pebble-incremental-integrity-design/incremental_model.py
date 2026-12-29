#!/usr/bin/env python3
"""Pure disposable integrity/admission/crash model. NOT the Pebble wire format.

Trusted Anchor is a modeled external monotonic CAS, not a proof that a local
file, syscall or filesystem provides one. Disk generations/proofs/segments are
untrusted. AOD verifies whole demanded toy segments but not undemanded bytes.
Strict scrub checks every physical segment. Abstract durability transitions
are atomic; actual fsync, syscall races, guards and seal capability unmodeled.
No timing; counters measure toy bytes only. Never touches a repository.
"""
from dataclasses import dataclass,field
import hashlib,json,copy,itertools,random,argparse,pathlib

def need(ok,reason):
    if not ok:raise ValueError(reason)
def enc(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()
def sha(x):return hashlib.sha256(x).hexdigest()
def decode(raw):
    x=json.loads(raw);need(enc(x)==raw,'noncanonical data');return x
def key(rec):return rec['kind']+':'+sha(b'PBMODEL-record\0'+enc(rec))
def segkey(raw):return sha(b'PBMODEL-segment\0'+raw)
def genkey(raw):return sha(b'PBMODEL-generation\0'+raw)
def journalkey(raw):return sha(b'PBMODEL-journal\0'+raw)
def chunk(data):return {'kind':'chunk','data':data.hex()}
def manifest(ids,raw):return {'kind':'manifest','chunks':ids,'length':len(raw),'raw_sha':sha(raw)}
def tree(paths):return {'kind':'tree','entries':paths}
def commit(t,parent):return {'kind':'commit','tree':t,'parent':parent}

def checked_segment(raw,sid):
    need(segkey(raw)==sid,'segment content digest')
    rows=decode(raw);need(isinstance(rows,dict) and rows,'segment grammar')
    for k,r in rows.items():need(k==key(r),'typed address')
    return rows

@dataclass
class Counters:
    old_segment_bytes:int=0;old_segments:int=0;new_record_bytes:int=0;new_records:int=0;manifest_raw_bytes:int=0
@dataclass
class Disk:
    segments:dict=field(default_factory=dict)
    generations:dict=field(default_factory=dict)
    journal:bytes|None=None
    projection:str|None=None
@dataclass
class Anchor:
    epoch:int;root:str;pending:tuple|None=None;last:str|None=None
    def reserve(self,old_epoch,old_root,new_root,tx):
        need((self.epoch,self.root,self.pending)==(old_epoch,old_root,None),'reservation CAS')
        self.pending=(old_epoch,old_root,new_root,tx)
    def advance(self,old_epoch,old_root,new_root,tx):
        need((self.epoch,self.root,self.pending)==(old_epoch,old_root,(old_epoch,old_root,new_root,tx)),'anchor CAS')
        self.epoch+=1;self.root=new_root;self.pending=None;self.last=tx

def genesis():
    d=Disk();g={'epoch':0,'previous':None,'refs':{'heads/main':None},'index':None,'segments':[],'proofs':{}}
    raw=enc(g);root=genkey(raw);d.generations[root]=raw;d.projection=root;return d,Anchor(0,root)

def generation(d,root,epoch):
    need(root in d.generations,'missing generation')
    raw=d.generations[root];need(genkey(raw)==root,'generation root digest');g=decode(raw)
    need(g['epoch']==epoch,'generation epoch')
    need(len(g['segments'])==len(set(g['segments'])) and sorted(g['segments'])==g['segments'],'segment namespace grammar')
    for k,p in g['proofs'].items():need(p['segment'] in g['segments'] and p['kind']==k.split(':')[0],'catalog proof/segment membership')
    for target in g['refs'].values():need(target is None or target in g['proofs'] and g['proofs'][target]['kind']=='commit','ref target proof')
    need(g['index'] is None or g['index'] in g['proofs'] and g['proofs'][g['index']]['kind']=='tree','index proof')
    return g

def live(d,a,allow_extra=()):
    g=generation(d,a.root,a.epoch)
    need(set(g['segments'])<=set(d.segments) and set(d.segments)<=set(g['segments'])|set(allow_extra),'physical namespace mismatch')
    return g

class Demand:
    def __init__(self,d,g,c):self.d=d;self.g=g;self.c=c;self.session={}
    def get(self,k):
        need(k in self.g['proofs'],'unknown authenticated object');p=self.g['proofs'][k];sid=p['segment'];need(sid in self.d.segments,'missing demanded segment')
        if sid not in self.session:
            raw=self.d.segments[sid];self.c.old_segment_bytes+=len(raw);self.c.old_segments+=1;self.session[sid]=checked_segment(raw,sid)
        need(k in self.session[sid],'catalog object absent from physical segment');r=self.session[sid][k];need(key(r)==k,'demanded typed address');return r

def admit(g,d,new,sid,c):
    """Inductive typed closure, independent raw hash for every new manifest."""
    proofs=copy.deepcopy(g['proofs']);pending=dict(new);dem=Demand(d,g,c)
    def deps(r):
        kind=r['kind']
        if kind=='chunk':return []
        if kind=='manifest':return r['chunks']
        if kind=='tree':return list(r['entries'].values())
        if kind=='commit':return [r['tree']]+([r['parent']] if r['parent'] is not None else [])
        raise ValueError('unknown record kind')
    def bytes_for(k):
        r=new.get(k) if k in new else dem.get(k);need(r is not None and r['kind']=='chunk','chunk type');return bytes.fromhex(r['data'])
    while pending:
        progress=False
        for k,r in list(pending.items()):
            need(k==key(r),'new typed address');children=deps(r)
            if not all(x in proofs for x in children):continue
            kind=r['kind'];p={'kind':kind,'segment':sid}
            if kind=='chunk':
                need(set(r)=={'kind','data'},'chunk fields');raw=bytes.fromhex(r['data']);need(raw.hex()==r['data'],'chunk hex canonical');p['length']=len(raw)
            elif kind=='manifest':
                need(set(r)=={'kind','chunks','length','raw_sha'},'manifest fields');need(all(proofs[x]['kind']=='chunk' for x in children),'manifest edge kind')
                raw=b''.join(bytes_for(x) for x in children);c.manifest_raw_bytes+=len(raw);need(len(raw)==r['length'] and sha(raw)==r['raw_sha'],'manifest raw hash');p.update(length=len(raw),raw_sha=r['raw_sha'])
            elif kind=='tree':
                need(set(r)=={'kind','entries'} and isinstance(r['entries'],dict),'tree fields');names=list(r['entries'])
                need(len(names)==len(set(n.lower() for n in names)) and all(n and '/' not in n and n not in ('.','..') for n in names),'path collision')
                need(all(proofs[x]['kind']=='manifest' for x in children),'tree edge kind')
            else:
                need(set(r)=={'kind','tree','parent'},'commit fields');need(proofs[r['tree']]['kind']=='tree' and (r['parent'] is None or proofs[r['parent']]['kind']=='commit'),'commit edge kind')
            c.new_record_bytes+=len(enc(r));c.new_records+=1;proofs[k]=p;del pending[k];progress=True
        need(progress,'unadmitted dependency or cyclic new batch')
    return proofs

def plan(d,a,rows,expected,tip,mode='aod'):
    need(a.pending is None and d.journal is None and d.projection==a.root,'recovery or projection required');g=live(d,a)
    if mode=='strict':scrub(d,a)
    need(g['refs']['heads/main']==expected and g['index'] is None,'stale index or ref')
    # New segment contains new logical IDs only; exact typed IDs previously
    # admitted can be reused by reference without rewriting physical objects.
    new={}
    for k,r in rows.items():
        need(k==key(r),'typed address')
        if k not in g['proofs']:new[k]=r
    need(new and tip in new,'new tip required');need(new[tip]['kind']=='commit' and new[tip]['parent']==expected,'wrong commit parent')
    raw=enc(new);sid=segkey(raw);need(sid not in d.segments,'segment name collision');c=Counters();proofs=admit(g,d,new,sid,c)
    ng={'epoch':a.epoch+1,'previous':a.root,'refs':{**g['refs'],'heads/main':tip},'index':None,'segments':sorted(g['segments']+[sid]),'proofs':proofs};ngraw=enc(ng);nr=genkey(ngraw)
    j={'old_epoch':a.epoch,'old_root':a.root,'new_root':nr,'expected':expected,'tip':tip,'segment':sid,'segment_data':raw.hex(),'generation_data':ngraw.hex(),'mode':mode}
    return enc(j),j,c

def validate_journal(d,a,raw):
    j=decode(raw);need(a.pending==(j['old_epoch'],j['old_root'],j['new_root'],journalkey(raw)),'untrusted journal/reservation')
    old=generation(d,j['old_root'],j['old_epoch']);need(old['refs']['heads/main']==j['expected'] and old['index'] is None,'stale journal ref/index')
    live(d,a,[j['segment']]);ngraw=bytes.fromhex(j['generation_data']);need(genkey(ngraw)==j['new_root'],'journal generation address');target=decode(ngraw);segraw=bytes.fromhex(j['segment_data']);new=checked_segment(segraw,j['segment'])
    if j['mode']=='strict':scrub(d,a,allow_extra=(j['segment'],))
    need(not(set(new)&set(old['proofs'])),'duplicate admitted ID in new segment');need(j['tip'] in new and new[j['tip']]['kind']=='commit' and new[j['tip']]['parent']==j['expected'],'journal tip mismatch')
    proof=admit(old,d,new,j['segment'],Counters());expected={'epoch':a.epoch+1,'previous':a.root,'refs':{**old['refs'],'heads/main':j['tip']},'index':None,'segments':sorted(old['segments']+[j['segment']]),'proofs':proof}
    need(target==expected,'new proof/delta mismatch');return j,segraw,ngraw

def persist(d,a,raw,stop=None):
    """Inject crash after durable abstract transitions; exact mutation guards.
    Payload journal is a toy convenience, NOT the proposed physical storage.
    """
    j=decode(raw);tx=journalkey(raw)
    # The trusted coordinator itself revalidates an authorized plan before
    # reserving durable external state; no unauthenticated journal can reserve.
    trial=copy.deepcopy(a)
    trial.reserve(j['old_epoch'],j['old_root'],j['new_root'],tx)
    validate_journal(d,trial,raw)
    a.reserve(j['old_epoch'],j['old_root'],j['new_root'],tx)
    if stop=='reserved':return
    d.journal=raw
    if stop=='journal':return
    j,seg,gen=validate_journal(d,a,raw)
    d.segments.setdefault(j['segment'],seg);need(d.segments[j['segment']]==seg,'foreign segment bytes')
    if stop=='segment':return
    d.generations.setdefault(j['new_root'],gen);need(d.generations[j['new_root']]==gen,'foreign generation bytes')
    if stop=='generation':return
    live(d,a,[j['segment']]);need(d.segments[j['segment']]==seg and d.generations[j['new_root']]==gen,'before CAS data not durable')
    a.advance(j['old_epoch'],j['old_root'],j['new_root'],tx)
    if stop=='anchor':return
    d.projection=a.root
    if stop=='projection':return
    d.journal=None

def recover(d,a):
    if a.pending is None:
        g=live(d,a)
        if d.journal is None:need(d.projection==a.root,'unexplained projection');return
        j=decode(d.journal);need(a.last==journalkey(d.journal) and (a.root,a.epoch)==(j['new_root'],j['old_epoch']+1),'foreign postcommit journal')
        need(d.projection in (j['old_root'],a.root),'foreign projection');need(genkey(bytes.fromhex(j['generation_data']))==a.root,'journal target')
        need(d.segments[j['segment']]==bytes.fromhex(j['segment_data']),'new segment changed');d.projection=a.root;d.journal=None;return
    if d.journal is None:
        # Reservation persisted before journal; nothing new may have published.
        live(d,a);need(d.projection==a.root,'foreign projection');a.pending=None;return
    j,seg,gen=validate_journal(d,a,d.journal);need(d.projection==a.root,'foreign projection')
    # Check before writes, so rejected outsider data is never overwritten.
    need(j['segment'] not in d.segments or d.segments[j['segment']]==seg,'foreign segment bytes');need(j['new_root'] not in d.generations or d.generations[j['new_root']]==gen,'foreign generation bytes')
    d.segments.setdefault(j['segment'],seg);d.generations.setdefault(j['new_root'],gen)
    a.advance(j['old_epoch'],j['old_root'],j['new_root'],journalkey(d.journal));d.projection=a.root;d.journal=None

def scrub(d,a,allow_extra=()):
    """Full physical scrub and independent re-admission, no cold-byte claim."""
    g=live(d,a,allow_extra);allrows={};loc={};bytes_checked=0
    for sid in g['segments']:
        raw=d.segments[sid];bytes_checked+=len(raw)
        for k,r in checked_segment(raw,sid).items():need(k not in allrows,'duplicate physical copy unsupported in toy');allrows[k]=r;loc[k]=sid
    # Independent admission over empty trust; physical locations inserted
    # after checking. All new chunks available in batch so manifests can read.
    empty={'proofs':{}};proof=admit(empty,d,allrows,'temporary',Counters())
    for k in proof:proof[k]['segment']=loc[k]
    need(proof==g['proofs'],'catalog summary differs from independent scrub')
    return bytes_checked

def pack(rows):return {key(r):r for r in rows}
def make_tip(parent,payload,prior_manifest=None):
    c=chunk(payload);m=manifest([key(c)],payload);paths={'note':key(m)}
    if prior_manifest is not None:paths['asset']=prior_manifest
    t=tree(paths);co=commit(key(t),parent);return pack([c,m,t,co]),key(co),key(m)

def run_tests():
    result={'tests':[],'model_scope':'toy pure deterministic abstract durability and authenticated admission; no native wire, no syscall/fsync/latency claim'}
    def check(name,fun):fun();result['tests'].append(name)
    def reject(name,d,a,fun):
        before=copy.deepcopy((d,a))
        try:fun()
        except (ValueError,KeyError,TypeError,json.JSONDecodeError):need((d,a)==before,'rejected operation mutated input');result['tests'].append(name);return
        raise AssertionError('unexpected acceptance '+name)
    d,a=genesis();asset=bytes(random.Random(20261228).randbytes(16384));rows,tip,assetm=make_tip(None,asset);raw,j,c=plan(d,a,rows,None,tip);persist(d,a,raw);check('initial strict scrub',lambda:need(scrub(d,a)>0,'empty scrub'))
    for i in range(16):
        old=tip;rows,tip,_=make_tip(old,random.Random(i).randbytes(4096),assetm);raw,j,c=plan(d,a,rows,old,tip);persist(d,a,raw)
    check('full independent 17-generation reconstruction',lambda:need(scrub(d,a)>64000,'history'))
    base=copy.deepcopy((d,a));old=tip;rows,newtip,_=make_tip(old,b'localized note',assetm);raw,j,c=plan(d,a,rows,old,newtip)
    result['toy_counter']={'retained_segment_bytes_strict_scrub':scrub(d,a),'new_record_canonical_bytes_admitted':c.new_record_bytes,'authenticated_demanded_old_segment_bytes':c.old_segment_bytes,'new_manifest_raw_bytes':c.manifest_raw_bytes,'prior_generations':a.epoch,'scope':'new note uses previously admitted unchanged asset manifest; no cold history read, toy whole-map metadata verification not counted as physical latency'}
    need(c.old_segment_bytes==0,'unexpected cold reads')
    for stop in ('reserved','journal','segment','generation','anchor','projection',None):
        x,y=copy.deepcopy(base);persist(x,y,raw,stop=stop);recover(x,y);expected=old if stop=='reserved' else newtip;need(live(x,y)['refs']['heads/main']==expected and x.journal is None and y.pending is None,'wrong recovery result');scrub(x,y);recover(x,y);result['tests'].append('crash after '+str(stop))
    # Exact stale expected root/ref, false typed address, missing dependency,
    # raw checksum mismatch, wrong parent, path collision all reject.
    for name,change in [('wrong parent',lambda z:commit(z['tree'],None)),('missing tree',lambda z:commit('tree:missing',old))]:
        x,y=copy.deepcopy(base);bad=change(rows[newtip]);badrows={k:v for k,v in rows.items() if k!=newtip};badrows[key(bad)]=bad;reject(name,x,y,lambda:plan(x,y,badrows,old,key(bad)))
    x,y=copy.deepcopy(base);reject('stale expected ref',x,y,lambda:plan(x,y,rows,'commit:wrong',newtip));bad=dict(rows);bad['chunk:forged']=chunk(b'x');reject('forged typed address',x,y,lambda:plan(x,y,bad,old,newtip))
    nc=chunk(b'abc');mm=manifest([key(nc)],b'xyz');tt=tree({'note':key(mm)});cc=commit(key(tt),old);reject('raw manifest digest mismatch',x,y,lambda:plan(x,y,pack([nc,mm,tt,cc]),old,key(cc)))
    mm=manifest([key(nc)],b'abc');tt=tree({'Note':key(mm),'note':key(mm)});cc=commit(key(tt),old);reject('path collision',x,y,lambda:plan(x,y,pack([nc,mm,tt,cc]),old,key(cc)))
    # Retain an authenticated earlier asset chunk and verify demand reads.
    g=live(d,a);ac=key(chunk(asset));newc=chunk(b'!');newm=manifest([ac,key(newc)],asset+b'!');tt=tree({'asset':key(newm)});cc=commit(key(tt),old);_,_,dc=plan(d,a,pack([newc,newm,tt,cc]),old,key(cc));need(dc.old_segment_bytes>len(asset),'old raw reconstruction not read');result['toy_counter']['new_manifest_reusing_old_chunk_demanded_segment_bytes']=dc.old_segment_bytes;result['tests'].append('new manifest reconstructs demanded old payload')
    # Model cold corruption under explicitly distinct contracts.
    cold=g['proofs'][ac]['segment'];x,y=copy.deepcopy(base);b=bytearray(x.segments[cold]);b[10]^=1;x.segments[cold]=bytes(b)
    reject('strict transaction detects cold bitrot',x,y,lambda:plan(x,y,rows,old,newtip,'strict'))
    reject('authenticated demanded old segment detects tamper',x,y,lambda:plan(x,y,pack([newc,newm,tt,cc]),old,key(cc)))
    rawc,jc,_=plan(x,y,rows,old,newtip,'aod');persist(x,y,rawc);need(live(x,y)['refs']['heads/main']==newtip,'AOD should not assert cold verification');reject('full scrub detects undemanded cold bitrot after AOD transaction',x,y,lambda:scrub(x,y));result['tests'].append('AOD successful unrelated transaction explicitly leaves cold corruption undiscovered')
    # Mutable disk cannot forge admitted summary, root, epoch, namespace; trusted
    # anchor itself is modeled authority, NOT a self-authenticating local file.
    for name,mut in [('missing segment',lambda x,y:x.segments.pop(cold)),('foreign segment',lambda x,y:x.segments.__setitem__('foreign',b'x')),('altered generation',lambda x,y:x.generations.__setitem__(y.root,b'{}')),('rollback projection',lambda x,y:setattr(x,'projection',g['previous']))]:
        x,y=copy.deepcopy(base);mut(x,y);reject(name,x,y,lambda:plan(x,y,rows,old,newtip))
    # Prepared state foreign or corrupt journal/segment/generation refusal.
    for name,mut in [('journal tamper',lambda x,y:setattr(x,'journal',x.journal[:-1]+b'x')),('new segment tamper',lambda x,y:x.segments.__setitem__(j['segment'],b'bad')),('new generation tamper',lambda x,y:x.generations.__setitem__(j['new_root'],b'bad')),('foreign extra after prepare',lambda x,y:x.segments.__setitem__('foreign',b'bad'))]:
        x,y=copy.deepcopy(base);persist(x,y,raw,'generation');mut(x,y);reject(name,x,y,lambda:recover(x,y))
    x,y=copy.deepcopy(base);persist(x,y,raw,'journal');reject('stale trusted anchor CAS',x,y,lambda:y.advance(y.epoch,y.root,j['new_root'],'wrong-tx'))
    # Alter proof summary and recompute every untrusted hash/target address;
    # the trusted coordinator still recomputes exact admitted closure before
    # granting a reservation; no self-checksummed fake receipt is authority.
    x,y=copy.deepcopy(base);forged=copy.deepcopy(j);badg=decode(bytes.fromhex(forged['generation_data']));badg['proofs'][assetm]['length']+=1;badraw=enc(badg);forged['generation_data']=badraw.hex();forged['new_root']=genkey(badraw);reject('self-checksummed false closure receipt',x,y,lambda:persist(x,y,enc(forged)))
    x,y=copy.deepcopy(base);stale=copy.deepcopy(j);stale['old_epoch']-=1;reject('stale durable reservation epoch',x,y,lambda:persist(x,y,enc(stale)))
    x,y=copy.deepcopy(base);persist(x,y,raw,'anchor');x.projection='foreign';reject('unexpected post-anchor projection',x,y,lambda:recover(x,y))
    x,y=copy.deepcopy(base);persist(x,y,raw,'anchor');x.segments[j['segment']]=b'bad';reject('anchor advanced but missing valid new bytes fail closed',x,y,lambda:recover(x,y))
    result['passed']=len(result['tests']);return result
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--report',type=pathlib.Path);a=p.parse_args();r=run_tests();out=json.dumps(r,indent=2)+'\n';print(out,end='');
    if a.report:a.report.write_text(out)
