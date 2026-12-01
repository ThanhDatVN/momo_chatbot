# S7 · Bộ bài thi Sales và bàn giao

**Chú ý sau sửa P0 ngày 28/11:** source hiện hành là `sales-0.3.0-conversation-freshness.1`, [audit/evidence/cổng mở](sales-progress-audit-2026-11-28.md). ZIP/PDF/manifest trong mục này giữ nguyên như **archive trước sửa**, chưa chứa gate chống confirm quote khi tin mới chưa phân tích. Chưa coi archive khớp source mới; cần tạo version/build/check/render lại trước release. Không thay hash/ghi đè evidence cũ hoặc nâng READY/SUBMITTED. Chưa đến hạn 03/12 nên tiếp tục sửa lỗi trong scope được giao.

**28/11/2026 · `sales-0.3.0-s7-prep.1` · PREPARED_INCOMPLETE.** Sản phẩm app 0.3.0 có luồng Sales local; bộ bài thi này mô tả đúng phần đã chạy. Chưa có URL public, model thật, independent review, phiên browser/người ngoài, host recovery hoặc MP4 quay thật. Không READY/SUBMITTED; không điền form/chấp nhận điều khoản. Gói ưu đãi `output/submission` và candidate S6 giữ nguyên, không dùng thay bản Sales.

## Nguồn và phạm vi đã chốt

