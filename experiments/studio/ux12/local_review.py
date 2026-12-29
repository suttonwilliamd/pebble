"""Explicit owner-local, quiescent repository review. No repo switch/API roots.
This is not a multi-user server or an adversarial filesystem sandbox.
"""
import hashlib, os, re, stat
from pathlib import Path
import adapter as a, conflict, structured as st, native_resolution as nr, candidate_oracle as co, candidate_file as cf

MAX_PATHS=1024; MAX_METADATA_ENTRIES=50000; MAX_METADATA_DEPTH=32; MAX_RECIPE=64
HEADER_KEYS=("base","left","right","base_tree","left_tree","right_tree","total","conflicts","namespace_conflicts","unchanged","collision_groups")
FACT_KEYS=("path","decision","base","left","right","candidate")

def check_directory(path):
    pin=a.directory_pin(path)
    a.require(not pin[3]&0o022,"unsafe_fixture","Local root/metadata directory is group- or other-writable.")
    return pin

def metadata_shape(root):
    """Reject metadata aliases, special files and writable foreign ownership.
    Native independently verifies exact object graph; this check is not a lock.
    Do not traverse working tree paths, which are not read by these commands.
    """
    meta=root/".pebble"; count=0; stack=[(meta,0)]
    try:
        while stack:
            p,depth=stack.pop();a.require(depth<=MAX_METADATA_DEPTH,"unsafe_fixture","Local metadata depth limit exceeded.")
            check_directory(p)
            with os.scandir(p) as entries:
                for e in entries:
                    count+=1;a.require(count<=MAX_METADATA_ENTRIES,"unsafe_fixture","Local metadata count limit exceeded.")
                    s=e.stat(follow_symlinks=False)
                    a.require(s.st_uid==os.getuid() and not s.st_mode&0o022,"unsafe_fixture","Local metadata ownership or mode is unsupported.")
                    if stat.S_ISDIR(s.st_mode):stack.append((Path(e.path),depth+1))
                    else:a.require(stat.S_ISREG(s.st_mode) and s.st_nlink==1,"unsafe_fixture","Metadata links and special files are unsupported.")
    except OSError:raise a.AdapterError("unsafe_fixture","Local metadata is unavailable or changed.") from None

