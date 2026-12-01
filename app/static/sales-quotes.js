"use strict";
// Quote state is scoped to the selected workspace/conversation, separate from legacy cart.
let liveQuote=null,quoteChoice=null,quoteForCID=null,quoteDirty=false;
const quoteStatus={ready_for_draft:"Sẵn sàng tạo đơn nháp",needs_clarification:"Cần bổ sung thông tin",blocked:"Chưa được tạo nháp",stale:"Báo giá cũ · cần kiểm tra lại"};
const quoteReasons={price_unknown:"Chưa có giá",shipping_unknown:"Chưa xác định phí giao",stock_unknown:"Chưa xác nhận tồn",insufficient_stock:"Không đủ tồn đã biết",hard_budget_exceeded:"Vượt ngân sách bắt buộc",budget_scope_unknown:"Chưa rõ phạm vi ngân sách",promotion_flag_unknown:"Chưa rõ điều kiện hội viên/đối tượng",promotion_input_unknown:"Thiếu dữ kiện áp voucher",rounding_unknown:"Chưa có quy tắc làm tròn",tax_mode_unknown:"Chưa rõ giá đã gồm thuế",other_charges_unknown:"Chưa rõ phí khác",tax_exclusive_unsupported:"Chưa hỗ trợ tính thuế ngoài giá",policy_review_required:"Policy chưa được duyệt; demo chỉ chạy khi chủ động chọn fixture",required_policy_missing:"Thiếu policy cần thiết",amount_overflow:"Tổng tiền vượt phạm vi hỗ trợ",compatibility_unknown:"Cần xác minh tương thích",hard_constraint_failed:"Vi phạm nhu cầu bắt buộc",selection_conflicts_needs:"Giỏ không còn khớp nhu cầu",quantity_mismatch:"Số lượng khác nhu cầu bắt buộc",offer_inactive:"Mã hàng đã ngừng bán",need_conflict:"Nhu cầu đang mâu thuẫn",quote_expired:"Báo giá đã hết hạn",inputs_changed_or_expired:"Dữ liệu đã đổi hoặc báo giá hết hạn",customer_stopped:"Khách đã yêu cầu dừng",hard_budget_unknown:"Chưa rõ ngân sách bắt buộc"};
const quoteFields={subtotal_vnd:"Tiền hàng",shipping_vnd:"Phí giao",discount_vnd:"Giảm trên tiền hàng",other_charges_vnd:"Phí khác",payable_vnd:"Tổng phải trả"};
Object.assign(quoteReasons,{hard_need_unknown:"Chưa xác nhận yêu cầu bắt buộc của khách",shipping_policy_changed:"Phí giao chưa gắn với policy đang có hiệu lực",stock_basis_unknown:"Chưa xác nhận đây là tồn có thể bán",shipping_zone_conflicts_profile:"Vùng giao khác nhu cầu khách",quantity_unknown:"Chưa rõ số lượng khách yêu cầu",need_profile_changed:"Khách đã sửa nhu cầu; cần xem lại báo giá",promotion_unsupported:"Voucher ngoài phạm vi hỗ trợ"});
quoteReasons.conversation_analysis_required="Có tin hoặc nhu cầu cũ chưa phân tích lại; cập nhật nhu cầu trước khi dùng báo giá";
function qmoney(value){return value===null||value===undefined?"Chưa xác định":new Intl.NumberFormat("vi-VN").format(value)+" ₫";}
function qkey(){return "sales.quote.current."+active.id+"."+detail.conversation.id;}
function quoteBase(){return base()+"/"+detail.conversation.id+"/quotes";}
function resetQuote(){liveQuote=null;quoteChoice=null;quoteForCID=null;quoteDirty=false;el("quote-workbench").hidden=true;el("quote-reviewed").checked=false;el("quote-comparison").replaceChildren();}
function quoteControls(){const pending=!!detail?.analysis_pending,usable=!pending&&liveQuote?.status==="ready_for_draft"&&!liveQuote.confirmed_order_id&&Date.now()<Date.parse(liveQuote.expires_at);
 const synthetic=wf?.shop.origin==="synthetic";el("quote-demo-tools").hidden=!synthetic;el("quote-demo-mutations").hidden=!synthetic;
 for(const button of document.querySelectorAll("[data-quote-choice]"))button.disabled=busy||!!detail?.recommendation?.stale;
 el("confirm-quote").disabled=busy||!usable||quoteDirty||!el("quote-reviewed").checked;
 el("quote-reviewed").disabled=busy||!usable||quoteDirty;
 el("create-quote").disabled=busy||pending||!quoteChoice||!!liveQuote;
 el("compare-quotes").disabled=busy||pending||!liveQuote||quoteDirty||!!liveQuote.confirmed_order_id;
 for(const id of ["revalidate-quote","revise-quote","demo-quote-price","demo-quote-stock"])el(id).disabled=busy||pending||!liveQuote||!!liveQuote.confirmed_order_id;
}
function quoteOptions(){el("quote-zone").replaceChildren();option(el("quote-zone"),"","Chưa biết vùng/phí");for(const zone of wf.shipping)option(el("quote-zone"),zone.id,display(zone.id)+" · "+qmoney(zone.fee_vnd.value));
 el("quote-promotion").replaceChildren();option(el("quote-promotion"),"","Không áp voucher (chọn rõ)");for(const p of wf.promotions)option(el("quote-promotion"),p.id,p.id==="promo_percent"?"Giảm phần trăm có trần":p.id==="promo_member"?"Voucher hội viên":p.id);}
