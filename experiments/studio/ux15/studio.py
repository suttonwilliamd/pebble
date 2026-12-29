#!/usr/bin/env python3
"""Pebble Studio: explicit local read-only Linux review launcher and offline kit.
No installation, package downloads, user repository writes or remote service.
"""
import sys
sys.dont_write_bytecode=True
import argparse,hashlib,io,json,os,platform,stat,zipfile
from pathlib import Path
import adapter as a
from local_review import LocalReview,check_directory
from server import LocalServer

HERE=Path(__file__).absolute().parent
HELPER="pebble-reconcile-preview"
HELPER_SHA="84692ef74e6eeefc82c40c463f60e53b1a23529289fa2fbffd200e24f999ff8a"
STUDIO_RUNTIME_BASE="40ab181fc00057591a9711b5d6e2dc9fb2147b13"
MAX_KIT=4*1024*1024
# Exact UX14 candidate runtime sources. This detects accidental mismatch; it
# cannot authenticate a modified launcher or substitute for trusted distribution.
SOURCE_PINS={
    'adapter.py': '4cb489e46e67abdf344d7b397e0324705507b1f4689137ed78a12f16f1c92930',
    'candidate_file.py': 'bf72571cf80a7cad0d0be429138c0fffbb4a75fa4a3dca46a4a73ff33cee2c31',
    'candidate_oracle.py': '65bd262512a063561f6140162e174a880e85ec5b6f86447d411936010578eb34',
    'conflict.py': '0f1c27c9748ba9fbeadd63e5aac9be6242927676286ba1c74b4b0048ce902bd4',
    'fixture_data.py': 'bfe76f33d34758b0c00ce410eb3cc355a4d1b5c75b42029081d85fb507d74845',
    'local_review.py': 'fbf4759695fa42f8f9b3aff5628ae1df0ba648cea58a0a78f05b21be2795f539',
    'native_resolution.py': '612ea379481f04250cb41da33382a0e0fcd2cc817b70f0afe4792ed7a1674133',
    'reconcile_fixture.py': 'eee744ef6d971b52d1e3aaa951c82ca230651e64c43d7b27802bcc7a74528170',
    'review.py': '8bb400159f05f2d5232ca79cdbcbbcb2016262a7a548052e210efb9732255d6b',
    'server.py': '0e8d7f4846616cac79ef55fcc3466e3e816c16aff3692bbb475ef0a92758c93e',
    'structured.py': '0bd233bafed215935a12a9f3a1454741c6d3b92f3a83dc6dbdc05d64690f9e69',
    'web/app.js': 'a28d6e49f3950e30dcec41c0e399b12f0c0ecd6cb580549538bde250ccbd9cf5',
    'web/favicon.svg': '07dc46ce65b742608470c076ae68b413edc8a4796b3d7b7e1fcd5246972d8e88',
    'web/coverage.js': '10170a2904a66dedc6363975d2b5c88769899683a40c2d56aa2dba1e649fb952',
    'web/handoff.js': '4bdd6d3f2cdb6f5d3846385222554dbca0bd8e9ff8ee1671dc1302cd0526f80f',
    'web/index.html': '82ea1a43bbe17747a28d5be4a4ec5990f19fe9c03d56e03aab824544990e7bf3',
    'web/notes.js': 'd2fa9a59db1fa69c01cc71495615a0c1ce37a76318b54d0acaebf8d11decaacd',
    'web/plan.js': 'd672836fee2d4b765aa2ed0ae26532297865da141b7f24862439c25850244025',
    'web/styles.css': 'ac2d17cdcdd7c60621857842dc3f745bb0585982650a18992cf20cad0f8d924f',
}


def supported_platform():
    a.require(sys.platform=="linux" and platform.machine().lower() in ("x86_64","amd64") and sys.version_info>=(3,12),"unsupported_platform","This exact kit supports Linux x86-64 with Python 3.12+. Windows and macOS are not qualified.")

