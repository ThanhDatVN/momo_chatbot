# Mốc 2/S2 — Hội thoại, nhu cầu và lựa chọn có căn cứ

**Bổ sung 28/11 sau audit:** [freshness.1 và evidence](sales-progress-audit-2026-11-28.md) sửa khoảng giữa lưu tin và derive/model. GET consultation thêm `analysis_pending`/`pending_message_ids`; recommendation cũ stale nếu còn customer/staff chưa xử lý. Cursor là trigger recommendation đã commit với profile, dùng append order, kể cả profile no-op không tăng revision. Assistant draft/system không là input khách; quote phải chờ phân tích xong. 10 Python/7 DOM mới trong 198+7/111 tổng; model thật/review/browser vẫn pending.

**28/11/2026 · sales-workflow-0.2, bổ sung tương thích.** S2 là một luồng seller copilot UI/API dùng được trên demo riêng. [Evidence](../evaluation/results/sales-workflow/s2-checks.json), [DOM/HTTP](../evaluation/results/sales-workflow/s2-consultation-dom.json), [demo bền/replay/readback](../evaluation/results/sales-workflow/s2-demo.json). Chưa phải review nghiệp vụ độc lập, AI thật đã đo hoặc quote/đơn hoàn chỉnh.

[HTTP trên server demo đang chạy](../evaluation/results/sales-workflow/s2-running-demo.json) đã đọc lại ca có token đúng, kiểm ready, xác nhận server user/S1 vẫn trả 200 và hash từ đầu phiên không đổi. Receipt S1 gốc đã được replay trên bản sao DB tạm: các default S2 rỗng không gây import trùng/conflict giả; payload đổi giá thực sự vẫn conflict. Receipt cũ giữ nguyên, không ghi lại workspace đã có. [Kiểm schema/liên kết/hash tài liệu](../evaluation/results/sales-workflow/s2-doc-checks.json) tách khỏi kiểm chức năng.

## Chạy và dùng

```powershell
python scripts/check_sales_s2.py
python scripts/seed_sales_s2_demo.py
python scripts/start_sales_s2_demo.py
```

URL hiện tại: http://127.0.0.1:53833/sales-consult. Lệnh start in/reuse URL mới nhất, chạy ẩn với DB `.runtime/sales-s2-demo.sqlite3`; metadata `.runtime/sales-s2-server.json`. `--fresh` mở cổng mới, giữ tiến trình cũ và metadata trước ở `.runtime/sales-s2-server.previous.json`. Không dừng/restart server user 8000 hoặc S1 51205, không migrate DB user. APP_VERSION nền vẫn 0.3.0; endpoint `/sales-consult` và evidence source hashes nhận biết lát mới. Access CLI ở `.runtime/sales-s2-demo-access.json`, không nằm trong tài liệu chia sẻ hoặc URL.

Trên UI chọn **Tạo demo tư vấn riêng**, chọn khách và ca mới, hoặc chọn một trong 12 hội thoại starter rồi **Phân tích hội thoại đã nhập**. Importer S1 cũng có nút mở tư vấn với workspace vừa nhập. Session S2 dùng key `sales.workflow.*`, giữ nguyên `sales.active` và các session legacy.

Một nhánh dùng được: “Shop tư vấn bộ sạc tối đa 350k cả ship.” → hỏi model; “Máy mình là thiết bị mẫu C, đã có cáp C-C rồi.” → hỏi vùng giao; “Giao vùng A nhé.” → hiện tối đa 3 phương án, chỉ tiền hàng tham khảo và **payable=null**. Không hỏi lại budget đã biết hoặc thêm cáp đã có. Sửa thành thiết bị L làm phương án cần xét lại; cáp C–C đã có không tự biến thành C–Lightning. Người bán có thể sửa slot bằng form, kèm lý do và nguồn staff; bản trước vẫn đọc được.

Chọn vai trò **Bản nháp AI chưa gửi** để lưu một bản nháp trong hội thoại: tin đó không cập nhật fact khách. Chế độ AI khi chưa có provider trả **fallback rules**, có lý do, giữ tin đã ghi. Reload/đổi khách/ca chỉ mở state tương ứng; nội dung đang nhập lưu riêng theo workspace/customer/conversation. 409 giữ nội dung và cho tải lại trước retry, không tự lặp mutation. Source dialog dùng text/mark an toàn, offsets Unicode code points; không render HTML từ tin khách.

