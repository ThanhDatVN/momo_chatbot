# Prompt triển khai bảy mốc Trợ lý bán hàng

**Điểm vào hiện hành 29/11:** đọc [A1 đã tích hợp](sales-ai-a1.md), [kế hoạch](sales-development-plan-2026-11-28.md), R4a–R4c và HANDOFF. Demo A1 đã dùng Qwen3:4b thật để soạn nháp trong UI; tiếp tục sửa chất lượng/điều kiện tiền, trích slot còn fallback, thêm ca độc lập và thử người bán/visual. Giữ guard, không nới bằng chứng để model dễ qua. R4d archival/access/apply đối soát làm sau A1. Danh tính hiện owner cấp, chưa SSO; host/human và visual còn mở. Không nhảy thẳng prompt 6/7 theo snapshot cũ; các prompt S0–S7 bên dưới giữ làm lịch sử.

**27/11/2026.** Dùng lần lượt mỗi prompt trong một hội thoại mới tại workspace `C:\Users\thanh\OneDrive\Documents\GitHub\Momo`. Mở workspace trước rồi copy trọn một khối. Agent đọc trạng thái mới nhất, tiếp tục phần còn thiếu và cập nhật bàn giao; không mặc định hội thoại trước đã hoàn thành mốc.

[Kế hoạch và điều kiện nghiệm thu](sales-improvement-roadmap.md) là điểm tham chiếu chung. Dự toán còn lại 48 giờ kỹ thuật + 6 giờ dự phòng; dùng lại S0–S7 của Sales. Các prompt là **công việc tương lai**, không phải bằng chứng đã triển khai.

**Điểm tiếp tục mới nhất 28/11:** S1–S5 đạt kỹ thuật local, S6 còn external gates, S7 PREPARED_INCOMPLETE; [audit 7 mốc/bản sửa P0](sales-progress-audit-2026-11-28.md), [198+7 test/111 DOM mới nhất](../evaluation/results/sales-freshness/report.json). Đã sửa quote/confirm dùng profile cũ khi tin mới chưa phân tích. Dùng phần gate chưa đạt của **prompt 6/7**, không quay lại mốc 5 chỉ vì hướng dẫn cũ. Archive S6/S7 chưa chứa bản sửa, phải build/check version mới trước phát hành. Model/review/holdout/visual/online vẫn pending; coverage 30 full/2 partial/4 F10 chưa làm/0 reviewed. Giữ prompt trước làm tham chiếu; không làm lại importer/profile/quote/case hoặc migrate DB user.

## Mốc 1 Nền dữ liệu và hợp đồng

```text
Tiếp tục dự án Trợ lý bán hàng tại C:\Users\thanh\OneDrive\Documents\GitHub\Momo. Hãy thực hiện mốc 1, tương ứng S0/S1, tới code, kiểm tra và bàn giao; không dừng ở kế hoạch.

Đọc HANDOFF.md, topic/sales-improvement-roadmap.md (gồm quy tắc hội thoại mới), topic/sales-feature-spec.md, topic/sales-data-plan.md, data/sales/README.md và code app/sales cùng storage. Đối chiếu bản chạy/evidence; giữ phần đã đạt. Cửa hàng bán lẻ nhỏ đã chốt; phụ kiện điện thoại là giả định demo theo starter, không mở lại chọn đề tài.

Hoàn thành:
1. Chốt schema sales-workflow-0.2 và adapter/migration từ sales-workspace-0.1: typed facts/offers/policy, message role/time/evidence, profile, quote, case/task. Triển khai lát nền cần dùng ngay, không tạo hàng loạt API rỗng. Ghi rõ schema để các mốc sau bổ sung.
2. Importer có dry run/preview, lỗi theo field/source mapping; chỉ nhập inputs hợp lệ vào workspace demo mới, tránh nhập trùng. Giữ unknown/0/false, synthetic/public/review status. Labels/expected không vào runtime/prompt. Không đổi pending thành human approved.
3. Mở bộ dev theo 36 ca spec, mapping ca→fixture→expected độc lập→test/mốc. Holdout mới riêng; review packet cho người thật, không tự tạo tên reviewer. Không chạy builder ghi đè review.
4. Góc thử tạo được demo workspace riêng và đọc lại dữ liệu nhập. Liệt kê dependency provider/model, browser, host, review cần mở sớm; không lấy secrets ra output.

Nghiệm thu bằng DB/cổng tạm: dry run không ghi, import lặp không trùng, joins/source/labels đúng, dữ liệu lỗi không gây import dở dang, workspace cũ vẫn đọc được. Giữ server/DB người dùng. Chạy validator và test phù hợp.

Cập nhật evidence mới, topic/sales-local-implementation.md, S0/S1 trong topic/sales-assistant.md và HANDOFF.md: đã đạt gì, review còn chờ, lệnh chạy, file đổi và đầu vào mốc 2. Chỉ DONE theo roadmap; import/data validation không thay human review.
```

