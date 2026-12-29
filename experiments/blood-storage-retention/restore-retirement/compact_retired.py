#!/usr/bin/env python3
"""Disposable test-only retirement of a duplicate completed restore backup.
No active-journal processing, object GC, graph deletion, or worktree edits.
Linux cooperating-lock scope; no public CLI integration.
"""
import ctypes, fcntl, hashlib, json, os, re, signal, stat
from pathlib import Path

BEFORE='before-000000'; OLD='old-000000'; RECEIPT='duplicate-backup-recipe-v1.json'
PENDING='duplicate-backup-pending-v1'; TICKET='move-install-000000.json'
NOFOLLOW=os.O_NOFOLLOW|os.O_CLOEXEC
DIR=os.O_RDONLY|NOFOLLOW|os.O_DIRECTORY
LIMIT=64<<20
libc=ctypes.CDLL(None,use_errno=True)
def req(ok,msg):
    if not ok: raise ValueError(msg)
def sha(x): return hashlib.sha256(x).hexdigest()
def ser(x): return json.dumps(x,ensure_ascii=True,separators=(',',':')).encode()
def pairs(x):
    d={}
    for k,v in x:
        req(k not in d,'duplicate JSON key');d[k]=v
    return d
def parse(x): return json.loads(x,object_pairs_hook=pairs)
def envelope(raw,version):
    q=parse(raw);req(list(q)==['Version','Intent','SHA256'] and q['Version']==version and q['SHA256']==sha(ser(q['Intent'])) and raw==ser(q),'bad envelope')
    return q['Intent']
def identity(s):return f'{s.st_dev:x}:{s.st_ino:x}'
def stable(s):return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_uid,s.st_gid,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def ls(d):return set(os.listdir(d))
def open_regular(d,n):
    fd=os.open(n,os.O_RDONLY|NOFOLLOW,dir_fd=d)
    s=os.fstat(fd)
    if not stat.S_ISREG(s.st_mode) or s.st_nlink!=1 or s.st_size>LIMIT:
        os.close(fd);raise ValueError('unsafe file')
    return fd
def reading(fd):
    s=os.fstat(fd);os.lseek(fd,0,0);b=bytearray()
    while len(b)<=LIMIT:
        t=os.read(fd,1<<20)
        if not t:break
        b.extend(t)
    req(len(b)<=LIMIT and len(b)==s.st_size and stable(s)==stable(os.fstat(fd)),'read changed')
    return bytes(b),s
def named(d,n,s):req(stable(os.stat(n,dir_fd=d,follow_symlinks=False))==stable(s),'named file changed')
def image(b,s):
    return dict(Identity=identity(s),Size=len(b),Sum=list(hashlib.sha256(b).digest()),Executable=bool(s.st_mode&0o111),Symlink=False,DirectoryLink=False,Modified=s.st_mtime_ns)
def metadata(s):
    return dict(mode=stat.S_IMODE(s.st_mode),uid=s.st_uid,gid=s.st_gid,mtime_ns=s.st_mtime_ns,size=s.st_size,identity=identity(s))
def raw(d,n):
    fd=open_regular(d,n)
    try:
        b,s=reading(fd);named(d,n,s);return b
    finally:os.close(fd)
def ren(d,a,b):
    if libc.renameat2(d,a.encode(),d,b.encode(),1)!=0: raise OSError(ctypes.get_errno(),'renameat2 no-replace')
def fullpath(root):
    return Path(root).absolute()
