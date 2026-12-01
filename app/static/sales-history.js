"use strict";
// History uses the current workspace's read permission; it never fills or submits an editor.
window.SalesHistory=(()=>{
 let scope=null,currentVersion=null,cursor=null;
 const at=value=>new Date(value).toLocaleString("vi-VN",{timeZone:"Asia/Ho_Chi_Minh"});
 const money=value=>value?.status==="known"?value.value.toLocaleString("vi-VN")+" VND":"Chưa rõ";
 const actions={create_shop:"Tạo cửa hàng",edit_shop_data:"Sửa dữ liệu",review_shop_data:"Duyệt dữ liệu",baseline_existing_state:"Mốc dữ liệu cũ",record_change:"Lưu dữ liệu"};
 function sync(session,version){
  const key=session?.id+":"+session?.token;
  if(scope===key&&currentVersion===version)return;
  scope=key;currentVersion=version;cursor=null;el("history-list").replaceChildren();el("history-view").hidden=true;el("history-more").hidden=true;
  el("history-status").textContent="Phiên bản hiện tại: "+version+". Chọn Tải lịch sử để xem các lần lưu.";
 }
 async function list(more=false){
  if(!active)throw Error("Chọn cửa hàng trước.");
  const result=await api("/api/sales/"+active.id+"/history?limit=10"+(more&&cursor?"&before_version="+cursor:""));
  if(!more)el("history-list").replaceChildren();
  for(const entry of result.entries){
   const item=node("li"),button=node("button","Xem phiên bản "+entry.version);button.type="button";button.dataset.historyVersion=entry.version;
   button.onclick=()=>act(()=>show(entry.version));
   item.append(button,node("span",at(entry.captured_at)+" · "+(actions[entry.metadata.kind]||"Lưu công việc")+(entry.metadata.actor?" · "+entry.metadata.actor:"")));
   el("history-list").append(item);
  }
  cursor=result.next_before_version;el("history-more").hidden=cursor===null;
  el("history-status").textContent=result.first_captured_version===null?"Chưa có phiên bản được lưu vào lịch sử. Dữ liệu hiện tại sẽ được ghi nhận khi có thay đổi tiếp theo.":"Đã ghi nhận từ phiên bản "+result.first_captured_version+". Các trạng thái cũ hơn mốc này chưa được lưu lại.";
 }
 async function show(version){
  const result=await api("/api/sales/"+active.id+"/history/"+version),wf=result.workspace.workflow,summary=el("history-summary");
  el("history-view").hidden=false;el("history-title").textContent="Phiên bản "+version+" · Chỉ đọc";
  summary.replaceChildren(node("p",result.workspace.name+" · "+at(result.captured_at)));
  el("history-json").textContent=JSON.stringify(result.workspace,null,2);
  if(!wf){summary.append(node("p","Dữ liệu phiên bản cũ trước khi chuyển sang workflow. Xem toàn bộ dữ liệu bên dưới để đối chiếu sản phẩm, khách và ghi chú nguồn gốc."));el("history-title").focus();return;}
  summary.append(node("p",wf.customers.length+" khách · "+wf.quotes.length+" báo giá · "+wf.orders.length+" đơn nháp"));
  const products=node("ul");
  for(const offer of wf.offers){const fact=wf.facts.find(f=>f.id===offer.product_id);products.append(node("li",(fact?.name||offer.product_id)+" · "+money(offer.price_vnd)+" · tồn "+(scalar(offer.stock)??"chưa rõ")));}
  summary.append(products);
  const sources=node("details");sources.append(node("summary","Nguồn tại phiên bản này ("+wf.sources.length+")"));
  for(const source of wf.sources)sources.append(node("p",source.id+" · "+source.locator));summary.append(sources);
  summary.append(node("p","Mã đối chiếu nội dung: "+result.document_hash));
  el("history-title").focus();
 }
 el("history-load").onclick=()=>act(()=>list());el("history-more").onclick=()=>act(()=>list(true));
 if(active&&view)sync(active,view.version);
 return {sync};
})();
