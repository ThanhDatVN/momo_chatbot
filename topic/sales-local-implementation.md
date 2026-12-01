# Sales local - phần đã triển khai và chạy kiểm tra

## Sửa P0 sau đối chiếu tiến độ · 28/11/2026 · hiện hành

**`sales-0.3.0-conversation-freshness.1`**. [Bảng 7 mốc/lỗi/cổng phụ thuộc](sales-progress-audit-2026-11-28.md), [report mới](../evaluation/results/sales-freshness/report.json). Tái hiện quote 320k được confirm sau tin sửa trần 100k đã lưu nhưng chưa phân tích. `conversation_state.py` dùng cursor recommendation đã commit cùng profile, không dựa timestamp khách; `consultation.py` trả pending/stale; `quotes.py` kiểm pending trong transaction sau auth/replay; `desk.py` ưu tiên phân tích tin. UI khóa quote cũ, hiện lý do và chuyển **Chuẩn bị tư vấn**, đọc lại state khi 409 và giữ draft. Chưa xử lý tin thì không create/revalidate/revise/compare/confirm; replay đã commit vẫn trả snapshot cũ. No-op analysis không đổi quote/business fingerprint; assistant draft không là yêu cầu khách. Không đổi schema/migrate DB.

**198 Python +7 data, 111 DOM/HTTP**, restart S3/S4 và hai replay ưu đãi qua; S6 rules regression 12/12 ca/49 assertion (không phải holdout mới). 10 test Python/7 DOM mới gồm model đang chờ/quota/correction/budget0/timestamp cũ/reload/tab cũ/no-op/restart/replay. 199 tệp bảo vệ giữ hash. `python scripts/check_sales_freshness.py` dùng DB/cổng tạm; không ghi evidence cũ. Demo mới **http://127.0.0.1:63239/sales-consult**, `python scripts/start_sales_freshness_demo.py`, DB `sales-freshness-demo.sqlite3` riêng; server cũ giữ nguyên.

Browser inventory và IAB riêng đều host unavailable; visual/người ngoài chưa kiểm. Ledger read-only 0 call/0 charge, không key/model/rates; 0 model thật/0 USD mới. Coverage 30 full/2 partial/4 F10 chưa làm/0 reviewed giữ nguyên. S6/S7 gate vẫn mở; **archive S6/S7 dưới đây chưa chứa bản sửa, phải build/check version mới trước release**. Các phần sau là lịch sử nghiệm thu theo mốc.

## Mốc 7/S7 · 28/11/2026 · hiện hành

**S7 PREPARED_INCOMPLETE.** [Bộ bài Sales/runbook và bước cuối](sales-s7-submission.md), [manifest](../.runtime/output-archive-2026-12-01/sales-s7/manifest.json), [checker](../evaluation/results/sales-s7/checks.json). Guide PDF 1 A4 và slide PDF 9 trang đã render/xem từng trang; nguồn JSON chỉnh được. Source ZIP allowlist có README Sales, code/lock/tests/data/evaluation/deploy/license và từng hash, loại runtime/secrets/DB/venv/node_modules/cache; artifact ưu đãi cũ giữ nguyên. `build_sales_submission.py`/`check_sales_submission.py` riêng, không gọi builder cũ. Chạy `check_sales` trên source giải nén: 188 Python +7 data +21 DOM/HTTP; hai replay và HTTP quote/draft/case/task/restart/backup/restore qua, DB/cổng tạm. Venv lock có sẵn từ mốc trước, không cài venv mới trong S7. 104 DOM S6 được dẫn lại sau kiểm hash app/evidence, không nhận là đã chạy mới 104 ca. Assertion tên asset sai trong checker đã sửa, không đổi app.

308 tệp bảo vệ gồm runtime user/S1–S6, app, data/review/evidence và artifact cũ giữ hash; không reset/restart/migrate server người dùng. Không paid model calls mới. Browser host vẫn unavailable, chưa có footage/MP4, URL public, review thật, phiên người ngoài hoặc host recovery. Kịch bản quay 170s là tài liệu chuẩn bị. Coverage/SF12/SF36/F10 và cổng model giữ nguyên; không dùng local tests/PDF review thay online, model hoặc human review. README/guide/slide/manifest ghi rõ cổng thiếu và không nộp/chấp nhận điều khoản.

