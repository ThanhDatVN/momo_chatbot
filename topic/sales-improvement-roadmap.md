# Cải tiến và các mốc hoàn thiện Trợ lý bán hàng

**Hiện hành 02/12/2026:** đã có bản HTTPS Railway Free + ZeroGPU, truy cập BGK, AI thật và dữ liệu giữ qua restart/redeploy. Guide/slide/video/source chốt trong bộ hiện hành; video Drive mở không đăng nhập và khớp MP4 đã duyệt. Xem [kế hoạch cập nhật](sales-development-plan-2026-11-28.md), [bằng chứng cloud](../evaluation/results/cloud-free-2026-12-02.json) và [bộ hồ sơ](../output/ban-nop-2026-12-01/INDEX.html). Chưa có biên nhận Form, restore trên host hoặc nghiệm thu người bán. Các trạng thái local/online chưa đạt ghi ở ngày trước phía dưới là snapshot lịch sử.

**Kế hoạch hiện hành 29/11:** [R1–R5, A1 và điều kiện nhận](sales-development-plan-2026-11-28.md). [A1 đã tích hợp Qwen3:4b thật](sales-ai-a1.md) trong Bán hàng: tóm tắt, câu hỏi, nháp có nguồn và kiểm tra trước copy. Tiếp tục chất lượng nháp, trích slot còn fallback, visual và người bán thật trước R4d archival/access/apply đối soát. R4a–R4c giữ runtime/quyền/lịch sử và khóa model sau restore; R5 sau các gate. Lịch/dự toán 54 giờ bên dưới là lịch sử, không là lượng việc còn lại. Chưa SSO, human/shop/online acceptance hoặc visual QA.

**Chốt kế hoạch ngày 27/11/2026, giờ Việt Nam.** Xây một bàn làm việc giúp người bán hoàn thành ca tư vấn, báo giá và chăm sóc có căn cứ. Giữ phân khúc cửa hàng bán lẻ nhỏ; dùng phụ kiện điện thoại làm giả định triển khai cho demo hiện có, chưa coi là ngành người dùng đã xác nhận.

**Hiện hành sau audit 28/11:** [bảng 7 mốc và lát sửa P0](sales-progress-audit-2026-11-28.md). `sales-0.3.0-conversation-freshness.1` sửa khe hở quote/confirm khi tin customer/staff đã lưu chưa phân tích, nối cảnh báo/queue/khôi phục UI. [198+7 test, 111 DOM/HTTP, restart/replay](../evaluation/results/sales-freshness/report.json), S6 regression 12/12/49 assertion; 199 tệp bảo vệ giữ hash. Không thêm F10/phạm vi mới. S6 external gates/S7 PREPARED_INCOMPLETE vẫn giữ; archive cũ chưa chứa bản sửa. Bước tiếp theo là model/review/browser/online có bằng chứng rồi build version gói mới. Các khối theo mốc dưới đây là snapshot lịch sử.

**Hiện hành 28/11 sau phần chuẩn bị S7:** **S7 PREPARED_INCOMPLETE**. [Bộ bài thi Sales/runbook/bước cuối](sales-s7-submission.md), [manifest](../.runtime/output-archive-2026-12-01/sales-s7/manifest.json), [kiểm gói](../evaluation/results/sales-s7/checks.json). Guide 1 A4/slide 9 trang đã render xem đủ; source ZIP allowlist/README/khai báo/hash, acceptance từ giải nén và replay/HTTP/recovery local. Giữ server/DB user và 308 tệp bảo vệ. **MP4/URL public/model thật/review/browser/người ngoài/container/host recovery chưa đạt**, không READY/SUBMITTED. Kịch bản 170s không là video. Thể lệ/định dạng đối chiếu lại 28/11, hạn 03/12 23:59:59 GMT+7, duy trì tới hết 11/12. Các khối S1–S6 dưới đây là snapshot; bước tiếp theo là đóng các gate có bằng chứng, không dựng lại gói ưu đãi cũ.

