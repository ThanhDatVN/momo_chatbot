# Dữ liệu Sales để phát triển và demo

**Bộ mở rộng 28/11:** [scenarios-v1](scenarios-v1/README.md) có **40 kịch bản**, thêm 12 SKU/9 khách/8 đơn lịch sử/4 vùng phí/4 voucher synthetic, tách khỏi starter dưới đây. Chạy `python scripts/start_sales_samples_demo.py`, mở thư viện trong `/sales-consult` để tạo workspace mẫu mới theo từng ca. [Evidence](../../evaluation/results/sales-workflow/scenarios-v1/checks.json): 32 tư vấn native, 17 quote expected độc lập và 13 ca UI mới; 8 ca care chỉ là input S4. Không tăng human approval/holdout hoặc đổi starter/review/user DB.

**27/11/2026 · `sales-data-starter-0.1`.** Có nguồn hãng được tra cứu, facts nháp và một bộ workflow hoàn toàn giả lập. Phần công khai và phần synthetic **tách riêng**, không lấy thông số công khai làm giá/tồn/chính sách của shop.

**Cập nhật mốc 1:** đã có [contract/importer 0.2](../../topic/sales-workflow-contract.md), preview/API/CLI/UI và [demo import/readback/replay](../../evaluation/results/sales-workflow/s1-demo-import.json) trên `.runtime/sales-s1-demo.sqlite3`, không ghi DB user. Public facts/giá-tồn synthetic tách origin, review vẫn pending. [Coverage 36 ca](../../evaluation/sales-workflow/coverage.md), [review packet](../../evaluation/sales-workflow/review-packet.json), [109+7 test và 29 DOM/HTTP](../../evaluation/results/sales-workflow/s1-checks.json). Kế hoạch nguồn/lợi ích: [sales-data-plan](../../topic/sales-data-plan.md); phạm vi chạy thực: [Sales local](../../topic/sales-local-implementation.md).

**Cập nhật S2 28/11:** 12 conversations/raw inputs có thể phân tích bằng [luồng tư vấn mới](../../topic/sales-s2-consultation.md); profile/recommendations được service tạo và lưu thật, không lấy từ labels. Demo S2 ở DB/cổng riêng, không sửa DB S1. Importer tiếp tục từ chối derived records/proposal server giả lập qua input. 45 review task vẫn pending, 0 approved; starter/generated files và nguồn public được giữ nguyên.

## Thành phần đã có

| Lớp | Đường dẫn | Trạng thái |
|---|---|---|
| Registry 11 nguồn chính thức | [source-registry.json](source-registry.json) | Đã mở nội dung liên quan; metadata/notes, không có bản lưu toàn HTML/PDF |
| Facts của 5 sản phẩm thật và 2 thiết bị | [reference-facts.json](reference-facts.json) | Team chép lại facts có locator, **pending human review**; không có giá VND/tồn shop |
| Corpus workflow tổng hợp | [starter-v1/manifest.json](starter-v1/manifest.json) | Team-authored, không gọi model; hash payload/generator/source notes |
| Kiểm tra độc lập | [validation-report.json](starter-v1/validation-report.json) | Passed; chỉ arithmetic/schema/integrity, không phải acceptance sản phẩm |
| Review | [45 task](starter-v1/review-queue.json), [template trống](review-template.json) | **0 human reviewed**; không tự tạo người duyệt |

Corpus tổng hợp gồm **16 SKU, 8 mục policy, 3 khách giả lập, 4 vùng phí giao, 2 ưu đãi, 1 đơn lịch sử giả lập, 12 hội thoại, 6 sự kiện và 18 ca báo giá**. Các con số là thiết kế coverage, không phải phân bố kinh doanh.

16 SKU workflow đều là sản phẩm tưởng tượng, giá/tồn giả lập. Hai `device_c/device_l` cũng là thiết bị fixture. Facts Apple/Anker và iPhone ở corpus reference không tự được gắn vào SKU fixture để tạo bảo đảm tương thích sản phẩm thật. Đơn lịch sử ghi `delivered_synthetic`/`simulated_not_provider_verified`; không có thanh toán/giao vận thật.

## Cấu trúc và sử dụng

```text
data/sales/
  source-registry.json, reference-facts.json
  review-template.json
  starter-v1/
    inputs/
      shop.json, catalog.json, customers.json
      shipping.json, promotions.json, historical-orders.json
      conversations.json, events.json, quote-cases.json
    labels/
      conversations.json, quotes.json
    app-product-payloads.json
    app-reference-product-payloads.json
    demo-recipe.json
    review-queue.json, manifest.json, validation-report.json
```