function promotionConditions(promotion){
 el("quote-conditions").hidden=!promotion;
 const funding=el("quote-funding"),sources=promotion?.spec.funding_sources;
 if(sources&&funding.dataset.sources!==JSON.stringify(sources)){
  const previous=funding.value;funding.dataset.sources=JSON.stringify(sources);funding.replaceChildren();option(funding,"","Chưa biết");for(const source of sources)option(funding,source,({wallet:"Ví",bank:"Ngân hàng"}[source]||source));funding.value=sources.includes(previous)?previous:"";
 }
 const flags=promotion?.spec.required_flags||[];
 el("quote-member").closest("label").hidden=!flags.some(f=>f.key==="shop_member");
 const box=el("quote-extra-flags"),signature=JSON.stringify(flags);
 if(box.dataset.signature===signature)return;
 const previous=Object.fromEntries(Array.from(box.querySelectorAll("select")).map(n=>[n.dataset.flag,n.value]));
 box.dataset.signature=signature;box.replaceChildren();
 for(const flag of flags.filter(f=>f.key!=="shop_member")){
  const label=node("label",flag.description||flag.key),select=node("select");select.dataset.flag=flag.key;
  option(select,"","Chưa biết");option(select,"true","Đã xác nhận có");option(select,"false","Đã xác nhận không");select.value=previous[flag.key]||"";
  select.addEventListener("input",()=>{saveQuoteForm();promotionTerms();});label.append(select);box.append(label);
 }
}
function promotionTerms(){const selected=el("quote-promotion").value,p=liveQuote&&!quoteDirty&&liveQuote.promotion_id===selected?liveQuote.snapshot.promotion_snapshot:wf?.promotions.find(p=>p.id===selected);
 promotionConditions(p);
 if(!p){el("quote-promotion-terms").textContent="Không áp voucher; không tự bỏ voucher đang chưa rõ điều kiện.";return;}const s=p.spec;
 el("quote-promotion-terms").textContent="Cơ sở giảm: tiền hàng, không gồm ship. Tiền hàng "+(s.min_comparison==="gte"?"từ ":"trên ")+qmoney(s.min_amount_vnd)+"; "+(s.reward_kind==="fixed"?"giảm "+qmoney(s.fixed_amount_vnd):s.rate_bps/100+"%, trần "+qmoney(s.cap_vnd)+", làm tròn "+(s.rounding||"chưa rõ"))+". Kênh "+s.channel+", nguồn tiền "+s.funding_sources.join(", ")+", lượt trước giao dịch < "+s.max_uses+". "+(s.required_flags.length?"Cần: "+s.required_flags.map(f=>f.description||f.key).join(", ")+". ":"")+"Từ "+new Date(s.start_at).toLocaleString("vi-VN",{timeZone:"Asia/Saigon"})+" đến trước "+new Date(s.end_at_exclusive).toLocaleString("vi-VN",{timeZone:"Asia/Saigon"})+" (giờ Việt Nam).";}