**Hiện hành 28/11 sau phần local S6:** **S6 LOCAL_EVALUATION_DONE_EXTERNAL_GATES_PENDING**. [Đánh giá/scope/đầu vào S7](sales-s6-evaluation.md), [runbook](sales-s6-runbook.md), [188+7 test, 104 DOM/HTTP, coverage 36 dòng, candidate HTTP/restore](../evaluation/results/sales-s6/report.json). 12 synthetic mới/49 assertion; paired baseline chỉ so 14 check chung, không LLM/người thật. Coverage 30 full/2 partial/4 F10 chưa làm/0 reviewed giữ nguyên. 144 file bảo vệ giữ hash. Compose config qua, container runtime/provider/model/reviewer/browser/người ngoài/online chưa đạt; không tự nâng thành DONE. Tiếp tục các gate khi có đầu vào, chuẩn bị S7 theo candidate/report/runbook. Các khối S1–S5 phía dưới là snapshot lịch sử.

**Hiện hành 28/11 sau mốc 5:** **S5 TECHNICAL_DONE_REVIEW_BROWSER_PENDING**. [Hôm nay → ca → nhu cầu/lựa chọn → quote/diff/confirm → care/handoff/task; cách thử và checklist S6](sales-s5-journey.md). [183+7 test, 104 DOM/HTTP, restart S3/S4, 72 tệp bảo vệ giữ hash](../evaluation/results/sales-workflow/s5-checks.json). Queue theo trạng thái thực, một hành động chính, giữ draft/reload/409/quota và receipt retry. Góc thử synthetic riêng, expected ngoài runtime. **Visual NOT_VERIFIED** vì browser host unavailable; ma trận 1440/768/390/360, zoom 200%, bàn phím/tray/reduced motion chuyển vào checklist S6. Không thêm giọng shop/ưu tiên hàng/F10. Coverage vẫn 30 technical/2 partial/4 chưa làm/0 reviewed; model/reviewer/holdout/public host mở. **Đi tiếp mốc 6/S6**, không làm lại P0 đã qua. Các khối S1–S4 dưới đây là snapshot lịch sử.

**Cập nhật hiện hành 28/11 sau mốc 4:** **S4 TECHNICAL_DONE_REVIEW_BROWSER_PENDING**. [Care/case/handoff/UI/lifecycle/reopen](sales-s4-care.md), [176+7 test, 85 DOM/HTTP, restart S4/S3 và bảo toàn 58 tệp](../evaluation/results/sales-workflow/s4-checks.json). P0 F09 đạt kỹ thuật; phần thêm đã làm là task thủ công có owner/hạn và gap review cơ bản. **F10 extraction chưa làm**, SF31–SF34 không tính pass. Coverage **30 technical, 2 partial, 4 chưa triển khai; 0 reviewed** (P0 28/30, P1 2/6). Đi tiếp **mốc 5/S5**. Model/reviewer/holdout/visual/public host vẫn mở; các cập nhật S1–S3 phía dưới giữ làm snapshot lịch sử.

**Cập nhật 28/11 sau mốc 3:** S0 DONE_LOCAL_CONTRACT; S1 TECHNICAL_DONE_REVIEW_PENDING; S2 TECHNICAL_DONE_MODEL_REVIEW_PENDING; **S3 TECHNICAL_DONE_REVIEW_BROWSER_PENDING**. [Quote/diff/revalidate/atomic idempotent confirm và đầu vào S4](sales-s3-quotes.md), [156+7 test, 18 ca Decimal service/API, 58 DOM/HTTP, restart HTTP](../evaluation/results/sales-workflow/s3-checks.json). F07 so hữu hạn theo payable được thêm sau P0; core/replay cũ và DB/server user/S1/S2 giữ nguyên. [Coverage](../evaluation/sales-workflow/coverage.md): 23 kỹ thuật, 2 partial, 11 chưa triển khai, 0 reviewed pass. Đi tiếp **mốc 4/S4**; model/reviewer/visual/public host vẫn mở. Các mục còn lại là thiết kế, không mặc nhiên đã triển khai.

## 1 Điểm nổi bật cần chứng minh

