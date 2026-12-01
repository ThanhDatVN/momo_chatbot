"use strict";
// Renders server facts and edits records. No outbound messages, payments or model keys.
const $ = (id) => document.getElementById(id);
let workspace = null,
  credentials = null,
  busy = false;
let sessions = read("sales.sessions", []),
  ui = freshUI();
function freshUI() {
  return {
    view: "home",
    cart: [],
    fields: {},
    customerId: null,
    productId: null,
    editCustomerId: null,
    compareIds: [],
  };
}
function read(key, fallback) {
  try {
    return JSON.parse(localStorage.getItem(key)) ?? fallback;
  } catch {
    return fallback;
  }
}
function write(key, value) {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch {
    notice(
      "Trình duyệt không lưu được nội dung cục bộ. Giữ trang này mở.",
      true,
    );
  }
}
function h(tag, attrs = {}, text) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  if (text !== undefined) node.textContent = text;
  return node;
}
function notice(text, warn = false) {
  $("sales-notice").textContent = text;
  $("sales-notice").className = "alert" + (warn ? " amber" : "");
  $("sales-notice").hidden = false;
}
function money(value) {
  return value === null || value === undefined
    ? "Chưa có giá"
    : new Intl.NumberFormat("vi-VN").format(value) + " ₫";
}
function numberOrNull(id) {
  return $(id).value.trim() === "" ? null : Number($(id).value);
}
function persist() {
  if (credentials) write("sales.ui." + credentials.id, ui);
}
function base() {
  if (!credentials) throw Error("Tạo workspace trước khi thao tác.");
  return "/api/sales/" + credentials.id;
}
const errors = {
  stale_workspace_version:
    "Workspace đã thay đổi ở phiên khác. Chọn Tải lại rồi kiểm tra trước khi lưu.",
  provider_not_configured:
    "AI chưa được cấu hình trên server. Chọn gợi ý theo catalog hoặc chính sách để thử luồng.",
  provider_timeout:
    "Provider AI hết thời gian chờ. Nội dung bạn đang soạn và bản nháp cũ được giữ.",
  provider_unavailable:
    "Provider AI chưa phản hồi. Bạn có thể dùng gợi ý theo catalog.",
  global_api_budget_exhausted:
    "Đã chạm ngân sách API chung. Catalog, hồ sơ và đơn nháp vẫn dùng được.",
  invalid_sales_proposal:
    "Model trả dữ liệu không khớp catalog/schema. Bản nháp cũ được giữ; hãy kiểm tra dữ liệu hoặc thử lại.",
  product_price_unknown:
    "Sản phẩm chưa có giá. Bổ sung giá đã xác nhận trong catalog trước khi tạo đơn nháp.",
  insufficient_stock:
    "Số lượng vượt tồn kho được cung cấp. Kiểm tra lại catalog và giỏ hàng.",
  record_not_found:
    "Không tìm thấy dữ liệu hoặc bạn không có token truy cập workspace này.",
  order_total_out_of_range: "Giá trị đơn vượt giới hạn hỗ trợ.",
  duplicate_order_product:
    "Sản phẩm bị lặp trong đơn. Hãy chỉnh số lượng ở giỏ hàng.",
};
errors.draft_catalog_outdated =
  "Catalog hoặc chính sách đã đổi. Tạo gợi ý mới trước khi lưu phản hồi sửa.";
