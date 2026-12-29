"""Scoped Pebble Blood read-only fixture adapter. No write command API."""
from __future__ import annotations
import hashlib, json, os, re, selectors, signal, stat, subprocess, time
from pathlib import Path
from fixture_data import FIXTURE_PATHS,expected_at
import structured
import review
import conflict
import reconcile_fixture
import candidate_file

HERE = Path(__file__).absolute().parent
RUNTIME = HERE / "runtime"
BUNDLE_SOURCE = HERE / "verified-bundle"
SOURCE_REVISION = "ux10-default-source-manifest-sha256:8749c2b270d2ec73b497abbed09d88efcbe5faba32b78559ebe1ff534763eb81"
SCHEMA = "pebble-studio-fixture-v1"
# Exact SHA list pinned from qualified Blood default bundle. Do not accept arbitrary CLI binaries.
BUNDLE_EXPECTED = {
    "pebble-reconcile-preview":"84692ef74e6eeefc82c40c463f60e53b1a23529289fa2fbffd200e24f999ff8a",
    "pebble-blood":"9b8bbf2f3c3f7dfefb4c805d96577cca0d3ee6b8646cbc56fb20a720a1018c29",
    "pebble-diff-log":"42c05ff500e57d000a5059dbbc3711ae9e561b81d7b598d74b5e4d83ce0fab22",
    "pebble-guardedcheckout":"70947cad722fbe5e26ccc3e762a9a19baf4d3bd8a17f744192c506fa2d422c59",
    "pebble-inspect":"6ab6a39368b5d50c2ea726f7445a5ae2d8928d679ca0042247d5ed67f5b448a0",
    "pebble-native-add":"004616cc93b8ae2645a2d06145bf21b869f17894429666824850b3a37a0b610e",
    "pebble-native-commit":"6f5b62858dec18c8121216bc7dd15f088f47e8b9dcdc2c1a1f2533c8372aad68",
    "pebble-nestedrestore":"7e6328bdfe4edb9954a37f9a80f7cfc2fb974cde8dad73d1b0e7b7940319b3da",
    "pebble-packedref":"877f661141903517a13e20c9de237b0a51c2686146e560885f8e82fc9b7851a9",
    "pebble-repo":"33cc7061a64092dcca08f6758c2e14cb8aa4eb4da93e011f3ef29f56093d8b60",
    "pebble-singlerestore":"8a5a57ab3bb00e85b8b966ca541ef85b3863bd6e49a11912c74e8b85ad17d29a",
    "pv2-codec":"b11e68f24bf30676a71a261a73c4f3e5f8839230a8b061e78455829233aca625",
}
STRUCTURED_BUNDLE_QUALIFIED = True # UX10 exact native helper rebuilt and pinned
ROUTED = {"review-page":"pv2-codec","commit-meta":"pv2-codec","tree-page":"pv2-codec","head":"pv2-codec", "list-refs":"pv2-codec", "history":"pv2-codec",
          "resolve":"pv2-codec", "log":"pebble-diff-log", "diff":"pebble-diff-log", "show":"pebble-inspect"}
FIXTURE_ID = re.compile(r"[a-f0-9]{32}\Z")
TYPED_ID = re.compile(r"pv2:(chunk|manifest-page|manifest|tree|commit|tag):sha256:[0-9a-f]{64}\Z")
HEX = re.compile(r"[a-f0-9]{64}\Z")
# Adapter intentionally narrows accepted fixture names below native generality.
COMPONENT = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,100}\Z")
STDOUT_LIMIT = 1024 * 1024
STDERR_LIMIT = 16 * 1024
COMMAND_TIMEOUT = 12.0
HISTORY_LIMIT = 64
MANIFEST_LIMIT = 64 * 1024

class AdapterError(Exception):
    def __init__(self, code, message):
        super().__init__(message); self.code=code; self.message=message

def require(cond, code, msg):
    if not cond: raise AdapterError(code,msg)

def typed_id(value, commit_only=False):
    require(isinstance(value,str) and TYPED_ID.fullmatch(value) and
            (not commit_only or value.startswith("pv2:commit:sha256:")), "invalid_revision", "Expected canonical typed object ID.")
    return value