class LocalReview:
    local_mode=True
    def __init__(self,root,base,left,right,runner=a.bounded_process,bundle=None):
        # Only explicit canonical absolute owner-local root; no path coming from HTTP.
        a.require(isinstance(root,str) and root==str(Path(root)) and Path(root).is_absolute() and root!="/","unsafe_fixture","Use a canonical absolute local repository directory.")
        self.repo=Path(root);self.triple=(base,left,right)
        for rev in self.triple:a.typed_id(rev,True)
        self.bin=Path(bundle) if bundle is not None else a.BUNDLE_SOURCE
        self.helper=self.bin/"pebble-reconcile-preview";self.runner=runner
        self.dirs={p:check_directory(p) for p in (self.repo,self.repo/".pebble",self.repo/".pebble"/"objects",self.repo/".pebble"/"refs",self.bin)}
        _,self.helper_pin=a.read_pinned_file(self.helper,4*a.STDOUT_LIMIT,True,a.BUNDLE_EXPECTED["pebble-reconcile-preview"])
        # No HOME or config directory inside repo; no child write API.
        self.env=a.safe_env(Path("/nonexistent"))
        self.header,self.entries=self.collect()
        self.by_path={e["path"]:e for e in self.entries}
    def pincheck(self):
        for p,pin in self.dirs.items():a.require(check_directory(p)==pin,"unsafe_fixture","Pinned local directory identity changed; restart review.")
        metadata_shape(self.repo)
        _,pin=a.read_pinned_file(self.helper,4*a.STDOUT_LIMIT,True,a.BUNDLE_EXPECTED["pebble-reconcile-preview"])
        a.require(pin==self.helper_pin,"bundle_pin","Pinned native reader changed; restart review.")
    def exact(self,base,left,right):
        for rev in (base,left,right):a.typed_id(rev,True)
        a.require((base,left,right)==self.triple,"invalid_request","Only the exact startup revision triple is available; restart to change it.")
    def run(self,verb,*args):
        a.require(verb in ("inspect-page","preview-resolution-file-inline"),"internal_error","Unsupported local command.")
        self.pincheck()
        try:out,err=self.runner([str(self.helper),verb,str(self.repo),*self.triple,*args],self.repo,self.env)
        finally:self.pincheck()
        a.require(not err,"invalid_output","Native reader emitted stderr; no successful output.");return out
    def page(self,start,limit):
        try:
            n=st.number(start,MAX_PATHS);cap=st.number(limit,64);st.need(cap>=1)
        except st.Invalid:raise a.AdapterError("invalid_request","Invalid bounded review page.") from None
        try:d=conflict.parse(self.run("inspect-page",start,limit),*self.triple,n,cap)
        except st.Invalid:raise a.AdapterError("invalid_output","Malformed native reconciliation page.") from None
        a.require(d["total"]<=MAX_PATHS,"invalid_request","This local review supports up to 1,024 union paths; narrow the history or use native CLI.")
        return d
    def collect(self):
        h=None;entries=[];start=0;used=0
        while start is not None:
            page=self.page(str(start),"64");head={k:page[k] for k in HEADER_KEYS}
            a.require(h is None or head==h,"fixture_changed","Exact native page identities differ; restart review.");h=head
            for raw in page["entries"]:
                e={k:raw[k] for k in FACT_KEYS};path=e["path"]
                a.require(not entries or entries[-1]["path"].encode()<path.encode(),"invalid_output","Native path order or duplicate differs.")
                used+=len(nr.canonical(e));a.require(used<=8*1024*1024,"output_limit","Native fact cap exceeded.");entries.append(e)
            start=page["next"]
        a.require(len(entries)==h["total"] and all(sum(e["decision"]==d for e in entries)==h[k] for d,k in (("conflict","conflicts"),("namespace-conflict","namespace_conflicts"),("unchanged","unchanged"))),"invalid_output","Native summarization differs from complete pages.")
        return h,entries
    def metadata(self):
        self.pincheck()
        return {"mode":"local-review","scope":"Explicit owner-local quiescent Pebble repository, exact startup triple; read-only review only", "source_revision":a.SOURCE_REVISION,"helper_sha256":a.BUNDLE_EXPECTED["pebble-reconcile-preview"],"reconciliation_fixture":dict(zip(("base","left","right"),self.triple)),"unsupported":["live HEAD, history or worktree browsing","remote service/authenticated users","merge/checkout/publish","nonportable names and unsupported paths/modes","candidate text beyond 64 KiB, binary or links"],"verification_scope":"Native verifies exact revision closures and path facts; no independent full-store audit or persistent writer lock."}
    def conflict_page(self,base,left,right,start,limit):
        self.exact(base,left,right);d=self.page(start,limit)
        current={k:d[k] for k in HEADER_KEYS};facts=[{k:x[k] for k in FACT_KEYS} for x in d["entries"]]
        a.require(current==self.header and facts==self.entries[d["start"]:d["start"]+d["count"]],"fixture_changed","Pinned exact facts changed; restart review.")
        for e in d["entries"]:e["fixture_binary_example"]=False
        return d
    def candidate_file(self,base,left,right,recipe,path):
        self.exact(base,left,right)
        # Recipe indexes only the verified ordered unresolved facts; no plan body or path read outside candidate membership.
        h,entries=self.collect();a.require((h,entries)==(self.header,self.entries),"fixture_changed","Pinned exact facts changed; restart review.")
        try:
            raw,c,selected=plan_for(h,entries,recipe,path)
        except (st.Invalid,AssertionError,ValueError,StopIteration):raise a.AdapterError("invalid_request","Complete matching recipe and exact supported candidate path required (native inline plan limit 8 KiB).") from None
        a.require(selected["mode"]<=1 and int(selected["length"])<=cf.TEXT_LIMIT,"invalid_request","Unsupported link or oversized text candidate.")
        out=self.run("preview-resolution-file-inline",raw.decode("ascii"),path)
        try:return cf.parse(out,base,left,right,path,c,selected)
        except st.Invalid:raise a.AdapterError("invalid_output","Native candidate byte or identity proof differs.") from None

def plan_for(h,entries,recipe,path):
    unresolved=[e for e in entries if e["decision"] in ("conflict","namespace-conflict")]
    st.need(len(unresolved)<=MAX_RECIPE and (recipe=="none" if not unresolved else isinstance(recipe,str) and len(recipe)==len(unresolved) and re.fullmatch("[blrd]+",recipe)))
    choices={e["path"]:{"b":"base","l":"left","r":"right","d":"delete"}[k] for e,k in zip(unresolved,recipe)}
    st.need(all(choices[e["path"]]=="delete" or e[choices[e["path"]]] is not None for e in unresolved))
    st.need(isinstance(path,str) and 0<len(path)<=200 and any(e["path"]==path for e in entries))
    raw=nr.artifact_from_facts(h,entries,choices);st.need(len(raw)<=8192)
    c,_=co.candidate(raw,h,entries);selected=next(x["chosen"] for x in c["entries"] if x["path"]==path);st.need(selected is not None)
    return raw,c,selected
