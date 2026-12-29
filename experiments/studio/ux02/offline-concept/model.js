/* Offline synthetic workflow model. Not production authorization or a Pebble repository API. */
(function (root) {
  "use strict";
  const conflicts = [
    {id:"lighting",path:"assets/harbor-light.mesh",kind:"Binary / mesh",base:"demo-mesh-81",incoming:"demo-mesh-92",target:"demo-mesh-85",
      description:"Two collaborators changed the same mesh. Neither version is silently merged.",bothPath:"assets/harbor-light.incoming.mesh"},
    {id:"scene",path:"src/scene.ts",kind:"Text",base:"demo-src-14",incoming:"demo-src-18",target:"demo-src-16",
      description:"Both changes adjust the lighting factor. Choose an exact version for this model.",bothPath:null}
  ];
  const seedFiles = [
    {path:"README.md",kind:"Text",size:"2.4 KiB",availability:"Pinned",content:"# Northstar\nA synthetic mixed code and 3D asset repository.",change:false},
    {path:"src/scene.ts",kind:"Text",size:"1.2 KiB",availability:"Pinned",content:"export const lightingFactor = 0.80;\nexport const renderMode = 'deferred';",change:true},
    {path:"src/camera.ts",kind:"Text",size:"3.1 KiB",availability:"Cached",content:"export const camera = { fov: 70, near: 0.1 };",change:true},
    {path:"assets/harbor-light.mesh",kind:"Binary",size:"16 MiB",availability:"Partially cached",content:null,change:true},
    {path:"assets/sky.texture",kind:"Binary",size:"32 MiB",availability:"Missing",content:null,change:false},
    {path:"tests/scene.test.ts",kind:"Text",size:"2.8 KiB",availability:"Pinned",content:"test('lighting is normalized', () => {\n  expect(lightingFactor).toBeLessThanOrEqual(1);\n});",change:true},
    {path:"build/project.lock",kind:"Generated text",size:"1.0 KiB",availability:"Cached",content:"# synthetic generated manifest\nformat-version = 2",change:false}
  ];
  const initial = () => ({target:42,planBase:42,candidate:1,choices:{},approval:null,check:null,queue:null,published:null,archive:[],events:[{action:"Draft created",detail:"Demo change #17 against main-42"}],viewed:{},comments:[],inventory:13,issueState:{21:"Open",24:"Open",19:"Closed"}});
  const id = n => "demo-main-" + n;
  const rev = s => "demo-change-r" + s.candidate;
  const basis = s => ({target:id(s.target),candidate:rev(s),policy:"demo-policy-v1"});
  const match = (s,e) => !!e && ["target","candidate","policy"].every(k=>e[k]===basis(s)[k]);
  // Synthetic object-pair identity, not a cryptographic typed ID. Only this
  // review-progress indicator can remain current for an unchanged pair.
  const pairId = (s,path) => {
    const c=conflicts.find(x=>x.path===path);
    return c?"demo-pair:"+path+":"+s.planBase+":"+(s.choices[c.id]||"pending"):"demo-pair:"+path+":fixed";
  };
  const isViewed = (s,path) => s.viewed[path]===pairId(s,path);
  const stale = s => s.planBase!==s.target;
  const unresolved = s => conflicts.filter(c=>!s.choices[c.id]).length;
  const blockers = s => {
    if(s.published) return ["This demo change is already published."];
    const issues=[];
    if(stale(s)) issues.push("Target advanced. Refresh the conflict plan.");
    if(unresolved(s)) issues.push(unresolved(s)+" conflict choice"+(unresolved(s)===1?"":"s")+" pending.");
    if(!match(s,s.approval)) issues.push("Candidate-specific review required.");
    if(!match(s,s.check)||s.check.result!=="pass") issues.push("Candidate-specific passing check required.");
    return issues;
  };
  function addEvent(s,action,detail){s.events.push({action,detail});}
  function snapshot(s,reason){
    s.archive.push({reason,candidate:rev(s),target:id(s.planBase),choices:{...s.choices},review:s.approval,check:s.check});
  }
  const ensure = (cond,msg) => {if(!cond) throw new Error(msg);};
  function apply(state,action,payload={}){
    if(action==="reset") return initial();
    const s=JSON.parse(JSON.stringify(state));
    const editable=()=>ensure(!s.published,"Published demo change is immutable. Reset to try again.");
    switch(action){
      case "choose":{
        editable();ensure(!stale(s),"Refresh the stale conflict plan before choosing.");
        const c=conflicts.find(x=>x.id===payload.id);ensure(c,"Unknown conflict.");
        ensure(["incoming","target",...(c.bothPath?["both"]:[])].includes(payload.choice),"This choice is not allowed.");
        if(s.choices[c.id]===payload.choice)return s;
        snapshot(s,"Draft choice changed");s.choices[c.id]=payload.choice;s.candidate++;
        addEvent(s,"New candidate",c.path+": "+payload.choice+" · "+rev(s));break;
      }
      case "advance":
        editable();s.target++;addEvent(s,"Target advanced",id(s.target)+"; prior plan, review, check and queue are stale.");break;
      case "refresh":
        editable();ensure(stale(s),"Plan already based on current target.");
        snapshot(s,"Superseded target basis");s.planBase=s.target;s.candidate++;s.choices={};
        addEvent(s,"Fresh plan",rev(s)+" against "+id(s.target)+"; previous choices archived.");break;
      case "approve":
        editable();ensure(!stale(s)&&!unresolved(s),"Resolve all current conflicts before review.");
        s.approval={...basis(s),actor:"Demo reviewer / Maya",decision:"approve"};
        addEvent(s,"Simulated approval",rev(s)+" against "+id(s.target));break;
      case "check":
        editable();ensure(!stale(s)&&!unresolved(s),"Resolve all current conflicts before checks.");
        ensure(["pass","fail"].includes(payload.result),"Unknown check result.");
        s.check={...basis(s),actor:"Demo runner",config:"demo-checks-v1",result:payload.result};
        addEvent(s,"Simulated check "+payload.result,rev(s)+" against "+id(s.target));break;
      case "queue":
        editable();ensure(!blockers(s).length,"Publication gates not met.");
        s.queue={...basis(s),status:"queued"};addEvent(s,"Simulated enqueue",rev(s));break;
      case "publish":
        editable();ensure(!blockers(s).length&&match(s,s.queue),"Current approved, tested queue entry required.");
        s.published={...basis(s),status:"simulated-published",newTarget:id(s.target+1)};
        s.target++;addEvent(s,"Simulated publish",s.published.candidate+" → "+s.published.newTarget+"; no real repository changed.");break;
      case "view":
        ensure(seedFiles.some(f=>f.path===payload.path),"Unknown file.");
        s.viewed[payload.path]=pairId(s,payload.path);break;
      case "comment":
        ensure(seedFiles.some(f=>f.path===payload.path),"Unknown file.");
        ensure(typeof payload.text==="string"&&payload.text.trim().length>0&&payload.text.length<=500,"Comment must be 1–500 characters.");
        s.comments.push({path:payload.path,text:payload.text.trim(),candidate:rev(s),pair:pairId(s,payload.path)});
        addEvent(s,"Local draft comment",payload.path);break;
      case "inventory":
        ensure(Number.isInteger(payload.count)&&payload.count>=0&&payload.count<=13,"Invalid inventory.");
        s.inventory=payload.count;break;
      case "issue":
        ensure(Object.hasOwn(s.issueState,payload.id),"Unknown issue.");ensure(["Open","Closed"].includes(payload.status),"Unknown status.");
        s.issueState[payload.id]=payload.status;addEvent(s,"Local issue state",payload.id+" · "+payload.status);break;
      default: throw new Error("Unknown action.");
    }
    return s;
  }
  function exportPlan(s){return {kind:"pebble-studio-synthetic-plan-v1",notAuthority:true,scope:"Demo only. No actual typed IDs, object bytes or authorization.",basis:basis(s),planTarget:id(s.planBase),choices:s.choices,unresolved:unresolved(s),stale:stale(s),previous:s.archive};}
  const transfer = s=>({logicalMiB:16,matchingMiB:13,newMiB:3,alreadyLocalMiB:s.inventory,requiredMiB:16-s.inventory});
  const API={conflicts,seedFiles,initial,id,rev,basis,match,pairId,isViewed,stale,unresolved,blockers,apply,exportPlan,transfer};
  if(typeof module!=="undefined"&&module.exports)module.exports=API;else root.PebbleModel=API;
})(typeof globalThis!=="undefined"?globalThis:this);