## Mốc 2 Tư vấn có trí nhớ và lý do

```text
Tiếp tục dự án tại C:\Users\thanh\OneDrive\Documents\GitHub\Momo, thực hiện mốc 2/S2 tới một lát tư vấn UI/API dùng được.

Đọc HANDOFF.md, topic/sales-improvement-roadmap.md và quy tắc chung, topic/sales-workflow-contract.md, evaluation/sales-workflow/coverage.json, topic/sales-feature-spec.md phần F01–F03, topic/sales-local-implementation.md, cùng models/service/assistant/API/static Sales. Kiểm đầu ra mốc 1; chỉ sửa dependency thiếu cần thiết, không viết lại nền đã đạt. Dùng DB/cổng demo riêng; không migrate workspace user.

Xây hội thoại có role/source/time và NeedProfile nhiều lượt: value/status/evidence, hard constraints/preference, correction/conflict. Draft AI không là lời khách. Budget rõ mỗi món/tổng giỏ/cả ship; không dùng unit-price filter thay ngân sách tổng. Không có dữ liệu tổng thì giữ chưa xác định.

Chọn một câu hỏi kế tiếp có lý do theo spec; đủ thì dừng hỏi. Retrieval nhỏ bằng text/tag và typed filter trước, không thêm vector DB khi chưa đo thấy cần. Candidate có pass/fail/unknown, fact refs, lý do chọn/loại; shortlist 2–3 hoặc no-match hữu ích. Không nới budget/model ngầm. Cô lập profile giữa khách/ca.

Tích hợp thẻ “đã biết/cần hỏi/vừa sửa”, mở câu nguồn và sửa có ghi nhận; so sánh theo nhu cầu. Model chỉ trả proposal có evidence, server validate/giữ quyền ghi; rules/fallback có nhãn. Nếu credentials/model sẵn và còn ngân sách ledger tổng 5 USD, chạy smoke nhỏ có cost; không gọi test double là AI thật hoặc dồn mọi kiểm tra model tới cuối.

Nghiệm thu correction model/budget, không hỏi trùng, đã có cáp không gợi thừa, compatibility/tồn unknown, hard fail, no-match, source sai, prompt chứa chỉ dẫn trái policy, đổi khách/ca và reload. Test qua API/UI, không chỉ snapshot. Giữ DB/server người dùng, dùng môi trường thử riêng.

Lưu evidence; cập nhật S2, implementation, coverage và HANDOFF với giới hạn model/review, contract cho mốc 3. Không tuyên bố full quote, giữ tồn hoặc payment đã có.
```

## Mốc 3 Báo giá và xác nhận đơn nháp

