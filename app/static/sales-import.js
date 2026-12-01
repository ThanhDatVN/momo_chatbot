"use strict";
const el = id => document.getElementById(id);
let checked = null, identity = null, pending = false;
function status(message) { el("import-status").textContent = message; }
function random() { return Array.from(crypto.getRandomValues(new Uint8Array(24)), b => b.toString(16).padStart(2,"0")).join(""); }
try { identity = JSON.parse(sessionStorage.getItem("sales.import.identity")); } catch {}
async function request(url, body, token) {
  const headers = {"Content-Type":"application/json"};
  if(token) headers.Authorization = "Bearer " + token;
  const r = await fetch(url, {method:body === undefined ? "GET" : "POST", headers,
    body:body === undefined ? undefined : JSON.stringify(body)});
  const data = await r.json();
  if(!r.ok && !data.errors) throw Error(data.detail?.code || "Không thể thực hiện. Nội dung được giữ để thử lại.");
  return data;
}
async function act(fn) {
  if(pending) return;
  pending = true;
  el("import-json").readOnly = true; el("import-name").readOnly = true; el("import-file").disabled = true;
  for(const id of ["load-starter","preview-import","commit-import","another-import"]) el(id).disabled = true;
  try { await fn(); } catch(e) { status(e.message); }
  finally { pending = false; el("import-json").readOnly = false; el("import-name").readOnly = false; el("import-file").disabled = false;
    el("load-starter").disabled = false; el("preview-import").disabled = false;
    el("another-import").disabled = false; el("commit-import").disabled = !checked; }
}
function invalidate() { checked = null; el("commit-import").disabled = true; }
el("import-json").addEventListener("input", invalidate);
el("load-starter").onclick = () => act(async () => {
  const data = await request("/api/sales/imports/starter");
  el("import-json").value = JSON.stringify(data.bundle,null,2); invalidate();
  status("Đã nạp dữ liệu mẫu vào form. Chưa ghi workspace.");
});
el("import-file").onchange = () => act(async () => {
  const file = el("import-file").files[0]; if(!file) return;
  if(file.size > 2000000) throw Error("Gói dữ liệu vượt 2 MB.");
  el("import-json").value = await file.text(); invalidate(); status("Đã đọc file. Hãy xem trước.");
});
el("preview-import").onclick = () => act(async () => {
  invalidate();
  const snapshot = el("import-json").value;
  const result = await request("/api/sales/imports/preview", {bundle:JSON.parse(snapshot)});
  if(el("import-json").value !== snapshot) { status("Dữ liệu đã đổi. Hãy xem trước lại."); return; }
  const labels = {sources:"Nguồn dữ liệu",facts:"Hồ sơ sản phẩm và thiết bị",offers:"Giá và tồn hàng",
    policies:"Chính sách",shipping:"Vùng phí giao",promotions:"Ưu đãi",customers:"Khách giả lập",
    conversations:"Hội thoại",profiles:"Hồ sơ nhu cầu",quotes:"Báo giá",orders:"Đơn lịch sử",cases:"Ca hỗ trợ",tasks:"Việc cần làm"};
  el("import-preview").replaceChildren();
  if(result.valid) {
    for(const [key,count] of Object.entries(result.counts)) {
      const item=document.createElement("p");item.textContent=(labels[key] || key) + ": " + count;el("import-preview").append(item);
    }
  } else {
    const errors=document.createElement("pre");errors.textContent=result.errors.map(e => e.path + ": " + e.message).join("\n");
    el("import-preview").append(errors);
  }
  if(!result.valid) { status("Có lỗi theo trường. Chưa ghi dữ liệu."); return; }
  checked = result; el("import-details").textContent = JSON.stringify(result.bundle,null,2);
  status("Xem trước hợp lệ. Chưa ghi dữ liệu; các mục review vẫn chờ duyệt.");
});
el("commit-import").onclick = () => act(async () => {
  if(!checked) return;
  if(!identity) {
    identity = {key:random(),token:random()};
    sessionStorage.setItem("sales.import.identity",JSON.stringify(identity));
  }
  const result = await request("/api/sales/imports/" + identity.key,
    {bundle:checked.bundle,preview_digest:checked.digest,name:el("import-name").value},identity.token);
  if(!result.valid) throw Error(result.errors.map(e => e.path + ": " + e.message).join("\n"));
  const data = await request("/api/sales/" + result.workspace_id + "/workflow",undefined,identity.token);
  el("import-details").textContent = JSON.stringify(data.workflow,null,2);
  const table = document.createElement("table");
  const head = document.createElement("tr");
  for(const t of ["Sản phẩm demo","Giá VND","Có thể bán","Duyệt"]) { const th=document.createElement("th");th.textContent=t;head.append(th); }
  table.append(head);
  const facts = new Map(data.workflow.facts.map(f => [f.id,f]));
  for(const offer of data.workflow.offers) {
    const tr=document.createElement("tr");
    const reviewLabels={pending:"Chờ duyệt",approved:"Đã duyệt",rejected:"Đã từ chối"};
    for(const t of [facts.get(offer.product_id).name,offer.price_vnd.value ?? "Chưa biết",offer.stock.value ?? "Chưa biết",reviewLabels[offer.review.status]]) {
      const td=document.createElement("td");td.textContent=String(t);tr.append(td);
    } table.append(tr);
  }
  el("import-result").replaceChildren(table);
  const open=document.createElement("button");open.type="button";open.textContent="Tư vấn trong workspace này";
  open.onclick=()=>{const entry={id:result.workspace_id,token:identity.token,name:el("import-name").value};
    const sessions=JSON.parse(localStorage.getItem("sales.workflow.sessions")||"[]");if(!sessions.some(s=>s.id===entry.id))sessions.push(entry);
    localStorage.setItem("sales.workflow.sessions",JSON.stringify(sessions));localStorage.setItem("sales.workflow.active",JSON.stringify(entry));location.href="/sales-consult";};
  el("import-result").append(open);
  status(result.replayed ? "Đã trả lại cùng workspace; không nhập trùng." : "Đã tạo workspace demo riêng và đọc lại thành công.");
  el("another-import").hidden=false;
});
el("another-import").onclick = () => {
  identity=null; sessionStorage.removeItem("sales.import.identity"); invalidate();
  el("import-result").replaceChildren(); el("another-import").hidden=true;
  status("Sẵn sàng tạo demo khác. Các workspace đã nhập được giữ nguyên.");
};