**Một ca bán hàng nối được nhu cầu, lựa chọn, tổng tiền và việc tiếp theo.** Khách sửa yêu cầu thì lựa chọn phụ thuộc được xét lại. Giá, tồn hoặc điều kiện ưu đãi đổi thì người bán thấy thay đổi trước khi tạo đơn nháp. Khi chuyển người, người nhận biết khách cần gì và phần nào chưa giải quyết.

Sự phong phú đến từ các cách xử lý trong cùng công việc: thiếu thông tin, không có hàng phù hợp, khách đổi ý, báo giá thay đổi, hỏi sau mua và hẹn xử lý. Không mở thêm POS đầy đủ, thuế, kế toán hay đa kênh trong vòng thi này.

| Luồng hiện tại | Cải tiến cần xây | Lợi ích cần đo |
|---|---|---|
| Tin nhắn vào một lần, lọc giá từng món | Nhu cầu nhiều lượt, phân biệt ngân sách mỗi món với tổng giỏ và cả ship | Giữ đúng yêu cầu, giảm hỏi lại; không đánh đổi độ đúng để hỏi ít |
| So sánh thuộc tính chung | Giải thích phương án đáp ứng, vi phạm hoặc chưa rõ điều gì trong nhu cầu | Người bán kiểm tra được lý do |
| Tổng đơn chỉ là tiền hàng | Quote có phí, ưu đãi, trạng thái và kiểm tra lại trước xác nhận | Tổng đúng, phát hiện thay đổi, không tạo nháp trùng |
| Care theo policy dạng chuỗi | Case gắn đơn, phiên bản policy, nguồn và việc tiếp theo | Bàn giao đủ ngữ cảnh, không hứa quyền lợi ngoài dữ liệu |
| Task nhập tay và checklist trường trống | Task đề xuất có bằng chứng; gap gắn câu hỏi thực phát sinh | Việc có người nhận, dữ liệu thiếu có đường bổ sung |

## 2 Các tính năng đã hoàn thiện thiết kế

Các ID F giữ theo [spec](sales-feature-spec.md). P0 phục vụ luồng bắt buộc. P1 chỉ triển khai sau khi P0 qua kiểm tra.

