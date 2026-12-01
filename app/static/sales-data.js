"use strict";
const el=id=>document.getElementById(id),node=(tag,text)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;return n;};
const read=(key,fallback)=>{try{return JSON.parse(localStorage.getItem(key))??fallback;}catch{return fallback;}};
const save=(key,value)=>{try{localStorage.setItem(key,JSON.stringify(value));}catch{throw Error("Không lưu được trên trình duyệt. Giữ trang mở và sao chép dữ liệu đang soạn.");}};
const uuid=()=>"d_"+Array.from(crypto.getRandomValues(new Uint8Array(20)),v=>v.toString(16).padStart(2,"0")).join("");
const groups={shop:"Cửa hàng",facts:"Sản phẩm / thiết bị",offers:"Giá và tồn",policies:"Chính sách",shipping:"Phí giao",customers:"Khách",promotions:"Ưu đãi"};
const errors={stale_workspace_version:"Dữ liệu đã được thay đổi ở nơi khác. Tải lại, rồi xem trước lại phần đang soạn.",preview_changed:"Nội dung khác bản xem trước. Kiểm tra và xem trước lại.",review_data_changed:"Bản ghi đã đổi. Tải lại và đối chiếu nguồn trước khi duyệt.",workspace_not_found:"Không mở được cửa hàng bằng khóa đang lưu.",explicit_workflow_migration_required:"Workspace này cần chuyển sang luồng mới có bản sao.",only_shop_data_can_be_owner_reviewed:"Dữ liệu mẫu hoặc legacy giữ nguyên nguồn; không thể duyệt thành dữ liệu cửa hàng.",idempotency_payload_conflict:"Mã thao tác đã dùng cho nội dung khác. Tải lại dữ liệu trước khi thử tiếp.",invalid_shop_data:"Dữ liệu không hợp lệ hoặc vượt giới hạn. Kiểm tra mã liên kết và khoảng hiệu lực.",multiple_branches_require_offer_specific_editor:"Sản phẩm có nhiều chi nhánh; trình sửa này chỉ hỗ trợ một giá và tồn cho mỗi sản phẩm."};
Object.assign(errors,{
 revision_not_found:"Phiên bản này chưa được lưu. Tải lại danh sách lịch sử.",
 history_integrity_failed:"Không xác minh được lịch sử. Giữ nguyên dữ liệu và nhờ người vận hành kiểm tra bản sao.",
 live_sources_limit_300_requires_case_archival:"Dữ liệu đang tham chiếu quá nhiều nguồn. Cần lưu trữ hồ sơ cũ trước khi thêm nguồn; nội dung đang soạn được giữ.",
 live_record_source_limit_16:"Bản ghi cần quá nhiều nguồn hiện hành. Kiểm tra lại nguồn của từng trường trước khi lưu."
});
let sessions=read("sales.workflow.sessions",[]),active=read("sales.workflow.active",null),view=null,staged=null,busy=false;
const status=text=>el("data-status").textContent=text;
const draftKey=()=>"sales.data.draft."+active.id,previewKey=()=>"sales.data.preview."+active.id;
const base=()=>"/api/sales/"+active.id+"/data";
async function api(path,body,secret=active?.token){
 const response=await fetch(path,{method:body===undefined?"GET":"POST",headers:{"Content-Type":"application/json",...(secret?{Authorization:"Bearer "+secret}:{})},body:body===undefined?undefined:JSON.stringify(body)});
 const data=await response.json();if(!response.ok){if(response.status===429){const retry=Number(response.headers.get("Retry-After"));throw Error("Đã chạm giới hạn thao tác. Nội dung được giữ; "+(retry>0?"thử lại sau "+retry+" giây.":"chờ rồi thử lại."));}if(response.status===413)throw Error("Dữ liệu nhập vượt giới hạn máy chủ. Nội dung được giữ; chia thành các lô nhỏ hơn rồi xem trước lại.");if(response.status===408)throw Error("Đọc dữ liệu nhập quá thời gian chờ. Nội dung được giữ; kiểm tra kết nối rồi thử lại.");const code=data.detail?.code;const details=data.detail?.errors?.map(e=>e.path+": "+e.code).join("; ");throw Error((errors[code]||"Không lưu được dữ liệu. Kiểm tra các trường và thử lại.")+(details?" "+details:""));}return data;
}
async function act(fn){if(busy)return;busy=true;document.querySelectorAll("button,input,select,textarea").forEach(n=>n.disabled=true);
 try{await fn();}catch(e){status(e.message);}finally{busy=false;document.querySelectorAll("button,input,select,textarea").forEach(n=>n.disabled=false);el("commit-data").disabled=!staged;SalesWorkspace.applyAccess();}}
