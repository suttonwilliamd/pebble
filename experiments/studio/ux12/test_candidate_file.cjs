"use strict";
const assert=require("node:assert/strict"),{execFileSync}=require("node:child_process"),N=require("./web/notes.js");
const data=JSON.parse(execFileSync("python3",["-B","-c","import json,native_resolution as n,candidate_file as f,test_candidate_file as t,reconcile_fixture as r;h,e=n.facts();ids=[h[k] for k in ['base','left','right']];_,c,s=f.recipe_plan(*ids,t.recipe(n.COMPLETE),'README.md');raw=t.raw_data(r.graph(),s);print(json.dumps({'candidate':c,'triple':dict(zip(['base','left','right'],ids)),'response':f.parse(t.wire(*ids,'README.md',c,s,raw),*ids,'README.md',c,s)}))"],{cwd:__dirname,encoding:"utf8"}));
let checks=0;const pass=v=>{assert(v);checks++};const reject=async fn=>{await assert.rejects(fn);checks++};
(async()=>{const {candidate:c,triple:t,response:r}=data;const proof=await N.nativeProof(c,t,"README.md",r);pass(proof.text==="common\n"&&proof.lineCount===1);const note=await N.create(c,"README.md",{start:1,end:1},"Verified candidate line",new Map([["README.md",proof]]));pass(note.lines.sha256===r.selected.sha256);
for(const key of ["base","left","right","plan_digest","facts_sha256","candidate_tree","path"]){await reject(()=>N.nativeProof(c,t,"README.md",{...r,[key]:"wrong"}))}
for(const bytes_hex of ["",r.bytes_hex+"00","gg",r.bytes_hex.toUpperCase(),"00".repeat(65537)])await reject(()=>N.nativeProof(c,t,"README.md",{...r,bytes_hex}));
await reject(()=>N.nativeProof(c,t,"README.md",{...r,selected:{...r.selected,mode:1}}));await reject(()=>N.nativeProof(c,t,"README.md",{...r,extra:true}));
pass((await N.importNotes(await N.serialize(c,[note],new Map([["README.md",proof]])),c,new Map([["README.md",proof]]))).length===1);
console.log("PASS "+checks+" source-only independent native-response identity, byte and line proof checks.");})().catch(e=>{console.error(e);process.exitCode=1});
