# Mốc 4/S4 — Chăm sóc và bàn giao

**S4 TECHNICAL_DONE_REVIEW_BROWSER_PENDING · 28/11/2026.** **176 test Python + 7 dữ liệu, 85 tình huống DOM/HTTP** (14 care mới + 71 hồi quy), restart HTTP S4 và S3, hai replay ưu đãi cũ qua. 58 tệp bảo vệ giữ nguyên hash từ trước triển khai. Coverage 30/36 technical, 2 partial, 4 F10 chưa làm; 0 reviewed. Model/reviewer/holdout/visual/public host vẫn mở.

**Phạm vi:** F09 qua API và UI `/sales-care` trên workspace 0.2. Các thao tác do người bán có Bearer của workspace thực hiện; actor/owner là tên ghi nhận trong bàn làm việc, chưa là tài khoản nhân viên hoặc RBAC riêng. Không chạy migration/reset DB người dùng.

## Phần bắt buộc

`CareService` tạo SupportCase (model `Case` hiện có được mở rộng) từ câu nguồn của khách trong một conversation. Đơn phải thuộc cùng customer và workspace; case/gap/task phải thuộc conversation đang mở. Mã sai, thiếu quyền và ID của khách khác bị chặn tại server. Thiếu mã đơn vẫn lập case được nhưng giữ unknown và việc cần hỏi. Danh sách đơn chỉ của khách đang xử lý.

Case lưu vấn đề, loại vấn đề, yêu cầu nguyên văn của khách, span đã chọn, shop agreements chỉ từ role `staff` do người bán chọn, nguồn/time, snapshot đơn/policy, unknowns, lý do chuyển, next action, owner/status và lịch sử. `assistant_draft` không thành lời shop đã đồng ý. Không có hoàn tiền/đổi hàng/gửi tin thật từ case.

Order phân biệt `historical_synthetic`, `historical_shop`, `legacy_draft`, `quote_draft`. Trạng thái gốc chỉ hiện như điều nguồn đơn đã ghi. Shipping/payment verification chỉ lấy loại event phù hợp từ `carrier`/`payment_provider`, có timestamp không ở tương lai, trên đơn lịch sử origin shop. Nháp và synthetic không được trình bày là đã mua/giao/paid. Event cũ thiếu provenance giữ unknown hoặc synthetic; API care chỉ ghi `manual`, có nguồn cụ thể, thời điểm xảy ra/ghi vào, actor và note. Không nhận trường provider origin từ UI, không thay status/payment hay receipt S3.

Policy cho care được lấy theo topic trong miền policy chung của shop demo. Đơn lịch sử ưu tiên `purchase_policy_snapshots`; nếu chưa có, chỉ tham chiếu phiên bản đã liên kết và khoảng hiệu lực rõ chứa thời điểm mua. Policy không ngày tháng không chứng minh quyền lợi lúc mua. Policy hiện tại hiển thị riêng, không áp hồi tố. Thiếu bản lúc mua, policy pending hoặc khách cần ngoại lệ/hoàn tiền đều có lý do chuyển người. Đây là hỗ trợ đối chiếu; chưa tự phán quyết điều kiện đổi/trả/hoàn hoặc hỗ trợ engine policy theo mọi SKU.

Phiếu bàn giao đọc được trong UI gồm khách cần gì; đã biết/đã làm; điều shop xác nhận; đơn/policy tại lúc lập; bằng chứng và nguồn; phần thiếu; lý do chuyển; người làm tiếp và việc tiếp theo. Snapshot lúc lập giữ nguyên khi dữ liệu sống thay đổi; packet có phần đơn/policy hiện tại để đối chiếu riêng. Thời gian đánh giá policy hiện tại được tính khi đọc, không phải thay lịch sử case.

Lifecycle: `new → assigned → waiting_customer / waiting_shop → resolved`; có ghi việc đã làm và reassign. Cần owner để chờ; cần owner, xác nhận công việc đã giải quyết và kết quả để resolve. Task nội bộ còn đang làm chặn đóng case. Reopen chỉ từ resolved, cần lý do/next action, giữ owner cùng toàn bộ lịch sử/nguồn/snapshot. Một đoạn trả lời nháp không đóng case.

Mọi mutation auth/read/version/write/receipt/audit dùng `SQLiteStore.atomic_sales`. Replay cùng key/payload được kiểm sau auth, trước stale version; khác payload trả 409. UI giữ key khi phản hồi mất và khi bấm lặp cùng nội dung; nội dung mới cần đối chiếu request chưa rõ kết quả trước. Form và case selection lưu cục bộ theo workspace/conversation; 409/reload giữ nội dung và không tự tick xác nhận resolve. Importer chặn cả `gaps/care_idempotency` dẫn xuất, giữ replay import S1/S2/S3 qua fingerprint tương thích chỉ bỏ default mới rỗng.

## Phần thêm thực sự đã làm

