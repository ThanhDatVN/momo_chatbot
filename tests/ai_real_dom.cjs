"use strict";
// Explicit real local-model integration; never included in ordinary synthetic regression.
const {JSDOM,VirtualConsole}=require("jsdom"),assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path");
if(process.env.REAL_LOCAL_AI_APPROVED!=="1")throw Error("Explicit local AI run required");
const base=process.env.PROMOTION_TEST_URL;if(!/^http:\/\/127\.0\.0\.1:\d+$/.test(base))throw Error("Disposable loopback server required");
const failures=[];let result=null,before=null,after=null,needs=null;
async function wait(fn,label,ms=20000){const start=Date.now();let last=0;while(Date.now()-start<ms){if(fn())return;if(ms>30000&&Date.now()-last>15000){console.log(JSON.stringify({stage:label,seconds:Math.round((Date.now()-start)/1000)}));last=Date.now();}await new Promise(r=>setTimeout(r,40));}throw Error("Timeout "+label);}
(async()=>{
 const vc=new VirtualConsole();vc.on("jsdomError",e=>failures.push(e.message));const d=new JSDOM(await(await fetch(base+"/sales-consult")).text(),{url:base+"/sales-consult",runScripts:"outside-only",pretendToBeVisual:true,virtualConsole:vc});const el=id=>d.window.document.getElementById(id);d.window.HTMLElement.prototype.scrollIntoView=function(){};
 async function doc(){const s=JSON.parse(d.window.localStorage.getItem("sales.workflow.active"));return (await fetch(base+"/api/sales/"+s.id,{headers:{Authorization:"Bearer "+s.token}})).json();}
 d.window.fetch=async(url,options)=>{if(String(url).includes("/ai/assist/")&&options?.method==="POST")before=await doc();const r=await fetch(new URL(url,base),options);if(String(url).endsWith("/consult")&&options?.method==="POST")needs=await r.clone().json();if(String(url).includes("/ai/assist/")&&options?.method==="POST"){result=await r.clone().json();after=await doc();}return r;};
 d.window.addEventListener("error",e=>failures.push(e.message));await require("./load_sales_ui.cjs")(d.window,base);
 await wait(()=>el("ai-model-status").textContent.includes("qwen3:4b")&&!el("ai-demo").disabled,"model status");el("ai-demo").click();
 await wait(()=>result&&!el("ai-assistant").hasAttribute("aria-busy"),"real-model-ui",180000);
 assert.equal(result.state,"complete",JSON.stringify(result));assert(!el("ai-result").hidden);assert(result.run.model_result);assert.equal(result.run.model,"qwen3:4b");assert(el("ai-reply").value.trim());assert(el("ai-summary").textContent.trim());assert(el("ai-sources").children.length);assert(el("ai-copy").disabled);assert.deepEqual(after,before);
 assert.equal(needs.recommendation.mode,"ai",JSON.stringify(needs.recommendation));assert.equal(needs.profile.slots.budget_vnd.value,200000);assert.equal(needs.profile.slots.preference.value,"compact");assert.equal(needs.profile.slots.preference.constraint,"preference");
 let copied=null;Object.defineProperty(d.window.navigator,"clipboard",{value:{writeText:async text=>copied=text},configurable:true});el("ai-reviewed").click();el("ai-copy").click();await wait(()=>copied!==null,"copy reviewed AI");assert.equal(copied,el("ai-reply").value);assert.deepEqual(await doc(),before);assert.deepEqual(failures,[]);
 const report={passed:true,model:result.run.model,real_local_calls:1+needs.recommendation.calls.length,need_extraction_mode:needs.recommendation.mode,need_calls:needs.recommendation.calls,word_budget_vnd:needs.profile.slots.budget_vnd.value,model_result:result.run.model_result,call:result.run.call,timing:result.run.timing,
  summary:el("ai-summary").textContent,reply:copied,citations:result.run.citations,source_count:el("ai-sources").children.length,
  preview_kept_business_exact:true,explicit_review_before_copy:true,no_outbound_message:true,paid_api_calls:0,visual_browser_qa:false,
  limit:"One synthetic UI journey with an actual local model; not human review or business response quality acceptance."};
 fs.mkdirSync(process.env.PROMOTION_UI_ARTIFACT_DIR,{recursive:true});fs.writeFileSync(path.join(process.env.PROMOTION_UI_ARTIFACT_DIR,"real-ai-dom.json"),JSON.stringify(report,null,2)+"\n");console.log(JSON.stringify(report));d.window.close();
})().catch(e=>{if(result&&process.env.PROMOTION_UI_ARTIFACT_DIR){fs.mkdirSync(process.env.PROMOTION_UI_ARTIFACT_DIR,{recursive:true});fs.writeFileSync(path.join(process.env.PROMOTION_UI_ARTIFACT_DIR,"real-ai-dom-failed.json"),JSON.stringify({passed:false,result,error:e.stack},null,2)+"\n");}console.error(e.stack);process.exitCode=1;});
