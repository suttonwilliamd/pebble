"""Source-only launcher and package tests: no native invocation or server."""
import argparse,contextlib,hashlib,io,json,os,stat,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch,Mock
import studio as s,adapter as a

class StudioKitSource(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix="ux12-source-",dir=Path(__file__).parent);self.addCleanup(self.tmp.cleanup);self.parent=Path(self.tmp.name)
        self.bundle=self.parent/"bundle";self.bundle.mkdir(mode=0o700)
        self.elf=b"\x7fELF\x02\x01"+b"\0"*12+b"\x3e\x00"+b"synthetic never execute"
    def test_exact_source_and_help(self):
        self.assertEqual(len(s.source_bytes()),18);self.assertTrue(all(hashlib.sha256(v).hexdigest()==s.SOURCE_PINS[k] for k,v in s.source_bytes().items()))
        with contextlib.redirect_stdout(io.StringIO()) as o,patch.object(s,'LocalReview') as review,patch.object(s,'LocalServer') as server:
            self.assertEqual(s.main(['example']),0);self.assertIn('check --repo',o.getvalue());review.assert_not_called();server.assert_not_called()
    def test_bundle_pin_and_platform(self):
        pin=(1,2,3,0o755)
        with patch.object(a,'read_pinned_file',return_value=(self.elf,pin)) as read:
            self.assertEqual(s.verified_bundle(str(self.bundle)),(self.bundle,self.elf));read.assert_called_once_with(self.bundle/s.HELPER,4*a.STDOUT_LIMIT,True,s.HELPER_SHA)
        with patch.object(a,'read_pinned_file',return_value=(b'not ELF',pin)),self.assertRaises(a.AdapterError):s.verified_bundle(str(self.bundle))
        with patch.object(s.platform,'machine',return_value='aarch64'), self.assertRaises(a.AdapterError):s.supported_platform()
        for p in ('relative',str(self.bundle)+'/', '/'):
            with self.assertRaises(a.AdapterError):s.verified_bundle(p)
        alias=self.parent/'alias';alias.symlink_to(self.bundle,target_is_directory=True)
        with self.assertRaises(a.AdapterError):s.verified_bundle(str(alias))
    def test_source_pin_mismatch(self):
        with patch.object(a,'read_pinned_file',side_effect=a.AdapterError('bundle_pin','mismatch')),self.assertRaises(a.AdapterError):s.source_bytes()
    def test_exact_zip_members_determinism(self):
        with patch.object(s,'verified_bundle',return_value=(self.bundle,self.elf)):
            one=s.kit_zip(str(self.bundle));two=s.kit_zip(str(self.bundle));self.assertEqual(one,two)
        with zipfile.ZipFile(io.BytesIO(one)) as z:
            prefix='pebble-studio/';names=z.namelist();self.assertEqual(len(names),len(set(names)));self.assertTrue(all(n.startswith(prefix) and '..' not in n.split('/') for n in names));manifest=json.loads(z.read(prefix+'KIT-MANIFEST.json'));self.assertIsNone(manifest['signature']);self.assertEqual(set(names),{prefix+m['path'] for m in manifest['files']}|{prefix+'KIT-MANIFEST.json'});self.assertEqual(z.read(prefix+'verified-bundle/'+s.HELPER),self.elf)
            for m in manifest['files']:
                name=prefix+m['path'];b=z.read(name);self.assertEqual(len(b),m['bytes']);self.assertEqual(hashlib.sha256(b).hexdigest(),m['sha256']);self.assertEqual(stat.S_IMODE(z.getinfo(name).external_attr>>16),int(m['mode'],8))
            self.assertFalse(any('fixture-' in n or 'runtime/' in n or 'test_' in n or '.pebble' in n for n in names))
    def test_private_new_output_and_no_overwrite(self):
        p=self.parent/'new.zip';r=s.write_new_kit(str(p),b'synthetic kit');self.assertEqual(p.read_bytes(),b'synthetic kit');self.assertEqual(stat.S_IMODE(p.stat().st_mode),0o600);self.assertFalse(r['native_executed']);self.assertEqual(r['sha256'],hashlib.sha256(p.read_bytes()).hexdigest())
        with self.assertRaises(a.AdapterError):s.write_new_kit(str(p),b'overwrite')
        self.assertEqual(p.read_bytes(),b'synthetic kit');alias=self.parent/'alias.zip';alias.symlink_to(p)
        with self.assertRaises(a.AdapterError):s.write_new_kit(str(alias),b'not allowed')
        self.assertEqual(p.read_bytes(),b'synthetic kit')
    def test_package_refuses_repository_and_unsafe_destinations(self):
        repo=self.parent/'repo';repo.mkdir(mode=0o700);(repo/'.pebble').mkdir();sub=repo/'private';sub.mkdir(mode=0o700)
        with self.assertRaises(a.AdapterError):s.write_new_kit(str(sub/'inside.zip'),b'x')
        self.assertFalse((sub/'inside.zip').exists());git=self.parent/'git';git.mkdir(mode=0o700);(git/'.git').write_text('gitdir: elsewhere')
        with self.assertRaises(a.AdapterError):s.write_new_kit(str(git/'inside.zip'),b'x')
        pub=self.parent/'public';pub.mkdir(mode=0o755)
        with self.assertRaises(a.AdapterError):s.write_new_kit(str(pub/'invalid.zip'),b'x')
    def test_check_never_opens_socket_and_reports_counts(self):
        ids={'base':'pv2:commit:sha256:'+'1'*64,'left':'pv2:commit:sha256:'+'2'*64,'right':'pv2:commit:sha256:'+'3'*64}
        mock=Mock();mock.metadata.return_value={'source_revision':a.SOURCE_REVISION,'helper_sha256':s.HELPER_SHA,'reconciliation_fixture':ids};mock.header={'total':8,'conflicts':2,'namespace_conflicts':1}
        args=['check','--repo','/example','--base',ids['base'],'--left',ids['left'],'--right',ids['right'],'--accept-local-review','--bundle',str(self.bundle)]
        with patch.object(s,'verified_bundle',return_value=(self.bundle,self.elf)),patch.object(s,'LocalReview',return_value=mock) as review,patch.object(s,'LocalServer') as server,contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(s.main(args),0);d=json.loads(out.getvalue());self.assertEqual(d['triple'],ids);self.assertEqual(d['union_paths'],8);self.assertFalse(d['server_started']);self.assertFalse(d['repository_written']);review.assert_called_once_with('/example',ids['base'],ids['left'],ids['right'],bundle=self.bundle);server.assert_not_called()
    def test_bad_arguments_refuse_before_repo_or_socket(self):
        with patch.object(s,'LocalReview') as review,patch.object(s,'LocalServer') as server,contextlib.redirect_stderr(io.StringIO()):
            for args in (['review','--repo','/example'],['check','--repo','/example','--base','x','--left','y','--right','z'],['review','--repo','/example','--base','x','--left','y','--right','z','--accept-local-review','--host','0.0.0.0']):
                with self.assertRaises(SystemExit):s.main(args)
            review.assert_not_called();server.assert_not_called()
    def test_verify_bundle_is_byte_only(self):
        with patch.object(s,'verified_bundle',return_value=(self.bundle,self.elf)),patch.object(s,'LocalReview') as review,patch.object(s,'LocalServer') as server,contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(s.main(['verify-bundle','--bundle',str(self.bundle)]),0);d=json.loads(out.getvalue());self.assertFalse(d['repository_read']);self.assertFalse(d['native_executed']);self.assertFalse(d['server_started']);review.assert_not_called();server.assert_not_called()
if __name__=='__main__':unittest.main()
