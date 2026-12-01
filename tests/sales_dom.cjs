"use strict";
// Automated synthetic DOM over actual local HTTP, not a real customer or visual QA.
const { JSDOM, VirtualConsole } = require("jsdom"),
  fs = require("node:fs"),
  path = require("node:path"),
  assert = require("node:assert/strict");
const base = process.env.PROMOTION_TEST_URL;
if (!/^http:\/\/127\.0\.0\.1:\d+$/.test(base))
  throw Error("Local test server required");
const root = path.resolve(__dirname, ".."),
  out =
    process.env.PROMOTION_UI_ARTIFACT_DIR ||
    path.join(root, ".runtime/sales-dom");
fs.mkdirSync(out, { recursive: true });
const html = fs.readFileSync(path.join(root, "app/static/sales.html"), "utf8"),
  js = fs.readFileSync(path.join(root, "app/static/sales.js"), "utf8");
const scenarios = {},
  errors = [],
  downloads = [],
  requests = [];
async function wait(fn, label) {
  const until = Date.now() + 12000;
  while (Date.now() < until) {
    if (fn()) return;
    await new Promise((r) => setTimeout(r, 15));
  }
  throw Error("Timeout: " + label);
}
async function page(storage = {}) {
  const vc = new VirtualConsole();
  vc.on("jsdomError", (e) => errors.push(e.message));
  const dom = new JSDOM(html, {
    url: base,
    runScripts: "outside-only",
    pretendToBeVisual: true,
    virtualConsole: vc,
  });
  const w = dom.window;
  w.HTMLElement.prototype.scrollIntoView = function () {};
  w.HTMLAnchorElement.prototype.click = function () {};
  w.Blob = Blob;
  w.URL.createObjectURL = (blob) => {
    downloads.push(blob);
    return "blob:synthetic-export";
  };
  w.URL.revokeObjectURL = () => {};
  w.fetch = async (url, options = {}) => {
    const response = await fetch(new URL(url, base), options);
    requests.push({
      path: new URL(url, base).pathname,
      status: response.status,
      method: options.method || "GET",
    });
    return response;
  };
  for (const [k, v] of Object.entries(storage)) w.localStorage.setItem(k, v);
  w.addEventListener("error", (e) => errors.push(e.message));
  w.eval(js);
  if (storage["sales.active"])
    await wait(
      () => !w.document.getElementById("sales-content").hidden,
      "workspace restore",
    );
  return dom;
}
function d(dom) {
  return dom.window.document;
}
function n(dom, id) {
  return d(dom).getElementById(id);
}
function input(dom, id, value) {
  n(dom, id).value = value;
  n(dom, id).dispatchEvent(new dom.window.Event("input", { bubbles: true }));
}
async function click(dom, id) {
  assert(!n(dom, id).disabled, id + " disabled");
  n(dom, id).click();
  await wait(() => !n(dom, "sales-create").disabled, id);
}
async function submit(dom, id) {
  n(dom, id).dispatchEvent(
    new dom.window.Event("submit", { bubbles: true, cancelable: true }),
  );
  await wait(() => !n(dom, "sales-create").disabled, id);
}
function noError(dom) {
  assert(n(dom, "sales-error").hidden, n(dom, "sales-error").textContent);
}
function view(dom, key) {
  d(dom)
    .querySelector('[data-view="' + key + '"]')
    .click();
}
async function reload(dom) {
  const storage = {};
  for (let i = 0; i < dom.window.localStorage.length; i++) {
    const k = dom.window.localStorage.key(i);
    storage[k] = dom.window.localStorage.getItem(k);
  }
  dom.window.close();
  return page(storage);
}
(async () => {
  const styleResponse=await fetch(base+"/assets/sales-experience.css");
  assert.equal(styleResponse.status,200);
  assert.match(styleResponse.headers.get("content-type"),/text\/css/);
  let dom = await page();
  const ids=[...d(dom).querySelectorAll("[id]")].map((node)=>node.id);
  assert.equal(new Set(ids).size,ids.length);
  assert(d(dom).querySelector('link[href="/assets/sales-experience.css"]'));
  scenarios.stylesheet_served_and_accessible_controls_have_unique_ids=true;
  input(dom, "sales-name", "Synthetic DOM sales shop");
  await click(dom, "sales-demo");
  noError(dom);
  assert(!n(dom, "sales-demo-banner").hidden);
  assert.equal(n(dom, "stat-products").textContent, "3");
  scenarios.explicit_synthetic_catalog = true;
  assert(!n(dom,"view-home").hidden);
  assert.equal(n(dom,"home-actions").querySelectorAll("button").length,3);
  assert.equal(n(dom,"data-checklist").querySelectorAll('[role="listitem"]').length,5);
  assert.equal(n(dom,"data-checklist").querySelector("progress").value,2);
  scenarios.home_uses_real_workspace_counts_and_explicit_checklist = true;
  input(dom,"consult-message","Nội dung đang soạn của người dùng");
  const beforeTemplate=requests.length;
  d(dom).querySelector('[data-scenario="gift"]').click();
  assert.match(n(dom,"consult-message").value,/món quà/);
  assert.equal(requests.length,beforeTemplate);
  n(dom,"scenario-undo").click();
  assert.equal(n(dom,"consult-message").value,"Nội dung đang soạn của người dùng");
  scenarios.scenario_fills_draft_without_calling_model_and_can_undo = true;
  d(dom).querySelector('[data-scenario="budget"]').click();
  input(dom,"consult-message","Phần người dùng chỉnh thêm cần được giữ");
  n(dom,"scenario-undo").click();
  assert.equal(n(dom,"consult-message").value,"Phần người dùng chỉnh thêm cần được giữ");
  scenarios.template_undo_preserves_subsequent_user_edits = true;
  view(dom,"catalog");
  input(dom,"product-search","bo sac");
  assert.equal(n(dom,"product-list").querySelectorAll("[data-product-card]").length,1);
  input(dom,"product-search","");
  n(dom,"product-filter").value="missing";
  n(dom,"product-filter").dispatchEvent(new dom.window.Event("change",{bubbles:true}));
  assert.equal(n(dom,"product-list").querySelectorAll("[data-product-card]").length,1);
  assert.match(n(dom,"product-list").textContent,/Chưa có giá/);
  scenarios.accent_insensitive_search_and_missing_data_filter = true;
  n(dom,"product-filter").value="all";
  n(dom,"product-filter").dispatchEvent(new dom.window.Event("change",{bubbles:true}));
  for (const id of ["demo_headset","demo_charger"]) d(dom).querySelector('[data-compare-product="'+id+'"]').click();
  assert(!n(dom,"compare-tray").hidden);
  assert(!n(dom,"compare-open").disabled);
  n(dom,"compare-open").click();
  assert(n(dom,"product-compare").open);
  assert.match(n(dom,"compare-content").textContent,/Chưa có giá/);
  assert.match(n(dom,"compare-content").textContent,/Chưa xác nhận tồn/);
  assert(n(dom,"compare-content").querySelectorAll("button")[1].disabled);
  n(dom,"compare-close").click();
  assert(!n(dom,"product-compare").open);
  assert.equal(d(dom).activeElement,n(dom,"compare-open"));
  n(dom,"compare-clear").click();
  scenarios.comparison_keeps_unknowns_and_restores_focus = true;
  view(dom, "care");
  input(dom, "customer-name", "SYNTHETIC DOM CUSTOMER");
  input(dom, "customer-phone", "test_only_not_a_phone");
  input(dom, "customer-notes", "Synthetic needs, not a real customer");
  await submit(dom, "customer-form");
  noError(dom);
  assert.equal(n(dom, "stat-customers").textContent, "1");
  assert.match(n(dom, "customer-list").textContent, /Chưa ghi nhận đồng ý/);
  scenarios.customer_created_without_invented_contact_consent = true;
  view(dom, "consult");
  input(dom, "consult-message", "Khách cần tai nghe gọn nhẹ");
  input(dom, "consult-budget", "300000");
  await click(dom, "consult-generate");
  noError(dom);
  assert.match(n(dom, "consult-result").textContent, /không phải AI/);
  assert.equal(
    n(dom, "consult-result").querySelectorAll("[data-product-card]").length,
    1,
  );
  assert.match(n(dom, "consult-result").textContent, /299/);
  scenarios.catalog_recommendation_and_budget = true;
  n(dom,"consult-result").querySelector("[data-draft-followup]").click();
  assert(!n(dom,"view-care").hidden);
  assert.match(n(dom,"followup-title").value,/Theo dõi nhu cầu/);
  assert.equal(n(dom,"stat-followups").textContent,"0");
  scenarios.advice_to_followup_is_manual_not_a_created_promise = true;
  view(dom,"consult");
  n(dom, "consult-result").querySelector("[data-add-product]").click();
  view(dom, "orders");
  const quantity = n(dom, "sales-cart").querySelector("input");
  quantity.value = "2";
  quantity.dispatchEvent(new dom.window.Event("change", { bubbles: true }));
  await click(dom, "order-create");
  noError(dom);
  assert.equal(n(dom, "stat-orders").textContent, "1");
  assert.match(n(dom, "order-list").textContent, /598/);
  assert.match(n(dom, "order-list").textContent, /Chưa thanh toán/);
  scenarios.server_priced_draft_order_no_payment = true;
  view(dom, "care");
  input(dom, "followup-title", "Synthetic internal followup");
  await submit(dom, "followup-form");
  noError(dom);
  assert.equal(n(dom, "stat-followups").textContent, "1");
  n(dom, "followup-list").querySelector("button").click();
  await wait(
    () => n(dom, "stat-followups").textContent === "0",
    "followup complete",
  );
  scenarios.internal_followup_can_be_completed = true;
  input(dom, "care-message", "Khách hỏi thủ tục đổi trả");
  n(dom, "care-topic").value = "returns";
  await click(dom, "care-generate");
  noError(dom);
  assert.match(n(dom, "care-result").textContent, /Chưa có chính sách/);
  scenarios.missing_policy_kept_unknown_no_refund_promise = true;
  const reply = n(dom, "care-result").querySelector("textarea");
  reply.value = "Synthetic human edited care response";
  reply.dispatchEvent(new dom.window.Event("input", { bubbles: true }));
  n(dom, "care-result").querySelector("[data-save-reply]").click();
  await wait(() => !n(dom, "sales-create").disabled, "save edited care reply");
  noError(dom);
  assert.match(n(dom, "care-result").textContent, /người dùng sửa/);
  scenarios.human_can_edit_reply_without_overwriting_original = true;
  view(dom, "catalog");
  d(dom).querySelector('[data-edit-product="demo_headset"]').click();
  input(dom, "product-price", "399000");
  await submit(dom, "product-form");
  noError(dom);
  view(dom, "consult");
  assert.match(n(dom, "consult-result").textContent, /thuộc bản cũ/);
  assert(n(dom, "consult-result").querySelector("[data-add-product]").disabled);
  view(dom, "orders");
  assert.match(n(dom, "order-list").textContent, /598/);
  scenarios.catalog_change_stales_advice_preserves_order_snapshot = true;
  view(dom, "consult");
  input(dom, "consult-message", "Unsaved synthetic draft survives reload");
  dom = await reload(dom);
  assert.equal(
    n(dom, "consult-message").value,
    "Unsaved synthetic draft survives reload",
  );
  assert.equal(n(dom, "stat-orders").textContent, "1");
  scenarios.reload_restores_records_and_unsaved_text = true;
  view(dom,"care");
  input(dom,"followup-title","Việc giả lập quá hạn");
  input(dom,"followup-due","2000-01-01T09:00");
  await submit(dom,"followup-form");
  noError(dom);
  n(dom,"followup-filter").value="overdue";
  n(dom,"followup-filter").dispatchEvent(new dom.window.Event("change",{bubbles:true}));
  assert.equal(n(dom,"followup-list").querySelectorAll("[data-followup]").length,1);
  assert.match(n(dom,"followup-list").textContent,/Quá hẹn/);
  view(dom,"home");
  assert.equal(n(dom,"home-tasks").querySelectorAll("[data-home-task]").length,1);
  assert.equal(n(dom,"nav-task-count").textContent,"1");
  assert.match(n(dom,"home-summary").textContent,/1 việc đã quá hẹn/);
  scenarios.overdue_tasks_and_home_queue_use_actual_saved_tasks = true;
  view(dom,"catalog");
  n(dom,"product-reset").click();
  input(dom,"product-name","Phụ kiện bổ sung giả lập");
  input(dom,"product-price","0");
  input(dom,"product-stock","1");
  await submit(dom,"product-form");
  noError(dom);
  const cards=n(dom,"product-list").querySelectorAll("[data-product-card]");
  assert.equal(cards.length,4);
  for (const card of [...cards].slice(0,3)) card.querySelector("[data-compare-product]").click();
  cards[3].querySelector("[data-compare-product]").click();
  assert.match(n(dom,"compare-count").textContent,/3\/3/);
  assert.equal(cards[3].querySelector("[data-compare-product]").getAttribute("aria-pressed"),"false");
  scenarios.comparison_limit_is_three_and_does_not_drop_existing_choices = true;
  n(dom,"compare-clear").click();
  const freeCard=[...n(dom,"product-list").querySelectorAll("[data-product-card]")].find((c)=>c.textContent.includes("Phụ kiện bổ sung giả lập"));
  assert(!freeCard.querySelector("[data-add-product]").disabled);
  freeCard.querySelector("[data-add-product]").click();
  freeCard.querySelector("[data-add-product]").click();
  view(dom,"orders");
  assert.equal(n(dom,"sales-cart").querySelector("input").value,"1");
  assert.match(n(dom,"sales-notice").textContent,/vượt số lượng/);
  assert.equal(n(dom,"nav-cart-count").textContent,"1");
  scenarios.zero_price_is_known_and_cart_add_respects_known_stock = true;
  const shortcut=new dom.window.KeyboardEvent("keydown",{key:"k",ctrlKey:true,bubbles:true,cancelable:true});
  d(dom).dispatchEvent(shortcut);
  assert(!n(dom,"view-catalog").hidden);
  assert.equal(d(dom).activeElement,n(dom,"product-search"));
  scenarios.catalog_shortcut_focuses_search = true;
  await click(dom, "sales-export");
  noError(dom);
  await wait(() => downloads.length > 0, "export");
  const bundle = JSON.parse(await downloads.at(-1).text());
  assert.equal(bundle.format, "sales-workspace-0.1");
  assert.equal(bundle.workspace.orders[0].total_vnd, 598000);
  assert(!JSON.stringify(bundle).includes("workspace_token"));
  fs.writeFileSync(
    path.join(out, "synthetic-sales-export.json"),
    JSON.stringify(bundle, null, 2),
  );
  scenarios.private_export_without_access_token = true;
  dom.window.close();
  assert.equal(errors.length, 0, errors.join("\n"));
  const result = {
    ui_revision: "sales-experience-0.1",
    passed: true,
    kind: "jsdom_actual_HTTP_synthetic_not_human_or_visual_QA",
    scenarios,
    requests: requests.length,
    client_errors: errors,
    real_model_calls: 0,
  };
  fs.writeFileSync(
    path.join(out, "sales-dom-checks.json"),
    JSON.stringify(result, null, 2),
  );
  process.stdout.write(JSON.stringify(result, null, 2));
})().catch((error) => {
  process.stderr.write(error.stack + "\n");
  process.exitCode = 1;
});
