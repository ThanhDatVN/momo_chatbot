# S3 · Báo giá, kiểm tra lại và xác nhận đơn nháp

**Bổ sung 28/11 sau audit:** [freshness.1 và report](sales-progress-audit-2026-11-28.md) chặn quote/confirm bằng `409 conversation_analysis_required` nếu tin customer/staff đã lưu chưa derive. GET quote cũ hiện stale/lý do; UI giữ draft, đọc lại ca và dẫn tới Chuẩn bị tư vấn. Gate atomic sau auth/replay đã commit, trước version check cho thao tác mới để trả đúng cách khắc phục; receipt/snapshot đơn cũ không đổi. No-op analysis phục hồi quote cũ khi dữ kiện kinh doanh không thay đổi. Không schema migration; 198+7 test/111 DOM, restart/replay qua; cổng review/model/browser/online giữ mở.

**28/11/2026 · S3 TECHNICAL_DONE_REVIEW_BROWSER_PENDING.** Luồng `/sales-consult` đi từ lựa chọn S2 tới báo giá bằng code, phiên bản/diff, kiểm tra lại và xác nhận nháp nguyên tử. [Evidence tổng hợp](../evaluation/results/sales-workflow/s3-checks.json), [18 ca Decimal service/API](../evaluation/results/sales-workflow/s3-quote-cases.json), [DOM/HTTP](../evaluation/results/sales-workflow/s3-quotes-dom.json), [restart tiến trình HTTP](../evaluation/results/sales-workflow/s3-http-restart.json), [demo lưu bền](../evaluation/results/sales-workflow/s3-demo.json).

## Cách demo

URL đã mở và kiểm tra local: http://127.0.0.1:61484/sales-consult. Script dưới đây trả URL hiện hành nếu cần mở lại.

```powershell
python scripts/start_sales_s3_demo.py
```

Mở URL được in ra, đường dẫn `/sales-consult`. Bấm **Tạo demo báo giá** để tạo workspace synthetic mới, giữ nguyên demo và session cũ. Hội thoại thực sự đi qua S2 rules, không đọc labels hoặc trả kết quả dựng sẵn. Chọn **Sạc mẫu C20 A + Cáp mẫu C–C**, rồi:

1. Chọn vùng A và voucher phần trăm; bấm **Điền ngữ cảnh giả lập: web, ví, 0 lượt**. Chủ động đánh dấu dùng policy synthetic cho demo kỹ thuật. Đây không phải human approval hoặc xác minh nguồn tiền/lượt thật.
2. Bấm **Tính báo giá mới**: hàng 330.000đ, ship 20.000đ, giảm 30.000đ, phí khác 0 theo policy, tổng 320.000đ. Mở đối chiếu điều kiện, nguồn và snapshot. Chưa tick đã xem thì chưa confirm được.
3. Bấm **Demo: tăng giá 10.000đ**, rồi **Kiểm tra lại ở server**: trước 320.000đ, sau 330.000đ, tăng 10.000đ. Mỗi bản mới bỏ đánh dấu đã xem. Server cũng tự thực hiện kiểm tra này ngay trong confirm, dù client bỏ qua nút kiểm tra lại.
4. Xem bản mới, tick đã xem rồi xác nhận: một `quote_draft`, chưa giữ tồn/thanh toán/gửi tin. Tải lại vẫn có đơn và snapshot. Retry mất phản hồi dùng cùng key đã lưu ở trình duyệt.
5. Dùng workspace demo khác để thử thiếu vùng giao, voucher hội viên chưa có predicate, sửa ngân sách hoặc demo hết hàng. Confirm bị chặn cùng lý do; không biến missing thành 0. Nếu A hết hàng, **Phân tích hội thoại đã nhập**, chọn B + C–C và tính quote mới 300.000đ trong fixture gốc.
6. Theo yêu cầu khách, tạo ít nhất hai giỏ riêng trong cùng ca rồi mở **So giỏ theo tổng phải trả**. So tối đa ba quote, kiểm tra lại server, ghi tổng tăng/giảm. Chỉ so các giỏ đã chọn; không tự thêm món hoặc gọi là tối ưu toàn catalog.

