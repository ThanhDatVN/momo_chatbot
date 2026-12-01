"use strict";
// This client renders/edits contracts. Eligibility, extraction, arithmetic and replay stay in Python.
const $ = (id) => document.getElementById(id);
const labels = {
  currency: "Đơn vị tiền",
  reward_kind: "Loại ưu đãi",
  fixed_amount_vnd: "Mức giảm cố định (đ)",
  rate_bps: "Tỷ lệ (bps)",
  cap_vnd: "Trần giảm (đ)",
  rounding: "Làm tròn",
  calculation_basis: "Cơ sở tính",
  reward_application: "Cách áp dụng",
  reward_never_exceeds_order: "Giảm không vượt giá trị đơn",
  min_amount_vnd: "Giá trị giao dịch tối thiểu (đ)",
  min_comparison: "So sánh ngưỡng",
  channel: "Kênh áp dụng",
  funding_sources: "Nguồn tiền cho phép",
  required_flags: "Điều kiện đối tượng",
  max_uses: "Số lượt tối đa",
  start_at: "Bắt đầu (bao gồm)",
  end_at_exclusive: "Kết thúc (không bao gồm)",
};
const choices = {
  currency: { VND: "VND" },
  reward_kind: {
    fixed: "Giảm cố định",
    percentage_capped: "Phần trăm có trần",
  },
  rounding: { HALF_UP: "HALF_UP", FLOOR: "FLOOR" },
  calculation_basis: { transaction_amount: "Giá trị giao dịch" },
  reward_application: { discount: "Giảm trực tiếp" },
  reward_never_exceeds_order: { true: "Có giới hạn theo đơn", false: "Không" },
  min_comparison: { gte: "Từ ngưỡng trở lên (≥)", gt: "Lớn hơn ngưỡng (>)" },
  channel: { app: "App", web: "Web", qr: "QR" },
};
const numbers = new Set([
  "fixed_amount_vnd",
  "rate_bps",
  "cap_vnd",
  "min_amount_vnd",
  "max_uses",
]);
const statusNames = {
  stated: "Được nêu rõ",
  not_stated: "Chưa được nêu",
  ambiguous: "Mơ hồ",
  external_dependency: "Phụ thuộc bên ngoài",
  not_applicable: "Không áp dụng",
};
const runNames = {
  mismatch_found: "Đã tìm thấy khác biệt",
  no_mismatch_found_in_scope: "Chưa thấy khác biệt trong phạm vi",
  inconclusive: "Chưa đủ cơ sở kết luận",
  blocked: "Chưa thể chạy kiểm chứng",
};
const decisionNames = {
  eligible: "Đủ điều kiện",
  ineligible: "Không đủ điều kiện",
  indeterminate: "Chưa xác định",
  unsupported: "Không hỗ trợ",
};
let project = null,
  credentials = null,
  sampleId = null,
  samples = [],
  busy = false,
  selectedRun = null,
  runData = null,
  runRequest = 0;
const fieldNodes = new Map(),
  candidateNodes = new Map();