async function api(path, body, method = body === undefined ? "GET" : "POST") {
  const headers = { Accept: "application/json" };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (credentials && path.startsWith("/api/sales/"))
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
      "Không kết nối được server. Nội dung đang soạn được giữ để thử lại.",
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
    const code = data.detail?.code || "Lỗi server";
    throw Error(errors[code] || code);
  }
  return data;
}
async function mutate(path, body = {}, method = "POST") {
  return api(
    base() + path,
    { expected_version: workspace.version, ...body },
    method,
  );
}
async function action(fn) {
  if (busy) return;
  busy = true;
  $("sales-error").hidden = true;
  buttons();
  try {
    await fn();
  } catch (error) {
    $("sales-error").textContent =
      error.message || "Không hoàn thành được thao tác.";
    $("sales-error").hidden = false;
    $("sales-error").scrollIntoView({ block: "nearest" });
  } finally {
    busy = false;
    buttons();
  }
}
function buttons() {
  document
    .querySelectorAll("[data-action]")
    .forEach((n) => (n.disabled = busy));
  document.querySelector("main").setAttribute("aria-busy", String(busy));
  $("order-create").disabled = busy || !workspace || !ui.cart.length;
  document.querySelectorAll("[data-scenario]").forEach((n) => (n.disabled = busy));
}
function switchView(view) {
  if (!["home", "consult", "care", "orders", "catalog"].includes(view)) return;
  ui.view = view;
  persist();
  for (const section of document.querySelectorAll(".view"))
    section.hidden = section.id !== "view-" + view;
  for (const n of document.querySelectorAll("[data-view]")) {
    n.classList.toggle("active", n.dataset.view === view);
    n.setAttribute("aria-current", n.dataset.view === view ? "page" : "false");
  }
  $("view-label").textContent = {
    home: "Hôm nay",
    consult: "Tư vấn bán hàng",
    care: "Khách hàng & chăm sóc",
    orders: "Giỏ hàng & đơn nháp",
    catalog: "Sản phẩm & chính sách",
  }[view];
}
function storeInput(node) {
  ui.fields[node.id] = node.type === "checkbox" ? node.checked : node.value;
  persist();
}
function restoreFields() {
  for (const [id, value] of Object.entries(ui.fields)) {
    const node = $(id);
    if (!node) continue;
    if (node.type === "checkbox") node.checked = value;
    else node.value = value;
  }
  $("product-active").checked = ui.fields["product-active"] ?? true;
}
function clearInputs(ids) {
  for (const id of ids) {
    delete ui.fields[id];
    const node = $(id);
    if (node.type === "checkbox") node.checked = true;
    else node.value = "";
  }
  persist();
}
function render() {
  const select = $("sales-workspaces");
  select.replaceChildren(h("option", { value: "" }, "Chọn cửa hàng"));
  for (const s of sessions) select.append(h("option", { value: s.id }, s.name));
  select.value = credentials?.id || "";
  $("sales-onboarding").hidden = !!workspace;
  $("sales-content").hidden = !workspace;
  $("catalog-shortcut").hidden = !workspace;
  if (!workspace) {
    $("compare-tray").hidden = true;
    $("nav-cart-count").hidden = true;
    $("nav-task-count").hidden = true;
    if ($("product-compare").open) closeComparison();
    buttons();
    return;
  }
  $("shop-title").textContent = workspace.name;
  $("shop-version").textContent =
    `v${workspace.version} · Catalog ${workspace.catalog_version}`;
  $("sales-demo-banner").hidden = !workspace.demo;
  $("sales-provider").textContent = workspace.ai_configured
    ? "AI đã cấu hình · cần kiểm tra kết quả"
    : "AI chưa cấu hình";
  $("stat-products").textContent = workspace.products.filter(
    (p) => p.active,
  ).length;
  $("stat-customers").textContent = workspace.customers.length;
  $("stat-followups").textContent = workspace.followups.filter(
    (t) => t.status === "pending",
  ).length;
  $("stat-orders").textContent = workspace.orders.length;
  for (const id of ["consult-mode", "care-mode"]) {
    $(id).querySelector('[value="ai"]').disabled = !workspace.ai_configured;
    if (!workspace.ai_configured && $(id).value === "ai") $(id).value = "rules";
  }
  for (const n of document.querySelectorAll(".customer-select")) {
    n.replaceChildren(h("option", { value: "" }, "Chưa chọn khách hàng"));
    for (const c of workspace.customers)
      n.append(h("option", { value: c.id }, c.name));
    n.value = ui.customerId || "";
  }
  for (const kind of ["shipping", "returns", "warranty"])
    $("policy-" + kind).value =
      ui.fields["policy-" + kind] ?? workspace.policies[kind];
  for (const [id, value] of [["product-filter","all"],["product-sort","recent"],["followup-filter","all"]])
    $(id).value = ui.fields[id] ?? value;
  renderProducts();
  renderCustomers();
  renderFollowups();
  renderCart();
  renderOrders();
  renderResponses();
  renderExperience();
  switchView(ui.view);
  buttons();
}
function empty(node, text) {
  node.replaceChildren(h("div", { class: "empty" }, text));
}
function productCard(p, { stale = false, source = false } = {}) {
  const card = h("div", { class: "product-card", "data-product-card": p.id });
  const visual = h("div", { class: "product-visual", "aria-hidden": "true" });
  visual.append(productSymbol(p));
  card.append(visual, h("div", { class: "product-category" }, p.category || "Sản phẩm"));
  card.append(
    h("h4", {}, p.name),
    h("div", { class: "product-price" }, money(p.price_vnd)),
    h("p", {}, p.description || "Chưa có mô tả chi tiết."),
  );
  const row = h("div", { class: "actions" });
  row.append(
    h(
      "span",
      { class: "pill" },
      p.stock === null
        ? "Chưa xác nhận tồn"
        : p.stock === 0
          ? "Hết hàng"
          : "Tồn cung cấp: " + p.stock,
    ),
  );
  const add = h(
    "button",
    { type: "button", "data-add-product": p.id },
    "＋ Thêm vào giỏ",
  );
  add.disabled = stale || p.price_vnd === null || p.stock === 0 || !p.active;
  add.onclick = () => addProductToCart(p);
  row.append(add);
  const compare = h("button", { type: "button", class: "compare-toggle text-button", "data-compare-product": p.id,
    "aria-pressed": String((ui.compareIds || []).includes(p.id)) }, (ui.compareIds || []).includes(p.id) ? "✓ Đã chọn so sánh" : "⇄ So sánh");
  compare.disabled = stale;
  compare.onclick = () => toggleCompare(p.id);
  row.append(compare);
  card.append(row);
  if (source)
    card.append(
      h(
        "p",
        { class: "hint" },
        "Nguồn: " +
          (p.source_note ||
            "Catalog do workspace cung cấp; chưa có ghi chú nguồn."),
      ),
    );
  return card;
}
function renderResponses() {
  for (const task of ["consult", "care"]) {
    const draft = [...workspace.drafts]
      .reverse()
      .find(
        (d) => d.task === task && d.customer_id === (ui.customerId || null),
      );
    renderDraft($(task + "-result"), draft);
  }
}
function renderDraft(box, draft) {
  if (!draft) {
    empty(
      box,
      "Bản nháp sẽ xuất hiện ở đây. Nhập nhu cầu hoặc nội dung chăm sóc để bắt đầu.",
    );
    return;
  }
  box.replaceChildren();
  const head = h("div", { class: "draft-header" });
  head.append(
    h(
      "span",
      { class: "pill " + (draft.origin === "ai" ? "ai" : "") },
      {
        ai: "AI đề xuất · cần kiểm tra",
        rules: "Gợi ý theo dữ liệu · không phải AI",
        test_double: "Test double · không phải model thật",
      }[draft.origin] || draft.origin,
    ),
    h("span", { class: "pill" }, "Catalog v" + draft.catalog_version),
  );
  box.append(head);
  if (draft.stale)
    box.append(
      h(
        "p",
        { class: "alert amber" },
        "Catalog/chính sách đã thay đổi. Nội dung dưới đây thuộc bản cũ; tạo gợi ý mới trước khi dùng.",
      ),
    );
  box.append(h("p", { class: "hint" }, "Yêu cầu: " + draft.request));
  const editor = h("textarea", {
    class: "draft-reply",
    rows: "5",
    maxlength: "4000",
    id: "reply-" + draft.id,
    "aria-label": "Sửa phản hồi nháp",
  });
  editor.value = ui.fields[editor.id] ?? draft.human_reply ?? draft.reply;
  editor.disabled = draft.stale;
  editor.oninput = () => storeInput(editor);
  box.append(editor);
  const save = h(
    "button",
    { type: "button", class: "text-button", "data-save-reply": draft.id },
    "Lưu phản hồi đã sửa",
  );
  save.disabled = draft.stale;
  save.onclick = () =>
    action(async () => {
      workspace = await mutate(
        "/drafts/" + draft.id,
        { reply: editor.value },
        "PUT",
      );
      delete ui.fields[editor.id];
      persist();
      render();
      notice(
        "Đã lưu bản bạn sửa, giữ nguyên đề xuất gốc và nguồn dữ liệu. Chưa gửi tin.",
      );
    });
  box.append(save);
  if (draft.human_reply !== undefined)
    box.append(h("span", { class: "pill" }, "Có bản người dùng sửa"));
  for (const [title, items] of [
    ["Cần hỏi / làm rõ", draft.questions],
    ["Thông tin còn thiếu và giới hạn", draft.gaps],
  ])
    if (items.length) {
      box.append(h("h4", {}, title));
      const list = h("ul");
      for (const text of items) list.append(h("li", {}, text));
      box.append(list);
    }
  if (draft.evidence_products.length)
    box.append(h("h4", {}, "Sản phẩm từ catalog tại thời điểm tạo"));
  for (const p of draft.evidence_products)
    box.append(productCard(p, { stale: draft.stale, source: true }));
  const copy = h(
    "button",
    { type: "button", class: "text-button" },
    "Sao chép phản hồi nháp",
  );
  copy.disabled = draft.stale;
  copy.onclick = () =>
    action(async () => {
      if (!navigator.clipboard?.writeText)
        throw Error(
          "Trình duyệt chưa hỗ trợ clipboard. Chọn và sao chép nội dung nháp trên màn hình.",
        );
      await navigator.clipboard.writeText(editor.value);
      notice(
        "Đã sao chép nội dung đang soạn. Chưa gửi tin; chọn Lưu nếu muốn giữ bản sửa trên server.",
      );
    });
  box.append(copy);
  const follow = h("button", { type: "button", class: "text-button", "data-draft-followup": draft.id }, "◷ Hẹn việc cần xử lý");
  follow.disabled = draft.stale;
  follow.onclick = () => {
    switchView("care");
    $("followup-title").value = taskTitle(draft.task);
    storeInput($("followup-title"));
    $("followup-title").focus();
    $("followup-form").scrollIntoView({ block: "center", behavior: "smooth" });
    notice("Đã chuẩn bị tiêu đề việc nội bộ. Chọn khách hàng và thời gian rồi lưu; chưa tạo lịch hoặc gửi tin.");
  };
  box.append(follow);
}
function renderProducts() {
  const list = $("product-list"),
    query = normalized($("product-search").value);
  list.replaceChildren();
  const filter = $("product-filter").value;
  const products = workspace.products.filter((p) => normalized(p.name + " " + p.category + " " + p.description).includes(query))
    .filter((p) => filter === "available" ? p.active && p.stock !== null && p.stock > 0
      : filter === "missing" ? p.price_vnd === null || p.stock === null || !p.source_note?.trim()
      : filter === "soldout" ? p.stock === 0
      : filter === "inactive" ? !p.active : true);
  if ($("product-sort").value === "price") products.sort((a,b) => (a.price_vnd ?? Infinity) - (b.price_vnd ?? Infinity));
  if ($("product-sort").value === "name") products.sort((a,b) => a.name.localeCompare(b.name,"vi"));
  $("product-count").textContent = products.length + " / " + workspace.products.length + " sản phẩm";
  if (!products.length) {
    empty(list, "Chưa có sản phẩm phù hợp. Thêm sản phẩm ở biểu mẫu bên cạnh.");
    return;
  }
  for (const p of products) {
    const card = productCard(p);
    const edit = h(
      "button",
      { class: "text-button", type: "button", "data-edit-product": p.id },
      "Chỉnh sửa sản phẩm",
    );
    edit.onclick = () => {
      ui.productId = p.id;
      const values = {
        "product-name": p.name,
        "product-category": p.category,
        "product-price": p.price_vnd ?? "",
        "product-stock": p.stock ?? "",
        "product-description": p.description,
        "product-source": p.source_note,
        "product-active": p.active,
      };
      Object.assign(ui.fields, values);
      restoreFields();
      $("product-form-title").textContent = "Chỉnh sửa: " + p.name;
      persist();
      $("product-form").scrollIntoView({ block: "nearest" });
    };
    card.append(edit);
    list.append(card);
  }
}
function renderCustomers() {
  const list = $("customer-list"),
    query = $("customer-search").value.toLocaleLowerCase("vi-VN");
  list.replaceChildren();
  const customers = workspace.customers.filter((c) =>
    (c.name + " " + c.phone + " " + c.email)
      .toLocaleLowerCase("vi-VN")
      .includes(query),
  );
  if (!customers.length) {
    empty(
      list,
      "Chưa có khách hàng phù hợp. Dùng Thêm khách hàng để tạo hồ sơ.",
    );
    return;
  }
  for (const c of customers) {
    const row = h("div", {
        class: "record" + (c.id === ui.customerId ? " selected" : ""),
        "data-customer": c.id,
      }),
      head = h("div", { class: "record-head" });
    head.append(h("h4", {}, c.name));
    const select = h(
      "button",
      { type: "button", class: "text-button" },
      "Chọn khách này",
    );
    select.onclick = () => {
      ui.customerId = c.id;
      persist();
      render();
    };
    head.append(select);
    row.append(
      head,
      h(
        "p",
        {},
        [c.phone, c.email].filter(Boolean).join(" · ") ||
          "Chưa có thông tin liên hệ",
      ),
      h("p", {}, c.notes || "Chưa có ghi chú"),
      h(
        "small",
        {},
        c.can_contact === true
          ? "Đã ghi nhận đồng ý liên hệ"
          : c.can_contact === false
            ? "Chưa đồng ý / từ chối liên hệ"
            : "Chưa ghi nhận đồng ý liên hệ",
      ),
    );
    const edit = h(
      "button",
      { type: "button", class: "text-button" },
      "Sửa hồ sơ",
    );
    edit.onclick = () => {
      ui.editCustomerId = c.id;
      Object.assign(ui.fields, {
        "customer-name": c.name,
        "customer-phone": c.phone,
        "customer-email": c.email,
        "customer-notes": c.notes,
        "customer-consent": c.can_contact === null ? "" : String(c.can_contact),
      });
      restoreFields();
      $("customer-editor").open = true;
      $("customer-form-title").textContent = "Sửa hồ sơ: " + c.name;
      persist();
    };
    row.append(edit);
    list.append(row);
  }
}
function renderFollowups() {
  const list = $("followup-list");
  list.replaceChildren();
  const filter = $("followup-filter").value;
  const tasks = workspace.followups.filter((t) => filter === "pending" ? t.status === "pending"
    : filter === "overdue" ? taskIsOverdue(t)
    : filter === "today" ? t.status === "pending" && sameLocalDay(t.due_at, new Date())
    : filter === "done" ? t.status === "done"
    : filter === "customer" ? t.customer_id === ui.customerId : true);
  $("followup-count").textContent = tasks.length + " việc";
  if (!tasks.length) {
    empty(
      list,
      workspace.followups.length ? "Không có việc trong bộ lọc này. Bạn có thể chọn bộ lọc khác." : "Chưa có việc cần theo dõi. Chọn khách hàng rồi thêm lịch chăm sóc.",
    );
    return;
  }
  for (const t of [...tasks].sort(taskOrder)) {
    const row = h("div", { class: "record", "data-followup": t.id }),
      head = h("div", { class: "record-head" });
    const name =
      workspace.customers.find((c) => c.id === t.customer_id)?.name ||
      "Khách hàng";
    head.append(
      h("h4", {}, t.title),
      h("span", { class: "pill " + (taskIsOverdue(t) ? "overdue" : "") }, t.status === "done" ? "Đã xong" : taskIsOverdue(t) ? "Quá hẹn" : "Còn chờ"),
    );
    row.append(
      head,
      h(
        "p",
        {},
        name +
          " · " +
          (t.due_at
            ? new Date(t.due_at).toLocaleString("vi-VN")
            : "Chưa đặt thời gian"),
      ),
    );
    const done = h(
      "button",
      { type: "button", class: "text-button" },
      t.status === "done" ? "Mở lại" : "Đánh dấu đã xong",
    );
    done.onclick = () =>
      action(async () => {
        workspace = await mutate(
          "/followups/" + t.id,
          { status: t.status === "done" ? "pending" : "done" },
          "PUT",
        );
        render();
      });
    row.append(done);
    list.append(row);
  }
}
function renderCart() {
  const list = $("sales-cart");
  list.replaceChildren();
  if (!ui.cart.length) {
    empty(list, "Giỏ đang trống. Thêm sản phẩm từ tư vấn hoặc catalog.");
    return;
  }
  for (const line of ui.cart) {
    const p = workspace.products.find((p) => p.id === line.product_id),
      row = h("div", {
        class: "cart-row",
        "data-cart-product": line.product_id,
      }),
      text = h("div");
    text.append(
      h("h4", {}, p?.name || "Sản phẩm không còn trong catalog"),
      h("p", {}, money(p?.price_vnd)),
    );
    const quantity = h("input", {
      type: "number",
      min: "1",
      max: "999",
      step: "1",
      "aria-label": "Số lượng " + (p?.name || line.product_id),
    });
    quantity.value = line.quantity;
    quantity.onchange = () => {
      const value = Number(quantity.value);
      if (!Number.isInteger(value) || value < 1 || value > 999) {
        quantity.value = line.quantity;
        notice("Số lượng phải từ 1 đến 999.", true);
        return;
      }
      line.quantity = value;
      persist();
      updateCartBadge();
    };
    const remove = h(
      "button",
      {
        type: "button",
        class: "text-button",
        "aria-label": "Bỏ " + (p?.name || line.product_id),
      },
      "Bỏ",
    );
    remove.onclick = () => {
      ui.cart = ui.cart.filter((c) => c !== line);
      persist();
      renderCart();
      updateCartBadge();
      buttons();
    };
    row.append(text, quantity, remove);
    list.append(row);
  }
  list.append(
    h(
      "p",
      { class: "hint" },
      "Đơn nháp dùng giá catalog hiện hành tại lúc tạo. Hệ thống chưa giữ hàng hoặc xác nhận thanh toán.",
    ),
  );
}
function renderOrders() {
  const list = $("order-list");
  list.replaceChildren();
  if (!workspace.orders.length) {
    empty(
      list,
      "Chưa có đơn hàng nháp. Kiểm tra giỏ rồi tạo đơn để lưu snapshot giá và số lượng.",
    );
    return;
  }
  for (const order of [...workspace.orders].reverse()) {
    const row = h("div", { class: "record", "data-order": order.id }),
      head = h("div", { class: "record-head" });
    head.append(
      h("h4", {}, "Đơn nháp #" + order.id.slice(-6)),
      h("span", { class: "pill" }, "Chưa thanh toán"),
    );
    row.append(
      head,
      h(
        "p",
        {},
        workspace.customers.find((c) => c.id === order.customer_id)?.name ||
          "Chưa gắn khách hàng",
      ),
    );
    for (const line of order.lines)
      row.append(
        h(
          "p",
          {},
          `${line.name} · ${line.quantity} × ${money(line.unit_price_vnd)}`,
        ),
      );
    row.append(
      h("p", { class: "hint" }, "Tiền hàng · chưa tính phí giao, thuế hoặc ưu đãi"),
      h("div", { class: "order-total" }, money(order.total_vnd)),
      h(
        "p",
        {},
        "Catalog v" +
          order.catalog_version +
          " · " +
          new Date(order.created_at).toLocaleString("vi-VN"),
      ),
    );
    for (const warning of order.warnings)
      row.append(h("p", { class: "alert amber" }, warning));
    row.append(
      h("small", {}, "Đã lưu nội bộ · chưa giữ tồn / chưa kết nối thanh toán"),
    );
    list.append(row);
  }
}
const productIds = [
    "product-name",
    "product-category",
    "product-price",
    "product-stock",
    "product-description",
    "product-source",
    "product-active",
  ],
  customerIds = [
    "customer-name",
    "customer-phone",
    "customer-email",
    "customer-notes",
    "customer-consent",
  ];
