# Trợ lý bán hàng cho cửa hàng bán lẻ nhỏ

**Hiện hành 30/11:** [A1.5 đối chiếu chính sách](sales-ai-a1.md), [kế hoạch R1–R5](sales-development-plan-2026-11-28.md), [R4c lịch sử](sales-history-r4c.md), [R4b quyền](sales-access-r4b.md), [R4a runtime/recovery](sales-ops-r4.md), [HANDOFF](../HANDOFF.md). Demo http://127.0.0.1:51413/sales-consult. Hỏi đổi trả/bảo hành/giao hàng để xem nguyên văn điều kiện, version, thời hạn và trạng thái nguồn. Khách đủ điều kiện hay không vẫn chưa được xác minh; không tự approve nguồn hoặc chốt eligibility. Người bán/visual/bộ kiểm từng ca còn mở; R4d sau A1, coverage/S6/S7 và archive giữ nguyên.

**Hiện hành 28/11/2026 · S7 PREPARED_INCOMPLETE:** [bộ bài Sales, kiểm chứng và bước cuối](sales-s7-submission.md), [manifest](../.runtime/output-archive-2026-12-01/sales-s7/manifest.json). Guide 1 A4/slide 9 trang/source ZIP đã chuẩn bị và kiểm local; URL public/MP4/model/review/browser/người ngoài/host recovery còn mở. Những cập nhật scaffold/tiến trình cũ bên dưới là snapshot; xem HANDOFF cho bằng chứng hiện hành.

**Cập nhật 27/11/2026:** sản phẩm mở rộng thành tư vấn–bán hàng–chăm sóc cho cửa hàng bán lẻ nhỏ theo yêu cầu người dùng. Bộ kiểm chứng ưu đãi là một module. Đã có scaffold `app/sales` qua đọc code; các tính năng đầy đủ chưa nghiệm thu. Báo cáo/gói chuẩn bị M0–M7 thuộc module ưu đãi. Trạng thái có thật xem [HANDOFF](../HANDOFF.md).

| Đọc theo thứ tự | Nội dung và phạm vi |
|---|---|
| [Product brief](product-brief.md) | Định hướng mới, người dùng, ba trụ và MVP |
| [Kế hoạch R1–R5](sales-development-plan-2026-11-28.md), [prompt tiếp tục](sales-milestone-prompts.md) | Backlog và điều kiện nhận hiện hành; lộ trình S0–S7 cũ giữ làm lịch sử |
| [Sales assistant](sales-assistant.md) | Bằng chứng nhu cầu, 13 ý tưởng, data/kỹ thuật và kế hoạch sales S0–S7 |
| [Sales research](sales-research.md) | Moni Merchant, vấn đề có nguồn, giả thuyết, đối thủ và đối chiếu scaffold |
| [Sales feature spec](sales-feature-spec.md) | Hành vi từng tính năng, dữ liệu/trạng thái, ca lỗi, 36 ca nhận và cổng phát hành |
| [S3 báo giá và xác nhận nháp](sales-s3-quotes.md) | Luồng/API/transaction đã chạy, 18 Decimal service/API, 58 DOM/HTTP, restart, demo và đầu vào S4 |
| [S4 chăm sóc và bàn giao](sales-s4-care.md) | Case có quyền/nguồn/policy lịch sử, packet, lifecycle/reopen, 176+7 test/85 DOM/HTTP/restart; task thủ công/gap cơ bản đã làm, F10 chưa làm |
| [S5 trải nghiệm xuyên suốt](sales-s5-journey.md) | Hôm nay/ca/primary → quote/diff/confirm → care/task; draft/retry/reload; 183+7 test/104 DOM/HTTP; visual còn mở và checklist S6 |
| [S6 đánh giá](sales-s6-evaluation.md), [runbook Sales](sales-s6-runbook.md) | 188+7 test/104 DOM, coverage 36 dòng, 12 ca mới/49 check, paired baseline và candidate HTTP/restore; model/review/browser/container/online còn mở, đầu vào S7 |
| [S7 bộ bài Sales](sales-s7-submission.md), [README thử](../.runtime/output-archive-2026-12-01/sales-s7/README.md) | Guide 1 A4/slide 9 trang/ZIP/manifest/khai báo, kiểm giải nén và runbook bản chốt; PREPARED_INCOMPLETE, MP4/URL và external gates còn thiếu |
| [Sales experience](sales-experience.md) | Tiện ích/giao diện đã code, 21 DOM scenarios, nghiên cứu UX, cách thử và visual QA còn mở |
| [Sales data plan](sales-data-plan.md), [data card](../data/sales/README.md) | Nguồn public/shop/synthetic, starter đã tạo, cách sinh/duyệt/import, demo 8 bước và bằng chứng lợi ích |
| [HANDOFF](../HANDOFF.md) | Trạng thái code, quyết định, nguồn lực, cổng còn mở và prompt tiếp tục |
| [Execution plan](execution-plan.md) | Tiến trình M0–M7 module ưu đãi, dẫn kế hoạch mở rộng |
| [Competition](competition.md) | Điều kiện, lịch, tiêu chí và bài nộp |
| [Research module ưu đãi](research.md) | Bằng chứng MoMo vận hành/QA và cạnh tranh promotion |
| [Data module ưu đãi](data-plan.md) | Nguồn công khai, draft, synthetic và nhãn độc lập |
| [Technical design](technical-design.md) | Kiến trúc/giới hạn engine kiểm chứng ưu đãi |
| [Implementation contract](implementation-contract.md) | Schema/API/version module ưu đãi để tái dùng |
| [Evaluation module](evaluation.md) | Kết quả thực đo, giới hạn, review/model/baseline còn thiếu |
| [Operations](operations.md), [Submission checklist](submission-checklist.md) | Hạ tầng/gói chuẩn bị module cũ, cần cập nhật theo sales đã chạy |
| [Sources](sources.md) | Registry nguồn module và bổ sung sales |

## Dữ liệu và code nền

[Data card](../data/README.md) và [manifest](../data/generated/v1/manifest.json) thuộc module ưu đãi: 12 nguồn, 9 draft pending, 100 chương trình tổng hợp và scope controls. Không phải catalog, hội thoại tư vấn hoặc đơn mua thật. Các lớp dữ liệu sales còn cần bổ sung theo kế hoạch mới.

Giữ schema/engine/verification/replay/version/quota/storage đã có để tái sử dụng; không coi code module là sản phẩm sales hoàn chỉnh. Giữ server/DB local người dùng đang test; không thay gói PDF/ZIP cũ thành ready khi phạm vi mới chưa chạy.