| Ưu tiên và tính năng | Trải nghiệm cụ thể | Dữ liệu và xử lý | Điều kiện nhận |
|---|---|---|---|
| P0 · F01 · Thẻ nhu cầu có thể sửa | Hiện “đã biết”, “cần hỏi”, “khách vừa sửa”; mở câu nguồn hoặc sửa có ghi nhận | Message có role/time; slot typed với evidence, hard constraint và preference riêng | Sửa model/budget làm state phụ thuộc mất hiệu lực; draft AI không thành fact khách |
| P0 · F01 · Một câu hỏi kế tiếp | Chỉ ra thông tin đang ngăn chọn hàng/tính tổng; có “khách chưa biết” | Rule ưu tiên xung đột → điều kiện sử dụng → budget/ship cần thiết; model đề xuất slot/câu chữ | Không hỏi lại field đã biết; đủ dữ kiện thì chọn hàng; không ép điền mọi field |
| P0 · F02 · Lý do chọn và loại | So 2–3 món theo nhu cầu; mở “vì sao món này chưa phù hợp”; no-match vẫn có bước tiếp | Constraint `pass/fail/unknown`, fact refs; loại hard fail trước xếp hạng | Không tự nới budget/model, không coi unknown là đạt; đánh đổi khớp facts |
| P0 · F04–F06 · Báo giá và bảng thay đổi | Hiện hàng, ship, giảm, tổng và phần chưa rõ; trước xác nhận hiện điều gì đổi | Quote bằng code, version/expiry, snapshot, revalidation và idempotency | Missing phí không thành 0; stale không được chốt; cùng key không tạo hai đơn |
| P0 · F09 · Phiếu bàn giao | Một màn hình gồm mục tiêu, đơn, điều đã làm, nguồn, phần thiếu, người nhận và bước tiếp | SupportCase có quyền và lifecycle; policy snapshot phù hợp thời điểm | Không lộ đơn khách khác; draft không là đã mua; không tự hứa hoàn/giao |
| P0 · S5 · Tác vụ chính theo trạng thái | Mỗi trạng thái có một nút chính: hỏi thêm, xem lựa chọn, tính quote hoặc chuyển người | Server trả state/reason; UI dùng nhãn tiếng Việt | Nút bị chặn có lý do/cách khắc phục; timeout/409 không mất nội dung sửa |
| P1 · F10 lite · Nhắc việc từ lời shop | Đề xuất việc kèm câu nguồn, người nhận và thời hạn cần xác nhận | Phân biệt customer request, staff message và assistant draft; due theo Asia/Saigon | “Chiều mai” không tự thành 14 giờ; chưa duyệt chưa vào việc đã hứa |
| P1 · F11/F12 · Việc mắc và dữ liệu thiếu | Queue cho biết thiếu gì; gap dẫn về câu hỏi và nơi sửa catalog/policy | Dedupe field/entity/evidence; owner/status; count từ log thực workspace | Không biến lời khách/AI thành policy; không gọi count synthetic là tần suất thị trường |
| P1 · F07 · So giỏ theo tổng tiền | Theo yêu cầu, so tối đa 3 giỏ và chênh lệch; nhận tại shop khi có policy | Dùng quote và tập thay thế hữu hạn; giữ món đã có/hard constraints | Thêm hàng đạt voucher nhưng tổng tăng phải ghi tăng; không gọi tối ưu toàn thị trường |
| P1 · F02 · Ưu tiên hàng do shop đặt | Loại khỏi gợi ý hoặc ưu tiên khi các phương án cùng phù hợp | Thiết lập có version; ưu tiên sau hard constraints; lưu lý do | Không đẩy món hết hàng/quá budget/chưa rõ tương thích thành phù hợp |
| P1 · S5 · Giọng trả lời của shop | Ngắn gọn/thân thiện, cách xưng hô, mẫu đã duyệt; xem trước | Cấu hình trình bày riêng facts/policy; kiểm tra giá, cam kết và nguồn | Đổi giọng không đổi tiền/policy hoặc tạo lời hứa; không cần fine-tune |
| P0 cho demo · S1/S5 · Góc thử tình huống | Chọn ca hướng dẫn và tạo workspace demo riêng; hiện mục tiêu/đầu vào | Inputs synthetic và event script tách expected; tạo mới thay vì reset | Không đưa label vào prompt; script không là kết quả app; event chỉ đổi demo được chọn |

F10 lite là phần thêm đầu tiên nếu quote/support ổn. F07, ưu tiên hàng và giọng shop có thể bỏ khỏi bản thi mà luồng P0 vẫn hoàn chỉnh.

## 3 Giao diện theo công việc của người bán

Giữ **Hôm nay** làm nơi vào việc, sau đó mở **một ca đang xử lý**. Desktop có hội thoại, thẻ nhu cầu/lựa chọn/báo giá và việc tiếp theo. Mobile đi theo thứ tự hội thoại → nhu cầu → lựa chọn → báo giá, tránh ép ba cột lên màn nhỏ. Catalog, policy và thiết lập ở khu vực riêng; nguồn mở theo nhu cầu.

| Trạng thái | Nội dung cần thấy ngay | Hành động chính |
|---|---|---|
| Mới nhận tin | Tin gốc, vai trò, khách/ca đang chọn | Chuẩn bị tư vấn |
| Thiếu thông tin quyết định | Một câu hỏi và lý do | Sao chép câu hỏi để người bán dùng |
| Đủ điều kiện chọn | 2–3 phương án, đáp ứng và đánh đổi | Chọn hàng để tính báo giá |
| Quote chưa đủ | Phần tiền hoặc điều kiện còn thiếu | Bổ sung dữ kiện hoặc chuyển người |
| Quote sẵn sàng | Tổng, phạm vi, thời điểm, giới hạn | Kiểm tra lại và tạo đơn nháp |
| Dữ liệu đã đổi | Giá trị trước/sau và tác động | Xem báo giá mới, xác nhận lại |
| Cần hỗ trợ | Policy/đơn có quyền, unknown, việc cần làm | Lập phiếu bàn giao |