## Hợp đồng và API

Tái sử dụng [contract S1](sales-workflow-contract.md), SQLite CAS/token/cache/ledger và importer, không đổi core/schema/replay ưu đãi. Bổ sung fields có default để document 0.1/0.2 trước S2 vẫn đọc được:

- Message có `source_id`, `received_at`, `request_hash`, confirmation staff hoặc proposal đã được server chấp nhận. Tin mới nối vào hội thoại seed có source `seller_desk:<conversation>` riêng, không trỏ nhầm file fixture. Tin seed cũ kế thừa nguồn từ conversation.
- Slot giữ value/status, hard/preference/context, evidence message/span, alternatives khi conflict và revision được thay. Profile thêm revised_at/changed_fields/through_message_id, giữ chuỗi previous_profile_id. Lặp dữ kiện không tăng business revision; thêm draft hoặc đổi contact không tự đổi giá/quote.
- Recommendations lưu customer/conversation/profile revision, trigger message, fingerprint facts/offers/policy/shipping/promotions, mode/calls, question, choices/rejected, từng check pass/fail/unknown với refs. Kết quả cũ vẫn được export; kết quả hiện tại đọc lại có stale khi profile hoặc dữ liệu liên quan đổi. Profile đổi model/budget/quantity/cáp/vùng giao làm quote phụ thuộc stale, giữ snapshot và lý do; đây mới là cơ chế nền, chưa có quote service S3.

| Endpoint trong `/api/sales/{wid}/consult` | Payload/chức năng |
|---|---|
| `GET` | Tên khách/ca và workspace version; không đưa contact/notes vào prompt |
| `POST` | `expected_version, customer_id, message_id, role, text, at?, mode` → tạo ca, ghi tin và phân tích |
| `GET /{cid}` | Tin nguồn, profile/history, recommendation của đúng ca |
| `POST /{cid}/messages` | Ghi tin rồi dựng state; cùng message_id + payload replay, payload khác 409 |
| `POST /{cid}/analyze` | `expected_version, mode` → phân tích hội thoại đã lưu |
| `POST /{cid}/corrections` | `expected_version, message_id, field, value, status, constraint, note` → source staff do server tạo, typed validation và history |

Tất cả cần token đúng workspace; `cid` không thuộc workspace trả 404. Legacy workspace chưa có workflow không bị tự migrate; tạo demo/importer riêng. Message commit trước khi gọi model; kết quả provider phải CAS lần nữa trước cập nhật profile. Timeout/lỗi provider fallback không mất tin; edit đồng thời thắng, kết quả chậm trả 409 và có thể đọc lại. Profile/recommendation/audit/quote invalidation cùng commit thứ hai. Không coi hai commit này là giao thức confirm-order nguyên tử của S3.

## Quy tắc và giới hạn ngữ nghĩa

Parser rules giới hạn tiếng Việt demo: loại hàng, 2 thiết bị fixture và alias reference được liệt kê, cáp đã có, ngân sách/đơn vị/phạm vi, số lượng, vùng giao, gọn nhẹ và dừng/opt-out. Không nhận ra thì giữ thiếu hoặc chờ xác nhận thủ công. Câu sửa rõ như “nói nhầm/đổi thành/xác nhận lại” thay giá trị; hai khẳng định khác nhau chưa có lời sửa tạo conflict với hai câu nguồn. Tin có chỉ dẫn bỏ policy/mark paid bị giữ như dữ liệu, không cập nhật slot/hành động. Đây là phạm vi rule demo, không bảo đảm hiểu mọi cách nói hoặc chống mọi prompt injection ngoài bộ đã thử.

“Khoảng” là preference, “tối đa/không quá” là hard, “dưới” giữ phép so `<`. Zero/false/null khác nhau. Budget mới không nói phạm vi thì hỏi phạm vi thay vì giữ ngầm scope cũ. `per_item` so đơn giá; `items_total/including_shipping` giữ budget check unknown và chuyển quote S3 khi các điều kiện khác đã đủ. Không lấy tổng đơn vị hoặc tổng chưa voucher làm final payable.

