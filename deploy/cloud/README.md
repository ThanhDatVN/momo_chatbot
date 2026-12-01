# Triển khai Momo với Qwen3:4b

Cấu hình dùng một máy chủ Linux Docker Compose, tối thiểu 8 GB RAM, 4 vCPU và 20 GB ổ trống. Chạy mô hình trên CPU; độ trễ phải đo trên host thật trước khi nộp. Không tạo dịch vụ hoặc phát sinh phí chỉ bằng việc thêm các file này.

## Kiến trúc

Internet → Caddy HTTPS → FastAPI → SQLite trên volume `momo-state`.
FastAPI dùng Qwen3:4b qua Ollama trong cùng network namespace, địa chỉ loopback. Không mở cổng Ollama hoặc cổng backend ra Internet. Ollama và mô hình nằm trên host, không gọi AI trả phí. Model init tải model và chặn khởi động ứng dụng nếu digest khác bản demo đã kiểm.

Named volumes giữ dữ liệu qua restart và recreate container. Chúng vẫn phụ thuộc ổ của máy chủ; cần backup ngoài host. Không dùng `docker compose down -v` trên bản đang phục vụ BGK. Bộ cấu hình không mang theo DB quay phim hoặc capability token từ máy phát triển.

## Chạy trên máy chủ

1. Chuẩn bị máy chủ và tài khoản triển khai, Docker Engine + Compose; trỏ tên miền do đội quản lý về IP máy chủ. Chỉ mở cổng web 80/443, giới hạn SSH cho người vận hành.
2. Chuyển mã nguồn sạch sang host. Không chuyển `.runtime`, `.env`, `.git`, `output`, cache, khóa riêng hoặc DB demo.
3. Tại thư mục dự án, đặt `PROMOTION_DOMAIN` thành hostname thật và chạy:

```sh
docker compose -f deploy/cloud.compose.yaml build app
docker compose -f deploy/cloud.compose.yaml --profile public up -d
docker compose -f deploy/cloud.compose.yaml ps -a
```

Lần đầu cần tải model khoảng 2,5 GB. Đợi `model-init` thoát mã 0, app healthy và chứng chỉ HTTPS được cấp. Không công bố URL trước khi kiểm đủ các bước sau.

## Kiểm tra trước khi dùng URL trong hồ sơ

- Mở `/ready`, `/api/sales-ai/status` và các màn hình chính từ mạng ngoài; AI phải báo `ready: true` và đúng digest.
- Tạo workspace mới với dữ liệu hư cấu, thử luồng tư vấn → báo giá → đơn nháp → chăm sóc và quyền chỉ xem.
- Chạy AI thật với câu mới, đo thời gian; không dùng kết quả cache/video thay cho lượt này.
- Restart rồi recreate riêng app, xác nhận workspace, quyền và lịch sử còn nguyên. Tạo backup nhất quán bằng `app.operations`; thử restore trên DB tách biệt theo tài liệu vận hành hiện có.
- Chỉ đưa liên kết workspace dùng thử dành riêng cho BGK vào tài liệu. Quyền dùng thử là capability link của ứng dụng, không phải mật khẩu Google/Vercel. Không đưa token workspace riêng khác vào gói nguồn.
- Cập nhật `submission-config.json`, hướng dẫn, slide, source ZIP và hash sau khi kiểm đạt. Chỉ đánh dấu đã nộp khi có biên nhận Form.

## Kiểm thử Docker tại máy phát triển

```sh
docker compose -f deploy/cloud.compose.yaml -f deploy/cloud.smoke.yaml build app
docker compose -f deploy/cloud.compose.yaml -f deploy/cloud.smoke.yaml up -d
```

Chỉ bản kiểm thử mở `http://127.0.0.1:62300`. Đây không phải URL nộp bài. Kiểm thử không truy cập hoặc sửa DB demo đang có trên máy.

## Chọn host

Vercel Functions không giữ SQLite trên ổ local qua các instance. Vercel Daemons Hobby giới hạn 2 GiB RAM, không nhận HTTP/TCP đầu vào và không hỗ trợ ổ local bền vững, nên không phù hợp để chạy nguyên bản này. Có thể dùng một VPS 8 GB đang có, hoặc thuê máy chủ sau khi đội duyệt chi phí cụ thể. Chưa có VPS hay gói trả phí nào được tạo.

Nguồn kỹ thuật kiểm ngày 01/12/2026: [Vercel Daemons limits](https://vercel.com/docs/daemons/limits), [Vercel Python runtime](https://vercel.com/docs/functions/runtimes/python), [Ollama 0.40.19](https://github.com/ollama/ollama/releases/tag/v0.40.19).