## Mốc 6/S6 · 28/11/2026 · snapshot trước S7

**S6 LOCAL_EVALUATION_DONE_EXTERNAL_GATES_PENDING.** [Kết quả/phạm vi](sales-s6-evaluation.md), [runbook](sales-s6-runbook.md), [report](../evaluation/results/sales-s6/report.json). 188 Python + 7 dữ liệu, 104 DOM/HTTP; coverage 36 dòng tới test IDs thật: 30 technical/2 partial/4 chưa làm/0 reviewed. SF12/SF36 và F10 giữ scope gap.

`evaluation/sales_s6.py` chạy product rules/workflow và retrieval/direct template trên cùng packet/hash, expected riêng chỉ đọc sau output; 12 synthetic mới/49 assertion qua. Tách family dev/held-out/reserved trong S6, không claim unseen toàn cục hay review độc lập; 4 ca reserved chưa chạy, template người review/phiên thật để null. [Kiểm chung trước event](../evaluation/results/sales-s6/paired-evaluation.json) 14/14 product, 9/14 baseline; không so task workflow với baseline read-only như cùng mẫu số. Model thật, claim-rate free-text, công sửa/thời gian người và phiên người ngoài chưa có. Runner model riêng kiểm attestation/pin/ledger, cap eval 1,5 USD và giữ ≥2 USD demo; không paid call mới.

Dockerfile/ignore sửa thiếu 15 input runtime Sales và ledger path `/state`; candidate dùng allowlist loại expected/labels/DB/secrets. Compose trial dùng volume riêng, một worker, cùng DB/ledger. [Candidate giải nén chạy HTTP](../evaluation/results/sales-s6/candidate-ops.json): 40 scenario, quote/draft/case/task, kill/restart/backup/restore, auth/cache/receipt qua và restore hold đúng. Compose config parse qua; Docker daemon thiếu nên chưa build/run container. 144 file bảo vệ cũ giữ hash, không đổi engine/schema/extractor/replay hoặc reset/restart server người dùng.

Demo local S6: **http://127.0.0.1:53599/sales-consult**, `python scripts/start_sales_s6_demo.py`; DB/metadata `sales-s6-*` riêng. `python scripts/check_sales_s6.py` chạy đầy đủ, options reuse có guard hash. [Browser](../evaluation/results/sales-s6/browser-gate.json) NOT_VERIFIED; host unavailable. Host/account/public URL/hosting budget, provider/model/rates, independent reviewer/holdout và người ngoài chưa có; [candidate manifest](../.runtime/output-archive-2026-12-01/sales-s6-candidate/candidate-manifest.json) và runbook là đầu vào S7, chưa ready/submitted.

## Mốc 5/S5 · 28/11/2026 · snapshot trước S6

**S5 TECHNICAL_DONE_REVIEW_BROWSER_PENDING.** [Chi tiết/cách thử/checklist S6](sales-s5-journey.md), [evidence](../evaluation/results/sales-workflow/s5-checks.json): **183 Python + 7 dữ liệu, 104 DOM/HTTP** (19 journey mới + 85 hồi quy), restart S3/S4 và hai replay ưu đãi qua. 72 tệp bảo vệ runtime user/S1–S4, data/review/core giữ hash; server 8000 và các demo trước giữ nguyên.

`app/sales/desk.py` thêm queue read-only có Bearer, tính từ một snapshot: thiếu thông tin/quote stale hoặc hết hạn/chờ shop/task confirmed quá hạn; reason/owner/age/due và bước tiếp. `sales-consult.*`/`sales-care.*` nối Hôm nay → ca → nhu cầu/lựa chọn → quote/diff/duyệt/confirm → bàn giao/task cùng khách và đúng đơn nháp. Một primary trong tray, status/live/busy, empty/error/retry, nguồn kỹ thuật mở rộng. Giữ copy≠sent, draft≠paid/reserved và các tiện ích legacy.