function resetProduct() {
  ui.productId = null;
  clearInputs(productIds);
  $("product-active").checked = true;
  $("product-form-title").textContent = "Thêm sản phẩm";
}
function resetCustomer() {
  ui.editCustomerId = null;
  clearInputs(customerIds);
  $("customer-form-title").textContent = "＋ Thêm khách hàng";
}
async function openWorkspace(id) {
  if ($("product-compare").open) closeComparison();
  credentials = sessions.find((s) => s.id === id);
  if (!credentials) return;
  workspace = await api(base());
  ui = { ...freshUI(), ...read("sales.ui." + id, freshUI()) };
  document.querySelectorAll("input:not(#sales-name),textarea").forEach((n) => {
    if (n.type === "checkbox") n.checked = true;
    else n.value = "";
  });
  restoreFields();
  write("sales.active", id);
  render();
  notice("Đã khôi phục workspace, bản nháp và dữ liệu đã lưu.");
}
for (const node of document.querySelectorAll("[data-view]"))
  node.onclick = () => switchView(node.dataset.view);
for (const node of document.querySelectorAll(
  "input[id],textarea[id],select[id]",
)) {
  if (
    node.id === "sales-workspaces" ||
    node.id === "sales-name" ||
    node.classList.contains("customer-select")
  )
    continue;
  node.addEventListener("input", () => storeInput(node));
}
for (const node of document.querySelectorAll(".customer-select"))
  node.onchange = () => {
    ui.customerId = node.value || null;
    persist();
    render();
  };
