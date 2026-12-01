# Hợp đồng sales-workflow-0.2 và tương thích 0.1

**Bổ sung S3 ngày 28/11:** [contract quote/API/transaction/tương thích và đầu vào S4](sales-s3-quotes.md). Quote/order fields mới additive, context/confirmation/idempotency collections do service tạo; importer từ chối derived records và giữ replay digest S1/S2. Native/migrated 0.2 vẫn khóa order legacy. S2/S3 đã có transition kỹ thuật; các ghi chú “S3 cần triển khai” dưới đây mô tả baseline mốc 1, không phải trạng thái hiện tại. [Evidence S3](../evaluation/results/sales-workflow/s3-checks.json).

**27/11/2026 · Mốc 1/S0–S1.** Contract thực thi tại [workflow.py](../app/sales/workflow.py), bản JSON Schema tại [schema](../schemas/sales-workflow-0.2.schema.json). Namespace Sales riêng; không sửa `promotion-app-0.1`, engine hoặc replay ưu đãi. [Bằng chứng](../evaluation/results/sales-workflow/s1-checks.json) và [coverage 36 ca](../evaluation/sales-workflow/coverage.md) có phạm vi khác nhau.

**Bổ sung tương thích S2 ngày 28/11:** [contract S2 và đầu vào S3](sales-s2-consultation.md) mô tả Message source/received_at, typed profile corrections/history, recommendations và API consultation đã chạy. Fields mới có default, giữ đọc dữ liệu S1/legacy; importer vẫn từ chối derived records và accepted model proposals do caller cấp. Không tự migrate workspace user. [Evidence S2](../evaluation/results/sales-workflow/s2-checks.json) giữ review/model/browser/online gates mở.

## Quyết định dữ liệu

Một document `kind=sales` trong SQLite giữ `schema_version=sales-workflow-0.2` và object `workflow`. ID entity được scope trong workspace; `shop_id` phải đúng shop của bundle. Token ở bảng hash riêng, không ở workflow/export. Workspace version là CAS cho ghi dữ liệu; `business_versions` và revision từng entity dùng cho phụ thuộc nghiệp vụ, không đồng nhất với version workspace. Hiện chưa có transition S2–S4.

| Object | Nguồn sự thật và liên kết | Quy tắc |
|---|---|---|
| `sources` | Origin `public/shop/synthetic/legacy`, locator, thời điểm, SHA-256 nếu có bytes | Hash input file khác hash trang web. Public HTML chưa snapshot thì hash null; không giả hash trang. |
| `facts` | Product/device, family/variant, thuộc tính theo field; mỗi field có value/status/evidence/review | Fact công khai không là giá/tồn shop. Không gắn nhãn hãng thật vào SKU giả lập. `fixture_device` join đúng thiết bị fixture. |
| `offers` | Product fact cùng origin, branch, stock_basis, price, stock, observed_at, version | `sellable` khác `physical/unmanaged/unknown`; không suy trừ reserved. Public fact không được tạo offer. Starter: branch demo, chỉ số sellable giả lập. |
| `policies`, `shipping`, `promotions` | ID phiên bản, effective interval, nguồn/review; ship trỏ policy; promotion dùng PromotionSpec qua adapter | Interval cuối exclusive, missing interval giữ null. Basis giảm là items_subtotal; tax/other fee phải có nguồn. Pending không thành approved. |
| `customers`, `conversations` | Customer/order join, message ID/role/time/text | Customer request, staff message và assistant_draft khác nhau. Consent null/false/true riêng. Chưa có shopper auth; Bearer workspace chỉ dành người bán. |
| `profiles` | Customer/conversation/revision, previous_profile_id, slots có constraint và message span, invalidated quotes | Không lấy assistant_draft làm fact. Slot known/unknown/conflict riêng; sửa giữ revision/evidence. S2 thực hiện correction, history và invalidation, không phải importer. |
| `quotes` | Profile revision, offer versions, policy versions, promotion version, eligibility context, input versions, expiry, lines/totals/status | Money integer; ready phải đủ amounts, tổng cân đối. Không đồng nghĩa đã chạy engine; S3 phải tính/kiểm constraint/phiên bản lại. Không khóa giá/giữ tồn. |
| `orders` | Historical synthetic/shop, legacy draft hoặc quote draft; policy/order events, optional quote snapshot, actor/time/basis | Historical synthetic không là đơn thật; payment giữ simulated. Order draft cần quote snapshot và confirm transaction ở S3. Đơn legacy chỉ tiền hàng, không tự nâng thành quote ready. |
| `cases` | Customer/conversation/order/policy, issue, nguồn, unknowns, actions_taken, next_action, owner/status/history | Chỉ service S4 thực hiện lifecycle/reopen và packet; không tự resolved do AI trả lời được. |
| `tasks` | Customer/conversation/case, span/role, proposed/confirmed/done/cancelled, owner/due/window/timezone, confirmation | Confirm cần staff evidence, owner, giờ cụ thể và actor/time. “Chiều mai” giữ window/null, không tự 14h. Chỉ task nội bộ; không tạo quyền liên hệ. |