def safe_leaf(value):
    require(isinstance(value,str) and 0<len(value)<=200, "invalid_path", "Expected a known fixture leaf.")
    pieces=value.split("/")
    require(all(COMPONENT.fullmatch(part) and part.lower() not in {".git",".pebble"} for part in pieces),
            "invalid_path", "Expected a known fixture leaf.")
    require(value in FIXTURE_PATHS, "invalid_path", "Leaf is not in the fixed fixture allowlist.")
    return value

def ref_name(value):
    parts=value.split("/")
    require(len(parts)>1 and parts[0] in ("heads","tags") and len(value)<=256 and
            all(COMPONENT.fullmatch(p) and not p.endswith(".") for p in parts[1:]),
            "invalid_output", "Native ref name is outside this fixture adapter's supported grammar.")
    return value

def decode_lines(data, allow_empty=False):
    if allow_empty and data==b"":return []
    require(isinstance(data,bytes) and data.endswith(b"\n") and b"\r" not in data and b"\0" not in data,
            "invalid_output","Native machine output lacks canonical line boundaries.")
    try: lines=data[:-1].decode("ascii","strict").split("\n")
    except UnicodeError:raise AdapterError("invalid_output","Native machine output is outside supported ASCII grammar.") from None
    require(all(lines),"invalid_output","Native machine output contains an empty row.")
    return lines

def parse_head(data):
    lines=decode_lines(data)
    require(len(lines)==1 and lines[0].count("\t")==1,"invalid_output","Unexpected native HEAD output.")
    name,target=lines[0].split("\t")
    require(ref_name(name).startswith("heads/"),"invalid_output","HEAD must be a symbolic branch.")
    if target=="unborn":
        require(name=="heads/main","invalid_output","Only unborn heads/main is supported.")
        return {"branch":name,"commit":None,"state":"unborn"}
    return {"branch":name,"commit":typed_id(target,True),"state":"committed"}

def parse_refs(data):
    lines=decode_lines(data,allow_empty=True); rows=[]
    require(len(lines)<=128,"invalid_output","Fixture ref count exceeds adapter bound.")
    for line in lines:
        require(line.count("\t")==1,"invalid_output","Unexpected native ref row.")
        name,identifier=line.split("\t")
        rows.append({"name":ref_name(name),"object_id":typed_id(identifier,name.startswith("heads/"))})
    names=[r["name"] for r in rows]
    require(names==sorted(names) and len(names)==len(set(names)) and len({n.lower() for n in names})==len(names),
            "invalid_output","Native references are not unique and sorted.")
    return rows

def parse_history(data):
    lines=decode_lines(data,allow_empty=True)
    require(len(lines)<=HISTORY_LIMIT and len(lines)==len(set(lines)),"invalid_output","Unexpected or oversized history output.")
    return [typed_id(x,True) for x in lines]

def parse_resolve(data):
    lines=decode_lines(data)
    require(len(lines)==1,"invalid_output","Expected a single resolved commit.")
    return typed_id(lines[0],True)

def opaque_text(data, kind, revision=None):
    """Do not parse arbitrary author/message/path or line semantics from human output."""
    require(len(data)<=STDOUT_LIMIT,"output_limit","Native output exceeds adapter bound.")
    try: value=data.decode("utf-8","strict")
    except UnicodeError:raise AdapterError("invalid_output","Native human output is not UTF-8.") from None
    require("\0" not in value,"invalid_output","Native human output contains NUL.")
    if kind in ("log","show-commit"):
        require(value.startswith(f"commit {typed_id(revision,True)}\n"), "invalid_output","Native human output did not start with the requested commit.")
    elif kind=="diff":
        require(not value or value.startswith("diff --pebble "), "invalid_output","Unexpected native diff header.")
    else:raise AdapterError("invalid_output","Unexpected opaque output kind.")
    return {"format":"native-human-text","text":value,"byte_length":len(data),"sha256":hashlib.sha256(data).hexdigest()}

def raw_leaf(data):
    require(len(data)<=STDOUT_LIMIT,"output_limit","Stored leaf output exceeds adapter bound.")
    out={"format":"native-stored-leaf-bytes","byte_length":len(data),"sha256":hashlib.sha256(data).hexdigest()}
    try: text=data.decode("utf-8","strict")
    except UnicodeError:text=None
    if text is not None and all(ord(c)>=32 or c in "\r\n\t" for c in text) and "\x7f" not in text:
        out.update({"representation":"utf8-text","text":text})
    else:out.update({"representation":"binary-or-non-display-text","prefix_hex":data[:32].hex(),"prefix_bytes":min(32,len(data))})
    return out