function quoteInput(){const quantity=Number(el("quote-quantity").value),context={flags:{}};
 const promotion=wf?.promotions.find(p=>p.id===el("quote-promotion").value);
 if(promotion){
  if(el("quote-channel").value)context.channel=el("quote-channel").value;
  if(el("quote-funding").value)context.funding_source=el("quote-funding").value;
  if(el("quote-uses").value.trim()!=="")context.uses_before=Number(el("quote-uses").value);
  for(const flag of promotion.spec.required_flags){const control=flag.key==="shop_member"?el("quote-member"):Array.from(el("quote-extra-flags").querySelectorAll("select")).find(n=>n.dataset.flag===flag.key);if(control?.value!==""&&control)context.flags[flag.key]=control.value==="true";}
 }
 return {expected_version:detail.version,quantities:Object.fromEntries(quoteChoice.offer_ids.map(id=>[id,quantity])),
  shipping_zone_id:el("quote-zone").value||null,promotion_id:el("quote-promotion").value||null,context,
  allow_synthetic_fixture:wf?.shop.origin==="synthetic"&&el("quote-fixture-policy").checked};}
function saveQuoteForm(){if(!detail||!quoteChoice)return;quoteDirty=true;el("quote-reviewed").checked=false;
 store(qkey()+".form",{qid:liveQuote?.id||null,offers:quoteChoice.offer_ids,values:Object.fromEntries(["quote-quantity","quote-zone","quote-promotion","quote-channel","quote-funding","quote-uses","quote-member"].map(id=>[id,el(id).value])),flags:Object.fromEntries(Array.from(el("quote-extra-flags").querySelectorAll("select")).map(n=>[n.dataset.flag,n.value])),fixture:el("quote-fixture-policy").checked});quoteControls();}
function loadQuoteForm(){const form=read(qkey()+".form",null);if(!form||form.qid!==(liveQuote?.id||null)||JSON.stringify(form.offers)!==JSON.stringify(quoteChoice.offer_ids))return;
 el("quote-promotion").value=form.values["quote-promotion"]||"";quoteDirty=true;promotionTerms();
 for(const [id,value] of Object.entries(form.values))el(id).value=value;el("quote-fixture-policy").checked=form.fixture;quoteDirty=true;el("quote-reviewed").checked=false;promotionTerms();for(const n of el("quote-extra-flags").querySelectorAll("select"))n.value=form.flags?.[n.dataset.flag]??"";}
function fillQuote(q){const ctx=q.snapshot.context_snapshot.context;
 el("quote-quantity").value=q.lines[0].quantity;el("quote-zone").value=q.shipping_zone_id||"";el("quote-promotion").value=q.promotion_id||"";
 promotionTerms();
 if(q.promotion_id){el("quote-channel").value=ctx.channel||"";el("quote-funding").value=ctx.funding_source||"";el("quote-uses").value=ctx.uses_before??"";}
 el("quote-member").value=ctx.flags?.shop_member===undefined||ctx.flags?.shop_member===null?"":String(ctx.flags.shop_member);
 el("quote-fixture-policy").checked=q.allow_synthetic_fixture;promotionTerms();for(const n of el("quote-extra-flags").querySelectorAll("select"))n.value=ctx.flags?.[n.dataset.flag]===undefined?"":String(ctx.flags[n.dataset.flag]);}