Coupon fixture có cửa sổ 27/11 tới trước 04/12/2026 giờ Việt Nam. Qua cửa sổ đó engine phải trả không đủ điều kiện, không cố giữ tổng demo cũ. Bộ 18 ca nghiệm thu dùng clock fixture ghi trong từng input, không đổi clock server user.

```powershell
python scripts/check_sales_s3.py
python scripts/update_sales_s3_coverage.py
python scripts/seed_sales_s3_demo.py
```

Acceptance dùng DB/cổng tạm rồi đóng đúng tiến trình nó tạo. Seed dùng DB `.runtime/sales-s3-demo.sqlite3`; access CLI `.runtime/sales-s3-demo-access.json` riêng tư, không đưa vào evidence. Server metadata `.runtime/sales-s3-server.json`. `--fresh` mở cổng mới và giữ tiến trình cũ; server user 8000 và S1/S2 không restart/migrate/reset. Session browser tạo bằng nút demo riêng; seed CLI không tự cấp token qua URL.

## Số tiền và điều kiện

`quote_math.py` dùng integer VND; `subtotal = sum(unit_price * quantity)`; `payable = subtotal - discount + shipping + other_charges`. Mỗi quantity là số nguyên 1–999, tối đa 30 dòng; các khoản và tổng không vượt `MAX_MONEY=1.000.000.000.000`. Giá/tồn lấy từ offer phía server; client chỉ gửi ID, số lượng và ngữ cảnh, không nhận giá hoặc tổng do client tính.

Adapter gọi thẳng engine ưu đãi **không sửa đổi** với reference `PromotionSpec` và transaction amount = **tiền hàng trước giảm, không gồm ship/phí khác**. Một voucher shop, fixed hoặc percentage có cap/rounding, giảm không vượt tiền hàng. Policy/reference/basis ngoài miền bị schema/service chặn; không stacking, cashback, campaign MoMo hoặc voucher theo SKU. Trace giữ decision, điều kiện thiếu và giá trị policy; key `expected` của engine được đổi tên `policy_value` ở adapter để tách khỏi evaluation labels.

Giá phải được xác nhận đã gồm thuế; không cộng thuế lần nữa. Thuế ngoài giá giữ `blocked`/tổng null. Phí khác chỉ 0 khi shop khai rõ 0. Shipping/predicate/rounding/giá chưa biết giữ null, `needs_clarification`; có thể biết tiền hàng nhưng chưa biết tổng phải trả. Voucher không đủ điều kiện là giảm 0 có lý do; voucher chưa rõ điều kiện là giảm null. Muốn bỏ voucher phải chọn rõ không áp và lưu thành bản mới.

Shop thật yêu cầu review trên shop, offers, relevant facts, shipping, policies và promotion được dùng. Importer hiện chỉ hỗ trợ demo synthetic; execution fixture cần lựa chọn rõ từ người bán, không sửa review pending thành approved. Không có dữ liệu shop thật hoặc human review trong mốc này.

## Snapshot và ràng buộc nhu cầu

Quote giữ `ready_for_draft/needs_clarification/blocked/stale`, ID/series/version, created/expiry (10 phút), profile revision, offer/policy/promotion/shipping/context versions, fingerprint nghiệp vụ, immutable snapshot/hash. Facts và thiết lập shop chưa có numeric revision được bảo vệ bằng content fingerprint và snapshot. Đổi task hoặc quyền liên hệ riêng không làm quote mất hiệu lực; đổi nhu cầu phụ thuộc, offer, fact, policy, phí, voucher hoặc ngữ cảnh phải xem lại.