$("product-search").addEventListener(
  "input",
  () => workspace && renderProducts(),
);
$("customer-search").addEventListener(
  "input",
  () => workspace && renderCustomers(),
);
$("sales-new").onclick = () => {
  workspace = null;
  credentials = null;
  ui = freshUI();
  write("sales.active", null);
  $("sales-notice").hidden = true;
  $("sales-error").hidden = true;
  render();
};
$("sales-workspaces").onchange = () => {
  if ($("sales-workspaces").value)
    action(() => openWorkspace($("sales-workspaces").value));
};
for (const [id, demo] of [
  ["sales-create", false],
  ["sales-demo", true],
])
  $(id).onclick = () =>
    action(async () => {
      const data = await api("/api/sales", {
        name:
          $("sales-name").value.trim() ||
          (demo ? "Cửa hàng mẫu · synthetic" : "Cửa hàng của tôi"),
        demo,
      });
      const token = data.workspace_token;
      delete data.workspace_token;
      credentials = { id: data.id, token, name: data.name };
      sessions = [
        credentials,
        ...sessions.filter((s) => s.id !== data.id),
      ].slice(0, 20);
      write("sales.sessions", sessions);
      workspace = data;
      ui = freshUI();
      write("sales.active", data.id);
      document
        .querySelectorAll("input:not(#sales-name),textarea")
        .forEach((n) => {
          if (n.type === "checkbox") n.checked = true;
          else n.value = "";
        });
      render();
      persist();
      notice(
        demo
          ? "Đã mở dữ liệu giả lập. Bạn có thể sửa catalog, thêm khách và thử tạo đơn nháp."
          : "Workspace đã tạo. Bổ sung catalog/chính sách trước khi tư vấn.",
      );
    });