let sessions = readLocal("promotion.sessions", []);
function readLocal(key, fallback) {
  try {
    return JSON.parse(localStorage.getItem(key)) ?? fallback;
  } catch {
    return fallback;
  }
}
function writeLocal(key, value) {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch {
    notify("Trình duyệt không lưu được phiên. Hãy giữ trang đang mở.", true);
  }
}
function el(tag, attrs = {}, text) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (key === "class") node.className = value;
    else if (key === "type") node.type = value;
    else node.setAttribute(key, value);
  }
  if (text !== undefined) node.textContent = text;
  return node;
}
function notify(message, warn = false) {
  $("notice").textContent = message;
  $("notice").className = "notice" + (warn ? " warn" : "");
  $("notice").hidden = false;
}
function errorMessage(error) {
  const codes = {
    provider_not_configured:
      "AI chưa được cấu hình. Bạn có thể chọn điều kiện mẫu hoặc soạn thủ công; nội dung đã lưu được giữ nguyên.",
    provider_unavailable:
      "Provider AI chưa phản hồi. Draft đã lưu được giữ nguyên; bạn có thể thử lại.",
    provider_timeout:
      "Provider AI hết thời gian chờ. Draft đã lưu được giữ nguyên.",
    stale_project_version:
      "Dự án đã thay đổi ở phiên khác. Tải lại để lấy version mới; các chỉnh sửa cục bộ vẫn được giữ.",
    unresolved_or_unreviewed_fields:
      "Còn trường chưa xác nhận hoặc chưa rõ. Hãy kiểm tra các trường được liệt kê.",
    unresolved_notes_require_acknowledgement:
      "Ghi giới hạn và xác nhận đã đọc các mục cần làm rõ.",
    unsupported_policy:
      "Chính sách có cơ chế ngoài phạm vi. Không thể duyệt cấu hình thực thi.",
    sample_source_changed_use_ai_or_manual:
      "Nguồn mẫu đã thay đổi. Hãy dùng AI hoặc soạn thủ công cho nguồn mới.",
    candidate_has_uncommitted_changes:
      "Candidate có chỉnh sửa chưa tạo version. Lưu và chạy lại.",
    global_api_budget_exhausted:
      "Đã chạm ngân sách API tổng. Draft và report đã lưu vẫn dùng được.",
    duplicate_required_case:
      "Giao dịch này đã có trong bộ ca kiểm tra. Bạn có thể ghim một giao dịch khác.",
    required_case_limit: "Mỗi dự án lưu tối đa 32 ca kiểm tra riêng.",
  };
  const detail = error.detail || error;
  const code = detail.code || error.message || "Lỗi không xác định";
  return (
    (codes[code] || code) +
    (detail.paths?.length ? "\n" + detail.paths.join(", ") : "")
  );
}
async function api(path, body, method = body === undefined ? "GET" : "POST") {
  const headers = { Accept: "application/json" };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (credentials && path.startsWith("/api/projects/"))
    headers.Authorization = "Bearer " + credentials.token;
  let response;
  try {
    response = await fetch(path, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      cache: "no-store",
    });
  } catch {
    throw Error(
      "Không kết nối được server. Nội dung chỉnh sửa trên trang được giữ để thử lại.",
    );
  }
  const data = await response
    .json()
    .catch(() => ({ detail: { code: "invalid_server_response" } }));
  if (!response.ok) {
    if (Array.isArray(data.detail))
      throw Error(
        data.detail.map((e) => e.loc.join(".") + ": " + e.msg).join("\n"),
      );
    throw data;
  }
  return data;
}
function base() {
  if (!project) throw Error("Hãy tạo dự án trước.");
  return "/api/projects/" + project.id;
}
async function mutate(path, body = {}, method = "POST") {
  return api(
    base() + path,
    { expected_version: project.version, ...body },
    method,
  );
}
async function action(fn) {
  if (busy) return;
  busy = true;
  $("error").hidden = true;
  buttons();
  try {
    await fn();
  } catch (error) {
    $("error").textContent = errorMessage(error);
    $("error").hidden = false;
    $("error").scrollIntoView({ block: "nearest" });
  } finally {
    busy = false;
    buttons();
  }
}
function actor() {
  return $("reviewer").value.trim() || "Người dùng workspace";
}
function remember(created) {
  const token = created.project_token;
  delete created.project_token;
  credentials = { id: created.id, token };
  sessions = [
    credentials,
    ...sessions.filter((s) => s.id !== credentials.id),
  ].slice(0, 20);
  writeLocal("promotion.sessions", sessions);
  writeLocal("promotion.active", credentials.id);
  project = created;
}
function localEdits() {
  return project ? readLocal("promotion.edit." + project.id, {}) : {};
}
function stash(part) {
  if (project)
    writeLocal("promotion.edit." + project.id, {
      ...localEdits(),
      sourceId: project.sources.at(-1).id,
      ...part,
    });
}
function clearEdits(...keys) {
  if (!project) return;
  const state = localEdits();
  keys.forEach((k) => delete state[k]);
  writeLocal("promotion.edit." + project.id, state);
}
function sourceIsSaved() {
  if ($("source-input").value !== project.sources.at(-1).text)
    throw Error("Hãy lưu thay đổi nguồn trước khi tạo bản điều kiện.");
}
function buttons() {
  document
    .querySelectorAll("input, textarea, select, button.sample")
    .forEach((control) => {
      control.disabled = busy;
    });
  document.querySelector("main").setAttribute("aria-busy", String(busy));
  document
    .querySelectorAll("[data-action]")
    .forEach((button) => (button.disabled = busy));
  for (const id of ["extract", "manual-draft", "save-candidate"])
    $(id).disabled = busy || !project;
  $("sample-draft").hidden = !project?.sample_id;
  $("sample-draft").disabled = busy || !project;
  $("save-fields").disabled = busy || !project?.draft;
  $("approve").disabled = busy || !project?.draft;
  $("run").disabled = busy || !project?.active_reference_id;
  $("copy-reference").disabled = busy || !project?.active_reference_id;
  $("export").disabled = busy || !runData;
  $("new-project").disabled = busy;
  $("confirm-known").disabled = busy;
  $("add-required-case").disabled =
    busy || !project || (project.required_cases || []).length >= 32;
  $("pin-case").disabled =
    busy ||
    !runData?.report?.plan ||
    !$("case-select").value ||
    (project?.required_cases || []).length >= 32;
  $("next-step").disabled = busy;
}
function valueControl(path, value, prefix) {
  let control;
  if (choices[path]) {
    control = el("select");
    control.append(el("option", { value: "" }, "Chưa rõ / không áp dụng"));
    for (const [v, label] of Object.entries(choices[path]))
      control.append(el("option", { value: v }, label));
    control.value = value === null ? "" : String(value);
  } else if (path === "required_flags") {
    control = el("textarea", {
      rows: "2",
      placeholder: "[] hoặc danh sách predicate có key, description, scope",
    });
    control.value = value === null ? "" : JSON.stringify(value);
  } else {
    control = el("input", { type: numbers.has(path) ? "number" : "text" });
    if (numbers.has(path)) control.min = "0";
    control.value =
      value === null
        ? ""
        : Array.isArray(value)
          ? value.join(", ")
          : String(value);
    if (path === "funding_sources") control.placeholder = "wallet, bank_card";
    if (path.endsWith("_at") || path === "end_at_exclusive")
      control.placeholder = "2026-11-01T00:00:00+07:00";
  }
  control.id = prefix + "-" + path;
  control.setAttribute(
    "aria-label",
    (prefix === "candidate" ? "Candidate · " : "Điều kiện · ") +
      (labels[path] || path),
  );
  return control;
}
function controlValue(path, control) {
  if (control.value === "") return null;
  if (numbers.has(path)) {
    const v = Number(control.value);
    if (!Number.isSafeInteger(v))
      throw Error((labels[path] || path) + " phải là số nguyên.");
    return v;
  }
  if (path === "reward_never_exceeds_order") return control.value === "true";
  if (path === "funding_sources")
    return control.value
      .split(",")
      .map((v) => v.trim())
      .filter(Boolean);
  if (path === "required_flags") return JSON.parse(control.value);
  return control.value;
}
function renderSessions() {
  const select = $("projects");
  select.replaceChildren(el("option", { value: "" }, "Dự án mới"));
  for (const item of sessions)
    select.append(
      el(
        "option",
        { value: item.id },
        item.id.replace("project_", "").slice(0, 12),
      ),
    );
  select.value = credentials?.id || "";
}
function render() {
  renderSessions();
  $("project-label").textContent = project
    ? "Dự án " +
      project.id.replace("project_", "").slice(0, 10) +
      " · v" +
      project.version
    : "Chưa tạo dự án";
  $("save-state").textContent = project
    ? "Đã lưu trên server · " + project.state
    : "Chọn mẫu hoặc nhập thể lệ để bắt đầu";
  $("save-source").textContent = project ? "Lưu nguồn mới" : "Tạo dự án";
  const edits = localEdits(),
    same = project && edits.sourceId === project.sources.at(-1).id;
  $("source-input").value =
    same && edits.sourceText !== undefined
      ? edits.sourceText
      : project
        ? project.sources.at(-1).text
        : $("source-input").value;
  sourceCount();
  renderFields(same ? edits.review : null);
  if (project) {
    $("candidate-json").value =
      edits.candidateText ?? project.candidate_input ?? "";
    renderCandidate();
    $("reviewer").value = edits.reviewer ?? $("reviewer").value;
    $("limitations").value = edits.limitations ?? $("limitations").value;
  }
  $("candidate-version").textContent = project?.active_candidate_id
    ? "Candidate v" +
      project.candidates.find((c) => c.id === project.active_candidate_id)
        .version
    : "Candidate riêng biệt";
  $("candidate-state").textContent = project?.candidate_dirty
    ? "Có chỉnh sửa chưa tạo version"
    : "";
  renderHistory();
  renderCandidateDiff();
  renderRequiredCases();
  updateGuide();
  buttons();
}
function sourceCount() {
  $("source-count").textContent =
    Array.from($("source-input").value).length.toLocaleString("vi-VN") +
    " / 20.000 ký tự";
}
function showSource(evidence) {
  const text = Array.from(project.sources.at(-1).text),
    pre = $("source-view");
  pre.replaceChildren();
  if (evidence) {
    pre.append(
      document.createTextNode(text.slice(0, evidence.start).join("")),
      el("mark", {}, text.slice(evidence.start, evidence.end).join("")),
      document.createTextNode(text.slice(evidence.end).join("")),
    );
    $("source-locator").textContent =
      "Offset [" +
      evidence.start +
      ", " +
      evidence.end +
      ") · Unicode code point";
    pre.querySelector("mark")?.scrollIntoView({ block: "nearest" });
  } else {
    pre.textContent = text.join("");
    $("source-locator").textContent =
      "Văn bản gốc · " + project.source_hash.slice(0, 12);
  }
}
function renderFields(pending) {
  fieldNodes.clear();
  $("fields").replaceChildren();
  const draft = project?.draft;
  $("review-empty").hidden = !!draft;
  $("review-content").hidden = !draft;
  if (!draft) {
    $("draft-origin").textContent = "Chưa có bản điều kiện";
    return;
  }
  const origin =
    {
      model: "AI đề xuất",
      test_double: "Test double · không phải AI",
      curated_sample: "Điều kiện mẫu · không phải AI",
      manual: "Người dùng soạn",
    }[project.draft_origin] || "Bản điều kiện";
  $("draft-origin").textContent = origin;
  showSource();
  $("unsupported").hidden = !draft.unsupported.length;
  $("unsupported").textContent =
    "Ngoài phạm vi: " + draft.unsupported.join("; ");
  let cutoff = -1;
  project.audit.forEach((event, i) => {
    if (["extract", "initialize_draft", "replace_source"].includes(event.kind))
      cutoff = i;
  });
  const edited = new Set(
    project.audit
      .slice(cutoff + 1)
      .filter((e) => e.kind === "edit_draft")
      .flatMap((e) => e.changed_paths ?? e.paths ?? []),
  );
  for (const field of draft.fields) {
    const saved = pending?.[field.path];
    const row = el("div", {
      class:
        "field" +
        (["not_stated", "ambiguous", "external_dependency"].includes(
          field.semantic_status,
        )
          ? " unknown"
          : ""),
    });
    row.dataset.path = field.path;
    const head = el("div", { class: "field-top" });
    head.append(
      el("strong", {}, labels[field.path] || field.path),
      el(
        "span",
        {
          class:
            "badge" +
            (field.reviewer_decision === "confirmed" ? " confirmed" : ""),
        },
        edited.has(field.path)
          ? "Người dùng sửa"
          : field.reviewer_decision === "confirmed"
            ? "Người dùng xác nhận"
            : origin,
      ),
    );
    const controls = el("div", { class: "field-controls" }),
      value = valueControl(field.path, field.value, "field"),
      semantic = el("select", {
        "aria-label": "Trạng thái · " + (labels[field.path] || field.path),
      });
    for (const [key, label] of Object.entries(statusNames))
      semantic.append(el("option", { value: key }, label));
    semantic.value = saved?.semantic_status ?? field.semantic_status;
    if (saved?.valueRaw !== undefined) value.value = saved.valueRaw;
    controls.append(value, semantic);
    const detail = el("details"),
      quote = el("textarea", {
        rows: "2",
        "aria-label": "Quote · " + (labels[field.path] || field.path),
      }),
      assumption = el("input", {
        type: "text",
        "aria-label": "Giả định · " + (labels[field.path] || field.path),
        placeholder: "Giả định do bạn xác nhận, nếu có",
      });
    quote.value = saved?.quote ?? field.evidence[0]?.quote ?? "";
    assumption.value = saved?.assumption ?? field.assumption ?? "";
    detail.append(
      el("summary", {}, "Trích dẫn và giả định"),
      el("label", {}, "Quote chính xác trong nguồn"),
      quote,
      el("label", {}, "Giả định / làm rõ của người dùng"),
      assumption,
    );
    const check = el("input", {
      type: "checkbox",
      "aria-label": "Xác nhận " + (labels[field.path] || field.path),
    });
    check.checked = saved?.confirmed ?? field.reviewer_decision === "confirmed";
    const checkLabel = el("label", { class: "check" });
    checkLabel.append(
      check,
      document.createTextNode("Tôi đã đối chiếu trường này"),
    );
    const cite = el(
      "button",
      { class: "quiet", type: "button" },
      "Xem nguồn ↗",
    );
    cite.onclick = () =>
      action(async () => {
        if (quote.value === (field.evidence[0]?.quote ?? ""))
          showSource(field.evidence[0]);
        else {
          if (!quote.value.trim())
            throw Error("Nhập trích đoạn để tìm trong nguồn.");
          const located = await api(base() + "/evidence/locate", {
            quote: quote.value,
          });
          if (located.matches.length !== 1)
            throw Error(
              "Trích đoạn xuất hiện nhiều lần. Chọn đoạn dài hơn để xác định vị trí.",
            );
          showSource(located.matches[0]);
        }
      });
    const line = el("div", { class: "field-actions" });
    line.append(checkLabel, cite);
    row.append(head, controls, detail, line);
    $("fields").append(row);
    fieldNodes.set(field.path, {
      field,
      value,
      semantic,
      quote,
      assumption,
      check,
      row,
    });
    for (const input of [value, semantic, quote, assumption, check])
      input.addEventListener("input", stashReview);
  }
  $("field-count").textContent =
    draft.fields.length + " trường · mọi giá trị đều do backend kiểm tra";
  $("unresolved").replaceChildren(
    ...(draft.unresolved.length
      ? draft.unresolved.map((t) => el("li", {}, t))
      : [el("li", {}, "Không có mục unresolved trong bản đề xuất.")]),
  );
  $("acknowledge").checked = false;
  $("approval-state").textContent = project.active_reference_id
    ? "Reference v" +
      project.references.find((r) => r.id === project.active_reference_id)
        .version +
      " đã duyệt · snapshot bất biến"
    : "Chưa có reference được duyệt cho draft hiện tại";
  filterFields();
}
function stashReview() {
  const review = {};
  for (const [path, node] of fieldNodes)
    review[path] = {
      valueRaw: node.value.value,
      semantic_status: node.semantic.value,
      quote: node.quote.value,
      assumption: node.assumption.value,
      confirmed: node.check.checked,
    };
  stash({ review });
  if (runData) $("stale").hidden = false;
  $("save-state").textContent = "Điều kiện có chỉnh sửa chưa lưu";
  filterFields();
  updateGuide();
}
async function collectFields() {
  const fields = [];
  for (const [path, node] of fieldNodes) {
    const field = {
      ...node.field,
      value: controlValue(path, node.value),
      semantic_status: node.semantic.value,
      assumption: node.assumption.value.trim() || null,
      reviewer_decision: node.check.checked ? "confirmed" : "pending",
    };
    if (node.quote.value !== (node.field.evidence[0]?.quote ?? "")) {
      if (!node.quote.value.trim()) field.evidence = [];
      else {
        const located = await api(base() + "/evidence/locate", {
          quote: node.quote.value,
        });
        if (located.matches.length > 1)
          throw Error(
            "Trích đoạn của " +
              labels[path] +
              " xuất hiện nhiều lần. Chọn một đoạn dài hơn để xác định rõ vị trí.",
          );
        field.evidence = [located.matches[0]];
      }
    }
    fields.push(field);
  }
  return fields;
}
async function saveFields() {
  const fields = await collectFields();
  project = await mutate("/draft", { fields, actor: actor() }, "PUT");
  clearEdits("review");
  render();
}
function renderCandidate() {
  candidateNodes.clear();
  $("candidate-form").replaceChildren();
  renderCandidateDiff();
  let spec;
  try {
    spec = JSON.parse($("candidate-json").value);
    if (!spec || typeof spec !== "object" || Array.isArray(spec)) return;
  } catch {
    return;
  }
  for (const [path, label] of Object.entries(labels)) {
    const box = el("div"),
      value = valueControl(path, spec[path] ?? null, "candidate");
    box.append(el("label", { for: value.id }, label), value);
    value.addEventListener("input", () => {
      try {
        const current = JSON.parse($("candidate-json").value);
        current[path] = controlValue(path, value);
        $("candidate-json").value = JSON.stringify(current, null, 2);
        stash({ candidateText: $("candidate-json").value });
        $("candidate-state").textContent = "Candidate có chỉnh sửa chưa chạy";
        if (runData) $("stale").hidden = false;
        renderCandidateDiff();
        updateGuide();
      } catch (error) {
        $("candidate-state").textContent =
          "Kiểm tra định dạng giá trị: " + label;
      }
    });
    candidateNodes.set(path, value);
    $("candidate-form").append(box);
  }
}
function renderHistory() {
  const history = $("run-history");
  history.replaceChildren(
    el(
      "option",
      { value: "" },
      project?.runs.length ? "Chọn report" : "Chưa có lượt chạy",
    ),
  );
  for (const run of project?.runs || [])
    history.append(
      el(
        "option",
        { value: run.id },
        run.id.slice(-8) +
          " · " +
          (runNames[run.status] || run.status) +
          (run.stale ? " · phiên bản cũ" : ""),
      ),
    );
  if (project?.runs.length) {
    if (!project.runs.some((r) => r.id === selectedRun))
      selectedRun = project.runs.at(-1).id;
    history.value = selectedRun;
    loadRun(selectedRun);
  } else {
    selectedRun = null;
    runData = null;
    $("result-content").hidden = true;
    $("result-empty").hidden = false;
    $("stale").hidden = true;
  }
}
async function loadRun(id) {
  const request = ++runRequest;
  runData = null;
  $("result-content").hidden = true;
  $("result-empty").hidden = false;
  $("result-empty").textContent = "Đang tải report đã lưu…";
  buttons();
  try {
    const data = await api(base() + "/runs/" + id);
    if (request !== runRequest) return;
    runData = data;
    renderResult();
    updateGuide();
    buttons();
  } catch (error) {
    $("error").textContent = errorMessage(error);
    $("error").hidden = false;
  }
}
function money(value) {
  return value === null || value === undefined
    ? "Chưa xác định"
    : new Intl.NumberFormat("vi-VN").format(value) + " đ";
}
function pendingLocal() {
  if (!project) return false;
  const e = localEdits();
  return Boolean(
    e.review ||
      (e.sourceText !== undefined &&
        e.sourceText !== project.sources.at(-1).text) ||
      (e.candidateText !== undefined &&
        e.candidateText !== project.candidate_input),
  );
}
function renderResult() {
  const report = runData.report;
  $("result-content").hidden = false;
  $("result-empty").hidden = true;
  $("stale").hidden = !(
    runData.stale ||
    pendingLocal() ||
    project.runs.find((r) => r.id === runData.id)?.stale
  );
  $("run-status").className = "status " + report.status;
  $("run-status").textContent = runNames[report.status];
  $("run-description").textContent =
    report.status === "no_mismatch_found_in_scope"
      ? "Chỉ áp dụng các ca trong plan đã công bố; không phải kết luận an toàn toàn miền."
      : report.status === "inconclusive"
        ? "Còn ca bắt buộc không so được hoặc lượt chạy chưa hoàn tất. Không coi là đạt."
        : report.status === "mismatch_found"
          ? report.witness_ids.length +
            " phản ví dụ tái hiện được; xem trace để đối chiếu."
          : "Kiểm tra điều kiện chạy và version reference.";
  const c = report.coverage;
  $("metrics").replaceChildren();
  for (const [label, value, kind] of [
    ["Cấp thừa trên kịch bản", money(c.over_vnd), "money"],
    ["Cấp thiếu trên kịch bản", money(c.under_vnd), "money"],
    [
      "Ca bắt buộc so được",
      c.comparable_required + " / " + c.planned_required,
      "",
    ],
    ["Ca bắt buộc không so được", String(c.excluded_required), ""],
  ]) {
    const metric = el("div", { class: "metric " + kind });
    metric.append(el("span", {}, label), el("b", {}, value));
    $("metrics").append(metric);
  }
  $("run-scope").textContent = JSON.stringify(
    {
      reference_version: report.scope?.reference_version,
      candidate_version: report.scope?.candidate_version,
      source_hash: report.scope?.source_hash,
      reference_hash: report.reference_hash,
      candidate_hash: report.candidate_hash,
      engine_version: report.engine_version,
      probe_version: report.probe_version,
      seed: report.options.seed,
      stop_reason: report.stop_reason,
      elapsed_ms: report.elapsed_ms,
      coverage: c,
      limitations: report.limitations,
    },
    null,
    2,
  );
  $("case-filter").value = report.witness_ids.length
    ? "witness"
    : c.excluded_required
      ? "excluded"
      : "all";
  renderCases();
}
function renderCases() {
  if (!runData) return;
  const r = runData.report,
    filter = $("case-filter").value,
    cases = r.cases.filter((c) =>
      filter === "witness"
        ? r.witness_ids.includes(c.probe_id)
        : filter === "excluded"
          ? !c.comparable
          : true,
    );
  $("case-select").replaceChildren(
    ...(cases.length
      ? cases.map((c) =>
          el(
            "option",
            { value: c.probe_id },
            c.probe_id.slice(0, 12) +
              (c.delta_vnd === null
                ? " · không so được"
                : " · delta " + money(c.delta_vnd)),
          ),
        )
      : [el("option", { value: "" }, "Không có ca trong nhóm này")]),
  );
  renderCase();
  buttons();
}
function renderCase() {
  const container = $("case-detail");
  container.replaceChildren();
  const r = runData?.report,
    c = r?.cases.find((c) => c.probe_id === $("case-select").value);
  if (!c) return;
  const probe = r.plan.probes.find((p) => p.id === c.probe_id);
  container.append(
    el(
      "div",
      { class: "badge" },
      probe.group === "diagnostic"
        ? "Diagnostic · đã phân nhóm trước khi chạy"
        : "Ca bắt buộc",
    ),
    el("pre", { class: "code" }, JSON.stringify(probe.transaction, null, 2)),
  );
  if (c.exclusion_reasons.length)
    container.append(
      el(
        "p",
        { class: "notice warn" },
        "Không cộng vào tổng tiền: " + c.exclusion_reasons.join(", "),
      ),
    );
  const pair = el("div", { class: "pair" });
  for (const [key, label] of [
    ["reference", "Reference đã duyệt"],
    ["candidate", "Candidate cần kiểm tra"],
  ]) {
    const result = c[key],
      panel = el("div");
    panel.append(
      el("h4", {}, label),
      el("strong", {}, result ? money(result.reward_vnd) : "Lỗi engine"),
      el(
        "p",
        { class: "subtle" },
        result ? decisionNames[result.decision] : "Không có kết quả",
      ),
    );
    pair.append(panel);
  }
  container.append(pair);
  const table = el("table"),
    head = el("tr");
  for (const text of [
    "Điều kiện",
    "Reference · expected / observed / result",
    "Candidate · expected / observed / result",
  ])
    head.append(el("th", {}, text));
  table.append(head);
  const paths = [
    ...new Set(
      [
        ...(c.reference?.condition_trace || []),
        ...(c.candidate?.condition_trace || []),
      ].map((t) => t.field_path),
    ),
  ];
  for (const path of paths) {
    const row = el("tr");
    row.append(el("td", {}, labels[path] || path));
    for (const key of ["reference", "candidate"]) {
      const cell = el("td"),
        trace = c[key]?.condition_trace.find((t) => t.field_path === path);
      cell.append(el("pre", {}, trace ? JSON.stringify(trace, null, 2) : "—"));
      row.append(cell);
    }
    table.append(row);
  }
  const wrap = el("div", { class: "trace-wrap" });
  wrap.append(table);
  container.append(wrap);
}
function filterFields() {
  const normalized = (value) =>
    String(value)
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .replace(/đ/g, "d")
      .toLowerCase();
  const query = normalized($("field-search").value.trim()),
    filter = $("field-filter").value;
  let shown = 0,
    confirmed = 0,
    unknown = 0;
  for (const [path, node] of fieldNodes) {
    const unclear = ["not_stated", "ambiguous", "external_dependency"].includes(
      node.semantic.value,
    );
    confirmed += Number(node.check.checked);
    unknown += Number(unclear);
    const matches =
      normalized((labels[path] || path) + " " + path).includes(query) &&
      (filter === "all" ||
        (filter === "pending" && !node.check.checked) ||
        (filter === "unknown" && unclear) ||
        (filter === "confirmed" && node.check.checked));
    node.row.hidden = !matches;
    node.row.classList.toggle("unknown", unclear);
    shown += Number(matches);
  }
  $("fields-no-match").hidden = !fieldNodes.size || shown > 0;
  $("review-summary").textContent =
    `${confirmed}/${fieldNodes.size} trường đã chọn xác nhận · ${unknown} trường cần làm rõ · Đang xem ${shown}`;
}

