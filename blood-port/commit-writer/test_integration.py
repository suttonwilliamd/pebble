#!/usr/bin/env python3
"""Guarded staged commit with raw prepublished intent; synthetic fixtures only."""
import argparse,pathlib,subprocess,tempfile,hashlib,struct,os,stat,sys,shutil
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent.parent/"durability"))
from test_integration import run,id_of,link,leaf,envelope,txt,await_paused
A=b"staged A\0\xff\n";B=b"working B\x00";C=b"untracked C\xff"
A2=b"next staged A\x00\xff";B2=b"next working B"
FIELDS=["A Author","author@example.invalid","A Committer","commit@example.invalid","-12","345678901","+0530","fixed initial message"]
FIELDS2=[*FIELDS[:4],"17","987654321","-0000","fixed next message"]
NEUTRAL=b"pebble-index 1\nempty\n"
def check(rc,code=0,desc=""):
    assert rc.returncode==code,(desc,rc.returncode,rc.stdout,rc.stderr)
def batch(wire):return b"PBBATCH\0"+struct.pack(">I",1)+link(wire)+struct.pack(">Q",len(wire))+wire
def ref_file(repo,head="heads/main"):
    return repo/".pebble"/"refs"/(hashlib.sha256(head.encode()).hexdigest()+".ref")
def idx(repo):return repo/".pebble"/"index"
def physical(repo):
    return {p.name:(p.stat().st_ino,p.read_bytes()) for p in (repo/".pebble").glob("pack-*")}
