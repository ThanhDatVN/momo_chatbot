# Triển khai không mất phí

Phương án mặc định theo yêu cầu của đội ngày 01/12/2026:

- **Web và dữ liệu:** Railway Free, một service tối đa 512 MB RAM / 1 vCPU, một volume tối đa 500 MB tại `/state`. `railway.json` chọn `Dockerfile.free` và cho service ngủ khi không dùng.
- **AI:** Space `Datk4/momo-qwen3-4b` dùng ZeroGPU miễn phí, model `Qwen/Qwen3-4B` pin revision `1cfa9a7208912126459214e8b04321603b3df60c`, structured generation qua Outlines. Mã Space nằm trong `deploy/zerogpu/`.
- **Nguồn:** repo https://github.com/ThanhDatVN/momo_chatbot, nhánh `deploy/contest-2026-12-01`.

Không chọn gói Hobby/Pro, GPU tính giờ hoặc thêm phương thức thanh toán. Railway đã được kiểm tra và kích hoạt subscription **Free**, next invoice **0**. Gói Free có hạn mức tài nguyên và dừng khi hết mức sử dụng; không có cam kết luôn bật. Tài liệu giá hiện hành: [Railway Free](https://docs.railway.com/pricing/free-plan), [ZeroGPU](https://huggingface.co/docs/hub/en/spaces-zerogpu).

## Thiết lập service

1. Chỉ triển khai trong workspace có plan `FREE`. Dùng một project mới nếu còn slot; nếu hết slot, thêm service Momo riêng vào project hiện có được chọn, không xóa hoặc ghi đè dịch vụ cũ.
2. Kết nối đúng nhánh GitHub. Build từ `Dockerfile.free`, health check `/ready`, một replica, bật Serverless. Mount volume 500 MB tại `/state` trước deploy đầu.
3. Biến thường: `RAILWAY_DOCKERFILE_PATH=Dockerfile.free` và `PROMOTION_SALES_REMOTE_URL=https://datk4-momo-qwen3-4b.hf.space`. Ghim cả đường dẫn Dockerfile trong service settings để lượt redeploy không quay về Dockerfile local có chỉ thị VOLUME. Đặt `MOMO_SERVICE_TOKEN` trong secret manager của service, cùng giá trị với secret ở Space. Không đặt `PROMOTION_SALES_AI_MODEL` ở service web; biến này chỉ dành cho Ollama chạy cùng máy.
4. Không đưa token vào Git, URL, tài liệu BGK hoặc log. App kiểm HTTPS hostname Space, API version và model revision trước khi dùng kết quả. Fingerprint công khai không chứa credential.
5. Tạo domain HTTPS của Railway, để port theo biến `PORT` của nền tảng. Test ngoài mạng, một lượt AI mới và dữ liệu qua restart/redeploy trước khi dùng domain trong hướng dẫn.

## Phạm vi và kiểm chứng

Trong Docker 512 MB, bản này đã kiểm trang sản phẩm, quyền capability, restart/recreate giữ dữ liệu, một lượt model thật, nháp AI trên ca synthetic mới và luồng bán hàng → đơn nháp → chăm sóc. Các kiểm local chưa thay thế kiểm trên host Railway thật.

AI không còn được mô tả là local trên bản online. Nó chạy ở Space của đội; giới hạn GPU/hàng đợi có thể làm nháp không sẵn sàng. Workflow bằng quy tắc vẫn hoạt động và giữ dữ liệu. Model cloud dùng BF16/Transformers, bản video local dùng GGUF/Ollama; hai fingerprint được giữ riêng. Số token cloud là độ dài token hóa nội dung hiển thị, không phải số liệu hóa đơn.

Ứng dụng không gửi tin thật, giữ tồn, thanh toán hoặc hoàn tiền. Chỉ dùng dữ liệu hư cấu cho workspace BGK. SQLite nằm trên volume bền vững; cần backup nhất quán ngoài instance và kiểm restore tách biệt. Không đưa DB hoặc capability từ bản quay trên máy lên host.

`Dockerfile.managed`, `fly.toml`, `render.yaml` và `deploy/railway.managed.json` là phương án một máy có model 4B và cần tài nguyên lớn hơn. Chúng không phải lựa chọn triển khai mặc định của đội khi chỉ dùng miễn phí.
