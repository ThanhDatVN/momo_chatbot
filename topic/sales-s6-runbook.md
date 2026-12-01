# Runbook bản thử Sales · S6

**28/11/2026 · bản chuẩn bị local, chưa public deploy.** Candidate ở `output/sales-s6-candidate/`; [manifest](../.runtime/output-archive-2026-12-01/sales-s6-candidate/candidate-manifest.json), [kiểm HTTP/khôi phục](../evaluation/results/sales-s6/candidate-ops.json). Đây chưa phải gói bài nộp S7.

## Trạng thái và đầu vào còn thiếu

Đã có Docker CLI/Compose; Compose config kiểm cú pháp qua với env giả trong thư mục tạm. Docker daemon không chạy/không có engine pipe, nên **chưa build hoặc chạy image Linux**. Đã giải nén candidate vào thư mục sạch, chạy Python backend qua HTTP trên DB/cổng tạm, kiểm 40 scenario, quote 320.000đ → một nháp → case/chờ shop/task → kill/restart → backup/restore và replay receipt. Đây không phải container/cloud, browser hoặc người ngoài.

Chưa có host/account, domain/public URL, xác nhận chi phí hosting, provider/key/model/giá token hoặc phiên người ngoài. Render được tìm thấy trong danh mục tích hợp nhưng chưa cài/kết nối; chưa truy cập tài khoản đó. Nếu dùng Render, cần cài/kết nối, chọn dịch vụ Docker và disk bền phù hợp tài khoản, nguồn repo hoặc registry/image, rồi kiểm lại URL. Nếu dùng host Linux có sẵn, cần operator đăng nhập và quyền Docker/DNS/disk. Không gửi key/password trong chat.

## Nội dung candidate

