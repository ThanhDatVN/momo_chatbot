# Đối chiếu tiến độ và sửa độ mới của hội thoại · 28/11/2026

Phiên bản lát sửa: **`sales-0.3.0-conversation-freshness.1`**, trên app 0.3.0 / workflow 0.2. Đã đọc HANDOFF và tám tài liệu được yêu cầu, code/service/API/UI, fixtures, coverage và evidence S1–S7. Workspace không có `.git` hoặc `AGENTS.md` ở cây dự án/các thư mục cha đã kiểm tra; bản nguồn trước sửa lưu riêng ở `tmp/sales-freshness-before/`.

Ngày kiểm tra là **28/11/2026, Asia/Saigon (UTC+7)**. Phạm vi tiếp tục là cửa hàng bán lẻ nhỏ; phụ kiện điện thoại vẫn là giả định demo. Không mở POS/kế toán/kênh gửi tin hay F10 trong lát sửa này.

## Bảy mốc đối chiếu với triển khai

`TK` = có thiết kế; `Code` = có triển khai; `Auto` = kiểm thử tự động. Browser/người dùng, model thật và online được ghi riêng, không suy từ Auto. Các kết quả S1–S7 cũ là snapshot lịch sử; bằng chứng mới nằm ở [sales-freshness](../evaluation/results/sales-freshness/).

| Mốc | Đã chạy; TK / Code / Auto | Bằng chứng | Thiếu, lỗi và phụ thuộc | Browser/người dùng; model thật; online |
|---|---|---|---|---|
| 1 · S0/S1 | Import preview/create-only, migration opt-in, nguồn/unknown/replay; có / có / có | `test_sales_workflow`, importer DOM/HTTP; [S1](../evaluation/results/sales-workflow/s1-checks.json) | 45 review task pending, chưa có export shop thật; không chạy migration trên DB user | Chưa; không cần model để import; chưa |
| 2 · S2 | Hội thoại nhiều lượt, correction/evidence, câu hỏi, lựa chọn pass/fail/unknown; có / có / có | `test_consultation`, consultation DOM; [S2](../evaluation/results/sales-workflow/s2-checks.json) | **Phát hiện và sửa**: tin đã lưu nhưng chưa derive vẫn dùng hồ sơ cũ. SF12 vẫn partial, parser/compatibility giới hạn demo | Chưa; chưa; chưa |
| 3 · S3 | Quote/phí/voucher/diff/expiry, confirm atomic/idempotent; có / có / có | 18 ca Decimal API/service, quote DOM và restart; [S3](../evaluation/results/sales-workflow/s3-checks.json) | **Phát hiện và sửa**: confirm tạo nháp 320k sau tin sửa trần 100k chưa phân tích; cần review policy shop | Chưa; tiền do server, chưa tích hợp model thật; chưa |
| 4 · S4 | Đúng đơn/policy, case/lifecycle/bàn giao, task thủ công/gap; có / có / có | Care DOM/API/restart; [S4](../evaluation/results/sales-workflow/s4-checks.json) | F10 SF31–SF34 chưa triển khai; chưa staff RBAC/carrier/payment; task nhập tay không thay lời hứa trích tự động | Chưa; chưa; chưa |
| 5 · S5 | Hôm nay → ca → tư vấn → quote → nháp → chăm sóc, giữ draft/retry; có / có / có | Journey DOM và [S5](../evaluation/results/sales-workflow/s5-checks.json) | **Phát hiện và sửa**: quote/nút chính/queue vẫn trỏ trạng thái cũ khi còn tin chờ phân tích; mobile/zoom/phím/tray chưa visual QA | Chưa; chưa; chưa |
| 6 · S6 | Rules evaluation/baseline, ledger gate, candidate/restart/restore local; có / có / có trong scope local | [12 ca/49 assertion, report S6](../evaluation/results/sales-s6/report.json) | Provider/model/key/rates, reviewer/holdout độc lập, host/account/public URL/container/host recovery chưa có; SF36 partial | Chưa; chưa; chưa |
| 7 · S7 | Guide 1 A4, slide 9 trang, source ZIP/manifest đã kiểm snapshot; có / có / có cho gói cũ | [Checker S7](../evaluation/results/sales-s7/checks.json), [manifest](../.runtime/output-archive-2026-12-01/sales-s7/manifest.json) | PREPARED_INCOMPLETE; **ZIP/PDF cũ chưa chứa bản sửa này**, cần build/check lại bản mới trước phát hành. MP4 thật và URL còn thiếu | PDF đã render/xem; browser/người ngoài chưa; model chưa; online chưa |

## Lỗi ưu tiên và thay đổi

`ConsultationService.turn` commit tin trước khi chờ model/derive. Trước sửa, recommendation chỉ xét profile ID và fingerprint catalog. Khi request bị ngắt/chậm/lỗi sau append, profile cũ vẫn còn và quote mới/confirm vẫn coi hợp lệ. [Test trước sửa](../evaluation/results/sales-freshness/before-fix.log) ghi rõ confirm HTTP **200**, tạo nháp **320.000đ** sau tin đổi trần **100.000đ cả ship**. Đây là lỗi ràng buộc P0, được ưu tiên trước tính năng mới và đóng gói.