def main():
    p=argparse.ArgumentParser()
    for name in ("blood","go","reader","init","add","intent","append","oracle"):p.add_argument("--"+name,type=pathlib.Path,required=True)
    a=p.parse_args()
    blood,go,reader,init,add,intent,append,oracle=[getattr(a,k).resolve() for k in ("blood","go","reader","init","add","intent","append","oracle")]
    count=0
    with tempfile.TemporaryDirectory(prefix="pebble-commit-writer-") as t:
        base=pathlib.Path(t)
        r0=base/"orig";r0.mkdir();check(run(init,"init",cwd=r0))
        (r0/"a").write_bytes(A);spool=base/"add-intent";spool.mkdir()
        check(run(add,"add",r0,spool,"--file","a"))
        staged=idx(r0).read_bytes()
        (r0/"a").write_bytes(B);(r0/"c").write_bytes(C)
        rc=run(intent,"wire",r0,*FIELDS);check(rc);wire=rc.stdout
        rc=run(intent,"prepared",r0,*FIELDS);check(rc);prepared=rc.stdout
        source=base/"commit-batch";source.write_bytes(batch(wire))
        def fresh(label,with_object=True,template=r0):
            nonlocal count
            count+=1;r=base/f"{count:02d}-{label}";shutil.copytree(template,r)
            if with_object and template==r0:check(run(append,"append",r,source))
            return r
        def commit(r,*flags,fields=FIELDS):return run(blood,"commit",r,*fields,*flags)
        def resume(r,*flags):return run(blood,"resume",r,*flags)
        def good(r,expected=wire,content=A,work=B,neutral=True):
            assert ref_file(r).read_bytes()==txt("heads/main")+link(expected)
            assert idx(r).read_bytes()==(NEUTRAL if neutral else prepared)
            assert (r/"a").read_bytes()==work and (r/"c").read_bytes()==C
            check(run(go,"fsck",cwd=r))
            rc=run(go,"show","HEAD","--","a",cwd=r);check(rc);assert rc.stdout==content,(rc.stdout,content)
            rc=run(go,"log",cwd=r);check(rc);assert id_of(expected).encode() in rc.stdout,rc.stdout
            rc=run(go,"status",cwd=r);check(rc);assert b" M a" in rc.stdout and b"?? c" in rc.stdout,rc.stdout
            rc=run(reader,"get-ref",r,"heads/main");check(rc);assert rc.stdout.strip().decode()==id_of(expected)
        r=fresh("complete");old=physical(r);rc=commit(r);check(rc);good(r)
        assert physical(r)==old and rc.stdout.startswith(f"OK mode=new commit={id_of(wire)}".encode()),rc.stdout
        check(commit(r),1);check(resume(r),1);good(r)
        # Real native add + commit second revision with parent and staged vs
        # working distinction, actual Go readers prove both historical bytes.
        (r/"a").write_bytes(A2);spool=base/"add-next";spool.mkdir();check(run(add,"add",r,spool,"--file","a"))
        (r/"a").write_bytes(B2)
        rc=run(intent,"wire",r,*FIELDS2);check(rc);wire2=rc.stdout
        source2=base/"commit-batch-2";source2.write_bytes(batch(wire2));check(run(append,"append",r,source2))
        old=physical(r);check(commit(r,fields=FIELDS2));good(r,wire2,A2,B2)
        assert physical(r)==old
        rc=run(go,"show",id_of(wire),"--","a",cwd=r);check(rc);assert rc.stdout==A
        # No prepublished object: no index/ref mutation.
        r=fresh("missing-object",False);check(commit(r),1);assert idx(r).read_bytes()==staged and not ref_file(r).exists()
        r=fresh("divergent");f=list(FIELDS);f[-1]+=" different";check(commit(r,fields=f),1);assert idx(r).read_bytes()==staged
        # Stage before any ref publication.
        for stage in ["worktree-locked","writer-locked","old-file-sync","packs-barrier","commit-publish","prepare-write","prepare-sync","prepare-close","prepare-before"]:
            r=fresh(stage);old=physical(r)
            check(commit(r,f"--fail={stage}"),1,stage)
            assert idx(r).read_bytes()==staged and not ref_file(r).exists()
            assert physical(r)==old
        # Exact prepared journal, branch absent. Retry same intent or explicit resume.
        for stage in ["prepare-visible","prepare-durable","commit-prepared","ref-write","ref-sync","ref-close","ref-before"]:
            r=fresh(stage);old=physical(r)
            rc=commit(r,f"--fail={stage}");check(rc,3,stage)
            assert b"uncertain=true" in rc.stderr and idx(r).read_bytes()==prepared and not ref_file(r).exists()
            rc=run(go,"status",cwd=r);check(rc);assert b"A" in rc.stdout
            assert physical(r)==old
            f=list(FIELDS);f[-1]+=" different";check(commit(r,fields=f),1)
            check(resume(r));good(r)
        # Branch complete, index either prepared/consumed or already neutral.
        for stage in ["ref-visible","ref-durable","commit-published","cleanup-write","cleanup-sync","cleanup-close","cleanup-before","cleanup-visible","cleanup-durable","release"]:
            r=fresh(stage);old=physical(r);rc=commit(r,f"--fail={stage}");check(rc,3,stage)
            neutral=stage in ("cleanup-visible","cleanup-durable","release")
            good(r,neutral=neutral)
            assert physical(r)==old
            if not neutral:
                rc=resume(r);check(rc);assert b"mode=consumed" in rc.stdout
            else:check(resume(r),1)
            good(r);check(commit(r),1)
        # Go lower-level locks excluded while commit keeps both ordered guards.
        r=fresh("competition")
        proc=subprocess.Popen([blood,"commit",r,*FIELDS,"--pause=commit-prepared"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        try:
            await_paused(proc,"commit-prepared")
            check(commit(r),1)
            check(run(go,"add","a",cwd=r),1)
            check(run(go,"commit","-m","blocked",cwd=r),1)
            proc.communicate(b"x",timeout=5);assert proc.returncode==0
            good(r)
        finally:
            if proc.poll() is None:proc.kill();proc.wait()
        # Process interruptions at all three consequential publication phases.
        for stage,expected_index,expected_ref in [("prepare-before",staged,False),("commit-prepared",prepared,False),("ref-visible",prepared,True),("commit-published",prepared,True),("cleanup-visible",NEUTRAL,True)]:
            r=fresh("kill-"+stage)
            proc=subprocess.Popen([blood,"commit",r,*FIELDS,f"--pause={stage}"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            try:
                await_paused(proc,stage);proc.kill();proc.communicate(timeout=5)
                assert idx(r).read_bytes()==expected_index and ref_file(r).exists()==expected_ref
                if expected_index==staged:check(commit(r))
                elif expected_index==prepared:check(resume(r))
                else:check(resume(r),1)
                good(r)
            finally:
                if proc.poll() is None:proc.kill();proc.wait()
        # Go recovery interoperability: a Go commit can consume a Blood
        # prepared but unpublished state, preserving A rather than B.
        r=fresh("go-retry-blood-prepared")
        check(commit(r,"--fail=commit-prepared"),3)
        env={**os.environ,"PEBBLE_AUTHOR":"Go retry","PEBBLE_EMAIL":"go@example.invalid"}
        rc=subprocess.run([str(go),"commit","-m","Go retry"],cwd=r,env=env,capture_output=True)
        check(rc)
        assert idx(r).read_bytes()==NEUTRAL
        rc=run(go,"show","HEAD","--","a",cwd=r);check(rc);assert rc.stdout==A
        assert (r/"a").read_bytes()==B and (r/"c").read_bytes()==C
        check(run(go,"fsck",cwd=r))
        # Go sees consumed Blood Next and refuses duplicate logical commit.
        r=fresh("go-consumed")
        check(commit(r,"--fail=commit-published"),3)
        rc=subprocess.run([str(go),"commit","-m","must not duplicate"],cwd=r,env=env,capture_output=True)
        assert rc.returncode!=0,(rc.stdout,rc.stderr)
        good(r,neutral=False);check(resume(r));good(r)
        # Actual pinned Go store emits prepared and consumed metadata
        # (including its physical pack reaffirmation). Blood exact-resumes
        # each cross-version state without rebuilding an intent.
        summary=dict(line.split("=",1) for line in run(intent,"plan",r0,*FIELDS).stdout.decode().splitlines())
        for mode in ("prepared","consumed"):
            r=fresh("go-produced-"+mode)
            check(run(oracle,r,summary["head"],summary["base"],summary["tree"],summary["next"],mode))
            assert idx(r).read_bytes()==prepared
            assert ref_file(r).exists()==(mode=="consumed")
            old=physical(r);rc=resume(r);check(rc)
            assert physical(r)==old
            assert ("mode=resume" if mode=="prepared" else "mode=consumed").encode() in rc.stdout
            good(r);check(commit(r),1)
        # External non-cooperating metadata changes at seam preserve foreign
        # bytes and do not publish branch, then fail closed on stale intent.
        r=fresh("foreign-index")
        proc=subprocess.Popen([blood,"commit",r,*FIELDS,"--pause=prepare-before"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        try:
            await_paused(proc,"prepare-before");idx(r).write_bytes(NEUTRAL)
            proc.communicate(b"x",timeout=5);assert proc.returncode==1
            assert idx(r).read_bytes()==NEUTRAL and not ref_file(r).exists()
        finally:
            if proc.poll() is None:proc.kill();proc.wait()
        r=fresh("foreign-pack")
        proc=subprocess.Popen([blood,"commit",r,*FIELDS,"--pause=ref-before"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        try:
            await_paused(proc,"ref-before");next((r/".pebble").glob("pack-*.pack")).write_bytes(b"foreign")
            proc.communicate(b"x",timeout=5);assert proc.returncode==3
            assert idx(r).read_bytes()==prepared and not ref_file(r).exists()
        finally:
            if proc.poll() is None:proc.kill();proc.wait()
    print(f"PASS: {count} disposable guarded commit transactions; native add + commit and Go recovery, exact prepared/ref/cleanup seams")
if __name__=="__main__":main()