- **Inputs:** chỉ cấp đúng phần liên quan cho tác vụ. Trích nhu cầu dùng messages; chọn hàng dùng facts/offers; tính quote dùng policy/context. Không index cả thư mục vào RAG.
- **Labels:** expected slots/actions/forbidden claims và đáp án số học chỉ cho evaluator/reviewer phù hợp, không vào prompt. Behavior labels là contract đội tự soạn chưa được người khác duyệt.
- **Events:** các biến cố có thể chọn để inject; không phải một luồng phải replay toàn bộ theo thứ tự tệp. Recipe chọn price → stock cho cùng offer; policy revision thuộc nhánh hỗ trợ riêng.
- **Recipe:** [8 bước demo](starter-v1/demo-recipe.json), trạng thái `not_run_in_app`. Đây là hướng dẫn/đáp án mong đợi, không phải recording hoặc kết quả backend đã thực hiện.

### Kết nối với app hiện có

[16 payload synthetic](starter-v1/app-product-payloads.json) và [5 payload reference](starter-v1/app-reference-product-payloads.json) đã qua `ProductInput` hiện hành. Payload reference giữ price/stock null và ghi facts chưa duyệt.

Các payload catalog 0.1 cũ có `client_key` và `product`; chỉ `product` là body ProductInput. **Importer mới không flatten bằng payload cũ**: `app/sales/data_adapter.py` đọc trực tiếp 7 input files và reference/registry, giữ ID/joins/provenance/unknown/review trong schema 0.2. Public reference chỉ thành fact, không có offer. Không nhập trực tiếp file metadata vào `ProductInput`.

Schema 0.2 đã có typed facts/offers/policy/conversation/profile/quote/order/case/task. Importer hiện nạp dữ liệu nền; profiles/quotes/cases/tasks phải rỗng và sẽ được service S2–S4 tạo thật. `events.json`, `quote-cases.json`, labels, recipe và review queue không vào runtime. Chưa chạy luồng 8 bước hoặc tạo quote từ expected. Manifest/limitation trong `starter-v1` là snapshot lúc sinh trước importer, không phải trạng thái app hiện tại; giữ nguyên để hash validator tái lập.

```powershell
python -m app.sales.import_cli preview
python scripts/seed_sales_s1_demo.py
python scripts/start_sales_s1_demo.py
python scripts/check_sales_workflow.py
```

Preview không mở/khởi tạo SQLite. Seed dùng DB và access file `.runtime/sales-s1-demo*` riêng, chạy lặp không trùng. Start in URL demo/cổng riêng; giữ server 8000. CLI access file và DB có dữ liệu riêng tư, không đưa vào gói chia sẻ. Nếu đổi input/name khi dùng identity cũ sẽ conflict; chọn demo/access file mới khi chủ động tạo bản mới.

## Cách sinh và kiểm tra

Chạy ở gốc repo, dùng Python/môi trường dependency hiện có. Builder dùng stdlib; validator còn đọc schema/engine app đã có, không ghi store hoặc gọi HTTP/model:

```powershell
python data_tools/build_sales_starter.py
python data_tools/validate_sales_starter.py
```

Builder cố định dữ liệu/ID/time fixture và chỉ ghi `data/sales/starter-v1`. Không refresh web, không dùng API trả phí hoặc GPU. Nó tạo lại tệp generated: **không ghi review thật vào `starter-v1`**. Lưu review đã điền ngoài thư mục đó, ví dụ `data/sales/reviews/`, để bước hợp nhất gold sau này kiểm tra.

Validator đã kiểm tra 18 đáp án quote bằng Decimal viết riêng so oracle integer, 16 trường hợp discount với engine promotion hiện có, 16 payload synthetic + 5 payload reference với schema app; kiểm tra joins khách/đơn/policy/SKU, source IDs, pending review, hash và tách label. Report không chứng minh app đã có quote/ship, không phải accuracy model hoặc review nghiệp vụ.

Thời gian fixture là **27/11/2026**. Khi diễn demo vào ngày khác, phải có clock fixture rõ hoặc sinh phiên bản ngày mới kèm expected/version; không âm thầm dùng thời gian thật làm các coupon hết hạn khác đáp án. Các case độc lập dùng usage snapshot riêng, không phải chuỗi redeem chung.

## Còn thiếu để gọi dữ liệu sẵn sàng cho phát hành

1. Duyệt facts/source và policy/expected theo vai trò phù hợp; giữ nội dung chưa rõ. Template trống và task pending không phải approval.
2. Bổ sung 36 nhóm ca đích thành test input/expected đầy đủ. Starter có 12 hội thoại và 18 quote cases, **không thay toàn bộ 36 ca hành vi của spec**.
3. Người khác viết thêm 12–20 ca holdout mới trước khi xem output; không dùng lại starter đã biết để tuning rồi gọi chưa thấy.
4. Nối adapter/services/UI và chạy recipe bằng app thật, lưu trace/version/output thực. Không render đáp án labels thành “kết quả AI”.
5. Khi có shop đồng ý, thay offers/policy/hội thoại bằng dữ liệu đúng quyền, giữ nguồn/freshness và đo baseline; starter synthetic chỉ chứng minh kỹ thuật trong miền.