- **Task thủ công:** người bán nhập title/owner/ngày giờ cụ thể theo Asia/Saigon, xác nhận lưu; có nguồn case/span, lifecycle confirmed → done/cancelled và lịch sử. Customer request được dùng làm nguồn cho việc nội bộ do người bán tạo, có nhãn `manual_internal`; không gọi đó là lời shop đã hứa, không cấp quyền liên hệ. Draft chưa gửi bị chặn làm nguồn. Owner/due thiếu bị chặn.
- **Gap cơ bản:** entity/field/question/source span/dependency/owner, observations nội bộ và dedupe theo case/entity/field. Replay không tăng count; một ghi nhận mới có key riêng tăng observations. Chỉ review khi có nội dung bổ sung và nguồn policy/catalog độc lập với hội thoại; publish chỉ sau reviewed. State/history giữ trong workspace, không sửa `Policy.review`, catalog, consent hoặc retrieval tự động. Chưa grouping nâng cao xuyên case hoặc publish sang nguồn kiến thức dùng chung.

**F10 lite chưa làm:** không đề xuất/trích task từ lời staff, không có proposed → confirmed extraction flow hoặc phân giải window “chiều mai”. SF31–SF34 không tính pass. UI vẫn cho ghi staff message/customer request/draft riêng và làm task thủ công có hạn cụ thể. Đây là cắt phạm vi P1 sau P0.

## Chạy demo và nghiệm thu

```powershell
python scripts/start_sales_s4_demo.py
# Mở URL /sales-care được in ra, bấm “Tạo demo chăm sóc riêng”.
python scripts/seed_sales_s4_demo.py
# Tạo/replay hồ sơ native bền để kiểm CLI; không in Bearer secret.
python scripts/check_sales_s4.py
python scripts/update_sales_s4_coverage.py
```

DB `.runtime/sales-s4-demo.sqlite3`, metadata `.runtime/sales-s4-server.json`; access CLI `.runtime/sales-s4-demo-access.json` là riêng tư. Demo UI tự tạo workspace mới, không cần đọc access CLI. `/sales-consult` có link care giữ khách/hội thoại qua session trên cùng origin. Dùng server S4 mới; server 8000/S1–S3 đã mở trước không được restart để cập nhật route. `--fresh` tạo tiến trình/cổng mới và giữ tiến trình cũ cùng dữ liệu.

URL khi bàn giao: **http://127.0.0.1:54541/sales-care**. Nếu phiên đã dừng, chạy script start để lấy URL hiện hành. Nút **Tạo demo chăm sóc riêng** mở dữ liệu đầu vào có đơn lịch sử v1/v2 và 3 role. Điền người ghi/vấn đề/lý do/next action, chọn câu staff có liên quan rồi lưu case; nhận việc, chờ, resolve có tick xác nhận và reopen. Mở chi tiết để ghi event thủ công, task và gap. Seed CLI riêng đã lưu 7 lịch sử create/assign/wait/action/resolve/reopen, một task thủ công và một gap proposed; không phải người thật đã xử lý/review.

API care có cùng tiền tố `/api/sales/{wid}/care/{cid}`: GET context (`order_id`, `issue_kind`), POST `/cases`, GET `/cases/{case_id}`, POST `/cases/{case_id}/actions`, `/orders/{order_id}/events`, `/cases/{case_id}/tasks`, `/tasks/{task_id}/actions`, `/cases/{case_id}/gaps`, `/gaps/{gap_id}/actions`. Mutation cần `expected_version`, `idempotency_key`, `actor` và dữ kiện tác vụ typed. GET `/api/sales/imports/care-starter` chỉ cung cấp inputs synthetic; không chứa case/task/labels đã giải.

[Evidence tổng](../evaluation/results/sales-workflow/s4-checks.json), [UI/HTTP mới](../evaluation/results/sales-workflow/s4-care-dom.json), [restart HTTP](../evaluation/results/sales-workflow/s4-http-restart.json), [hồ sơ demo](../evaluation/results/sales-workflow/s4-demo-handoff.json), [coverage](../evaluation/sales-workflow/coverage.md). Expected invariants synthetic được ghi trong test trước output; không dùng labels làm runtime, không có human review/model call thật. Hồi quy Python/data, UI S1/S2/S3/thư viện, S3 restart và hai replay ưu đãi cũ nằm trong report riêng S4, giữ evidence cũ.

[Visual status](../evaluation/results/sales-workflow/s4-browser-status.json) theo dõi riêng: DOM/HTTP không phải visual. Browser host hiện không khả dụng; auto-review chặn đọc cửa sổ Chrome đang có nội dung ngoài dự án. Reviewer, holdout mới, provider/model thật và public hosting vẫn mở; không gọi local technical pass là sản phẩm đã reviewed/ready/submitted.

## Đầu vào S5

S1 importer, S2 consultation, S3 quote và S4 care đã có lát UI; S5 cần nối queue/action theo state và trải nghiệm xuyên suốt, đánh giá visual desktop/tablet/mobile/zoom/bàn phím khi có quyền. Giữ SF12/SF36 partial; F10 SF31–SF34 còn ngoài phạm vi. Không làm lại case lifecycle/importer/quote hoặc sửa engine ưu đãi; tiếp tục dùng DB/cổng riêng và bảo toàn snapshot/idempotency/quyền.
