# Mốc 6/S6 · Đánh giá và chuẩn bị bản trực tuyến

**28/11/2026 · S6 LOCAL_EVALUATION_DONE_EXTERNAL_GATES_PENDING.** [Report tổng](../evaluation/results/sales-s6/report.json), [runbook](sales-s6-runbook.md), [candidate/manifest](../.runtime/output-archive-2026-12-01/sales-s6-candidate/candidate-manifest.json). Kỹ thuật local đã qua; chưa có bằng chứng độc lập để đóng cổng reviewer, model thật, browser/người ngoài, container runtime hoặc online.

## Phạm vi chốt trước khi chạy

[Plan đã chốt](../evaluation/sales-s6/plan.json) và hash input/expected có trước output đầu. Coverage giữ đủ **36 ca thiết kế: 30 P0, 6 P1**; trong phạm vi đã triển khai là **32 ca** (30 P0 + 2 P1 F07/gap cơ bản), **4 P1 F10 SF31–SF34 chưa triển khai**. Không đổi thành không áp dụng để tăng tỷ lệ. Tử/mẫu technical đầy đủ vẫn **30/32**, có **2/32 partial**; nếu tính toàn thiết kế là 30/36 đầy đủ, 2/36 partial, 4/36 chưa làm. P0 28/30 đầy đủ; P1 đã làm 2/2 đầy đủ, 4/6 còn thiếu. **Reviewed 0/36**.

[Coverage execution](../evaluation/results/sales-s6/coverage-execution.json) nối từng dòng đến test ID và kết quả thật. SF12 giữ partial vì input catalog gốc có giá unknown: không được ép thành chắc chắn no-match hoặc tự nới budget. SF36 giữ partial: integration/transport lỗi và draft recovery có test, nhưng provider/quota/latency/ledger với model thật và phiên người dùng chưa có. Task nhập tay S4 không thay F10 trích lời hứa/time window/proposed confirmation.

## Dữ liệu mới, expected và review

[Inputs](../evaluation/sales-s6/inputs.json) và [expected](../evaluation/sales-s6/expected.json) là hai tệp riêng; runner tạo packet từ input-only, chạy cả hai phương pháp xong mới mở expected để chấm. Dataset mới có 8 dev, 4 `family_holdout`, 4 `reserved_unrun`; kiểm không trùng hash và family giữa các split. Input/expected bất biến qua lỗi adapter và các lượt chạy lại.

Đây là **synthetic do cùng agent soạn expected**, chưa được con người review. Family tách chỉ trong bộ S6 này; những semantics liên quan đã xuất hiện S1–S5. Không gọi là holdout toàn cục chưa từng thấy hoặc review độc lập. Bốn family-held-out đã chạy, nay là regression đã tiêu thụ; bốn ca R01–R04 giữ chưa chạy để reviewer thật viết expected độc lập trước khi thấy output. [Mẫu review](../evaluation/sales-s6/review-template.json) không có danh tính hoặc approved giả. 45 review task gốc và review nguồn/catalog/policy vẫn pending.

## Kết quả có bằng chứng

| Phép đo | Tử/mẫu và phạm vi |
|---|---|
| Test ứng dụng | **188/188 Python**, gồm 5 kiểm tra S6 mới cho input/schema, tách family, null/0/bool trong scorer, giữ ngân sách demo và ca reserved |
| Dữ liệu | **7/7** |
| DOM/HTTP hồi quy | **104/104** S1–S5, DB/cổng tạm; không thay visual QA |
| Bộ S6 mới | **12/12 ca**, **49/49 assertion** định trước: slots, state/câu hỏi, constraint, quote và bước kiểm tra lại khi giá đổi |
| Quote trong bộ mới | 0 sai trên **11 kiểm tra quote** của 4 ca, gồm trạng thái và 7 giá trị tiền/null; tiền synthetic tính trước output |
| Constraint retrieval trong bộ mới | 0 sai trên **7 kiểm tra** sản phẩm/nhóm hàng bị cấm hoặc không được có lựa chọn |
| Câu hỏi kế tiếp | 0 sai trên **3 field câu hỏi** được định trước; chưa là đo hỏi thừa/bỏ sót của người bán thật |
| Candidate HTTP/khôi phục | 40/40 scenario mở được từ gói giải nén, quote 320k → một nháp → case/chờ shop/task → kill/restart → backup/restore; auth, cache và receipt bất biến giữ nguyên, restore hold chặn reserve thêm |
| Bảo toàn | **144 tệp** runtime user/S1–S5, data/review, evidence S1–S5 và core giữ SHA-256; không restart/migrate/reset server cũ |

Đây là kết quả kỹ thuật synthetic trong scope đã chốt. Không có phiên người dùng mới, doanh thu/conversion hoặc tác động công việc thực đo. Free-text model chưa chạy nên **claim error rate = null**, không ghi 0% khi chưa có mẫu claim để review. Human elapsed time/công sửa/hỏi thừa/bỏ sót đều null. Thời gian `machine_latency_ms` là phép đo thực của máy; product gồm import/ghi SQLite, baseline chỉ đọc, nên không dùng để suy công hoặc tốc độ người dùng.

