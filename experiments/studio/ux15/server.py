#!/usr/bin/env python3
"""Single local synthetic fixture preview. GET-only, no production/remote/auth."""
import argparse, json, re, sys, secrets, hmac
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlsplit, parse_qsl
from adapter import AdapterError, HERE, ReadOnlyFixture, require
from local_review import LocalReview

API_ROUTES={
    "/api/commit-meta":("commit_meta",("revision",)),
    "/api/tree-page":("tree_page",("revision","start","limit")),
    "/api/review-page":("review_page",("base","target","start","limit")),
    "/api/review-patch":("review_patch",("base","target","path")),
    "/api/candidate-file":("candidate_file",("base","left","right","recipe","path")),
    "/api/conflict-page":("conflict_page",("base","left","right","start","limit")),
    "/api/repository":("metadata",()),
    "/api/history":("history",("revision",)),
    "/api/log":("log",("revision",)),
    "/api/diff":("diff",("base","target")),
    "/api/show":("show_commit",("revision",)),
    "/api/file":("file",("revision","path")),
}
STATIC={
    "/":("index.html","text/html; charset=utf-8"),
    "/styles.css":("styles.css","text/css; charset=utf-8"),
    "/handoff.js":("handoff.js","text/javascript; charset=utf-8"),
    "/coverage.js":("coverage.js","text/javascript; charset=utf-8"),
    "/notes.js":("notes.js","text/javascript; charset=utf-8"),
    "/plan.js":("plan.js","text/javascript; charset=utf-8"),
    "/app.js":("app.js","text/javascript; charset=utf-8"),
    "/favicon.svg":("favicon.svg","image/svg+xml"),
}
CSP="default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'"
PERCENT_BAD=re.compile(r"%(?![0-9A-Fa-f]{2})")

def parse_route(target):
    require(isinstance(target,str) and len(target)<=1024 and target.startswith("/") and not target.startswith("//")
            and "#" not in target and "\\" not in target and all(33<=ord(c)<=126 for c in target) and not PERCENT_BAD.search(target),
            "invalid_request","Invalid request target.")
    try:parts=urlsplit(target)
    except ValueError:raise AdapterError("invalid_request","Invalid request target.") from None
    require(not parts.scheme and not parts.netloc and not parts.fragment,"invalid_request","Origin-form request required.")
    path=parts.path
    if path in STATIC:
        require(not parts.query,"invalid_request","Static request does not accept parameters.")
        return path,()
    require(path in API_ROUTES,"not_found","Unknown read-only route.")
    names=API_ROUTES[path][1]
    try:
        params=parse_qsl(parts.query,keep_blank_values=True,strict_parsing=True,encoding="utf-8",errors="strict",max_num_fields=5) if parts.query else []
    except (UnicodeError,ValueError):raise AdapterError("invalid_request","Malformed query.") from None
    require(len(params)==len(names) and len({k for k,v in params})==len(params) and set(k for k,v in params)==set(names)
            and all(v and len(v)<=200 and all(ord(c)>=32 and ord(c)!=127 for c in v) for _,v in params),
            "invalid_request","Exact query parameters required.")
    d=dict(params);return path,tuple(d[k] for k in names)

def validate_headers(headers,port):
    host=f"127.0.0.1:{port}";origin=f"http://{host}"
    require(headers.get_all("Host")==[host],"forbidden","Only the exact loopback host is allowed.")
    require(headers.get_all("Origin") in (None,[origin]),"forbidden","Cross-origin requests are not permitted.")
    require(headers.get_all("Sec-Fetch-Site") in (None,["same-origin"],["none"]),"forbidden","Cross-site browser request refused.")
    require(headers.get_all("Content-Length") in (None,["0"]) and headers.get_all("Transfer-Encoding") is None,
            "invalid_request","Request bodies are not accepted.")
    require(headers.get_all("Expect") is None,"invalid_request","Request bodies are not accepted.")

def validate_session(headers,token):
    values=headers.get_all("X-Pebble-Session")
    require(values is not None and len(values)==1 and len(values[0])==64 and values[0].isascii() and hmac.compare_digest(values[0],token),"forbidden","Open the exact local launch URL to access the repository review.")

class LocalServer(HTTPServer):
    allow_reuse_address=False
    request_queue_size=4
    def __init__(self,fixture,port):
        self.fixture=fixture
        self.token=secrets.token_hex(32) if getattr(fixture,"local_mode",False) else None
        super().__init__(("127.0.0.1",port),LocalHandler)
    def get_request(self):
        conn,addr=super().get_request();conn.settimeout(5.0);return conn,addr