```text
Trong C:\Users\thanh\OneDrive\Documents\GitHub\Momo, thực hiện mốc 3/S3 tới API/UI chạy trọn vòng và có bằng chứng.

Đọc HANDOFF.md, topic/sales-improvement-roadmap.md cùng quy tắc chung, topic/sales-feature-spec.md phần F04–F07 và mục 13, topic/sales-data-plan.md và code engine/promotion adapter/storage/Sales. Kiểm đầu ra mốc 1–2, giữ core ưu đãi/replay cũ.

Xây Quote service tính VND bằng code: tiền hàng, một voucher shop trong scope, shipping zone, tax/fee policy, discount basis và tổng hoặc unknown. Tái dùng engine qua adapter/reference đúng phạm vi; không coi ưu đãi MoMo công khai là voucher shop. Missing khác 0; không lấy tiền từ văn LLM.

Quote có input versions, expiry/status theo spec; nối profile hard constraints vào điều kiện tạo nháp. UI hiện breakdown/lý do chưa sẵn sàng. Dữ liệu đổi thì hiện diff trước/sau, yêu cầu xem/xác nhận quote mới. Revalidate server ngay trước confirm.

Confirm atomic/idempotent: tra replay sau kiểm quyền nhưng trước từ chối expected_version cũ; cùng key/payload trả kết quả đã tạo, cùng key/khác payload lỗi. Hai key cũng không tạo hai order từ cùng quote. Commit order/quote-confirmation/key/audit nguyên tử; stock_reserved=false, payment chưa nối. Không để API draft cũ lách quote; ghi semantics tương thích/migration.

Nghiệm thu 18 quote cases starter tại service/API bằng expected Decimal độc lập, cộng giá/tồn/policy đổi, expiry, thiếu ship/predicate, quantity/overflow, double/concurrent confirm, same key khác payload, restart/reload và quyền. Tạo file oracle không là nghiệm thu service. F07 chỉ làm khi P0 qua, dùng chung quote; thêm món làm tăng tổng không gọi tiết kiệm.

Test DB/cổng tạm, giữ server người dùng. Lưu evidence; cập nhật S3, implementation, coverage, HANDOFF với lệnh demo, giới hạn và đầu vào mốc 4. Chỉ DONE khi chứng minh cổng P0.
```

## Mốc 4 Chăm sóc và bàn giao

```text
Tiếp tục dự án trong C:\Users\thanh\OneDrive\Documents\GitHub\Momo. Thực hiện mốc 4/S4 tới luồng care/handoff dùng được trong UI.

Đọc HANDOFF.md, topic/sales-improvement-roadmap.md và quy tắc chung, topic/sales-feature-spec.md phần F09–F12, topic/sales-data-plan.md, topic/sales-s3-quotes.md và code Sales. Kiểm các mốc trước; không suy order draft là đơn đã thanh toán/giao hàng. Giữ snapshot trong idempotency receipt S3 khi thêm care event để replay vẫn trả kết quả ban đầu.

Xây SupportCase gắn customer/order có quyền, issue/evidence, event origin/time, policy phù hợp thời điểm, unknowns, next action, owner/status. Tách đơn lịch sử synthetic với draft mới; không tạo carrier/payment event từ lời khách. Thiếu policy cũ/cần ngoại lệ thì chuyển người, không áp policy mới để tự từ chối.

Làm phiếu bàn giao: khách cần gì, đã biết/đã làm gì, nguồn, thiếu gì, vì sao chuyển và ai làm tiếp. Có nhận việc, waiting_customer/waiting_shop, resolve/reopen với lịch sử; copy không đồng nghĩa gửi. Không tự hứa hoàn tiền/bảo hành/ngày giao hoặc đóng case vì AI viết được phản hồi.

P0 qua trước. Nếu còn giờ, thêm F10 lite: đề xuất task từ staff message đã xác nhận, giữ span/role, due/window Asia/Saigon; người bán duyệt trước lưu. Customer request và assistant draft không là lời hứa. Không đủ giờ thì giữ task thủ công, ghi P1 chưa làm. Gap gắn field/source/owner; chưa duyệt không thành kiến thức chung.

Nghiệm thu chéo workspace/khách/đơn, mã sai, thiếu carrier event, policy đổi, handoff đủ context, reopen, duplicate action và reload. Nếu có F10: test “chiều mai”, thiếu owner, khách yêu cầu vs shop hứa, draft chưa gửi, quyền liên hệ khác task nội bộ.

Dùng DB/cổng tạm, giữ dữ liệu người dùng. Lưu evidence; cập nhật S4, coverage, implementation, HANDOFF: P0 đạt gì, P1 thực làm, gate thiếu và đầu vào UI mốc 5.
```

