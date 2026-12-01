"use strict";
// jsdom + actual HTTP, not visual/browser or human acceptance.
const {JSDOM} = require("jsdom"), fs=require("node:fs"), path=require("node:path"), assert=require("node:assert/strict");
const base=process.env.PROMOTION_TEST_URL;
if(!/^http:\/\/127\.0\.0\.1:\d+$/.test(base)) throw Error("Disposable localhost server required");
const scenarios={};
async function wait(fn) { const end=Date.now()+10000; while(Date.now()<end) { if(fn()) return; await new Promise(r=>setTimeout(r,15)); } throw Error("Timeout waiting for import UI"); }
(async()=>{
  const response=await fetch(base+"/sales-import"); assert.equal(response.status,200);
  const dom=new JSDOM(await response.text(),{url:base+"/sales-import",runScripts:"outside-only"});
  const w=dom.window, el=id=>w.document.getElementById(id), requests=[];
  w.fetch=async(url,options={})=>{ const res=await fetch(new URL(url,base),options); requests.push({path:url,method:options.method||"GET",status:res.status});return res; };
  w.localStorage.setItem("sales.active","existing_user_session_sentinel");
  w.eval(await (await fetch(base+"/assets/sales-import.js")).text());
  async function click(id) { assert(!el(id).disabled,id); el(id).click(); await wait(()=>!el("load-starter").disabled); }
  await click("load-starter");
  assert(el("commit-import").disabled);
  assert(!requests.some(r=>r.method==="POST")); scenarios.load_starter_does_not_write=true;
  const raw=JSON.parse(el("import-json").value); raw.offers[0].price_vnd.value=-1;
  el("import-json").value=JSON.stringify(raw);
  await click("preview-import"); assert.match(el("import-preview").textContent,/offers.0.price_vnd.value/);
  assert(el("commit-import").disabled); scenarios.field_errors_block_import=true;
  await click("load-starter"); await click("preview-import");
  assert(!el("commit-import").disabled); assert.match(el("import-status").textContent,/Chưa ghi dữ liệu/);
  assert(!requests.some(r=>/^\/api\/sales\/imports\/[^/]+$/.test(r.path)&&r.path!=="/api/sales/imports/preview"&&r.method==="POST"));
  scenarios.preview_has_no_commit_request=true;
  await click("commit-import"); assert.equal(el("import-result").querySelectorAll("td").length,16*4);
  assert.match(el("import-result").textContent,/Chưa biết/);
  assert.match(el("import-result").textContent,/Chờ duyệt/); scenarios.commit_reads_back_imported_catalog=true;
  assert.equal(w.localStorage.getItem("sales.active"),"existing_user_session_sentinel"); scenarios.user_session_preserved=true;
  await click("commit-import"); assert.match(el("import-status").textContent,/không nhập trùng/);
  scenarios.repeat_replays_same_workspace=true;
  const details=JSON.parse(el("import-details").textContent);
  assert.equal(details.quotes.length,0); assert.equal(details.profiles.length,0);
  for(const forbidden of ['"expected"','"design_case"','"labels"']) assert(!JSON.stringify(details).includes(forbidden));
  assert.equal(details.offers.length,16); assert.equal(details.facts.filter(f=>f.origin==="public").length,7);
  scenarios.no_evaluation_labels_and_public_facts_separate=true;
  const originalIdentity=w.sessionStorage.getItem("sales.import.identity");
  el("another-import").click(); assert.equal(w.sessionStorage.getItem("sales.import.identity"),null);
  await click("preview-import"); await click("commit-import");
  assert.notEqual(w.sessionStorage.getItem("sales.import.identity"),originalIdentity);
  scenarios.explicit_new_demo_gets_new_identity=true;
  const result={passed:true,kind:"jsdom_actual_HTTP_synthetic_not_visual_QA",scenarios,request_count:requests.length,real_model_calls:0};
  fs.writeFileSync(path.join(process.env.PROMOTION_UI_ARTIFACT_DIR,"sales-import-dom.json"),JSON.stringify(result,null,2));
  dom.window.close(); console.log(JSON.stringify(result));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
