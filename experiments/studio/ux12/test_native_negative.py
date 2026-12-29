"""Explicit exclusive slot gate: native rejection, disposable fixtures only."""
import argparse,subprocess
import adapter as a
from make_fixture import construct
from qualify_actual import snap

def verify():
    fid=construct();f=a.ReadOnlyFixture(fid);rev=f.manifest["history"][0]
    def command(verb,*args):
        return subprocess.run([str(f.bin/"pebble-blood"),verb,str(f.repo),*args],cwd=f.repo,env=a.safe_env(f.home),stdin=subprocess.DEVNULL,capture_output=True,timeout=30)
    def refused(verb,*args):
        r=command(verb,*args)
        assert r.returncode!=0 and r.stdout==b"", (verb,args,r.returncode,r.stdout)
    before=snap(f.base)
    for verb,args in (
        ("commit-meta",("HEAD",)),("commit-meta",(rev+"~1",)),("commit-meta",("pv2:tree:sha256:"+"0"*64,)),
        ("commit-meta",("pv2:commit:sha256:"+"0"*64,)),("tree-page",(rev,"00","1")),("tree-page",(rev,"0","0")),
        ("tree-page",(rev,"0","65")),("tree-page",(rev,str(len(a.FIXTURE_PATHS)+1),"1")),("tree-page",(rev,"0","18446744073709551616"))):
        refused(verb,*args)
    assert snap(f.base)==before
    packs=sorted((f.repo/".pebble").glob("pack-*.pack"));assert packs
    for pack in packs:
        assert pack.is_file() and not pack.is_symlink() and pack.parent==f.repo/".pebble"
        data=pack.read_bytes();assert len(data)>32
        pack.write_bytes(data[:-1]+bytes([data[-1]^1]))
        bad_state=snap(f.base)
        refused("commit-meta",rev);refused("tree-page",rev,"0","2")
        assert snap(f.base)==bad_state
        pack.write_bytes(data)
        assert command("commit-meta",rev).returncode==0
    print("PASS exact CLI rejection and corrupted pack refusal; synthetic fixture only",fid)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--execute-native-fixture-only",action="store_true",required=True);p.parse_args();verify()