function updateGuide() {
  document.body.classList.toggle("has-project", !!project);
  let step = 0,
    title = "Bắt đầu với một thể lệ",
    description =
      "Chọn mẫu hoặc dán nội dung chương trình. Các thông tin chưa nêu sẽ được giữ chưa rõ.";
  if (project && !project.draft) {
    title = "Nguồn đã lưu, hãy tạo bản điều kiện";
    description =
      "Chọn Trích bằng AI, dùng điều kiện mẫu hoặc soạn thủ công để bắt đầu đối chiếu.";
  } else if (project?.draft && !project.active_reference_id) {
    step = 1;
    const pending = [...fieldNodes.values()].filter(
      (n) => !n.check.checked,
    ).length;
    title = pending
      ? `Còn ${pending} trường cần bạn xác nhận`
      : "Các trường đã chọn xác nhận, hãy kiểm tra và duyệt";
    description =
      "Dùng bộ lọc để xem mục chưa xác nhận hoặc cần làm rõ. Chỉ duyệt khi đã đối chiếu nguồn và ghi giới hạn.";
  } else if (project?.active_reference_id) {
    const stale =
      pendingLocal() ||
      runData?.stale ||
      project.runs.find((r) => r.id === selectedRun)?.stale;
    step = runData && !stale ? 3 : 2;
    title =
      step === 2
        ? stale
          ? "Cấu hình hoặc dữ liệu đã đổi, cần kiểm tra lại"
          : "Reference đã duyệt. Đến lượt đối chiếu cấu hình"
        : "Kết quả đã sẵn sàng để đối chiếu";
    description =
      step === 2
        ? "Xem khác biệt với reference, bổ sung ca riêng rồi chạy. Những báo cáo cũ vẫn được giữ."
        : "Xem phản ví dụ, trace và các ca không so được; có thể ghim giao dịch để dùng khi chạy lại.";
  }
  if (project && $("source-input").value !== project.sources.at(-1).text) {
    step = 0;
    title = "Thể lệ có thay đổi chưa lưu";
    description =
      "Lưu nguồn mới rồi kiểm tra và duyệt lại các điều kiện trước khi chạy.";
  }
  $("next-title").textContent = title;
  $("next-description").textContent = description;
  $("next-step").dataset.target = [
    "source-section",
    "review-section",
    "candidate-section",
    "results-section",
  ][step];
  for (const node of document.querySelectorAll(
    "[data-journey], [data-nav-step]",
  )) {
    const index = Number(node.dataset.journey ?? node.dataset.navStep);
    node.classList.toggle("active", index === step);
    node.classList.toggle("done", index < step);
    if (index === step) node.setAttribute("aria-current", "step");
    else node.removeAttribute("aria-current");
  }
}