def directory_pin(path, private=False):
    require(path.is_absolute(),"unsafe_fixture","Expected absolute generated fixture path.")
    try:
        require(path.resolve(strict=True)==path,"unsafe_fixture","Symlink or alias in fixture path.")
        st=path.lstat()
    except OSError:raise AdapterError("unsafe_fixture","Required fixture directory unavailable.") from None
    require(stat.S_ISDIR(st.st_mode) and st.st_uid==os.getuid(),"unsafe_fixture","Unexpected generated directory owner or type.")
    if private: require(stat.S_IMODE(st.st_mode)==0o700,"unsafe_fixture","Fixture container must be owner-private (0700).")
    return (st.st_dev,st.st_ino,st.st_uid,stat.S_IMODE(st.st_mode))

def read_pinned_file(path, limit, executable=False, expected_sha=None):
    """No-follow bounded local file read/hash; recheck the held inode and named identity."""
    try:
        require(path.resolve(strict=True)==path,"unsafe_fixture","Alias in pinned file path.")
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        with os.fdopen(fd,"rb") as f:
            before=os.fstat(f.fileno()); named=path.lstat()
            def fingerprint(st):return (st.st_dev,st.st_ino,st.st_uid,stat.S_IMODE(st.st_mode),st.st_nlink,st.st_size,st.st_mtime_ns,st.st_ctime_ns)
            require(stat.S_ISREG(before.st_mode) and before.st_uid==os.getuid() and before.st_nlink==1 and
                    fingerprint(before)==fingerprint(named) and before.st_size<=limit,
                    "unsafe_fixture","Pinned file changed, unexpected type/owner, or oversized.")
            if executable:
                require(bool(before.st_mode&stat.S_IXUSR) and not (before.st_mode&(stat.S_IWGRP|stat.S_IWOTH|stat.S_ISUID|stat.S_ISGID)),
                        "unsafe_fixture","Pinned executable permissions are unsafe.")
            data=f.read(limit+1)
            require(len(data)==before.st_size and fingerprint(before)==fingerprint(os.fstat(f.fileno())) and
                    fingerprint(before)==fingerprint(path.lstat()),"unsafe_fixture","Pinned file changed while reading.")
    except OSError:raise AdapterError("unsafe_fixture","Pinned file unavailable.") from None
    digest=hashlib.sha256(data).hexdigest()
    if expected_sha is not None:
        require(digest==expected_sha,"bundle_pin","Qualified bundle SHA-256 mismatch.")
    return data,fingerprint(before)

def bounded_process(argv,cwd,env,timeout=COMMAND_TIMEOUT,stdout_limit=STDOUT_LIMIT,stderr_limit=STDERR_LIMIT):
    """Drain both pipes with caps and deadline; kill isolated process group on any failure."""
    require(all(isinstance(a,str) for a in argv) and os.path.isabs(argv[0]),"internal_error","Invalid executable invocation.")
    started=time.monotonic()
    try:p=subprocess.Popen(argv,cwd=cwd,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                           start_new_session=True,shell=False,close_fds=True)
    except OSError:raise AdapterError("native_unavailable","Qualified native executable could not start.") from None
    outputs={"stdout":bytearray(),"stderr":bytearray()};limits={"stdout":stdout_limit,"stderr":stderr_limit}
    success=False
    try:
        with selectors.DefaultSelector() as sel:
            for name,pipe in (("stdout",p.stdout),("stderr",p.stderr)):
                os.set_blocking(pipe.fileno(),False);sel.register(pipe,selectors.EVENT_READ,name)
            deadline=started+timeout
            while sel.get_map():
                remaining=deadline-time.monotonic()
                if remaining<=0:raise AdapterError("native_timeout","Native read exceeded adapter time limit.")
                events=sel.select(remaining)
                if not events:raise AdapterError("native_timeout","Native read exceeded adapter time limit.")
                for key,_ in events:
                    try:data=os.read(key.fileobj.fileno(),65536)
                    except BlockingIOError:continue
                    if not data:sel.unregister(key.fileobj);continue
                    buf=outputs[key.data]
                    if len(buf)+len(data)>limits[key.data]:
                        raise AdapterError("output_limit","Native read exceeded adapter output limit.")
                    buf.extend(data)
            remaining=deadline-time.monotonic()
            if remaining<=0:raise AdapterError("native_timeout","Native read exceeded adapter time limit.")
            try:code=p.wait(timeout=remaining)
            except subprocess.TimeoutExpired:raise AdapterError("native_timeout","Native read exceeded adapter time limit.") from None
        require(code==0,"native_refused","Native CLI refused the requested operation.")
        success=True
        return bytes(outputs["stdout"]), bytes(outputs["stderr"])
    finally:
        if not success:
            try:os.killpg(p.pid,signal.SIGKILL)
            except ProcessLookupError:pass
            if p.poll() is None:p.wait(timeout=2)
        if p.stdout:p.stdout.close()
        if p.stderr:p.stderr.close()