Quote request thêm key tùy chọn và receipt `quote_mutations` trong transaction hiện có; auth/replay trước version, payload conflict, concurrency/rollback/restart qua; confirm receipt S3 không đổi. Importer chặn derived và đọc receipt S1–S4 bằng digest tương thích default rỗng. Browser giữ body/key cho import/tin/correction/quote/care sau response mất; nội dung mới phải chờ đối chiếu thao tác cũ. Form tin/correction/quote/diff/care/task/gap phục hồi reload, bỏ tick review/resolve; 409/quota không xóa draft.

`python scripts/start_sales_s5_demo.py` → **http://127.0.0.1:51900/sales-consult**, DB `.runtime/sales-s5-demo.sqlite3`, metadata `.runtime/sales-s5-server.json`. Góc thử giữ 40 kịch bản input-only ngoài expected/review và tạo workspace mới, có mục tiêu/hướng dẫn. Chạy `python scripts/check_sales.py --output-dir evaluation/results/sales-workflow/s5-regression` rồi `python scripts/check_sales_s5.py --reuse-base` hoặc runner S5 không cờ để chạy đầy đủ.

[Visual S5](../evaluation/results/sales-workflow/s5-browser-status.json) **NOT_VERIFIED**: browser access host unavailable cả inventory và mở tab riêng. DOM focus/Escape/status không thay kiểm desktop/tablet/mobile, zoom 200%, bàn phím, tray và reduced motion thực tế. Giữ coverage **30 technical/2 partial/4 chưa làm/0 reviewed**; SF12/SF36 partial, F10/giọng shop/ưu tiên hàng chưa thêm. Model/reviewer/holdout/public hosting và phiên người dùng vẫn mở; không chi API mới.

## Mốc 4/S4 · 28/11/2026 · snapshot trước S5

**S4 TECHNICAL_DONE_REVIEW_BROWSER_PENDING.** [Luồng/API/demo/giới hạn](sales-s4-care.md), [evidence](../evaluation/results/sales-workflow/s4-checks.json): **176 Python + 7 dữ liệu, 85 DOM/HTTP** (14 care mới, 71 hồi quy S1/S2/S3/thư viện), restart thật S4 và S3, hai replay ưu đãi cũ. 58 tệp bảo vệ từ trước làm giữ hash, gồm DB/metadata user/S1–S3, starter/review/evidence cũ và core ưu đãi. Không migration/restart server user.

**Bắt buộc đã đạt kỹ thuật:** `app/sales/care.py`, `care_models.py`, `care_api.py`, mở rộng `workflow.py` và UI `sales-care.*`. Case scoped customer/order/conversation/workspace; evidence có span/role/time, yêu cầu khách riêng shop agreement, snapshot đơn/policy lúc lập, unknown/reason/owner/next action; assign/wait/record/resolve/reopen giữ history. Missing/undated historical policy hoặc ngoại lệ chuyển người. Synthetic/draft/manual/provider events phân biệt, không dựng shipping/payment. Atomic receipt/audit/CAS, replay trước stale, concurrent và rollback; UI giữ draft/retry key/reload. Importer chặn care derived và giữ replay S1–S3 bằng fingerprint tương thích default rỗng.

**Phần thêm đã làm:** task nội bộ thủ công có title/span/owner/due Asia/Saigon, done/cancelled và history; task chưa xong chặn resolve. Gap field/entity/question/source/dependency/owner/observations, dedupe theo case và proposed → reviewed → published ghi chú workspace; không tự sửa policy/catalog hoặc retrieval. **F10 extraction chưa làm**, không tự hiểu “chiều mai” hoặc biến customer request/draft thành lời shop hứa. SF31–SF34 còn chưa triển khai.