`Value` có `value`, `status=known/unknown/conflict`, `evidence=[source_id,locator]`, `review`. Unknown/conflict giữ null; 0/false/chuỗi rỗng không bị toán tử truthy biến thành missing. Field tiền/tồn/bool được typed riêng; bool không được nhập thành tiền, không chấp nhận float hoặc số dạng chuỗi. Pending review luôn reviewer/time null; approved/rejected phải có người và thời điểm được khai báo thật. Hệ thống kiểm tính đầy đủ, không tự xác minh danh tính reviewer hoặc tự duyệt nội dung.

Schema strict từ chối extra fields; kiểm graph trả path cho duplicate ID, sai shop/customer/conversation, source sai origin, missing join, span ngoài message, draft-as-fact và task confirmed thiếu nguồn staff. Các trường đánh giá `labels/expected/design_case/expected_slots/required_actions/...` bị từ chối cả trong thuộc tính động. Runtime chỉ đọc allowlist inputs; không mở labels, quote-cases, event script, recipe hay review queue.

## Import demo

**Bổ sung tương thích S4:** `OrderEvent` thêm provenance/manual source/recorded_at; `Order` thêm purchase policy snapshots; `Case` thêm request/agreements/snapshot/reason/history; `Task` có nguồn `manual_internal` riêng staff commitment; `Workflow` thêm `gaps/care_idempotency` mặc định rỗng. [Chi tiết S4](sales-s4-care.md). Importer chặn toàn bộ derived care/gap/receipt; replay các receipt S1/S2/S3 cũ bỏ đúng các default rỗng mới khi tính fingerprint tương thích, không strip dữ liệu khác rỗng. Không bulk rewrite/migrate DB cũ; schema strict 0.2 được xuất lại. Task thủ công do người bán xác nhận không bị gọi là lời staff đã hứa; F10 extraction vẫn chưa có.

Importer S1 nhận **shop synthetic mới**. Public facts nằm cùng workspace với origin riêng, không có offer và không vào projection catalog mua hàng. Chưa có owner export adapter cho shop thật. Importer từ chối `profiles/quotes/cases/tasks` khác rỗng: các object dẫn xuất phải được service S2–S4 tạo từ input, không lấy expected/snapshot thiết kế làm output sản phẩm. 18 quote cases và 6 events là fixture evaluator/scenario, không là quote đã tính hoặc carrier events đã xảy ra.

| API | Hành vi |
|---|---|
| `GET /api/sales/imports/starter` | Đọc đúng 7 input files, reference notes và registry; không ghi DB/model call |
| `POST /api/sales/imports/preview` `{bundle}` | Chuẩn hóa, kiểm field/graph, trả errors hoặc digest/counts/bundle; **0 store access** |
| `POST /api/sales/imports/{import_key}` `{bundle,name,preview_digest}` | Bearer secret mới tối thiểu 32 ký tự, tạo workspace demo mới; không nhận target workspace ID |
| `GET /api/sales/{wid}/workflow` | Token đúng workspace mới đọc; workspace cũ được adapter read-only |
| `GET /api/sales/{wid}/export` | Legacy giữ format 0.1; native/migrated xuất 0.2, không token |

Scope idempotency = operation import + import_key + Bearer secret. Workspace ID được suy từ key/secret; receipt giữ hash bundle/name và hash key, không secret. Cùng identity/cùng payload trả cùng ID, không tăng version; name/bundle đổi trả 409. Key/secret khác là chủ động tạo demo khác. Preview hash khác trả 409 trước ghi. JSON document, receipt và token hash commit trong một `BEGIN IMMEDIATE`; lỗi giữa chừng rollback. Các request đồng thời cùng identity chỉ tạo một workspace. Đây là idempotency **import**, chưa thay idempotency confirm của S3.