def fixture_dir(identifier):
    require(isinstance(identifier,str) and FIXTURE_ID.fullmatch(identifier),"invalid_fixture","Expected generated fixture ID.")
    directory_pin(HERE)
    directory_pin(RUNTIME,private=True)
    base=RUNTIME/("fixture-"+identifier)
    directory_pin(base,private=True)
    require(base.parent==RUNTIME,"unsafe_fixture","Fixture root escaped expected parent.")
    return base

def validate_manifest(doc,identifier):
    require(isinstance(doc,dict) and set(doc)=={"schema","fixture_id","source_revision","bundle_sha256","head","history","paths","expected_leaves"},
            "invalid_fixture","Unexpected fixture manifest schema.")
    require(doc["schema"]==SCHEMA and doc["fixture_id"]==identifier and doc["source_revision"]==SOURCE_REVISION and doc["bundle_sha256"]==BUNDLE_EXPECTED,
            "invalid_fixture","Fixture manifest does not match pinned configuration.")
    ids=doc["history"]
    require(isinstance(ids,list) and len(ids)==2 and all(isinstance(i,str) for i in ids) and len(set(ids))==2,
            "invalid_fixture","Fixture must contain exactly two distinct commits.")
    for i in ids:typed_id(i,True)
    require(doc["head"]=={"branch":"heads/main","commit":ids[0],"state":"committed"} and doc["paths"]==list(FIXTURE_PATHS),
            "invalid_fixture","Fixture head or selection manifest mismatch.")
    leaves=doc["expected_leaves"]
    require(isinstance(leaves,dict) and set(leaves)==set(ids),"invalid_fixture","Fixture historical expectations missing.")
    for index,rev in enumerate(reversed(ids)):
        require(leaves[rev]==expected_at(index),"invalid_fixture","Fixture expectation does not match the fixed synthetic bytes.")
        require(isinstance(leaves[rev],dict) and set(leaves[rev])==set(FIXTURE_PATHS),
                "invalid_fixture","Fixture paths missing from historical expectations.")
        for path,meta in leaves[rev].items():
            safe_leaf(path)
            require(isinstance(meta,dict) and set(meta)=={"byte_length","sha256"} and type(meta["byte_length"]) is int and 0<=meta["byte_length"]<=STDOUT_LIMIT and
                    isinstance(meta["sha256"],str) and HEX.fullmatch(meta["sha256"]),"invalid_fixture","Invalid historical leaf expectation.")
    return doc

def safe_env(home):
    return {"PATH":"/usr/bin:/bin","HOME":str(home),"XDG_CONFIG_HOME":str(home),"LC_ALL":"C.UTF-8","LANG":"C.UTF-8","TZ":"UTC"}

def strict_object(pairs):
    out={}
    for key,value in pairs:
        require(key not in out,"invalid_fixture","Duplicate manifest member.")
        out[key]=value
    return out

