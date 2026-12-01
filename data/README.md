# Dữ liệu kiểm chứng cấu hình ưu đãi

**Dữ liệu sản phẩm Sales:** đọc [sales/README.md](sales/README.md) và [kế hoạch data/demo](../topic/sales-data-plan.md). Tài liệu này giữ corpus **module ưu đãi**; không đồng nhất các split/labels cũ với catalog/hội thoại/đơn Sales.

Phiên bản dữ liệu đầu **26/11/2026**, cập nhật sử dụng M5 **27/11/2026**. Có hai corpus tách biệt: nguồn MoMo để review nghiệp vụ và dữ liệu tổng hợp để phát triển/đánh giá kỹ thuật. Không có nhãn nghiệp vụ MoMo đã được chuyên viên xác nhận, chưa đo accuracy của model. Cả ba split hiện đã dùng regression, không phải holdout chưa thấy.

## Cần những dữ liệu gì

| Lớp | Mục đích | Nguồn và cách có |
|---|---|---|
| Văn bản và metadata | Kiểm tra đọc thể lệ, nguồn, phiên bản | Trang chính thức; lưu URL/fingerprint và bản tóm tắt đội tự biên soạn |
| Điều kiện tham chiếu | Biết cấu hình cần thực hiện gì | Duyệt từng trường từ nguồn; giữ missing/ambiguous/external |
| Cấu hình candidate | Kiểm tra đúng/sai và tương đương | Bản đúng, đổi tham số/toán tử, đổi thứ tự không đổi nghĩa |
| Giao dịch và state đầu vào | Tìm tình huống phân biệt hành vi | Sinh ca biên và tổ hợp; trạng thái lượt dùng mock |
| Expected và witness | Đánh giá bằng đáp án độc lập với model | Oracle số nguyên, đối chiếu cài đặt Decimal và fixture tính tay |
| Review/phân xử | Tạo gold đủ tin cậy và ghi giới hạn | Thành viên kế toán và reviewer campaign kiểm tra, không model tự phê duyệt |

## Corpus nguồn thật

- [source-manifest.json](source-manifest.json): **12 trang MoMo**, trong đó 5 nguồn bổ sung đã mở phần thể lệ và tải metadata thành công. Tất cả 12 bản ghi có HTTP 200 tại lần thu thập tương ứng.
- [policy-seeds.json](policy-seeds.json): **9 bản chuẩn hóa chưa duyệt**, không phải cấu hình MoMo hoàn chỉnh. Hai coupon của Con Cưng cùng một chương trình/giới hạn, không tính thành hai trang nguồn độc lập.
- [public-review-queue.jsonl](public-review-queue.jsonl): **12 nhiệm vụ review**, có URL, bản tóm tắt tự biên soạn, policy ID liên quan và câu hỏi chưa rõ. Tất cả đang pending.
- [sandbox-fixture.json](sandbox-fixture.json): 16 ca tổng hợp ban đầu dùng làm kiểm tra hợp đồng số học; khác corpus nguồn thật.

