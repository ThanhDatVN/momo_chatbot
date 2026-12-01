# Mốc 5/S5 · Trải nghiệm xuyên suốt

**Bổ sung hiện hành 28/11:** [audit/freshness.1](sales-progress-audit-2026-11-28.md) thêm cảnh báo tin đã lưu chưa phân tích, khóa quote/lựa chọn cũ và ưu tiên Chuẩn bị tư vấn trong Hôm nay/tray. 409 do tab khác vừa ghi tin đọc lại state, giữ tin/correction/form; Rules phục hồi áp budget/stop trước tạo nháp. [111 DOM/HTTP và 198 Python/7 data](../evaluation/results/sales-freshness/report.json), [kiểm bàn giao/source/demo](../evaluation/results/sales-freshness/delivery-checks.json). Visual/mobile/zoom/phím/browser/người ngoài vẫn chưa xác minh; các counts S5 phía dưới là snapshot trước sửa.

**28/11/2026 · S5 TECHNICAL_DONE_REVIEW_BROWSER_PENDING.** Giao diện chạy local, nghiệm thu kỹ thuật synthetic; visual/browser, model thật, reviewer, holdout và public hosting còn mở. [Evidence tổng](../evaluation/results/sales-workflow/s5-checks.json), [19 nhánh S5](../evaluation/results/sales-workflow/s5-regression/s5-journey-dom.json), [trạng thái browser](../evaluation/results/sales-workflow/s5-browser-status.json).

## Kết quả và phạm vi

Đã kiểm S2–S4 qua lại service/API, các bộ DOM/HTTP tư vấn/quote/care/thư viện và restart S3/S4. Giữ các tiện ích nền: tìm/lọc, so sánh ba món, mẫu/undo, giỏ và followup legacy. Không migrate/reset/restart DB/server người dùng hoặc S1–S4; 72 tệp được chụp hash trước khi sửa giữ nguyên, gồm runtime, dữ liệu/review và core ưu đãi. Workspace không có `.git`; bản nguồn UI trước phiên lưu riêng trong `tmp/s5-source-before/` để đối chiếu.

| Phần | Hành vi đã chạy |
|---|---|
| Hôm nay | `GET /api/sales/{wid}/desk`, Bearer scoped; projection chỉ đọc từ một snapshot workspace. Queue có thiếu dữ liệu, quote stale/hết hạn, chờ shop và task confirmed quá hạn. Có lý do, người nhận, thời điểm và hạn; task done/cancelled không tính quá hạn |
| Một ca | Mở đúng khách/hội thoại; nav Hội thoại → Nhu cầu → Lựa chọn → Báo giá → Chăm sóc. Từ nháp chuyển care mang đúng mã đơn mới, vẫn ghi rõ chưa thanh toán/giữ tồn |
| Hành động chính | Một nút nhấn trong tray: nhập/phân tích, chép câu hỏi, xem lựa chọn, tính/sửa/kiểm quote, xem và duyệt, confirm nháp, lập/nhận bàn giao hoặc xem task. Có lý do chưa chốt và đường bổ sung/chuyển người |
| Thẻ và nguồn | Giữ pass/fail/unknown, câu nguồn và thời điểm. Chi tiết record, snapshot và diff kỹ thuật trong phần mở rộng. Không đổi facts/policy hoặc tự nới hard constraints |
| Sao chép | Câu hỏi và packet dùng clipboard khi được browser hỗ trợ; thông báo “chưa gửi”. Không ghi sent, không có kênh gửi ra ngoài |
| Phục hồi | Tin, correction, lựa chọn trước quote, điều kiện quote, diff, form care và nội dung task/gap đang sửa được giữ theo workspace/ca. Sau reload không giữ dấu đã duyệt quote hoặc đã giải quyết case |
| Lỗi | Loading/aria-busy, status live, empty có bước tiếp; lỗi mạng/5xx/quota/409 giữ form. Queue lỗi giữ snapshot có nhãn cũ và chặn mở ca từ snapshot đó tới khi cập nhật |
| Góc thử | 40 kịch bản input-only đã có, thêm mục tiêu và các nhánh demo. Mỗi lần tạo workspace synthetic mới; event server chỉ được sửa demo synthetic đang chọn. Không đọc expected/labels vào runtime |

Giọng shop và ưu tiên hàng **chưa thêm**: giữ phạm vi P0 và các gate đang mở. F07 hữu hạn và task/gap thủ công S4 được giữ. F10 extraction/time window chưa làm; SF31–SF34 không tính pass.

## Retry và tương thích

Tin/correction giữ nguyên message ID và body sau mất response; khi người bán sửa nội dung trong lúc chưa rõ kết quả, UI đối chiếu thao tác cũ trước rồi giữ nội dung mới để người bán ghi tiếp. Không tự gửi lại trong nền. Import giữ identity/token/body trước POST và replay qua cơ chế create-only đã có, kể cả sau reload.

Quote create/revise/revalidate/context/demo-event/compare nhận thêm `idempotency_key` tùy chọn, tương thích caller S3 cũ. `quote_mutations` là receipt derived mới, không nhận từ importer. Auth → lookup receipt → kiểm payload → version/business gate → mutation + receipt + audit trong cùng `atomic_sales`; replay xảy ra trước gate version cũ, khác payload trả 409. Confirm giữ receipt S3 riêng và semantics đơn nháp. Đã thử concurrency, rollback receipt và replay sau mở lại SQLite. Mã thao tác và nguyên body được giữ ở browser nếu mất response/5xx/429; lỗi xác định 4xx cho phép đối chiếu/reload trước lần thử mới. Không mở quota riêng cho model.