function renderQuote(data){liveQuote=data.quote;quoteForCID=detail.conversation.id;
 el("quote-comparison").replaceChildren();
 detail.version=data.version;index.version=data.version;el("quote-workbench").hidden=false;el("quote-summary").replaceChildren();el("quote-diff").replaceChildren();el("quote-order").replaceChildren();
 const q=liveQuote;el("quote-summary").append(node("h3",quoteStatus[q.status]+" · Bản "+q.version),node("p","Có hiệu lực đến "+new Date(q.expires_at).toLocaleString("vi-VN",{timeZone:"Asia/Saigon"})),node("p",q.snapshot.policy_mode==="synthetic_fixture_not_human_reviewed"?"Policy giả lập · chưa human review":"Policy shop phải có nguồn và review phù hợp"));
 el("quote-summary").append(node("p",({eligible:"Đủ điều kiện voucher theo ngữ cảnh đã cung cấp.",ineligible:"Không đủ điều kiện voucher: mức giảm bằng 0, xem trace điều kiện.",indeterminate:"Điều kiện voucher chưa xác định; chưa chốt tổng.",not_selected:"Người bán đã chọn không áp voucher."}[q.snapshot.money.promotion_decision]||"Voucher ngoài phạm vi hỗ trợ.")));
 const terms=node("details");terms.append(node("summary","Đối chiếu điều kiện áp dụng"));for(const row of q.snapshot.money.calculation_trace.filter(r=>r.transaction_path)){const names={currency:"Đơn vị tiền",min_amount_vnd:"Ngưỡng tiền hàng",channel:"Kênh",funding_sources:"Nguồn tiền",max_uses:"Lượt đã dùng",start_at:"Bắt đầu",end_at_exclusive:"Kết thúc"};terms.append(node("p",(names[row.field_path]||(row.field_path.startsWith("required_flags.")?"Điều kiện đối tượng":"Điều kiện"))+": "+({true:"Đạt",false:"Không đạt",unknown:"Chưa rõ"}[row.result])+" · dữ kiện "+(row.observed_state==="present"?JSON.stringify(row.observed):"chưa biết")));}if(q.snapshot.money.calculation_trace.length)el("quote-summary").append(terms);
 const dl=node("dl",undefined,"quote-breakdown");for(const [field,label] of Object.entries(quoteFields)){dl.append(node("dt",label),node("dd",qmoney(q[field])));}el("quote-summary").append(dl);
 for(const reason of q.reasons)el("quote-summary").append(node("p",quoteReasons[reason]||reason,"unknown"));
 el("quote-summary").append(node("p",q.snapshot.prices_include_tax.status==="known"&&q.snapshot.prices_include_tax.value===true?"Giá hàng đã gồm thuế theo policy; không cộng thuế lần nữa.":"Thuế chưa được xác nhận trong phạm vi hỗ trợ; chưa có tổng cuối.","muted"));
 const lines=node("ul");for(const line of q.lines){const offer=q.snapshot.offer_snapshots.find(o=>o.id===line.offer_id),fact=q.snapshot.fact_snapshots.find(f=>f.id===offer.product_id);lines.append(node("li",fact.name+" × "+line.quantity+": "+qmoney(line.unit_price_vnd)+" / món · tồn "+(offer.stock.value??"chưa rõ")));}el("quote-summary").append(lines);
 for(const check of q.snapshot.constraint_checks)if(check.status!=="pass")el("quote-summary").append(node("p",(quoteReasons[check.reason]||check.reason)+(check.explanation?": "+check.explanation:"")));
 el("quote-summary").append(node("p","Đơn nháp chưa giữ tồn, chưa thanh toán hoặc gửi tin.","muted"));
 if(data.review_required&&data.previous_quote){el("quote-diff").append(node("h3","Trước / sau · cần xem lại"));for(const c of data.diff.changes){if(c.field in quoteFields)el("quote-diff").append(node("p",quoteFields[c.field]+": "+qmoney(c.before)+" → "+qmoney(c.after)));else{const titles={lines:"Giá/phiên bản dòng hàng",offer_snapshots:"Giá, tồn và dữ kiện shop",promotion_snapshot:"Voucher và điều kiện",shipping_snapshot:"Vùng và phí giao",context_snapshot:"Ngữ cảnh áp dụng",need_slots:"Nhu cầu khách",constraint_checks:"Kiểm tra nhu cầu",policy_versions:"Phiên bản policy",prices_include_tax:"Giá đã gồm thuế",other_charges:"Phí khác",status:"Trạng thái",reasons:"Lý do",policy_mode:"Phạm vi policy",expires_at:"Thời hạn"};const change=node("details");change.append(node("summary",(titles[c.field]||c.field)+" đã đổi"),node("pre","Trước: "+JSON.stringify(c.before,null,2)+"\nSau: "+JSON.stringify(c.after,null,2)));el("quote-diff").append(change);}}
 if(data.diff.payable_delta_vnd!==null)el("quote-diff").append(node("strong",data.diff.payable_delta_vnd===0?"Tổng không đổi; vẫn cần xem điều kiện mới.":data.diff.payable_delta_vnd>0?"Tổng tăng "+qmoney(data.diff.payable_delta_vnd):"Tổng giảm "+qmoney(-data.diff.payable_delta_vnd)));else el("quote-diff").append(node("strong","Chưa tính được chênh lệch tổng vì còn phần chưa xác định."));}
 if(data.order||q.confirmed_order_id){el("quote-order").append(node("strong","Đã tạo đơn nháp "+(data.order?.id||q.confirmed_order_id)),node("p","Một bản nháp, chưa giữ hàng hoặc thanh toán. Tổng snapshot: "+qmoney(data.order?.payable_vnd??q.payable_vnd)));}
 el("quote-sources").textContent=JSON.stringify(q.snapshot,null,2);el("quote-reviewed").checked=false;quoteDirty=false;fillQuote(q);store(qkey(),q.id);store(qkey()+".review",data.review_required&&data.previous_quote?{qid:q.id,previous_quote:data.previous_quote,diff:data.diff,review_required:true}:read(qkey()+".review",null));quoteControls();}