## Mốc 5 Hoàn thiện trải nghiệm xuyên suốt

```text
Thực hiện mốc 5/S5 tại C:\Users\thanh\OneDrive\Documents\GitHub\Momo. Hoàn thiện UI quanh luồng chạy được, không chỉ thay màu hoặc thêm thẻ có số liệu giả.

Đọc HANDOFF.md, topic/sales-improvement-roadmap.md và quy tắc chung, topic/sales-experience.md, topic/sales-local-implementation.md, spec, HTML/JS/CSS Sales. Kiểm S2–S4 thực đạt; UI chỉ render trạng thái có backend. Giữ tiện ích đã đạt/draft đang sửa.

Kết nối Hôm nay → ca → nhu cầu → lựa chọn → quote/diff/confirm → care/handoff/task. Mỗi state có một hành động chính, lý do bị chặn/cách khắc phục. Nguồn/time/unknown mở theo nhu cầu; không đưa hash/schema vào luồng người bán. Phân biệt copy/sent, draft/paid, chưa giữ tồn. Queue có lý do từ state thực, không suy xác suất mua.

Hoàn thiện empty/loading/error/stale/409/quota, giữ form và phục hồi reload; không tự retry mutation sau timeout gây trùng. Góc thử tạo workspace synthetic riêng với vài nhánh có mục tiêu; không reset cửa hàng, không đưa expected vào prompt. Giọng shop/ưu tiên hàng chỉ thêm khi P0 ổn và còn quỹ; không đổi facts/policy/hard constraints.

Kiểm desktop/tablet/mobile theo roadmap, zoom 200%, bàn phím, Escape/trả focus, sticky tray không che focus, status messages/reduced motion. Dùng browser/CUA theo công cụ/quyền hiện có; thiếu host/approval thì tiếp tục DOM/HTTP, ghi visual QA chưa xác minh, không giả screenshot/chứng nhận WCAG.

Nghiệm thu happy path, thiếu dữ liệu, no-match, correction, quote stale và handoff bằng DB/cổng tạm. Chạy check_sales và test mới phù hợp. Cập nhật evidence, sales-experience, implementation, S5 và HANDOFF với cách thử, lỗi mở, checklist mốc 6. Chỉ DONE khi cổng tích hợp/UI thực đạt.
```

## Mốc 6 Đánh giá và phát hành thử