def canonical_absolute(value,label):
    p=Path(value)
    a.require(isinstance(value,str) and p.is_absolute() and str(p)==value and value!="/","invalid_request",f"Use a canonical absolute {label} path.")
    return p

def source_bytes():
    check_directory(HERE);check_directory(HERE/"web")
    data={}
    for name,digest in SOURCE_PINS.items():
        raw,pin=a.read_pinned_file(HERE/name,256*1024,expected_sha=digest)
        a.require(not pin[3]&0o022,"unsafe_fixture","Studio source is group- or other-writable.")
        data[name]=raw
    return data

def verified_bundle(value):
    supported_platform();bundle=canonical_absolute(value,"bundle directory");check_directory(bundle)
    a.require(a.BUNDLE_EXPECTED.get(HELPER)==HELPER_SHA,"bundle_pin","Launcher and qualified native helper pins disagree.")
    raw,pin=a.read_pinned_file(bundle/HELPER,4*a.STDOUT_LIMIT,True,HELPER_SHA)
    # Known release is Linux x86-64 ELF; SHA binds the exact binary, not any
    # other architecture/toolchain or arbitrary user-provided executable.
    a.require(raw[:6]==b"\x7fELF\x02\x01" and raw[18:20]==b"\x3e\x00","bundle_pin","Expected exact qualified Linux x86-64 ELF helper.")
    return bundle,raw


def print_json(value):print(json.dumps(value,indent=2,sort_keys=True,ensure_ascii=True),flush=True)
def bundle_report(bundle):
    sources=source_bytes();_,raw=verified_bundle(bundle)
    return {"status":"exact-kit-bytes-verified","platform":"linux-x86_64","helper":HELPER,"helper_sha256":hashlib.sha256(raw).hexdigest(),"helper_bytes":len(raw),"runtime_source_files":len(sources),"source_revision":a.SOURCE_REVISION,"studio_runtime_base":STUDIO_RUNTIME_BASE,"native_executed":False,"repository_read":False,"server_started":False,"scope":"Byte pins, not a signed distribution or runtime compatibility test."}

def prepare_review(args):
    source_bytes();bundle,_=verified_bundle(args.bundle)
    a.require(args.accept_local_review,"invalid_request","Acknowledge the trusted quiescent owner-local read-only scope with --accept-local-review.")
    return LocalReview(args.repo,args.base,args.left,args.right,bundle=bundle)

def check_report(review):
    m=review.metadata();h=review.header
    return {"status":"read-only-preflight-passed","source_revision":m["source_revision"],"studio_runtime_base":STUDIO_RUNTIME_BASE,"helper_sha256":m["helper_sha256"],"triple":m["reconciliation_fixture"],"union_paths":h["total"],"unresolved_content":h["conflicts"],"unresolved_namespace":h["namespace_conflicts"],"native_executed":True,"server_started":False,"repository_written":False,"scope":"Actual native closure/common-base review. No persistent writer lock, no merge or independent unrelated store audit."}


def reject_repo_ancestor(parent):
    for p in (parent,*parent.parents):
        meta=p/".pebble";git=p/".git"
        a.require(not os.path.lexists(meta),"invalid_request","Choose an output directory outside Pebble repositories.")
        if os.path.lexists(git):
            # Cloud qualification roots may contain an inert empty owner-only
            # directory named .git, never actual Git metadata. No links/files.
            s=git.lstat()
            a.require(stat.S_ISDIR(s.st_mode) and not git.is_symlink() and s.st_uid==os.getuid() and not s.st_mode&0o022 and not any(git.iterdir()),"invalid_request","Choose an output directory outside Git repositories.")
        a.require(not all(os.path.lexists(p/x) for x in ("HEAD","objects","refs")),"invalid_request","Choose an output directory outside bare Git repositories.")