Sao chép không đồng nghĩa đã gửi; tạo nháp không đồng nghĩa giữ tồn/thanh toán. Dùng nhãn kèm chữ, không chỉ màu. Chi tiết có nguồn, thời điểm và phần chưa rõ; schema/hash/trace đặt trong phần kỹ thuật.

Thông báo lưu/lỗi/đang xử lý phải đọc được bằng công nghệ hỗ trợ và không giật focus. Sticky cart/compare tray không che phần tử focus. Giữ form khi timeout/quota/version conflict; cho xem dữ liệu mới trước thử lại. Không tự lặp mutation sau timeout nếu chưa đối chiếu idempotency.

Visual QA khi có browser: desktop 1440, tablet 768, mobile 390 và 360 CSS px; zoom 200%, bàn phím, Escape/focus dialog, nguồn dài, reduced motion, empty/loading/error/unknown/stale. Đây là ma trận đề xuất, không phải chứng nhận WCAG. Browser thật hiện chưa xác minh; DOM không thay kiểm tra này.

## 4 Kiến trúc và dữ liệu để làm được

Giữ FastAPI, SQLite, model adapter, quota/cache và frontend hiện có. `sales-workflow-0.2` là schema đích cần thiết kế/migration ở mốc 1. Chưa cần vector DB, nhiều agent, fine-tune hay GPU thường trực. Model đọc ngôn ngữ/đề xuất có evidence; server tính tiền, lọc constraint, kiểm quyền và thực hiện transition.

| Phần cần thêm | Đầu vào sẵn có | Phần phải hoàn thiện |
|---|---|---|
| Catalog facts và offers | 16 SKU synthetic, facts nháp 5 sản phẩm/2 thiết bị, 11 nguồn | Adapter giữ provenance/review/unknown; typed attributes cho ngành demo; facts khác giá/tồn shop |
| Conversation và profile | 12 hội thoại starter, khách và message specs | Role/source/time, evidence refs, correction/invalidation; draft riêng |
| Quote và confirmation | 18 quote cases, 2 promotion, 4 vùng phí, engine cũ | Shipping/tax policy, status/expiry/version, atomic confirm và concurrency/idempotency |
| Care và bàn giao | 1 đơn lịch sử, 6 events synthetic, 8 policy | Historical/demo/draft order, event origin/time, policy lúc phát sinh, case lifecycle |
| Evaluation | 36 ca thiết kế, oracle Decimal, review queue | Coverage tới test cụ thể; expected trước output; holdout mới/review thật khi có |

Không nhập `labels`, expected recipe hoặc review queue vào context tư vấn. Không tự đổi 45 review task pending thành approved. Phát triển bằng fixture synthetic được; human review theo dõi riêng, claim sản phẩm thật phải có nguồn và người kiểm tra phù hợp. Reference chưa có giá/tồn không thành hàng có thể mua.

## 5 Bảy mốc phát triển còn lại

Giữ ID **S0–S7** đã có; gom S0/S1 vào một hội thoại, không tạo chuỗi M0–M7 trùng module ưu đãi. **6 + 8 + 9 + 6 + 5 + 10 + 4 = 48 giờ kỹ thuật, thêm 6 giờ dự phòng = 54 giờ dự toán còn lại.** Ước lượng này thay khung 52 giờ cũ, không cộng thêm; điều chỉnh sau đối chiếu code ở mốc 1. Thời gian chờ account/reviewer không nằm trong 54 giờ.

