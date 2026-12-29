"use strict";
// Personal inspection checklist for the exact browser candidate. This is
// self-reported review progress, not native verification, authorship,
// approval, a signature, or permission to apply anything.
const ReviewCoverage=(()=>{
 const MAX_BYTES=8*1024*1024,MAX_PATHS=1024,PAGE_SIZE=24,enc=new TextEncoder();
 const need=(value,message="Invalid review checklist.")=>{if(!value)throw new Error(message);};
 const json=JSON.stringify,sha=async text=>Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",enc.encode(text))),x=>x.toString(16).padStart(2,"0")).join("");
 const hash=x=>typeof x==="string"&&/^[0-9a-f]{64}$/.test(x),typed=(x,k)=>typeof x==="string"&&new RegExp("^pv2:"+k+":sha256:[0-9a-f]{64}$").test(x);
 const changed=e=>e.left_delta!=="unchanged"||e.right_delta!=="unchanged";
 const deltaSet=new Set(["unchanged","added","removed","content","mode","content+mode","representation","representation+mode"]);
 const modes=new Set(["all","changed","left","right","both","removed","uninspected"]);
 function identity(c,f){need(c?.schema==="pebble-studio-browser-candidate-v1"&&Array.isArray(c.entries)&&c.entries.length<=MAX_PATHS&&c.paths===c.entries.length&&hash(c.plan_digest)&&hash(c.facts_sha256)&&c.facts_sha256===f?.facts_sha256&&typed(c.candidate_tree,"tree"),"No exact complete browser candidate.");
  const trio=Object.fromEntries(["base","left","right"].map(k=>{need(typed(f.header[k],"commit"),"Invalid exact revisions.");return [k,f.header[k]];}));
  return {...trio,plan_digest:c.plan_digest,facts_sha256:c.facts_sha256,candidate_tree:c.candidate_tree};
 }
 function rows(c){need(Array.isArray(c?.entries)&&c.entries.length<=MAX_PATHS,"Review path limit.");const seen=new Set();for(const e of c.entries){need(typeof e.path==="string"&&e.path.length>0&&enc.encode(e.path).length<=4096&&!seen.has(e.path)&&deltaSet.has(e.left_delta)&&deltaSet.has(e.right_delta),"Invalid candidate rows.");seen.add(e.path);}return c.entries;}
 function marks(c,items){need(items instanceof Set&&items.size<=MAX_PATHS,"Invalid checklist marks.");const eligible=rows(c).filter(changed),paths=new Set(eligible.map(e=>e.path));need([...items].every(p=>paths.has(p)),"Checklist contains an unchanged or unknown path.");return eligible.filter(e=>items.has(e.path)).map(e=>e.path);}
 function view(c,items,mode="all",query="",page=0){need(modes.has(mode)&&typeof query==="string"&&enc.encode(query).length<=4096&&Number.isSafeInteger(page)&&page>=0,"Invalid checklist view.");const verified=new Set(marks(c,items)),all=rows(c),elig=all.filter(changed),q=query.toLowerCase();const passes=e=>{const l=e.left_delta!=="unchanged",r=e.right_delta!=="unchanged";return mode==="all"||mode==="changed"&&(l||r)||mode==="left"&&l||mode==="right"&&r||mode==="both"&&l&&r||mode==="removed"&&(e.left_delta==="removed"||e.right_delta==="removed")||mode==="uninspected"&&(l||r)&&!verified.has(e.path);};
  const filtered=all.filter(e=>passes(e)&&e.path.toLowerCase().includes(q)),pages=Math.max(1,Math.ceil(filtered.length/PAGE_SIZE)),p=Math.min(page,pages-1);
  return {changed:elig.length,inspected:verified.size,remaining:elig.length-verified.size,filtered:filtered.length,page:p,pages,rows:filtered.slice(p*PAGE_SIZE,(p+1)*PAGE_SIZE)};
 }
 async function serialize(c,f,items){const payload={schema:"pebble-studio-personal-review-checklist-v1",...identity(c,f),inspected_paths:marks(c,items)};const raw=json({...payload,digest_sha256:await sha(json(payload))})+"\n";need(enc.encode(raw).length<=MAX_BYTES,"Checklist export exceeds 8 MiB.");return raw;}
 async function reopen(raw,c,f){need(typeof raw==="string"&&raw.length<=MAX_BYTES&&enc.encode(raw).length<=MAX_BYTES,"Checklist exceeds 8 MiB.");let data;try{data=JSON.parse(raw);}catch{throw new Error("Malformed review checklist.");}
  const keys=["schema","base","left","right","plan_digest","facts_sha256","candidate_tree","inspected_paths","digest_sha256"],id=identity(c,f);need(data&&typeof data==="object"&&!Array.isArray(data)&&Object.keys(data).length===keys.length&&keys.every(k=>Object.hasOwn(data,k))&&data.schema==="pebble-studio-personal-review-checklist-v1","Unknown or malformed checklist fields.");need(Object.entries(id).every(([k,v])=>data[k]===v),"Checklist belongs to a different exact candidate or revision triple.");need(Array.isArray(data.inspected_paths)&&data.inspected_paths.length<=MAX_PATHS&&data.inspected_paths.every(p=>typeof p==="string")&&hash(data.digest_sha256),"Invalid checklist paths.");const items=new Set(data.inspected_paths);need(items.size===data.inspected_paths.length,"Duplicate checklist path.");need(raw===await serialize(c,f,items),"Noncanonical or altered checklist.");return items;
 }
 return Object.freeze({MAX_BYTES,PAGE_SIZE,changed,identity,view,serialize,reopen});
})();
if(typeof module!=="undefined")module.exports=ReviewCoverage;