def kit_zip(bundle):
    data=source_bytes();_,raw=verified_bundle(bundle)
    for name in ("studio.py","QUICKSTART.md","UX11.md"):
        value,pin=a.read_pinned_file(HERE/name,256*1024)
        a.require(not pin[3]&0o022,"unsafe_fixture","Launcher source is group- or other-writable.")
        data[name]=value
    data["verified-bundle/"+HELPER]=raw
    data["local-helper.sha256"]=(HELPER_SHA+"  verified-bundle/"+HELPER+"\n").encode("ascii")
    modes={name:(0o755 if name=="verified-bundle/"+HELPER else 0o644) for name in data}
    data["KIT-MANIFEST.json"]=(json.dumps({"schema":"pebble-studio-linux-kit-v1","platform":"linux-x86_64","native_helper_sha256":HELPER_SHA,"source_revision":a.SOURCE_REVISION,"studio_runtime_base":STUDIO_RUNTIME_BASE,"signature":None,"files":[{"path":name,"bytes":len(value),"sha256":hashlib.sha256(value).hexdigest(),"mode":format(modes[name],"04o")} for name,value in sorted(data.items())]},sort_keys=True,indent=2)+"\n").encode("utf8")
    modes["KIT-MANIFEST.json"]=0o644
    stream=io.BytesIO()
    with zipfile.ZipFile(stream,"w",compression=zipfile.ZIP_STORED) as z:
        for name,value in sorted(data.items()):
            i=zipfile.ZipInfo("pebble-studio/"+name,(1980,1,1,0,0,0));i.create_system=3;i.external_attr=(stat.S_IFREG|modes[name])<<16;i.compress_type=zipfile.ZIP_STORED;z.writestr(i,value)
    result=stream.getvalue();a.require(len(result)<=MAX_KIT,"output_limit","Kit size exceeds 4 MiB safety cap.");return result


