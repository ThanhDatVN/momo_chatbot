# R4c · Lịch sử phiên bản và chuẩn bị đối soát model

Cập nhật 29/11/2026. Revision `sales-0.3.0-history-r4c.1`. Lát này lưu trạng thái Sales qua từng lần ghi, giữ nguồn hiện hành gọn hơn khi sửa catalog và bổ sung công cụ chuẩn bị đối soát sau restore. Công cụ đối soát chỉ đọc và luôn giữ khóa model.

## Cách dùng lịch sử

```powershell
python scripts/start_sales_history_demo.py
python scripts/check_sales_history.py
```

Demo dùng DB/cổng riêng `.runtime/sales-history-r4c-demo.sqlite3`, chế độ rules/fallback. Tại **Dữ liệu → Lịch sử phiên bản**, chọn **Tải lịch sử**, mở phiên bản cần xem hoặc tải trang cũ hơn. Bản xem hiển thị giá, tồn, nguồn và toàn bộ dữ liệu đã lưu; không điền lại editor hoặc ghi đè nháp. Không có thao tác rollback từ giao diện.

Mọi vai trò có quyền đọc workspace đều được xem lịch sử nghiệp vụ của workspace đó, gồm dữ liệu khách cũ. Quyền này theo mô hình đọc toàn workspace hiện hành; chưa tách khách theo nhân viên. Khóa hết hạn/thu hồi không lấy thêm lịch sử được. Dữ liệu đã tải về trình duyệt vẫn là dữ liệu riêng mà người đọc đã nhận.

API cần Bearer hiện hành:

- `GET /api/sales/{id}/history?limit=20&before_version=N`: tối đa 50 mục/trang, thứ tự mới đến cũ; dùng `next_before_version` cho trang tiếp.
- `GET /api/sales/{id}/history/{version}`: trả bản nghiệp vụ đầy đủ chỉ đọc, thời điểm ghi nhận và hash đối chiếu. Không trả document quyền, credential hash hoặc Bearer.

Workspace mới có lịch sử từ phiên bản 1. DB đã tồn tại trước R4c chỉ có mốc trạng thái hiện tại và lần thay đổi mới khi ghi lần đầu sau nâng cấp. Mốc này được đánh dấu `baseline_existing_state`, có thời điểm **ghi nhận hiện tại**, không dựng lại thời điểm/người thao tác hoặc trạng thái chưa từng được lưu. Chỉ đọc không tự sinh phiên bản.

## Transaction, checkpoint và nguồn

`revision_history` chứa hai chuỗi tách biệt: `business` cho Sales và `access` cho metadata quyền. Mỗi lần ghi mới lưu journal trong cùng transaction với document, kiểm CAS và head hash; journal không ghi được thì nghiệp vụ cũng rollback. Replay receipt và preview không sinh phiên bản nghiệp vụ. Các thay đổi quyền có version riêng và không làm stale báo giá.

Phiên bản đầu và mỗi 25 phiên bản là checkpoint đầy đủ; các phiên bản giữa lưu delta set/remove/append/truncate với đường dẫn JSON có phân biệt kiểu. Đọc một phiên bản cần tối đa 24 delta sau checkpoint. Mỗi mục có hash payload/document/metadata và liên kết hash mục trước. SQL trigger cấm UPDATE/DELETE journal qua thao tác thông thường. Đây là kiểm toàn vẹn trong SQLite, chưa có chữ ký hoặc chứng cứ chống người có toàn quyền sửa DB. `python -m app.operations verify --source PRIVATE_DB` kiểm toàn bộ chuỗi và đối chiếu head với document đang phục vụ; đọc phiên bản kiểm đoạn tái dựng từ checkpoint.

Khi sửa dữ liệu shop:

- Bản ghi giữ nguồn gốc đầu tiên làm mốc cho metadata và các nguồn đang được từng trường sử dụng, cùng nguồn của lần sửa mới. Không nối vô hạn mọi nguồn sửa cũ vào bản ghi hiện tại.
- Các lựa chọn tư vấn có kiểm tra tham chiếu bản ghi vừa đổi được bỏ khỏi trạng thái hiện hành; ID, fingerprint và trạng thái đề xuất vẫn còn để UI yêu cầu phân tích lại. Lựa chọn trước đó còn nguyên ở lịch sử phiên bản.
- Báo giá, đơn nháp, case và các snapshot đã lưu không được viết lại. Nguồn còn được chúng, nhu cầu, review hoặc receipt sử dụng vẫn được giữ trong registry hiện hành.
- Nguồn không còn được dữ liệu hiện hành tham chiếu chỉ còn trong journal; preview báo số nguồn chuyển sang lịch sử và các lựa chọn cần phân tích lại. Commit lưu cả trước/sau bằng transaction.

Ca hồi quy sửa giá 305 lần kiểm được mọi phiên bản, giá cuối và giới hạn nguồn hiện hành. Đây không phải đo tải production hoặc chứng minh dung lượng lưu trữ không giới hạn. Journal vẫn tăng và cần tính dung lượng/backup khi vận hành thực.

