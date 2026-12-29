"use strict";
const {chromium}=require("playwright"),assert=require("node:assert/strict");
const url=new URL(process.argv[2]);assert.equal(url.protocol,"http:");assert.equal(url.hostname,"127.0.0.1");assert(url.port);assert.equal(url.pathname,"/");
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROMIUM_PATH||"/tmp/chromium",args:["--no-sandbox"]});
 try{
  for(const width of [1440,390]){
   const ctx=await browser.newContext({viewport:{width,height:width===1440?900:844},hasTouch:width===390});
   const page=await ctx.newPage(),errors=[],external=[];
   page.on("pageerror",e=>errors.push(String(e)));page.on("console",m=>{if(m.type()==="error")errors.push(m.text())});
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
   const overflow=await page.evaluate(()=>({width:innerWidth,scroll:document.documentElement.scrollWidth,offenders:[...document.querySelectorAll("body *")].filter(e=>e.getBoundingClientRect().right>innerWidth+1||e.scrollWidth>e.clientWidth+1).map(e=>[e.tagName,e.id,e.className,e.getBoundingClientRect().right,e.scrollWidth,e.clientWidth])}));assert(overflow.scroll<=overflow.width+1,JSON.stringify(overflow));
   assert.deepEqual(errors,[]);assert.deepEqual(external,[]);
   console.log("PASS actual local native reads, binary/text, revision, history, log/show/diff at "+width+"px; no horizontal overflow/errors/non-loopback requests.");
   await page.screenshot({path:require("node:path").join(__dirname,"native-"+width+".png"),fullPage:true});
   await ctx.close();
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
