# Đưa Momo lên host từ GitHub

**Phương án được chọn hiện tại: chỉ dùng miễn phí.** Đọc [FREE-DEPLOY.md](FREE-DEPLOY.md). `railway.json` mặc định dùng web 512 MB và AI ZeroGPU tách biệt. Những cấu hình nguyên model trên một instance bên dưới là lựa chọn tham khảo nếu sau này có ngân sách, chưa được chọn để tạo tài nguyên.

Repo đích do người dùng cung cấp: https://github.com/ThanhDatVN/momo_chatbot.
Kiểm tra ban đầu ngày 01/12/2026: repo trống. Mã triển khai được chuẩn bị trong checkout riêng, không kèm `.runtime`, DB, token, model weights hay video. Git giữ mã nguồn và kích hoạt build; host vẫn cung cấp RAM, CPU, HTTPS và ổ dữ liệu.

## Cấu hình chung

`Dockerfile.managed` gộp Ollama và FastAPI trên một instance Linux. Chọn 8 GB RAM, khoảng 4 vCPU, một replica và ổ dữ liệu gắn vào `/state`. Chỉ FastAPI nhận kết nối bên ngoài; Ollama lắng nghe loopback. Chạy một worker Uvicorn để giữ nguyên mô hình concurrency và SQLite của ứng dụng.

Entry point kiểm ổ mount, chuẩn bị quyền ghi, hạ quyền khỏi root, chạy Ollama, kiểm model/digest rồi mở web. Mô hình đã xác minh được tái sử dụng trên volume khi restart. Nếu Ollama hoặc web chết, tiến trình chính dừng để host restart cả cặp. `/ready` là health check; cần kiểm riêng `/api/sales-ai/status` và một lượt AI mới trước khi đưa URL vào hồ sơ.

`/state/db/` giữ SQLite, `/state/models/` giữ model và `/state/home/` giữ cấu hình Ollama. Không chạy nhiều replica độc lập với nhiều bản SQLite khác nhau. Đây là bản triển khai một instance có backup, chưa phải hệ thống HA hoặc failover nhiều vùng. Snapshot ổ không thay thế backup SQLite nhất quán và bài kiểm restore.

## Railway: ưu tiên khi tài khoản đã có gói phù hợp

1. Kết nối repo và chọn nhánh triển khai. Railway đọc `railway.json`, build `Dockerfile.managed`.
2. **Trước lượt deploy đầu:** gắn volume `/state`, đặt giới hạn service 8 GB RAM / 4 vCPU, một replica; tắt Serverless/sleep. Chọn Singapore nếu tài khoản và gói cho phép.
3. Tạo domain HTTPS của Railway, port trỏ tới biến `PORT` do nền tảng cấp.
4. Kiểm health check, AI và dữ liệu qua restart/redeploy. Xem RAM/CPU thực tế và đặt cảnh báo chi phí phù hợp; hard limit dừng service sẽ làm mất truy cập khi chạm trần.

Hobby có mức tối thiểu 5 USD/tháng, không phải giá trọn gói. Theo tài liệu kiểm ngày 01/12/2026, RAM 10 USD/GB-tháng, CPU 20 USD/vCPU-tháng, volume 0,15 USD/GB-tháng, egress 0,05 USD/GB; tính theo tài nguyên sử dụng. Free/Trial chỉ có 0,5/1 GB RAM và volume 0,5 GB, không đủ bản Qwen3:4b này. Volume Hobby mặc định 5 GB, có thể tăng trên gói trả phí; nên chọn 10 GB để có chỗ cho DB, tải model và bản sao vận hành. Phải duyệt chi phí trước khi nâng gói hoặc tạo tài nguyên tính tiền.

Nguồn: [Railway pricing](https://docs.railway.com/pricing/plans), [volumes](https://docs.railway.com/volumes/reference), [config as code](https://docs.railway.com/config-as-code/reference), [GitHub autodeploys](https://docs.railway.com/deployments/github-autodeploys).

## Fly.io: kiểm soát rõ VM và volume

`fly.toml` chuẩn bị VM shared 4 vCPU / 8 GB ở Singapore, một volume 10 GB, HTTPS, health check và không tự sleep. Chọn app name còn trống tại bước tạo app. Triển khai bằng `fly deploy --config fly.toml --app TEN_APP --ha=false` để không tự tạo thêm instance. Xác minh chỉ có một Machine/volume đúng vùng sau deploy. Không dùng clone/scale ngang cho SQLite hiện tại.

Fly tính tiền Machine đang chạy theo vùng và thời gian, volume theo dung lượng cấp, cộng egress; cần xem giá VM thực tế trong tài khoản trước khi tạo. Tài liệu hiện liệt kê RAM bổ sung 6 USD/GB-tháng và volume 0,15 USD/GB-tháng. Shared CPU cần đo độ trễ Qwen trên host thật; không suy ra tốc độ từ máy quay demo. Nếu cần performance CPU, phải xem lại ngân sách trước khi đổi loại máy.

Nguồn: [Fly pricing](https://docs.fly.io/about/pricing), [fly.toml](https://docs.fly.io/reference/configuration).

## Render: cấu hình trực tiếp bằng Blueprint

`render.yaml` chuẩn bị Docker web service Singapore `4c-8g` (4 CPU / 8 GB), persistent disk 10 GB tại `/state`, một instance và tắt auto-deploy. Có thể nối repo bằng Blueprint hoặc tạo web service với cùng cấu hình. Cần xem giá kế hoạch đang hiển thị trước khi xác nhận tạo service. Gói free không hỗ trợ persistent disk cho workflow này.

Disk chỉ gắn vào một instance; Render dừng bản cũ trước khi đưa bản mới có disk lên, nên redeploy có gián đoạn ngắn. Sau khi chốt bài thi, giữ nguyên commit, domain và dữ liệu đã nộp theo yêu cầu BTC; không bật auto-deploy tùy tiện.

Nguồn: [Render Blueprint](https://render.com/docs/blueprint-spec), [persistent disks](https://render.com/docs/disks), [pricing](https://render.com/pricing).

## Chốt bản online và bản nộp

Sau deploy, thực hiện kiểm ngoài mạng trong `deploy/cloud/README.md`: một lượt AI mới, workflow bán hàng, quyền truy cập, restart/redeploy giữ dữ liệu, backup/restore tách biệt. Tạo workspace hư cấu dành riêng cho BGK và cập nhật URL/cách truy cập vào hướng dẫn. Chỉ sau khi kiểm đạt mới build lại hồ sơ và upload Form; không dùng địa chỉ localhost, link repo hoặc video làm URL sản phẩm.