function option(select,id,name){const n=node("option",name);n.value=id;select.append(n);}
function sessionOptions(){const select=el("data-workspace");select.replaceChildren();option(select,"","Chọn cửa hàng");for(const s of sessions)option(select,s.id,s.name);select.value=active?.id||"";
 const old=el("legacy-workspace");old.replaceChildren();option(old,"","Chọn workspace phiên bản cũ");for(const s of read("sales.sessions",[]))option(old,s.id,s.name);}
function setActive(session){if(active?.id!==session?.id){draft();document.querySelectorAll("#data-content form").forEach(f=>f.reset());el("data-source").value="";staged=null;}active=session;save("sales.workflow.active",active);sessionOptions();}
function addSession(session){sessions=[...sessions.filter(s=>s.id!==session.id),session];save("sales.workflow.sessions",sessions);setActive(session);}
function draft(){if(!active)return;const fields={};document.querySelectorAll("#data-content input,#data-content textarea,#data-content select").forEach(n=>{if(n.id&&n.type!=="file"&&n.id!=="review-attestation")fields[n.id]=n.type==="checkbox"?n.checked:n.value;});save(draftKey(),fields);}
function restoreDraft(){if(!active)return;for(const [id,value] of Object.entries(read(draftKey(),{}))){const n=el(id);if(n){if(n.type==="checkbox")n.checked=value;else n.value=value;}}}
function clearPreview(){staged=null;el("data-preview").hidden=true;if(active)save(previewKey(),null);}
function showPreview(){
 el("data-preview").hidden=!staged;if(!staged)return;el("preview-changes").replaceChildren();
 for(const c of staged.preview.changes)el("preview-changes").append(node("p",(c.action==="create"?"Thêm ":"Sửa ")+groups[c.group]+" · "+c.id));
 const retention=staged.preview.retention;
 if(retention?.sources_moved_to_history)el("preview-changes").append(node("p",retention.sources_moved_to_history+" nguồn cũ chỉ còn trong lịch sử phiên bản; nguồn đang được hồ sơ sử dụng vẫn được giữ."));
 if(retention?.retired_recommendation_ids?.length)el("preview-changes").append(node("p","Lựa chọn tư vấn liên quan cần phân tích lại. Nội dung trước thay đổi được giữ trong lịch sử; báo giá và đơn nháp đã lưu giữ nguyên."));
 el("preview-json").textContent=JSON.stringify(staged.body.data,null,2);
}
async function refresh(){await SalesWorkspace.loadAccess(active);view=await api(base());el("data-content").hidden=false;el("create-panel").open=false;
 active.name=view.name;sessions=sessions.map(s=>s.id===active.id?active:s);save("sales.workflow.sessions",sessions);save("sales.workflow.active",active);sessionOptions();render();restoreDraft();
 staged=read(previewKey(),null);showPreview();window.SalesHistory?.sync(active,view.version);}