def write_new_kit(output,raw):
    p=canonical_absolute(output,"output file");a.require(p.suffix==".zip","invalid_request","Select a new .zip file.")
    parent=p.parent;pin=check_directory(parent);a.require(pin[3]==0o700,"unsafe_fixture","Kit output parent must be owner-private (0700).")
    try:reject_repo_ancestor(parent)
    except OSError:raise a.AdapterError("unsafe_fixture","Could not verify output ancestors; choose a private supported directory.") from None
    a.require(not os.path.lexists(p),"invalid_request","Output already exists; choose a new file.")
    fd=None
    # Open the already validated parent without symlinks, bind its descriptor,
    # write only a new file. No overwrite or automatic directory creation.
    try:
        d=os.open(parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        try:
            s=os.fstat(d);a.require((s.st_dev,s.st_ino,s.st_uid,stat.S_IMODE(s.st_mode))==pin and check_directory(parent)==pin,"unsafe_fixture","Kit output parent changed.")
            reject_repo_ancestor(parent)
            fd=os.open(p.name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=d)
            with os.fdopen(fd,"wb") as out:
                fd=None;out.write(raw);out.flush();os.fsync(out.fileno())
            os.fsync(d)
            a.require(check_directory(parent)==pin,"unsafe_fixture","Kit output parent changed after publication; inspect manually.")
        finally:os.close(d)
    except OSError:raise a.AdapterError("output_error","Could not create new private kit. An incomplete new output may remain; inspect it manually. No existing file overwritten.") from None
    finally:
        if fd is not None:os.close(fd)
    return {"status":"offline-kit-created","bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"native_helper_sha256":HELPER_SHA,"native_executed":False,"repository_read":False,"server_started":False,"scope":"New explicit ZIP only; no installation/download or repo write."}


EXAMPLE='''Example (replace each placeholder with your exact local value):
  python3 studio.py check --repo "/absolute/project" --base "pv2:commit:sha256:<BASE64HEX>" --left "pv2:commit:sha256:<LEFT64HEX>" --right "pv2:commit:sha256:<RIGHT64HEX>" --accept-local-review
  python3 studio.py review --repo "/absolute/project" --base "pv2:commit:sha256:<BASE64HEX>" --left "pv2:commit:sha256:<LEFT64HEX>" --right "pv2:commit:sha256:<RIGHT64HEX>" --accept-local-review
  Use --bundle /absolute/native-bundle only if the exact helper is not bundled next to studio.py.
  Copy the private launch URL into your own browser. Keep the terminal open; Ctrl+C stops the server.
  Select exact commit IDs from your native Pebble tooling, not branch names or guessed common bases.
'''

def parser():
    p=argparse.ArgumentParser(description="Pebble Studio local review. Linux x86-64 / Python 3.12+, no network setup or repo writes.",epilog="Run 'example' for exact command templates. 'check' does not open a server. Review exposes only an explicit canonical revision triple.")
    sub=p.add_subparsers(dest="command",required=True)
    sub.add_parser("example",help="Print local command templates; no reads or execution.")
    def add_bundle(q):q.add_argument("--bundle",default=str(HERE/"verified-bundle"),help="Absolute directory containing the one exact pinned reconciliation helper (default: bundled local directory).")
    q=sub.add_parser("verify-bundle",help="Verify exact source/helper bytes only; does not run native code or read a repository.");add_bundle(q)
    q=sub.add_parser("package",help="Create a self-contained offline Linux ZIP using existing pinned bytes, no downloads or installation.");add_bundle(q);q.add_argument("--output",required=True,help="New absolute .zip file inside a private directory outside repositories.")
    for command,help_ in (("check","Verify exact native repo/triple without opening a listener."),("review","Start a private loopback-only review after the same preflight.")):
        q=sub.add_parser(command,help=help_);add_bundle(q);q.add_argument("--repo",required=True);q.add_argument("--base",required=True);q.add_argument("--left",required=True);q.add_argument("--right",required=True);q.add_argument("--accept-local-review",action="store_true",required=True,help="Confirm trusted owner-local quiescent repository; no approval or merge.")
        if command=="review":q.add_argument("--port",type=int,default=0,help="IPv4 loopback port (0 auto); not an external bind option.")
    return p


def main(argv=None):
    args=parser().parse_args(argv)
    try:
        if args.command=="example":print(EXAMPLE,end="");return 0
        supported_platform()
        if args.command=="verify-bundle":print_json(bundle_report(args.bundle));return 0
        if args.command=="package":print_json(write_new_kit(args.output,kit_zip(args.bundle)));return 0
        if args.command=="review":a.require(0<=args.port<=65535,"invalid_request","Port must be between 0 and 65535.")
        r=prepare_review(args);report=check_report(r)
        if args.command=="check":print_json(report);return 0
        # Exactly the UX11 loopback server/secret scheme. No remote host or repo change.
        try:
            with LocalServer(r,args.port) as server:
                print(f"Local review preflight passed: {report['union_paths']} paths, {report['unresolved_content']+report['unresolved_namespace']} unresolved.\nOpen privately in your browser: http://127.0.0.1:{server.server_port}/#session={server.token}\nKeep terminal open; Ctrl+C stops Studio. Reopen this URL after a page reload. Do not share it.",flush=True)
                server.serve_forever()
        except OSError:raise a.AdapterError("listen_error","Loopback port unavailable; use --port 0 or choose another local port.") from None
        return 0
    except a.AdapterError as err:
        # No native stderr, repo path, capability or content in diagnostic output.
        print(f"{err.code}: {err.message}",file=sys.stderr)
        hints={"bundle_pin":"Use verify-bundle and the exact qualified Linux helper; no substitute download.","unsafe_fixture":"Check canonical owner-local root, metadata, source and bundle modes; do not weaken filesystem protections.","native_refused":"Check exact commits and unique common base in a quiescent repository; unsupported or damaged graph is refused.","native_unavailable":"Check the pinned Linux x86-64 helper and compatible runtime; verify-bundle checks bytes only.","native_timeout":"This bounded review cannot finish within the native read deadline; narrow the scope, do not bypass verification.","output_limit":"Reduce review scope or select a shorter supported text proposal; use the local matching byte proof fallback."}
        if err.code in hints:print(hints[err.code],file=sys.stderr)
        return 1
    except KeyboardInterrupt:return 0

if __name__=="__main__":raise SystemExit(main())
