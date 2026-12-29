"use strict";
const assert=require("node:assert/strict"), {execFileSync}=require("node:child_process"), P=require("./web/plan.js");
const data=JSON.parse(execFileSync("python3",["-B","-c","import json,reconcile_fixture as f;g=f.graph();del g['wires'];print(json.dumps(g))"],{cwd:__dirname,encoding:"utf8"}));
const t=data.ids,paths=Object.keys(data.dispositions).sort();
const entries=paths.map(path=>{const decision=data.dispositions[path],base=data.entries[t.base][path]??null,left=data.entries[t.left][path]??null,right=data.entries[t.right][path]??null,candidate=decision==="conflict"||decision==="namespace-conflict"?null:decision==="take-topic"?right:left;return {path,decision,base,left,right,candidate}});
function page(t,start,limit){const total=entries.length,count=Math.min(limit,total-start);return { ...t,base_tree:data.trees[t.base],left_tree:data.trees[t.left],right_tree:data.trees[t.right],strategy:"path-three-way-v1",base_policy:"verified-unique-maximal-common-ancestor",total,conflicts:3,namespace_conflicts:4,unchanged:2,collision_groups:2,start,count,next:start+count<total?start+count:null,entries:entries.slice(start,start+count)}}
let n=0;const check=(v)=>{assert(v);n++};const reject=async(fn)=>{await assert.rejects(fn);n++};const fail=(fn)=>{assert.throws(fn);n++};
(async()=>{
 const f=await P.collect(t,page);check(f.entries.length===12);check(f.facts_sha256.length===64);
 const empty=new Map(),partial=await P.serialize(f,empty);check(P.evaluate(f,empty).remaining===7);check(JSON.parse(partial).status==="partial");check((await P.importPlan(partial,f)).size===0);
 const c=new Map([["assets/mesh.bin","left"],["deleted.txt","delete"],["mode.txt","right"],["Folder/left.txt","left"],["folder/right.txt","delete"],["collision","delete"],["collision/child","right"]]);
 check(P.evaluate(f,c).status==="complete");const full=await P.serialize(f,c);check(full===await P.serialize(f,new Map([...c].reverse())));assert.deepEqual(await P.importPlan(full,f),new Map([...c].sort(([a],[b])=>a<b?-1:1)));n++;
 const invalid=new Map(c);invalid.set("folder/right.txt","right");check(P.evaluate(f,invalid).status==="blocked");await reject(()=>P.serialize(f,invalid));invalid.set("folder/right.txt","delete");invalid.set("collision","left");check(P.evaluate(f,invalid).status==="blocked");await reject(()=>P.serialize(f,invalid));
 for(const [p,k] of [["README.md","delete"],["missing","left"],["../foo","delete"],["deleted.txt","left"],["mode.txt","edit"]])fail(()=>P.evaluate(f,new Map([[p,k]])));
 for(const change of [p=>p.base=t.left,p=>p.facts_sha256="0".repeat(64),p=>p.digest_sha256="0".repeat(64),p=>p.remaining=1,p=>p.status="partial",p=>p.selections[0].selected.mode=3,p=>p.selections.push(p.selections[0]),p=>p.selections.reverse(),p=>p.unknown="x",p=>p.selections[0].path="README.md",p=>p.selections[0].choice="right"]){let x=JSON.parse(full);change(x);await reject(()=>P.importPlan(JSON.stringify(x)+"\n",f));}
 // An attacker who recalculates SHA-256 still cannot substitute evidence, a
 // locked path, or a falsely complete status; digest isn't an authorization.
 const resign=p=>{delete p.digest_sha256;return JSON.stringify({...p,digest_sha256:require("node:crypto").createHash("sha256").update(JSON.stringify(p)).digest("hex")})+"\n";};
 for(const edit of [p=>p.selections[0].selected.sha256="0".repeat(64),p=>p.base=t.left,p=>p.selections[0].path="README.md",p=>p.remaining=3]){const x=JSON.parse(full);edit(x);await reject(()=>P.importPlan(resign(x),f));}
 await reject(()=>P.importPlan(full.replace('{"schema":','{"schema":"duplicate","schema":'),f));await reject(()=>P.importPlan(full.trim(),f));await reject(()=>P.importPlan("{}",f));
 for(const mutate of [p=>p.base=t.right,p=>p.total=1025,p=>p.count=99,p=>p.next=0,p=>p.entries.reverse(),p=>p.entries[0].path="../bad",p=>p.entries[0].candidate.mode=7,p=>p.entries[0].decision="conflict",p=>p.conflicts=9])await reject(()=>P.collect(t,(...args)=>{const p=structuredClone(page(...args));mutate(p);return p;}));
 // Exercise cross-page collection, summary consistency and canonical ordering.
 const many=Array.from({length:130},(_,i)=>({...entries.find(e=>e.decision==="unchanged"),path:"p"+String(i).padStart(3,"0")}));
 const manyPage=(t,start,limit)=>({...page(t,0,64),total:many.length,conflicts:0,namespace_conflicts:0,unchanged:many.length,collision_groups:0,start,count:Math.min(limit,many.length-start),next:start+limit<many.length?start+limit:null,entries:many.slice(start,start+limit)});
 const m=await P.collect(t,manyPage);check(m.entries.length===130);check(P.evaluate(m,new Map()).status==="complete");
 await reject(()=>P.collect(t,(...a)=>{const p=manyPage(...a);if(p.start)p.right_tree=p.left_tree;return p;}));
 console.log("PASS "+n+" resolution plan checks (independent synthetic graph; no native invocation).");
})().catch(e=>{console.error(e);process.exitCode=1});