$("sales-reload").onclick = () =>
  action(async () => {
    workspace = await api(base());
    render();
    notice(
      "Đã lấy bản mới nhất; nội dung đang soạn trên trình duyệt được giữ.",
    );
  });
$("product-reset").onclick = resetProduct;
$("customer-reset").onclick = resetCustomer;
$("product-form").onsubmit = (event) => {
  event.preventDefault();
  action(async () => {
    const product = {
      name: $("product-name").value.trim(),
      category: $("product-category").value.trim(),
      description: $("product-description").value,
      price_vnd: numberOrNull("product-price"),
      stock: numberOrNull("product-stock"),
      source_note: $("product-source").value,
      active: $("product-active").checked,
    };
    workspace = await mutate(
      "/products" + (ui.productId ? "/" + ui.productId : ""),
      { product },
      ui.productId ? "PUT" : "POST",
    );
    resetProduct();
    render();
    notice(
      "Catalog đã lưu. Những bản nháp dựa trên catalog cũ được đánh dấu phiên bản cũ.",
    );
  });
};
$("customer-form").onsubmit = (event) => {
  event.preventDefault();
  action(async () => {
    const customer = {
      name: $("customer-name").value.trim(),
      phone: $("customer-phone").value.trim(),
      email: $("customer-email").value.trim(),
      notes: $("customer-notes").value,
      can_contact:
        $("customer-consent").value === ""
          ? null
          : $("customer-consent").value === "true",
    };
    workspace = await mutate(
      "/customers" + (ui.editCustomerId ? "/" + ui.editCustomerId : ""),
      { customer },
      ui.editCustomerId ? "PUT" : "POST",
    );
    if (!ui.editCustomerId) ui.customerId = workspace.customers.at(-1).id;
    resetCustomer();
    render();
    persist();
    notice("Đã lưu hồ sơ. Chưa gửi bất kỳ tin nhắn nào.");
  });
};
$("policies-form").onsubmit = (event) => {
  event.preventDefault();
  action(async () => {
    const policies = Object.fromEntries(
      ["shipping", "returns", "warranty"].map((k) => [
        k,
        $("policy-" + k).value,
      ]),
    );
    workspace = await mutate("/policies", { policies }, "PUT");
    for (const key of Object.keys(policies)) delete ui.fields["policy-" + key];
    persist();
    render();
    notice("Đã lưu chính sách; bản nháp cũ cần kiểm tra lại.");
  });
};
for (const task of ["consult", "care"])
  $(task + "-generate").onclick = () =>
    action(async () => {
      const request = {
        task,
        message: $(task + "-message").value.trim(),
        mode: $(task + "-mode").value,
        customer_id: ui.customerId,
        budget_vnd: task === "consult" ? numberOrNull("consult-budget") : null,
        care_topic: task === "care" ? $("care-topic").value : "general",
      };
      if (!request.message)
        throw Error("Nhập nhu cầu hoặc nội dung khách cần hỗ trợ trước.");
      const result = await mutate("/assist", request);
      workspace = result.workspace;
      render();
      notice(
        "Bản nháp đã lưu. Kiểm tra dữ kiện và điều còn thiếu trước khi dùng với khách.",
      );
    });