function renderCandidateDiff() {
  const box = $("candidate-diff");
  box.replaceChildren();
  const reference = project?.references.find(
    (r) => r.id === project.active_reference_id,
  );
  if (!reference) {
    $("diff-count").textContent = "Chưa có reference";
    box.append(
      el(
        "p",
        { class: "diff-empty" },
        "Duyệt điều kiện để có bản tham chiếu khi đối chiếu cấu hình.",
      ),
    );
    return;
  }
  let spec;
  try {
    spec = JSON.parse($("candidate-json").value);
    if (!spec || typeof spec !== "object" || Array.isArray(spec)) throw Error();
  } catch {
    $("diff-count").textContent = "JSON cần kiểm tra";
    box.append(
      el(
        "p",
        { class: "diff-empty" },
        "Nhập candidate hợp lệ để xem các trường khác nhau.",
      ),
    );
    return;
  }
  const canonical = (value) =>
    value && typeof value === "object"
      ? Array.isArray(value)
        ? value.map(canonical)
        : Object.fromEntries(
            Object.keys(value)
              .sort()
              .map((k) => [k, canonical(value[k])]),
          )
      : value;
  const differences = Object.keys(labels).filter(
    (path) =>
      JSON.stringify(canonical(spec[path])) !==
      JSON.stringify(canonical(reference.spec[path])),
  );
  $("diff-count").textContent = `${differences.length} trường khác dữ liệu`;
  const formatted = (path, value) =>
    value === undefined
      ? "Chưa có trường"
      : value === null
        ? "null · xem điều kiện"
        : choices[path]?.[String(value)] ||
          (typeof value === "object" ? JSON.stringify(value) : String(value));
  if (!differences.length)
    box.append(
      el(
        "p",
        { class: "diff-empty good" },
        "Các trường cấu hình đang trùng dữ liệu với reference. Chạy kiểm chứng để đánh giá trong miền ca đã chọn.",
      ),
    );
  for (const path of differences) {
    const row = el("div", { class: "diff-row", "data-diff": path });
    row.append(el("div", { class: "diff-label" }, labels[path]));
    for (const [label, value, kind] of [
      ["Reference đã duyệt", reference.spec[path], ""],
      ["Candidate của bạn", spec[path], " candidate"],
    ]) {
      const cell = el("div", { class: "diff-value" + kind });
      cell.append(el("small", {}, label), el("b", {}, formatted(path, value)));
      row.append(cell);
    }
    const restore = el(
      "button",
      { type: "button", "data-action": "", "data-restore-field": path },
      "Dùng reference",
    );
    restore.onclick = () =>
      action(async () => {
        const current = JSON.parse($("candidate-json").value);
        current[path] = JSON.parse(JSON.stringify(reference.spec[path]));
        $("candidate-json").value = JSON.stringify(current, null, 2);
        stash({ candidateText: $("candidate-json").value });
        renderCandidate();
        updateGuide();
        if (runData) $("stale").hidden = false;
        $("candidate-state").textContent =
          "Đã đổi " + labels[path] + " theo lựa chọn của bạn; cần chạy lại.";
      });
    row.append(restore);
    box.append(row);
  }
}

