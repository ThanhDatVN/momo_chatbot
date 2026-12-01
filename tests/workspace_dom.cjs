"use strict";
// Unit/integration DOM simulation, NOT visual browser QA. Uses the real local HTTP API.
const { JSDOM, VirtualConsole } = require("jsdom");
const fs = require("node:fs");
const path = require("node:path");
const assert = require("node:assert/strict");
const base = process.env.PROMOTION_TEST_URL || "http://127.0.0.1:8765";
if (!/^http:\/\/127\.0\.0\.1:\d+$/.test(base))
  throw Error("This integration test only accepts a local test server");
const root = path.resolve(__dirname, ".."),
  out = path.resolve(
    process.env.PROMOTION_UI_ARTIFACT_DIR ||
      path.join(root, ".runtime/ui-test-artifacts"),
  );
fs.mkdirSync(out, { recursive: true });
const html = fs.readFileSync(path.join(root, "app/static/index.html"), "utf8"),
  js = fs.readFileSync(path.join(root, "app/static/workspace.js"), "utf8");
const http = [],
  clientErrors = [],
  scenarios = {},
  artifacts = [];
let downloads = [];
async function waitFor(fn, label, limit = 12000) {
  const end = Date.now() + limit;
  while (Date.now() < end) {
    if (fn()) return;
    await new Promise((r) => setTimeout(r, 15));
  }
  throw Error("Timed out: " + label);
}
async function page(storage) {
  const vc = new VirtualConsole();
  vc.on("jsdomError", (e) => clientErrors.push(e.message));
  const dom = new JSDOM(html, {
    url: base,
    runScripts: "outside-only",
    pretendToBeVisual: true,
    virtualConsole: vc,
  });
  const w = dom.window;
  w.HTMLElement.prototype.scrollIntoView = function () {};
  w.Blob = Blob;
  w.URL.createObjectURL = (blob) => {
    downloads.push(blob);
    return "blob:dom-integration-download";
  };
  w.URL.revokeObjectURL = () => {};
  w.HTMLAnchorElement.prototype.click = function () {};
  w.fetch = async (url, options = {}) => {
    const response = await fetch(new URL(url, base), options);
    http.push({
      path: new URL(url, base).pathname,
      method: options.method || "GET",
      status: response.status,
    });
    return response;
  };
  w.addEventListener("error", (e) => clientErrors.push(e.message));
  if (storage)
    for (const [key, value] of Object.entries(storage))
      w.localStorage.setItem(key, value);
  w.eval(js);
  await waitFor(
    () => w.document.querySelectorAll("[data-sample]").length === 3,
    "workspace initial samples",
  );
  return dom;
}
function doc(dom) {
  return dom.window.document;
}
function input(dom, id, value) {
  const node = doc(dom).getElementById(id);
  assert(node, "Missing input " + id);
  if (node.type === "checkbox") node.checked = value;
  else node.value = value;
  node.dispatchEvent(new dom.window.Event("input", { bubbles: true }));
}
async function click(dom, id) {
  const node = doc(dom).getElementById(id);
  assert(node, "Missing button " + id);
  assert(!node.disabled, "Button disabled: " + id);
  node.click();
  await waitFor(
    () => !doc(dom).getElementById("save-source").disabled,
    id + " completion",
  );
}
function noError(dom) {
  const e = doc(dom).getElementById("error");
  assert(e.hidden, e.textContent);
}
async function choose(dom, name) {
  doc(dom)
    .querySelector('[data-sample="' + name + '"]')
    .click();
  await click(dom, "save-source");
  noError(dom);
  await click(dom, "sample-draft");
  noError(dom);
  assert.match(
    doc(dom).getElementById("draft-origin").textContent,
    /không phải AI/,
  );
}
async function approve(dom, missing = false) {
  input(dom, "reviewer", "SIMULATED DOM ACCEPTANCE USER");
  input(
    dom,
    "limitations",
    missing
      ? "Mẫu tổng hợp. Quy tắc làm tròn chưa rõ; không kết luận ca phụ thuộc nó."
      : "Mẫu tổng hợp, không phải review nghiệp vụ thật.",
  );
  doc(dom).getElementById("confirm-known").click();
  if (missing) {
    const unknown = doc(dom).querySelector('[aria-label="Xác nhận Làm tròn"]');
    unknown.checked = true;
    unknown.dispatchEvent(new dom.window.Event("input", { bubbles: true }));
    input(dom, "acknowledge", true);
  }
  await click(dom, "approve");
  noError(dom);
  assert.match(
    doc(dom).getElementById("approval-state").textContent,
    /đã duyệt/,
  );
}
async function run(dom, statusText) {
  await click(dom, "run");
  noError(dom);
  await waitFor(
    () =>
      !doc(dom).getElementById("result-content").hidden &&
      !doc(dom).getElementById("export").disabled &&
      doc(dom).getElementById("run-status").textContent === statusText,
    "run result " + statusText,
  );
}
async function exportFile(dom, name) {
  await waitFor(
    () =>
      !doc(dom).getElementById("result-content").hidden &&
      !doc(dom).getElementById("export").disabled,
    "saved report ready for export",
  );
  const before = downloads.length;
  await click(dom, "export");
  noError(dom);
  await waitFor(() => downloads.length > before, "JSON export");
  const bundle = JSON.parse(await downloads.at(-1).text());
  assert.equal(bundle.bundle_version, "promotion-bundle-0.1");
  assert.notEqual(bundle.reference.id, bundle.candidate.id);
  assert(!JSON.stringify(bundle).includes("project_token"));
  const filename = path.join(out, name + ".json");
  fs.writeFileSync(filename, JSON.stringify(bundle, null, 2) + "\n");
  artifacts.push({
    name,
    path: filename,
    status: bundle.run.report.status,
    stale: bundle.run.stale,
  });
  return bundle;
}
async function reload(dom) {
  const saved = {};
  for (let i = 0; i < dom.window.localStorage.length; i++) {
    const key = dom.window.localStorage.key(i);
    saved[key] = dom.window.localStorage.getItem(key);
  }
  dom.window.close();
  const next = await page(saved);
  await waitFor(
    () => !doc(next).getElementById("result-content").hidden,
    "restored saved run",
  );
  return next;
}
(async () => {
  let dom = await page();
  await choose(dom, "fixed");
  input(dom, "field-search", "min_comparison");
  assert.equal(
    [...doc(dom).querySelectorAll(".field")].filter((n) => !n.hidden).length,
    1,
  );
  doc(dom).getElementById("confirm-known").click();
  assert.equal(
    doc(dom).querySelectorAll('.field input[type="checkbox"]:checked').length,
    1,
  );
  input(dom, "field-search", "");
  scenarios.filtered_bulk_confirmation_does_not_confirm_hidden_fields = true;
  const fieldsBefore = doc(dom).querySelectorAll(".field").length;
  await click(dom, "extract");
  assert.match(
    doc(dom).getElementById("error").textContent,
    /AI chưa được cấu hình/,
  );
  assert.equal(doc(dom).querySelectorAll(".field").length, fieldsBefore);
  scenarios.api_error_preserves_draft = true;
  await approve(dom);
  assert.equal(doc(dom).querySelectorAll("[data-diff]").length, 1);
  assert.equal(
    doc(dom).querySelector("[data-diff]").dataset.diff,
    "min_comparison",
  );
  scenarios.candidate_diff_from_current_approved_reference = true;
  await run(dom, "Đã tìm thấy khác biệt");
  const first = await exportFile(dom, "fixed-before");
  assert(first.run.report.coverage.under_vnd > 0);
  scenarios.fixed_witness = true;
  await click(dom, "pin-case");
  noError(dom);
  assert.equal(doc(dom).querySelectorAll("[data-required-case]").length, 1);
  await waitFor(
    () => !doc(dom).getElementById("stale").hidden,
    "pinned suite makes previous report stale",
  );
  assert(!doc(dom).getElementById("stale").hidden);
  scenarios.pin_witness_persists_suite_and_marks_old_report = true;
  input(dom, "candidate-min_comparison", "gte");
  dom = await reload(dom);
  await waitFor(
    () =>
      doc(dom).getElementById("run-status").textContent ===
      "Đã tìm thấy khác biệt",
    "fixed report reload",
  );
  assert.match(
    doc(dom).getElementById("approval-state").textContent,
    /đã duyệt/,
  );
  assert.equal(
    doc(dom).getElementById("candidate-min_comparison").value,
    "gte",
  );
  assert(!doc(dom).getElementById("stale").hidden);
  assert.equal(doc(dom).querySelectorAll("[data-required-case]").length, 1);
  scenarios.pinned_cases_survive_reload = true;
  scenarios.reload_preserves_unsaved_candidate_and_marks_result = true;
  scenarios.reload_restores_project_reference_candidate_report = true;
  await click(dom, "copy-reference");
  await run(dom, "Chưa thấy khác biệt trong phạm vi");
  const repaired = await exportFile(dom, "fixed-corrected");
  assert.equal(repaired.run.required_cases.length, 1);
  assert.equal(repaired.run.report.plan.additional_required.length, 1);
  scenarios.pinned_cases_exported_and_reused_by_backend = true;
  assert.equal(first.reference.content_hash, repaired.reference.content_hash);
  assert.notEqual(first.candidate.id, repaired.candidate.id);
  scenarios.fixed_repair = true;
  const history = doc(dom).getElementById("run-history");
  history.value = first.run.id;
  history.dispatchEvent(new dom.window.Event("change"));
  await waitFor(
    () =>
      doc(dom).getElementById("run-status").textContent ===
      "Đã tìm thấy khác biệt",
    "old run selection",
  );
  assert(!doc(dom).getElementById("stale").hidden);
  scenarios.candidate_change_marks_old_result = true;
  input(
    dom,
    "source-input",
    doc(dom).getElementById("source-input").value +
      "\nNguồn đã sửa trong test DOM.",
  );
  await click(dom, "save-source");
  noError(dom);
  await waitFor(
    () => !doc(dom).getElementById("stale").hidden,
    "source stale notice",
  );
  assert(doc(dom).getElementById("run").disabled);
  const oldSourceExport = await exportFile(dom, "fixed-stale-source");
  assert.equal(oldSourceExport.source.text, first.source.text);
  assert(oldSourceExport.run.stale);
  scenarios.source_edit_invalidates_approval_and_keeps_export = true;
  doc(dom).getElementById("new-project").click();
  await choose(dom, "percentage");
  await approve(dom);
  await run(dom, "Đã tìm thấy khác biệt");
  const percent = await exportFile(dom, "percentage-before");
  assert(percent.run.report.coverage.over_vnd > 0);
  const capRestore = doc(dom).querySelector('[data-restore-field="cap_vnd"]');
  assert(capRestore);
  capRestore.click();
  await waitFor(
    () => !doc(dom).getElementById("save-source").disabled,
    "single field restore",
  );
  assert.equal(doc(dom).getElementById("candidate-cap_vnd").value, "30000");
  assert.equal(doc(dom).querySelectorAll("[data-diff]").length, 0);
  scenarios.single_field_restore_is_user_initiated = true;
  await run(dom, "Chưa thấy khác biệt trong phạm vi");
  await exportFile(dom, "percentage-corrected");
  scenarios.percentage_witness_and_form_repair = true;
  doc(dom).getElementById("new-project").click();
  await choose(dom, "missing");
  input(dom, "reviewer", "SIMULATED DOM ACCEPTANCE USER");
  doc(dom).getElementById("confirm-known").click();
  await click(dom, "approve");
  assert(!doc(dom).getElementById("error").hidden);
  assert(doc(dom).getElementById("run").disabled);
  scenarios.unknown_blocks_unscoped_approval = true;
  await approve(dom, true);
  const filter = doc(dom).getElementById("field-filter");
  filter.value = "unknown";
  filter.dispatchEvent(new dom.window.Event("change"));
  assert.equal(
    [...doc(dom).querySelectorAll(".field")].filter((n) => !n.hidden).length,
    1,
  );
  assert.equal(
    doc(dom).querySelector(".field:not([hidden])").dataset.path,
    "rounding",
  );
  scenarios.unknown_review_filter = true;
  await run(dom, "Chưa đủ cơ sở kết luận");
  const unknown = await exportFile(dom, "missing-rounding");
  assert.equal(unknown.reference.spec.rounding, null);
  assert(unknown.run.report.coverage.excluded_required > 0);
  assert.match(
    doc(dom).getElementById("case-detail").textContent,
    /Chưa xác định/,
  );
  scenarios.missing_data_inconclusive = true;
  dom = await reload(dom);
  await waitFor(
    () =>
      doc(dom).getElementById("run-status").textContent ===
      "Chưa đủ cơ sở kết luận",
    "unknown report reload",
  );
  scenarios.unknown_reload = true;
  dom.window.close();
  assert.equal(clientErrors.length, 0, clientErrors.join("\n"));
  const result = {
    passed: true,
    kind: "jsdom_dom_with_real_local_http_not_visual_browser_qa",
    scenarios,
    http_requests: http.length,
    http_statuses: [...new Set(http.map((r) => r.status))],
    artifacts,
    client_errors: clientErrors,
    actual_model_calls: 0,
  };
  fs.writeFileSync(
    path.join(out, "dom-checks.json"),
    JSON.stringify(result, null, 2) + "\n",
  );
  process.stdout.write(JSON.stringify(result, null, 2) + "\n");
})().catch((error) => {
  process.stderr.write(error.stack + "\n");
  process.exitCode = 1;
});
