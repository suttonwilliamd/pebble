"use strict";
const $=id=>document.getElementById(id),status=$("status"),meta=$("metadata"),profile=$("revision"),base=$("base");
let model=null,busy=false,selectedPath=null,pageStart=0,pageNext=null;
const PAGE_SIZE=2;
const REVIEW_PAGE_SIZE=2;
let reviewStart=0,reviewNext=null,reviewPair=null;
const controls=()=>[$("reload"),profile,base,$("history"),$("log"),$("show"),$("diff"),$("review"),$("review-prev"),$("review-next"),$("commit-meta"),$("prev-page"),$("next-page"),...$("paths").querySelectorAll("button"),...$("review-cards").querySelectorAll("button")];
function setBusy(value){busy=value;controls().forEach(x=>x.disabled=value);if(!value){$("prev-page").disabled=pageStart===0;$("next-page").disabled=pageNext===null;$("review-prev").disabled=reviewStart===0;$("review-next").disabled=reviewNext===null;for(const el of $("review-cards").querySelectorAll("button[data-ineligible]"))el.disabled=true;}}
function message(text,error=false){status.textContent=text;status.classList.toggle("error",error);}
function clearOutput(title="Choose a read"){ $("detail-title").textContent=title;$("detail-info").textContent="Select a known fixture path or an exact revision read.";$("output").hidden=true;$("out").textContent="";$("out-meta").textContent=""; }
function add(parent,tag,value){const el=document.createElement(tag);el.textContent=value;parent.appendChild(el);return el;}
function short(id){return id.slice(0,26)+"…"+id.slice(-12);}
async function read(path,params={}){
 const url=new URL(path,location.origin);for(const [k,v] of Object.entries(params))url.searchParams.append(k,v);
 const response=await fetch(url,{cache:"no-store",credentials:"omit",redirect:"error"});
 const data=await response.json();
 if(!response.ok)throw new Error(data?.error?.message||"Read-only fixture request failed.");
 if(data.schema!=="pebble-studio-read-v1"||!data.data)throw new Error("Unexpected adapter response.");
 return data.data;
}
function render(d){
 clearReview();
 model=d;$("branch").textContent=d.head.branch;$("head").textContent=d.head.commit;$("headstate").textContent=d.head.state;
 $("refs").replaceChildren();for(const r of d.refs){const el=add($("refs"),"div",r.name);add(el,"code",r.object_id);}
 $("source").textContent=d.source_revision;$("launcher").textContent=d.bundle_launcher_sha256;
 for(const select of [profile,base]){select.replaceChildren();for(const id of d.history_newest_first){const el=document.createElement("option");el.value=id;el.textContent=short(id);el.title=id;select.appendChild(el);}}
 if(base.options.length>1)base.selectedIndex=1;
 $("paths-origin").textContent=d.paths_origin;$("scope").textContent=d.scope+"; "+d.verification_scope;
 $("unsupported").replaceChildren();for(const c of d.unsupported)add($("unsupported"),"li",c);
 $("paths").replaceChildren();pageStart=0;pageNext=null;
 selectedPath=null;meta.hidden=false;clearOutput(); 
}
async function load(){
 if(busy)return;setBusy(true);message("Reading native HEAD, reference catalog, and exact current history.");meta.hidden=true;clearOutput();
 try{const d=await read("/api/repository");render(d);await drawTree(0);message("Actual native metadata returned from the generated fixture. Each response is scoped and read-only.");}
 catch(e){model=null;message(e.message,true);}
 finally{setBusy(false);}
}
function highlightPath(){for(const b of $("paths").querySelectorAll("button"))b.setAttribute("aria-pressed",String(b.textContent===selectedPath));}
async function operation(title,path,params,format){
 if(busy||!model)return;setBusy(true);clearOutput(title);message("Reading actual native output…");
 try{const d=await read(path,params);const shown=format(d);$("detail-info").textContent=shown.info;$("out-meta").textContent=shown.meta;$("out").textContent=shown.text;$("output").hidden=false;message("Native read completed. Not an independent full-repository audit.");}
 catch(e){clearOutput(title);message(e.message,true);}
 finally{setBusy(false);}
}
const opaque=d=>({info:d.revision?"Exact revision "+d.revision:"Exact base "+d.base+" → target "+d.target,meta:d.format+" · "+d.byte_length+" bytes · SHA-256 "+d.sha256,text:d.text||"[Native diff returned no bytes]"});
function runFile(path){selectedPath=path;highlightPath();operation("Stored leaf: "+path,"/api/file",{revision:profile.value,path},d=>({info:"Exact revision "+d.revision+" · stored leaf bytes; mode not reported",meta:d.byte_length+" bytes · SHA-256 "+d.sha256+" · "+d.representation,text:d.representation==="utf8-text"?d.text:"Hex preview of first "+d.prefix_bytes+" bytes:\n"+d.prefix_hex}));}
$("reload").addEventListener("click",load);
$("history").addEventListener("click",()=>operation("Ordered history","/api/history",{revision:profile.value},d=>({info:"Exact revision "+d.revision,meta:"Native canonical IDs, deterministic ordered history",text:d.history_newest_first.join("\n")})));
$("log").addEventListener("click",()=>operation("Native log","/api/log",{revision:profile.value},opaque));
$("show").addEventListener("click",()=>operation("Native commit view","/api/show",{revision:profile.value},opaque));
$("diff").addEventListener("click",()=>operation("Native immutable diff","/api/diff",{base:base.value,target:profile.value},opaque));
async function drawTree(start){
 const d=await read("/api/tree-page",{revision:profile.value,start:String(start),limit:String(PAGE_SIZE)});
 pageStart=d.start;pageNext=d.next;$("tree-id").replaceChildren();add($("tree-id"),"code",d.tree);
 $("paths").replaceChildren();
 for(const e of d.entries){
  const wrap=add($("paths"),"div","");
  const button=add(wrap,"button",e.path);button.type="button";button.setAttribute("aria-pressed","false");button.disabled=busy;
  button.addEventListener("click",()=>runFile(e.path));
  add(wrap,"small",e.kind+" · "+e.length+" bytes");add(wrap,"code",e.manifest);
 }
 $("page-meta").textContent=(d.total?d.start+1:0)+"–"+(d.start+d.count)+" of "+d.total+" committed leaves";
 selectedPath=null;highlightPath();
}
async function changePage(start){
 if(busy)return;setBusy(true);clearOutput("Revision or page changed");$("paths").replaceChildren();$("tree-id").replaceChildren();$("page-meta").textContent="Reading…";
 try{await drawTree(start);message("Verified native committed tree page.");}catch(e){pageStart=0;pageNext=null;message(e.message,true);}
 finally{setBusy(false);}
}
$("prev-page").addEventListener("click",()=>changePage(Math.max(0,pageStart-PAGE_SIZE)));
$("next-page").addEventListener("click",()=>{if(pageNext!==null)changePage(pageNext);});
$("commit-meta").addEventListener("click",()=>operation("Native structured commit","/api/commit-meta",{revision:profile.value},d=>({info:"Exact revision "+d.revision,meta:"Canonical commit record; seconds shown as exact 64-bit decimal bit string",text:JSON.stringify(d,null,2)})));
profile.addEventListener("change",()=>{clearReview();changePage(0);});
base.addEventListener("change",()=>{clearReview();clearOutput("Diff base changed");});
function clearReview(){
 reviewStart=0;reviewNext=null;reviewPair=null;$("review-panel").hidden=true;
 $("review-summary").textContent="";$("review-identities").replaceChildren();$("review-cards").replaceChildren();$("review-matches").replaceChildren();
}
const classes={"added":"Added","removed":"Removed","content":"Content changed","mode":"Mode changed","content+mode":"Content and mode changed","representation":"Storage representation changed; byte identity unchanged","representation+mode":"Mode and storage representation changed; byte identity unchanged"};
function showSide(parent,label,side){
 const box=add(parent,"div","");box.className="review-side";add(box,"strong",label);
 if(!side){add(box,"p","Absent at this exact revision");return;}
 add(box,"p",side.kind+" · "+side.length+" stored bytes");add(box,"small","Manifest");add(box,"code",side.manifest);
 add(box,"small","Content SHA-256");add(box,"code",side.sha256);
}
function reviewPatch(entry,pair){
 if(reviewPair!==pair||pair.base!==base.value||pair.target!==profile.value)return;
 operation("Selected native patch: "+entry.path,"/api/review-patch",{base:pair.base,target:pair.target,path:entry.path},opaque);
}
async function drawReview(start){
 if(busy||!model)return;
 const pair={base:base.value,target:profile.value};setBusy(true);clearOutput("Choose a change to inspect");clearReview();
 $("review-panel").hidden=false;$("review-summary").textContent="Reading exact committed trees…";message("Reading bounded native review metadata…");
 try{
  const d=await read("/api/review-page",{...pair,start:String(start),limit:String(REVIEW_PAGE_SIZE)});
  if(d.base!==pair.base||d.target!==pair.target||base.value!==pair.base||profile.value!==pair.target)throw new Error("Revision pair changed.");
  reviewPair=pair;reviewStart=d.start;reviewNext=d.next;
  $("review-summary").textContent=d.total+" changed paths · "+d.unchanged+" identical entries · "+(d.total?d.start+1:0)+"–"+(d.start+d.count)+" of "+d.total;
  add($("review-identities"),"small","Base tree");add($("review-identities"),"code",d.base_tree);add($("review-identities"),"small","Target tree");add($("review-identities"),"code",d.target_tree);
  for(const e of d.entries){
   const card=add($("review-cards"),"article","");card.className="review-card";add(card,"h3",e.path);add(card,"p",classes[e.change]||e.change);
   const sides=add(card,"div","");sides.className="review-sides";showSide(sides,"Before",e.old);showSide(sides,"After",e.new);
   if(e.old&&e.new){const delta=BigInt(e.new.length)-BigInt(e.old.length);add(card,"p","Stored length change: "+(delta>0n?"+":"")+delta.toString()+" bytes");}
   if(e.preview_policy==="bounded-native-patch"){
    const button=add(card,"button","Inspect bounded native patch");button.type="button";button.setAttribute("aria-label","Inspect bounded native patch for "+e.path);
    button.addEventListener("click",()=>reviewPatch(e,pair));
   }else{
    add(card,"p",e.preview_policy==="metadata-only-large"?"Large asset: metadata-only here (native patch preview limit 64 KiB per side). No transfer or affected-byte estimate.":"Link entry: metadata-only; no dereference.");
   }
  }
  if(d.same_content_candidates===null)add($("review-matches"),"p","Same-content path matching is omitted until a complete bounded result is available. No rename inferred.");
  else for(const c of d.same_content_candidates){add($("review-matches"),"p","Identical stored content/mode candidate, not a proven rename: "+c.removed.join(", ")+" → "+c.added.join(", ")+(c.ambiguous?" (ambiguous)":""));}
  message("Actual native historical review returned. This is not a collaborative review or a full unrelated-object audit.");
 }catch(e){clearReview();message(e.message,true);}
 finally{setBusy(false);}
}
$("review").addEventListener("click",()=>drawReview(0));
$("review-prev").addEventListener("click",()=>drawReview(Math.max(0,reviewStart-REVIEW_PAGE_SIZE)));
$("review-next").addEventListener("click",()=>{if(reviewNext!==null)drawReview(reviewNext);});
load();
