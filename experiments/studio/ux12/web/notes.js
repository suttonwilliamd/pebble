"use strict";
// Portable review annotations. No signing, author identity, approval,
// code execution, repository storage, network request or localStorage.
const ReviewNotes=(()=>{
 const MAX_NOTES=128,MAX_BYTES=262144,MAX_TEXT=1000,MAX_LINE_FILE=65536,MAX_PROOF_FILES=32,enc=new TextEncoder(),proofTokens=new WeakSet();
 const need=(b,m="Invalid review notes.")=>{if(!b)throw new Error(m);};
 const hash=s=>typeof s==="string"&&/^[0-9a-f]{64}$/.test(s);
 const exactID=(s,k)=>typeof s==="string"&&new RegExp("^pv2:"+k+":sha256:[0-9a-f]{64}$").test(s);
 const keys=(o,k)=>o!==null&&typeof o==="object"&&!Array.isArray(o)&&Object.keys(o).length===k.length&&k.every(x=>Object.hasOwn(o,x));
 const sha=async b=>Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",typeof b==="string"?enc.encode(b):b)),x=>x.toString(16).padStart(2,"0")).join("");
 const canonical=x=>JSON.stringify(x);
 function context(c){need(c&&c.schema==="pebble-studio-browser-candidate-v1"&&hash(c.plan_digest)&&hash(c.facts_sha256)&&exactID(c.candidate_tree,"tree")&&Array.isArray(c.entries)&&c.entries.length<=1024,"Complete candidate required.");return {plan_digest:c.plan_digest,facts_sha256:c.facts_sha256,candidate_tree:c.candidate_tree};}
 function selected(c,path){context(c);need(typeof path==="string");const hits=c.entries.filter(e=>e.path===path);need(hits.length===1&&hits[0].chosen,"Select an existing proposed file, not a deletion or unknown path.");const s=hits[0].chosen;
  need(exactID(s.manifest,"manifest")&&typeof s.length==="string"&&/^(0|[1-9][0-9]{0,18})$/.test(s.length)&&Number.isInteger(s.mode)&&s.mode>=0&&s.mode<=3&&s.kind===["regular","executable","symlink","directory-link"][s.mode]&&hash(s.sha256));
  return {manifest:s.manifest,mode:s.mode,kind:s.kind,length:s.length,sha256:s.sha256};}
 function same(a,b){return canonical(a)===canonical(b);}
 async function proveLines(c,path,raw){const s=selected(c,path);need(s.mode<=1,"Line anchors only for regular/executable text.");
  need(raw instanceof Uint8Array&&raw.length<=MAX_LINE_FILE&&BigInt(raw.length)===BigInt(s.length),"Local file size differs or exceeds 64 KiB line-preview limit.");
  need(await sha(raw)===s.sha256,"Local bytes differ from exact candidate content.");
  let decoded;try{decoded=new TextDecoder("utf-8",{fatal:true,ignoreBOM:true}).decode(raw);}catch{throw new Error("File is not valid UTF-8; use a whole-file note.");}
  need(!/[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]/u.test(decoded)&&! /\r(?!\n)/u.test(decoded),"Unsupported text controls; use whole-file notes.");
  const lines=[];let start=0;for(let i=0;i<raw.length;i++)if(raw[i]===10){lines.push([start,i+1]);start=i+1;}if(start<raw.length)lines.push([start,raw.length]);
  const table=Object.freeze(lines.map(x=>Object.freeze(x)));const bytes=raw.slice();
  // The raw bytes remain in closure, never exposed as a mutable proof field.
  const proof=Object.freeze({context:Object.freeze(context(c)),path,selected:Object.freeze(s),lineCount:table.length,text:decoded,async rangeDigest(start,end){
   need(Number.isSafeInteger(start)&&Number.isSafeInteger(end)&&start>=1&&end>=start&&end<=table.length,"Line range is outside verified local text.");
   return sha(bytes.subarray(table[start-1][0],table[end-1][1]));
  }});proofTokens.add(proof);return proof;
 }
 function textValue(text){need(typeof text==="string"&&text.trim().length>0&&enc.encode(text).length<=MAX_TEXT&&!/[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]/u.test(text)&&!/[\ud800-\udfff]/u.test(text),"Note text must be nonempty, valid Unicode, ≤1000 UTF-8 bytes.");return text;}
 async function create(c,path,range,text,proofs){const ctx=context(c),s=selected(c,path);text=textValue(text);let anchor=null;
  if(range!==null){need(proofs instanceof Map&&proofs.size<=MAX_PROOF_FILES,"At most 32 independently verified local text files.");need(keys(range,["start","end"]),"Invalid line range.");const proof=proofs.get(path);
   need(proof&&proofTokens.has(proof)&&same(proof.context,ctx)&&same(proof.selected,s)&&proof.path===path,"Attach the matching local text file to verify line anchors.");
   const digest=await proof.rangeDigest(range.start,range.end);anchor={start:range.start,end:range.end,sha256:digest};
  }
  return {path,selected:s,lines:anchor,text};
 }
 const cmp=(a,b)=>{const x=enc.encode(canonical(a)),y=enc.encode(canonical(b));for(let i=0;i<Math.min(x.length,y.length);i++)if(x[i]!==y[i])return x[i]-y[i];return x.length-y.length;};
 async function serialize(c,notes,proofs){const ctx=context(c);need(Array.isArray(notes)&&notes.length<=MAX_NOTES,"Maximum 128 review notes.");
  const verified=[];for(const note of notes){need(keys(note,["path","selected","lines","text"]),"Review note fields invalid.");const range=note.lines===null?null:{start:note.lines?.start,end:note.lines?.end};
   const v=await create(c,note.path,range,note.text,proofs);need(same(v,note),"Review note anchor differs from selected verified content.");verified.push(v);}
  verified.sort(cmp);for(let i=1;i<verified.length;i++)need(!same(verified[i-1],verified[i]),"Duplicate review note.");
  const payload={schema:"pebble-studio-review-notes-v1",...ctx,notes:verified};
  const out=canonical({...payload,digest_sha256:await sha(canonical(payload))})+"\n";need(enc.encode(out).length<=MAX_BYTES,"Review notes file limit exceeded.");return out;
 }
 async function importNotes(raw,c,proofs){const ctx=context(c);need(typeof raw==="string"&&enc.encode(raw).length<=MAX_BYTES,"Review notes file too large.");let p;try{p=JSON.parse(raw);}catch{throw new Error("Invalid review notes JSON.");}
  need(p&&p.schema==="pebble-studio-review-notes-v1","Unknown review notes format.");
  need(p.plan_digest===ctx.plan_digest&&p.facts_sha256===ctx.facts_sha256&&p.candidate_tree===ctx.candidate_tree,"Stale review notes: exact plan, facts or tree differs.");
  need(Array.isArray(p.notes)&&p.notes.length<=MAX_NOTES,"Review notes count limit.");
  need(raw===await serialize(c,p.notes,proofs),"Review notes digest, canonical bytes or fields differ.");return p.notes;
 }
 async function nativeProof(c,triple,path,response){const ctx=context(c),s=selected(c,path);
  need(keys(response,["base","left","right","plan_digest","facts_sha256","candidate_tree","path","selected","bytes_hex"])&&["base","left","right"].every(k=>exactID(triple[k],"commit")&&response[k]===triple[k])&&response.path===path&&response.plan_digest===ctx.plan_digest&&response.facts_sha256===ctx.facts_sha256&&response.candidate_tree===ctx.candidate_tree&&same(response.selected,s),"Native candidate text identity differs.");
  const h=response.bytes_hex;need(typeof h==="string"&&h.length<=2*MAX_LINE_FILE&&/^(?:[0-9a-f]{2})*$/.test(h),"Native text byte framing invalid.");
  const bytes=new Uint8Array(h.length/2);for(let i=0;i<bytes.length;i++)bytes[i]=parseInt(h.slice(2*i,2*i+2),16);
  // Reuse the independent raw digest/size, UTF-8 and exact line proof.
  return proveLines(c,path,bytes);
 }
 return Object.freeze({MAX_NOTES,MAX_BYTES,MAX_TEXT,MAX_LINE_FILE,MAX_PROOF_FILES,selected,proveLines,nativeProof,create,serialize,importNotes});
})();
if(typeof module!=="undefined")module.exports=ReviewNotes;