`python scripts/start_sales_s4_demo.py` → **http://127.0.0.1:54541/sales-care**, bấm **Tạo demo chăm sóc riêng**. DB `.runtime/sales-s4-demo.sqlite3`; CLI seed/replay/readback `scripts/seed_sales_s4_demo.py`, [packet synthetic đã lưu](../evaluation/results/sales-workflow/s4-demo-handoff.json). Care link từ `/sales-consult?` giữ selection cùng origin; thư viện input-only cũ có đường sang care. [Coverage](../evaluation/sales-workflow/coverage.md) 30 technical/2 partial/4 chưa làm/0 reviewed. [Visual](../evaluation/results/sales-workflow/s4-browser-status.json) NOT_VERIFIED: browser host unavailable; auto-review chặn đọc Chrome đang có phiên riêng ngoài phạm vi. Không model thật, gửi tin, hoàn tiền, reservation/payment, reviewer/holdout mới hoặc public deploy.

Các mục thư viện/S1–S3 dưới đây là snapshot lịch sử; mô tả “S4 chưa có service” ở thời điểm thư viện được tạo không còn là trạng thái hiện hành.

## Thư viện dữ liệu mở rộng · 28/11/2026

Theo yêu cầu thêm dữ liệu, [scenarios-v1](../data/sales/scenarios-v1/README.md) cung cấp 40 ca (32 tư vấn/quote + 8 care input-only), 12 SKU/9 khách/8 lịch sử đơn/4 vùng phí/4 voucher bổ sung. `scenario_data.py` chỉ đọc allowlist inputs và tạo bundle có provenance/scope; API GET `/api/sales/imports/scenarios[/{id}]` không đọc labels. UI có lọc 5 nhóm, tạo workspace mới, hướng dẫn, preset quote scoped theo ca, restore session và cảnh báo care S4 chưa có service. Người bán vẫn chủ động dùng fixture/review/confirm; không tự tạo kết quả từ expected hoặc tick hộ policy.

`python scripts/check_sales_scenarios.py`: **161 Python + 7 dữ liệu, 71 DOM/HTTP** (13 mới + 58 hồi quy), 40 schema/graph bundles, 32 native consultations/17 quote expected độc lập; import replay/isolation, source/role/privacy, unknown/0 và restore qua. [Evidence](../evaluation/results/sales-workflow/scenarios-v1/checks.json). Starter/review/coverage/DB/server user/S1–S3 giữ hash, core ưu đãi giữ nguyên. `start_sales_samples_demo.py` dùng server/DB riêng, hiện http://127.0.0.1:56958/sales-consult. Không tăng coverage acceptance vì chỉ thêm dữ liệu; synthetic/0 human approved, model/visual/public host và S4 vẫn chờ.

## Mốc 3/S3 · 28/11/2026

**S3 TECHNICAL_DONE_REVIEW_BROWSER_PENDING.** [Cách demo/API/giới hạn/đầu vào S4](sales-s3-quotes.md), [evidence](../evaluation/results/sales-workflow/s3-checks.json): **156 Python + 7 data, 18/18 Decimal service/API, 15 quote + 14 consultation + 8 importer + 21 Sales DOM/HTTP**, restart tiến trình HTTP cùng DB. Quote integer VND có hàng/ship/voucher/phí/basis, unknown khác 0; snapshot/hash/version/expiry, need constraints, trước/sau và explicit review. Server revalidate ngay trong confirm; auth → replay → series/version gate → revalidate → commit order/confirmation/receipt snapshot/audit cùng SQLite transaction. SQL fault rollback, concurrent cùng/khác key, payload conflict, expiry/reload/auth qua. F07 sau P0 so tối đa 3 giỏ đã tính theo payable; case thêm hàng nhận voucher vẫn báo tổng tăng 30k.

`quote_math.py` dùng engine ưu đãi không sửa đổi qua normalized reference/transaction adapter; `quotes.py` điều phối snapshot/business fingerprint/constraints/transition; `quote_models.py`/`quote_api.py` chỉ nhận IDs/quantities/context; `SQLiteStore.atomic_sales` bảo vệ bằng BEGIN IMMEDIATE. UI `/sales-consult` có breakdown, predicate trace, missing/status, diff/review, retry cùng key sau mất response, restore form/quote/order. Native/migrated 0.2 khóa API/order legacy; 0.1 chỉ `legacy_draft/items_only_legacy`, payable null/quote_ready false. Fields mới additive và importer giữ replay digest S1/S2, không nhận derived records từ caller.

