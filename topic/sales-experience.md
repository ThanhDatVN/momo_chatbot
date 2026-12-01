# Giao diện và tiện ích của Trợ lý bán hàng

**Bổ sung hiện hành 28/11 · freshness.1:** [UI/API sửa P0 và bảng tiến độ](sales-progress-audit-2026-11-28.md), [111 DOM/HTTP +198 Python/7 data](../evaluation/results/sales-freshness/report.json). Tin đã lưu chưa phân tích có cảnh báo, quote/lựa chọn cũ bị khóa; Hôm nay/nút chính chuyển **Chuẩn bị tư vấn**. 409 từ tab khác đọc lại ca và giữ tin/correction/form đang soạn; chọn Rules để phân tích nếu AI lỗi. Reload không bỏ mất tin đã lưu, không tự tạo đơn. Assistant draft không là yêu cầu khách; no-op analysis không buộc đổi quote. Browser host vẫn unavailable, chưa visual/mobile/zoom/người dùng thật; không dùng 7 DOM mới thay kiểm trực quan. Demo bản sửa: `python scripts/start_sales_freshness_demo.py`. Các mục S5/nền sau đây là snapshot trước sửa.

## Hiện hành · mốc 5/S5 · 28/11/2026

**S5 TECHNICAL_DONE_REVIEW_BROWSER_PENDING.** [Luồng, cách thử và checklist S6](sales-s5-journey.md); [183 Python + 7 dữ liệu, 104 DOM/HTTP](../evaluation/results/sales-workflow/s5-checks.json). Hôm nay mở đúng ca → nhu cầu/nguồn → lựa chọn → quote/diff/duyệt/confirm nháp → chăm sóc/bàn giao/task nội bộ. Queue đọc trạng thái thật của workspace, lọc thiếu dữ liệu/báo giá cũ/chờ shop/quá hạn, có lý do/người nhận/thời điểm. Một hành động chính trong tray theo trạng thái; nguồn/snapshot kỹ thuật mở khi cần. Sao chép câu hỏi/packet vẫn “chưa gửi”; nháp vẫn chưa giữ tồn/thanh toán.

Tin, correction, lựa chọn trước quote, form điều kiện, diff và care drafts phục hồi reload. Timeout/5xx/429 giữ body/key để đối chiếu; 409 giữ form và hướng dẫn tải lại. Tin/correction không đổi ID sau mất response; nhập nội dung khác phải đối chiếu commit cũ trước. Import và các mutation báo giá có receipt/replay atomic; confirm S3 giữ nguyên. Các tiện ích legacy dưới đây vẫn qua 21 ca hồi quy; không reset cửa hàng đang dùng.

Demo riêng: `python scripts/start_sales_s5_demo.py` → **http://127.0.0.1:51900/sales-consult**. Góc thử có mục tiêu và 40 kịch bản synthetic input-only; tạo workspace mới mỗi lần. [19 nhánh nghiệm thu S5](../evaluation/results/sales-workflow/s5-regression/s5-journey-dom.json). Chưa thêm giọng shop/ưu tiên hàng hoặc F10 extraction; không đổi facts/policy/hard constraints.

**Visual QA chưa xác minh:** inventory và tạo tab QA riêng đều trả browser host unavailable; [ma trận còn mở](../evaluation/results/sales-workflow/s5-browser-status.json). DOM đã kiểm Escape/trả focus, primary/status và chuyển đúng ca; CSS có responsive, bù chiều cao tray và reduced motion. Desktop 1440/tablet 768/mobile 390–360, zoom 200%, bàn phím và công nghệ hỗ trợ trên browser thật vẫn cần làm ở S6. Không có screenshot hoặc chứng nhận WCAG mới. Phần dưới là snapshot UI nền 0.1, không thay trạng thái S5 này.

**27/11/2026 · UI revision `sales-experience-0.1`, backend app 0.3.0.** Đã triển khai các tiện ích dưới đây trên API/store hiện có. [Bằng chứng kiểm tra](../evaluation/results/sales-v1-checks.json): 93 test Python + 7 dữ liệu, **21 tình huống DOM/HTTP**, 0 lỗi client; core ưu đãi giữ hash. Đây chưa phải visual browser QA, thử người ngoài hoặc nghiệm thu toàn bộ [Sales feature spec](sales-feature-spec.md).

## 1. Căn cứ nghiên cứu và quyết định

