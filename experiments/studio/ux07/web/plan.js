"use strict";
// Browser-local, non-executing reviewed selections; input is never a path write.
const ResolutionPlan=(()=>{
 const MAX_PATHS=1024,MAX_BYTES=8*1024*1024, encoder=new TextEncoder(), modes=["regular","executable","symlink","directory-link"];
 const require=(value,msg="Invalid resolution plan.")=>{if(!value)throw new Error(msg);};
 const typed=(s,kind)=>typeof s==="string"&&new RegExp("^pv2:"+kind+":sha256:[0-9a-f]{64}$").test(s);
 const keys=(o,k)=>o!==null&&typeof o==="object"&&!Array.isArray(o)&&Object.keys(o).length===k.length&&k.every(x=>Object.hasOwn(o,x));
 const tuple=t=>{require(keys(t,["base","left","right"])&&["base","left","right"].every(k=>typed(t[k],"commit")),"Exact commit identities required.");return {base:t.base,left:t.left,right:t.right};};
 function path(p){require(typeof p==="string"&&p.length>0&&p.length<=4096&&/^[ -~]+$/.test(p)&&!/[\\:<>"|?*]/.test(p));
  for(const part of p.split("/")){require(part&&![".","..",".git",".pebble"].includes(part.toLowerCase())&&!/[. ]$/.test(part));require(!/^(CON|PRN|AUX|NUL|CLOCK\$|CONIN\$|CONOUT\$|COM[1-9]|LPT[1-9])$/i.test(part.split(".")[0].trimEnd()));}return p;}
 function side(s){if(s===null)return null;require(keys(s,["manifest","mode","kind","length","sha256"])&&typed(s.manifest,"manifest")&&Number.isInteger(s.mode)&&modes[s.mode]===s.kind&&typeof s.length==="string"&&/^(0|[1-9][0-9]{0,18})$/.test(s.length)&&BigInt(s.length)<=9223372036854775807n&&typeof s.sha256==="string"&&/^[0-9a-f]{64}$/.test(s.sha256));return Object.freeze({manifest:s.manifest,mode:s.mode,kind:s.kind,length:s.length,sha256:s.sha256});}
 const equal=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
 const semantic=(a,b)=>a===null||b===null?a===b:a.mode===b.mode&&a.length===b.length&&a.sha256===b.sha256;
 const unresolved=e=>e.decision==="conflict"||e.decision==="namespace-conflict";
 function fact(e){const p=path(e.path),base=side(e.base),left=side(e.left),right=side(e.right),candidate=side(e.candidate);require(base||left||right);
  let decision,expected;if(semantic(left,right)){decision=semantic(left,base)?"unchanged":"same-change";expected=left;}else if(semantic(left,base)){decision="take-topic";expected=right;}else if(semantic(right,base)){decision="take-target";expected=left;}else{decision="conflict";expected=null;}
  require(e.decision==="namespace-conflict"?(candidate===null&&(expected!==null||decision==="conflict")):e.decision===decision&&equal(candidate,expected),"Native facts are inconsistent.");
  return {path:p,decision:e.decision,base,left,right,candidate};
 }
 const sha=async string=>Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",encoder.encode(string))),b=>b.toString(16).padStart(2,"0")).join("");
 const canonical=x=>JSON.stringify(x);
 async function collect(triple,read){const t=tuple(triple);let header=null,start=0,entries=[],bytes=0;
  do{const page=await read(t,start,64);
   require(page.base===t.base&&page.left===t.left&&page.right===t.right&&page.strategy==="path-three-way-v1"&&page.base_policy==="verified-unique-maximal-common-ancestor");
   const h={...t,base_tree:page.base_tree,left_tree:page.left_tree,right_tree:page.right_tree,total:page.total,conflicts:page.conflicts,namespace_conflicts:page.namespace_conflicts,unchanged:page.unchanged,collision_groups:page.collision_groups};
   require(["base_tree","left_tree","right_tree"].every(k=>typed(h[k],"tree"))&&Number.isInteger(h.total)&&h.total>=0&&h.total<=MAX_PATHS,"Plan exceeds local 1,024-path cap or contains invalid metadata.");
   require(["conflicts","namespace_conflicts","unchanged","collision_groups"].every(k=>Number.isInteger(h[k])&&h[k]>=0&&h[k]<=2*MAX_PATHS));
   require(!header||equal(header,h),"Immutable page metadata differs.");header=h;
   const count=Math.min(64,h.total-start);require(page.start===start&&page.count===count&&Array.isArray(page.entries)&&page.entries.length===count&&page.next===(start+count<h.total?start+count:null));
   for(const raw of page.entries){const e=fact(raw);require(!entries.length||entries.at(-1).path<e.path,"Path order or duplicate invalid.");bytes+=encoder.encode(canonical(e)).length;require(bytes<=MAX_BYTES,"Plan fact byte cap exceeded.");entries.push(e);}
   start=page.next;
  }while(start!==null);
  for(const [decision,n] of [["conflict",header.conflicts],["namespace-conflict",header.namespace_conflicts],["unchanged",header.unchanged]])require(entries.filter(e=>e.decision===decision).length===n,"Native summary differs from complete pages.");
  require((header.namespace_conflicts>0)===(header.collision_groups>0));
  const digest=await sha(canonical({header,entries}));return Object.freeze({header:Object.freeze(header),entries:Object.freeze(entries.map(e=>Object.freeze(e))),facts_sha256:digest});
 }
 function evaluate(facts,choices){require(choices instanceof Map);const byPath=new Map();let pending=0;
  const selections=[],known=[];for(const e of facts.entries){if(!unresolved(e)){if(e.candidate)known.push(e.path);continue;}byPath.set(e.path,e);
   const choice=choices.get(e.path);if(choice===undefined){pending++;continue;}require(["base","left","right","delete"].includes(choice)&&(choice==="delete"||e[choice]!==null),"Choice must select an existing exact variant or explicit deletion.");
   const selected=choice==="delete"?null:side(e[choice]);selections.push({path:e.path,choice,selected});if(selected)known.push(e.path);
  }
  for(const k of choices.keys())require(byPath.has(k),"Independent candidate or unknown path cannot be edited.");
  // Compare all selected+independent paths. Shared directory spelling is significant.
  const spelling=new Map(),leaves=new Set(),prefixes=new Set(),collisions=new Set();
  for(const p of known){let prefix="";const parts=p.split("/");parts.forEach((part,i)=>{prefix+=(prefix?"/":"")+part;const key=prefix.toLowerCase(),old=spelling.get(key);if(old&&old!==prefix)collisions.add("Case alias: "+old+" / "+prefix);spelling.set(key,prefix);
    if(i===parts.length-1){if(leaves.has(key)||prefixes.has(key))collisions.add("File/directory collision: "+prefix);leaves.add(key);}else{if(leaves.has(key))collisions.add("File/directory collision: "+prefix);prefixes.add(key);}
   });}
  return {status:collisions.size?"blocked":pending?"partial":"complete",remaining:pending,collisions:[...collisions].sort(),selections};
 }
 async function serialize(facts,choices){const r=evaluate(facts,choices);require(r.status!=="blocked","Resolve namespace collisions before export.");const h=facts.header;
  const payload={schema:"pebble-studio-resolution-plan-v1",base:h.base,left:h.left,right:h.right,base_tree:h.base_tree,left_tree:h.left_tree,right_tree:h.right_tree,facts_sha256:facts.facts_sha256,status:r.status,remaining:r.remaining,selections:r.selections};
  const text=canonical({...payload,digest_sha256:await sha(canonical(payload))})+"\n";require(encoder.encode(text).length<=MAX_BYTES);return text;
 }
 async function importPlan(text,facts){require(typeof text==="string"&&encoder.encode(text).length<=MAX_BYTES,"Plan file too large.");let p;try{p=JSON.parse(text);}catch{throw new Error("Invalid plan JSON.");}
  require(p&&p.schema==="pebble-studio-resolution-plan-v1"&&Array.isArray(p.selections)&&p.selections.length<=MAX_PATHS,"Invalid plan schema or selection count.");
  require(["base","left","right","base_tree","left_tree","right_tree"].every(k=>p[k]===facts.header[k])&&p.facts_sha256===facts.facts_sha256,"Plan is stale: exact revisions, trees, or native facts differ.");
  const choices=new Map();for(const e of p.selections){require(keys(e,["path","choice","selected"])&&!choices.has(e.path),"Malformed or duplicate selection.");choices.set(e.path,e.choice);}
  // Exact canonical equality checks every digest, ID, typed selected variant, status,
  // unknown/duplicate field and order against independently reloaded native facts.
  require(text===await serialize(facts,choices),"Plan is stale, tampered, noncanonical, or has different native facts.");return choices;
 }
 const delta=(a,b)=>{if(!a&&!b)return "unchanged";if(!a)return "added";if(!b)return "removed";const mode=a.mode!==b.mode,content=a.length!==b.length||a.sha256!==b.sha256,repr=a.manifest!==b.manifest;return content?(mode?"content+mode":"content"):repr?(mode?"representation+mode":"representation"):mode?"mode":"unchanged";};
 // Pure read-only v2 tree wire, exactly matching format codec framing. No
 // object published, no raw data assembled, no repository path written.
 async function candidate(facts,choices){const r=evaluate(facts,choices);require(r.status==="complete","A complete collision-free plan is required.");
  const selections=new Map(r.selections.map(s=>[s.path,s])),rows=facts.entries.map(e=>{const s=selections.get(e.path),chosen=s?s.selected:e.candidate;return {path:e.path,provenance:s?"choice:"+s.choice:"independent:"+e.decision,chosen,base:e.base,left:e.left,right:e.right,left_delta:delta(e.left,chosen),right_delta:delta(e.right,chosen)};});
  const active=rows.filter(e=>e.chosen!==null);let payload=4;
  for(const e of active){path(e.path);side(e.chosen);payload+=38+encoder.encode(e.path).length;require(payload<=1048576,"Candidate exceeds native v2 tree metadata bound.");}
  const wire=new Uint8Array(13+payload),view=new DataView(wire.buffer);wire.set([80,66,50,0,4]);view.setBigUint64(5,BigInt(payload));view.setUint32(13,active.length);let off=17;
  for(const e of active){const p=encoder.encode(e.path);view.setUint32(off,p.length);off+=4;wire.set(p,off);off+=p.length;wire[off++]=e.chosen.mode;wire[off++]=3;const hash=e.chosen.manifest.slice(-64);for(let j=0;j<64;j+=2)wire[off++]=parseInt(hash.slice(j,j+2),16);}
  require(off===wire.length);
  const digest=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",wire)),b=>b.toString(16).padStart(2,"0")).join("");
  const plan=JSON.parse(await serialize(facts,choices));return {schema:"pebble-studio-browser-candidate-v1",plan_digest:plan.digest_sha256,facts_sha256:facts.facts_sha256,candidate_tree:"pv2:tree:sha256:"+digest,wire_sha256:digest,wire_bytes:wire.length,paths:rows.length,leaves:active.length,left_changed:rows.filter(e=>e.left_delta!=="unchanged").length,right_changed:rows.filter(e=>e.right_delta!=="unchanged").length,entries:rows};
 }
 return Object.freeze({MAX_PATHS,MAX_BYTES,collect,evaluate,serialize,importPlan,candidate});
})();
if(typeof module!=="undefined")module.exports=ResolutionPlan;