`python scripts/start_sales_s3_demo.py` mở DB/cổng riêng, **Tạo demo báo giá** tạo workspace mới; `python scripts/seed_sales_s3_demo.py` lưu chứng cứ native 320k→330k→draft/reopen/replay. `python scripts/check_sales_s3.py` dùng DB/cổng tạm, giữ user/S1/S2 hash/server và hai replay ưu đãi cũ. Coverage **23 kỹ thuật, 2 partial, 11 chưa triển khai, 0 reviewed**; không human approval/model call/chi phí mới. Visual browser **NOT_VERIFIED**: host unavailable, Chrome app approval timeout. Chưa public host/holdout/shop thật. Đơn không giữ tồn/thanh toán/gửi tin; S4 cần care/handoff/policy lịch sử/lifecycle với quyền theo kind/customer/workspace.

## Mốc 2/S2 · 28/11/2026

**S2 TECHNICAL_DONE_MODEL_REVIEW_PENDING.** [Luồng chạy/lệnh/API/giới hạn/đầu vào S3](sales-s2-consultation.md), [evidence](../evaluation/results/sales-workflow/s2-checks.json), [14 DOM/HTTP consultation](../evaluation/results/sales-workflow/s2-consultation-dom.json), [demo bền](../evaluation/results/sales-workflow/s2-demo.json). **133 Python + 7 dữ liệu; 14 consultation + 8 importer + 21 Sales DOM/HTTP qua.** Core ưu đãi giữ hash; user DB/WAL/server metadata và S1 DB/metadata không đổi. Đây là synthetic automation, chưa là human review hoặc visual browser QA.

Đã có conversation source/role/time, typed slot/status/constraint/evidence, conflict/correction/history, source dialog, câu hỏi kế tiếp, finite shortlist/pass-fail-unknown, hard no-match và profile revision. Giao diện có thẻ biết/thiếu/vừa sửa, form xác nhận staff, so các lựa chọn và lý do loại. Không lấy draft AI thành fact. Tin mới vào ca seed có source seller desk riêng. Sửa model/budget làm state phụ thuộc được xét lại; quote fixture phụ thuộc bị stale; chưa có quote service.

Model adapter typed proposal, kiểm role/span/ID/semantics và chống dùng nguồn cũ để ghi đè correction mới; thiếu hoặc unverified proposal fallback có nhãn. CAS sau await chặn output chậm ghi đè state mới. Tin commit trước model, lỗi giữ tin, local form giữ qua reload/409; chuyển khách/ca không kế thừa nhầm profile. Call thật dùng ledger canonical 5 USD, cache và reservation/retry bounded; test double gắn mode riêng.

Demo mới: **http://127.0.0.1:53833/sales-consult**. `python scripts/start_sales_s2_demo.py` lấy/reuse URL, `--fresh` mở server mới và giữ server cũ. DB `.runtime/sales-s2-demo.sqlite3`; không ghi DB user/S1. `python scripts/seed_sales_s2_demo.py` tạo/replay ca synthetic, `python scripts/check_sales_s2.py` chạy nghiệm thu DB/cổng tạm.

Coverage: **10 technical pass chờ review / 36, 3 partial, 23 chưa triển khai; 0 reviewed pass**. SF04 chưa có final quote; SF12 giữ gap input gốc thiếu scope/unknown price; SF36 chờ S6 đầy đủ. 45 task gốc pending, 0 human approved. Không key/model khả dụng, 0 model thật/0 USD; browser visual, host, reviewer và holdout vẫn mở. Parser/compatibility giới hạn demo; budget items_total/including_shipping vẫn unknown, mọi choice payable=null. Tiếp tục **S3** theo contract trong tài liệu S2, không gọi tổng tiền hàng là quote đủ phí.

## Mốc 1/S0–S1 · sales-workflow-0.2 · 27/11/2026

