# Trợ lý bán hàng - mã nguồn

Bản giao diện ngày 01/12/2026 trên nền sales-0.3.0-ai-a1.5. Python 3.11, FastAPI, Pydantic, SQLite, HTML/CSS/JavaScript. AI local dùng Ollama với Qwen3:4b. Đây là source chuẩn bị nộp, chưa có URL public hoặc biên nhận.

## Chạy tại máy

Trong PowerShell tại thư mục đã giải nén:

```powershell
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.lock
$env:PROMOTION_DB = '.runtime/submission.sqlite3'
.venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1 --no-access-log
```

Mở http://127.0.0.1:8000/sales-data để tạo cửa hàng, nhập nguồn dữ liệu và khách. Sau đó mở Bán hàng. Công cụ nhập/chuyển dữ liệu nằm ở `/sales-data?tools=1`; thư viện dữ liệu mẫu ở `/sales-consult?tools=1`. Chế độ thường ẩn các công cụ thử nghiệm.

## Bật AI local

Cài Ollama từ https://ollama.com và tải `qwen3:4b`. Kiểm model thực tế bằng `ollama list` và `ollama show qwen3:4b`. Trong phiên chạy backend, đặt model và digest trước khi chạy Uvicorn:

```powershell
$env:PROMOTION_SALES_AI_MODEL = 'qwen3:4b'
$env:PROMOTION_SALES_AI_DIGEST = '359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7'
```

Digest trên là model đã kiểm tại máy đội; chỉ dùng khi khớp model đã tải. Backend kiểm digest, không tự coi model khác là cùng bản. Ollama chạy ở localhost:11434. AI cần thời gian và bộ nhớ riêng; cấu hình local này chưa chứng minh chạy được trên host online. Không cần paid API key cho luồng này.

## Triển khai từ GitHub

Đọc `deploy/cloud/GIT-DEPLOY.md` để triển khai từ repo lên Railway, Fly.io hoặc Render. `Dockerfile.managed` chạy FastAPI và Ollama trên cùng instance với volume `/state`; cần khoảng 8 GB RAM và 4 vCPU, một replica. Các file `railway.json`, `fly.toml`, `render.yaml` là cấu hình chuẩn bị, chưa phải bằng chứng đã deploy. Không tạo tài nguyên tính tiền trước khi chốt chi phí. Bản VPS Compose nằm tại `deploy/cloud.compose.yaml`.

Image managed đã build và kiểm tại Docker máy đội: AI thật, quyền truy cập, restart/recreate giữ dữ liệu, workflow bán hàng và bàn giao. Xem `evaluation/results/cloud-container-2026-12-01.json`. Kiểm local này chưa xác minh HTTPS, tốc độ, durability hoặc vận hành của host bên ngoài.

## Luồng sử dụng và kiểm chứng

Ghi tin đúng vai trò, xem nhu cầu và câu nguồn, chọn hàng, tính phí/ưu đãi rồi kiểm lại trước xác nhận. Đơn chỉ là draft. Đọc/soạn nháp AI và duyệt nội dung trước khi copy. Chăm sóc giữ yêu cầu khách, lời shop, việc chưa rõ và người nhận.

`python -m unittest discover -s tests` chạy unit tests. DOM/HTTP tests dùng Node và jsdom theo `package-lock.json`; `scripts/check_product_delivery.py` tạo DB tạm cho 7 bộ liên quan. Video trình diễn 59 lối mở đã chuẩn bị, có lối mở cùng workspace và vai trò khác nhau, không phải mọi tình huống thực tế.

## Khai báo và phạm vi

Đọc `KHAI-BAO.md`, `THIRD_PARTY_NOTICES.md`, `third_party/` và các data card. Codex/ChatGPT hỗ trợ code, dữ liệu và tài liệu. Runtime AI Qwen3:4b qua Ollama đã có preview thật; dữ liệu synthetic do đội soạn, labels đánh giá nằm ngoài runtime/prompt. Chưa có dữ liệu shop thật trong gói, chưa kết nối API/giao dịch MoMo hoặc gửi tin thật. Các file font, model weights, môi trường cài đặt, DB, token và secret không nằm trong ZIP.

Gói có script dữ liệu và kiểm thử. Các script dựng media chỉ chạy trên môi trường authoring có quyền quay cửa sổ, không phải dependency của ứng dụng. Coverage và giới hạn được ghi ở tài liệu đi kèm, không đồng nghĩa nghiệm thu người thật.
