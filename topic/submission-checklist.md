# Checklist gói nộp và biên bản đóng băng

**Sau audit/sửa P0 28/11:** [source freshness.1 và evidence mới](sales-progress-audit-2026-11-28.md). Archive S6/S7 dưới đây chưa chứa bản sửa; **chưa tick source khớp bản chạy mới**, phải build/check/version lại cùng tài liệu/URL/video trước release. Model/reviewer/browser/online/MP4 vẫn mở; chưa đóng băng/nộp.

## Sales S7 hiện hành · 28/11/2026 · PREPARED_INCOMPLETE

[Biên bản/runbook/bước cuối S7](sales-s7-submission.md), [manifest](../.runtime/output-archive-2026-12-01/sales-s7/manifest.json), [kết quả kiểm](../evaluation/results/sales-s7/checks.json). Đây là bộ Sales riêng, không dùng artifact ưu đãi cũ bên dưới. Chưa READY/SUBMITTED, chưa form/điều khoản/biên nhận. [Thể lệ](https://techday.momo.vn/assets/docs/the-le-cuoc-thi.pdf)/[exam JSON](https://techday.momo.vn/content/exam.json) tải/đối chiếu lại 28/11; [hash/định dạng/hạn](../evaluation/results/sales-s7/official-requirements.json). Hạn nộp 03/12/2026 23:59:59 GMT+7; duy trì tới hết 11/12, không sửa bài sau hạn. Đội phải xác nhận registration đã thực hiện trước hạn 27/11, không tự suy đoán.

| Tệp Sales | Kết quả/thực tế |
|---|---|
| [README BGK/đội](../.runtime/output-archive-2026-12-01/sales-s7/README.md) | Luồng chính/thiếu/no-match/khách sửa/đổi giá/bàn giao; cách chạy source, URL public và account online chưa có |
| [Guide PDF](../.runtime/output-archive-2026-12-01/sales-s7/huong-dan-sales.pdf) | 1 A4 đã render/xem; URL localhost được ghi đúng giới hạn, chưa đạt cổng public |
| [Slide PDF](../.runtime/output-archive-2026-12-01/sales-s7/slide-sales.pdf) | 9 trang đã render/xem; vấn đề có nguồn, workflow/kiến trúc/data/AI, tử/mẫu và giới hạn |
| [Source ZIP](../.runtime/output-archive-2026-12-01/sales-s7/source-sales.zip) | Allowlist, SOURCE-MANIFEST từng hash, code/tests/lock/data/evaluation/deploy/license; không secrets/runtime/DB/venv/node_modules/cache |
| [Manifest](../.runtime/output-archive-2026-12-01/sales-s7/manifest.json), [khai báo](../.runtime/output-archive-2026-12-01/sales-s7/ASSETS.md) | Version/hash/URL null/ready=false/submitted=false, công cụ AI/quyền/phạm vi và không tích hợp MoMo thật |
| [Runbook](../.runtime/output-archive-2026-12-01/sales-s7/RUNBOOK.md), [kịch bản quay](../.runtime/output-archive-2026-12-01/sales-s7/video-plan.md) | Vận hành/backup/restore và kịch bản 170s; **MP4 chưa có**, không footage sản phẩm thật |

- [x] Đối chiếu chính thức về định dạng/hạn; rà artifact cũ, tạo bộ Sales riêng.
- [x] PDF guide 1 A4/slide 9 trang và tiếng Việt đã render, agent xem đủ 10 trang; không nhận là browser/human review sản phẩm.
- [x] Giải nén source, kiểm CRC/hash/allowlist, pip check/version lock; `check_sales` 188+7 test và 21 DOM/HTTP, hai replay, HTTP/restart/backup/restore trên DB/cổng tạm. Venv/deps đã có, không nhận là tải/cài sạch lại trong S7. App/evidence S6 giữ hash để dẫn 104 DOM đã chạy ở S6.
- [x] 308 tệp bảo vệ/runtime user/S1–S6/app/data/review/evidence/artifact cũ giữ hash; không reset/restart server cũ hoặc paid call mới.
- [ ] HTTPS public/demo account phù hợp đã kiểm từ mạng ngoài và khi laptop dev tắt; cập nhật literal URL vào tài liệu.
- [ ] Provider/model/prompt pin, giá hiện hành và token/cost/latency/baseline/review thực; ledger tổng ≤5 USD, giữ ngân sách BGK. Không dùng Rules làm bằng chứng AI core đã đạt.
- [ ] Review thật/holdout đúng người và phạm vi, SF12/SF36 partial và F10 chưa triển khai xử lý/khai báo; 0/36 reviewed hiện tại không tự thành pass.
- [ ] Browser desktop/tablet/mobile, zoom 200%, keyboard/Escape/focus/tray/status/reduced motion; phiên người ngoài có thời gian/công sửa thật.
- [ ] Container/host/volume restart/reboot/restore có image/source digest và access/receipt/ledger bền.
- [ ] MP4 ≤180 giây quay bản thật; xem hết, kiểm duration/hash/secret/chữ/audio và thống nhất UI/README/guide/slide/source.
- [ ] Đội xác nhận registration/tư cách/thành viên/quyền tài sản/owner/người dự phòng/cost; build/check/render cuối, tự nộp/giữ biên nhận; duy trì đúng bản tới hết 11/12.

Build mới: `python scripts/build_sales_submission.py`; kiểm mới: `python scripts/check_sales_submission.py` (`--reuse-acceptance` chỉ khi hash input giữ nguyên). Các cổng còn thiếu không bị bỏ qua khi kiểm local qua. Checklist READY cần đủ evidence bắt buộc; SUBMITTED cần biên nhận thật của đội. Agent chưa thực hiện hai trạng thái này.

## Lưu trữ · M6/M7 module ưu đãi trước Sales

**Lưu ý sau đổi hướng Sales:** gói dưới đây thuộc module ưu đãi trước app 0.3, không đại diện Trợ lý bán hàng hiện tại. Người dùng đã dừng chốt gói cũ; giữ artifact/hash làm lịch sử, chưa nộp. Không chạy lại builder cũ để tạo gói Sales. [Implementation mới](sales-local-implementation.md).

**27/11/2026: PREPARED_INCOMPLETE_NOT_SUBMITTED.** Đã chuẩn bị source ZIP, PDF hướng dẫn 1 A4 và slide PDF 8 trang. Chưa có URL công khai, cloud recovery, model thật, phiên người ngoài hoặc MP4 quay thật. Không được gọi đây là gói đủ điều kiện nộp, M6/M7 DONE hoặc đã nộp bài.

[Thể lệ PDF](https://techday.momo.vn/assets/docs/the-le-cuoc-thi.pdf) và [nội dung đề thi chính thức](https://techday.momo.vn/content/exam.json) đã tải/đối chiếu lại 27/11; hash ở [official requirements](../evaluation/results/m6-official-requirements.json). Hạn đăng ký hôm nay 27/11 23:59:59, hạn nộp 03/12 23:59:59, GMT+7. Chưa có bằng chứng đội đã đăng ký; không thay đội điền/submit hoặc chấp nhận điều khoản.

## Tệp đã chuẩn bị

| Tệp | Trạng thái thực |
|---|---|
| [Hướng dẫn PDF](../.runtime/output-archive-2026-12-01/submission/huong-dan-ban-chuan-bi.pdf) | 1 trang A4, Unicode đã render; ghi rõ chưa có URL public, chỉ bản local. Cần chốt URL thật và thử truy cập trước nộp |
| [Slide PDF](../.runtime/output-archive-2026-12-01/submission/slide-ban-chuan-bi.pdf) | 8 trang, nêu vấn đề/giải pháp/demo và giới hạn đúng số đo; bản chuẩn bị, không tuyên bố model/ROI chưa đo |
| [Source ZIP](../.runtime/output-archive-2026-12-01/submission/source.zip) | README, code/schema/lock/tests/data/evaluation/deploy và license inventory; loại .runtime, secrets, DB, node_modules, binary thừa |
| [Manifest](../.runtime/output-archive-2026-12-01/submission/manifest.json) | Version `promotion-0.1.0-m6m7-prep.1`, SHA-256/bytes cho từng artifact, open gates; submitted=false |
| [Khai báo](../THIRD_PARTY_NOTICES.md) | Dependencies, AI hỗ trợ code/tài liệu, dữ liệu synthetic và nguồn pending; không tự xác nhận quyền/nhãn MoMo |
| Video MP4 | **CHƯA CÓ**. Browser host unavailable, native app approval timeout; chưa có footage sản phẩm thật, không dùng ảnh dựng để giả quay |

Tạo lại bằng `python scripts/build_submission.py`; kiểm tra bằng `python scripts/check_submission.py`. Builder chỉ tạo draft sau khi M6 local checks qua; không tự deploy, upload hoặc nộp. PDF authoring dùng requirements-artifacts.lock ngoài lock production. Thay code/docs/evidence phải build lại source và manifest; giữ đúng artifact đã chốt khi nộp, không ghi đè sau hạn.

## Trước khi đổi sang ready

- [ ] Người trong đội xác nhận đã đăng ký, thông tin thành viên và tư cách hợp lệ; không để agent tự tạo tên đội/reviewer.
- [ ] Một URL HTTPS public hoạt động khi laptop dev tắt, model/provider cuối chạy thật trong ngân sách chung; guide chứa URL/tài khoản dùng thử hợp lệ nếu cần.
- [ ] Cloud/container restart và restore qua trên host/volume thật; request từ mạng/thiết bị khác, không chỉ localhost.
- [ ] Người ngoài thử fixed, percentage và unknown, ghi phiên thật; đọc report, sửa/rerun, API lỗi/quota, export/replay và phiên bản cũ đúng.
- [ ] R1/nguồn được người review thật kiểm tra; model và baseline M5 còn thiếu được đo hoặc khai báo đúng giới hạn, không gọi corpus regression là holdout mới.
- [ ] Kiểm tra source ZIP từ thư mục sạch bằng dependency lock và README, tất cả hashes/CRC khớp, không secrets/DB/credentials.
- [ ] Hướng dẫn PDF <=1 A4; slide PDF <=10 trang; video MP4 <=180 giây và quay đúng sản phẩm hiện hành.
- [ ] Khai báo đầy đủ tài sản/thư viện/công cụ AI/dữ liệu, xác nhận quyền sử dụng với đội; không suy ROI/tổn thất từ số tổng hợp.
- [ ] Owner vận hành/người dự phòng và chi phí host được xác nhận; kế hoạch duy trì tới hết 11/12 đã có người thực hiện.

## Kịch bản quay đề xuất: 170 giây

Đây là kịch bản, chưa phải video hoặc evidence. Quay cửa sổ sản phẩm thật, che key/token/thông tin riêng và dùng dữ liệu synthetic có nhãn. Không cắt thành kết quả model thật khi chỉ dùng mẫu.

| Thời gian | Thao tác trên sản phẩm và lời nói cần đúng |
|---|---|
| 0–15s | Mở URL thật, nêu operator/QA và phạm vi hai họ; nếu chỉ quay local phải nói rõ và chưa coi là đạt online |
| 15–45s | Nhập thể lệ, trích bằng provider thật nếu có; đối chiếu source/quote. Nếu mẫu, nói rõ mẫu biên soạn, không phải AI |
| 45–70s | Sửa draft, ghi giả định, người thực hiện xác nhận reference; candidate vẫn tách riêng |
| 70–105s | Fixed: witness đúng ngưỡng, trace và tiền; sửa candidate, chạy lại và giải thích no-mismatch trong miền |
| 105–130s | Percentage/cap: witness 30.000/40.000 theo ca synthetic, over/under là tổng kịch bản |
| 130–150s | Mẫu thiếu rounding inconclusive; provider lỗi giữ draft, không gọi unknown là pass |
| 150–170s | Reload/report phiên bản cũ, export JSON và replay; nêu R1/holdout/model/phiên người thật nào còn chưa đo |

Trước upload: kiểm tra duration metadata và xem hết video, âm thanh/chữ rõ, không có secret. Nếu thao tác thực cần lâu hơn, chọn một flow đầy đủ và nêu giới hạn, không tăng tốc phần lỗi thành kết quả giả. Giữ bản quay gốc và hash bản MP4 nộp.

## Chuẩn bị khác với nộp

Chuẩn bị = artifact local đã kiểm tra, version/hash và danh sách thiếu. Ready = qua mọi cổng bắt buộc, đội kiểm tra nội dung và quyền. Đã nộp = nền tảng chính thức ghi nhận submission của trưởng nhóm; cần biên nhận/thời điểm/hash bản nộp. **Hiện submitted=false, không có biên nhận.** Không tự click form, gửi email hoặc ghi nhận đã nộp.

Sau khi đội nộp, lưu biên nhận riêng, ghi thời điểm GMT+7, literal URL, phiên bản/image/source/hash từng file, owner vận hành và giới hạn còn lại vào HANDOFF. Không thêm/sửa/thay bài sau 03/12/2026 23:59:59. Kế hoạch phục hồi đúng bản chốt ở [operations](operations.md).