```text
Trong C:\Users\thanh\OneDrive\Documents\GitHub\Momo, thực hiện mốc 6/S6: đánh giá có bằng chứng và bản Sales trực tuyến để người ngoài tự thử.

Đọc HANDOFF.md, topic/sales-improvement-roadmap.md cùng quy tắc chung, topic/sales-feature-spec.md, topic/operations.md, topic/competition.md và code/report hiện tại. Đối chiếu gate từ các mốc trước; không dùng 93+7 test/21 DOM cũ làm benchmark toàn bộ Sales.

Hoàn thành coverage đủ 36 dòng tới test/evidence, expected trước output. Ca P1 chưa làm ghi chưa triển khai/không áp dụng có lý do, không tính pass; chốt tử/mẫu P0 trước chạy. Holdout là tình huống mới tách family; labels tách runtime. Review thật ghi đúng người/phạm vi; chưa có giữ technical/unreviewed. Sửa lỗi tiền/state/quyền/idempotency, không đổi mẫu số làm đẹp.

Chạy baseline retrieval/trả lời trực tiếp trên cùng input/điều kiện. Có provider/model/credentials và ngân sách ledger tổng 5 USD thì xác minh docs/giá hiện hành, pin model/prompt, chạy đánh giá thật ghi token/cost/latency. Không lộ key, không mặc định giá/số lượt; giữ ngân sách demo BGK. Thiếu provider thì hoàn tất runner/test double, giữ real-model gate mở; không gọi rules là AI.

Ghi task success, lỗi constraint/claim/quote, hỏi thừa/bỏ sót, công sửa/thời gian thật khi có phiên. Không suy conversion/ROI từ synthetic. Kiểm browser/người ngoài khi có, ghi giới hạn.

Chuẩn bị deploy config/secrets, demo cô lập, quota/cache, volume/health, restart/backup/restore. Có host/account trong phạm vi được giao thì deploy bản thử và kiểm URL bên ngoài; thiếu thì hoàn tất artifact/runbook local, nêu gate chính xác. Localhost/Dockerfile không là online; không phụ thuộc cloud chưa có. Không gửi tin/nộp bài thay đội.

Lưu report/runbook/evidence và các gate release riêng; cập nhật S6, implementation, coverage, HANDOFF và đầu vào mốc 7. Chỉ gọi đủ điều kiện khi các cổng thực đạt; không làm mất gate chưa đạt qua hội thoại.
```

## Mốc 7 Đóng gói bài thi và bàn giao

```text
Thực hiện mốc 7/S7 tại C:\Users\thanh\OneDrive\Documents\GitHub\Momo: hoàn thiện bộ bài thi Sales theo sản phẩm đã chạy.

Đọc HANDOFF.md, topic/sales-improvement-roadmap.md và quy tắc chung, topic/competition.md, topic/submission-checklist.md, evidence S6 và scripts đóng gói. Kiểm lại nguồn chính thức cho hạn/định dạng. PDF/ZIP ưu đãi cũ không đại diện Sales, không chỉ đổi tên rồi gọi đủ.

Viết README/hướng dẫn BGK tự thử: URL public hoạt động, truy cập demo phù hợp, luồng chính và nhánh thiếu data/giá đổi/handoff. Làm guide PDF ≤1 A4, slide PDF ≤10 trang, video MP4 ≤3 phút quay bản chạy thật. Dùng skill tài liệu/PDF/presentation phù hợp, render/kiểm artifact. Storyboard/footage dựng không thay video nghiệm thu.

Trình bày nhu cầu có nguồn, khác biệt, luồng, kiến trúc, data public/synthetic/shop, phần AI làm, kết quả tử/mẫu/giới hạn. Không bịa phỏng vấn/ROI/accuracy hoặc tích hợp MoMo. Khai báo thư viện/công cụ AI và quyền/phạm vi dữ liệu.

Tạo ZIP theo allowlist, loại secrets/token/.runtime/DB cá nhân/venv/node_modules/cache. Manifest có versions/hashes, URL và trạng thái gate. Kiểm giải nén/chạy sạch/replay liên quan, link/tài khoản demo và UI/tài liệu/video khớp nhau. Không sửa core/reset DB người dùng để quay bài.

Thiếu host/provider/review/browser/footage thì làm trọn phần độc lập, ghi PREPARED_INCOMPLETE cùng mục thiếu; không gọi READY/SUBMITTED. Nộp form/chấp nhận điều khoản không thuộc prompt này. Lưu bước đội cần làm và runbook duy trì truy cập theo thể lệ.

Cập nhật S7, submission checklist, HANDOFF và artifact cuối có đường dẫn mở được. Báo kết quả đã chứng minh, gate còn thiếu và bước cuối của đội; tạo ZIP không là đã nộp.
```