async function openQuote(choice){quoteChoice=choice;liveQuote=null;quoteForCID=detail.conversation.id;quoteDirty=false;el("quote-workbench").hidden=false;el("quote-selection").textContent=choice.names.join(" + ");
 el("quote-comparison").replaceChildren();
 quoteOptions();el("quote-quantity").value=detail.profile?.slots.quantity?.value||1;el("quote-zone").value=detail.profile?.slots.shipping_zone?.value||"";
 el("quote-promotion").value="";el("quote-channel").value="";el("quote-funding").value="";el("quote-uses").value="";el("quote-member").value="";el("quote-fixture-policy").checked=false;
 const scenario=active?.scenario;if(scenario?.conversation_id===detail.conversation.id){const preset=scenario.quote_preset;el("quote-zone").value=preset.shipping_zone_id||"";el("quote-promotion").value=preset.promotion_id||"";el("quote-channel").value=preset.context.channel||"";el("quote-funding").value=preset.context.funding_source||"";el("quote-uses").value=preset.context.uses_before??"";el("quote-member").value=preset.context.flags?.shop_member===undefined?"":String(preset.context.flags.shop_member);}
 for(const id of ["quote-summary","quote-diff","quote-order"])el(id).replaceChildren();promotionTerms();loadQuoteForm();saveQuoteForm();quoteControls();el("quote-workbench").scrollIntoView?.({block:"start"});}
async function restoreQuote(){if(!detail||!active)return;const qid=read(qkey(),null);if(!qid){const saved=read(qkey()+".form",null);const choice=detail.recommendation?.choices.find(c=>JSON.stringify(c.offer_ids)===JSON.stringify(saved?.offers));if(choice)await openQuote(choice);return;}const cid=detail.conversation.id;const data=await quoteRequest("/"+qid);
 if(detail?.conversation.id!==cid)return;quoteOptions();quoteChoice={offer_ids:data.quote.lines.map(l=>l.offer_id),names:data.quote.snapshot.fact_snapshots.filter(f=>f.entity_type==="product").map(f=>f.name)};
 el("quote-selection").textContent=quoteChoice.names.join(" + ");const review=read(qkey()+".review",{});renderQuote({...((review.qid===data.quote.id)?review:{}),...data});if(!liveQuote.confirmed_order_id)loadQuoteForm();quoteControls();}
async function quoteRequest(suffix,body){if(body!==undefined&&!suffix.endsWith("/confirm"))return durableQuote(suffix,body);return quoteFetch(suffix,body);}
async function quoteFetch(suffix,body){const response=await fetch(quoteBase()+suffix,{method:body===undefined?"GET":"POST",headers:{"Content-Type":"application/json",Authorization:"Bearer "+active.token},body:body===undefined?undefined:JSON.stringify(body)});const data=await response.json();
 if(!response.ok&&!data.quote){const code=data.detail?.code||data.code;throw userError(code,response.status);}return data;}