UI `/sales-import` cho nạp starter hoặc JSON, sửa, xem lỗi theo path, preview, tạo mới, đọc lại catalog/nguồn và thử lại. Retry dùng identity lưu sessionStorage; “Bắt đầu demo khác” tạo identity khác. Không sửa `sales.active` hoặc các session cũ. Token demo chỉ lưu cục bộ, không vào evidence. CLI access file riêng dưới `.runtime` cho phép đọc lại workspace sau restart.

## Workspace 0.1 và migration

Không chạy bulk migration hoặc thay DB người dùng. GET cũ và export 0.1 vẫn giữ định dạng và các route cũ. `GET /{wid}/workflow` dựng adapter từ document 0.1 trong bộ nhớ, không ghi, không tăng version. Giá/tồn giữ nguyên; stock basis/time, thuế/phí/reviewer chưa có vẫn unknown/legacy. Draft/order/followup cũ thiếu conversation evidence nên giữ nguyên ở document ngoài, không tự tạo profile/task/case/quote.

`POST /api/sales/{wid}/workflow/migrate` với token và `{expected_version}` là **opt-in**, đã thử trên DB tạm. Một transaction kiểm CAS + hash bản gốc, lưu toàn bộ document gốc ở bảng `sales_migration_backups(workspace_id,version,sha256,document)`, ghi workflow bổ sung và readback cả hai trước commit. Conflict/lỗi rollback cả backup và document. Migration không đổi token, không mất các collection legacy. Đọc bảng backup phải qua công cụ quản trị local có quyền DB; không có API công khai dump backup. Trước migration thực nên backup toàn DB bằng công cụ [operations](operations.md) và thử trên bản sao.

Native/migrated 0.2 chặn ghi qua các legacy mutation routes, gồm order và assist, bằng `workflow_requires_versioned_service`. Phần projection chỉ để đọc; không để endpoint order 0.1 lách cổng quote tương lai hoặc edit catalog làm hai nguồn khác nhau. **Chưa nên migrate workspace đang làm việc cho tới khi service S2–S4 sẵn sàng**; adapter read-only đủ dùng ngay. S2 thêm API cập nhật typed và CAS business versions; S3 phải lưu quote/order/idempotency/audit trong một commit, kiểm replay sau auth và trước stale version, hai key không tạo hai order từ một quote.

## Lệnh local

```powershell
python -m app.sales.import_cli preview
$preview = python -m app.sales.import_cli preview | ConvertFrom-Json
python -m app.sales.import_cli commit --db .runtime/sales-s1-demo.sqlite3 --access .runtime/sales-s1-demo-access.json --preview-digest $preview.digest
# Lặp lại cùng lệnh để nhận replay, không thêm workspace
python scripts/start_sales_s1_demo.py
python scripts/check_sales_workflow.py
```

Server demo chạy ẩn ở cổng trống riêng; metadata `.runtime/sales-s1-server.json`. URL `/sales-import` trong output. DB mặc định server demo là `.runtime/sales-s1-demo.sqlite3`; CLI bắt buộc chỉ định DB và từ chối `.runtime/promotion.sqlite3`. Không gọi `scripts/start_local.py` để thử importer trên server người dùng. Test runner dùng temp DB cho cả module-level `app.main`, port ngẫu nhiên và chỉ dừng subprocess do chính nó tạo.

## Đầu vào mốc 2

Dùng `GET /workflow` trên workspace demo mới và 12 conversations/raw messages. Các collection profiles/quotes/cases/tasks đang rỗng. Xây profile/revision/slot evidence, câu hỏi kế tiếp, reasons pass/fail/unknown, shortlist và lát UI trong S2. SF01–SF12 thuộc S2; SF04 cần nối quote S3; dữ liệu cặp compatibility thực còn chờ reviewer. [Coverage JSON](../evaluation/sales-workflow/coverage.json) ghi input, expected trước output, dữ liệu thiếu và mốc từng ca. Chỉ dùng đầu vào cần thiết trong prompt, không import module dưới `evaluation/` vào app.

Provider/model chưa cấu hình: tiếp tục manual/rules/test double với origin đúng, ledger chung 5 USD giữ nguyên. Hosting/public URL, visual browser QA, người review và holdout độc lập vẫn là gate mở. Không phát sinh API thật ở mốc 1; chưa tuyên bố 36 ca đạt hoặc luồng demo 8 bước đã chạy.