$("followup-form").onsubmit = (event) => {
  event.preventDefault();
  action(async () => {
    if (!ui.customerId)
      throw Error("Chọn khách hàng trước khi thêm việc chăm sóc.");
    const due = $("followup-due").value;
    workspace = await mutate("/followups", {
      customer_id: ui.customerId,
      title: $("followup-title").value.trim(),
      due_at: due ? new Date(due).toISOString() : null,
      note: "",
    });
    clearInputs(["followup-title", "followup-due"]);
    render();
    notice(
      "Đã thêm việc chăm sóc nội bộ. Chưa đặt gửi tin hoặc thông báo ngoài ứng dụng.",
    );
  });
};
$("order-create").onclick = () =>
  action(async () => {
    if (!ui.cart.length) throw Error("Giỏ hàng đang trống.");
    const result = await mutate("/orders", {
      customer_id: ui.customerId,
      lines: ui.cart,
      note: $("order-note").value,
    });
    workspace = result.workspace;
    ui.cart = [];
    clearInputs(["order-note"]);
    persist();
    render();
    notice(
      "Đã lưu đơn nháp theo giá catalog. Chưa giữ tồn kho hoặc xử lý thanh toán.",
    );
  });
$("sales-export").onclick = () =>
  action(async () => {
    const bundle = await api(base() + "/export");
    const link = h("a", { download: "sales-workspace.json" });
    link.href = URL.createObjectURL(
      new Blob([JSON.stringify(bundle, null, 2)], { type: "application/json" }),
    );
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
    notice(
      "Đã export dữ liệu riêng tư của workspace, có thể gồm thông tin khách hàng. Hãy giữ tệp trong phạm vi được phép.",
    );
  });