**Đạt nghiệm thu kỹ thuật mốc 1; review vẫn pending.** [Contract và migration](sales-workflow-contract.md), [schema JSON](../schemas/sales-workflow-0.2.schema.json), [evidence tổng hợp](../evaluation/results/sales-workflow/s1-checks.json), [import bền/readback/replay](../evaluation/results/sales-workflow/s1-demo-import.json). S0 **DONE_LOCAL_CONTRACT**, S1 **TECHNICAL_DONE_REVIEW_PENDING**; không phải nghiệm thu toàn bộ Sales.

- `app/sales/workflow.py`: typed facts/offers/policy/customer/conversation/profile/quote/order/case/task, provenance/review/unknown, graph joins và evidence spans. `data_adapter.py` chỉ đọc allowlist input; reference public riêng, không có shop offer. Không import labels/events/quote cases/recipe/review queue.
- `importer.py`, API, CLI và `/sales-import`: preview không store access, lỗi theo field, canonical digest, create-only workspace demo; document/receipt/token hash trong một transaction. Cùng key/secret/payload trả cùng ID; payload đổi conflict. Không nhận target workspace người dùng. Derived profile/quote/case/task không được import thành kết quả đã tính.
- Workspace 0.1 vẫn GET/export/ghi như cũ. `/workflow` adapter chỉ đọc; migration opt-in có backup toàn document/CAS/hash/readback trong cùng transaction. Không migrate DB user. Workspace 0.2 khóa mutation legacy để tránh lệch nguồn hoặc tạo đơn bỏ qua quote; S2–S4 sẽ thêm service mới.
- Starter đã nhập riêng: 16 offers, 18 facts synthetic + 7 public, 8 policies, 4 shipping zones, 2 promotions, 3 customers, 12 conversations, 1 historical synthetic order. Profiles/quotes/cases/tasks rỗng. Giá/tồn/khách/history đều giả lập, không reviewer thật hoặc hãng bảo chứng.

**Đã kiểm:** 109 test Python (93 cũ + 16 workflow), 7 test dữ liệu; 8 importer DOM/HTTP + 21 Sales DOM/HTTP cũ. Bao gồm dry run hash DB không đổi, import lặp/concurrent một workspace, lỗi schema/joins/source/labels, lỗi DB giữa document/token rollback, migration backup/readback/CAS/fault rollback, unknown/0/false và token/export/no-legacy-order-bypass. Core ưu đãi giữ hash. Hash DB/WAL/metadata server user trước/sau bằng nhau. Đây là jsdom trên HTTP thật; chưa là visual QA.

```powershell
python scripts/check_sales_workflow.py
python scripts/seed_sales_s1_demo.py
python scripts/start_sales_s1_demo.py
```

Demo mới nhất: http://127.0.0.1:51205/sales-import; URL/PID có thể đổi, lấy lại bằng lệnh start. DB `.runtime/sales-s1-demo.sqlite3`; access CLI `.runtime/sales-s1-demo-access.json` chỉ ở local, không chia sẻ; metadata `.runtime/sales-s1-server.json`. Server user 8000/DB `.runtime/promotion.sqlite3` giữ nguyên; chưa reload backend của user để thử bản này. APP_VERSION nền vẫn 0.3.0; nhận biết lát mới qua contract 0.2 và endpoint importer, không chỉ dựa health version.

**Coverage và phần chờ:** [36 ca](../evaluation/sales-workflow/coverage.md) / [input–expected–gap–mốc JSON](../evaluation/sales-workflow/coverage.json): 0/36 behavioral cases 0.2 đạt, 30 P0/6 P1. [Review packet](../evaluation/sales-workflow/review-packet.json) giữ 45 task gốc pending + 36 mục coverage cần review; reviewer/date null, 0 approved. Expected kỹ thuật trước output và Decimal độc lập chưa thay review/human-authored holdout. Probe không key/model OpenAI/Ollama; 0 model call/0 USD. Public host, visual browser, reviewer vẫn mở; không cản local.

**Đầu vào S2:** workflow 0.2 đã chuẩn hóa, 12 conversations nguồn, schema profile/span và SF01–SF12. Xây sửa slot/revision/invalidation, hỏi tiếp không trùng, shortlist/reasons pass/fail/unknown và UI; chưa dùng keyword matcher cũ để gọi là đạt F01/F02. Money/quote/confirm ở S3; case/task ở S4; gap ở S5. Chi tiết lệnh API/migration và giới hạn trong contract.