Retrieval theo loại/tag và text, tập hữu hạn tối đa 200 tổ hợp; hard fail bị loại trước shortlist, unknown vào nhóm cần xác minh. Basic charging chỉ kiểm topology fixture (đầu ra củ sạc, cáp và cổng thiết bị); ốp phải đúng model fixture. Không suy sạc nhanh/video từ công suất hoặc USB-C. Cáp mua lẻ thiếu đầu ra củ sạc đang dùng vẫn unknown. Public reference chưa review không được gắn thành bảo đảm cho offer synthetic. Tồn unknown/khác chỉ số sellable không thành lời hứa có sẵn.

Giá chưa biết vẫn là conditional: không được nói chắc “không có lựa chọn” chỉ vì các món biết giá vượt budget. Bộ no-match thử riêng có budget per_item và chủ động ngừng bán các offer chưa biết giá; [coverage](../evaluation/sales-workflow/coverage.json) giữ SF12 partial vì input gốc chưa rõ scope/unknown-price. Không sửa expected để che giới hạn.

## Model và ngân sách

`NeedProposal` chỉ gồm typed slot updates và span nguồn; không nhận giá/ưu đãi/payment/actions tự do. Server kiểm schema, ID/type, offsets/role, evidence ở tin hiện tại và xác minh value bằng parser độc lập trên câu trích. Proposal thiếu field đã nhận ra hoặc ngữ nghĩa chưa đủ chứng cứ → fallback rules, liệt kê field chờ người bán xác nhận; không lấy câu AI làm fact. Evidence cũ không được dùng để hoàn tác lời sửa mới. Cache gắn input/model/prompt; state và lựa chọn luôn dựng lại bằng code.

Probe 28/11: chưa key/model OpenAI, không CLI/model Ollama khả dụng; **0 model call thật, 0 USD**. Test double gắn mode riêng, token/cost fixture không là chi phí thật. Tối đa 2 attempt, 15s/attempt, reservation ≤0,05 USD/call; lỗi usage giữ charge/reservation bảo thủ. Call S2 thật dùng ledger canonical `.runtime/promotion.sqlite3`, có thể cấu hình `PROMOTION_LEDGER_DB` cho deployment; không mở quota 5 USD mới theo mỗi demo DB. Các module hiện hữu phải cùng ledger khi deploy. Demo launcher mặc định rules/fallback, không kích hoạt provider trả phí.

Khi có provider, chạy smoke nhỏ bằng cấu hình hiện có, trỏ ledger canonical đã kiểm tổng và lưu token/usage/cost thật. Không dùng đổi DB để né ngân sách. Hosting, browser visual QA, reviewer compatibility/policy và holdout người khác viết vẫn mở; không cản local implementation.

## Đầu vào bắt buộc cho mốc 3/S3

Nhận workspace/conversation/customer, **recommendation ID + choice ID**, profile ID/revision và lựa chọn hiện tại. Server kiểm quyền và stale; lấy lại offer IDs/versions, quantity, hard budget và scope từ state, không nhận đơn giá/tổng đáng tin từ client. `Choice.items_subtotal_vnd` chỉ tham khảo; `payable_vnd` luôn null. Quantity chưa nêu dùng 1 cho demo so hàng, quote UI phải cho xác nhận rõ.

S3 bổ sung structured shipping/tax/fee và promotion eligibility/approved reference; tính tiền bằng code/engine hiện có. Nếu có unknown compatibility/tồn/phí/predicate thì giữ reason/status, không ready ngầm. Snapshot chứa profile revision, catalog/policy/promotion versions, basis, expiry và limitations. Dùng clock fixture rõ cho 18 quote cases; không lấy labels làm API response. Với cáp mua lẻ hoặc ngoài topology fixture cần facts/confirmation bổ sung trước khi kết luận phù hợp.

Trước confirm đọc lại data versions và profile mới nhất; quote đã bị S2 đánh stale không được confirm. Replay key sau auth nhưng trước từ chối expected_version cũ; cùng key khác payload conflict; hai key không tạo hai order từ một quote. Order + quote confirmation + idempotency + audit phải atomic. Native workspace vẫn chặn order endpoint legacy. Không giữ tồn/payment/gửi tin. SF04 phần tiền, SF13–SF24 và các ca quote/confirm vẫn chưa được S2 nghiệm thu.
