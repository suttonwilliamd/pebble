"use strict";
// Closed, canonical, browser-local session envelope. No auth or authority.
// The only external input to proof verification is the already pinned native
// candidate-file read callback. No root/session token/raw content in envelope.
const ReviewHandoff=(()=>{
 const P=typeof module!=="undefined"?require("./plan.js"):ResolutionPlan;
 const N=typeof module!=="undefined"?require("./notes.js"):ReviewNotes;
 const MAX_BYTES=2*(P.MAX_BYTES+N.MAX_BYTES)+4096,enc=new TextEncoder();
 const need=(b,m="Invalid review handoff.")=>{if(!b)throw new Error(m);};
 const json=JSON.stringify;
 const sha=async text=>Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",enc.encode(text))),v=>v.toString(16).padStart(2,"0")).join("");
 const keys=(o,k)=>o!==null&&typeof o==="object"&&!Array.isArray(o)&&Object.keys(o).length===k.length&&k.every(x=>Object.hasOwn(o,x));
 const HKEYS=["schema","base","left","right","candidate_tree","plan_digest","facts_sha256","plan_json","notes_json","digest_sha256"];
 const typed=(s,k)=>typeof s==="string"&&new RegExp("^pv2:"+k+":sha256:[0-9a-f]{64}$").test(s);
 const hash=s=>typeof s==="string"&&/^[0-9a-f]{64}$/.test(s);
 function bounded(raw,max){need(typeof raw==="string"&&raw.length<=max&&enc.encode(raw).length<=max,"Review handoff size limit exceeded.");return raw;}
 function parse(raw,max){bounded(raw,max);try{return JSON.parse(raw);}catch{throw new Error("Malformed review handoff JSON.");}}
 function triple(facts){return Object.fromEntries(["base","left","right"].map(k=>[k,facts.header[k]]));}
 function recipe(facts,choices){
  const manual=facts.entries.filter(e=>e.decision==="conflict"||e.decision==="namespace-conflict");
  need(manual.length<=64,"Handoff native proof supports at most 64 explicit conflicts.");
  const codes=manual.map(e=>({base:"b",left:"l",right:"r",delete:"d"})[choices.get(e.path)]);
  need(codes.every(x=>typeof x==="string")&&P.evaluate(facts,choices).status==="complete","A complete collision-free plan is required for handoff.");
  return codes.join("")||"none";
 }
 function payload(f,c,plan,notes){return {schema:"pebble-studio-review-handoff-v1",...triple(f),candidate_tree:c.candidate_tree,plan_digest:c.plan_digest,facts_sha256:c.facts_sha256,plan_json:plan,notes_json:notes};}
 async function seal(f,c,plan,notes){const v=payload(f,c,plan,notes);return bounded(json({...v,digest_sha256:await sha(json(v))})+"\n",MAX_BYTES);}
 function eligible(e){return e?.chosen&&e.chosen.mode<=1&&BigInt(e.chosen.length)<=BigInt(N.MAX_LINE_FILE);}
 async function prove(f,c,choices,notes,readCandidate){
  need(typeof readCandidate==="function","Native candidate read unavailable.");
  need(Array.isArray(notes)&&notes.length<=N.MAX_NOTES,"Review notes count limit.");
  const paths=new Set();
  for(const n of notes){need(keys(n,["path","selected","lines","text"])&&typeof n.path==="string","Invalid note fields.");const side=N.selected(c,n.path);need(json(side)===json(n.selected),"Note path or selected variant differs.");if(n.lines!==null){need(keys(n.lines,["start","end","sha256"])&&Number.isSafeInteger(n.lines.start)&&Number.isSafeInteger(n.lines.end)&&n.lines.start>=1&&n.lines.end>=n.lines.start&&hash(n.lines.sha256),"Invalid line anchor.");paths.add(n.path);}}
  need(paths.size<=N.MAX_PROOF_FILES,"At most 32 distinct native line proofs.");
  // Even whole-file-only or zero-note handoffs require a native full-recipe
  // witness; if the first bounded regular/executable leaf is not supported
  // text, use standalone artifacts instead. Never silently downgrade.
  if(!paths.size){const e=c.entries.find(eligible);need(e,"No bounded text witness. Use standalone exports.");paths.add(e.path);}
  const r=recipe(f,choices),t=triple(f),proofs=new Map();
  for(const path of [...paths].sort()){const e=c.entries.find(x=>x.path===path);need(eligible(e),"Unsupported native line proof. Use standalone exports.");const response=await readCandidate(t,r,path);proofs.set(path,await N.nativeProof(c,t,path,response));}
  return proofs;
 }
 async function prepare(f,choices,notes,readCandidate){
  const c=await P.candidate(f,choices),plan=await P.serialize(f,choices);
  const proofs=await prove(f,c,choices,notes,readCandidate);
  const noteRaw=await N.serialize(c,notes,proofs);
  const raw=await seal(f,c,plan,noteRaw);
  return {raw,candidate:c,choices:new Map(choices),notes:await N.importNotes(noteRaw,c,proofs),proofs};
 }
 async function reopen(raw,f,readCandidate){
  const v=parse(raw,MAX_BYTES);need(keys(v,HKEYS)&&v.schema==="pebble-studio-review-handoff-v1","Unknown or malformed handoff fields.");
  need(["base","left","right"].every(k=>typed(v[k],"commit")&&v[k]===f.header[k]),"Stale handoff: startup revision triple differs.");
  need(typed(v.candidate_tree,"tree")&&hash(v.plan_digest)&&hash(v.facts_sha256)&&hash(v.digest_sha256)&&v.facts_sha256===f.facts_sha256,"Stale or malformed exact handoff identity.");
  bounded(v.plan_json,P.MAX_BYTES);bounded(v.notes_json,N.MAX_BYTES);
  const outer={schema:v.schema,base:v.base,left:v.left,right:v.right,candidate_tree:v.candidate_tree,plan_digest:v.plan_digest,facts_sha256:v.facts_sha256,plan_json:v.plan_json,notes_json:v.notes_json};
  need(raw===json({...outer,digest_sha256:await sha(json(outer))})+"\n","Noncanonical or tampered handoff envelope.");
  const choices=await P.importPlan(v.plan_json,f),c=await P.candidate(f,choices);
  need(c.candidate_tree===v.candidate_tree&&c.plan_digest===v.plan_digest,"Candidate identity differs.");
  const n=parse(v.notes_json,N.MAX_BYTES);
  need(keys(n,["schema","plan_digest","facts_sha256","candidate_tree","notes","digest_sha256"])&&n.schema==="pebble-studio-review-notes-v1"&&n.plan_digest===c.plan_digest&&n.facts_sha256===c.facts_sha256&&n.candidate_tree===c.candidate_tree&&hash(n.digest_sha256),"Notes do not match exact candidate.");
  const notePayload={schema:n.schema,plan_digest:n.plan_digest,facts_sha256:n.facts_sha256,candidate_tree:n.candidate_tree,notes:n.notes};
  need(v.notes_json===json({...notePayload,digest_sha256:await sha(json(notePayload))})+"\n","Noncanonical or tampered notes.");
  const proofs=await prove(f,c,choices,n.notes,readCandidate),notes=await N.importNotes(v.notes_json,c,proofs);
  need(raw===await seal(f,c,await P.serialize(f,choices),await N.serialize(c,notes,proofs)),"Handoff reserialization differs.");
  return {raw,candidate:c,choices,notes,proofs};
 }
 return Object.freeze({MAX_BYTES,prepare,reopen});
})();
if(typeof module!=="undefined")module.exports=ReviewHandoff;