const scenarioIds = [
  "scenario-name",
  "scenario-amount",
  "scenario-funding",
  "scenario-channel",
  "scenario-uses",
  "scenario-at",
  "scenario-flags",
];
function renderRequiredCases() {
  const cases = project?.required_cases || [],
    box = $("required-cases");
  box.replaceChildren();
  $("suite-count").textContent = `${cases.length} / 32`;
  $("suite-state").textContent = project
    ? `Đã lưu trên server · bộ ca v${project.case_suite_revision || 0}`
    : "Tạo dự án để lưu ca riêng";
  if (!cases.length)
    box.append(
      el(
        "p",
        { class: "help" },
        "Chưa có ca riêng. Bạn có thể ghim giao dịch ở phần kết quả.",
      ),
    );
  cases.forEach((item, index) => {
    const row = el("div", {
        class: "required-case",
        "data-required-case": String(index),
      }),
      text = el("div");
    text.append(
      el("b", {}, item.name),
      el(
        "p",
        {},
        Object.entries(item.transaction)
          .map(
            ([key, value]) =>
              `${key}: ${typeof value === "object" ? JSON.stringify(value) : value}`,
          )
          .join(" · "),
      ),
    );
    const remove = el(
      "button",
      { type: "button", "data-action": "", "aria-label": "Bỏ ca " + item.name },
      "Bỏ ghim",
    );
    remove.onclick = () =>
      action(async () => {
        project = await mutate(
          "/required-cases",
          {
            cases: project.required_cases.filter((_, i) => i !== index),
            actor: actor(),
          },
          "PUT",
        );
        render();
        notify(
          "Đã cập nhật bộ ca. Report cũ vẫn giữ bộ ca tại thời điểm chạy.",
        );
      });
    row.append(text, remove);
    box.append(row);
  });
  const form = localEdits().scenarioForm || {};
  for (const id of scenarioIds) $(id).value = form[id] ?? "";
}
async function addRequiredCase(name, transaction) {
  project = await mutate(
    "/required-cases",
    {
      cases: [...(project.required_cases || []), { name, transaction }],
      actor: actor(),
    },
    "PUT",
  );
  clearEdits("scenarioForm");
  render();
  $("suite-panel").open = true;
  notify(
    "Đã ghim giao dịch làm ca bắt buộc. Chạy lại để kiểm tra trên bộ ca mới.",
  );
}
$("field-search").oninput = filterFields;
$("field-filter").onchange = filterFields;
$("next-step").onclick = () =>
  $($("next-step").dataset.target || "source-section").scrollIntoView({
    block: "start",
  });