Đã tải/đối chiếu ngày 28/11: [thể lệ chính thức](https://techday.momo.vn/assets/docs/the-le-cuoc-thi.pdf) và [exam JSON](https://techday.momo.vn/content/exam.json), HTTP 200; URL/hash/định dạng/hạn ở [official-requirements.json](../evaluation/results/sales-s7/official-requirements.json). Guide PDF ≤1 A4 có URL hoạt động và truy cập demo nếu cần; source ZIP kèm README/khai báo; slide PDF ≤10 trang; MP4 ≤180 giây quay sản phẩm chạy thật. Sản phẩm phải trực tuyến, AI có giá trị cốt lõi. Hạn nộp **03/12/2026 23:59:59 GMT+7**, duy trì tới hết **11/12/2026**, không sửa bài sau hạn. Hạn đăng ký 27/11 đã qua; trạng thái đội đã đăng ký chưa có bằng chứng, không suy đoán.

Phần vấn đề dựa trên tài liệu nhà cung cấp, không phải phỏng vấn shop hay số đo thị trường: [Shopify Inbox](https://help.shopify.com/en/manual/inbox/chat-settings-and-appearance/suggested-replies) mô tả kiểm câu trả lời AI/dữ liệu đủ; [Shopify draft orders](https://help.shopify.com/en/manual/fulfillment/managing-orders/create-orders/create-draft) phân biệt nháp/phí/giảm; [Gorgias AI Agent](https://docs.gorgias.com/en-US/ai-agent-explained-497772) mô tả chuyển người. Slide ghi nguồn và liên kết. Khác biệt được trình bày là cách nối nhu cầu có nguồn → constraint → quote kiểm lại → việc tiếp theo; không tuyên bố độc quyền hoặc vượt đối thủ qua benchmark chưa chạy.

## Artifact Sales

| Artifact | Nội dung/trạng thái |
|---|---|
| [README cho BGK/đội](../.runtime/output-archive-2026-12-01/sales-s7/README.md) | Cách thử local và chạy sạch; URL public/tài khoản online **chưa có** |
| [Guide PDF](../.runtime/output-archive-2026-12-01/sales-s7/huong-dan-sales.pdf) | 1 A4, luồng chính/thiếu/đổi giá/bàn giao, giới hạn local |
| [Slide PDF](../.runtime/output-archive-2026-12-01/sales-s7/slide-sales.pdf) | 9 trang, vấn đề/giải pháp/quy trình/kiến trúc/data/AI/kết quả và cổng mở |
| [Source ZIP](../.runtime/output-archive-2026-12-01/sales-s7/source-sales.zip) | Allowlist có code/lock/tests/data/evaluation/deploy/license, README Sales tại root, SOURCE-MANIFEST.json từng tệp |
| [Manifest](../.runtime/output-archive-2026-12-01/sales-s7/manifest.json) | Version, SHA-256/bytes, URL null, video false, ready/submitted false |
| [Khai báo tài sản](../.runtime/output-archive-2026-12-01/sales-s7/ASSETS.md) | Thư viện, công cụ AI, tài sản nền, quyền public/synthetic/shop, không tích hợp MoMo thật |
| [Runbook](../.runtime/output-archive-2026-12-01/sales-s7/RUNBOOK.md) | Triển khai Sales cô lập, quota/cache/volume/health/recovery và duy trì bản chốt |
| [Kịch bản video](../.runtime/output-archive-2026-12-01/sales-s7/video-plan.md) | 170 giây đề xuất, **không phải footage/MP4** |
| Nguồn tài liệu | [guide JSON](../.runtime/output-archive-2026-12-01/sales-s7/guide-content.json), [slide JSON](../.runtime/output-archive-2026-12-01/sales-s7/slides-content.json); chỉnh nguồn rồi build lại |

MP4 chưa được tạo vì browser access host unavailable, không có footage thật. Không dựng video slide để thay bằng chứng chạy sản phẩm. URL localhost `http://127.0.0.1:53599/sales-consult` chỉ dành máy chạy backend; không là URL cho BGK từ ngoài. Không tạo tài khoản/mật khẩu public giả. Mỗi thao tác demo tạo workspace synthetic riêng và capability trong trình duyệt; không chia sẻ token cửa hàng đang dùng.

## Cách thử và kiểm chứng

Luồng đề xuất thống nhất UI/README/guide/slide: **Tạo demo báo giá** → C20 A + C–C → vùng A/voucher phần trăm/ngữ cảnh và policy synthetic chủ động → 320.000đ → Demo tăng giá → kiểm lại/diff 330.000đ (+10.000đ) → duyệt lại/confirm một đơn nháp → chăm sóc cùng ca/đơn → phiếu bàn giao/task nội bộ. Góc thử `need_model`, `wrong_case`, `correct_model`/`lower_budget` cho thiếu dữ liệu/no-match/sửa yêu cầu. Copy chưa gửi, draft chưa trả/giữ hàng, task nội bộ chưa liên hệ khách.

```powershell
# Build artifact từ nguồn Sales, không dùng build_submission.py của gói cũ.
python -m pip install -r requirements-artifacts.lock
python scripts/build_sales_submission.py
python scripts/check_sales_submission.py
# Chỉ reuse acceptance nếu input app/test/data/evaluation giữ hash:
python scripts/check_sales_submission.py --reuse-acceptance
```

Builder không có thao tác submit/upload/accept terms, luôn để PREPARED_INCOMPLETE khi cổng chưa qua. Checker giải nén ZIP vào TemporaryDirectory, dùng DB/cổng mới; kiểm CRC/hash/path/allowlist, PDF/count/A4/Unicode và bản review PDF đúng hash; `pip check` và so từng version với lock. Chạy `check_sales` trên code giải nén, hai replay ưu đãi, HTTP quote/draft/case/task, kill/restart/backup/restore/auth/cache/idempotent receipt. Python dùng **venv sạch đã tạo ở mốc trước**, không gọi là cài venv mới trong S7. Test DOM dùng node_modules hiện có ngoài ZIP qua NODE_PATH; máy mới cần `npm ci`. Không tuyên bố offline/fresh-download/container verification. Kết quả đo nằm ở [checks.json](../evaluation/results/sales-s7/checks.json) và log kèm.

S6 là nguồn số liệu sản phẩm: 188 Python +7 data, 104 DOM/HTTP, 12/12 ca synthetic mới và 49/49 assertion. 36 dòng coverage =30 full technical +2 partial SF12/SF36 +4 F10 chưa triển khai; reviewed 0/36. Chỉ so 14 kiểm tra chung cùng packet: product 14/14, retrieval/template 9/14. Đây không phải baseline LLM/người bán hoặc ưu thế task đầy đủ. Bốn reserved case chưa chạy cần reviewer viết expected độc lập trước output. Không có claim-rate free-text, thời gian/công sửa người thật, token/cost/latency model thật. Chạy test mới không thay nhãn reviewed/holdout. S7 kiểm lại code và evidence S6 giữ hash để dùng lại 104 ca DOM, không nhận đã chạy mới toàn bộ 104 ca.

Guide và cả 9 slide đã render PNG bằng PyMuPDF (Poppler không có), agent xem từng trang: chữ Việt, bố cục, giới hạn, tổng tiền và mẫu số rõ; [PDF visual review](../evaluation/results/sales-s7/pdf-visual-review.json). Đây là review tài liệu, không là visual QA sản phẩm hoặc review độc lập của người thật. Browser host lỗi ở lần kiểm S7; không có screenshot, thao tác bàn phím/zoom/tray, video hay phiên người ngoài. [Gates](../evaluation/results/sales-s7/s7-gates.json). [Đối chiếu artifact cũ](../evaluation/results/sales-s7/archived-artifacts-review.json) ghi phần tái dùng và phần không phù hợp với Sales.

Source ZIP loại `.runtime`, secrets/token thật, DB/SQLite, private env, venv, node_modules, cache, binary/footage và tài liệu cũ dạng PDF/ZIP. Public facts chỉ metadata/trích cấu trúc và URL, synthetic được ghi nhãn; không có dữ liệu shop thật. Labels có trong thư mục evaluation của **source nghiên cứu** để tái lập, không vào runtime/prompt/Docker. Docker chỉ copy 15 Sales runtime input. Khai báo quyền vẫn cần người trong đội xác nhận; kiểm pattern secret/hash không thay xác nhận pháp lý/tác giả.

## Các cổng phải đóng trước READY

| Cổng | Hiện trạng | Bằng chứng phải bổ sung |
|---|---|---|
| Local/source/PDF | Có artifact và checker riêng | checks.json qua, manifest khớp bản cuối |
| Online/tài khoản demo | Chưa có | HTTPS không phụ thuộc laptop, giờ kiểm từ mạng ngoài, truy cập demo cô lập |
| Browser/người ngoài | Chưa thực hiện | Ma trận 1440/768/390/360, zoom 200%, phím/Escape/trả focus/tray/status/reduced motion; phiên thật có người/vai trò/input/thời gian/lỗi |
| Model/AI core | NOT_RUN | Provider/model snapshot/prompt pin, docs/giá hiện hành, token/cost/latency/ledger thực trong cap tổng 5 USD; giữ ngân sách BGK |
| Review/claims | 0/36 reviewed | Người thật review đúng phạm vi, dữ liệu/policy/hard constraint; expected reserved trước output; không tự đổi 36 dòng thành pass |
| Container/host recovery | Chỉ config/local HTTP | Image/source digest, restart/reboot, backup/restore trên volume/host thực, auth/receipt/quota bền |
| MP4/đối chiếu UI | Chưa footage | File ≤180s quay bản thật, metadata/hash, xem hết/kiểm audio/chữ/secret và nội dung khớp guide/slide/source |
| Đội/quyền/submission | Chưa xác nhận | Registration/identity/quyền tài sản, owner/người dự phòng/cost, tự nộp và giữ biên nhận |

## Runbook duy trì truy cập bản chốt

1. **Trước quay/nộp:** đội chỉ định operator và người dự phòng thật, host/domain/budget được duyệt. Dùng [runbook S6](sales-s6-runbook.md), `deploy/sales.compose.yaml` và `.env.sales.example`; secrets chỉ trên host, một replica, app/ledger canonical trên `/state`, volume demo riêng. Không di chuyển DB người dùng local hoặc reset ledger cap 5 USD. Kiểm quotas/rate/timeout/cache và headroom trước demo; thiếu quota báo đúng, không đổi sang output mẫu rồi gọi là AI.
2. **Nghiệm thu ngoài:** ghi URL, giờ GMT+7, image/source/manifest hash, thiết bị/mạng/operator. `/health`, `/ready`, UI/assets và mỗi nhánh README chạy từ browser thật. Không password/token trong PDF/MP4/log; demo account nếu cần phải được kiểm rồi hướng dẫn kênh truy cập phù hợp. Tạo demo mới thay reset shop. Chạy restart/reboot/restore với snapshot/receipt/case/task/cache/ledger đối chiếu; kiểm restore hold trước bật lại paid calls.
3. **Đóng băng:** cập nhật URL/evidence/model/review và MP4 đúng thực tế; build lại PDF/ZIP/manifest, render và kiểm hash/replay; giữ bản quay gốc riêng. Đội xem đủ 1 A4/9 slide/≤180s và nội dung thống nhất với UI. Giữ bản release immutable có source hash, image digest, manifest và backup riêng. Source ZIP không chứa backup/secrets. READY chỉ khi có evidence; SUBMITTED chỉ sau biên nhận từ nền tảng chính thức của đội.
4. **Sau nộp tới hết 11/12:** không cập nhật/thay bài sau 03/12 23:59:59. Operator kiểm từ mạng ngoài ít nhất mỗi 4 giờ trong thời gian chấm và trước demo: TLS, `/ready`, disk, quota còn lại, latency/lỗi. Chọn lịch/retention backup thật và kho riêng có quyền. Log chỉ request ID/route template/status/latency; không body/token. Nếu lỗi, khôi phục đúng image/source của bản nộp, không sửa tính năng hoặc đổi nội dung; giữ log sự cố/giờ khôi phục và làm theo BTC nếu cần. Restore ledger giữ hold cho tới đối soát; không mở cap mới theo DB. Nếu không hồi phục được đúng bản, operator báo tình trạng thật qua kênh BTC theo quyền đội; agent chưa gửi gì.

## Bàn giao thao tác cuối của đội

- Xác nhận registration, thông tin đội/quyền source/dữ liệu/AI/thư viện và owner/người dự phòng; không mặc định phần nền được viết trong thời gian thi.
- Hoàn tất host/URL/volume/secrets và model thật theo ledger; đo/review/gỡ các gap bắt buộc hoặc thu hẹp claim đúng luật. Không bỏ cổng online/AI core chỉ vì test local qua.
- Làm browser QA và một phiên người ngoài có ghi nhận, xác minh demo/link từ mạng ngoài và khi laptop dev tắt.
- Quay MP4 thật theo video-plan, kiểm ≤180s; đồng bộ literal URL, tài khoản, source/image/model/prompt version và số liệu trong toàn bộ tài liệu/video/UI.
- Build/check/render bản cuối; đội tự nộp đủ file đúng hạn, giữ biên nhận/hash/URL và vận hành bản chốt tới hết TechDay. Prompt này không cấp quyền nộp hoặc chấp nhận điều khoản.
