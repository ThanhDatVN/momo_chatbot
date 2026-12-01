# Vận hành môi trường chính và khôi phục

**A1 · 29/11:** [trợ lý AI local](sales-ai-a1.md), launcher `scripts/start_sales_ai_demo.py`, model Qwen3:4b được pin digest, backend chỉ localhost/GGUF local và không provider trả phí. Request/receipt AI gắn principal, có call usage/latency/charge 0; preview không sửa nghiệp vụ. Backup/verify kiểm bảng AI, restore vẫn khóa inference. Demo mới dùng DB/cổng riêng; xem HANDOFF cho URL/evidence. Tiếp tục chất lượng A1 trước archival/access R4d.

**R4c · 29/11:** [lịch sử/nguồn/plan đối soát chỉ đọc](sales-history-r4c.md). Backup/verify kiểm cả journal business/access và head hiện hành; restore giữ phiên bản nghiệp vụ, append chuyển trạng thái quyền khi khóa/cấp owner mới. `python -m app.model_reconciliation` nhận ledger và billing riêng, xuất file plan mới; không áp dụng hợp nhất hoặc bỏ model hold.

**R4b · 29/11:** [thành viên/quyền và cấp lại owner sau restore](sales-access-r4b.md). Workspace managed sau restore bị khóa và revoke toàn bộ khóa trong snapshot; operator dùng `python -m app.access_recovery` với DB restored và file khóa mới trước khi mở phục vụ. Không làm sống lại credential cũ và không bỏ model recovery hold. Các khối S6/S7/R4a bên dưới là lịch sử.

**Hiện hành R4a · 29/11:** [giới hạn HTTP và verify/backup/restore local](sales-ops-r4.md), [acceptance](../evaluation/results/sales-ops-r4/checks.json), [drill HTTP](../evaluation/results/sales-ops-r4/recovery-drill.json). 239 Python +7 data, 142 DOM/HTTP, restart/replay/S6 đều qua. Quota bền qua restart, cap/timeout body trước ghi; restore kiểm graph Sales/token/quota, giữ marker chặn cấu hình model tới khi đối soát kể cả ledger canonical riêng. Chưa diễn tập trên host, identity/role và vận hành thật còn mở. Source/gói S6–S7 bên dưới là archive trước các bản sửa; dùng HANDOFF cho trạng thái hiện hành.

