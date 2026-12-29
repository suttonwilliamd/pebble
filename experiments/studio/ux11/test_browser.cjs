"use strict";
const {chromium}=require("playwright"),assert=require("node:assert/strict");
const url=new URL(process.argv[2]);assert.equal(url.protocol,"http:");assert.equal(url.hostname,"127.0.0.1");assert(url.port);assert.equal(url.pathname,"/");
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROMIUM_PATH||"/tmp/chromium",args:["--no-sandbox"]});
 try{
  for(const width of [1440,390]){
   const ctx=await browser.newContext({viewport:{width,height:width===1440?900:844},hasTouch:width===390});
   const page=await ctx.newPage(),errors=[],external=[],candidateRequests=[],candidateResponses=[],pageErrors=[];
   page.on("request",req=>{const u=new URL(req.url());if(u.pathname==="/api/candidate-file")candidateRequests.push({method:req.method(),keys:[...u.searchParams.keys()].sort(),recipe:u.searchParams.get("recipe"),post:req.postData()});});
   page.on("response",r=>{const u=new URL(r.url());if(u.pathname==="/api/candidate-file")candidateResponses.push({path:u.searchParams.get("path"),status:r.status()});});
   page.on("pageerror",e=>pageErrors.push(String(e)));page.on("console",m=>{if(m.type()==="error")errors.push(m.text())});
   await ctx.route("**/*",route=>{if(new URL(route.request().url()).origin!==url.origin){external.push(route.request().url());return route.abort()}return route.continue()});
   await page.goto(url.href);await page.locator("#metadata").waitFor({state:"visible",timeout:90000});
   assert.match(await page.locator("#head").innerText(),/^pv2:commit:sha256:[0-9a-f]{64}$/);
   assert.match(await page.locator("#paths-origin").innerText(),/Native canonical tree-page/);
   const clickRead=async selector=>{
    await page.locator(selector).click();
    await page.waitForFunction(()=>document.querySelector("#output").hidden===false&&document.querySelector("#reload").disabled===false,{},{timeout:90000});
    assert(!await page.locator("#status").evaluate(el=>el.classList.contains("error")));
   };
   // The fixture page size is deliberately two to exercise real pagination.
   await page.locator("#next-page").waitFor({state:"visible"});
   await page.locator("#next-page").click();
   await page.waitForFunction(()=>document.querySelector("#page-meta").textContent.includes("3–4"),{},{timeout:90000});
   const scene=page.locator("#paths").getByRole("button",{name:"src/scene.txt",exact:true});
   await scene.click();
   await page.waitForFunction(()=>document.querySelector("#output").hidden===false&&document.querySelector("#reload").disabled===false,{},{timeout:90000});
   assert.match(await page.locator("#out").innerText(),/<script>sample text only<\/script>/);
   assert.equal(await page.locator("#out script").count(),0);
   await page.locator("#revision").selectOption({index:1});
   await page.waitForFunction(()=>document.querySelector("#page-meta").textContent.includes("1–2")&&document.querySelector("#reload").disabled===false,{},{timeout:90000});
   await page.locator("#next-page").click();
   await page.waitForFunction(()=>document.querySelector("#page-meta").textContent.includes("3–4")&&document.querySelector("#reload").disabled===false,{},{timeout:90000});
   await scene.click();
   await page.waitForFunction(()=>document.querySelector("#output").hidden===false&&document.querySelector("#reload").disabled===false,{},{timeout:90000});
   assert.match(await page.locator("#out").innerText(),/light_factor=0.60/);
   await page.locator("#prev-page").click();
   await page.waitForFunction(()=>document.querySelector("#page-meta").textContent.includes("1–2")&&document.querySelector("#reload").disabled===false,{},{timeout:90000});
   await page.locator("#paths").getByRole("button",{name:"assets/harbor-light.bin",exact:true}).click();
   await page.waitForFunction(()=>document.querySelector("#output").hidden===false&&document.querySelector("#reload").disabled===false,{},{timeout:90000});
   assert.match(await page.locator("#out").innerText(),/Hex preview/);
   await clickRead("#commit-meta");assert.match(await page.locator("#out").innerText(),/Demo Author/);
   await clickRead("#history");assert.match(await page.locator("#out").innerText(),/^pv2:commit:sha256:/);
   await clickRead("#log");assert.match(await page.locator("#out").innerText(),/^commit pv2:commit:sha256:/);
   await clickRead("#show");assert.match(await page.locator("#out").innerText(),/^commit pv2:commit:sha256:/);
   await page.locator("#revision").selectOption({index:0});
   await page.waitForFunction(()=>document.querySelector("#reload").disabled===false,{},{timeout:90000});
   await clickRead("#diff");assert.match(await page.locator("#out").innerText(),/^diff --pebble /);
   await page.locator("#review").click();
   await page.waitForFunction(()=>document.querySelector("#review-summary").textContent.includes("4 changed paths")&&document.querySelector("#reload").disabled===false,{},{timeout:90000});
   assert.match(await page.locator("#review-summary").innerText(),/1–2 of 4/);
   await page.getByRole("button",{name:"Inspect bounded native patch for assets/harbor-light.bin"}).click();
   await page.waitForFunction(()=>document.querySelector("#output").hidden===false&&document.querySelector("#reload").disabled===false,{},{timeout:90000});
   assert.match(await page.locator("#out").innerText(),/old binary size=/);
   await page.locator("#review-next").click();
   await page.waitForFunction(()=>document.querySelector("#review-summary").textContent.includes("3–4")&&document.querySelector("#reload").disabled===false,{},{timeout:90000});
   const large=page.locator(".review-card").filter({hasText:"z/large-asset.bin"});
   assert.match(await large.innerText(),/Large asset: metadata-only/);
   assert.equal(await large.getByRole("button").count(),0);
   await page.locator("#review-prev").click();
   await page.waitForFunction(()=>document.querySelector("#review-summary").textContent.includes("1–2")&&document.querySelector("#reload").disabled===false,{},{timeout:90000});
   await page.getByRole("button",{name:"Inspect bounded native patch for src/scene.txt"}).click();
   await page.waitForFunction(()=>document.querySelector("#output").hidden===false&&document.querySelector("#reload").disabled===false,{},{timeout:90000});
   assert.match(await page.locator("#out").innerText(),/<script>sample text only<\/script>/);
   assert.equal(await page.locator("#out script").count(),0);
   await page.locator("#base").selectOption({index:0});
   assert(await page.locator("#review-panel").isHidden());
   await page.locator("#review").click();
   await page.waitForFunction(()=>document.querySelector("#review-summary").textContent.includes("0 changed paths")&&document.querySelector("#reload").disabled===false,{},{timeout:90000});
   await page.locator("#conflict-inspect").click();
   await page.waitForFunction(()=>document.querySelector("#conflict-summary").textContent.includes("3 content/mode/delete conflicts")&&document.querySelector("#reload").disabled===false,{},{timeout:90000});
   assert.match(await page.locator("#conflict-summary").innerText(),/4 namespace paths/);
   assert.match(await page.locator("#conflict-provenance").innerText(),/verified unique maximal common ancestor/);
   const mesh=page.locator(".conflict-card").filter({hasText:"assets/mesh.bin"});
   assert.match(await mesh.innerText(),/Known binary fixture asset/);
   assert.match(await mesh.innerText(),/No candidate selected/);
   await page.locator("#conflict-next").click();
   await page.waitForFunction(()=>document.querySelector("#conflict-summary").textContent.includes("5–8")&&document.querySelector("#reload").disabled===false,{},{timeout:90000});
   assert.match(await page.locator(".conflict-card").filter({hasText:"left-only.txt"}).innerText(),/Independent left change/);
   await page.locator("#conflict-next").click();
   await page.waitForFunction(()=>document.querySelector("#conflict-summary").textContent.includes("9–12")&&document.querySelector("#reload").disabled===false,{},{timeout:90000});
   assert.match(await page.locator(".conflict-card").filter({hasText:"right-only.txt"}).innerText(),/Independent right change/);
   // UX05: use the actual native HTTP pages, never a mocked network response.
   const waitPlan=async pattern=>{try{await page.waitForFunction(p=>document.querySelector("#plan-status").textContent.includes(p)&&!document.querySelector("#plan-load").disabled,pattern,{timeout:30000});}catch(e){throw new Error("Expected plan status "+pattern+"; observed "+await page.locator("#plan-status").innerText(),{cause:e});}};
   await page.locator("#plan-load").click();await waitPlan("7 unresolved");
   assert.equal(await page.locator(".plan-card").count(),7);assert.match(await page.locator("#plan-locks").innerText(),/5 locked independent candidates/);
   const select=async(p,c)=>page.getByRole("combobox",{name:"Resolution choice for "+p,exact:true}).selectOption(c);
   const download=async()=>{const [file]=await Promise.all([page.waitForEvent("download",{timeout:90000}),page.locator("#plan-export").click()]);return require("node:fs").readFileSync(await file.path(),"utf8")};
   const partial=await download();assert.equal(JSON.parse(partial).status,"partial");assert(await page.locator("#candidate-preview").isDisabled());assert(await page.locator("#candidate-result").isHidden());
   await select("assets/mesh.bin","left");await waitPlan("6 unresolved");
   await select("deleted.txt","delete");await select("mode.txt","right");
   await select("Folder/left.txt","left");await select("folder/right.txt","right");await waitPlan("Blocked proposal");
   assert(await page.locator("#plan-export").isDisabled());assert(await page.locator("#candidate-preview").isDisabled());assert(await page.locator("#candidate-result").isHidden());await select("folder/right.txt","delete");
   await select("collision","left");await select("collision/child","right");await waitPlan("Blocked proposal");
   await select("collision","delete");await waitPlan("Complete proposal");
   const full=await download(),parsed=JSON.parse(full);assert.equal(parsed.remaining,0);assert.equal(parsed.selections.length,7);assert.equal(parsed.status,"complete");
   assert.equal(full,await download());
   const preview=async()=>{await page.locator("#candidate-preview").click();await page.locator("#candidate-result").waitFor({state:"visible",timeout:90000});await page.waitForFunction(()=>!document.querySelector("#reload").disabled,{},{timeout:90000});assert.match(await page.locator("#candidate-status").innerText(),/not native verified here/);return await page.locator("#candidate-id").innerText();};
   const candidateID=await preview();assert.match(candidateID,/^pv2:tree:sha256:[0-9a-f]{64}$/);assert.equal(await page.locator(".candidate-card").count(),12);
   assert.match(await page.locator(".candidate-card").filter({hasText:"deleted.txt"}).innerText(),/choice:delete/);
   // UX09: local proof only; the server sees neither files nor notes.
   const waitNote=async p=>page.waitForFunction(x=>document.querySelector("#note-status").textContent.includes(x)&&!document.querySelector("#reload").disabled,p,{timeout:90000});
   await page.locator("#notes-panel").waitFor({state:"visible"});await page.locator("#note-path").selectOption("assets/mesh.bin");
   await page.locator("#note-native-read").click();await waitNote("Candidate text unavailable");

   await page.locator("#note-text").fill("Please inspect the binary asset.");await page.locator("#note-add").click();await waitNote("1 local notes");
   await page.locator("#note-path").selectOption("README.md");await page.locator("#note-anchor").selectOption("lines");
   await page.locator("#note-text").fill("Check <script>this line</script>.");await page.locator("#note-add").click();await waitNote("Attach the matching");
   const proofUpload=async bytes=>page.locator("#note-proof").setInputFiles({name:"README.md",mimeType:"application/octet-stream",buffer:Buffer.from(bytes)});
   await proofUpload("wrong!\n");await waitNote("differ from exact candidate");
   await page.locator("#note-native-read").click();await waitNote("Native candidate text verified in browser");
   assert.match(await page.locator("#note-proof-status").innerText(),/Exact native candidate bytes independently verified · 1 lines/);
   assert.match(await page.locator("#note-lines-preview").innerText(),/1  common/);

   await page.locator("#note-add").click();await waitNote("2 local notes");assert.equal(await page.locator(".note-card script").count(),0);
   const exportNotes=async()=>{const [file]=await Promise.all([page.waitForEvent("download",{timeout:90000}),page.locator("#note-export").click()]);return require("node:fs").readFileSync(await file.path(),"utf8");};
   const noteRaw=await exportNotes();await waitNote("Downloaded 2");assert.equal(noteRaw,await exportNotes());await waitNote("Downloaded 2");
   const noteUpload=async text=>page.locator("#note-import").setInputFiles({name:"review.json",mimeType:"application/json",buffer:Buffer.from(text)});
   await page.locator(".note-card").first().getByRole("button").click();await waitNote("1 local notes");await noteUpload(noteRaw);await waitNote("Imported 2");
   const corrupt=JSON.parse(noteRaw);corrupt.notes.find(n=>n.lines).lines.sha256="0".repeat(64);delete corrupt.digest_sha256;corrupt.digest_sha256=require("node:crypto").createHash("sha256").update(JSON.stringify(corrupt)).digest("hex");await noteUpload(JSON.stringify(corrupt)+"\n");await waitNote("anchor differs");
   const dir=require("node:path"),fsNote=require("node:fs");fsNote.writeFileSync(dir.join(process.env.UX06_PLAN_TEST_OUTPUT,"browser-"+width+"-review-notes.json"),noteRaw,{flag:"wx",mode:0o600});

   await select("assets/mesh.bin","right");assert(await page.locator("#candidate-result").isHidden());assert.notEqual(await preview(),candidateID);
   assert.equal(await page.locator(".note-card").count(),0);await noteUpload(noteRaw);await waitNote("Stale review notes");

   await select("assets/mesh.bin","left");assert.equal(await preview(),candidateID);
   await noteUpload(noteRaw);await waitNote("Attach the matching");await page.locator("#note-path").selectOption("README.md");await proofUpload("common\n");await waitNote("Matching local file verified");await noteUpload(noteRaw);await waitNote("Imported 2");

   assert.match(await page.locator("#candidate-native-command").innerText(),/^pebble-reconcile-preview preview-resolution <repository>/);
   assert.match(await page.locator("#review-directory-command").innerText(),/^pebble-reconcile-preview materialize-review <absolute-repository> pv2:commit:sha256:/);
   assert.match(await page.locator("#review-directory-command").innerText(),/<absolute-private-parent> <new-directory-name>$/);


   assert.match(await page.locator("#plan-native-command").innerText(),/^pebble-reconcile-preview verify-resolution <repository> pv2:commit:sha256:/);
   assert(process.env.UX06_PLAN_TEST_OUTPUT,"Actual verifier artifact directory must be specified by harness");
   const fs=require("node:fs"),output=require("node:path");fs.writeFileSync(output.join(process.env.UX06_PLAN_TEST_OUTPUT,"browser-"+width+"-partial.json"),partial,{flag:"wx",mode:0o600});fs.writeFileSync(output.join(process.env.UX06_PLAN_TEST_OUTPUT,"browser-"+width+"-complete.json"),full,{flag:"wx",mode:0o600});

   fs.writeFileSync(output.join(process.env.UX06_PLAN_TEST_OUTPUT,"browser-"+width+"-candidate.json"),JSON.stringify({candidate_tree:candidateID,counts:await page.locator("#candidate-counts").innerText()}),{flag:"wx",mode:0o600});
   const upload=async text=>page.locator("#plan-import").setInputFiles({name:"proposal.json",mimeType:"application/json",buffer:Buffer.from(text)});
   await upload(partial);await waitPlan("7 unresolved");assert.match(await page.locator("#review-directory-command").innerText(),/Compute a complete candidate/);assert(await page.locator("#candidate-result").isHidden());assert(await page.locator("#candidate-preview").isDisabled());await upload(full);await waitPlan("Complete proposal");
   parsed.selections[0].selected.sha256="0".repeat(64);await upload(JSON.stringify(parsed)+"\n");await waitPlan("tampered");assert.equal(await page.getByRole("combobox",{name:"Resolution choice for Folder/left.txt",exact:true}).inputValue(),"left");
   const resign=p=>{delete p.digest_sha256;return JSON.stringify({...p,digest_sha256:require("node:crypto").createHash("sha256").update(JSON.stringify(p)).digest("hex")})+"\n";};
   await upload(resign(parsed));await waitPlan("tampered");
   const dup=JSON.parse(full);dup.selections.push(dup.selections[0]);await upload(resign(dup));await waitPlan("duplicate selection");
   const unknown=JSON.parse(full);unknown.selections[0].path="missing.txt";await upload(resign(unknown));await waitPlan("unknown path");
   await upload("x".repeat(8*1024*1024+1));await waitPlan("too large");await upload(full);await waitPlan("Complete proposal");
   await upload(resign(parsed));await waitPlan("tampered");
   // Keep complete plan choices during inspection pagination. Revision change resets them.
   await page.locator("#conflict-prev").click();await page.waitForFunction(()=>document.querySelector("#conflict-summary").textContent.includes("5–8")&&!document.querySelector("#reload").disabled,{},{timeout:90000});
   assert.match(await page.locator("#plan-status").innerText(),/tampered/);assert.equal(await page.locator(".plan-card").count(),7);
   const left=await page.locator("#conflict-left").inputValue(),right=await page.locator("#conflict-right").inputValue();
   await page.locator("#conflict-left").selectOption(right);assert(await page.locator("#conflict-result").isHidden());
   await page.locator("#conflict-right").selectOption(left);await page.locator("#conflict-inspect").click();
   await page.waitForFunction(()=>document.querySelector("#conflict-summary").textContent.includes("1–4")&&document.querySelector("#reload").disabled===false,{},{timeout:90000});
   await page.locator("#plan-load").click();await waitPlan("7 unresolved");await upload(full);await waitPlan("stale");assert.match(await page.locator("#plan-status").innerText(),/stale/);
   const overflow=await page.evaluate(()=>({width:innerWidth,scroll:document.documentElement.scrollWidth,offenders:[...document.querySelectorAll("body *")].filter(e=>e.getBoundingClientRect().right>innerWidth+1||e.scrollWidth>e.clientWidth+1).map(e=>[e.tagName,e.id,e.className,e.getBoundingClientRect().right,e.scrollWidth,e.clientWidth])}));assert(overflow.scroll<=overflow.width+1,JSON.stringify(overflow));
   assert(candidateRequests.length>=2);
   for(const q of candidateRequests){assert.equal(q.method,"GET");assert.deepEqual(q.keys,["base","left","path","recipe","right"]);assert.match(q.recipe,/^[blrd]{7}$/);assert.equal(q.post,null);}
   assert.deepEqual(candidateResponses,[{path:"assets/mesh.bin",status:422},{path:"README.md",status:200}]);
   assert.deepEqual(pageErrors,[]);assert.deepEqual(errors,["Failed to load resource: the server responded with a status of 422 (Unprocessable Entity)"]);assert.deepEqual(external,[]);
   console.log("PASS actual local native reads, binary/text, revision, history, log/show/diff at "+width+"px; no horizontal overflow/uncaught errors/non-loopback requests; one exact expected binary refusal 422.");
   await page.screenshot({path:require("node:path").join(__dirname,"native-"+width+".png"),fullPage:true});
   await ctx.close();
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
