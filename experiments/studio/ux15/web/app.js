"use strict";
const $=id=>document.getElementById(id),status=$("status"),meta=$("metadata"),profile=$("revision"),base=$("base");
let model=null,busy=false,selectedPath=null,pageStart=0,pageNext=null;
const sessionMatch=/^#session=([0-9a-f]{64})$/.exec(location.hash);const sessionToken=sessionMatch?sessionMatch[1]:null;if(sessionToken)history.replaceState(null,"",location.pathname);
const PAGE_SIZE=2;
const REVIEW_PAGE_SIZE=2;
let reviewStart=0,reviewNext=null,reviewPair=null;
const CONFLICT_PAGE_SIZE=4;let conflictStart=0,conflictNext=null;
const controls=()=>[$("reload"),profile,base,$("history"),$("log"),$("show"),$("diff"),$("review"),$("review-prev"),$("review-next"),$("conflict-base"),$("conflict-left"),$("conflict-right"),$("conflict-inspect"),$("conflict-prev"),$("conflict-next"),$("commit-meta"),$("prev-page"),$("next-page"),...$("paths").querySelectorAll("button"),...$("review-cards").querySelectorAll("button")];
function setBusy(value){busy=value;controls().forEach(x=>x.disabled=value);if(!value){$("prev-page").disabled=pageStart===0;$("next-page").disabled=pageNext===null;$("review-prev").disabled=reviewStart===0;$("review-next").disabled=reviewNext===null;$("conflict-prev").disabled=conflictStart===0;$("conflict-next").disabled=conflictNext===null;for(const el of $("review-cards").querySelectorAll("button[data-ineligible]"))el.disabled=true;}if(typeof updatePlanControls==="function")updatePlanControls();}
function message(text,error=false){status.textContent=text;status.classList.toggle("error",error);}
function clearOutput(title="Choose a read"){ $("detail-title").textContent=title;$("detail-info").textContent="Select a known fixture path or an exact revision read.";$("output").hidden=true;$("out").textContent="";$("out-meta").textContent=""; }
function add(parent,tag,value){const el=document.createElement(tag);el.textContent=value;parent.appendChild(el);return el;}
function short(id){return id.slice(0,26)+"…"+id.slice(-12);}
async function read(path,params={}){
 const url=new URL(path,location.origin);for(const [k,v] of Object.entries(params))url.searchParams.append(k,v);
 const response=await fetch(url,{cache:"no-store",credentials:"omit",redirect:"error",headers:sessionToken?{"X-Pebble-Session":sessionToken}:{}});
 const data=await response.json();
 if(!response.ok)throw new Error(data?.error?.message||"Read-only fixture request failed.");
 if(data.schema!=="pebble-studio-read-v1"||!data.data)throw new Error("Unexpected adapter response.");
 return data.data;
}
function render(d){
 clearReview();clearConflict();resetPlan();
 model=d;
 if(d.mode==="local-review"){
  $("mode-badge").textContent="LOCAL REPOSITORY · READ ONLY";$("mode-intro").querySelector("h1").textContent="Review an exact local revision triple";$("mode-intro").querySelector("p:last-child").textContent="Owner-local, quiescent Pebble repository. This session cannot change repository, revision IDs, source files, branches or merge state.";
  $("reload").textContent="Reload pinned review metadata";$("fixture-metadata").hidden=true;$("fixture-work").hidden=true;$("fixture-output-scope").hidden=true;
  $("conflict-intro").textContent="Native read-only path-level MR01 preview on the exact startup base and tips. No checkout, merge or approval.";$("conflict-boundary").textContent="The startup triple is immutable. Restart the CLI to select other revisions. Maximum 1,024 union paths.";$("conflict-details").textContent="Existing path-level variants only, not a merge. No inferred content type, text merge, rename, or asset edit.";
  for(const [name,key] of [["conflict-base","base"],["conflict-left","left"],["conflict-right","right"]]){const select=$(name);select.replaceChildren();const id=d.reconciliation_fixture[key];const el=add(select,"option",short(id));el.value=id;el.title=id;}
  $("scope").textContent=d.scope+"; "+d.verification_scope;$("unsupported").replaceChildren();for(const c of d.unsupported)add($("unsupported"),"li",c);meta.hidden=false;return;
 }
 $("branch").textContent=d.head.branch;$("head").textContent=d.head.commit;$("headstate").textContent=d.head.state;
 $("refs").replaceChildren();for(const r of d.refs){const el=add($("refs"),"div",r.name);add(el,"code",r.object_id);}
 $("source").textContent=d.source_revision;$("launcher").textContent=d.bundle_launcher_sha256;
 for(const select of [profile,base]){select.replaceChildren();for(const id of d.history_newest_first){const el=document.createElement("option");el.value=id;el.textContent=short(id);el.title=id;select.appendChild(el);}}
 if(base.options.length>1)base.selectedIndex=1;
 for(const [name,key] of [["conflict-base","base"],["conflict-left","left"],["conflict-right","right"]]){
  const select=$(name);select.replaceChildren();for(const [label,id] of Object.entries(d.reconciliation_fixture)){
   const el=document.createElement("option");el.value=id;el.textContent=label+" · "+short(id);el.title=id;select.appendChild(el);
  }select.value=d.reconciliation_fixture[key];
 }

 $("paths-origin").textContent=d.paths_origin;$("scope").textContent=d.scope+"; "+d.verification_scope;
 $("unsupported").replaceChildren();for(const c of d.unsupported)add($("unsupported"),"li",c);
 $("paths").replaceChildren();pageStart=0;pageNext=null;
 selectedPath=null;meta.hidden=false;clearOutput(); 
}
async function load(){
 if(busy)return;setBusy(true);message("Reading native HEAD, reference catalog, and exact current history.");meta.hidden=true;clearOutput();
 try{const d=await read("/api/repository");render(d);if(d.mode==="local-review")message("Exact local revision triple pinned. Inspect reconciliation to begin; no worktree access.");else{await drawTree(0);message("Actual native metadata returned from the generated fixture. Each response is scoped and read-only.");}}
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
function clearConflict(){
 conflictStart=0;conflictNext=null;$("conflict-result").hidden=true;$("conflict-cards").replaceChildren();$("conflict-provenance").replaceChildren();$("conflict-summary").textContent="";
}
const dispositions={
 "unchanged":"No semantic path change (representation may differ)",
 "same-change":"Both tips agree on semantic content and mode",
 "take-target":"Independent left change — path-level candidate",
 "take-topic":"Independent right change — path-level candidate",
 "conflict":"Manual conflict — no selected resolution",
 "namespace-conflict":"Namespace conflict — case or file/directory alias; no selected resolution"
};
function variant(parent,label,data,delta){
 const box=add(parent,"div","");box.className="review-side";add(box,"strong",label);
 if(delta)add(box,"p",classes[delta]||delta);
 if(!data){add(box,"p","Absent");return;}
 add(box,"p",data.kind+" · "+data.length+" stored bytes");add(box,"small","Manifest:");add(box,"code",data.manifest);add(box,"small","Content SHA-256:");add(box,"code",data.sha256);
}
async function drawConflict(start){
 if(busy||!model)return;
 const triple={base:$("conflict-base").value,left:$("conflict-left").value,right:$("conflict-right").value};
 setBusy(true);clearConflict();$("conflict-result").hidden=false;$("conflict-summary").textContent="Verifying the exact common base and both tip closures…";
 try{
  const d=await read("/api/conflict-page",{...triple,start:String(start),limit:String(CONFLICT_PAGE_SIZE)});
  if(d.base!==triple.base||d.left!==triple.left||d.right!==triple.right||$("conflict-base").value!==triple.base||$("conflict-left").value!==triple.left||$("conflict-right").value!==triple.right)throw new Error("Reconciliation revisions changed.");
  conflictStart=d.start;conflictNext=d.next;
  $("conflict-summary").textContent=d.conflicts+" content/mode/delete conflicts · "+d.namespace_conflicts+" namespace paths in "+d.collision_groups+" collision groups · "+(d.total-d.conflicts-d.namespace_conflicts-d.unchanged)+" path-level candidates · "+d.unchanged+" unchanged · "+(d.total?d.start+1:0)+"–"+(d.start+d.count)+" of "+d.total;
  add($("conflict-provenance"),"p","Native path-three-way-v1 · "+d.relation+" · "+d.outcome+" · verified unique maximal common ancestor");
  for(const label of ["base","left","right"]){add($("conflict-provenance"),"small",label+" revision / tree");add($("conflict-provenance"),"code",d[label]);add($("conflict-provenance"),"code",d[label+"_tree"]);}
  for(const e of d.entries){
   const card=add($("conflict-cards"),"article","");card.className="review-card conflict-card";card.dataset.disposition=e.decision;
   add(card,"h3",e.path);add(card,"p",dispositions[e.decision]||e.decision);
   if(e.fixture_binary_example)add(card,"p","Known binary fixture asset: compare exact stored hashes/lengths, not a merged binary.");
   const sides=add(card,"div","");sides.className="conflict-sides";
   variant(sides,"Common base",e.base,null);variant(sides,"Left tip",e.left,e.left_delta);variant(sides,"Right tip",e.right,e.right_delta);
   if(e.decision==="conflict"||e.decision==="namespace-conflict")add(card,"p","No candidate selected. Inspect the exact variants; draft a local plan below, then resolve separately in an authorized workspace.");
   else variant(card,"Existing preview candidate (not a merge result)",e.candidate,null);
  }
  message("Actual native reconciliation preview. No worktree or branch was changed.");
 }catch(e){clearConflict();message(e.message,true);}
 finally{setBusy(false);}
}
$("conflict-inspect").addEventListener("click",()=>drawConflict(0));
$("conflict-prev").addEventListener("click",()=>drawConflict(Math.max(0,conflictStart-CONFLICT_PAGE_SIZE)));
$("conflict-next").addEventListener("click",()=>{if(conflictNext!==null)drawConflict(conflictNext);});
for(const name of ["conflict-base","conflict-left","conflict-right"])$(name).addEventListener("change",()=>{clearConflict();resetPlan();});
let planFacts=null,planChoices=new Map(),planBusy=false,handoffPending=null;
function currentTriple(){return {base:$("conflict-base").value,left:$("conflict-left").value,right:$("conflict-right").value};}
function resetPlan(){handoffPending=null;$("handoff-status").textContent="No review handoff inspected.";clearCandidate();$("candidate-native-command").textContent="Load verified plan facts for the exact CLI template.";$("plan-native-command").textContent="Load verified plan facts for the exact command template.";planFacts=null;planChoices=new Map();$("plan-choices").replaceChildren();$("plan-locks").replaceChildren();$("plan-status").textContent="No plan loaded. Revision change discards in-memory selections.";updatePlanControls();}
function clearCandidate(preserveNotes=false){ clearCoverage(preserveNotes); if(preserveNotes)$("notes-panel").hidden=true;else clearNotes(); $("review-directory-command").textContent="Compute a complete candidate tree to show the local command template."; $("candidate-result").hidden=true;$("candidate-id").textContent="";$("candidate-counts").textContent="";$("candidate-rows").replaceChildren();$("candidate-status").textContent="No candidate. Complete the proposal and compute explicitly."; }
function updatePlanControls(){const blocked=busy||planBusy;updateCoverageControls(blocked);updateNotesControls(blocked);$("handoff-panel").hidden=model?.mode!=="local-review";$("handoff-open").disabled=blocked||!handoffPending;$("handoff-import").disabled=blocked||!model||model.mode!=="local-review";$("handoff-export").disabled=blocked||!model||model.mode!=="local-review"||!noteCandidate;$("candidate-preview").disabled=blocked||!planFacts||ResolutionPlan.evaluate(planFacts,planChoices).status!=="complete";$("plan-load").disabled=blocked||!model;$("plan-import").disabled=blocked||!planFacts;$("plan-export").disabled=blocked||!planFacts||(planFacts&&ResolutionPlan.evaluate(planFacts,planChoices).status==="blocked");for(const x of $("plan-choices").querySelectorAll("select"))x.disabled=blocked;}
function planStatus(){clearCandidate();const r=ResolutionPlan.evaluate(planFacts,planChoices);$("plan-status").textContent=(r.status==="complete"?"Complete proposal":r.status==="partial"?"Partial proposal":"Blocked proposal")+" · "+r.remaining+" unresolved · "+r.selections.length+" explicit choices"+(r.collisions.length?" · "+r.collisions.join("; "):"");updatePlanControls();}
function drawPlan(){const h=planFacts.header;$("candidate-native-command").textContent="pebble-reconcile-preview preview-resolution <repository> "+h.base+" "+h.left+" "+h.right+" <plan.json>";$("plan-native-command").textContent="pebble-reconcile-preview verify-resolution <repository> "+h.base+" "+h.left+" "+h.right+" <plan.json>";const choices=$("plan-choices");choices.replaceChildren();const locked=$("plan-locks");locked.replaceChildren();
 for(const e of planFacts.entries){if(e.decision!=="conflict"&&e.decision!=="namespace-conflict")continue;const card=add(choices,"article","");card.className="review-card plan-card";add(card,"h3",e.path);add(card,"p",dispositions[e.decision]);const sides=add(card,"div","");sides.className="conflict-sides";for(const k of ["base","left","right"])variant(sides,k,e[k],null);
 const select=add(card,"select","");select.setAttribute("aria-label","Resolution choice for "+e.path);
 for(const [k,label] of [["","Unresolved"],["base","Keep common base"],["left","Keep left variant"],["right","Keep right variant"],["delete","Delete path"]]){if(k&&k!=="delete"&&!e[k])continue;const option=add(select,"option",label);option.value=k;}
 select.value=planChoices.get(e.path)||"";select.addEventListener("change",()=>{if(select.value)planChoices.set(e.path,select.value);else planChoices.delete(e.path);planStatus();});}
 const independent=planFacts.entries.filter(e=>e.decision!=="conflict"&&e.decision!=="namespace-conflict");add(locked,"h3",independent.length+" locked independent candidates");for(const e of independent)add(locked,"p",e.path+" · "+(e.candidate?e.candidate.manifest:"absent"));planStatus();}
 async function readFacts(triple){return ResolutionPlan.collect(triple,(t,start,limit)=>read("/api/conflict-page",{...t,start:String(start),limit:String(limit)}));}
 async function withPlan(action){if(busy||planBusy||!model)return;planBusy=true;setBusy(true);try{await action();}catch(e){$("plan-status").textContent=e.message;}finally{planBusy=false;setBusy(false);}}
 $("plan-load").addEventListener("click",()=>withPlan(async()=>{const triple=currentTriple();const fresh=await readFacts(triple);if(planFacts&&planFacts.facts_sha256===fresh.facts_sha256){planFacts=fresh;}else{planFacts=fresh;planChoices=new Map();}drawPlan();}));
 $("plan-export").addEventListener("click",()=>withPlan(async()=>{const fresh=await readFacts(currentTriple());if(fresh.facts_sha256!==planFacts.facts_sha256)throw new Error("Plan facts changed. Reload before export.");const text=await ResolutionPlan.serialize(fresh,planChoices);const objectURL=URL.createObjectURL(new Blob([text],{type:"application/json"}));try{const a=document.createElement("a");a.href=objectURL;a.download="pebble-resolution-plan.json";a.click();}finally{setTimeout(()=>URL.revokeObjectURL(objectURL),1000);}$("plan-status").textContent="Downloaded exact "+ResolutionPlan.evaluate(fresh,planChoices).status+" proposal.";}));
let coverageCandidate=null,coverageFacts=null,coverageMarks=new Set(),coveragePage=0,coveragePending=null;
function clearCoverage(preserve=false){if(!preserve){coverageCandidate=null;coverageFacts=null;coverageMarks=new Set();coveragePage=0;coveragePending=null;$("coverage-filter").value="all";$("coverage-query").value="";$("coverage-status").textContent="Checklist is local and separate from plan and notes. Download it to retain your marks.";}$("coverage-progress").textContent="";$("coverage-page").textContent="";updateCoverageControls(true);}
function updateCoverageControls(blocked=busy||planBusy){const disabled=blocked||!coverageCandidate||$("candidate-result").hidden;for(const id of ["coverage-filter","coverage-query","coverage-prev","coverage-next","coverage-export","coverage-import","coverage-apply"])$(id).disabled=disabled;for(const b of $("candidate-rows").querySelectorAll("button"))b.disabled=disabled;if(!disabled){const v=ReviewCoverage.view(coverageCandidate,coverageMarks,$("coverage-filter").value,$("coverage-query").value,coveragePage);$("coverage-prev").disabled=v.page===0;$("coverage-next").disabled=v.page+1>=v.pages;$("coverage-apply").disabled=!coveragePending;}}
function startCoverage(c,fresh){const same=coverageCandidate&&JSON.stringify(ReviewCoverage.identity(coverageCandidate,coverageFacts))===JSON.stringify(ReviewCoverage.identity(c,fresh));if(!same){clearCoverage();}coverageCandidate=c;coverageFacts=fresh;drawCoverage();}
function drawCoverage(focusPath=null){if(!coverageCandidate)return;const v=ReviewCoverage.view(coverageCandidate,coverageMarks,$("coverage-filter").value,$("coverage-query").value,coveragePage);coveragePage=v.page;const container=$("candidate-rows");container.replaceChildren();$("coverage-progress").textContent=v.inspected+" / "+v.changed+" changed paths personally marked inspected · "+v.remaining+" remaining";$("coverage-page").textContent=v.filtered+" matching paths · page "+(v.page+1)+" of "+v.pages;let restoreFocus=null;
 for(const e of v.rows){const card=add(container,"article","");card.className="review-card candidate-card";add(card,"h4",e.path);add(card,"p",e.provenance+" · vs left "+e.left_delta+" · vs right "+e.right_delta);variant(card,"Proposed existing variant",e.chosen,null);const compare=add(card,"div","");compare.className="conflict-sides";variant(compare,"Base",e.base,null);variant(compare,"Left",e.left,null);variant(compare,"Right",e.right,null);const actions=add(card,"div","");actions.className="buttons coverage-row-actions";
  if(ReviewCoverage.changed(e)){const inspected=coverageMarks.has(e.path),b=add(actions,"button",inspected?"Inspected ✓ (undo)":"Mark personally inspected");b.type="button";b.setAttribute("aria-pressed",String(inspected));b.setAttribute("aria-label",(inspected?"Unmark personally inspected: ":"Mark personally inspected: ")+e.path);b.addEventListener("click",()=>{if(coverageMarks.has(e.path))coverageMarks.delete(e.path);else coverageMarks.add(e.path);coveragePending=null;$("coverage-status").textContent="Updated local checkmarks. Download the checklist to retain them.";drawCoverage(e.path);});if(e.path===focusPath)restoreFocus=b;}
  else add(actions,"small","Unchanged from both parents; no checklist mark needed.");
  if(e.chosen){const b=add(actions,"button","Open note anchor");b.type="button";b.setAttribute("aria-label","Open note anchor for "+e.path);b.addEventListener("click",()=>{if(!noteCandidate||!noteCandidate.entries.some(x=>x.path===e.path&&x.chosen))return;$("note-path").value=e.path;$("note-path").dispatchEvent(new Event("change"));$("note-path").focus();});}
  else add(actions,"small","Absent in proposal; parent-relative removal only if that parent had the path. No selected file to annotate.");}
 if(v.filtered===0)add(container,"p","No paths match this view.");updateCoverageControls();if(focusPath)(restoreFocus||$("coverage-filter")).focus();}
async function freshCoverage(){if(!coverageCandidate||!planFacts)throw new Error("Compute a complete candidate first.");const fresh=await readFacts(currentTriple());if(fresh.facts_sha256!==planFacts.facts_sha256)throw new Error("Exact review facts changed; recompute the candidate.");const c=await ResolutionPlan.candidate(fresh,planChoices);if(JSON.stringify(ReviewCoverage.identity(c,fresh))!==JSON.stringify(ReviewCoverage.identity(coverageCandidate,coverageFacts)))throw new Error("Exact candidate changed; recompute first.");return {c,fresh};}
async function coverageAction(run){if(busy||planBusy||!coverageCandidate||$("candidate-result").hidden)return;await withPlan(async()=>{try{await run();}catch(e){$("coverage-status").textContent="Checklist refused: "+e.message;}finally{updateCoverageControls();}});}
for(const id of ["coverage-filter","coverage-query"])$(id).addEventListener(id==="coverage-query"?"input":"change",()=>{coveragePage=0;drawCoverage();});
$("coverage-prev").addEventListener("click",()=>{coveragePage=Math.max(0,coveragePage-1);drawCoverage();});$("coverage-next").addEventListener("click",()=>{coveragePage++;drawCoverage();});
$("coverage-export").addEventListener("click",()=>coverageAction(async()=>{const {c,fresh}=await freshCoverage();const raw=await ReviewCoverage.serialize(c,fresh,coverageMarks);const url=URL.createObjectURL(new Blob([raw],{type:"application/json"}));try{const a=document.createElement("a");a.href=url;a.download="pebble-personal-review-checklist.json";a.click();}finally{setTimeout(()=>URL.revokeObjectURL(url),1000);}$("coverage-status").textContent="Downloaded personal checklist for this exact candidate. This is not approval.";}));
$("coverage-import").addEventListener("change",()=>{const f=$("coverage-import").files[0];$("coverage-import").value="";if(!f)return;coverageAction(async()=>{coveragePending=null;if(f.size>ReviewCoverage.MAX_BYTES)throw new Error("Checklist exceeds 8 MiB.");const raw=new TextDecoder("utf-8",{fatal:true,ignoreBOM:true}).decode(await f.arrayBuffer()),{c,fresh}=await freshCoverage(),marks=await ReviewCoverage.reopen(raw,c,fresh);coveragePending=raw;$("coverage-status").textContent="Exact candidate matches; "+marks.size+" personal checkmarks in file. Current marks unchanged. Replace explicitly to reopen.";});});
$("coverage-apply").addEventListener("click",()=>coverageAction(async()=>{const raw=coveragePending;coveragePending=null;if(!raw)throw new Error("Inspect a checklist first.");const {c,fresh}=await freshCoverage(),marks=await ReviewCoverage.reopen(raw,c,fresh);coverageMarks=marks;coveragePage=0;drawCoverage();$("coverage-status").textContent="Reopened "+marks.size+" personal checkmarks only. Plan, notes and repository unchanged.";}));
function renderCandidate(c,fresh){$("candidate-id").textContent=c.candidate_tree;$("candidate-counts").textContent=c.leaves+" selected leaves · "+c.paths+" union paths · "+c.left_changed+" exact changes vs left · "+c.right_changed+" exact changes vs right · "+c.wire_bytes+" canonical bytes";
 $("candidate-status").textContent="Browser-computed candidate only; not stored, not executed, not native verified here.";$("review-directory-command").textContent="pebble-reconcile-preview materialize-review <absolute-repository> "+fresh.header.base+" "+fresh.header.left+" "+fresh.header.right+" <plan.json> <absolute-private-parent> <new-directory-name>";$("candidate-result").hidden=false;startNotes(c);startCoverage(c,fresh);}
 $("candidate-preview").addEventListener("click",()=>withPlan(async()=>{clearCandidate(true);$("candidate-status").textContent="Re-reading exact native facts…";try{const fresh=await readFacts(currentTriple());if(fresh.facts_sha256!==planFacts.facts_sha256)throw new Error("Plan facts changed; no candidate.");const c=await ResolutionPlan.candidate(fresh,planChoices);renderCandidate(c,fresh);}catch(e){clearNotes();clearCoverage();$("candidate-status").textContent=e.message;throw e;}}));
 $("plan-import").addEventListener("change",()=>{const file=$("plan-import").files[0];$("plan-import").value="";if(!file)return;clearCandidate();withPlan(async()=>{if(file.size>ResolutionPlan.MAX_BYTES)throw new Error("Plan file too large.");const text=new TextDecoder("utf-8",{fatal:true,ignoreBOM:true}).decode(await file.arrayBuffer());const fresh=await readFacts(currentTriple());const imported=await ResolutionPlan.importPlan(text,fresh);planFacts=fresh;planChoices=imported;drawPlan();});});
let noteCandidate=null,noteItems=[],noteProofs=new Map(),noteProofOrigins=new Map();
function clearNotes(){noteCandidate=null;noteItems=[];noteProofs=new Map();noteProofOrigins=new Map();$("notes-panel").hidden=true;$("note-list").replaceChildren();$("note-text").value="";$("note-proof").value="";$("note-import").value="";$("note-status").textContent="No notes yet.";updateNotesControls(true);}
function updateNotesControls(blocked=busy||planBusy){const disabled=blocked||!noteCandidate;for(const id of ["note-path","note-proof","note-native-read","note-anchor","note-start","note-end","note-text","note-import","note-add","note-export"])$(id).disabled=disabled;for(const x of $("note-list").querySelectorAll("button"))x.disabled=disabled;if(!disabled){$("note-add").disabled=noteItems.length>=ReviewNotes.MAX_NOTES||!$("note-path").value;$("note-proof").disabled=!$("note-path").value;const entry=noteCandidate.entries.find(e=>e.path===$("note-path").value);$("note-native-read").disabled=!entry?.chosen||entry.chosen.mode>1||BigInt(entry.chosen.length)>BigInt(ReviewNotes.MAX_LINE_FILE);}}
function showNoteProof(){const p=noteProofs.get($("note-path").value);$("note-proof-status").textContent=p?(noteProofOrigins.get($("note-path").value)==="native"?"Exact native candidate bytes independently verified · ":"Exact local raw bytes verified · ")+p.lineCount+" lines":"No verified text proof. Read native candidate text or select a matching local file; whole-file notes remain available."; $("note-lines-preview").hidden=!p;const lines=p&&p.lineCount>0?p.text.split("\n"):[];if(p&&p.text.endsWith("\n"))lines.pop();$("note-lines-preview").textContent=p?lines.map((line,i)=>(i+1)+"  "+line.replace(/\r$/,"")).join("\n"):"";$("note-start").max=p?String(p.lineCount):"";$("note-end").max=p?String(p.lineCount):"";}
function renderNotes(){const list=$("note-list");list.replaceChildren();for(const [i,n] of noteItems.entries()){const card=add(list,"article","");card.className="review-card note-card";add(card,"h4",n.path);add(card,"p",n.lines?"Verified lines "+n.lines.start+"–"+n.lines.end:"Whole-file anchor");add(card,"code",n.selected.manifest);if(n.lines)add(card,"code",n.lines.sha256);add(card,"p",n.text);const b=add(card,"button","Delete local note");b.type="button";b.setAttribute("aria-label","Delete note "+(i+1)+" for "+n.path);b.addEventListener("click",()=>{noteItems.splice(i,1);renderNotes();$("note-status").textContent=noteItems.length+" local notes.";});}updateNotesControls();}
function startNotes(c){if(noteCandidate&&noteCandidate.plan_digest===c.plan_digest&&noteCandidate.facts_sha256===c.facts_sha256&&noteCandidate.candidate_tree===c.candidate_tree){noteCandidate=c;$("notes-panel").hidden=false;showNoteProof();renderNotes();return;}noteCandidate=c;noteItems=[];noteProofs=new Map();noteProofOrigins=new Map();$("notes-panel").hidden=false;$("note-path").replaceChildren();for(const e of c.entries){if(!e.chosen)continue;const o=add($("note-path"),"option",e.path);o.value=e.path;} $("note-anchor").value="file";$("note-range").hidden=true;$("note-start").value="1";$("note-end").value="1";$("note-text").value="";$("note-status").textContent="No notes yet. Exact candidate verified locally.";showNoteProof();renderNotes();}
$("note-path").addEventListener("change",()=>{$("note-proof").value="";showNoteProof();updateNotesControls();});
$("note-anchor").addEventListener("change",()=>{$("note-range").hidden=$("note-anchor").value!=="lines";});
async function freshNoteContext(){const fresh=await readFacts(currentTriple()),candidate=await ResolutionPlan.candidate(fresh,planChoices);if(!noteCandidate||candidate.plan_digest!==noteCandidate.plan_digest||candidate.facts_sha256!==noteCandidate.facts_sha256||candidate.candidate_tree!==noteCandidate.candidate_tree)throw new Error("Candidate changed. Recompute before exchanging review notes.");return candidate;}
async function notesAction(action){if(busy||planBusy||!noteCandidate)return;planBusy=true;setBusy(true);try{await action();}catch(e){$("note-status").textContent=e.message;}finally{planBusy=false;setBusy(false);}}
$("note-proof").addEventListener("change",()=>{const file=$("note-proof").files[0],path=$("note-path").value;$("note-proof").value="";if(!file)return;notesAction(async()=>{if(file.size>ReviewNotes.MAX_LINE_FILE)throw new Error("File too large for line notes (64 KiB).");if(!noteProofs.has(path)&&noteProofs.size>=ReviewNotes.MAX_PROOF_FILES)throw new Error("At most 32 verified local text files per candidate.");const proof=await ReviewNotes.proveLines(noteCandidate,path,new Uint8Array(await file.arrayBuffer()));noteProofs.set(path,proof);noteProofOrigins.set(path,"local");showNoteProof();$("note-status").textContent="Matching local file verified.";});});
$("note-native-read").addEventListener("click",()=>notesAction(async()=>{
 const path=$("note-path").value,c=await freshNoteContext(),triple=currentTriple();
 if(!noteProofs.has(path)&&noteProofs.size>=ReviewNotes.MAX_PROOF_FILES)throw new Error("At most 32 verified text files per candidate.");
 const manual=planFacts.entries.filter(e=>e.decision==="conflict"||e.decision==="namespace-conflict");
 let recipe=manual.map(e=>({base:"b",left:"l",right:"r",delete:"d"})[planChoices.get(e.path)]||"").join("");
 if(model.mode==="local-review"){if(recipe.length!==manual.length||recipe.length>64||!/^[blrd]*$/.test(recipe))throw new Error("Bounded complete recipe required; use local file proof for larger proposals.");if(!recipe)recipe="none";}else if(!/^[blrd]{7}$/.test(recipe))throw new Error("Complete known fixture recipe required.");
 try{const data=await read("/api/candidate-file",{...triple,recipe,path});const proof=await ReviewNotes.nativeProof(c,triple,path,data);noteProofs.set(path,proof);noteProofOrigins.set(path,"native");showNoteProof();$("note-status").textContent="Native candidate text verified in browser.";}
 catch(e){throw new Error("Candidate text unavailable or verification failed; use a matching local file or whole-file note. "+e.message);}
}));
$("note-add").addEventListener("click",()=>notesAction(async()=>{const path=$("note-path").value,range=$("note-anchor").value==="file"?null:{start:Number($("note-start").value),end:Number($("note-end").value)};const n=await ReviewNotes.create(noteCandidate,path,range,$("note-text").value,noteProofs);const next=[...noteItems,n];await ReviewNotes.serialize(noteCandidate,next,noteProofs);noteItems=next;$("note-text").value="";renderNotes();$("note-status").textContent=noteItems.length+" local notes.";}));
$("note-export").addEventListener("click",()=>notesAction(async()=>{const c=await freshNoteContext(),raw=await ReviewNotes.serialize(c,noteItems,noteProofs),url=URL.createObjectURL(new Blob([raw],{type:"application/json"}));try{const a=document.createElement("a");a.href=url;a.download="pebble-review-notes.json";a.click();}finally{setTimeout(()=>URL.revokeObjectURL(url),1000);}$("note-status").textContent="Downloaded "+noteItems.length+" exact anchored notes.";}));
$("note-import").addEventListener("change",()=>{const f=$("note-import").files[0];$("note-import").value="";if(!f)return;notesAction(async()=>{if(f.size>ReviewNotes.MAX_BYTES)throw new Error("Review notes file too large.");const c=await freshNoteContext(),raw=new TextDecoder("utf-8",{fatal:true,ignoreBOM:true}).decode(await f.arrayBuffer());const notes=await ReviewNotes.importNotes(raw,c,noteProofs);noteItems=notes;renderNotes();$("note-status").textContent="Imported "+notes.length+" verified anchored notes.";});});
// Handoff is restricted to owner-local immutable startup triple. It never
// selects a repository or revision and does not upload the envelope itself.
const readHandoffCandidate=(triple,recipe,path)=>read("/api/candidate-file",{...triple,recipe,path});
async function handoffAction(action){if(busy||planBusy||model?.mode!=="local-review")return;planBusy=true;setBusy(true);try{await action();}catch(e){$("handoff-status").textContent="Handoff refused: "+e.message;}finally{planBusy=false;setBusy(false);}}
$("handoff-export").addEventListener("click",()=>handoffAction(async()=>{
 const fresh=await readFacts(currentTriple());if(!planFacts||!noteCandidate||fresh.facts_sha256!==planFacts.facts_sha256)throw new Error("Review facts changed. Recompute first.");
 const h=await ReviewHandoff.prepare(fresh,planChoices,noteItems,readHandoffCandidate);
 if(h.candidate.plan_digest!==noteCandidate.plan_digest||h.candidate.candidate_tree!==noteCandidate.candidate_tree)throw new Error("Candidate changed.");
 const url=URL.createObjectURL(new Blob([h.raw],{type:"application/json"}));try{const a=document.createElement("a");a.href=url;a.download="pebble-review-handoff.json";a.click();}finally{setTimeout(()=>URL.revokeObjectURL(url),1000);}
 $("handoff-status").textContent="Downloaded exact review handoff with "+h.notes.length+" notes. Native text witness independently verified; no authority or signature.";
}));
$("handoff-import").addEventListener("change",()=>{const f=$("handoff-import").files[0];$("handoff-import").value="";if(!f)return;handoffAction(async()=>{
 handoffPending=null;if(f.size>ReviewHandoff.MAX_BYTES)throw new Error("Handoff file too large.");
 const raw=new TextDecoder("utf-8",{fatal:true,ignoreBOM:true}).decode(await f.arrayBuffer()),fresh=await readFacts(currentTriple());
 const h=await ReviewHandoff.reopen(raw,fresh,readHandoffCandidate);handoffPending=raw;
 $("handoff-status").textContent="Verified complete proposal with "+h.notes.length+" notes, tree "+h.candidate.candidate_tree+". Your current draft has not changed. Reopen explicitly to replace it.";
});});
$("handoff-open").addEventListener("click",()=>handoffAction(async()=>{
 const raw=handoffPending;handoffPending=null;if(!raw)throw new Error("Inspect a handoff first.");
 // Re-read on explicit confirmation, never apply stale preview objects.
 const fresh=await readFacts(currentTriple()),h=await ReviewHandoff.reopen(raw,fresh,readHandoffCandidate);
 planFacts=fresh;planChoices=h.choices;drawPlan();renderCandidate(h.candidate,fresh);
 $("candidate-status").textContent="Reopened candidate; exact native plan/tree witness and anchor bytes verified. Not stored, merged, or applied.";noteItems=h.notes;noteProofs=h.proofs;noteProofOrigins=new Map([...h.proofs.keys()].map(path=>[path,"native"]));showNoteProof();renderNotes();
 $("note-status").textContent="Reopened "+h.notes.length+" verified anchored notes.";
 $("handoff-status").textContent="Reopened verified local draft. Nothing was merged, published, or applied.";
}));
load();