Importer strip các default rỗng khi đối chiếu digest S1/S2/S3/S4; vẫn từ chối derived receipts không rỗng. Không chỉnh receipt đơn cũ hoặc nâng đơn legacy thành paid/quote ready.

## Cách thử

```powershell
python scripts/start_sales_s5_demo.py
# URL phiên này: http://127.0.0.1:51900/sales-consult
python scripts/check_sales.py --output-dir evaluation/results/sales-workflow/s5-regression
python scripts/check_sales_s5.py --reuse-base
# Hoặc chạy toàn bộ bằng: python scripts/check_sales_s5.py
```

DB demo `.runtime/sales-s5-demo.sqlite3`, metadata `.runtime/sales-s5-server.json`; rules/fallback, không paid model. `--fresh` mở cổng mới và giữ server trước. Server legacy 8000 và S1–S4 giữ nguyên; thử endpoint mới trên server S5.

1. **Happy path:** Tạo demo báo giá → Hôm nay/mở ca → chọn C20 A + C–C → vùng A, voucher phần trăm → điền ngữ cảnh giả lập và chủ động chọn policy synthetic → 320.000đ → xem/duyệt → xác nhận một đơn nháp → chăm sóc cùng ca → điền người ghi/vấn đề/lý do/việc tiếp theo → lưu packet → nhận việc → tạo task nội bộ.
2. **Thiếu dữ kiện:** Góc thử `need_model` → một câu cần hỏi và lý do → sao chép, vẫn chưa gửi. Ghi câu trả lời khách; không cần hỏi lại budget đã biết.
3. **No-match:** `wrong_case` → không có ốp đúng model trong tập đang xét, giữ ràng buộc → lập bàn giao. `lower_budget`/`correct_model` → xem thay đổi và lịch sử nhu cầu.
4. **Stale:** Demo tăng giá → nút kiểm tra lại → 320.000đ → 330.000đ; reload vẫn có diff, phải duyệt lại. Demo hết hàng chặn nháp. Confirm server luôn revalidate.
5. **Bàn giao:** packet phân biệt yêu cầu khách/shop đã xác nhận, đơn nháp/historical và policy. Chép packet chưa gửi. Task quá hạn xuất hiện ở Hôm nay; hoàn thành/hủy có lý do thì hết quá hạn, không tự là đã liên hệ khách.
6. **Lỗi:** ngắt response sau commit hoặc trả 429/409 theo harness S5; sửa nội dung/reload/thử lại. Harness chỉ giả lỗi transport, không phải bằng chứng provider thật.

## Kiểm tra và giới hạn QA

**183 test Python + 7 dữ liệu; 104 tình huống DOM/HTTP** (19 mới + 85 hồi quy), nguồn asset HTTP khớp, restart care/quote và hai replay ưu đãi cũ. [CSS parser bốn stylesheet qua](../evaluation/results/sales-workflow/s5-style-checks.json), [demo HTTP ready/asset](../evaluation/results/sales-workflow/s5-demo-http.json), [liên kết tài liệu](../evaluation/results/sales-workflow/s5-doc-checks.json). Tests chạy DB/cổng tạm; không người dùng/reviewer/model thật, 0 API charge.

DOM đã kiểm một primary action, status role/live region, mở nguồn/Escape/trả focus, phục hồi form, retry và chuyển đúng ca. CSS có responsive 1100/900/650/500, fixed tray theo chiều cao thực qua ResizeObserver, scroll padding/margin tránh che focus, và reduced motion. **Đây là kiểm tra code/DOM, chưa chứng minh layout hoặc công nghệ hỗ trợ trên browser thật.**

Browser inventory và tạo tab Chrome riêng đều trả `The browser access host is unavailable`. Không đọc các phiên web riêng đang mở. Visual QA còn mở toàn bộ ma trận: desktop 1440, tablet 768, mobile 390/360 CSS px; zoom 200%; Tab/Shift-Tab/Enter/Space, Escape/trả focus; nguồn dài, tray, status, reduced motion; empty/loading/error/unknown/stale. Không có screenshot hoặc claim WCAG mới.

Lỗi đã phát hiện và sửa: digest import với default mới; primary không cập nhật sau tick duyệt quote hoặc lần đầu mở care; khách từ scenario mở rộng không có trong starter; lựa chọn trước quote/diff sau reload; tin đầu mất response rồi người dùng sửa nội dung. Evidence cuối có danh sách và kết quả chạy lại.

## Checklist mốc 6/S6

- [ ] Chạy ma trận visual trên browser có quyền; ghi kích thước, zoom, bàn phím, focus và screenshot thật. Thử người bán/người ngoài và ghi lỗi quan sát, không dùng DOM thay thế.
- [ ] Lập holdout mới/review độc lập 36 ca. Giữ coverage 30 technical/2 partial/4 chưa triển khai/0 reviewed; SF12 và SF36 vẫn partial, F10 chưa làm.
- [ ] Cấu hình provider/model thật với ledger toàn dự án ≤5 USD, xác minh giá/quota trước bật, đo token/latency/cost và timeout/quota thực; không reset quota bằng đổi DB.
- [ ] Baseline cùng input, phép tính tiền độc lập và phiên người dùng thật; tách kết quả synthetic khỏi lợi ích thực đo.
- [ ] Chuẩn bị host/auth/URL có Python backend và volume bền; thử restart/backup/restore, token/access/export/replay trên bản sẽ phát hành. Chưa có public URL.
- [ ] Rà retention của draft/token trong browser theo thiết bị shop dùng, trước khi dùng dữ liệu khách thật; hiện vẫn seller desk Bearer, chưa staff RBAC.
- [ ] Chỉ sau các gate P0 mới cân nhắc giọng shop/ưu tiên hàng/F10; không đổi facts/policy/hard constraints để tăng số ca pass.