## Giới hạn còn giữ

Contract vẫn giới hạn **300 nguồn/workflow, 16 source IDs/bản ghi**, cùng giới hạn catalog/hội thoại/khách/đề xuất hiện có. Nếu các nguồn đều còn được hồ sơ/snapshot sử dụng, hệ thống chặn thay đổi thay vì xóa chứng cứ để vượt cap. Đóng ca chưa chuyển ca ra khỏi document hoạt động.

Access vẫn giữ **100 principal, 500 credential, 1.200 receipt**. Thu hồi không xóa danh tính/key hash cũ. Journal quyền riêng được backup/verify nhưng chưa có compaction hay API công khai để tải về. Việc lưu trữ ca đã đóng và thu gọn access cần giữ kiểm tra key reuse, receipt/idempotency, quyền đọc, snapshot và truy vết tác giả trước khi bỏ dữ liệu khỏi document hoạt động. Phần này tiếp tục ở R4d.

## Chuẩn bị đối soát sau restore

Ví dụ dưới đây cần thay bằng đường dẫn DB và tài liệu riêng thực tế; không dùng các con số giả lập trong test làm billing thật:

```powershell
python -m app.model_reconciliation --database PRIVATE_RESTORED_DB --canonical-ledger PRIVATE_LATEST_LEDGER --billing-evidence PRIVATE_EVIDENCE_JSON --output NEW_PRIVATE_PLAN_JSON
```

Có thể bỏ `--billing-evidence` để nhận danh sách điều kiện còn thiếu. `--canonical-ledger` mặc định là DB được kiểm; nếu ledger chuẩn ở nơi khác phải chỉ đúng bản mới nhất, không dùng snapshot cũ thay cho ledger mới. File output phải mới và ở ngoài thư mục static.

Schema tài liệu đầu vào: `operator` (tên), `source_note` (căn cứ billing), `period_end` (ISO timestamp), `billed_microusd` (số nguyên không âm, USD × 1.000.000), `includes_all_project_calls: true`. Đây là xác nhận do operator cung cấp, chưa được kiểm trực tiếp với provider; công cụ không gọi mạng.

Plan hợp nhất call IDs từ snapshot và ledger mới, giữ mức charge/reservation cao hơn cho cùng call, báo mâu thuẫn provider/model/prompt, usage chưa rõ, thiếu billing/hold và vượt ngân sách dự án 5 USD. `remaining_upper_bound_microusd` chỉ là cận trên để xem xét, không phải ngân sách được phép tiêu. Cần kiểm kỳ billing, call thiếu trong ledger và reservation chưa chốt bằng dữ liệu thật.

**`opens_model_access` luôn false**, kể cả khi đủ đầu vào để operator xem xét (`ready_for_operator_review`). Công cụ không áp dụng hợp nhất ledger, không xóa recovery hold, không cấp lại khóa và không cấu hình model. File đã có không bị ghi đè; stdout chỉ báo trạng thái và blockers. Model vẫn bị chặn bởi cơ chế R4a. Một thao tác apply/unlock cần thiết kế và kiểm chứng tiếp, gắn ledger chuẩn/triển khai thực, trước khi đưa vào sử dụng.

## Bằng chứng và phần còn mở

[Acceptance](../evaluation/results/sales-history-r4c/checks.json), [test lịch sử và provenance](../tests/test_sales_history.py), [test plan đối soát](../tests/test_model_reconciliation.py), [UI/HTTP](../tests/history_dom.cjs), [backup/restore](../evaluation/results/sales-history-r4c/recovery-drill.json), [managed restore](../evaluation/results/sales-history-r4c/managed-recovery-drill.json).

**LOCAL_HISTORY_DONE:** 269 Python +7 data, 158 DOM/HTTP (14 Python +8 DOM mới), recovery 16/16 thường và 20/20 managed, restart S3/S4, 2 replay và S6 12/12 ca/49 assertion đều qua. 629 tệp bảo vệ và source giữ hash trong acceptance cuối. [Kiểm bàn giao](../evaluation/results/sales-history-r4c/delivery-checks.json). Demo hiện hành: http://127.0.0.1:59561/sales-data. Các server demo trước giữ backend cũ; dùng demo R4c để xem lịch sử mới.

Các phép thử dùng dữ liệu, người thao tác và billing giả lập trên DB/cổng tạm; chưa là visual QA, billing/provider thực, reviewer/shop/người ngoài hoặc host recovery. Không reset/migrate/restart DB/server người dùng, không gọi model hay phát sinh chi API mới. Core ưu đãi và 36 kỳ vọng coverage gốc giữ nguyên; S6/S7 archive chưa rebuild. Xem [kế hoạch hiện hành](sales-development-plan-2026-11-28.md) cho phần R4d và điều kiện R5.