def compact(root,archive,*,fault=lambda _:None):
    """Only caller-created disposable fixture. Caller explicitly invokes.
    All cooperating writers must honor native worktree.guard/write.guard.
    This changes only a completed archive's redundant *backup*, never OLD.
    """
    req(re.fullmatch(r'worktree-completed-[0-9a-f]{32}',archive),'not completed archive')
    root=fullpath(root)
    # Scope proof: direct, ordinary private fixture, no symlink directory path.
    req(root.resolve()==root,'root aliases forbidden')
    rootfd=os.open(root,DIR);fds=[rootfd]
    try:
        meta=os.open('.pebble',DIR,dir_fd=rootfd);fds.append(meta)
        req(stat.S_IMODE(os.fstat(meta).st_mode)&0o077==0,'non-private metadata')
        # Do not create missing guards or mutate unrelated metadata.
        for n in ('worktree.guard','write.guard'):
            g=open_regular(meta,n);fds.append(g);fcntl.flock(g,fcntl.LOCK_EX|fcntl.LOCK_NB)
        def pin():
            req(identity(os.stat(root,follow_symlinks=False))==identity(os.fstat(rootfd)),'root replaced')
            req(identity(os.stat('.pebble',dir_fd=rootfd,follow_symlinks=False))==identity(os.fstat(meta)),'metadata replaced')
            for n,g in zip(('worktree.guard','write.guard'),fds[2:4]):
                req(identity(os.stat(n,dir_fd=meta,follow_symlinks=False))==identity(os.fstat(g)),'guard replaced')
            req(not {'worktree.lock','worktree-journal'} & ls(meta),'active worktree transaction')
            req(identity(os.stat(archive,dir_fd=meta,follow_symlinks=False))==identity(os.fstat(d)),'archive replaced')
        d=os.open(archive,DIR,dir_fd=meta);fds.append(d)
        req(stat.S_IMODE(os.fstat(d).st_mode)&0o077==0,'non-private archive')
        pin()
        entries=ls(d)
        req(entries <= {BEFORE,OLD,RECEIPT,PENDING,'intent.json',TICKET},'unknown archive entry')
        intent_raw=raw(d,'intent.json');j=envelope(intent_raw,4)
        req(j['Kind']=='restore' and j['RootIdentity']==identity(os.fstat(rootfd)) and j['BeforeID']==j['AfterID'] and j['BeforeHead']==j['AfterHead'] and len(j['Files'])==1,'unsupported completed intent')
        f=j['Files'][0]
        req(f['Path']==j['RestorePath'] and f['Keep'] is False and f['Original'] and f['Backup'] and f['Target'],'unsupported image kind')
        req(not any(f[k]['Symlink'] or f[k]['DirectoryLink'] for k in ('Original','Backup','Target')),'link unsupported')
        t=envelope(raw(d,TICKET),3)
        req(t==dict(IntentSHA256=sha(ser(j)),Stage='install',Index=0,Identity=f['Target']['Identity']),'ticket mismatch')
        old=open_regular(d,OLD);fds.append(old)
        data,ost=reading(old);named(d,OLD,ost)
        req(image(data,ost)==f['Original'],'old image mismatch')
        req(not os.listxattr(old),'old xattrs unsupported')
        os.fsync(old);os.fsync(d)
        req(not (BEFORE in entries and PENDING in entries),'ambiguous backup state')
        source=BEFORE if BEFORE in entries else PENDING if PENDING in entries else None
        receipt=None
        if RECEIPT in entries:
            receipt=envelope(raw(d,RECEIPT),1)
            req(receipt['intent_sha256']==sha(intent_raw) and receipt['retained']==metadata(ost) and receipt['content_sha256']==sha(data) and receipt['archive']==archive and receipt['backup']['identity']==f['Backup']['Identity'],'recipe mismatch')
        if source is None:
            req(receipt is not None,'backup missing without durable recipe')
            pin();named(d,OLD,ost);return {'already_compacted':True,'retained_bytes':len(data)}
        bfd=open_regular(d,source);fds.append(bfd)
        backup,bst=reading(bfd);named(d,source,bst)
        req(image(backup,bst)==f['Backup'] and data==backup and identity(bst)!=identity(ost) and not os.listxattr(bfd),'backup differs or unsupported')
        req(bst.st_uid==os.geteuid() and bst.st_gid==os.getegid(),'non-reconstructible ownership')
        expected=dict(archive=archive,intent_sha256=sha(intent_raw),retained=metadata(ost),backup=metadata(bst),content_sha256=sha(data),policy='retain-original-inode; backup-bytes-reconstructible-from-old; dirty-unique-content-not-deleted')
        if receipt is None:
            req(source==BEFORE,'pending without durable recipe')
            encoded=ser(dict(Version=1,Intent=expected,SHA256=sha(ser(expected))))
            # Unpublished scratch failure refuses subsequent calls safely.
            fd=os.open(RECEIPT,os.O_WRONLY|os.O_CREAT|os.O_EXCL|NOFOLLOW,0o600,dir_fd=d)
            try:
                with os.fdopen(fd,'wb',closefd=False) as w:w.write(encoded);w.flush()
                os.fsync(fd)
            finally:os.close(fd)
            os.fsync(d)
            fault('recipe-durable')
        else:req(receipt==expected,'recipe metadata mismatch')
        def verify(n):
            pin()
            req(raw(d,'intent.json')==intent_raw,'intent modified')
            req(envelope(raw(d,RECEIPT),1)==expected,'recipe modified')
            fresh,os2=reading(old);req(fresh==data and stable(os2)==stable(ost),'old modified')
            named(d,OLD,ost)
            b,bs=reading(bfd);req(b==data and identity(bs)==identity(bst),'backup modified')
            named(d,n,bs)
            return bs
        verify(source)
        if source==BEFORE:
            ren(d,BEFORE,PENDING);os.fsync(d)
            fault('backup-quarantined')
        fault('before-unlink')
        verify(PENDING)
        # Cooperating namespace only: no portable conditional unlink syscall.
        # Quarantine private reserved name, then revalidate full bytes + inode.
        os.unlink(PENDING,dir_fd=d);os.fsync(d)
        fault('backup-unlinked')
        pin();named(d,OLD,ost)
        return {'reclaimed_logical_bytes':len(backup),'reclaimed_allocated_bytes':bst.st_blocks*512,'retained_bytes':len(data),'preimage_retained_without_graph_redundancy_claim':True}
    finally:
        for fd in reversed(fds):os.close(fd)