- `conversation_state.pending_message_ids` tính các tin customer/staff sau cursor recommendation đã commit cùng profile. Dùng thứ tự append, không dùng thời gian khách khai; unchanged profile vẫn có cursor mới. Assistant draft/system không là dữ kiện khách.
- API consultation trả `analysis_pending`/`pending_message_ids`; recommendation cũ được gắn stale. Quote GET là projection stale có lý do; queue ưu tiên phân tích tin. Các GET không ghi DB.
- Server chặn create/revalidate/revise/compare/confirm khi cần phân tích bằng HTTP **409 `conversation_analysis_required`**. Gate nằm trong transaction, sau auth và replay đã commit; không ghi order/receipt/audit dở dang. Replay đơn đã tạo vẫn trả đúng snapshot kể cả sau tin mới/restart.
- UI hiện cảnh báo “tin đã lưu chưa phân tích”, khóa lựa chọn/duyệt/confirm quote cũ, chuyển nút chính sang **Chuẩn bị tư vấn**. Nếu tab khác vừa ghi tin, 409 đọc lại state và giữ nội dung đang soạn. Người bán có thể chọn **Rules** rồi phân tích; ngân sách mới hoặc yêu cầu dừng phải áp dụng trước quote.
- Không thêm field persisted/schema/migration, không đổi tiền/replay của quote đã xử lý hết tin. Case/task/history, import/demo riêng, labels ngoài runtime và review pending giữ nguyên.

## Kiểm chứng và giới hạn

Lệnh tái lập: `python scripts/check_sales_freshness.py`. Runner dùng DB/cổng tạm và thư mục evidence mới, kiểm source đang phục vụ, toàn bộ Python/data, các bộ DOM/HTTP hiện có và lát lỗi mới, restart S3/S4 cùng hai replay ưu đãi. Kết quả thực đo cuối cùng ở [report.json](../evaluation/results/sales-freshness/report.json); log trước sửa được giữ riêng. Đây là kiểm kỹ thuật synthetic, không phải review hay holdout độc lập.

**Kết quả mới thực đo:** **198 Python +7 dữ liệu; 111 DOM/HTTP** (104 hồi quy +7 mới); tất cả qua, source JS serve đúng bytes, restart S3/S4 và hai replay cũ qua. **199 tệp bảo vệ giữ hash**. [S6 rules evaluation chạy lại](../evaluation/results/sales-freshness/paired-evaluation.json) đạt **12/12 ca, 49/49 assertion**, shared pre-event product 14/14 và baseline retrieval/template 9/14; không gọi đây là holdout mới, model hay phiên người dùng. [Coverage preservation](../evaluation/results/sales-freshness/coverage-preservation.json) kiểm 36 input/expected/status/review gốc không đổi.

Các nhánh riêng: input đang chờ model; quota/fallback; staff correction; timestamp cũ; budget giảm/0; yêu cầu dừng; assistant draft; ca khác; no-op derive không đổi quote; reload giữ draft; xác nhận từ tab cũ; rollback khi từ chối; replay sau restart. Harness UI chỉ append mà không derive trên DB tạm để mô phỏng ngắt request; không có endpoint test trong sản phẩm.

Browser đã thử inventory CUA và mở một tab IAB riêng; cả hai báo **browser access host unavailable**. Không điều khiển cửa sổ browser riêng đang dùng của người dùng. Không có screenshot, visual mobile/zoom/bàn phím, người dùng ngoài hoặc chứng nhận WCAG mới.

[Ledger canonical đọc-only](../evaluation/results/sales-freshness/environment.json): 0 call, 0 micro-USD charged/reserved trong trần chung 5.000.000 micro-USD. Không key/model/rates được cấu hình; **0 lần gọi model thật, 0 USD mới**. Test coroutine chờ/quota không là provider thật. Coverage giữ **30 technical full / 2 partial / 4 F10 chưa làm / 0 reviewed**, 45 review task gốc không đổi.

## Phát hành và việc tiếp theo

Đã mở lại [PDF thể lệ chính thức](https://techday.momo.vn/assets/docs/the-le-cuoc-thi.pdf) ngày 28/11: Điều 10/14 vẫn quy định hạn **03/12/2026 23:59:59 GMT+7**, duy trì tới hết **11/12**, không cập nhật bài đã nộp sau hạn. Chưa đến hạn đóng băng; tiếp tục sửa P0. Exam JSON không truy cập được bằng web tool trong phiên này; định dạng dùng lần đối chiếu S7 cùng ngày có [URL/hash](../evaluation/results/sales-s7/official-requirements.json), không nhận là đã tải mới lần nữa. Không submit/đăng ký/chấp nhận điều khoản hay gọi localhost là online.

1. Bản sửa có demo riêng **http://127.0.0.1:63239/sales-consult**, `python scripts/start_sales_freshness_demo.py` lấy/reuse URL, DB `.runtime/sales-freshness-demo.sqlite3`. Chọn **Tạo demo báo giá** rồi thử ca chính/sửa budget/dừng tư vấn. Không dùng server S6 cũ để kết luận đã có bản sửa (backend đang chạy giữ module cũ). Tình huống ngắt giữa lưu tin và derive tái lập bằng runner trên DB/cổng tạm; không cần làm hỏng server demo.
2. Khi có provider/key/model/rates, đối chiếu ledger và chạy runner model pin/attestation hiện có; giữ ngân sách demo ≥2 USD trong cap chung 5 USD.
3. Mở browser/host/reviewer/người ngoài thực sự, kiểm visual và độ bền online; SF12/SF36 và F10 giữ đúng scope gap tới khi có bằng chứng.
4. Tạo version gói S7 mới chứa bản sửa, build/check/render và đồng bộ URL/video/tài liệu/hash khi các đầu vào có thật. Giữ archive/evidence cũ; trạng thái vẫn PREPARED_INCOMPLETE.
