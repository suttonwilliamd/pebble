"use strict";
const assert=require("node:assert/strict"),{execFileSync}=require("node:child_process"),P=require("./web/plan.js"),N=require("./web/notes.js"),crypto=require("node:crypto");
const data=JSON.parse(execFileSync("python3",["-B","-c","import json,native_resolution as n,candidate_oracle as c;h,e=n.facts();print(json.dumps({'header':h,'entries':e,'choices':n.COMPLETE,'candidate':c.candidate(n.artifact(n.COMPLETE))[0]}))"],{cwd:__dirname,encoding:"utf8"}));
const c=data.candidate,proofs=new Map(),utf=s=>new TextEncoder().encode(s);let checks=0;
const pass=condition=>{assert(condition);checks++};const reject=async f=>{await assert.rejects(f);checks++};
function resign(p){delete p.digest_sha256;return JSON.stringify({...p,digest_sha256:crypto.createHash("sha256").update(JSON.stringify(p)).digest("hex")})+"\n"}
(async()=>{
 const whole=await N.create(c,"assets/mesh.bin",null,"Binary asset note.",proofs);pass(whole.lines===null&&whole.selected.sha256.length===64);
 await reject(()=>N.create(c,"README.md",{start:1,end:1},"No proof",proofs));
 await reject(()=>N.proveLines(c,"README.md",utf("wrong!\n")));await reject(()=>N.proveLines(c,"README.md",utf("bad")));
 await reject(()=>N.proveLines(c,"assets/mesh.bin",new Uint8Array([0,255,...utf("asset left")])));
 const proof=await N.proveLines(c,"README.md",utf("common\n"));proofs.set("README.md",proof);pass(proof.lineCount===1&&proof.text==="common\n");
 const line=await N.create(c,"README.md",{start:1,end:1},"Check this line.",proofs);pass(line.lines.sha256===crypto.createHash("sha256").update("common\n").digest("hex"));
 await reject(()=>N.create(c,"README.md",{start:1,end:2},"Out of bounds",proofs));
 await reject(()=>N.create(c,"README.md",{start:0,end:1},"Out of bounds",proofs));
 await reject(()=>N.create(c,"README.md",{start:1.5,end:1},"Not integer",proofs));
 await reject(()=>N.create(c,"deleted.txt",null,"Deleted",proofs));
 await reject(()=>N.create(c,"../bad",null,"Unknown",proofs));
 await reject(()=>N.create(c,"README.md",null," ",proofs));await reject(()=>N.create(c,"README.md",null,"a".repeat(1001),proofs));await reject(()=>N.create(c,"README.md",null,"a\x00",proofs));await reject(()=>N.create(c,"README.md",null,"\ud800",proofs));
 pass((await N.create(c,"README.md",null,"Emoji 😀 and accented é",proofs)).text.includes("😀"));
 const raw=await N.serialize(c,[whole,line],proofs);pass(raw===await N.serialize(c,[line,whole],proofs));pass((await N.importNotes(raw,c,proofs)).length===2);
 await reject(()=>N.importNotes(raw,c,new Map()));await reject(()=>N.serialize(c,[whole,whole],proofs));await reject(()=>N.serialize(c,Array(129).fill(whole),proofs));await reject(()=>N.importNotes(" ".repeat(N.MAX_BYTES+1),c,proofs));
 const tooMany=new Map(proofs);for(let i=0;i<32;i++)tooMany.set("fake-"+i,proof);await reject(()=>N.create(c,"README.md",{start:1,end:1},"Too many",tooMany));
 const copied=new Map([["README.md",{...proof,rangeDigest:()=>line.lines.sha256}]]);await reject(()=>N.create(c,"README.md",{start:1,end:1},"Forged proof",copied));
 for(const key of ["plan_digest","facts_sha256","candidate_tree"]){let changed={...c,[key]:key==="candidate_tree"?"pv2:tree:sha256:"+"0".repeat(64):"0".repeat(64)};await reject(()=>N.importNotes(raw,changed,proofs))}
 for(const mutate of [p=>p.notes[0].path="unknown",p=>p.notes[0].selected.mode=3,p=>p.notes[0].selected.sha256="0".repeat(64),p=>p.notes[0].selected.manifest="pv2:manifest:sha256:"+"0".repeat(64),p=>p.notes[0].text="",p=>p.notes[0].extra=true,p=>p.notes.push(p.notes[0]),p=>p.notes.reverse(),p=>p.author="forged",p=>p.notes.find(n=>n.lines).lines.sha256="0".repeat(64),p=>p.notes.find(n=>n.lines).lines.end=2]){const v=JSON.parse(raw);mutate(v);await reject(()=>N.importNotes(resign(v),c,proofs))}
 await reject(()=>N.importNotes(raw.replace('{"schema":','{"schema":"duplicate","schema":'),c,proofs));await reject(()=>N.importNotes(raw.trim(),c,proofs));
 const tampered=JSON.parse(raw);tampered.notes[0].text="Different note";await reject(()=>N.importNotes(JSON.stringify(tampered)+"\n",c,proofs));
 const edited=resign(tampered);pass((await N.importNotes(edited,c,proofs)).some(n=>n.text==="Different note")); // Integrity only; not a signature.
 const t=Object.fromEntries(["base","left","right"].map(k=>[k,data.header[k]])),f=await P.collect(t,async(t,start,limit)=>({...data.header,strategy:"path-three-way-v1",base_policy:"verified-unique-maximal-common-ancestor",start,count:data.entries.length,next:null,entries:data.entries}));
 let choices=new Map(Object.entries(data.choices));choices.set("assets/mesh.bin","right");const next=await P.candidate(f,choices);await reject(()=>N.importNotes(raw,next,proofs));await reject(()=>N.create(next,"README.md",{start:1,end:1},"Old proof",proofs));
 // Exact CRLF/raw-byte line ranges on an independently constructed selected side.
 const bytes=utf("one\r\ntwo\nthree"),v={manifest:"pv2:manifest:sha256:"+"1".repeat(64),mode:0,kind:"regular",length:String(bytes.length),sha256:crypto.createHash("sha256").update(bytes).digest("hex")},cc={...c,entries:[{path:"lines.txt",chosen:v}]};
 const q=await N.proveLines(cc,"lines.txt",bytes);pass(q.lineCount===3&&await q.rangeDigest(1,2)===crypto.createHash("sha256").update("one\r\ntwo\n").digest("hex"));const tail=await q.rangeDigest(3,3);pass(tail===crypto.createHash("sha256").update("three").digest("hex"));bytes[0]=0;pass(await q.rangeDigest(1,2)===crypto.createHash("sha256").update("one\r\ntwo\n").digest("hex"));
 console.log("PASS "+checks+" portable review note checks; source-only, independent synthetic candidate and local byte proof.");
})().catch(e=>{console.error(e);process.exitCode=1});
