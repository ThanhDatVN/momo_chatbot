# R4a · Giới hạn HTTP và phục hồi local

Cập nhật 29/11/2026. Revision `sales-0.3.0-ops-r4.1`. Lát này bổ sung giới hạn đầu vào bền qua restart và kiểm chứng backup–restore của workflow Sales. Identity/role, dùng thử shop/reviewer thật, model, HTTPS/host và visual R3 vẫn là các phần cần làm tiếp của R4.

## Giới hạn đầu vào

Middleware kiểm trước khi route nghiệp vụ đọc và ghi dữ liệu:

| Phạm vi | Mặc định |
|---|---:|
| Body mỗi request API | 2.000.000 byte |
| Thời gian đọc body | 15 giây |
| Request API toàn server | 2.000/phút |
| Request chưa xác thực theo peer | 120/phút |
| Request xác thực theo workspace | 600/phút |
| Thao tác ghi theo workspace | 120/phút |
| Tạo workspace theo peer | 60/phút và 60/giờ |
| Tạo workspace toàn server | 300/giờ |

Các đường tạo shop, import demo, workspace legacy, project ưu đãi và sample project cùng chịu giới hạn tạo mới; thay route không mở một hạn mức riêng. Preview và request thất bại cũng là lượt request. Bộ đếm dùng các cửa sổ thời gian cố định; sát ranh giới có thể có hai đợt request liên tiếp, không phải thuật toán sliding window.

Counter lưu trong SQLite `http_quotas`, dùng transaction để kiểm và tăng tất cả bucket cùng lúc. Các app instance cùng DB nhìn cùng bộ đếm; restart giữ hạn mức còn hiệu lực, bucket hết hạn được dọn. Key lưu là digest, không chứa nguyên văn IP, Bearer hoặc mã workspace; đây là metadata vận hành, không phải cơ chế ẩn danh tuyệt đối.

Bearer sai không trừ hạn mức của workspace được nhắm tới; vẫn chịu giới hạn public/toàn server. Body được đọc đủ và kiểm cả Content-Length lẫn các chunk trước khi route nghiệp vụ chạy. Vượt kích thước trả **413**, đọc chậm trả **408**, hết lượt trả **429** kèm `Retry-After`. Tất cả giữ `no-store`, mã request và log an toàn. Health/readiness/static vẫn dùng được khi API hết lượt.

UI Dữ liệu giữ form, JSON, preview và key thao tác khi gặp 429/413/408. Sau thời gian chờ, bấm lại thao tác để tiếp tục bằng cùng key. Hạn mức tính theo request, nên replay cũng có thể phải chờ; cơ chế idempotency nghiệp vụ vẫn quyết định không tạo trùng.

Đổi giới hạn bằng các biến `SALES_HTTP_*` trong [env mẫu](../deploy/.env.sales.example); tên field và validation tại [request_limits.py](../app/request_limits.py). Giá trị 0, âm, không hợp lệ hoặc vượt giới hạn cấu hình bị từ chối khi khởi động. Demo launcher dùng giá trị mặc định/cấu hình hiện có. Test server tạm dùng giới hạn cao được khai báo riêng; test hạn mức dùng policy thấp và clock điều khiển trong fixture, không chờ thời gian thực.

App lấy peer từ ASGI scope, không tự đọc `X-Forwarded-For` hoặc `X-Real-IP`. Launcher và Docker command dùng `--no-proxy-headers`. Khi có Caddy, nhóm request chưa xác thực có thể cùng peer proxy; cấu hình này giữ giới hạn tổng nhưng chưa phân biệt khách thật sau proxy. Muốn đổi cách xác định peer phải cấu hình trust ở server/proxy và kiểm lại, không tin header do client tự gửi.

## Backup, kiểm tra và restore

```powershell
python -m app.operations verify --source .runtime/sales-ops-r4-demo.sqlite3
python -m app.operations backup --source .runtime/sales-ops-r4-demo.sqlite3 --destination private-backups/snapshot-01.sqlite3
python -m app.operations restore --source private-backups/snapshot-01.sqlite3 --destination .runtime/recovered-new.sqlite3
```

Chọn đường dẫn mới cho mỗi backup/restore. CLI không ghi đè tệp đã có; source giữ nguyên. Backup dùng SQLite backup API và có thể lấy snapshot khi app đang chạy. Restore dùng path mới, chỉ trỏ app sang bản phục hồi sau khi dừng instance cần phục hồi; không thay DB bên dưới một process đang phục vụ.