## Baseline app 0.3 trước mốc 1

**27/11/2026.** Tài liệu này ghi implementation hiện có, không thay [product brief](product-brief.md), [lộ trình F01–F13/S0–S7](sales-assistant.md), [nghiên cứu](sales-research.md) hoặc [đặc tả đích/36 ca](sales-feature-spec.md). App **0.3.0** chạy tại **http://127.0.0.1:8000/**; module ưu đãi tại **http://127.0.0.1:8000/promotions**. Chưa nghiệm thu toàn bộ đặc tả Sales; các ca mô tả trong spec không tự trở thành ca đã chạy.

**Kế hoạch tiếp tục:** [7 mốc cải tiến](sales-improvement-roadmap.md) và [prompt hội thoại mới](sales-milestone-prompts.md). Phần dưới giữ baseline lịch sử; trạng thái mới xem mục mốc 1 phía trên.

## Luồng local đã có

**UI revision `sales-experience-0.1`:** tiện ích phần nền đã mở rộng, xem [giao diện và chức năng mới](sales-experience.md). Hôm nay, so sánh sản phẩm, template undo, tìm/lọc/sắp, lịch quá hẹn và draft-to-followup chạy trên API hiện có. Style bổ sung tại [sales-experience.css](../app/static/sales-experience.css). Chưa thay các service quote/profile/case đích hoặc xác nhận visual browser QA.

1. Tạo workspace trống hoặc chủ động chọn demo. Nhập tên, mô tả, giá, tồn và nguồn sản phẩm; nhập chính sách giao hàng/đổi trả/bảo hành. Ba sản phẩm mẫu là synthetic; ngành phụ kiện chỉ dùng minh họa, chưa phải danh mục thật được duyệt.
2. Lưu hồ sơ khách hàng, nhu cầu/ghi chú và trạng thái đồng ý liên hệ. Consent mặc định unknown, không tự là đồng ý. Điện thoại/email/ghi chú trong hồ sơ không tự đưa vào prompt model.
3. Nhập nhu cầu/ngân sách, chọn rules theo catalog hoặc model AI nếu server đã cấu hình. Rules dùng từ khóa/lọc **giá đơn vị**, không phải tư vấn đa lượt, compatibility hoặc budget tổng giỏ. Giao diện ghi rõ nguồn gợi ý.
4. Xem snapshot nguồn giá/tồn và các mục thiếu. Sửa/lưu phản hồi giữ nguyên đề xuất gốc và origin. Sao chép nội dung đang soạn là thao tác riêng; không tự gửi tin.
5. Tạo phản hồi chăm sóc nháp theo policy được cung cấp; thiếu policy phải giữ thiếu, không hứa giao/đổi/hoàn. Tạo task nội bộ có khách hàng/thời gian và đánh dấu hoàn thành. Đây là followup nhập tay, chưa là commitment trích từ hội thoại.
6. Thêm hàng vào giỏ, chỉnh số lượng và tạo đơn nháp. Backend tính số nguyên `quantity * unit_price`, chặn thiếu giá hoặc vượt stock đã biết; stock unknown có cảnh báo. Tổng hiện là **tiền hàng**, chưa phí ship/thuế/giảm giá/voucher. Chưa có quote, expiry, revalidate/confirm/idempotency; chưa giữ tồn hoặc xử lý thanh toán.
7. Reload khôi phục SQLite và nội dung soạn cục bộ. Export riêng tư có dữ liệu khách nhưng không có token/key. Chỉ Bearer token đúng workspace mới đọc/export được.

Catalog/policy đổi làm phản hồi cũ stale; UI chặn sao chép/thêm hàng từ gợi ý cũ, backend chặn lưu bản sửa dựa dữ liệu cũ. Đơn nháp giữ snapshot giá/số lượng, không tự tính lại. Đây chưa phải giao thức quote trước khi xác nhận đơn của F04/F05.

## Code, quyền và AI