**S7 · 28/11 · PREPARED_INCOMPLETE:** [bộ bài/runbook duy trì bản chốt](sales-s7-submission.md#runbook-duy-trì-truy-cập-bản-chốt), [manifest Sales](../.runtime/output-archive-2026-12-01/sales-s7/manifest.json). Source ZIP Sales đã có; chỉ kiểm source giải nén/HTTP local, chưa host/container. Dùng runbook Sales S6 bên dưới cho triển khai; giữ đúng image/source/hash khi nộp và duy trì tới hết 11/12, không sửa bài sau hạn 03/12 23:59:59 GMT+7. URL/model/review/browser/MP4 vẫn thiếu, chưa READY/SUBMITTED. Owner/người dự phòng và ngân sách host cần đội xác nhận.

**Hiện hành cho Sales · S6 · 28/11/2026:** [runbook Sales](sales-s6-runbook.md), [report S6](../evaluation/results/sales-s6/report.json), [candidate](../.runtime/output-archive-2026-12-01/sales-s6-candidate/candidate-manifest.json). Candidate có 15 input runtime, không expected/labels/DB/secrets; DB và canonical ledger trên `/state`, volume trial riêng. Layout giải nén đã chạy HTTP 40 scenario/quote/draft/case/task và kill/restart/backup/restore/auth/cache/replay/ledger hold. Compose CLI có và config parse qua; Docker daemon không chạy, chưa image/container/cloud. Provider/model/rates/host/account/public URL/browser/người ngoài còn thiếu; không có chi API mới. Phần dưới giữ runbook module ưu đãi cũ; dùng `deploy/sales.compose.yaml` + `.env.sales.example` cho bản Sales cô lập và giữ ledger toàn dự án, không reset quota theo DB.

**27/11/2026: M6 IN_PROGRESS, chưa có URL công khai.** Chọn một host Linux chạy Docker Compose với disk/volume bền, một app instance và một Caddy reverse proxy. Đây là cấu hình đã chuẩn bị, chưa phải môi trường đã deploy. Workspace chưa có cloud auth; Docker daemon/Compose plugin không sẵn. Không dùng tunnel phụ thuộc laptop hoặc bản Sites chỉ có frontend để thay URL sản phẩm.

## Đầu vào còn thiếu

Operator cần cung cấp host đã đăng nhập, DNS/domain trỏ đúng host, disk bền, provider/model thật và giá token đã kiểm tra. Không gửi key trong chat hoặc nhập frontend. Chưa xác nhận credit/chi phí host, team registration, owner vận hành và người dự phòng; không tự tạo danh tính. Ngân sách API toàn dự án vẫn 5 USD, không đồng nghĩa ngân sách hosting đã được duyệt.

## Lệnh deploy đã chuẩn bị

Trên host Linux có Docker Engine/Compose v2, giải nén source vào thư mục riêng. Sao chép `deploy/.env.production.example` thành `deploy/.env.production` và điền bằng secret editor của host; file đã điền không được vào source ZIP. Domain phải được operator sở hữu, DNS trỏ đúng máy, cổng 80/443 truy cập được. Giá/model không có default cũ.

```sh
docker compose --env-file deploy/.env.production -f deploy/compose.yaml config --quiet
docker compose --env-file deploy/.env.production -f deploy/compose.yaml up -d --build
docker compose --env-file deploy/.env.production -f deploy/compose.yaml ps
```

Không in `docker compose config` đầy đủ hoặc `docker inspect` vào log công khai vì có thể có env secret. App chỉ expose port nội bộ 8000; Caddy làm TLS/cổng công khai. Named volume `promotion-state` giữ SQLite/project/cache/ledger chung, hai volume Caddy giữ state chứng chỉ. Dockerfile chạy user không phải root, một worker; không scale nhiều container SQLite hoặc đổi volume theo phiên. App read-only ngoài `/state` và `/tmp`. Không dùng `down -v` hoặc reset DB để né quota.

Image Python vẫn pin dòng 3.11 slim, dependencies pin `requirements.lock`; Caddy pin 2.10.2. Khi deploy thật phải ghi image digest/image ID, platform và source hash vào biên bản release; hiện chưa build nên không có digest đo được. Chưa coi cấu hình Compose/TLS là qua nghiệm thu container/cloud.

## Cổng kiểm tra trên host thật

1. Mở HTTPS từ thiết bị/mạng khác, không dùng laptop dev làm server. `/`, `/health`, `/ready`, `/api/workspace` phải trả đúng bản; `/ready` kiểm tra đọc SQLite. Ghi URL, thời điểm, app/source/image version.
2. Chạy fixed và percentage: nguồn/review/candidate riêng, witness/trace/tiền, sửa/rerun, export và replay offline. Rounding thiếu phải inconclusive. Review thực dùng tên người thực hiện, không dùng fixture acceptance làm R1.
3. Reload, restart app container rồi kiểm tra project/token/report/ledger còn nguyên. Thử reboot host và khôi phục backup trên volume mới. So dữ liệu bất biến, không đòi bundle hash giữa hai export giống nhau vì `exported_at` thay đổi.
4. Với một người ngoài đội chưa biết UI, ghi vai trò, input hash, thời gian/công sửa kể cả ca thất bại và mức hiểu giới hạn theo M5. Không tự gửi lời mời hoặc tạo danh tính người thử. Chưa có phiên này.
5. Lỗi provider và quota dùng môi trường kiểm tra riêng/test double có nhãn; không tiêu hết tiền provider thật để thử. Chỉ model thực mới được đưa vào số đo model. Không đưa test provider vào image production.

## Timeout, quota và log

Extraction timeout 20s/attempt, retry tối đa 1; engine tối đa 200 ca, mặc định 2.000ms, hard time limit 30.000ms kiểm tra giữa ca. Caddy chờ response header tối đa 75s, không retry POST. Ledger SQLite reserve atomic trước attempt, trần 5.000.000 micro-USD chung; timeout/usage chưa biết giữ reservation. Provider key ở env của app server; proxy chỉ nhận domain. Không có key hoặc model thì AI báo lỗi phục hồi được, không fallback giả.

Chạy Uvicorn với `--no-access-log`. Middleware ghi request ID tự sinh, method đã lọc, route template, status và latency; không ghi path/query thực, headers, source, body, token, exception message/traceback. Error không xử lý trả `internal_error` chung. API trả no-store; project/report cần Bearer token, không có public list. Bản test đã dùng canary key/token và kiểm tra không có trong log/export. Đừng bật HTTP debug hoặc log toàn env trong production.

## Backup và phục hồi

Backup là tài sản riêng chứa toàn bộ source, project, token hash, cache và ledger; không đưa vào static, source ZIP hoặc gửi người ngoài. Dùng SQLite backup API, không copy file DB đang ghi. Chọn tên backup mới mỗi lần, giữ ngoài máy host theo quyền riêng phù hợp.

```sh
docker compose --env-file deploy/.env.production -f deploy/compose.yaml exec app python -m app.operations backup --destination /state/backups/before-freeze.sqlite3
```

Đưa bản backup ra kho riêng có kiểm soát truy cập bằng công cụ host. Kiểm tra hash và `PRAGMA integrity_check`. Để restore: dừng app, giữ bản lỗi nguyên trạng, dùng volume/path phục hồi mới. CLI không ghi đè file đã có:

```sh
python -m app.operations restore --source private-backup.sqlite3 --destination recovered.sqlite3
```

Trỏ `PROMOTION_DB` tới DB đã khôi phục trong host/container volume, giữ owner UID 10001, rồi khởi động lại. Snapshot giữ ledger ở thời điểm backup nhưng không biết phí gọi sau đó; **restore CLI tự giữ kín toàn phần ngân sách còn lại để chặn paid call**, trong khi đọc/report/engine vẫn dùng được. Operator phải đối soát ledger mới nhất và billing provider trước khi mở lại AI, không xóa hold hoặc tạo DB mới để tiếp tục chi. Bình thường restart cùng volume không tạo hold, không reset ledger. Chưa có quy trình đối soát tự động hoặc cam kết không mất giao dịch sau snapshot.

## Lịch duy trì và đóng băng

Đây là kế hoạch, chưa phải giám sát/schedule đã cài. Owner vận hành và người dự phòng chưa xác nhận. Trước mỗi phiên demo và ít nhất mỗi 4 giờ khi đang chấm: kiểm tra HTTPS/ready, quota, disk, khả năng đọc report. Backup trước release và tối thiểu mỗi ngày; thử restore bằng đúng bản source/image. Giữ tối thiểu hai snapshot riêng, kèm source/image/config fingerprint, không kèm secret trong manifest công khai.

Trước **03/12/2026 23:59:59 GMT+7**, chốt package/hash/image và tài khoản thử nếu có; không thay bài sau hạn. Giữ host/domain/provider và quyền truy cập đến hết **11/12/2026** theo Điều 10. Sự cố: ghi giờ/request ID, kiểm tra hạ tầng, khôi phục đúng image/source/snapshot đã chốt; nếu cần thay nội dung bài thi thì hỏi BTC qua kênh chính thức, không tự suy được phép sửa sau hạn. Chưa gửi liên hệ BTC hoặc xác nhận nộp thay đội.

## Bằng chứng hiện tại

[M6 checks](../evaluation/results/m6-checks.json): cài sạch venv từ lock, pip check; 82 test Python + 7 dữ liệu; ba project local HTTP qua kill/restart và backup/restore, cùng dữ liệu/export payload và report access. Ba bundle replay đúng. Fresh HTTP client thiếu token 404, có token 200; đây không phải người dùng ngoài hoặc mạng công khai. Timeout double 504/2 attempt, quota double 429/0 attempt; draft giữ nguyên. Ledger fixture được ghi rõ không phải tiền billed. [Lỗi handle backup trước sửa](../evaluation/results/m6-before-backup-handle-fix.json) được giữ; sửa đóng connection SQLite tường minh, chạy lại qua. Cloud/volume/TLS/browser/video vẫn chưa được nghiệm thu.

Nguồn triển khai đã đối chiếu: [Docker Compose env interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/), [Caddy reverse proxy](https://caddyserver.com/docs/caddyfile/directives/reverse_proxy), [request body](https://caddyserver.com/docs/caddyfile/directives/request_body), [Caddy 2.10.2](https://github.com/caddyserver/caddy/releases/tag/v2.10.2). Tài liệu tham khảo không thay kết quả deploy.