Revalidation đọc dữ liệu mới trong server: kiểm quantity/tồn sellable/active, hard budget theo scope và `<`/`<=`, compatibility và topology S2, món đã có, unknown/conflict, khách dừng, vùng giao và policy còn hiệu lực. Vùng nhận khác thông tin khách đã nêu cần sửa nhu cầu/xác nhận lại, không dùng chọn pickup rẻ hơn để lách tổng. Hard fail chặn nháp; hard unknown giữ chưa sẵn sàng. Scope compatibility vẫn theo fixture S2, không bảo đảm sạc nhanh/video hoặc hàng thật.

Đổi liên quan hoặc hết hạn tạo quote mới trong cùng series, giữ snapshot cũ và trả `previous_quote`, `diff`, `review_required=true`. Diff gồm tiền trước/sau, tồn/offer, policy, ngữ cảnh, nhu cầu và expiry; thay đổi không làm đổi tổng vẫn cần review. UI không tick hộ bản mới, giữ form chưa lưu qua reload/409. Tất cả kiểm tra quyết định chạy lại ngay trước commit, không dựa cache client/model.

## API và transaction

Mọi endpoint riêng workspace dùng Bearer của người bán. Không có shopper auth hoặc khả năng chia sẻ công khai. Base: `/api/sales/{wid}/consult/{cid}`.

| API | Đầu vào/chức năng |
|---|---|
| `POST /quotes` | `expected_version`, recommendation/choice IDs, quantities theo offer ID, shipping_zone_id, promotion_id, context, allow_synthetic_fixture |
| `GET /quotes/{qid}` | Đọc snapshot, phát hiện stale, hoặc trả quote/order đã confirm trong cùng series |
| `POST /quotes/{qid}/revalidate` | `expected_version`; đọc lại dữ liệu, tạo version mới nếu cần, trả diff |
| `POST /quotes/{qid}/context` | `expected_version`, context, shipping_zone_id; giữ lịch sử ngữ cảnh, cần revalidate |
| `POST /quotes/{qid}/revise` | quantities, voucher, vùng giao, context và lựa chọn fixture; tạo bản mới phải review |
| `POST /quotes/{qid}/confirm` | `expected_version`, `quote_version`, `idempotency_key`, `acknowledged_snapshot_hash` |
| `POST /quotes/{qid}/demo-event` | `expected_version`, kind price/stock/policy/promotion; chỉ workspace synthetic được chọn |
| `POST /compare-quotes` | `expected_version`, 2–3 quote_ids thuộc cùng ca và khác series; kiểm tra lại từng giỏ rồi so payable, unknown không thành delta 0 |

`SQLiteStore.atomic_sales` dùng `BEGIN IMMEDIATE`, kiểm hash token, đọc document/version mới nhất và thực hiện toàn bộ operation dưới cùng write lock. Confirm sau kiểm quyền và scope sẽ tra receipt **trước** expected_version/expiry. Payload hash chuẩn hóa chỉ chứa operation, conversation, quote ID/version và snapshot ack; không chứa expected workspace version, token hoặc thời điểm retry. Cùng key/payload trả snapshot đơn đã commit, kể cả workspace/quote đã cũ, quote hết hạn hoặc đơn có event mới; cùng key khác payload trả 409.

Với hành động mới, series đã dùng trả 409 kể cả key khác. Sau kiểm version, server revalidate; nếu đổi thì commit version/diff và trả **409 `quote_changed_review_required`**, chưa có order. Chỉ quote ready và đúng version/hash được commit order + quote-confirmation + receipt có order snapshot + audit **trong một UPDATE/transaction**. Lỗi SQL rollback toàn bộ; không có khoảng trống order đã commit mà receipt chưa ghi. SQLite lock bảo vệ cả nhiều connection/process dùng cùng DB, không chỉ khóa trong Python object. Đây là local single-store concurrency, chưa là reservation/phân tán.

