"use strict";
window.SalesAI=(()=>{
 let availability=null,current=null,aiBusy=false,epoch=0,storageScope=null;
 const errors={local_ai_not_configured:"Server này chưa bật model AI local. Bạn vẫn có thể dùng quy tắc.",local_model_missing:"Ollama chưa có model đã chọn. Tải model rồi kiểm tra lại kết nối.",local_model_changed:"Model đang khác bản đã cấu hình. Người vận hành cần kiểm tra trước khi tiếp tục.",local_model_unavailable:"Chưa kết nối được Ollama. Mở Ollama rồi kiểm tra lại.",local_model_timeout:"Model trả lời quá thời gian chờ. Bạn có thể tiếp tục ca bằng quy tắc và thử nháp mới sau.",local_model_truncated:"AI chưa tạo xong nháp trong giới hạn trả lời. Thử nháp mới hoặc tiếp tục bằng quy tắc.",local_context_too_large:"Nội dung ca quá dài cho lần xử lý này. Ghi một tin ngắn, đầy đủ ý cần làm rõ rồi thử lại.",recovery_reconciliation_required:"Server phục hồi đang khóa model để chờ đối soát của người vận hành.",ai_invalid_response:"AI chưa trả được nháp đúng cấu trúc. Thử nháp mới; dữ liệu ca vẫn được giữ.",ai_invalid_suggestion_evidence:"Đề xuất AI chưa trỏ đúng câu nguồn. Nháp không được dùng; bạn có thể thử lại.",ai_unsupported_amount:"Nháp AI có mức tiền ngoài dữ kiện được cung cấp. Nháp bị chặn; kiểm tra nhu cầu và nguồn rồi thử lại.",ai_unsupported_action_claim:"Nháp AI chứa cam kết hoặc trạng thái giao dịch chưa được chứng minh. Nháp bị chặn.",stale_workspace_version:"Ca đã được cập nhật. Tải lại ca trước khi soạn nháp mới.",permission_denied:"Vai trò hiện tại không được tạo hoặc xác nhận nháp AI.",workspace_not_found:"Khóa đã hết hạn, bị thu hồi hoặc không mở được cửa hàng.",ai_request_expired:"Lần soạn nháp trước đã quá hạn. Tạo nháp mới để thử lại.",ai_request_identity_or_payload_conflict:"Lần soạn nháp này thuộc nội dung hoặc người thực hiện khác. Tải lại ca trước khi tạo nháp mới."};
 errors.ai_question_contract_mismatch="Nháp AI đã đổi câu hỏi cần làm rõ của ca. Nháp bị chặn; kiểm tra nhu cầu rồi thử lại.";
 errors.ai_money_requires_quote_workflow="AI không tự viết giá vào nháp giới thiệu hàng. Dùng thẻ nguồn và phần Báo giá để kiểm tra tiền.";
 errors.ai_numbers_require_quote_workflow="Nháp giới thiệu AI cần để số tiền và thông số tại thẻ nguồn. Kiểm tra nguồn và phần Báo giá trước khi dùng.";
 errors.ai_policy_suggestion_not_allowed="Câu hỏi chính sách cần đối chiếu nguồn và điều kiện; nháp có đề xuất nhu cầu ngoài phạm vi đã bị chặn.";
 errors.remote_model_unavailable="Dịch vụ AI đang khởi động hoặc chưa kết nối được. Bạn có thể tiếp tục bằng quy tắc rồi thử lại.";
 errors.remote_model_quota="AI đã chạm hạn mức miễn phí. Dữ liệu được giữ; bạn vẫn có thể tiếp tục ca bằng quy tắc.";
 errors.remote_model_failed="AI chưa hoàn tất lần xử lý này; có thể do hàng đợi hoặc hạn mức miễn phí. Bạn có thể thử lại sau.";
 errors.remote_model_timeout="AI đang chờ quá lâu. Dữ liệu ca được giữ; tiếp tục bằng quy tắc hoặc thử nháp mới sau.";
 errors.remote_model_changed="Phiên bản mô hình chưa khớp cấu hình. Người vận hành cần kiểm tra trước khi tiếp tục.";
 const alive=()=>typeof document!=="undefined"&&!!document?.getElementById("ai-status");
 const tell=text=>{if(alive())el("ai-status").textContent=text;};
 const route=(s,cid)=>"/api/sales/"+s.id+"/ai/assist/"+cid;
 async function request(path,session,body){
  const response=await fetch(path,{method:body===undefined?"GET":"POST",headers:{"Content-Type":"application/json",...(session?{Authorization:"Bearer "+session.token}:{})},body:body===undefined?undefined:JSON.stringify(body)});
  const result=await response.json();if(!response.ok){const code=result.detail?.code;const error=Error(errors[code]||(response.status===429?"Đã chạm giới hạn thao tác. Chờ một lúc rồi thử lại.":"Chưa lấy được nháp AI. Nội dung đang soạn được giữ."));error.code=code;error.status=response.status;throw error;}return result;
 }
 async function fingerprint(session,cid){const bytes=new TextEncoder().encode(session.token);const hash=await crypto.subtle.digest("SHA-256",bytes);return "sales.ai."+session.id+"."+cid+"."+Array.from(new Uint8Array(hash),v=>v.toString(16).padStart(2,"0")).join("").slice(0,24);}
 function controls(){
  if(!alive())return;
  el("ai-generate").disabled=busy||aiBusy||!availability?.ready||!active||!detail;
  el("ai-demo").disabled=busy||aiBusy||!availability?.ready;
  el("ai-load").disabled=busy||aiBusy||!active||!detail;
  el("ai-copy").disabled=busy||aiBusy||!current?.run||current.stale||!el("ai-reviewed").checked;
  for(const button of document.querySelectorAll('[data-ai-confirm]'))button.disabled=busy||aiBusy||!current?.run||current.stale;
  SalesWorkspace.applyAccess();
 }
 async function modelStatus(){
  try{availability=await request("/api/sales-ai/status");if(!alive())return;el("ai-model-status").textContent=availability.ready?(availability.model_result===false?"Test double · kiểm thử giao diện, không phải AI thật":availability.model+" · AI sẵn sàng · nháp cần người bán kiểm tra"):errors[availability.reason]||"AI chưa sẵn sàng. Bạn vẫn có thể dùng quy tắc.";}
  catch{availability={ready:false};if(alive())el("ai-model-status").textContent="Server này chưa có trạng thái AI. Mở demo AI mới để kiểm tra.";}controls();
 }
 function sourceText(card){
  const v=card.value;
  if(card.kind==="message")return v.text;
  if(card.kind==="policy")return v.text;
  if(card.kind==="device")return v.name;
  if(card.kind==="quote")return "Tổng phải trả: "+Number(v.payable_vnd).toLocaleString("vi-VN")+" VND\nTiền hàng: "+Number(v.subtotal_vnd).toLocaleString("vi-VN")+" VND · phí giao: "+Number(v.shipping_vnd).toLocaleString("vi-VN")+" VND\nBáo giá / đơn nháp, chưa là mua hàng hay thanh toán.";
  if(card.kind==="decision")return (states[v.state]||v.state)+(v.question?" · "+v.question.text:"")+(v.reasons?.length?" · "+v.reasons.join("; "):"");
  if(card.kind==="profile")return Object.entries(v).map(([k,s])=>(labels[k]||k)+": "+(s.status==="known"?display(s.value):"Chưa rõ / cần làm rõ")).join("\n");
  if(card.kind==="offer")return v.name+"\nGiá mỗi món: "+(v.price_vnd.status==="known"?Number(v.price_vnd.value).toLocaleString("vi-VN")+" VND":"chưa rõ")+" · chưa là tổng cuối\nTồn: "+(v.stock.status==="known"?v.stock.value:"chưa rõ")+" · "+(v.stock_basis==="sellable"?"có thể bán":"cần kiểm tra cơ sở tồn")+"\nDuyệt dữ liệu: "+(v.review.status==="approved"?"đã đánh dấu duyệt":"chưa duyệt");
  return Object.entries(v).map(([k,value])=>k+": "+(typeof value==="object"?JSON.stringify(value):value)).join("\n");
 }
 function policyReview(run){
  const box=el("ai-policy-review");box.replaceChildren();box.hidden=!run?.policy_review;if(box.hidden)return;
  box.append(node("h3","Đối chiếu chính sách · chưa kết luận áp dụng"),node("p","Trạng thái áp dụng: chưa được xác minh. Đối chiếu đầy đủ điều kiện và ngoại lệ trước khi xác nhận với khách."));
  const reasons={missing:"Chưa có nguồn chính sách cho mục này.",not_approved:"Có nguồn chưa được duyệt; không dùng làm chính sách đã xác nhận.",not_yet_effective:"Có nguồn chưa tới thời điểm hiệu lực.",expired:"Có nguồn đã hết hiệu lực.",empty_text:"Nguồn được duyệt chưa có nội dung để đối chiếu.",not_in_context:"Chưa đưa đủ nguyên văn nguồn vào lần này. Mở Dữ liệu để kiểm tra đầy đủ."};
  for(const item of run.policy_review.items){const article=node("article",undefined,"ai-policy-source");article.append(node("h4","Chính sách "+item.label),node("p",({available:"Có nguyên văn nguồn đã duyệt, đang hiệu lực.",incomplete:"Nguồn trong lần đối chiếu này chưa đầy đủ.",unavailable:"Chưa có nguồn đủ điều kiện để dùng trong lần này."}[item.availability])));
   if(item.multiple_active)article.append(node("p","Có nhiều nguồn cùng hiệu lực; cần kiểm tra phạm vi áp dụng của từng nguồn."));
   for(const reason of item.reasons)article.append(node("p",reasons[reason]||"Cần kiểm tra lại nguồn."));
   for(const cid of item.source_cards){const card=run.source_cards.find(c=>c.id===cid&&c.kind==="policy");if(!card)continue;const p=card.value;article.append(node("strong","Phiên bản "+p.version+" · nguồn đã duyệt"),node("blockquote",p.text),node("small","Từ: "+(p.effective_from?new Date(p.effective_from).toLocaleString("vi-VN"):"chưa ghi mốc bắt đầu")+" · Đến: "+(p.effective_to?new Date(p.effective_to).toLocaleString("vi-VN"):"chưa ghi mốc kết thúc")));
    for(const sid of [...new Set(card.source_ids)]){const source=run.sources.find(s=>s.id===sid);if(source)article.append(node("p",source.origin+" · "+source.locator));}}
   box.append(article);}
  const link=node("a","Mở Dữ liệu để kiểm tra nguồn chính sách");link.href="/sales-data";box.append(link);
 }
 function show(result){
  current=result;el("ai-result").hidden=!result?.run;el("ai-reviewed").checked=false;
  if(!result?.run){for(const id of ["ai-summary","ai-question","ai-sources","ai-suggestions"])el(id).replaceChildren();policyReview(null);el("ai-reply").value="";el("ai-stale").hidden=true;controls();return;}
  const run=result.run;el("ai-summary").textContent=run.summary;el("ai-question").textContent=run.next_question||"AI chưa đề xuất câu hỏi thêm. Đối chiếu nhu cầu và dữ kiện trong ca.";
  el("ai-origin").textContent=(run.model_result?"Tóm tắt từ model ":"Test double · không phải AI thật · ")+run.model+" · "+new Date(run.created_at).toLocaleString("vi-VN")+(run.origin==="synthetic"?" · dữ liệu mẫu giả lập":"")+(run.reply_basis==="clarification"?" · câu hỏi làm rõ do hệ thống xác định, AI tóm tắt nhu cầu":run.reply_basis==="stopped"?" · lời dừng tư vấn do hệ thống xác định":["policy_review","policy_unavailable"].includes(run.reply_basis)?" · đối chiếu chính sách từ nguồn, điều kiện áp dụng chưa xác minh":["quote_review","selection_review","data_review"].includes(run.reply_basis)?" · nháp theo dữ kiện/báo giá đã kiểm tra bằng code":"")+(run.omitted_records?" · một số bản ghi không được đưa vào ngữ cảnh":"");
  policyReview(run);
  el("ai-stale").hidden=!result.stale;el("ai-stale").textContent="Dữ liệu/nhu cầu đã đổi hoặc nháp đã quá hạn. Soạn nháp mới trước khi copy hoặc xác nhận đề xuất.";
  const local=storageScope?read(storageScope+".edit."+run.call.id,null):null;el("ai-reply").value=local?.text??run.reply;
  const box=el("ai-suggestions");box.replaceChildren();if(run.suggestions.length)box.append(node("h3","Đề xuất nhu cầu · chưa cập nhật hồ sơ"));
  for(const suggestion of run.suggestions){const article=node("article",undefined,"ai-suggestion");article.append(node("strong",(labels[suggestion.field]||suggestion.field)+": "+display(suggestion.value)),node("blockquote",suggestion.quote),node("p",suggestion.machine_supported?"Có câu nguồn để đối chiếu; vẫn cần bạn xác nhận.":"Chưa được kiểm chứng bằng quy tắc. Đọc cả câu gốc, nhất là phủ định và ngân sách, trước khi xác nhận."));const button=node("button","Mở form xác nhận nhu cầu");button.type="button";button.dataset.permission="sell";button.dataset.aiConfirm="";button.disabled=!!result.stale;
   button.onclick=()=>{if(current?.stale)return;el("correction-field").value=suggestion.field;el("correction-field").dispatchEvent(new Event("change"));el("correction-value").value=suggestion.value===null?"":String(suggestion.value);el("correction-status").value=suggestion.status==="known"?"known":"unknown";el("correction-constraint").value=suggestion.constraint;el("correction-note").value="";el("correction-form").closest("details").open=true;el("correction-note").focus();persist();tell("Đã mở form; chưa lưu thay đổi. Đối chiếu tin khách rồi điền lý do và chọn Lưu xác nhận của nhân viên.");};article.append(button);box.append(article);}
  const sources=el("ai-sources");sources.replaceChildren();for(const card of run.source_cards){const article=node("article",undefined,"ai-source");article.append(node("h3",card.label+(run.citations.includes(card.id)?" · nguồn cho nháp/tóm tắt":" · dữ kiện cung cấp")),node("blockquote",sourceText(card)));for(const sid of [...new Set(card.source_ids)]){const source=run.sources.find(s=>s.id===sid);if(source)article.append(node("small",source.origin+" · "+source.locator));}sources.append(article);}controls();
 }
 async function sync(){
  const sequence=++epoch;current=null;storageScope=null;show(null);
  if(!active||!detail){tell("Chọn một ca đã có tin khách để bắt đầu.");return;}
  const session={...active},cid=detail.conversation.id;const scope=await fingerprint(session,cid);if(sequence!==epoch||!alive())return;storageScope=scope;
  try{const result=await request(route(session,cid),session);if(sequence!==epoch||!alive())return;show(result);tell(result.run?"Nháp đã lưu. Kiểm tra lại nguồn trước khi dùng.":"Đã chọn ca. Bấm Tóm tắt và soạn nháp bằng AI.");}
  catch(e){if(sequence===epoch)tell(e.message);}controls();
 }
 async function generate(){
  if(aiBusy||!active||!detail)return;const session={...active},cid=detail.conversation.id,sequence=++epoch;
  aiBusy=true;el("ai-assistant").setAttribute("aria-busy","true");controls();tell("AI đang đọc ca và soạn nháp. Lần đầu có thể cần chờ nạp model; bạn vẫn có thể xử lý ca khác.");
  let scope;
  try{
   scope=await fingerprint(session,cid);let pending=read(scope+".pending",null);
   if(!pending){pending={expected_version:detail.version,idempotency_key:uuid()};store(scope+".pending",pending);}
   let result=await request(route(session,cid),session,pending);
   for(let i=0;result.state==="running"&&i<30;i++){await new Promise(resolve=>setTimeout(resolve,2000));result=await request("/api/sales/"+session.id+"/ai/requests/"+pending.idempotency_key,session);}
   if(result.state!=="running")localStorage.removeItem(scope+".pending");
   if(sequence!==epoch||!alive())return;
   if(result.state==="failed"){tell(errors[result.error]||"AI chưa tạo được nháp hợp lệ. Dữ liệu ca được giữ; bạn có thể thử nháp mới.");return;}
   if(result.state==="running"){tell("Nháp vẫn đang soạn. Có thể chuyển ca và kiểm tra lại sau; không cần tạo thao tác mới.");return;}
   storageScope=scope;show(result);tell(result.stale?"Nháp được lưu nhưng ca đã thay đổi. Soạn nháp mới trước khi dùng.":"Đã có nháp AI và nguồn đối chiếu. Đề xuất nhu cầu chưa được áp dụng vào hồ sơ.");el("ai-title").focus();
  }catch(e){if(scope&&[400,403,404,409,422].includes(e.status))localStorage.removeItem(scope+".pending");if(sequence===epoch)tell(e.message);}finally{aiBusy=false;if(alive())el("ai-assistant").removeAttribute("aria-busy");controls();}
 }
 el("ai-generate").onclick=generate;el("ai-check-model").onclick=modelStatus;el("ai-load").onclick=sync;
 el("ai-demo").onclick=async()=>{if(aiBusy||busy)return;const cid=await createNaturalAIDemo();if(cid&&detail?.conversation.id===cid){el("ai-assistant").scrollIntoView?.({block:"start"});await generate();}};
 el("ai-reply").addEventListener("input",()=>{el("ai-reviewed").checked=false;if(storageScope&&current?.run)store(storageScope+".edit."+current.run.call.id,{text:el("ai-reply").value});controls();});
 el("ai-reviewed").onchange=controls;
 el("ai-copy").onclick=async()=>{if(!current?.run||!el("ai-reviewed").checked||!active||!detail)return;const run=current.run,session={...active},cid=detail.conversation.id,sequence=epoch,reviewedText=el("ai-reply").value;
  try{const fresh=await request(route(session,cid),session);if(sequence!==epoch||!alive())return;if(fresh.stale||fresh.run?.call.id!==run.call.id){show(fresh);tell("Nháp hoặc dữ liệu đã thay đổi. Kiểm tra bản hiện tại trước khi copy.");return;}if(!el("ai-reviewed").checked||el("ai-reply").value!==reviewedText){tell("Nháp vừa được sửa hoặc bỏ xác nhận. Kiểm tra nội dung hiện tại trước khi copy.");return;}if(!navigator.clipboard?.writeText){el("ai-reply").focus();el("ai-reply").select();tell("Đã chọn nháp đã kiểm tra. Dùng Ctrl+C để copy; chưa gửi cho khách.");return;}await navigator.clipboard.writeText(reviewedText);tell("Đã copy nháp đã kiểm tra. Chưa gửi cho khách.");}catch(e){tell(e.message);}controls();};
 window.addEventListener("sales-case-changed",sync);modelStatus();sync();
 return {controls};
})();