| Nguồn chính thức đã đọc | Điều rút ra để thiết kế |
|---|---|
| [Shopify Sidekick suggestions](https://help.shopify.com/en/manual/ai-powered-tools/sidekick/pulse) | Thẻ gợi ý gắn dữ liệu và hành động xem xét trước. Với bản này, gợi ý trên trang Hôm nay chỉ là rule từ dữ liệu workspace, không tự gọi AI hoặc sửa shop |
| [Gorgias recommendations](https://docs.gorgias.com/en-US/how-shopping-assistant-recommends-products-4996877) | Tư vấn cần dựa ngữ cảnh và kiến thức sản phẩm. Bản này bổ sung so sánh facts và mẫu tình huống, chưa giả lập khả năng hiểu ngữ cảnh đa lượt hoặc dự đoán ý định mua |
| [W3C target size](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html) | Cần điều khiển đủ lớn/khoảng cách dễ bấm. Đã tăng nút chính, focus visible, nhãn điều khiển, skip link và reduced motion; chưa tuyên bố đạt toàn bộ WCAG |

Mục tiêu là giúp người bán biết việc nào cần làm, có thể cân nhắc lựa chọn và chuyển tiếp công việc dễ hơn. Chưa có phiên người dùng để kết luận mức tăng hiệu quả hoặc sự yêu thích.

## 2. Chức năng đã thêm

| Tiện ích | Hành vi có thật | Giới hạn giữ rõ |
|---|---|---|
| **Hôm nay** | Ba thẻ hành động theo số bản nháp stale, việc pending/overdue, trường giá/tồn thiếu; hàng đợi tối đa 4 task có thật | Không có doanh thu, conversion, xác suất mua hoặc số khách giả |
| **Checklist dữ liệu** | 5 mục: có sản phẩm, giá, tồn, ghi nguồn, policy; hiện số mục đã khai báo và phần cần bổ sung | Có dữ liệu/ghi nguồn không có nghĩa được người duyệt xác minh hoặc AI chính xác |
| **So sánh tối đa 3 sản phẩm** | Chọn từ catalog hoặc gợi ý; bảng giá đơn vị, tồn, nhóm, mô tả và nguồn hiện có; thêm hàng vào giỏ từ bảng | Không chứng nhận compatibility hoặc tính tổng giỏ/ship/voucher; null giữ unknown, hết hàng/thiếu giá chặn thêm |
| **4 tình huống soạn nhanh** | Tìm trong mức giá, khách phân vân, chọn quà, hỏi giá/tồn. Chỉ điền nội dung để người bán chỉnh, có hoàn tác | Chưa gọi model hoặc tự tạo phản hồi. Nếu đã viết thêm sau khi chọn mẫu, undo giữ phần mới thay vì ghi đè |
| **Tìm/lọc/sắp sản phẩm** | Tìm không dấu, lọc còn hàng/thiếu giá–tồn–nguồn/hết hàng/ngừng giới thiệu, sắp theo tên hoặc giá | 0 là giá đã có, null là chưa có; không đồng nhất unknown stock với còn hàng |
| **Lịch chăm sóc dễ theo dõi** | Lọc pending/overdue/today/done/khách đang chọn, ưu tiên quá hẹn và lịch gần; badge cập nhật từ task lưu thật | Dùng thời gian máy xem; chưa có notification ngoài app hoặc gửi tin tự động |
| **Từ phản hồi sang hẹn việc** | Chọn “Hẹn việc cần xử lý” để mở form chăm sóc và chuẩn bị tiêu đề, sau đó người bán chọn khách/thời gian/lưu | Chưa tự tạo task, trích lời hứa hoặc coi khách đã đồng ý liên hệ |
| **Giỏ có phản hồi rõ hơn** | Badge số lượng, chặn cộng vượt stock đã biết/999, giá 0 vẫn dùng được | Đơn vẫn là draft; tổng server hiện chỉ tiền hàng, chưa giữ hàng/payment |
| **Khởi đầu và điều hướng** | Hướng dẫn 4 bước, empty states, nhãn tiếng Việt, Ctrl K tới tìm sản phẩm, focus trở về nút khi đóng so sánh | Không thay quyền/token, dữ liệu hay chế độ AI của workspace |

## 3. Giao diện đã thay đổi

Thứ bậc rõ hơn: thanh điều hướng, thông tin cửa hàng, số liệu thực có, tác vụ chính và chi tiết. Giữ màu hồng nhấn, nền sáng và các thẻ màu dịu cho công việc khác nhau; dùng symbol SVG tự vẽ theo nhóm sản phẩm, không tạo ảnh hàng hóa giả.

Đã có responsive rules cho màn nhỏ, nội dung bảng so sánh cuộn ngang trong dialog, vùng bấm lớn hơn, focus rõ và reduced motion. Tên/miêu tả/nguồn từ người dùng được render bằng text nodes; không chèn HTML từ dữ liệu. Giá tối đa trong tư vấn được ghi rõ là **giá từng món**, tránh nhầm thành budget tổng giỏ.

Chưa đo bố cục/pixel bằng trình duyệt thật ở lần này: browser access host unavailable; `getApp` Chrome hết thời gian chờ cấp quyền. Không dùng kết quả JSDOM để tuyên bố visual/responsive QA đã qua. Kiểm tra read-only localhost xác nhận HTML mới và JS/CSS được phục vụ đúng bytes nguồn.

## 4. Cách thử nhanh

1. Mở `http://127.0.0.1:8000/`, tải lại trang; chọn tab **Hôm nay**. Workspace cũ giữ view/draft đang dùng, không tự bị chuyển trang.
2. Trong sản phẩm, chọn 2–3 món → mở bảng so sánh. Món thiếu giá/tồn vẫn hiện đúng thông tin thiếu. Đóng bảng để kiểm tra focus/khả năng dùng bàn phím.
3. Thử một tình huống tư vấn; sửa hoặc hoàn tác. Chỉ khi chọn chuẩn bị phản hồi mới gọi rule/model phù hợp chế độ.
4. Từ bản nháp còn hiệu lực chọn hẹn việc; kiểm tra form chưa tự lưu. Lưu task thủ công để thấy trong Hôm nay/lọc lịch.
5. Tìm sản phẩm không dấu, lọc dữ liệu thiếu và sửa khi có nguồn. Catalog/policy đổi tiếp tục làm bản nháp cũ stale theo backend.

Chạy acceptance bằng DB/cổng tạm riêng, không reset DB người dùng:

```powershell
python scripts/check_sales.py
```

Test thêm các ca: template undo không mất sửa mới, comparison max 3/unknown/focus, search không dấu, queue overdue, draft-to-task chưa tạo việc, giá 0 và không cộng vượt tồn, asset CSS được serve, IDs duy nhất. Parser CSS đã kiểm tra không có lỗi cú pháp trong môi trường hiện tại. 0 model call/0 USD phát sinh trong acceptance.

## 5. Điều cần kiểm tra trực quan khi có quyền

Kiểm tra desktop và mobile: chữ/nút không bị cắt; sidebar cuộn ngang đúng; focus/Tab/Escape của dialog hoạt động; bảng so sánh không kéo ngang cả trang; đọc được source/mô tả dài; số tiền/unknown rõ; người mới tìm thấy bước tiếp theo. Đồng thời chạy bằng bàn phím, thử độ zoom và reduced motion. Đây là checklist còn mở, chưa có người dùng đã thực hiện.

## 6. Tính năng thú vị kế tiếp sau phần nền

| Ưu tiên | Ý tưởng gắn với công việc | Phụ thuộc |
|---|---|---|
| P0 | Thẻ “mình đã hiểu nhu cầu nào”: đã có gì, thiếu gì, khách vừa sửa gì | Conversation/NeedProfile/evidence thật của F01 |
| P0 | Báo giá rõ và thay đổi trước chốt: thấy phần tiền/điều kiện đổi, xác nhận lại | Quote/ship/voucher/revalidation/idempotency F04–F06 |
| P0 | Phiếu bàn giao một màn hình với issue/order/policy/unknown/next action | Case + order access + source snapshots F09 |
| P1 | Gợi ý task từ điều shop đã hứa, giữ source/owner/due mơ hồ | Message roles và review F10; hẹn việc thủ công hiện tại chưa thay được |
| P1 | Giỏ thay thế theo tổng phải trả và món đã có | F07 sau quote, không coi đạt voucher là tiết kiệm |

Các phần tiếp theo đã có [thiết kế cải tiến và bảy mốc](sales-improvement-roadmap.md), [prompt triển khai](sales-milestone-prompts.md), cùng [spec](sales-feature-spec.md)/[data plan](sales-data-plan.md). Không đánh dấu hoàn tất từ tiện ích giao diện; cổng model/reviewer/public hosting vẫn riêng.