class LocalHandler(BaseHTTPRequestHandler):
    protocol_version="HTTP/1.0"
    server_version="PebbleStudioLocal"
    sys_version=""
    def log_message(self,format,*args):
        # Never print the caller query/path or native stderr (may contain paths).
        return
    def _send(self,status,body,ctype):
        self.send_response(status)
        for key,val in {"Content-Type":ctype,"Content-Length":str(len(body)),"Cache-Control":"no-store",
                        "Content-Security-Policy":CSP,"X-Content-Type-Options":"nosniff","X-Frame-Options":"DENY",
                        "Referrer-Policy":"no-referrer","Cross-Origin-Resource-Policy":"same-origin","Connection":"close"}.items():
            self.send_header(key,val)
        self.end_headers()
        try:self.wfile.write(body)
        except (ConnectionError,TimeoutError):pass
        self.close_connection=True
    def _json(self,status,obj):
        self._send(status,json.dumps(obj,ensure_ascii=True,separators=(",",":")).encode("ascii"),"application/json; charset=utf-8")
    def _error(self,status,code,message):
        self._json(status,{"error":{"code":code,"message":message},"scope":"explicit local read-only review" if self.server.token else "local synthetic fixture only"})
    def do_GET(self):
        try:
            require(self.client_address[0]=="127.0.0.1","forbidden","Only loopback clients permitted.")
            validate_headers(self.headers,self.server.server_port)
            path,args=parse_route(self.path)
            if path in STATIC:
                name,ctype=STATIC[path]
                data=(HERE/"web"/name).read_bytes()
                require(len(data)<=256*1024,"internal_error","Static resource exceeds limit.")
                self._send(200,data,ctype);return
            # API routes dispatch only predetermined methods and exact parameters.
            name,_=API_ROUTES[path]
            if self.server.token is not None:
                validate_session(self.headers,self.server.token)
                require(path in ("/api/repository","/api/conflict-page","/api/candidate-file"),"not_found","This local review exposes only the explicit revision triple.")
            data=getattr(self.server.fixture,name)(*args)
            self._json(200,{"schema":"pebble-studio-read-v1","data":data})
        except AdapterError as e:
            code=e.code
            status={"forbidden":403,"not_found":404,"invalid_request":400,"invalid_revision":400,"invalid_path":400,
                    "unknown_revision":404,"native_timeout":504,"output_limit":413,"fixture_changed":409,
                    "native_refused":422,"invalid_output":502,"bundle_pin":503,"unsafe_fixture":503,"invalid_fixture":503,
                    "native_unavailable":503,"internal_error":500}.get(code,500)
            self._error(status,code,e.message)
        except Exception:
            self._error(500,"internal_error","Local adapter could not return a verified response.")
    def _method_refused(self):
        self._error(405,"method_not_allowed","Only exact GET routes are supported. No write API.")
    do_POST=do_PUT=do_DELETE=do_PATCH=do_OPTIONS=do_HEAD=do_CONNECT=do_TRACE=_method_refused

def main():
    p=argparse.ArgumentParser(description=__doc__)
    source=p.add_mutually_exclusive_group(required=True)
    source.add_argument("--fixture-id")
    source.add_argument("--repo",help="Canonical absolute path to an owner-local quiescent native Pebble repository.")
    p.add_argument("--base");p.add_argument("--left");p.add_argument("--right")
    p.add_argument("--port",type=int,default=0,help="Local loopback port (0 selects an unused port).")
    p.add_argument("--i-understand-local-fixture-only",action="store_true")
    p.add_argument("--i-understand-read-only-local-review",action="store_true")
    a=p.parse_args()
    if not 0<=a.port<=65535:p.error("invalid port")
    if a.repo:
        if not all((a.base,a.left,a.right,a.i_understand_read_only_local_review)) or a.i_understand_local_fixture_only:p.error("Local mode requires exact --base --left --right plus the read-only acknowledgement.")
    elif not a.i_understand_local_fixture_only or any((a.base,a.left,a.right,a.i_understand_read_only_local_review)):p.error("Fixture mode requires the fixture acknowledgement only.")
    try:
        fixture=LocalReview(a.repo,a.base,a.left,a.right) if a.repo else ReadOnlyFixture(a.fixture_id)
        # Fail before opening a listening socket on unsupported inputs.
        fixture.metadata()
        with LocalServer(fixture,a.port) as server:
            if server.token:
                print(f"LOCAL READ-ONLY REVIEW: http://127.0.0.1:{server.server_port}/#session={server.token} (private launch URL; do not share or expose; reopen after reload)",flush=True)
            else: print(f"READ-ONLY SYNTHETIC FIXTURE: http://127.0.0.1:{server.server_port}/ (no auth; do not expose remotely)",flush=True)
            server.serve_forever()
    except AdapterError as e:
        print(f"{e.code}: {e.message}",file=sys.stderr);return 1
    except KeyboardInterrupt:return 0
    return 0

if __name__=="__main__":raise SystemExit(main())