| Mốc và mapping | Đầu ra bắt buộc | Điều kiện nghiệm thu | Giờ dự toán |
|---|---|---|---:|
| 1 · S0/S1 · Nền dữ liệu và hợp đồng | Contract/schema/migration, importer preview, workspace demo mới, coverage/backlog data | Dry run không ghi; import không trùng/rò labels; nguồn/unknown đúng; workspace cũ đọc được; review pending rõ | 6 |
| 2 · S2 · Tư vấn có trí nhớ và lý do | Profile nhiều lượt, câu hỏi kế tiếp, shortlist constraint, thẻ nhu cầu/nguồn | Correction/không hỏi trùng/budget scope/unknown/no-match; refs hợp lệ; cô lập khách/ca | 8 |
| 3 · S3 · Quote và đơn nháp | Hàng–phí–giảm bằng code; version/expiry/diff/revalidate; atomic idempotent confirm; UI | 18 ca tiền service/API; stale/expiry/duplicate/concurrent; cùng key khác payload lỗi; không hứa giữ tồn/payment | 9 |
| 4 · S4 · Care và bàn giao | Policy/đơn/events đúng quyền, case/packet/lifecycle, UI; F10 lite nếu còn giờ | Không lộ chéo; thiếu nguồn không tự hứa; reopen giữ lịch sử; task nguồn/role/due nếu có | 6 |
| 5 · S5 · Trải nghiệm xuyên suốt | Hành động theo state, queue ca, góc demo riêng, copy giữ trạng thái, mobile/bàn phím | Nhánh demo qua DOM/HTTP; visual desktop/mobile khi có quyền; lỗi/409/quota không mất draft | 5 |
| 6 · S6 · Đo và phát hành thử | Coverage 36 ca, baseline cùng input, model thật/ledger, browser/người dùng, online/durability | Money/state/auth/idempotency không lỗi trong scope; report tử/mẫu/limits; URL public và restart/backup/restore đã thử; thiếu giữ gate mở | 10 |
| 7 · S7 · Đóng gói và bàn giao | README/guide/slide/video/ZIP/manifest theo Sales đã chạy | Khớp online, không secrets/runtime; guide ≤1 A4, slide ≤10 trang, MP4 ≤3 phút; chưa đủ không gọi ready/submitted | 4 |

Trạng thái hiện hành: **mốc 1/S2/S3/S4/S5 đạt kỹ thuật local, review/model/visual vẫn pending**. S0 DONE_LOCAL_CONTRACT; S1 TECHNICAL_DONE_REVIEW_PENDING; S2 TECHNICAL_DONE_MODEL_REVIEW_PENDING; S3/S4/S5 TECHNICAL_DONE_REVIEW_BROWSER_PENDING; S6 LOCAL_EVALUATION_DONE_EXTERNAL_GATES_PENDING; S7 PREPARED_INCOMPLETE. S6/S7 chưa đạt đầu ra online/AI/video đích. 45 review task gốc chưa được người thật duyệt, holdout độc lập vẫn thiếu. Counts technical/partial/reviewed giữ riêng trong coverage; không dùng số test nền thay 36 ca. F10 ngoài phạm vi; task thủ công/gap đã làm được mô tả riêng, không gọi toàn bộ P1 hoàn tất.

Mỗi mốc có một lát UI/API chạy được, evidence mới, giới hạn và bàn giao. Không để S2–S4 chỉ làm service rồi dồn mọi giao diện sang S5. Đường dẫn evidence tương lai đề xuất: `evaluation/results/sales-workflow/s2-checks.json`; không phải file đã có.

Coverage giữ đủ 36 dòng với trạng thái đạt/lỗi/chưa triển khai/không áp dụng có lý do. Ca P1 bị cắt không được tính pass; công bố tử/mẫu cho scope P0 trước khi chạy, giữ nguyên các lỗi đã quan sát. Không yêu cầu triển khai toàn bộ P1 chỉ để làm đủ số ca.

## 6 Lịch mục tiêu và cách cắt phạm vi