for (const id of scenarioIds)
  $(id).oninput = () =>
    stash({
      scenarioForm: Object.fromEntries(
        scenarioIds.map((key) => [key, $(key).value]),
      ),
    });
$("add-required-case").onclick = () =>
  action(async () => {
    const transaction = { currency: "VND" };
    for (const [id, path] of [
      ["scenario-amount", "amount_vnd"],
      ["scenario-uses", "uses_before"],
    ])
      if ($(id).value.trim() !== "") transaction[path] = Number($(id).value);
    for (const [id, path] of [
      ["scenario-funding", "funding_source"],
      ["scenario-channel", "channel"],
      ["scenario-at", "at"],
    ])
      if ($(id).value.trim() !== "") transaction[path] = $(id).value.trim();
    if ($("scenario-flags").value.trim())
      transaction.flags = JSON.parse($("scenario-flags").value);
    await addRequiredCase(
      $("scenario-name").value.trim() ||
        "Ca kiểm tra " + ((project.required_cases || []).length + 1),
      transaction,
    );
  });
$("pin-case").onclick = () =>
  action(async () => {
    const probe = runData?.report.plan?.probes.find(
      (p) => p.id === $("case-select").value,
    );
    if (!probe) throw Error("Chọn một giao dịch trong report trước khi ghim.");
    await addRequiredCase(
      "Ca từ kết quả " + probe.id.slice(-8),
      probe.transaction,
    );
  });

