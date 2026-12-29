"use strict";
const A=require("node:assert/strict"),{execFileSync}=require("node:child_process"),P=require("./web/plan.js"),N=require("./web/notes.js"),H=require("./web/handoff.js"),C=require("node:crypto");
const data=JSON.parse(execFileSync("python3",["-B","-c","import json,native_resolution as n;h,e=n.facts();print(json.dumps({'header':h,'entries':e,'choices':n.COMPLETE}))"],{cwd:__dirname,encoding:"utf8"}));
const t=Object.fromEntries(["base","left","right"].map(k=>[k,data.header[k]])),choices=new Map(Object.entries(data.choices));
let count=0, calls=0;
const pass=x=>{A(x);count++},reject=async f=>{await A.rejects(f);count++};
const sha=x=>C.createHash("sha256").update(x).digest("hex");
function resign(o){delete o.digest_sha256;return JSON.stringify({...o,digest_sha256:sha(JSON.stringify(o))})+"\n";}
(async()=>{
 const facts=await P.collect(t,async(_,start,limit)=>({...data.header,strategy:"path-three-way-v1",base_policy:"verified-unique-maximal-common-ancestor",start,count:data.entries.length,next:null,entries:data.entries}));
 const c=await P.candidate(facts,choices),path="README.md",bytes=new TextEncoder().encode("common\n");
 const proofs=new Map([[path,await N.proveLines(c,path,bytes)]]);
 const line=await N.create(c,path,{start:1,end:1},"Check line.",proofs),whole=await N.create(c,"assets/mesh.bin",null,"Binary note.",proofs);
 const native=async(triple,recipe,p)=>{calls++;A.deepEqual(triple,t);A.match(recipe,/^[blrd]{7}$/);A.equal(p,path);return {...t,plan_digest:c.plan_digest,facts_sha256:c.facts_sha256,candidate_tree:c.candidate_tree,path:p,selected:N.selected(c,p),bytes_hex:Buffer.from(bytes).toString("hex")};};
 const h=await H.prepare(facts,choices,[line,whole],native);pass(calls===1);pass(h.raw=== (await H.prepare(facts,choices,[whole,line],native)).raw);
 const reopened=await H.reopen(h.raw,facts,native);pass(reopened.raw===h.raw);pass(reopened.candidate.candidate_tree===c.candidate_tree);pass(reopened.notes.length===2);pass(reopened.proofs.size===1);
 pass((await P.serialize(facts,reopened.choices))===JSON.parse(h.raw).plan_json);pass(await N.serialize(c,reopened.notes,reopened.proofs)===JSON.parse(h.raw).notes_json);
 const envelope=JSON.parse(h.raw);pass(!["token","root","repository","bytes_hex"].some(k=>Object.hasOwn(envelope,k)));pass(!h.raw.includes(Buffer.from(bytes).toString("hex")));
 await reject(()=>H.prepare(facts,new Map(),[],native));await reject(()=>H.reopen(h.raw.trim(),facts,native));
 await reject(()=>H.reopen(h.raw.replace('"schema":','"schema":"duplicate","schema":'),facts,native));
 await reject(()=>H.reopen(" ".repeat(H.MAX_BYTES+1),facts,native));await reject(()=>H.reopen("{",facts,native));
 for(const key of ["base","left","right","candidate_tree","plan_digest","facts_sha256"]){const o=JSON.parse(h.raw);o[key]=o[key].slice(0,-1)+(o[key].endsWith("0")?"1":"0");await reject(()=>H.reopen(resign(o),facts,native));}
 for(const k of ["root","token","bytes_hex","extra"]){const o=JSON.parse(h.raw);o[k]="forbidden";await reject(()=>H.reopen(resign(o),facts,native));}
 {const o=JSON.parse(h.raw);o.plan_json=o.plan_json.trim();await reject(()=>H.reopen(resign(o),facts,native));}
 for(const mutate of [n=>n.notes[0].path="../x",n=>n.notes[0].selected.sha256="f".repeat(64),n=>n.notes.find(x=>x.lines).lines.sha256="0".repeat(64),n=>n.notes.find(x=>x.lines).lines.end=2,n=>n.notes.push(n.notes[0]),n=>n.notes[0].text="",n=>n.notes[0].runtime="secret"]){const o=JSON.parse(h.raw),n=JSON.parse(o.notes_json);mutate(n);o.notes_json=resign(n);await reject(()=>H.reopen(resign(o),facts,native));}
 await reject(()=>H.reopen(h.raw,facts,async()=>{throw Error("native refused");}));
 await reject(()=>H.reopen(h.raw,facts,async(...args)=>({...await native(...args),bytes_hex:"00"})));
 await reject(()=>H.reopen(h.raw,facts,async(...args)=>({...await native(...args),plan_digest:"0".repeat(64)})));
 const emptyNative=async(triple,recipe,p)=>{const entry=c.entries.find(e=>e.path===p);A(entry);A(entry.chosen.length<=65536);throw Error("first bounded leaf unsupported");};
 await reject(()=>H.prepare(facts,choices,[],emptyNative)); // no downgrade on no text witness
 // Invalid outer and stale triple must not reach native callback.
 const noRead=async()=>{throw new Error("unexpected read");};let read=false;
 const bad=JSON.parse(h.raw);bad.digest_sha256="0".repeat(64);
 await reject(()=>H.reopen(JSON.stringify(bad)+"\n",facts,async()=>{read=true;return noRead();}));pass(!read);
 const corrupt=JSON.parse(h.raw);corrupt.notes_json=corrupt.notes_json.trim();await reject(()=>H.reopen(resign(corrupt),facts,async()=>{read=true;return noRead();}));pass(!read);
 console.log("PASS "+count+" handoff model checks; mocked native-shaped response only; no native/HTTP/browser execution.");
})().catch(e=>{console.error(e);process.exitCode=1});