Theo [thể lệ chính thức](https://techday.momo.vn/assets/docs/the-le-cuoc-thi.pdf), hạn nộp là **03/12/2026 lúc 23:59:59, GMT+7**. Dùng quỹ tối đa 10 giờ/ngày người dùng nêu; điều chỉnh theo tiến độ thực, không bỏ kiểm chứng để giữ ngày dự toán.

| Ngày mục tiêu | Phân bổ kỹ thuật |
|---|---|
| 28/11 | Mốc 1: 6h; mốc 2: 4h |
| 29/11 | Mốc 2: 4h; mốc 3: 6h |
| 30/11 | Mốc 3: 3h; mốc 4: 6h; mốc 5: 1h |
| 01/12 | Mốc 5: 4h; mốc 6: 6h |
| 02/12 | Mốc 6: 4h; mốc 7: 4h; dự phòng: 2h; mục tiêu đóng băng tính năng |
| 03/12 | Dự phòng: 4h; phần quỹ còn lại để kiểm bài/truy cập/nộp, không thêm tính năng |

**Mở sớm từ mốc 1:** provider/model/tài khoản thật, cloud/URL và khả năng review. Chuẩn bị config/runbook trong lúc phát triển local; chưa có quyền không giả đã deploy. Không phụ thuộc Oracle/Modal/Kaggle hay API mạng xã hội được cấp kịp. Liệt kê bước tài khoản cần người dùng thực hiện, tiếp tục phần local độc lập.

Khi thiếu thời gian, cắt giọng shop/ưu tiên hàng → F07 → gap grouping nâng cao → commitment extraction. Giữ task thủ công/handoff P0. Thu hẹp compatibility xuống vài quan hệ có căn cứ. Không cắt revalidation/idempotency, quyền, unknown handling, model/online gates hoặc bộ bài nộp bắt buộc rồi gọi đủ điều kiện.

Hết dự phòng mà P0 chưa đạt thì cập nhật phạm vi/demo và trạng thái chưa đủ; không đổi fail thành pass. Sau hạn nộp tuân thủ không sửa bài và duy trì truy cập theo [competition](competition.md).

## 7 Nguồn lực và bằng chứng giá trị

Một người kỹ thuật làm code/integration. Thành viên kế toán phù hợp kiểm cơ sở tính/phí/giảm và hướng dẫn khi rảnh; giờ sẵn có chưa biết, không giao họ chứng nhận mọi compatibility hoặc giả đã review. Đội tự phối hợp shop/reviewer; agent không gửi tin ngoài.

API tổng khoảng 5 USD, trừ chi đã ghi ledger. Phân bổ đề xuất khi còn đủ: 0,50 USD smoke, 1,50 USD đánh giá, 2 USD demo/BGK, 1 USD dự phòng. Đây là trần chi, không phải giá provider/số lượt đảm bảo. Xác minh model/giá hiện hành, đo token/cost và dùng chung ledger; test double không thay model thật. Model lỗi vẫn xem/sửa profile/catalog, tính quote và làm case qua luồng thủ công có nhãn.

Đo cùng tác vụ với baseline retrieval/trả lời trực tiếp và checklist khi có người thử: thành công đúng, hỏi thừa/bỏ sót, constraint sai, quote sai, stale được phát hiện, công sửa, thời gian, token/USD. Synthetic chỉ cho kết luận kỹ thuật; phiên thật ghi thật. Không quy đổi thành doanh thu/conversion.

## 8 Quy tắc cho hội thoại triển khai mới

1. Đọc `HANDOFF.md`, kế hoạch này và tài liệu riêng trong prompt. Kiểm code/report trước khi chọn điểm bắt đầu; không làm lại phần đã đạt.
2. Giữ `.runtime/promotion.sqlite3`, token và server người dùng đang thử. Test DB/cổng tạm. Import/demo tạo workspace mới; migration có backup/readback, không reset toàn bộ.
3. Không sửa core/schema/replay ưu đãi để chứa Sales; dùng adapter. Không chạy builder ghi đè review thật; review nằm ngoài generated starter.
4. Không tự có merchant credentials/shopper auth/kênh gửi tin. Không biến copy thành sent, draft thành paid/reserved, manual event thành carrier event.
5. Tự xử lý lựa chọn triển khai thường lệ và hoàn tất phần được giao. Thiếu account/reviewer/browser thì làm phần độc lập, báo gate thiếu; không tạo kết quả thay thế.
6. Chạy test cần thiết; chỉ mở rộng khi có lỗi/rủi ro chưa giải quyết. Cập nhật evidence, trạng thái S liên quan, implementation và HANDOFF mỗi mốc.
7. Chỉ DONE khi chứng minh điều kiện nhận. Tách kỹ thuật đạt với review/model/browser/online còn chờ; không làm mất pending gate qua hội thoại.

Copy prompt trong [bộ prompt bảy mốc](sales-milestone-prompts.md). Mỗi prompt có điểm vào và đầu ra, không cần toàn bộ chat cũ.