Các nguồn mới quan trọng: [Google Play](https://www.momo.vn/tin-tuc/khuyen-mai/lan-dau-thanh-toan-google-play-qua-momo-nhan-ngay-9147), [Con Cưng](https://www.momo.vn/tin-tuc/khuyen-mai/don-tet-cung-con-cung-uu-dai-lon-khi-dung-vi-tra-8454), [Satrafoods](https://www.momo.vn/tin-tuc/khuyen-mai/khai-truong-satrafoods-becamex-binh-duong-giam-30-8618), [khách sạn lần đầu](https://www.momo.vn/tin-tuc/khuyen-mai/lan-dau-dat-khach-san-giam-den-500000d-cho-ban-moi-8443), [Tammi](https://www.momo.vn/tin-tuc/khuyen-mai/chon-momo-thanh-toan-cac-tien-ich-tren-ung-dung-9081).

Trang công khai không tự có giấy phép dataset mở. Bộ này không phân phối toàn văn/ảnh bài gốc. Tóm tắt là văn bản đội biên soạn, không được đánh giá như văn phong gốc MoMo. Hash toàn HTML không khôi phục bài cũ và có thể đổi vì navigation. Chương trình lịch sử là tài liệu kiểm tra, không phải quảng bá ưu đãi còn hiệu lực.

Chưa tìm được dataset công khai khớp đầy đủ thể lệ tiếng Việt–cấu hình MoMo–giao dịch–đáp án. Một simulator giá/khuyến mãi tìm được trên GitHub không được đưa vào bộ: chưa xác nhận giấy phép tái sử dụng và không khớp nhiệm vụ. Dữ liệu uplift, doanh số hoặc phát hiện gian lận cũng không thay đáp án cấu hình.

## Corpus tổng hợp đã sinh

[Manifest](generated/v1/manifest.json), seed **20261126**. Sinh bằng Python chuẩn, không gọi LLM, API trả phí hoặc GPU.

| Thành phần | Train | Validation | Test | Tổng |
|---|---:|---:|---:|---:|
| Chương trình fixed/percentage hỗ trợ | 60 | 20 | 20 | 100 |
| Ca văn bản thiếu/ngoài phạm vi | 4 | 4 | 4 | 12 |
| Văn bản mô phỏng | 124 | 44 | 44 | 212 |
| Cấu hình candidate | 630 | 210 | 210 | 1.050 |
| Giao dịch kiểm thử | 1.610 | 526 | 534 | 2.670 |
| Cấu hình đổi hành vi có witness | 510 | 169 | 170 | 849 |
| Control đúng/tương đương | 120 | 40 | 40 | 200 |
| Cấu hình đổi tham số chưa tìm được witness | 0 | 1 | 0 | 1 |

Hai văn bản cùng chương trình ở chung split. Không có chương trình, canonical spec hoặc văn bản giống hệt giữa các split. Định dạng văn bản cũng tách; từ vựng/cơ chế quy tắc vẫn có phần chung. Đây chưa phải kiểm tra tổng quát trên ngôn ngữ thực hoặc một bộ test cuối được niêm phong.

Một cấu hình đổi tỷ lệ có thể bị cap che tác động trên miền ca thử. `unwitnessed_change` không tự là lỗi hoặc chứng minh tương đương toàn miền. M5 probes 0.2 đã tìm witness độc lập cho candidate `c_818729a41b1049b0` này: amount 33.400 VND, ref 10.000, candidate 1.002; lưu [riêng](../evaluation/results/m5/new-synthetic-witnesses.jsonl). Giữ nguyên nhãn/manifest v0.1 và mẫu số recall 849 lỗi cũ, báo phát hiện mới riêng. Tất cả witness là tình huống tổng hợp, không phải lỗi MoMo.

## File và cách dùng

```text
generated/v1/
  inputs/{train,validation,test}/
    documents.jsonl          # văn bản mô phỏng và ID
    candidate_configs.jsonl  # cấu hình, không có tên mutation
    transactions.jsonl       # giao dịch/state mock, không có đáp án
  labels/{train,validation,test}/
    references.jsonl         # tham chiếu/scope của từng chương trình
    expected.jsonl           # đáp án giao dịch và nhóm ca kiểm tra
    candidate_labels.jsonl   # mutation, loại control, witness
  manifest.json
  validation-report.json
```

Extraction chỉ nhận source/schema từ `inputs`, không nhận reference/labels/expected. Reference là target cho trích xuất, hoặc đầu vào được cấp cho tác vụ kiểm chứng. Packet baseline M5 cấp cùng synthetic reference cho cả ba phương pháp để cô lập reasoning/search; ghi rõ không phải đánh giá extraction/workflow. Expected, mutation family và witness kết quả chỉ ở evaluator. Không index cả thư mục `data` vào RAG. Train mới được dùng huấn luyện nếu sau này lựa chọn fine-tune; validation để chỉnh. **Train/validation/test đều đã chạy regression và dùng phân tích sửa probes; test không còn là tập chưa thấy**, dù chưa dùng chỉnh prompt/model. Holdout mới do người độc lập viết/niêm phong vẫn cần thiết.

Schema trong corpus là `promotion-data-0.1`, phục vụ dữ liệu, chưa phải schema API sản phẩm cuối. Public seed dùng schema partial khác vì còn thiếu quy tắc; không tự chuyển null thành giá trị mặc định rồi nhập vào engine.

## Cách sinh lại và kiểm tra

Chạy tại thư mục gốc dự án, Python 3.11 đã kiểm tra; không cần cài thư viện:

```powershell
python data_tools/collect_sources.py
python data_tools/build_dataset.py
python data_tools/validate_dataset.py
python -m unittest discover -s data_tools -v
```

Collector mặc định chỉ lấy nguồn mới, giữ bản ghi hiện có. `--refresh --date YYYY-MM-DD` cập nhật fingerprint, không tự review nghĩa thể lệ. Builder chỉ ghi các tệp output xác định dưới workspace; `--seed` và `--output` cho lần sinh riêng, không xóa thư mục.

Quy trình sinh: lấy spec trong miền hai họ → render văn bản theo mẫu đội viết → tạo control/cấu hình đổi từng điều kiện → sinh giao dịch ở ngưỡng, cap, mốc giờ, lượt dùng và input thiếu → tính expected → tìm witness → kiểm tra độc lập. Chưa dùng LLM để paraphrase, sinh nhãn hoặc đánh giá.

Oracle generator dùng số nguyên; validator dùng Decimal viết riêng, kiểm tra lại **2.670 nhãn giao dịch, 1.050 candidate và 3.560 witness**. Có 7 kiểm thử gồm fixture 16 ca, làm tròn, timezone/mốc nửa mở, clamp fixed, rate bị cap che và khả năng sinh lại byte giống nhau. [Kết quả](generated/v1/validation-report.json) không phải accuracy sản phẩm/model.

M5 sản phẩm đã chạy riêng: [báo cáo](../evaluation/results/m5/report.json), [phương pháp và kết quả](../topic/evaluation.md). 849/849 lỗi đã xác định và 1 witness mới; 0/200 báo nhầm; 36 inconclusive. Không thay nhãn hay coi corpus synthetic là nguồn reviewed. Audit R1 hiện **0 ca reviewed**, **12/12 nguồn pending**. [Packet nguồn](../evaluation/review-packet/public-source-review.json) và [25 ô R1 trống](../evaluation/review-packet/r1-25-blank-cases.json) cần người thật điền; không có reviewer/expected tự tạo. Không có fresh holdout được cung cấp hoặc niêm phong.

## Việc cần người duyệt tiếp theo

1. Mở queue và nguồn, kiểm tra ngưỡng/cap/đối tượng/lượt, giữ chỗ chưa rõ. Xác định ai duyệt phần số học và ai duyệt workflow.
2. Viết 20–30 ca độc lập trước khi xem output AI/generator, ưu tiên một chương trình fixed và một percentage.
3. Ghi reviewer và phân xử ở queue; chỉ sau đó chuyển từng trường đủ căn cứ thành gold. Không sửa pending thành approved theo số lượng tệp.
4. Bổ sung văn bản tự viết tự nhiên, bảng/câu thiếu dữ kiện và cách diễn đạt khác mẫu. Nếu dùng LLM hỗ trợ paraphrase, đặt nó ở train, giữ nguồn gốc và kiểm tra không đổi nghĩa; không gọi là dữ liệu người dùng thật.

Corpus hiện chỉ kiểm tra snapshot đơn giao dịch; chưa có chuỗi redemption, ngân sách, hoàn/hủy hay concurrency. Không có CCCD, số tài khoản hoặc người thật. Cỡ dữ liệu và tỷ lệ lỗi được thiết kế để kiểm tra, không mô tả phân bố doanh nghiệp.