Dockerfile thêm **15 tệp runtime Sales** cần cho starter và thư viện: 7 input starter, 6 input scenario, 2 tệp facts/registry public. Không copy `quote-cases`, events dùng riêng evaluation, labels, expected, review, DB, token, cache, ledger hoặc `.env` thật. Runtime chỉ đọc allowlist qua adapter hiện có. `.dockerignore` loại evaluation/tests/runtime và giữ đúng input cần thiết. Theo [Docker build context](https://docs.docker.com/build/concepts/context/), file bị ignore không có trong ngữ cảnh COPY; vì vậy chỉ cấu hình Compose hoặc health xanh chưa chứng minh Góc thử hoạt động.

Một app instance/worker, SQLite trên volume `sales-state`; `PROMOTION_DB` và `PROMOTION_LEDGER_DB` cùng `/state/sales.sqlite3`. Đường ledger explicit sửa lỗi canonical mặc định trỏ vào `.runtime` không ghi được trong container read-only. Cache lưu cùng DB, không có quota mới theo workspace/demo. Caddy giữ TLS state ở volume riêng, không retry POST. Backend giữ quyền Bearer từng workspace; token người bán không phải shopper/staff RBAC. Không chia sẻ token giữa người thử; mỗi người bấm tạo workspace synthetic riêng.

## Deploy trên host Linux đã được cấp

1. Đưa candidate lên host riêng bằng kênh có quyền; kiểm hash ZIP/file theo manifest. Chọn source/image cố định. Kiểm dependencies và license notices trước phát hành. Chưa có image digest thực đo; phải ghi sau build.
2. Tạo `deploy/.env.sales` bằng secret editor từ `deploy/.env.sales.example`. Điền domain sở hữu, giữ rules/fallback nếu provider chưa xác minh. Không in `docker compose config` đầy đủ, env hoặc headers. Không đưa key vào build args, frontend, URL hoặc ZIP; dùng secret manager/platform env riêng. Compose hỗ trợ [secret file theo service](https://docs.docker.com/compose/how-tos/use-secrets/); app hiện đọc key từ env, nên nếu dùng file secret cần adapter được thử trước, không tự cho rằng `_FILE` đã hỗ trợ.
3. Chuẩn bị volume mới cho trial, UID 10001 ghi được. Không mount DB người dùng local ra bản public. Khi bật model ở host mới phải bàn giao/đối soát ledger canonical toàn dự án, ngăn hai môi trường cùng chi độc lập; tuyệt đối không dùng DB mới để mở lại 5 USD. Hiện ledger local đọc-only là 0 call/0 charge; paid calls chưa bật.
4. Chạy trên host:

```sh
docker compose --env-file deploy/.env.sales -f deploy/sales.compose.yaml config --quiet
docker compose --env-file deploy/.env.sales -f deploy/sales.compose.yaml up -d --build
docker compose --env-file deploy/.env.sales -f deploy/sales.compose.yaml ps
```

App chỉ expose nội bộ 8000, proxy public 80/443. Giữ một replica; không dùng `down -v`. Disk cần hạn mức/giám sát dung lượng và owner vận hành thật. Đường dẫn URL thử là `https://<domain>/sales-consult`, care cùng origin. Tên/tiền/khách là synthetic, chưa review nghiệp vụ thật.

Nếu chọn Render thay Compose: Docker runtime, một instance, mount disk `/state`, hai biến DB/ledger như trên, health path `/ready`; ghi image/source/version và kiểm file owner. Theo [Render disks](https://render.com/docs/disks), chỉ phần dưới mount path bền qua restart/deploy; theo [health checks](https://render.com/docs/health-checks), `/ready` phải trả thành công đúng giới hạn platform. Config chưa tạo dịch vụ hoặc tính phí. Kết nối tài khoản không tự là chấp thuận mua plan hosting.

## Model thật và ngân sách

Rules/báo giá/care thủ công vẫn dùng được khi AI chưa cấu hình. Trước bật OpenAI: xác minh tài liệu model snapshot, API và giá token hiện hành từ nguồn chính thức; điền tên snapshot/rates vào env trên server; ghi operator/date/URL thật vào bản riêng của `deploy/sales-model-attestation.example.json`. Không chọn model/giá từ dữ liệu cũ. Trần toàn dự án 5.000.000 micro-USD; evaluator tối đa 1.500.000 và giữ ít nhất 2.000.000 cho demo BGK. Call timeout/usage chưa biết giữ reservation; cache hit không thêm call.

```powershell
# Chỉ khi cấu hình/attestation/ledger canonical sẵn; có paid calls thật.
python scripts/run_sales_s6_model.py --attestation <private-attestation.json>
```

Entry point kiểm provider, attestation <24h, model/rate và DB canonical đã tồn tại trước khi gọi. Pin nguồn prompt `sales-need-0.2`/SHA và backend trước output; lưu call IDs, token, cost/reservation và latency thật. Validator có thể fallback; báo riêng fallback/cached/AI, không coi output Rules là chất lượng model. Baseline LLM và review free-text vẫn cần lượt đo riêng. Không tự tiêu hết quota để thử lỗi.

## Kiểm tra URL từ bên ngoài trước mở thử

- Ghi URL HTTPS, thời điểm Asia/Saigon, source/image hash, owner và người dự phòng thật. Dùng thiết bị/mạng ngoài host; không gọi fresh HTTP client localhost là người ngoài.
- `/health`, `/ready`, `/sales-consult`, `/sales-care` và asset đúng source. Thử tạo workspace mới, một ca thiếu thông tin, no-match, khách sửa yêu cầu, quote stale/diff/duyệt/confirm và bàn giao/task. Copy vẫn chưa gửi; nháp chưa giữ hàng/thanh toán.
- Token sai/thiếu trả 404; workspace A không đọc được B. Không có listing workspace công khai; đường `/data`, `/.runtime`, `/evaluation` không serve dữ liệu riêng. Không thêm Basic Auth chặn mọi request mà chưa xử lý xung đột header Authorization với Bearer của API.
- Reload/browser thật: 1440/768/390/360 CSS px, zoom 200%, Tab/Shift-Tab/Enter/Space/Escape/trả focus, tray không che focus, status/live region và reduced motion. [Checklist browser còn mở](../evaluation/results/sales-s6/browser-gate.json).
- Restart container và host; snapshot đơn/receipt/case/task/cache/ledger giữ nguyên. Ghi cả lỗi/failure, không chỉ đường thành công. Mới khi đó đánh dấu online/browser/durability host tương ứng.

## Backup/restore và sự cố

Backup chứa dữ liệu riêng và token hash; giữ ở kho riêng có quyền, ngoài static/ZIP. Dùng SQLite backup API, không copy file đang ghi:

```sh
docker compose --env-file deploy/.env.sales -f deploy/sales.compose.yaml exec app python -m app.operations backup --destination /state/backups/before-release.sqlite3
# Restore: dừng app, giữ file lỗi nguyên trạng, dùng destination mới.
python -m app.operations restore --source private-backup.sqlite3 --destination recovered.sqlite3
```

CLI kiểm integrity, không ghi đè file cũ; restore đặt hold cho toàn ngân sách còn lại để chặn paid calls đến khi đối soát billing/ledger. Đọc, quote và case thủ công vẫn chạy. Gắn path phục hồi mới, owner UID 10001, khởi động đúng image đã chốt. Local S6 đã thử replay confirm sau care và restore, auth/cache/task giữ nguyên và reserve thêm 1 micro-USD bị chặn bởi hold; fixture đó không phải tiền billed.

Operator xác nhận tần suất backup/retention, thử restore ngoài host, kiểm `/ready`, disk/quota/log trước mỗi demo và ít nhất mỗi 4 giờ khi chấm. Log chỉ request ID/route template/status/latency; không bật access/debug log chứa token/path/body. Không reset volume/ledger khi quota hết.

## Đầu vào mốc 7

Candidate/manifest + [report S6](../evaluation/results/sales-s6/report.json), coverage 36 dòng + [scope/gaps](sales-s6-evaluation.md), screenshot/phiên thật khi có, URL và image/source hash đã kiểm từ ngoài, provider pin/cost thật nếu bật. Chưa có URL/model/reviewer/browser/MP4 thì gói Sales phải ghi incomplete; không dùng gói ưu đãi cũ thay Sales. Theo [competition](competition.md), chốt trước 03/12/2026 23:59:59 GMT+7, giữ truy cập đến hết 11/12, không tự thay bài sau hạn. Đăng ký/nộp/biên nhận do đội xác nhận, không được tự tạo.
