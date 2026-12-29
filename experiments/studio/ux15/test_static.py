"""Source-only package/DOM/route checks, no HTTP listener or native process."""
import ast,hashlib,json,re,unittest
from pathlib import Path
from html.parser import HTMLParser
HERE=Path(__file__).resolve().parent;BASE=HERE.parent/'ux14';C=HERE
def assignments(p):
    return {t.id:x.value for x in ast.parse(p.read_text()).body if isinstance(x,ast.Assign) for t in x.targets if isinstance(t,ast.Name)}
class HTML(HTMLParser):
    def __init__(self):super().__init__();self.ids=[];self.scripts=[];self.labels=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if 'id' in a:self.ids.append(a['id'])
        if tag=='script':self.scripts.append(a.get('src'))
        if tag=='label':self.labels.append(a.get('for'))
class Source(unittest.TestCase):
    def test_exact_unchanged_runtime(self):
        m=json.loads((HERE/'input-preimages.json').read_text())['files'];changed=[]
        for n,v in m.items():
            self.assertEqual(hashlib.sha256((BASE/n).read_bytes()).hexdigest(),v['sha256'])
            if hashlib.sha256((C/n).read_bytes()).hexdigest()!=v['sha256']:changed.append(n)
        self.assertEqual(set(changed),{'web/app.js','web/index.html','web/styles.css','server.py','studio.py'})
        pins=ast.literal_eval(assignments(C/'studio.py')['SOURCE_PINS'])
        self.assertEqual(set(pins),set(m)-{'studio.py'}|{'web/coverage.js'})
        for n,h in pins.items():self.assertEqual(hashlib.sha256((C/n).read_bytes()).hexdigest(),h)
        b,a=assignments(BASE/'studio.py'),assignments(C/'studio.py')
        for n in ('HELPER','HELPER_SHA','STUDIO_RUNTIME_BASE'):self.assertEqual(ast.dump(b[n]),ast.dump(a[n]))
    def test_only_new_static_route(self):
        a,b=assignments(BASE/'server.py'),assignments(C/'server.py');before=ast.literal_eval(a['STATIC']);after=ast.literal_eval(b['STATIC']);self.assertEqual(after,{**before,'/coverage.js':('coverage.js','text/javascript; charset=utf-8')})
        # No changes outside the one additional static map leaf.
        self.assertEqual((C/'server.py').read_text().replace('    "/coverage.js":("coverage.js","text/javascript; charset=utf-8"),\n',''),(BASE/'server.py').read_text())
    def test_dom_and_scripts(self):
        h=HTML();h.feed((C/'web/index.html').read_text());self.assertEqual(len(h.ids),len(set(h.ids)));self.assertEqual(h.scripts, ['/plan.js','/notes.js','/handoff.js','/coverage.js','/app.js'])
        s=(C/'web/app.js').read_text();self.assertTrue(set(re.findall(r'\$\("(coverage-[^"\n]+)"\)',s))<=set(h.ids));self.assertTrue({'coverage-filter','coverage-query','coverage-import'}<=set(h.labels));self.assertIn('dispatchEvent(new Event("change"))',s)
    def test_no_new_api_or_storage(self):
        a,b=(BASE/'web/app.js').read_text(),(C/'web/app.js').read_text();self.assertEqual(set(re.findall(r'"/api/[^"\n]+"',a)),set(re.findall(r'"/api/[^"\n]+"',b)))
        model=(C/'web/coverage.js').read_text();self.assertNotRegex(model,r'\b(fetch|localStorage|sessionStorage|WebSocket|XMLHttpRequest)\b');self.assertNotRegex(b,r'\.innerHTML\s*=');self.assertIn('Current marks unchanged. Replace explicitly',b);self.assertIn('Plan, notes and repository unchanged',b)
    def test_bound_before_file_read(self):
        model=(C/'web/coverage.js').read_text();app=(C/'web/app.js').read_text()
        self.assertIn('MAX_BYTES=8*1024*1024',model)
        pos=app.index('if(f.size>ReviewCoverage.MAX_BYTES)');self.assertLess(pos,app.index('await f.arrayBuffer()',pos))
        self.assertIn('raw.length<=MAX_BYTES&&enc.encode(raw).length<=MAX_BYTES',model)
if __name__=='__main__':unittest.main()
