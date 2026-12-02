# Khai báo tài sản, dữ liệu và công cụ

- Mã trong workspace tái sử dụng engine ưu đãi, adapter model, schema, SQLite, replay và các workflow Sales. Đội cần tự xác nhận tác giả, thời điểm và quyền đối với tài sản có sẵn.
- Python/FastAPI/Pydantic/httpx/Uvicorn và phụ thuộc được pin tại `requirements.lock`. JavaScript test dùng jsdom và npm lock. License inventory và notices giữ tại `third_party/` và `THIRD_PARTY_NOTICES.md`.
- Qwen3:4b chạy local qua Ollama. Digest đã kiểm: `359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7`. License của model và Ollama theo nguồn nhà phát hành, không đóng gói model weights.
- Bản online dùng Qwen/Qwen3-4B BF16 revision `1cfa9a7208912126459214e8b04321603b3df60c`, Transformers/Outlines và Gradio trên ZeroGPU miễn phí. Model cloud và GGUF trong video có fingerprint riêng. Hạn mức, hàng đợi và sleep áp dụng; số token cloud dựa trên token hóa nội dung hiển thị, không phải hóa đơn.
- Codex/ChatGPT hỗ trợ viết code, fixture, tài liệu và kiểm tra. Không dùng hình dựng AI để giả giao diện hoặc kết quả. Video lấy từ cửa sổ ứng dụng chạy thật, phần giải thích được biên tập thành phụ đề, không lời đọc.
- ReportLab tạo PDF, PyMuPDF render kiểm tra. Arial TrueType có trên máy được nhúng subset; không phân phối font hệ điều hành. OpenCV/Pillow/imageio-ffmpeg được dùng ở authoring media, không là runtime ứng dụng.
- Catalog, giá, tồn, khách, hội thoại và policy trong video đều hư cấu. Public references được giữ nguồn và trạng thái review, không tự thành dữ liệu đã được duyệt. Nhãn/expected đánh giá tách khỏi runtime.
- ZIP nguồn không có DB, giấy tờ đội, paid API key, bearer capability, file môi trường hoặc tài khoản thật. Guide/config của bộ tài liệu có đúng khóa cửa hàng hư cấu được chuẩn bị cho BGK; các khóa khác và khóa vận hành Space đều ở ngoài gói. Không đại diện xác nhận của MoMo/BTC và chưa tích hợp giao dịch MoMo.
- Các bước xác nhận đăng ký, tư cách, quyền tài sản, chủ vận hành và nộp bài do đội thực hiện. Chưa có biên nhận nộp.