- [Sales UI](../app/static/sales.html), [client](../app/static/sales.js), [style](../app/static/sales.css): tư vấn, khách/chăm sóc, giỏ/đơn nháp, catalog/policy. Tông hồng/nền sáng/bo tròn lấy cảm hứng từ [MoMo](https://www.momo.vn/), luôn gắn prototype.
- [API](../app/sales/api.py), [models](../app/sales/models.py), [service](../app/sales/service.py), [assistant](../app/sales/assistant.py): record `kind=sales` tách khỏi promotion trong store hiện có. CAS/token hash/cache/ledger dùng chung SQLite; API hai loại workspace không đọc nhầm loại record.
- Model dùng adapter hiện có, tổng ngân sách API **5 USD**, timeout 20s/attempt, tối đa 1 retry. Input không có expected/label/witness của corpus ưu đãi. Backend kiểm tra schema và product IDs hợp lệ; **không bảo đảm mọi claim trong văn bản tự do đúng**. Người bán vẫn kiểm tra bản nháp; chưa có model thật được đo.
- Không có kênh gửi tin/notification ngoài app, merchant/payment, giao vận, stock reservation, refund, account/team RBAC hoặc shopper session riêng. Không coi token workspace người bán là xác thực khách mua hàng.

## UI ưu đãi được giữ làm module

Workspace `/promotions` thêm hướng dẫn bước tiếp theo, lọc field, diff candidate/reference, sửa một trường theo lựa chọn người dùng và ghim tối đa 32 ca. Bộ ca có revision; thay đổi làm report cũ stale. M2 nhận `additional_required` qua port hiện có; giới hạn ca/thời gian vẫn áp dụng, không hứa mọi ca ghim sẽ được thực thi nếu run bị cắt. JSON export giữ snapshot bộ ca. Quote vừa sửa được backend locate trước khi highlight; bulk confirm chỉ xác nhận trường đang hiển thị đã rõ. Không đổi schema/engine/extractor/probes/replay cũ.

## Kiểm tra đã chạy

```powershell
python scripts/start_local.py
python scripts/check_sales.py
python scripts/check_workspace_refresh.py
```

[Sales evidence](../evaluation/results/sales-v1-checks.json): **93 test Python + 7 test dữ liệu, 21 Sales DOM/HTTP scenarios**. Có catalog/demo, consent unknown, tư vấn/ngân sách, tiền đơn ở server, task nội bộ, policy thiếu, sửa phản hồi giữ gốc, stale, reload, export không token. Backend test thêm auth/CAS, prompt không có contact, cache, timeout/quota và retry có giới hạn khi model trả product ID sai. Test double gắn origin riêng, không tính là kết quả model.

[Module UI evidence](../evaluation/results/workspace-v2-checks.json) có 18 DOM scenarios, 6 bundle replay và kiểm tra core giữ hash. Đây là acceptance tự động trên dữ liệu synthetic và HTTP local, **không phải** 36 ca nghiệp vụ Sales đã chạy/reviewed, visual browser QA hoặc phiên người ngoài. Browser host unavailable/native approval timeout trước đó; chưa thử lại bằng đường điều khiển khác. 0 model call thật, 0 USD thật.

## Điểm cần hoàn thiện kế tiếp

Ưu tiên vẫn theo spec: profile/slot/câu hỏi kế tiếp (F01), filter/shortlist có constraint và nguồn (F02/F03), quote/phí/voucher qua engine ưu đãi + revalidate/confirm/idempotency (F04–F06), case/handoff có nguồn (F09). Các phần này chưa được thay bằng keyword matching, line totals hoặc task nhập tay. Catalog/schema/migration/domain demo cần chốt ở S0/S1. Public host, model cuối, reviewer và thử người dùng vẫn là cổng mở.

Các PDF/ZIP M7 ưu đãi cũ chỉ là lịch sử, chưa nộp và chưa đại diện hướng Sales. Không rebuild gói cũ để gọi là bài Sales; sau khi luồng mới ổn mới xây gói nộp mới. Không suy doanh thu, ROI hoặc conversion từ demo, không gọi copy là đã gửi, đơn nháp là đã thanh toán, task done là đã liên hệ khách.