el("quote-reviewed").onchange=()=>quoteControls();
for(const control of el("quote-form").querySelectorAll("input,select"))control.addEventListener("input",()=>{saveQuoteForm();promotionTerms();});
el("quote-promotion").addEventListener("change",()=>{saveQuoteForm();promotionTerms();});
el("fill-demo-context").onclick=()=>{el("quote-channel").value="web";el("quote-funding").value="wallet";el("quote-uses").value="0";saveQuoteForm();message("Ngữ cảnh giả lập, không phải xác minh nguồn tiền/lượt thật của khách.");};
el("quote-form").onsubmit=e=>{e.preventDefault();act(async()=>{if(!quoteChoice||!detail||liveQuote)throw Error("Chọn phương án mới, hoặc lưu điều kiện thành bản mới.");const data=await quoteRequest("",{...quoteInput(),recommendation_id:detail.recommendation.id,choice_id:quoteChoice.id});localStorage.removeItem(qkey()+".form");renderQuote(data);message("Đã tính báo giá bằng code; hãy xem breakdown và điều kiện.");});};
el("revise-quote").onclick=()=>act(async()=>{if(!liveQuote)throw Error("Tính báo giá trước.");const data=await quoteRequest("/"+liveQuote.id+"/revise",quoteInput());localStorage.removeItem(qkey()+".form");renderQuote(data);message("Đã lưu phiên bản mới; cần xem và xác nhận lại.");});
el("revalidate-quote").onclick=()=>act(async()=>{if(quoteDirty)throw Error("Bạn đã đổi điều kiện; lưu thành bản mới trước.");const data=await quoteRequest("/"+liveQuote.id+"/revalidate",{expected_version:detail.version});renderQuote(data);message(data.review_required?"Dữ liệu đã đổi; xem trước/sau và xác nhận bản mới.":"Server đã kiểm tra lại dữ liệu hiện tại.");});
el("confirm-quote").onclick=()=>act(async()=>{if(!liveQuote||quoteDirty||!el("quote-reviewed").checked||liveQuote.status!=="ready_for_draft")throw Error("Cần xem lại một báo giá sẵn sàng trước khi xác nhận.");const key=qkey()+".confirm."+liveQuote.id;let pending=read(key,null);
 if(!pending){pending={quote_version:liveQuote.version,idempotency_key:uuid(),acknowledged_snapshot_hash:liveQuote.snapshot_hash};store(key,pending);}
 const data=await quoteRequest("/"+liveQuote.id+"/confirm",{...pending,expected_version:detail.version});
 if(data.quote){renderQuote(data);message("Chưa tạo nháp: dữ liệu đã đổi, cần xem và xác nhận báo giá mới.");}
 else{const current=await quoteRequest("/"+liveQuote.id);renderQuote(current);message(data.replayed?"Đã trả lại cùng đơn nháp; không tạo trùng.":"Đã tạo một đơn nháp. Chưa giữ hàng hoặc thanh toán.");}});
for(const [id,kind] of [["demo-quote-price","price"],["demo-quote-stock","stock"]])el(id).onclick=()=>act(async()=>{const data=await quoteRequest("/"+liveQuote.id+"/demo-event",{expected_version:detail.version,kind});detail.version=data.version;index.version=data.version;const current=await quoteRequest("/"+liveQuote.id);renderQuote(current);message("Đã thay đổi dữ liệu trong demo này. Kiểm tra lại để thấy trước/sau.");});
el("compare-quotes").onclick=()=>act(async()=>{if(!liveQuote||quoteDirty)throw Error("Lưu báo giá trước khi so giỏ.");const current=(await api("/api/sales/"+active.id+"/workflow")).workflow;
 const bySeries=new Map();for(const q of current.quotes.filter(q=>q.conversation_id===detail.conversation.id))bySeries.set(q.series_id||q.id,q);
 const selected=[liveQuote.id,...[...bySeries.values()].reverse().filter(q=>q.series_id!==liveQuote.series_id&&!q.confirmed_order_id).slice(0,2).map(q=>q.id)];
 if(selected.length<2)throw Error("Cần ít nhất hai giỏ riêng trong ca này. Chọn phương án khác và tính báo giá để so.");
 const data=await api(base()+"/"+detail.conversation.id+"/compare-quotes",{expected_version:detail.version,quote_ids:selected});
 const chosen=data.comparisons[0].quote;renderQuote({quote:chosen,version:data.version});el("quote-comparison").append(node("h3","So với giỏ đang chọn · "+qmoney(chosen.payable_vnd)));
 for(const row of data.comparisons.slice(1)){const q=row.quote,card=node("article",undefined,"choice");card.append(node("h3",q.snapshot.fact_snapshots.filter(f=>f.entity_type==="product").map(f=>f.name).join(" + ")));
 for(const [field,label] of Object.entries(quoteFields))card.append(node("p",label+": "+qmoney(q[field])));
 card.append(node("strong",!row.comparable?"Chưa đủ điều kiện so tổng: "+q.reasons.map(r=>quoteReasons[r]||r).join(", "):row.direction==="increase"?"Tổng tăng "+qmoney(row.payable_delta_vnd):row.direction==="decrease"?"Tổng giảm "+qmoney(-row.payable_delta_vnd):"Tổng không đổi"));
 const change=node("details");change.append(node("summary","Món, số lượng và điều kiện từng giỏ"),node("pre",JSON.stringify({lines:q.lines,needs:q.snapshot.need_slots,checks:q.snapshot.constraint_checks,promotion:q.snapshot.promotion_snapshot?.spec},null,2)));card.append(change);el("quote-comparison").append(card);}
 el("quote-comparison").append(node("p","Chỉ so các giỏ này; chưa là tối ưu toàn catalog. Cần xem lại từng báo giá trước khi tạo nháp."));message("Đã so bằng tổng phải trả sau kiểm tra lại ở server.");});