## Baseline cùng đầu vào

[Paired evaluation](../evaluation/results/sales-s6/paired-evaluation.json): mỗi cặp dùng đúng một packet/hash gồm facts/offer/policy, hội thoại và điều kiện đã cung cấp. Baseline là **lexical retrieval + direct template/arithmetic bằng Decimal**, không gọi profile/recommend/engine của sản phẩm; không phải LLM. Không có người làm checklist hoặc LLM baseline thật.

Phần giao nhau có thể so là **14 kiểm tra trước event**: sản phẩm 14/14, baseline 9/14, 5 khác biệt ở constraint lựa chọn; cả hai khớp các giá trị tiền trong miền baseline đã khai báo. Không so full workflow 12/12 của sản phẩm với “6/11” packet hẹp của baseline như cùng một task. Baseline không ghi state, nhận việc, xác nhận đơn hoặc bàn giao; packet không có kiểm tra áp dụng bị loại khỏi mẫu số, không tính pass rỗng. Số liệu này chỉ chứng minh các rule bổ sung trong những fixture này, chưa chứng minh hơn LLM/người bán hoặc thị trường.

## Model và chi phí

[Environment](../evaluation/results/sales-s6/environment.json): không thấy key OpenAI, model/rate cấu hình, Ollama CLI/model phục vụ, production env/host account hoặc public URL. Ledger canonical được đọc-only: **0 call/0 charge**, trần 5 USD. Không gọi model hoặc tiêu tiền mới.

[Model gate](../evaluation/results/sales-s6/model-gate.json) `NOT_RUN`; token/latency model null. `run_sales_s6_model.py` đã chuẩn bị đường chạy qua adapter thật, cache/validator và ledger canonical; kiểm attestation hiện hành, pin model/prompt, hạn mức evaluator 1,5 USD và giữ ít nhất 2 USD demo. Test double chỉ kiểm integration, không là model thật hoặc billing. Khi có provider: đọc tài liệu/giá hiện hành chính thức, cấu hình bí mật trên server, điền attestation có operator/date/phạm vi thật rồi chạy theo runbook. Không reset budget theo DB.

## Browser và online

[Browser gate](../evaluation/results/sales-s6/browser-gate.json) `NOT_VERIFIED`: inventory không có browser và trả browser access host unavailable. Không truy cập phiên web riêng đang mở. Chưa có người ngoài hoặc screenshot mới. Ma trận 1440/768/390/360, zoom 200%, bàn phím/Escape/trả focus/tray/status/reduced motion giữ mở.

Compose config đã parse qua; Docker engine pipe không có nên container build/run chưa qua. Candidate **đã chạy bằng Python/HTTP từ layout giải nén sạch**, không dựa data/labels ngoài gói. Lỗi packaging thiếu Sales inputs và đường canonical ledger trong read-only container đã sửa. Host/account, domain/URL, ngân sách hosting, image digest, restart/restore trên host và kiểm từ mạng ngoài vẫn thiếu. [Runbook](sales-s6-runbook.md) ghi lệnh deploy, secrets, volume, quota/cache, health và recovery cụ thể; chưa khai public URL hoặc readiness phát hành giả.

## Lệnh tái hiện và lỗi đã quan sát

```powershell
python scripts/prepare_sales_s6.py
python scripts/check_sales_s6.py
# Chỉ reuse nếu nguồn liên quan chưa đổi; runner kiểm hash:
python scripts/check_sales_s6.py --reuse-tests --reuse-dom
python scripts/start_sales_s6_demo.py
```

Lượt đầu có 3 lỗi adapter evaluation do giá/tồn override tham chiếu source chưa nằm trong source_ids của offer. Đã sửa adapter, không sửa input/expected hoặc engine; [output đầu được giữ](../evaluation/results/sales-s6/paired-evaluation-initial.json). Runner ban đầu discover `data_tools` như package trong khi thư mục không phải package; sửa discovery. Khi dùng Docker config tạm, plugin Compose không được tìm thấy; dùng CLI Compose hiện có kiểm config bằng env giả và giữ thông báo access-denied đọc config riêng, không mở quyền hay in nội dung. Không có lỗi tiền/constraint/state/auth/idempotency mới quan sát trong scope cuối đã chạy.

## Đầu vào cụ thể cho mốc 7

- Candidate ZIP/manifest, source/runtime-input hashes, report/coverage/runbook và template review/phiên thật. Đây là nền để dựng guide/slide/source ZIP Sales đúng hành vi.
- Guide ≤1 A4 và slide ≤10 trang phải ghi đúng gates/limits; chưa có URL thì để pending. Không thay gói ưu đãi cũ thành Sales ready.
- Cần URL HTTPS thật, tài khoản thử/owner nếu có, kiểm từ ngoài, ảnh/footage browser thật để quay MP4 ≤3 phút; chưa có thì không dựng footage thay thế.
- Trước đóng gói ready: hoàn tất hoặc công bố minh bạch reviewer/holdout/model/baseline/người dùng/online còn thiếu; ghi image/source/freeze hash và lịch backup/duy trì theo competition. Đội xác nhận registration/submission và biên nhận, không tự tạo.
