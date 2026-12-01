"use strict";
// R1 real local HTTP + jsdom; no paid model or visual-browser claim.
const {JSDOM,VirtualConsole}=require("jsdom"),assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path");
const base=process.env.PROMOTION_TEST_URL,scenarios={},errors=[];
if(!/^http:\/\/127\.0\.0\.1:\d+$/.test(base))throw Error("Disposable server required");
const el=(d,id)=>d.window.document.getElementById(id);
const storage=d=>Object.fromEntries(Object.keys(d.window.localStorage).map(k=>[k,d.window.localStorage.getItem(k)]));
async function wait(fn,label){const end=Date.now()+15000;while(Date.now()<end){if(fn())return;await new Promise(r=>setTimeout(r,15));}throw Error("Timeout "+label);}
async function idle(d){await wait(()=>!el(d,"new-demo").disabled,"idle");}
async function page(saved={}){
 const vc=new VirtualConsole();vc.on("jsdomError",e=>errors.push(e.message));
 const d=new JSDOM(await(await fetch(base+"/sales-consult")).text(),{url:base+"/sales-consult",runScripts:"outside-only",pretendToBeVisual:true,virtualConsole:vc});
 d.window.fetch=(url,opts)=>fetch(new URL(url,base),opts);Object.entries(saved).forEach(([k,v])=>d.window.localStorage.setItem(k,v));
 d.window.addEventListener("error",e=>errors.push(e.message));await require("./load_sales_ui.cjs")(d.window,base);
 await wait(()=>el(d,"scenario-select").options.length===40,"scenario list");await idle(d);return d;
}
function input(d,id,value){const n=el(d,id);if(n.type==="checkbox")n.checked=value;else n.value=value;n.dispatchEvent(new d.window.Event("input",{bubbles:true}));}
async function click(d,id){assert(!el(d,id).disabled,id+" disabled");el(d,id).click();await idle(d);}
async function send(d,text){input(d,"message-text",text);el(d,"message-form").dispatchEvent(new d.window.Event("submit",{bubbles:true,cancelable:true}));await idle(d);}
async function current(d){const a=JSON.parse(d.window.localStorage.getItem("sales.workflow.active"));return (await(await fetch(base+"/api/sales/"+a.id,{headers:{Authorization:"Bearer "+a.token}})).json()).workflow;}
(async()=>{
 let d=await page();await click(d,"new-demo");
 await send(d,"Mình thấy bộ 350k nhưng ngân sách tối đa 100k cả ship. Cần sạc cho thiết bị mẫu C, đã có cáp C-C, giao vùng A.");
 let row=d.window.document.querySelector('[data-need-field="budget_vnd"]');
 assert.match(row.textContent,/100000/);assert.match(row.querySelector("blockquote").textContent,/ngân sách tối đa 100k/);
 assert.doesNotMatch(row.querySelector("blockquote").textContent,/350/);
 scenarios.budget_and_exact_customer_source_are_visible=true;
 row.querySelector('[data-correct-field="budget_vnd"]').click();assert(el(d,"correction-form").closest("details").open);
 assert.equal(el(d,"correction-field").value,"budget_vnd");assert.equal(el(d,"correction-value").value,"100000");
 assert.equal(d.window.document.activeElement.id,"correction-note");
 scenarios.adjacent_correction_opens_existing_form_with_focus=true;
 d.window.document.querySelector("#choices [data-quote-choice]").click();await idle(d);
 input(d,"quote-zone","zone_a");input(d,"quote-promotion","");input(d,"quote-fixture-policy",true);
 el(d,"quote-form").dispatchEvent(new d.window.Event("submit",{bubbles:true,cancelable:true}));await idle(d);
 assert.match(el(d,"quote-summary").textContent,/Vượt ngân sách/);assert(el(d,"confirm-quote").disabled);
 assert.equal((await current(d)).orders.filter(o=>o.kind==="quote_draft").length,0);
 scenarios.over_budget_quote_cannot_confirm_in_ui=true;
 input(d,"message-text","Bản đang soạn chưa gửi");let saved=storage(d);d.window.close();d=await page(saved);
 assert.equal(el(d,"message-text").value,"Bản đang soạn chưa gửi");assert(el(d,"confirm-quote").disabled);
 assert.match(d.window.document.querySelector('[data-need-field="budget_vnd"]').textContent,/100000/);
 scenarios.reload_keeps_source_block_and_unsent_text=true;
 await send(d,"Đổi ngân sách thành 100k hoặc 350k cả ship.");
 assert.match(el(d,"next-question").textContent,/Mức ngân sách/);
 assert.match(d.window.document.querySelector('[data-need-field="budget_vnd"]').textContent,/Cần làm rõ/);
 await send(d,"100k cả ship");assert.equal((await current(d)).profiles.at(-1).slots.budget_vnd.value,100000);
 scenarios.ambiguous_budget_asks_and_explicit_answer_resolves=true;
 await send(d,"Không cần sạc nhanh, chỉ sạc cơ bản.");
 assert.equal((await current(d)).profiles.at(-1).slots.use_case.value,"basic_charging");
 assert.match(d.window.document.querySelector('[data-need-field="use_case"]').textContent,/Sạc cơ bản/);
 scenarios.negated_fast_charging_keeps_correct_function=true;
 await send(d,"Đổi ngân sách thành tối đa hai trăm ngàn mỗi món, ưu tiên dễ bỏ túi.");
 row=d.window.document.querySelector('[data-need-field="budget_vnd"]');assert.match(row.textContent,/200000/);assert.match(row.querySelector("blockquote").textContent,/hai trăm ngàn/);
 row=d.window.document.querySelector('[data-need-field="preference"]');assert.match(row.textContent,/Gọn nhẹ/);assert.match(row.textContent,/Sở thích/);scenarios.word_money_and_soft_pocket_preference_keep_original_sources=true;
 await send(d,"Không cần nhỏ gọn nữa.");row=d.window.document.querySelector('[data-need-field="preference"]');assert.match(row.textContent,/Chưa biết/);assert.match(row.querySelector("blockquote").textContent,/Không cần/);scenarios.declined_compact_preference_is_cleared_in_ui=true;
 assert.deepEqual(errors,[]);
 const result={passed:true,scenarios,errors,real_model_calls:0,visual_browser_qa:false};
 fs.mkdirSync(process.env.PROMOTION_UI_ARTIFACT_DIR,{recursive:true});fs.writeFileSync(path.join(process.env.PROMOTION_UI_ARTIFACT_DIR,"language-dom.json"),JSON.stringify(result,null,2)+"\n");
 console.log(JSON.stringify(result));d.window.close();
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