function scalar(v){return v?.status==="known"?v.value:null;}
function input(id,value){el(id).value=value??"";}
function attrs(fact){return Object.fromEntries(Object.entries(fact?.attributes||{}).map(([k,v])=>[k,scalar(v)]));}
function localDate(s){if(!s)return "";return new Date(new Date(s).getTime()+7*60*60*1000).toISOString().slice(0,16);}
function fill(group,row){
 let form;
 if(group==="facts"||group==="offers"){
  const fact=group==="facts"?row:view.workflow.facts.find(f=>f.id===row.product_id),a=attrs(fact);
  if(fact.entity_type==="device"){form="device-form";input("device-id",fact.id);input("device-name",fact.name);input("device-connector",a.connector);}
  else{form="product-form";const offer=view.workflow.offers.find(o=>o.product_id===fact.id);input("product-id",fact.id);input("product-name",fact.name);input("product-category",a.category||"accessory");input("product-price",scalar(offer?.price_vnd));input("product-stock",scalar(offer?.stock));input("product-basis",offer?.stock_basis||"unknown");el("product-active").checked=offer?.active??true;input("product-output",a.output_connector||a.connector_a);input("product-end",a.connector_b);input("product-device",a.fixture_device);}
 }else if(group==="customers"){form="customer-form";for(const f of ["id","name","phone","email"])input("customer-"+f,row[f]);input("customer-consent",scalar(row.can_contact));}
 else if(group==="policies"){form="policy-form";for(const f of ["id","topic","text"])input("policy-"+f,row[f]);input("policy-from",localDate(row.effective_from));input("policy-to",localDate(row.effective_to));}
 else if(group==="shipping"){form="shipping-form";input("shipping-id",row.id);input("shipping-policy",row.policy_id);input("shipping-fee",scalar(row.fee_vnd));}
 else if(group==="shop"){form="settings-form";input("settings-name",row.name);input("settings-tax",scalar(row.prices_include_tax));input("settings-fee",scalar(row.other_charges_vnd));}
 if(form){el(form).closest("details").open=true;el(form).querySelector("input,select,textarea").focus();clearPreview();draft();}
}
function render(){const wf=view.workflow;SalesWorkspace.show(active,wf.customers.find(c=>c.id===SalesWorkspace.context(active.id).customer)?.name);el("data-title").textContent=view.name;el("data-summary").textContent=`${wf.offers.length} sản phẩm đang quản lý · ${wf.customers.length} khách · ${wf.policies.length} chính sách · phiên bản ${view.version}`;
 const pending=view.review_targets.filter(t=>t.status!=="approved").length;const steps=[wf.offers.length?"Đã nhập sản phẩm":"Nhập sản phẩm, giá và tồn có nguồn",wf.customers.length?"Đã thêm khách hàng":"Thêm khách để bắt đầu hội thoại",["shipping","tax","stock","payment"].every(topic=>wf.policies.some(p=>p.topic===topic))?"Đã có bốn nhóm chính sách cốt lõi":"Bổ sung chính sách giao hàng, thuế, tồn kho, thanh toán",pending?`${pending} bản ghi còn cần đối chiếu / duyệt`:"Các bản ghi hiện tại đã được đánh dấu duyệt"];
 el("data-steps").replaceChildren(...steps.map(s=>node("li",s)));el("data-origin").textContent=wf.shop.origin==="shop"?"Dữ liệu do cửa hàng cung cấp. Báo giá chỉ sẵn sàng khi dữ kiện cần thiết và chính sách đã được kiểm tra, duyệt rõ ràng.":"Nguồn "+wf.shop.origin+": giữ nguyên phân loại ban đầu. Không tự chuyển dữ liệu mẫu / cũ thành dữ liệu cửa hàng đã duyệt.";
 input("settings-name",wf.shop.name);input("settings-tax",scalar(wf.shop.prices_include_tax));input("settings-fee",scalar(wf.shop.other_charges_vnd));el("review-attestation").checked=false;
 const records=el("data-records");records.replaceChildren();for(const target of view.review_targets){const row=target.group==="shop"?wf.shop:wf[target.group].find(r=>r.id===target.id),details=node("details"),summary=node("summary",groups[target.group]+" · "+(row.name||row.topic||row.id)+" · "+({pending:"Chờ duyệt",approved:"Đã duyệt",rejected:"Bị từ chối"}[row.review.status]));details.append(summary);
  if(target.group!=="promotions"){const b=node("button","Sửa bản ghi này");b.type="button";b.dataset.permission="data_edit";b.onclick=()=>fill(target.group,row);details.append(b);}
  if(target.group==="policies"){const policy=node("div");policy.className="policy-record";policy.append(node("h3","Nội dung chính sách"),node("p",row.text));const date=value=>value?new Date(value).toLocaleString("vi-VN",{timeZone:"Asia/Saigon"}):"Chưa xác định";policy.append(node("p","Bắt đầu: "+date(row.effective_from)+" · Kết thúc: "+date(row.effective_to)));details.append(policy);}
  const raw=node("details");raw.className="record-json";raw.append(node("summary","Chi tiết bản ghi"),node("pre",JSON.stringify(row,null,2)));details.append(raw);for(const sid of row.source_ids){const s=wf.sources.find(s=>s.id===sid);if(s)details.append(node("p","Nguồn: "+s.locator+" · "+(s.observed_at||"chưa rõ ngày")));}
  if(wf.shop.origin==="shop"&&row.origin==="shop"){const label=node("label"),check=node("input");check.type="checkbox";check.dataset.permission="data_review";check.dataset.reviewGroup=target.group;check.dataset.reviewId=target.id;label.append(check,document.createTextNode(" Đã đối chiếu bản ghi này"));details.append(label);}records.append(details);}
 el("review-form").hidden=wf.shop.origin!=="shop";
}
async function preview(data){draft();const response=await api(base()+"/preview",{expected_version:view.version,data});staged={preview:response,body:{expected_version:view.version,data:response.data,preview_digest:response.digest,idempotency_key:uuid()}};save(previewKey(),staged);showPreview();el("preview-title").focus();status("Đã kiểm tra. Xem nội dung thay đổi trước khi lưu.");}
function number(id){const v=el(id).value.trim();return v===""?null:Number(v);}
function bool(id){const v=el(id).value;return v===""?null:v==="true";}
function text(id){return el(id).value.trim();}
function fieldData(group,item){const source=text("data-source");if(!source)throw Error("Cần ghi nguồn cụ thể cho lần nhập / sửa này.");return {source,[group]:group==="shop"?item:[item]};}
function submit(id,fn){el(id).addEventListener("submit",e=>{e.preventDefault();act(fn);});}
submit("create-shop",async()=>{const payload={name:text("shop-name"),source:text("shop-source")};if(!payload.name||!payload.source)throw Error("Điền tên cửa hàng và nguồn khai báo.");let pending=read("sales.data.new-shop",null);if(!pending||JSON.stringify(pending.payload)!==JSON.stringify(payload)){pending={payload,key:uuid(),token:uuid()+uuid()};save("sales.data.new-shop",pending);}const result=await api("/api/sales/shops/"+pending.key,payload,pending.token);addSession({id:result.workspace_id,token:pending.token,name:payload.name});save("sales.data.new-shop",null);await refresh();status("Đã tạo cửa hàng trống. Bắt đầu bằng sản phẩm, khách và chính sách có nguồn.");});
submit("product-form",()=>{const id=text("product-id"),category=text("product-category"),attributes=attrs(view.workflow.facts.find(f=>f.id===id));Object.assign(attributes,{category});if(category==="charger")attributes.output_connector=text("product-output")||null;if(category==="cable")Object.assign(attributes,{connector_a:text("product-output")||null,connector_b:text("product-end")||null});if(category==="case")attributes.fixture_device=text("product-device")||null;return preview(fieldData("products",{id,name:text("product-name"),attributes,price_vnd:number("product-price"),stock:number("product-stock"),stock_basis:text("product-basis"),active:el("product-active").checked}));});
submit("device-form",()=>{const id=text("device-id");return preview(fieldData("devices",{id,name:text("device-name"),attributes:{...attrs(view.workflow.facts.find(f=>f.id===id)),connector:text("device-connector")||null}}));});
submit("customer-form",()=>preview(fieldData("customers",{id:text("customer-id"),name:text("customer-name"),phone:text("customer-phone")||null,email:text("customer-email")||null,can_contact:bool("customer-consent")})));
submit("settings-form",()=>preview(fieldData("shop",{name:text("settings-name"),prices_include_tax:bool("settings-tax"),other_charges_vnd:number("settings-fee")})));
submit("policy-form",()=>preview(fieldData("policies",{id:text("policy-id"),topic:text("policy-topic"),text:text("policy-text"),effective_from:text("policy-from")?text("policy-from")+":00+07:00":null,effective_to:text("policy-to")?text("policy-to")+":00+07:00":null})));
submit("shipping-form",()=>preview(fieldData("shipping",{id:text("shipping-id"),policy_id:text("shipping-policy"),fee_vnd:number("shipping-fee")})));
submit("json-form",()=>{let data;try{data=JSON.parse(el("json-data").value);}catch{throw Error("JSON chưa hợp lệ. Kiểm tra dấu ngoặc và dấu phẩy.");}return preview(data);});
el("commit-data").onclick=()=>act(async()=>{if(!staged)throw Error("Cần xem trước dữ liệu.");await api(base()+"/commit",staged.body);clearPreview();await refresh();status("Đã lưu. Bản ghi thay đổi đang chờ duyệt; báo giá liên quan cần được kiểm tra lại.");});
el("cancel-preview").onclick=()=>{clearPreview();status("Đã hủy bản xem trước; phần đang soạn vẫn được giữ.");};
submit("review-form",async()=>{if(!el("review-attestation").checked)throw Error("Cần xác nhận đã đối chiếu nguồn.");const targets=Array.from(document.querySelectorAll("[data-review-id]:checked")).map(n=>view.review_targets.find(t=>t.group===n.dataset.reviewGroup&&t.id===n.dataset.reviewId)).map(({group,id,digest})=>({group,id,digest}));if(!targets.length)throw Error("Mở và chọn bản ghi đã đối chiếu trước khi duyệt.");const payload={expected_version:view.version,targets,reviewer:text("reviewer-name"),checked_against_source:true};let pending=read("sales.data.review."+active.id,null);if(!pending||JSON.stringify(pending.payload)!==JSON.stringify(payload)){pending={payload,key:uuid()};save("sales.data.review."+active.id,pending);}await api(base()+"/review",{...payload,idempotency_key:pending.key});save("sales.data.review."+active.id,null);await refresh();status("Đã ghi nhận người kiểm tra và thời điểm duyệt cho các bản ghi đã chọn.");});
el("data-workspace").onchange=()=>act(async()=>{draft();setActive(sessions.find(s=>s.id===el("data-workspace").value)||null);view=null;staged=null;el("data-content").hidden=true;if(active)await refresh();else el("create-panel").open=true;status(active?"Đã chuyển cửa hàng.":"Chọn hoặc tạo một cửa hàng.");});
el("data-reload").onclick=()=>act(async()=>{if(!active)return;draft();await refresh();status("Đã tải lại dữ liệu. Phần đang soạn được giữ riêng trên trình duyệt.");});
el("data-export").onclick=()=>act(async()=>{if(!active)throw Error("Chọn cửa hàng trước.");const data=await api("/api/sales/"+active.id+"/export");const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:"application/json"}));const a=node("a");a.href=url;a.download="sales-workspace.json";a.click();URL.revokeObjectURL(url);status("Đã tải bản sao có dữ liệu khách riêng tư; cất ở nơi bạn kiểm soát.");});
el("migrate-legacy").onclick=()=>act(async()=>{const s=read("sales.sessions",[]).find(s=>s.id===el("legacy-workspace").value);if(!s)throw Error("Chọn workspace cũ cần chuyển.");const doc=await api("/api/sales/"+s.id,undefined,s.token);await api("/api/sales/"+s.id+"/workflow/migrate",{expected_version:doc.version},s.token);addSession(s);await refresh();status("Đã chuyển với bản sao trước chuyển đổi. Nguồn dữ liệu cũ được giữ nguyên.");});
el("json-template").onclick=()=>{input("json-data",JSON.stringify({format:"sales-shop-data-1",source:"",shop:{name:view.name,prices_include_tax:null,other_charges_vnd:null},products:[],devices:[],customers:[],policies:[],shipping:[]},null,2));draft();clearPreview();};
el("json-file").onchange=()=>act(async()=>{const file=el("json-file").files[0];if(!file)return;if(file.size>2_000_000)throw Error("File quá lớn; chia thành các lô dưới 2 MB.");input("json-data",await file.text());draft();clearPreview();status("Đã đọc file; chọn Kiểm tra và xem trước để tiếp tục.");});
document.querySelectorAll("#data-content input,#data-content select,#data-content textarea").forEach(n=>n.addEventListener("input",()=>{draft();if(!n.closest("#review-form"))clearPreview();}));
window.addEventListener("storage",event=>{if(event.key==="sales.workflow.active")status("Cửa hàng đang chọn ở tab khác vừa thay đổi. Tab này vẫn đang làm việc với "+(active?.name||"cửa hàng chưa chọn")+"; tải lại trang để đồng bộ.");});
document.querySelectorAll("header a[data-workspace-nav]").forEach(link=>link.addEventListener("click",draft));
window.addEventListener("pagehide",draft);
SalesWorkspace.show(active);
sessionOptions();act(async()=>{const pending=read("sales.data.new-shop",null);if(pending){input("shop-name",pending.payload.name);input("shop-source",pending.payload.source);}if(active)await refresh();else status(pending?"Có lần tạo cửa hàng chưa nhận được phản hồi. Bấm Tạo cửa hàng trống để khôi phục cùng thao tác.":"Tạo cửa hàng trống hoặc chọn workspace đã lưu để bắt đầu.");});
