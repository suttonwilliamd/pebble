"use strict";
// Explicit timing-slot authorization needed before running this browser test.
const {chromium}=require("playwright");
const assert=require("node:assert/strict");
const {pathToFileURL}=require("node:url");
const path=require("node:path");
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROMIUM_PATH||"/usr/bin/chromium",args:["--no-sandbox"]});
 try{
  for(const width of [1440,390]){
   const context=await browser.newContext({viewport:{width,height:width===1440?900:844},isMobile:false,hasTouch:width===390,acceptDownloads:true});
   const page=await context.newPage(),errors=[],requests=[];
   page.on("pageerror",e=>errors.push(String(e)));page.on("console",msg=>{if(msg.type()==="error")errors.push(msg.text());});
   page.on("request",req=>{if(/^https?:/.test(req.url()))requests.push(req.url());});
   await context.route(/^https?:/,route=>route.abort());
   const go=name=>page.locator("#nav").getByRole("button",{name:new RegExp(name)}).click();
   const heading=async text=>assert.equal(await page.locator("#view-title").textContent(),text);
   const fit=async()=>assert(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth+1));
   await page.goto(pathToFileURL(path.join(__dirname,"index.html")).href);
   await heading("Harbor lighting update");await fit();
   assert.equal(await page.getByRole("img",{name:/16 sample chunks/}).locator(".chunk").count(),16);
   await page.locator("#inventory").selectOption("0");assert.match(await page.locator("#view").innerText(),/Required data payload in sample inventory\s+16 MiB/);
   await page.locator("#inventory").selectOption("13");assert.match(await page.locator("#view").innerText(),/Required data payload in sample inventory\s+3 MiB/);
   await page.locator("#file-filter").fill("camera");assert.equal(await page.locator(".filelist button").count(),1);
   assert.match(await page.locator(".diff").innerText(),/fov: 70/);
   await page.locator("#mark-viewed").click();assert.match(await page.locator(".filelist").innerText(),/Viewed/);
   await page.locator("#comment-text").fill("Local sample review <script>alert(1)</script>");
   await page.getByRole("button",{name:"Save demo note"}).click();assert.match(await page.locator(".comment").innerText(),/<script>/);
   await go("Conflict workbench");await heading("Conflict workbench");assert.equal(await page.locator("#conflict-count").textContent(),"2");await fit();
   await page.locator("#choose-lighting-both").click();assert.equal(await page.locator("#choose-lighting-both").getAttribute("aria-pressed"),"true");
   await page.locator("#choose-scene-target").click();assert.equal(await page.locator("#conflict-count").textContent(),"0");
   await go("Checks & queue");await heading("Checks & queue");assert(await page.locator("#enqueue").isDisabled());
   await page.locator("#approve").click();await page.locator("#fail").click();assert(await page.locator("#enqueue").isDisabled());
   await page.locator("#pass").click();assert(await page.locator("#enqueue").isEnabled());await page.locator("#enqueue").click();assert(await page.locator("#publish").isEnabled());
   await page.locator("#advance-checks").click();assert(await page.locator("#publish").isDisabled());assert.match(await page.locator("#view").innerText(),/Approval stale|Stale check/);
   await go("Conflict workbench");await page.locator("#target-action").click();
   assert.equal(await page.locator("#conflict-count").textContent(),"2");assert.match(await page.locator("#view").innerText(),/Superseded target basis/);
   const downloaded=page.waitForEvent("download");await page.getByRole("button",{name:"Export demo plan"}).click();assert.equal((await downloaded).suggestedFilename(),"pebble-synthetic-plan.json");
   await page.locator("#choose-lighting-incoming").click();await page.locator("#choose-scene-target").click();
   await go("Checks & queue");await page.locator("#approve").click();await page.locator("#pass").click();await page.locator("#enqueue").click();await page.locator("#publish").click();
   assert.match(await page.locator("#view").innerText(),/No repository was changed/);
   await go("^Issues$");await page.locator("#issue-filter").selectOption("Closed");assert.match(await page.locator("#view").innerText(),/Normalize camera test/);
   assert(!await page.locator("#issue-21").count());
   await go("Workspaces");await fit();await go("Activity & recovery");assert.match(await page.locator("#view").innerText(),/Simulated publish/);await fit();
   await go("^Files$");await page.locator("#file-filter").fill("sky");assert.match(await page.locator(".filelist").innerText(),/Missing/);await fit();
   await page.locator("#reset").click();await heading("Harbor lighting update");await fit();
   assert.deepEqual(errors,[]);assert.deepEqual(requests,[]);
   if(process.env.SCREENSHOTS)await page.screenshot({path:path.join(__dirname,"studio-"+width+".png"),fullPage:true});
   console.log("PASS browser "+width+"px: no horizontal overflow on key views, accessible control labels, asset map, inventory, text filter, escaped comment, conflict choices, stale gates, download, simulated queue/publish, issues/workspaces/activity, reset, zero remote requests/errors.");
   await context.close();
  }
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
