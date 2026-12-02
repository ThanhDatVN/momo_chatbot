# Khai báo thư viện, AI và dữ liệu

## Cập nhật bản online · 02/12/2026

Web chạy FastAPI/SQLite trên Railway Free, AI chạy tại Space ZeroGPU của đội. `deploy/zerogpu/requirements.txt` pin Gradio 6.32.0 (trong metadata Space), spaces 0.52.1, PyTorch 2.12.1, Transformers 5.24.1, Accelerate 1.16.0 và Outlines 1.3.3. Đây là phụ thuộc môi trường Space, không được chép vào ZIP nguồn. Model cloud `Qwen/Qwen3-4B` pin revision `1cfa9a7208912126459214e8b04321603b3df60c`, dùng weights BF16; bản video dùng GGUF qua Ollama với fingerprint khác. Không phân phối model weights.

Đã kiểm preview thật trên cả local và cloud, một ca mới qua HTTPS và giữ dữ liệu/quyền/nháp AI qua restart/redeploy. Đây không phải benchmark độ chính xác hoặc nghiệm thu người bán. Khóa AI server-only không có trong tài liệu BGK; guide chỉ có khóa của cửa hàng dữ liệu hư cấu.

Nguồn thành phần: [Qwen3-4B](https://huggingface.co/Qwen/Qwen3-4B), [Transformers](https://github.com/huggingface/transformers), [PyTorch](https://github.com/pytorch/pytorch), [Gradio](https://github.com/gradio-app/gradio), [Outlines](https://github.com/dottxt-ai/outlines). Đọc license tương ứng của từng thành phần khi cài đặt hoặc phân phối lại. Các ghi chép phía dưới giữ bối cảnh lịch sử trước bản online.

Bản chuẩn bị 27/11/2026. Không có xác nhận quyền phát hành MoMo hoặc review nghiệp vụ nguồn thật.

Cập nhật Sales 0.3: catalog ba sản phẩm mẫu và toàn bộ customer/task/order trong acceptance là synthetic, không phải hàng/giá/tồn hoặc khách MoMo. Workspace cho phép người dùng tự nhập dữ liệu riêng; token/key/DB không thuộc export source công khai. Chưa có model tư vấn/chăm sóc thật được đo. Prettier 3.6.2 được dùng một lần qua npm để định dạng HTML/CSS/JS, không là dependency runtime. Bộ PDF/ZIP cũ phía dưới là bản chuẩn bị ưu đãi lịch sử, chưa đại diện gói Sales.

## Mã nguồn và công cụ AI

Code, fixture và tài liệu được soạn trong workspace với hỗ trợ Codex/ChatGPT. Không có fine-tune, không nhập dữ liệu nội bộ MoMo; chưa gọi model extraction thật. Backend giữ adapter thay model, không tự duyệt nhãn. Không có bản kê tên/version model hỗ trợ coding được cung cấp; không tự suy tên model.

## Dữ liệu và tài sản có sẵn

Corpus promotion-data-0.1 hoàn toàn tổng hợp do đội xây dựng bằng generator/oracle số nguyên và kiểm tra Decimal. 12 trang nguồn công khai MoMo chỉ có URL/metadata/tóm tắt cần review; 9 seed chưa duyệt, không phải gold hay cấu hình sản xuất. Xem data/README.md và data/source-manifest.json. Không phân phối lại toàn trang nguồn hoặc thông tin khách hàng. Không có ảnh minh họa do AI tạo trong gói.

PDF dùng font Unicode có sẵn trên máy và subset khi nhúng. Không chép tệp font hệ điều hành vào source ZIP. Quyền nguồn/thư viện cần đội tự đối chiếu theo license/điều khoản trước nộp.

## Dependencies

requirements.lock và package-lock.json giữ phiên bản chính xác. third_party/inventory.json lưu metadata/license và các tệp license Python tìm thấy nguyên văn; npm chỉ phục vụ DOM test, không thuộc runtime frontend. Runtime không cần npm build.

| Thư viện Python | Phiên bản | License khai báo |
|---|---|---|
| annotated-doc | 0.0.5 | MIT |
| annotated-types | 0.8.0 | MIT |
| anyio | 4.15.1 | MIT |
| certifi | 2026.7.22 | MPL-2.0 |
| click | 8.5.0 | BSD-3-Clause |
| fastapi | 0.141.1 | MIT |
| h11 | 0.16.0 | MIT |
| httpcore | 1.0.9 | BSD-3-Clause |
| httpx | 0.28.1 | BSD-3-Clause |
| idna | 3.19 | BSD-3-Clause |
| pydantic | 2.13.5 | MIT |
| pydantic-core | 2.46.5 | MIT |
| starlette | 1.6.0 | BSD-3-Clause |
| typing-extensions | 4.16.0 | PSF-2.0 |
| typing-inspection | 0.4.4 | MIT |
| uvicorn | 0.52.4 | BSD-3-Clause |

Các phụ thuộc npm cùng license nằm trong inventory và package-lock. CPython dùng PSF license; image Debian/Python có license thành phần riêng. Caddy dùng Apache-2.0; file cấu hình không phân phối image. ReportLab/pypdf chỉ dùng tạo tài liệu, không cài trên app production.

## Tình trạng khai báo

Đây là bản kê kỹ thuật từ tệp/metadata hiện có, chưa phải xác nhận pháp lý của đội hoặc BTC. Đội cần xác nhận thông tin thành viên, tài sản có sẵn và quyền sử dụng khi chốt bài. Chưa nộp bài, chưa chấp nhận điều khoản hoặc gửi biểu mẫu thay đội.