HTTP 404 dùng cho token/workspace/conversation/quote sai scope. HTTP 409 dùng cho version/payload conflict, quote thay đổi hoặc đã dùng. HTTP 422 dùng cho request/quantity ngoài miền hoặc quote chưa sẵn sàng. Không dùng 409 đổi quote như một response confirm thành công.

## Tương thích đơn/API cũ

Workspace 0.1 giữ đọc/ghi và replay cũ. Endpoint legacy `/api/sales/{wid}/orders` chỉ tạo `legacy_draft`, `amount_basis=items_only_legacy`, `payable_vnd=null`, `quote_ready=false`; UI ghi rõ chỉ tiền hàng. Bản cũ thiếu các field mới vẫn là legacy theo adapter, không tự nâng cấp thành ready quote.

Native hoặc migrated workflow 0.2 tiếp tục chặn mutation legacy bằng `workflow_requires_versioned_service`, gồm endpoint orders. Không thể gửi order ID cũ để confirm qua quote service. Muốn có quote draft phải đi qua S2 selection, quote và confirm server. Không bulk migrate DB user. Import digest tương thích mặc định rỗng S1/S2 được giữ; importer không nhận derived quote/receipt/order snapshot do caller cấp.

## Nghiệm thu và giới hạn

**156 Python + 7 data tests**, **18/18 starter quote cases service/API**, **15 quote + 14 consultation + 8 importer + 21 Sales DOM/HTTP scenarios**. Có thêm Decimal tại fixed threshold 199.999/200.000 và F07 300.000→330.000; đổi giá/tồn/policy/context/needs, expiry, missing ship/predicate/tax/fee/rounding, quantity/overflow, double/concurrent confirm, same key different payload, hai key/cùng series, auth trước replay, SQL fault rollback, reload và restart tiến trình HTTP. Test native còn chọn lại B sau stock=0 và confirm 300.000đ. Expected được tính độc lập trước output; labels không vào runtime.

S1/S2 evidence và DB/server/hash được giữ; core ưu đãi/schema/extractor/verification giữ hash, hai export replay cũ chạy lại khớp. Coverage **23/36 đạt kỹ thuật, 2 partial, 11 chưa triển khai; 0/36 reviewed**. P0 22/30 kỹ thuật, 2 partial, 6 S4 chưa triển khai; P1 1/6 kỹ thuật. Không dùng số unit test thay 36 ca hoặc tự duyệt 45 review task.

Browser access host unavailable; mở Chrome qua Computer Use app approval timed out. [Trạng thái visual](../evaluation/results/sales-workflow/s3-browser-status.json) giữ **NOT_VERIFIED**; DOM không thay visual desktop/mobile/zoom/keyboard. Không provider/model thật/chi phí API mới, public host, reviewer hoặc fresh independent holdout. S3 đạt kỹ thuật synthetic local; các cổng S6 và bài nộp vẫn mở.

## Đầu vào mốc 4/S4

S4 đọc `workflow.orders` theo customer/workspace và kind. `quote_draft` có quote/policy/offer/fact/context snapshots, confirmation actor/time, amount basis, payable; trạng thái vẫn draft, chưa mua/thanh toán/giao. Đơn lịch sử synthetic giữ `historical_synthetic`, policy_id và events có nguồn riêng; không coi event demo/manual là carrier thật.

Xây care service/API/UI và case lifecycle `new → assigned → waiting_customer/waiting_shop → resolved`, reopen có lý do/history. Lấy policy lúc mua từ snapshot/history phù hợp; không áp policy hiện tại để tự từ chối quyền cũ. Thiếu order/policy/source cần hỏi hoặc bàn giao, không hứa hoàn tiền/giao hàng. Handoff giữ mục tiêu, customer/conversation/order đúng quyền, facts/nguồn, việc đã làm, unknowns, owner và next action. F10 lite chỉ sau P0 care: staff commitment khác customer request/assistant draft, owner/due/timezone phải được xác nhận. Giữ order snapshot trong receipt để care thêm event không làm đổi kết quả replay S3; không sửa snapshot đã xác nhận.