async function openProject(id) {
  runRequest++;
  runData = null;
  credentials = sessions.find((s) => s.id === id);
  if (!credentials) return;
  project = await api("/api/projects/" + id);
  writeLocal("promotion.active", id);
  sampleId = project.sample_id;
  selectedRun = null;
  render();
  notify("Đã khôi phục nguồn, draft, các version và report từ server.");
}
$("new-project").onclick = () => {
  runRequest++;
  project = null;
  credentials = null;
  sampleId = null;
  selectedRun = null;
  runData = null;
  writeLocal("promotion.active", null);
  $("source-input").value = "";
  $("candidate-json").value = "";
  $("candidate-form").replaceChildren();
  $("field-filter").value = "all";
  $("field-search").value = "";
  $("notice").hidden = true;
  $("error").hidden = true;
  render();
};
$("projects").onchange = () => {
  if ($("projects").value) action(() => openProject($("projects").value));
  else $("new-project").onclick();
};
$("source-input").oninput = () => {
  sourceCount();
  if (project) {
    stash({ sourceText: $("source-input").value });
    $("save-state").textContent = "Nguồn có chỉnh sửa chưa lưu";
    if (runData) $("stale").hidden = false;
  } else {
    sampleId = null;
    document
      .querySelectorAll(".sample")
      .forEach((b) => b.classList.remove("selected"));
  }
  updateGuide();
};
$("save-source").onclick = () =>
  action(async () => {
    const text = $("source-input").value;
    if (!text.trim()) throw Error("Hãy nhập thể lệ hoặc chọn một mẫu.");
    if (!project) {
      const created = sampleId
        ? await api("/api/samples/" + sampleId + "/projects", {})
        : await api("/api/projects", { text, origin: "user_supplied" });
      remember(created);
    } else {
      project = await mutate(
        "/source",
        { text, origin: project.sources.at(-1).origin, actor: actor() },
        "PUT",
      );
      clearEdits("sourceText", "review");
    }
    render();
    notify("Nguồn đã lưu. Hãy chọn cách tạo điều kiện để kiểm tra.");
  });
$("extract").onclick = () =>
  action(async () => {
    sourceIsSaved();
    project = await mutate("/extract");
    clearEdits("review");
    render();
    notify(
      project.draft_origin === "model"
        ? "Đã nhận đề xuất AI. Bạn cần đối chiếu nguồn và xác nhận trước khi duyệt."
        : "Đã nhận bản đề xuất từ test double · không phải kết quả model. Bạn cần kiểm tra và xác nhận.",
    );
  });