// Convenience features use only current workspace facts, never inferred sales KPIs.
function normalized(text) {
  return String(text || "").toLocaleLowerCase("vi-VN").normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/đ/g, "d").trim();
}
function sameLocalDay(value, other) {
  if (!value) return false;
  const day = new Date(value);
  return Number.isFinite(day.getTime()) && day.toDateString() === other.toDateString();
}
function taskIsOverdue(task) {
  return task.status === "pending" && !!task.due_at && Date.parse(task.due_at) < Date.now();
}
function taskOrder(a, b) {
  return Number(taskIsOverdue(b)) - Number(taskIsOverdue(a)) ||
    Number(a.status === "done") - Number(b.status === "done") ||
    ((a.due_at ? Date.parse(a.due_at) : Infinity) - (b.due_at ? Date.parse(b.due_at) : Infinity)) || 0;
}
function taskTitle(task) {
  return task === "care" ? "Kiểm tra và phản hồi yêu cầu hỗ trợ" : "Theo dõi nhu cầu sau tư vấn";
}
function productSymbol(product) {
  const kind = normalized(product.name + " " + product.category);
  const paths = /tai nghe|headphone/.test(kind)
    ? ["M6 17v-5a6 6 0 0 1 12 0v5", "M6 12H4v7h4v-7H6m12 0h2v7h-4v-7h2"]
    : /sac|charger|pin|battery/.test(kind)
      ? ["M8 7h8a2 2 0 0 1 2 2v10H6V9a2 2 0 0 1 2-2Z", "M9 3v4m6-4v4m-2 4-3 4h4l-3 3"]
      : /cap|cable/.test(kind)
        ? ["M6 3v5m-2 0h4v5H4V8Zm2 5v3a4 4 0 0 0 8 0v-5m-2-5h4v5h-4V6Zm2-3v3"]
        : ["M6 4h12v16H6Z", "M9 8h6m-6 4h6m-6 4h2"];
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  for (const [key,value] of Object.entries({viewBox:"0 0 24 24", fill:"none", stroke:"currentColor", "stroke-width":"1.6", "stroke-linecap":"round", "stroke-linejoin":"round"})) svg.setAttribute(key,value);
  for (const d of paths) { const path = document.createElementNS("http://www.w3.org/2000/svg", "path"); path.setAttribute("d",d); svg.append(path); }
  return svg;
}
function updateCartBadge() {
  const count = ui.cart.reduce((sum,line) => sum + line.quantity, 0);
  $("nav-cart-count").textContent = String(count);
  $("nav-cart-count").hidden = !count;
}
function addProductToCart(product) {
  const current = workspace.products.find((p) => p.id === product.id);
  if (!current || !current.active || current.price_vnd === null || current.stock === 0) {
    notice("Sản phẩm chưa đủ thông tin hoặc không còn sẵn để thêm vào giỏ. Kiểm tra dữ liệu cửa hàng.", true); return false;
  }
  const line = ui.cart.find((item) => item.product_id === current.id);
  const quantity = (line?.quantity || 0) + 1;
  if (quantity > 999 || (current.stock !== null && quantity > current.stock)) {
    notice("Số lượng trong giỏ đã chạm giới hạn hoặc vượt số lượng có thể bán đã khai báo.", true); return false;
  }
  if (line) line.quantity = quantity; else ui.cart.push({product_id:current.id,quantity:1});
  persist(); renderCart(); updateCartBadge(); buttons();
  notice("Đã thêm " + current.name + " vào giỏ. Kiểm tra số lượng trước khi lưu đơn nháp.");
  return true;
}
function goToData(filter = "all") {
  $("product-filter").value = filter;
  $("product-search").value = "";
  storeInput($("product-filter")); storeInput($("product-search"));
  renderProducts(); switchView("catalog");
}
function goToTasks(filter = "pending") {
  $("followup-filter").value = filter; storeInput($("followup-filter"));
  renderFollowups(); switchView("care");
  $("followup-list").scrollIntoView({block:"center",behavior:"smooth"});
}
function renderExperience() {
  updateCartBadge(); renderHome(); renderComparison();
}
function renderHome() {
  const products = workspace.products.filter((p) => p.active);
  const missingPrice = products.filter((p) => p.price_vnd === null).length;
  const missingStock = products.filter((p) => p.stock === null).length;
  const missingSource = products.filter((p) => !p.source_note?.trim()).length;
  const policyCount = Object.values(workspace.policies).filter((p) => p.trim()).length;
  const pending = workspace.followups.filter((t) => t.status === "pending");
  const overdue = pending.filter(taskIsOverdue).length;
  const stale = workspace.drafts.filter((d) => d.stale).length;
  $("home-summary").textContent = pending.length
    ? pending.length + " việc đang chờ" + (overdue ? ", trong đó " + overdue + " việc đã quá hẹn." : ". Mình cùng xử lý từng việc nhé.")
    : "Một góc nhìn gọn gàng để chuẩn bị cuộc tư vấn tiếp theo.";
  $("nav-task-count").textContent = String(pending.length); $("nav-task-count").hidden = !pending.length;
  const cards = $("home-actions"); cards.replaceChildren();
  function insight(icon, title, description, action, tone) {
    const card = h("button",{type:"button",class:"insight-card "+tone});
    card.append(h("span",{class:"insight-icon","aria-hidden":"true"},icon),h("strong",{},title),h("p",{},description),h("span",{class:"insight-link"},"Mở để xử lý →"));
    card.onclick=action; cards.append(card);
  }
  insight("✧",stale ? stale+" bản nháp cần xem lại" : "Bắt đầu một cuộc tư vấn",stale ? "Dữ liệu đã đổi. Chuẩn bị gợi ý mới trước khi dùng." : "Từ nhu cầu của khách, chọn dữ liệu và chuẩn bị phản hồi.",()=>switchView("consult"),"rose");
  insight("◷",pending.length ? pending.length+" việc chăm sóc còn chờ" : "Giữ đúng lời hẹn",overdue ? overdue+" việc đã quá hẹn. Xem người đang chờ phản hồi." : "Ghi lại việc cần làm; bạn chủ động xác nhận và xử lý.",()=>goToTasks("pending"),"sand");
  insight("▦",missingPrice+missingStock ? (missingPrice+missingStock)+" trường giá / tồn còn thiếu" : "Chuẩn bị dữ liệu cửa hàng",products.length ? policyCount+"/3 chính sách đã có nội dung. Nguồn dữ kiện vẫn cần bạn kiểm tra." : "Thêm sản phẩm đầu tiên và những điều shop đã xác nhận.",()=>goToData(missingPrice+missingStock ? "missing":"all"),"mint");
  const checklist = $("data-checklist"); checklist.replaceChildren();
  const rows = [
    [products.length>0,"Sản phẩm đang giới thiệu",products.length+" sản phẩm trong cửa hàng"],
    [products.length>0 && !missingPrice,"Giá bán đã khai báo",!products.length?"Thêm sản phẩm để khai báo giá bán":missingPrice ? missingPrice+" sản phẩm còn thiếu giá":"Không có giá để trống trong danh sách đang bán"],
    [products.length>0 && !missingStock,"Tồn có thể bán đã khai báo",!products.length?"Thêm sản phẩm để ghi nhận tình trạng hàng":missingStock ? missingStock+" sản phẩm chưa xác nhận tồn":"Số 0 vẫn được hiểu là hết hàng"],
    [products.length>0 && !missingSource,"Ghi chú nguồn",!products.length?"Ghi nguồn khi thêm sản phẩm đầu tiên":missingSource ? missingSource+" sản phẩm chưa ghi nguồn":"Ghi nguồn không đồng nghĩa dữ liệu đã được kiểm chứng"],
    [policyCount===3,"Chính sách cửa hàng",policyCount+"/3 mục đã có nội dung"]
  ];
  const count = rows.filter((r)=>r[0]).length;
  const progressLabel = h("div",{class:"checklist-label"}); progressLabel.append(h("strong",{},count+"/5 mục đã khai báo"),h("span",{},"Checklist khởi đầu"));
  checklist.append(progressLabel,h("progress",{max:"5",value:String(count),"aria-label":"Số mục dữ liệu đã khai báo"}));
  const list = h("div",{role:"list"});
  for (const [done,title,detail] of rows) {
    const row=h("div",{class:"checklist-row",role:"listitem"}), text=h("div");
    text.append(h("strong",{},title),h("small",{},detail));
    row.append(h("span",{class:"checklist-dot "+(done?"complete":""),"aria-label":done?"Đã khai báo":"Cần bổ sung"},done?"✓":"·"),text); list.append(row);
  }
  checklist.append(list);
  const tasks = $("home-tasks"); tasks.replaceChildren();
  if (!pending.length) empty(tasks,"Chưa có lịch chăm sóc còn chờ. Thêm một việc khi bạn cần theo dõi phản hồi của khách.");
  for (const task of [...pending].sort(taskOrder).slice(0,4)) {
    const row=h("button",{type:"button",class:"task-preview","data-home-task":task.id});
    const text=h("span"); text.append(h("strong",{},task.title),h("small",{},workspace.customers.find((c)=>c.id===task.customer_id)?.name || "Khách hàng"));
    row.append(h("span",{class:"task-dot "+(taskIsOverdue(task)?"late":""),"aria-hidden":"true"}),text,h("span",{class:"task-time"},task.due_at ? new Date(task.due_at).toLocaleString("vi-VN",{day:"2-digit",month:"2-digit",hour:"2-digit",minute:"2-digit"}):"Chưa hẹn giờ"));
    row.onclick=()=>goToTasks(taskIsOverdue(task)?"overdue":"pending"); tasks.append(row);
  }
}
function toggleCompare(id) {
  ui.compareIds ||= [];
  if (ui.compareIds.includes(id)) ui.compareIds=ui.compareIds.filter((key)=>key!==id);
  else if (ui.compareIds.length<3) ui.compareIds.push(id);
  else {notice("Chọn tối đa 3 sản phẩm để bảng so sánh dễ theo dõi. Bỏ một lựa chọn trước khi thêm.",true);return;}
  persist(); renderComparison();
}
function renderComparison() {
  ui.compareIds=(ui.compareIds || []).filter((id)=>workspace.products.some((p)=>p.id===id));
  const count=ui.compareIds.length;
  $("compare-tray").hidden=!count;
  $("compare-count").textContent=count+"/3 sản phẩm đã chọn";
  $("compare-hint").textContent=count<2?"Chọn thêm một sản phẩm để mở bảng so sánh":"Đối chiếu giá, dữ kiện và điều còn thiếu";
  $("compare-open").disabled=count<2;
  for (const button of document.querySelectorAll("[data-compare-product]")) {
    const selected=ui.compareIds.includes(button.dataset.compareProduct);
    button.setAttribute("aria-pressed",String(selected)); button.textContent=selected?"✓ Đã chọn so sánh":"⇄ So sánh";
  }
  if ($("product-compare").open) { if (count<2) closeComparison(); else populateComparison(); }
}
function populateComparison() {
  const products=ui.compareIds.map((id)=>workspace.products.find((p)=>p.id===id)).filter(Boolean);
  const box=$("compare-content"), table=h("table",{class:"comparison-table"}); box.replaceChildren();
  const head=h("thead"), titles=h("tr"); titles.append(h("th",{scope:"col"},"Dữ kiện"));
  for (const p of products) titles.append(h("th",{scope:"col"},p.name)); head.append(titles); table.append(head);
  const body=h("tbody");
  for (const [title,get] of [
    ["Giá đơn vị",(p)=>money(p.price_vnd)],
    ["Có thể bán",(p)=>!p.active?"Ngừng giới thiệu":p.stock===null?"Chưa xác nhận tồn":p.stock===0?"Hết hàng":p.stock+" sản phẩm theo dữ liệu cung cấp"],
    ["Nhóm",(p)=>p.category||"Chưa ghi nhận"],
    ["Thông tin",(p)=>p.description||"Chưa có mô tả"],
    ["Nguồn đã ghi",(p)=>p.source_note||"Chưa có ghi chú nguồn"]
  ]) {
    const row=h("tr"); row.append(h("th",{scope:"row"},title));
    for (const p of products) row.append(h("td",{},get(p))); body.append(row);
  }
  const actions=h("tr"); actions.append(h("th",{scope:"row"},"Lựa chọn của bạn"));
  for (const p of products) {
    const cell=h("td"),add=h("button",{type:"button",class:"primary"},"Thêm vào giỏ");
    add.disabled=!p.active || p.stock===0 || p.price_vnd===null;
    add.onclick=()=>{addProductToCart(p);closeComparison();switchView("orders");}; cell.append(add);actions.append(cell);
  }
  body.append(actions);table.append(body);box.append(table);
}
let comparisonReturnFocus=null, scenarioUndo=null;
function closeComparison() {
  const dialog=$("product-compare");
  if (typeof dialog.close === "function") dialog.close(); else dialog.removeAttribute("open");
  if (comparisonReturnFocus?.isConnected && !comparisonReturnFocus.closest("[hidden]")) comparisonReturnFocus.focus();
  comparisonReturnFocus=null;
}
$("compare-open").onclick=()=>{
  if ((ui.compareIds || []).length<2) return;
  populateComparison(); comparisonReturnFocus=$("compare-open");
  const dialog=$("product-compare");
  if (typeof dialog.showModal === "function") dialog.showModal(); else dialog.setAttribute("open","");
  $("compare-close").focus();
};
$("compare-close").onclick=closeComparison;
$("product-compare").addEventListener("cancel",(event)=>{event.preventDefault();closeComparison();});
$("compare-clear").onclick=()=>{ui.compareIds=[];persist();renderComparison();};
$("home-all-tasks").onclick=()=>goToTasks("pending");
$("home-open-catalog").onclick=()=>goToData();
$("open-quick-guide").onclick=()=>{const guide=$("quick-guide");guide.open=!guide.open;if(guide.open) guide.scrollIntoView({block:"nearest",behavior:"smooth"});};
for (const button of document.querySelectorAll("[data-go-view]")) button.onclick=()=>switchView(button.dataset.goView);
for (const id of ["product-filter","product-sort"]) $(id).addEventListener("change",renderProducts);
$("followup-filter").addEventListener("change",renderFollowups);
function focusCatalogSearch() {if(!workspace)return;switchView("catalog");$("product-search").focus();}
$("catalog-shortcut").onclick=focusCatalogSearch;
document.addEventListener("keydown",(event)=>{if((event.ctrlKey||event.metaKey)&&event.key.toLowerCase()==="k" && workspace && !$("product-compare").open){event.preventDefault();focusCatalogSearch();}});
for (const button of document.querySelectorAll("[data-scenario]")) button.onclick=()=>{
  const names=(workspace?.products||[]).filter((p)=>p.active).slice(0,2).map((p)=>p.name);
  const texts={
    budget:"Khách muốn tìm lựa chọn phù hợp trong ngân sách đang nhập. Cần kiểm tra nhu cầu, giá và tình trạng hàng trước khi chọn.",
    compare:names.length>1?"Khách đang cân nhắc "+names.join(" và ")+". Cần làm rõ nhu cầu, điểm khác nhau và điều còn thiếu trước khi chọn.":"Khách đang phân vân giữa các lựa chọn trong catalog. Cần làm rõ nhu cầu trước khi giới thiệu sản phẩm.",
    gift:"Khách muốn chọn một món quà. Chưa rõ người nhận dùng vào việc gì, ưu tiên và ngân sách. Hãy chuẩn bị những câu cần hỏi trước.",
    availability:"Khách hỏi "+(names[0]||"một sản phẩm trong cửa hàng")+" có giá bao nhiêu, hiện còn hàng không và cần xác nhận thêm thông tin gì?"
  };
  scenarioUndo={message:$("consult-message").value,inserted:texts[button.dataset.scenario]};
  $("consult-message").value=texts[button.dataset.scenario];storeInput($("consult-message"));
  $("scenario-undo").hidden=false;switchView("consult");$("consult-message").focus();
  notice("Đã điền tình huống mẫu để bạn chỉnh. Chưa gọi AI hoặc tạo phản hồi; có thể hoàn tác nội dung mẫu.");
};
$("scenario-undo").onclick=()=>{
  if(!scenarioUndo)return;
  if($("consult-message").value!==scenarioUndo.inserted){scenarioUndo=null;$("scenario-undo").hidden=true;notice("Bạn đã chỉnh thêm nội dung sau khi chọn mẫu. Nội dung hiện tại được giữ để tránh mất phần vừa viết.",true);return;}
  $("consult-message").value=scenarioUndo.message;storeInput($("consult-message"));scenarioUndo=null;$("scenario-undo").hidden=true;$("consult-message").focus();notice("Đã khôi phục nội dung trước khi chọn tình huống.");
};
(async () => {
  try {
    const active = read("sales.active", null);
    if (active && sessions.some((s) => s.id === active))
      await openWorkspace(active);
    else render();
  } catch (error) {
    $("sales-error").textContent = error.message;
    $("sales-error").hidden = false;
  }
})();