class ReadOnlyFixture:
    """Owner-private, generated, quiescent fixture only. No arbitrary root or untrusted repos."""
    def __init__(self,identifier,runner=bounded_process):
        self.identifier=identifier;self.base=fixture_dir(identifier)
        self.repo=self.base/"repo";self.bin=self.base/"bin";self.home=self.base/"home"
        self._dirs={HERE:directory_pin(HERE),RUNTIME:directory_pin(RUNTIME,True),self.base:directory_pin(self.base,True),
                    self.repo:directory_pin(self.repo,True),self.bin:directory_pin(self.bin,True),self.home:directory_pin(self.home,True),
                    self.repo/".pebble":directory_pin(self.repo/".pebble")}
        self.reconcile_repo=self.base/"reconcile-repo"
        for path in (self.reconcile_repo,self.reconcile_repo/".pebble",self.reconcile_repo/".pebble"/"objects",self.reconcile_repo/".pebble"/"refs"):
            self._dirs[path]=directory_pin(path,True)
        self._manifest_path=self.base/"manifest.json"
        raw,self._manifest_pin=read_pinned_file(self._manifest_path,MANIFEST_LIMIT)
        try:self.manifest=validate_manifest(json.loads(raw,object_pairs_hook=strict_object),identifier)
        except (ValueError,TypeError,UnicodeError):raise AdapterError("invalid_fixture","Fixture manifest is malformed.") from None
        self._manifest_sha=hashlib.sha256(raw).hexdigest()
        self._binary_pins={}
        for name,expected in BUNDLE_EXPECTED.items():
            _,pin=read_pinned_file(self.bin/name,4*STDOUT_LIMIT,True,expected)
            self._binary_pins[name]=pin
        self._runner=runner
    def _pincheck(self,verb):
        for path,pin in self._dirs.items():
            require(directory_pin(path,path in (RUNTIME,self.base,self.repo,self.bin,self.home,self.reconcile_repo,self.reconcile_repo/".pebble",self.reconcile_repo/".pebble"/"objects",self.reconcile_repo/".pebble"/"refs"))==pin,
                    "unsafe_fixture","Generated fixture directory identity changed.")
        _,mp=read_pinned_file(self._manifest_path,MANIFEST_LIMIT,expected_sha=self._manifest_sha)
        require(mp==self._manifest_pin,"invalid_fixture","Fixture manifest changed.")
        for name in (("pebble-reconcile-preview",) if verb=="conflict-page" else ("pebble-blood",ROUTED[verb])):
            _,pin=read_pinned_file(self.bin/name,4*STDOUT_LIMIT,True,BUNDLE_EXPECTED[name])
            require(pin==self._binary_pins[name],"bundle_pin","Executable identity changed.")
    def _id(self,value):
        typed_id(value,True)
        require(value in self.manifest["history"],"unknown_revision","Revision is not in this generated fixture.")
        return value
    def _command(self,verb,args=()):
        require(verb in ROUTED,"internal_error","Unsupported read command.")
        require(STRUCTURED_BUNDLE_QUALIFIED,"bundle_pin","Structured native bundle has not been built and pinned.")
        # Every verb has a fixed argv grammar. No user command, shell, working
        # diff, branch syntax, revision expressions, arbitrary paths or flags.
        if verb in ("head","list-refs"):require(not args,"internal_error","Unexpected read arguments.")
        elif verb in ("history","log","resolve","commit-meta"):require(len(args)==1,"internal_error","Expected exact revision.");self._id(args[0])
        elif verb=="tree-page":
            require(len(args)==3,"internal_error","Expected exact revision and page.")
            self._id(args[0])
            try:
                structured.number(args[1],10000);limit=structured.number(args[2],64)
                require(limit>=1,"invalid_request","Page limit must be positive.")
            except structured.Invalid:raise AdapterError("invalid_request","Invalid page.") from None
        elif verb=="review-page":
            require(len(args)==4,"internal_error","Expected immutable pair and page.")
            self._id(args[0]);self._id(args[1])
            try:
                structured.number(args[2],review.MAX_PATHS);limit=structured.number(args[3],64)
                require(limit>=1,"invalid_request","Page limit must be positive.")
            except structured.Invalid:raise AdapterError("invalid_request","Invalid review page.") from None
        elif verb=="diff":
            require(len(args)==2 or (len(args)==4 and args[2]=="--"),"internal_error","Expected two exact revisions and optional fixed fixture leaf.");self._id(args[0]);self._id(args[1])
            if len(args)==4:safe_leaf(args[3])
        elif verb=="show":
            require(len(args)==1 or (len(args)==3 and args[1]=="--"),"internal_error","Expected exact revision and optional fixture leaf.")
            self._id(args[0])
            if len(args)==3:safe_leaf(args[2])
        self._pincheck(verb)
        try:
            out,err=self._runner([str(self.bin/"pebble-blood"),verb,str(self.repo),*args],self.repo,safe_env(self.home))
        finally:self._pincheck(verb)
        require(not err,"invalid_output","Native read emitted stderr; no successful data returned.")
        return out
    def current(self):
        head=parse_head(self._command("head"))
        require(head==self.manifest["head"],"fixture_changed","Fixture HEAD differs from its immutable setup receipt.")
        return head
    def metadata(self):
        head=self.current()
        refs=parse_refs(self._command("list-refs"))
        require(refs==[{"name":head["branch"],"object_id":head["commit"]}],"fixture_changed","Fixture reference catalog changed.")
        history=parse_history(self._command("history",(head["commit"],)))
        require(history==self.manifest["history"],"fixture_changed","Fixture history differs from setup receipt.")
        require(self.current()==head,"fixture_changed","Fixture HEAD changed during read.")
        return {"scope":"generated synthetic repository, actual native CLI reads, no auth/write/remote","source_revision":SOURCE_REVISION,
            "head":head,"refs":refs,"history_newest_first":history,
            "paths_origin":"Native canonical tree-page entries (flat paths); leaf byte inspection restricted to fixture allowlist.",
            "reconciliation_fixture":reconcile_fixture.graph()["ids"],
            "fixture_paths":list(FIXTURE_PATHS),"bundle_launcher_sha256":BUNDLE_EXPECTED["pebble-blood"],
            "unsupported":["remote/auth","status/worktree browsing","structured text hunks","asset/chunk deltas","collaborative reviews/merge/publish","CI"],
            "verification_scope":"native command's existing verification contract; not an independent full audit"}
    def history(self,revision):
        rev=self._id(revision);self.current()
        ids=parse_history(self._command("history",(rev,)))
        expected=self.manifest["history"][self.manifest["history"].index(rev):]
        require(ids==expected and ids[0]==rev,"fixture_changed","Unexpected exact revision history.")
        self.current()
        return {"revision":rev,"history_newest_first":ids}
    def log(self,revision):
        rev=self._id(revision);self.current()
        out=opaque_text(self._command("log",(rev,)),"log",rev)
        self.current();return {"revision":rev,**out}
    def diff(self,base,target):
        a=self._id(base);b=self._id(target);self.current()
        out=opaque_text(self._command("diff",(a,b)),"diff")
        self.current();return {"base":a,"target":b,**out}
    def show_commit(self,revision):
        rev=self._id(revision);self.current()
        out=opaque_text(self._command("show",(rev,)),"show-commit",rev)
        self.current();return {"revision":rev,**out}
    def file(self,revision,path):
        rev=self._id(revision);leaf=safe_leaf(path);self.current()
        out=raw_leaf(self._command("show",(rev,"--",leaf)))
        expected=self.manifest["expected_leaves"][rev][leaf]
        require(all(out[k]==v for k,v in expected.items()),"fixture_changed","Native leaf bytes did not match the synthetic setup data.")
        self.current();return {"revision":rev,"path":leaf,**out,"mode_not_reported":True}

    def commit_meta(self,revision):
        rev=self._id(revision);self.current()
        try: data=structured.commit(self._command("commit-meta",(rev,)),rev)
        except structured.Invalid:raise AdapterError("invalid_output","Malformed commit metadata.") from None
        history=self.manifest["history"];i=history.index(rev)
        require(data["parents"]==history[i+1:i+2],"fixture_changed","Unexpected synthetic history parent.")
        self.current();return data
    def tree_page(self,revision,start,limit):
        rev=self._id(revision);self.current()
        try:
            n=structured.number(start,10000);cap=structured.number(limit,64)
            require(cap>0,"invalid_request","Page limit must be positive.")
        except structured.Invalid:raise AdapterError("invalid_request","Invalid page.") from None
        try:data=structured.tree_page(self._command("tree-page",(rev,start,limit)),rev,n,cap)
        except structured.Invalid:raise AdapterError("invalid_output","Malformed tree page.") from None
        meta=self.commit_meta(rev)
        require(data["tree"]==meta["tree"],"fixture_changed","Tree differs from exact commit metadata.")
        expected=sorted(FIXTURE_PATHS,key=lambda p:p.encode())
        require(data["total"]==len(expected) and [e["path"] for e in data["entries"]]==expected[n:n+cap],"fixture_changed","Unexpected synthetic tree paths.")
        for e in data["entries"]:
            require(e["mode"]==0 and int(e["length"])==self.manifest["expected_leaves"][rev][e["path"]]["byte_length"],"fixture_changed","Unexpected fixture entry metadata.")
        self.current();return data

    def review_page(self,base,target,start,limit):
        a=self._id(base);b=self._id(target);self.current()
        try:
            n=structured.number(start,review.MAX_PATHS);cap=structured.number(limit,64)
            require(cap>0,"invalid_request","Page limit must be positive.")
        except structured.Invalid:raise AdapterError("invalid_request","Invalid review page.") from None
        try:data=review.parse(self._command("review-page",(a,b,start,limit)),a,b,n,cap)
        except structured.Invalid:raise AdapterError("invalid_output","Malformed native review page.") from None
        old=self.commit_meta(a);new=self.commit_meta(b)
        require((data["base_tree"],data["target_tree"])==(old["tree"],new["tree"]),"fixture_changed","Review trees do not match exact commits.")
        # This service stays narrowed to the fixed fixture. Independently bind
        # path/mode and exact stored byte hash/length to known synthetic input.
        # Both fixture revisions have the same selected leaf set; route cannot
        # infer renames or general repository authority from CLI output.
        expected_a=self.manifest["expected_leaves"][a];expected_b=self.manifest["expected_leaves"][b]
        changed=sorted((p for p in FIXTURE_PATHS if expected_a[p]!=expected_b[p]),key=lambda p:p.encode())
        require(data["total"]==len(changed) and data["unchanged"]==len(FIXTURE_PATHS)-len(changed)
                 and [e["path"] for e in data["entries"]]==changed[n:n+cap],"fixture_changed","Unexpected reviewed fixture changes.")
        old_entries={e["path"]:e for e in self.tree_page(a,"0","64")["entries"]}
        new_entries={e["path"]:e for e in self.tree_page(b,"0","64")["entries"]}
        for e in data["entries"]:
            p=e["path"]
            require(e["change"]=="content" and e["old"] is not None and e["new"] is not None,"fixture_changed","Unexpected fixture change class.")
            for side,expected,tree in ((e["old"],expected_a[p],old_entries[p]),(e["new"],expected_b[p],new_entries[p])):
                require(side["mode"]==tree["mode"]==0 and side["manifest"]==tree["manifest"] and side["length"]==tree["length"]
                         and int(side["length"])==expected["byte_length"] and side["sha256"]==expected["sha256"],"fixture_changed","Native review facts differ from fixture receipt/tree.")
        self.current()
        # Exact matching paths are reported only on complete result, never guessed.
        data["same_content_candidates"]=review.same_content_candidates(data["entries"]) if n==0 and data["next"] is None else None
        return data

    def review_patch(self,base,target,path):
        a=self._id(base);b=self._id(target);leaf=safe_leaf(path);self.current()
        d=self.review_page(a,b,"0","64")
        require(d["next"] is None,"invalid_fixture","A complete fixed fixture page is required.")
        entry=next((e for e in d["entries"] if e["path"]==leaf),None)
        require(entry is not None,"invalid_path","No change for selected fixture leaf.")
        require(entry["preview_policy"]=="bounded-native-patch","invalid_request","Large asset or link is metadata-only; no materialized patch.")
        # Native selected diff treats path as exact or prefix; fixed leaf set
        # has no descendant aliases, enforce again before calling.
        require(not any(p!=leaf and p.startswith(leaf+"/") for p in FIXTURE_PATHS),"invalid_path","Selected path may not include descendants.")
        out=opaque_text(self._command("diff",(a,b,"--",leaf)),"diff")
        require(out["text"].startswith('diff --pebble "'+leaf+'"\n') and out["byte_length"]<=STDOUT_LIMIT,"invalid_output","Unexpected selected native patch.")
        self.current();return {"base":a,"target":b,"path":leaf,**out}

    def conflict_page(self,base,left,right,start,limit):
        require(STRUCTURED_BUNDLE_QUALIFIED,"bundle_pin","Structured native bundle has not been built and pinned.")
        graph=reconcile_fixture.graph()
        for rev in (base,left,right):
            typed_id(rev,True)
            require(rev in graph["entries"],"unknown_revision","Unknown reconciliation fixture revision.")
        try:
            n=structured.number(start,conflict.MAX_PATHS);cap=structured.number(limit,64)
            require(cap>=1,"invalid_request","Page limit must be positive.")
        except structured.Invalid:raise AdapterError("invalid_request","Invalid conflict page.") from None
        # This synthetic bridge exposes only the one known divergent comparison
        # and its reversal. The standalone native CLI handles other exact triples
        # and itself refuses nonunique or incorrect bases.
        expected=graph["ids"]
        require(base==expected["base"] and {left,right}=={expected["left"],expected["right"]},
                "invalid_request","Select the supplied fixture common base and both distinct fixture tips.")
        self._pincheck("conflict-page")
        try:
            out,err=self._runner([str(self.bin/"pebble-reconcile-preview"),"inspect-page",str(self.reconcile_repo),base,left,right,start,limit],
                                 self.reconcile_repo,safe_env(self.home))
        finally:self._pincheck("conflict-page")
        require(not err,"invalid_output","Native reconciliation emitted stderr; no successful data returned.")
        try:d=conflict.parse(out,base,left,right,n,cap)
        except structured.Invalid:raise AdapterError("invalid_output","Malformed native conflict page.") from None
        paths=sorted(graph["dispositions"],key=lambda p:p.encode())
        flipped=left==expected["right"]
        correct={"take-target":"take-topic","take-topic":"take-target"} if flipped else {}
        require((d["base_tree"],d["left_tree"],d["right_tree"])==(graph["trees"][base],graph["trees"][left],graph["trees"][right]),
                "fixture_changed","Native reconciliation tree IDs differ from fixture receipts.")
        require(d["total"]==len(paths) and d["conflicts"]==3 and d["namespace_conflicts"]==4 and d["unchanged"]==2 and d["outcome"]=="conflicts" and d["relation"]=="divergent",
                "fixture_changed","Unexpected fixture reconciliation counts.")
        require([e["path"] for e in d["entries"]]==paths[n:n+cap],"fixture_changed","Unexpected fixture reconciliation paths.")
        for e in d["entries"]:
            p=e["path"];kind=graph["dispositions"][p];kind=correct.get(kind,kind)
            require(e["decision"]==kind and all(e[k]==graph["entries"][rev].get(p) for k,rev in (("base",base),("left",left),("right",right))),
                    "fixture_changed","Native reconciliation differs from independently generated fixture.")
            # Fixed synthetic example, not generic content type inference.
            e["fixture_binary_example"]=p=="assets/mesh.bin"
        return d


    def candidate_file(self,base,left,right,recipe,path):
        require(STRUCTURED_BUNDLE_QUALIFIED,"bundle_pin","Structured native bundle has not been built and pinned.")
        for rev in (base,left,right):typed_id(rev,True)
        try:plan,c,selected=candidate_file.recipe_plan(base,left,right,recipe,path)
        except (structured.Invalid,AssertionError,ValueError):raise AdapterError("invalid_request","Expected a complete known fixture recipe and existing candidate path.") from None
        require(selected["mode"]<=1 and int(selected["length"])<=candidate_file.TEXT_LIMIT,"invalid_request","Unsupported link or oversized text candidate.")
        self._pincheck("conflict-page")
        try:
            out,err=self._runner([str(self.bin/"pebble-reconcile-preview"),"preview-resolution-file-inline",str(self.reconcile_repo),base,left,right,plan.decode("ascii"),path],
                                self.reconcile_repo,safe_env(self.home))
        finally:self._pincheck("conflict-page")
        require(not err,"invalid_output","Native candidate reader emitted stderr.")
        try:return candidate_file.parse(out,base,left,right,path,c,selected)
        except structured.Invalid:raise AdapterError("invalid_output","Native candidate bytes or exact identities differ.") from None