`verify` mở chỉ đọc, kiểm integrity, ID/version tài liệu, liên kết token, schema/joins workflow Sales và counter quota; chỉ trả số lượng/trạng thái, không in tài liệu khách, token hoặc record ID. Backup được kiểm này trước khi báo thành công. Tệp backup không hoàn chỉnh bị xóa nếu kiểm thất bại; source và destination cũ không bị thay.

Restore giữ toàn bộ workspace, token hash, lịch sử, snapshot đơn và receipt tại thời điểm backup. **Không khôi phục được thay đổi sau snapshot**; report drill chủ động tạo một thay đổi sau backup để kiểm ranh giới này. Quota cũng giữ trạng thái tại snapshot, không biết các lượt sau đó; các cửa sổ quá hạn sẽ hết hiệu lực bình thường.

Restore luôn ghi marker chờ đối soát và giữ kín phần còn lại của trần API 5 USD, kể cả trường hợp snapshot đã hết ngân sách (marker có thể có số giữ bằng 0). App phát hiện marker trước khi cấu hình provider và vô hiệu backend model của cả ưu đãi/Sales, vì Sales có thể dùng ledger canonical khác DB workspace. Rules, đọc và nghiệp vụ local vẫn dùng được; `/api/workspace` báo `recovery_reconciliation_required`. Không xóa marker/ledger để gọi API tiếp; quy trình đối soát và mở lại model cần operator kiểm billing/ledger mới nhất, chưa tự động hóa ở lát này.

Backup là dữ liệu riêng gồm khách hàng, token hash và ledger. Bản tải JSON ở UI là export workspace; không phải bản thay thế cho backup DB đầy đủ hoặc khôi phục quyền truy cập trình duyệt. Restore không tái tạo Bearer gốc nếu người dùng đã mất key/session.

## Chạy và kiểm chứng

```powershell
python scripts/start_sales_ops_demo.py
python scripts/check_sales_ops.py
```

Demo dùng DB/cổng riêng `.runtime/sales-ops-r4-demo.sqlite3`. Runner tổng hợp dùng DB tạm, gồm kiểm đồng thời nhiều app, restart, spoof forwarded header, body chunked/chậm, giữ form và retry thực qua HTTP. Fixture `/test/advance` chỉ nằm ở tests, không có trong app hoặc image production.

[Acceptance](../evaluation/results/sales-ops-r4/checks.json), [drill phục hồi HTTP](../evaluation/results/sales-ops-r4/recovery-drill.json), [test hạn mức](../tests/test_request_limits.py), [test phục hồi](../tests/test_sales_recovery.py), [5 ca DOM/HTTP mới](../tests/runtime_limits_dom.cjs). Workflow drill đi từ tạo shop có nguồn → nhập/review giả lập → tư vấn → quote → đơn nháp → care, backup khi server đang chạy, restore path mới và khởi động HTTP lại. Kiểm token, quota, snapshot và replay data/order/care receipt, không tạo bản ghi trùng.

**LOCAL_RUNTIME_DONE:** 239 Python +7 data, 142 DOM/HTTP, 14 checkpoint recovery; restart S3/S4, 2 replay ưu đãi và S6 12/12 ca/49 assertion đều qua. 498 tệp bảo vệ giữ hash, source không đổi trong acceptance. [Kiểm bàn giao](../evaluation/results/sales-ops-r4/delivery-checks.json), [HTTP/asset/auth/verify demo](../evaluation/results/sales-ops-r4/demo-http.json). Demo riêng đang ở http://127.0.0.1:54463/sales-consult.

Đây là kiểm chứng **local với dữ liệu/người kiểm tra giả lập**, không là host recovery hay review thật. Không restart/reset/migrate DB/server người dùng, không gọi model hoặc tiêu phí API mới, không rebuild S6/S7 archive. Code engine/extraction/verification và expected coverage gốc giữ nguyên.

## Phần tiếp tục

- Identity/quyền của người thao tác, phân quyền review và lifecycle khóa truy cập; hiện Bearer workspace và tên reviewer tự khai vẫn là mô hình cũ.
- Chính sách lưu lịch sử: contract còn giới hạn 300 sources và 16 source IDs/bản ghi; chưa có archive/compaction tự động.
- Host/HTTPS, backup ngoài máy, đối soát billing và diễn tập recovery trên host; hạn mức cạnh mạng và giám sát tải thực.
- Visual R3, bộ ngôn ngữ độc lập, model/shop/reviewer/người ngoài thật. SF12/SF36 và coverage 30 full/2 partial/4 F10 chưa làm/0 reviewed không tăng trạng thái vì test local này.

Xem [kế hoạch R1–R5](sales-development-plan-2026-11-28.md) cho thứ tự hiện hành.