for (const [id, mode] of [
  ["sample-draft", "sample"],
  ["manual-draft", "manual"],
])
  $(id).onclick = () =>
    action(async () => {
      sourceIsSaved();
      project = await mutate("/draft/initialize", { mode, actor: actor() });
      clearEdits("review");
      render();
      notify(
        mode === "sample"
          ? "Đã nạp điều kiện mẫu biên soạn sẵn · không phải AI. Mọi trường vẫn chờ bạn kiểm tra."
          : "Đã tạo bản thủ công với các trường chưa rõ. Điền giá trị, nguồn hoặc giả định trước khi duyệt.",
        true,
      );
    });
$("confirm-known").onclick = () => {
  for (const node of fieldNodes.values())
    if (
      !node.row.hidden &&
      ["stated", "not_applicable"].includes(node.semantic.value)
    )
      node.check.checked = true;
  stashReview();
};
$("save-fields").onclick = () =>
  action(async () => {
    await saveFields();
    notify(
      "Điều kiện đã lưu. Đây vẫn là draft cho đến khi bạn duyệt reference.",
    );
  });
$("approve").onclick = () =>
  action(async () => {
    if (!$("reviewer").value.trim())
      throw Error("Hãy nhập tên người xác nhận.");
    const reviewer = $("reviewer").value.trim(),
      limits = $("limitations")
        .value.split("\n")
        .map((s) => s.trim())
        .filter(Boolean),
      ack = $("acknowledge").checked ? [...project.draft.unresolved] : [];
    await saveFields();
    project = await mutate("/approve", {
      reviewer,
      limitations: limits,
      acknowledged_unresolved: ack,
    });
    render();
    notify(
      "Reference đã được tạo thành snapshot bất biến. Candidate vẫn là cấu hình riêng.",
    );
  });
for (const id of ["reviewer", "limitations"])
  $(id).oninput = () => stash({ [id]: $(id).value });
$("candidate-json").oninput = () => {
  stash({ candidateText: $("candidate-json").value });
  $("candidate-state").textContent = "JSON candidate có chỉnh sửa chưa lưu";
  if (runData) $("stale").hidden = false;
  renderCandidateDiff();
  updateGuide();
};
$("apply-candidate-json").onclick = () =>
  action(async () => {
    JSON.parse($("candidate-json").value);
    renderCandidate();
    notify(
      "Biểu mẫu đã cập nhật từ JSON; backend sẽ kiểm tra schema khi lưu version.",
    );
  });
$("copy-reference").onclick = () =>
  action(async () => {
    const reference = project.references.find(
      (r) => r.id === project.active_reference_id,
    );
    $("candidate-json").value = JSON.stringify(reference.spec, null, 2);
    stash({ candidateText: $("candidate-json").value });
    renderCandidate();
    $("candidate-state").textContent =
      "Đã sao chép cấu hình theo lựa chọn của bạn; cần chạy lại.";
    if (runData) $("stale").hidden = false;
  });
async function saveCandidateDraft() {
  const text = $("candidate-json").value;
  if (!text.trim())
    throw Error("Hãy nhập candidate hoặc tạo từ reference đã duyệt.");
  project = await mutate("/candidate-draft", { text, actor: actor() }, "PUT");
  stash({ candidateText: text });
}
$("save-candidate").onclick = () =>
  action(async () => {
    await saveCandidateDraft();
    render();
    notify("Đã lưu nháp candidate, kể cả khi cấu hình còn cần chỉnh.");
  });
$("run").onclick = () =>
  action(async () => {
    await saveCandidateDraft();
    const spec = JSON.parse($("candidate-json").value);
    const version = await mutate("/candidates", { spec, actor: actor() });
    project = version.project;
    clearEdits("candidateText");
    const result = await mutate("/runs", {
      candidate_id: version.candidate.id,
      options: { max_cases: Number($("max-cases").value) },
    });
    project = result.project;
    selectedRun = result.run_id;
    render();
    notify(
      "Đã lưu report. Kiểm tra witness, ca không so được và phạm vi trước khi kết luận.",
    );
    $("results-section").scrollIntoView({ block: "start" });
  });
$("run-history").onchange = () => {
  selectedRun = $("run-history").value;
  if (selectedRun) loadRun(selectedRun);
};
$("case-filter").onchange = renderCases;
$("case-select").onchange = renderCase;
$("export").onclick = () =>
  action(async () => {
    const bundle = await api(base() + "/runs/" + runData.id + "/export");
    const link = el("a", {
      download: "promotion-" + runData.id.slice(-8) + ".json",
    });
    link.href = URL.createObjectURL(
      new Blob([JSON.stringify(bundle, null, 2)], { type: "application/json" }),
    );
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 2000);
    notify(
      "Đã export nguồn, reference, candidate và report. Replay: python scripts/replay_bundle.py <file.json>",
    );
  });
(async () => {
  try {
    const [capabilities, data] = await Promise.all([
      api("/api/workspace"),
      api("/api/samples"),
    ]);
    $("provider-state").textContent = capabilities.provider_configured
      ? "AI đã cấu hình · cần provider phản hồi"
      : "AI chưa cấu hình · có luồng mẫu/thủ công";
    samples = data.samples;
    for (const sample of samples) {
      const button = el("button", {
        class: "sample",
        "data-sample": sample.id,
      });
      button.append(
        el(
          "em",
          {},
          sample.id === "fixed" ? "₫" : sample.id === "percentage" ? "%" : "?",
        ),
      );
      const text = el("span");
      text.append(
        el("b", {}, sample.title),
        el("small", {}, "Mẫu tổng hợp · không phải thể lệ MoMo"),
      );
      button.append(text);
      button.onclick = () => {
        if (project) {
          notify(
            "Chọn “Dự án mới” để thử mẫu khác; dự án hiện tại được giữ trong danh sách.",
            true,
          );
          return;
        }
        sampleId = sample.id;
        $("source-input").value = sample.text;
        document
          .querySelectorAll(".sample")
          .forEach((b) => b.classList.toggle("selected", b === button));
        sourceCount();
      };
      $("samples").append(button);
    }
    const active = readLocal("promotion.active", null);
    if (active && sessions.some((s) => s.id === active))
      await openProject(active);
    else render();
  } catch (error) {
    $("error").textContent = errorMessage(error);
    $("error").hidden = false;
  }
})();
