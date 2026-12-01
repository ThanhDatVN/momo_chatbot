# R3 · Luồng làm việc của người bán

Cập nhật 29/11/2026. Revision `sales-0.3.0-ux-r3.1`. Phần giao diện/module và hành vi DOM đã triển khai; visual browser QA còn mở. Không dùng kiểm tra jsdom để nhận đã nghiệm thu các viewport thực.

## Hành vi mới

- Cùng bốn mục **Hôm nay / Bán hàng / Chăm sóc / Dữ liệu** trên ba màn hình workflow. Có trạng thái mục hiện tại và dòng tên cửa hàng/khách đang làm việc.
- Điểm bắt đầu khi chưa có cửa hàng dẫn về Dữ liệu. Khi cửa hàng chưa có khách, bước tiếp theo dẫn thêm khách. Demo tư vấn, báo giá, chăm sóc và các thao tác giả lập được gom vào Góc thử đóng mặc định; công cụ sửa giá/tồn giả lập chỉ hiện cho workspace synthetic.
- Một lựa chọn khách/ca dùng xuyên trang. Chọn ca khác trong Chăm sóc rồi quay lại Bán hàng sẽ mở đúng ca đó. Message, cách phân tích, xác nhận nhu cầu và form chăm sóc được giữ theo workspace/ca. Khi đổi cửa hàng trong Bán hàng, ca đã chọn của từng cửa hàng được khôi phục; ID cũ không còn tồn tại được bỏ qua.
- Không áp voucher thì ẩn phần điều kiện và loại các dữ kiện voucher cũ khỏi yêu cầu tính tiền. Chọn voucher thì hiện kênh, nguồn tiền, lượt dùng và đúng các cờ điều kiện của voucher đó. Cờ bổ sung giữ **chưa biết** cho đến khi người bán xác nhận; hỗ trợ cả mã nguồn tiền ngoài bộ mẫu.
- Hộp câu nguồn có tên truy cập; đóng bằng Escape trả focus về nút mở. Navigation có skip link; form giữ nội dung khi rời trang hoặc tải lại.

## Tổ chức frontend

Giữ JavaScript và CSS hiện có, không thêm framework hoặc bước build:

| Tệp | Trách nhiệm |
|---|---|
| [sales-workspace.js](../app/static/sales-workspace.js) | Lựa chọn khách/ca và trạng thái điều hướng dùng chung |
| [sales-consult.js](../app/static/sales-consult.js) | Hội thoại, nhu cầu, nguồn và xác nhận của nhân viên |
| [sales-quotes.js](../app/static/sales-quotes.js) | Form/điều kiện, số tiền từ API, phiên bản, xác nhận và so giỏ |
| [sales-scenarios.js](../app/static/sales-scenarios.js) | Góc thử, preset, nhập demo với key/retry có lưu |
| [sales-journey.js](../app/static/sales-journey.js) | Hàng đợi, bước tiếp theo, chuyển trang và khởi tạo |
| [sales-shell.css](../app/static/sales-shell.css) | Điều hướng/chỉ dấu ngữ cảnh, form và bố cục thích ứng |

HTML tải classic scripts có `defer` theo thứ tự đã khai báo. Test loader đọc các script từ HTML theo cùng thứ tự, không giả chỉ có một tệp entry point. Các handler nhập demo cũ bị ghi đè trước đây đã được bỏ, giữ handler có receipt/retry. Các module consultation hiện vẫn dùng chung trạng thái lexical; chuyển sang store/module độc lập hoàn toàn là cải tiến bảo trì tiếp theo, không coi việc chia tệp là đã loại hết phụ thuộc.

Lựa chọn chung lưu tại `sales.workflow.context.{workspace}` và đồng bộ key consultation cũ để tương thích. Token tiếp tục nằm trong session store hiện có, không đưa vào URL. Backend không thay schema, công thức tiền hoặc quyền xác nhận trong R3.

## Chạy và kiểm tra

```powershell
python scripts/start_sales_ux_demo.py
python scripts/check_sales_ux.py
```

Launcher dùng DB/cổng riêng `.runtime/sales-ux-r3-demo.sqlite3`, không restart/reset/migrate server cũ. Mở `/sales-consult`, dùng Góc thử để tạo ca mẫu; mở `/sales-data` để tạo cửa hàng. [Acceptance](../evaluation/results/sales-ux-r3/checks.json), [10 kịch bản R3](../tests/seller_ux_dom.cjs). Kiểm cửa hàng/quote/care, giữ form và nguồn qua reload, retry, replay và S6 vẫn chạy trên DB/cổng tạm. Khi khách đang chọn chưa có hội thoại, Chăm sóc yêu cầu mở ca hoặc chọn hồ sơ; không tự mở ca của khách khác.

**Kết quả cuối:** 221 Python +7 data, 137 DOM/HTTP; restart S3/S4, 2 replay ưu đãi và S6 12/12 ca/49 assertion đều qua. 425 tệp bảo vệ giữ hash, source app/tests/scripts không đổi trong acceptance cuối. [HTTP/module/auth demo](../evaluation/results/sales-ux-r3/demo-http.json), [kiểm bàn giao](../evaluation/results/sales-ux-r3/delivery-checks.json). Demo đang chạy tại http://127.0.0.1:61581/sales-consult.

## Phần chưa nghiệm thu

Browser inventory trả `The browser access host is unavailable`. Khi thử native Chrome rồi cửa sổ Cốc Cốc hiện có, cả hai thao tác bị `Computer Use app approval timed out`. Không có screenshot hoặc thao tác browser thực được xác minh trong lượt này. Không yêu cầu người dùng cấp thêm quyền để tiếp tục phần code/DOM độc lập.

Checklist visual cần thực hiện khi browser khả dụng:

- 1440, 768, 390, 360 px: không tràn ngang; đọc được hội thoại/nguồn, bảng tiền và form chăm sóc; thao tác chính không che ô đang nhập.
- Zoom 200%, Tab/Shift+Tab/Enter/Escape, thứ tự focus; mở/đóng nguồn; tới nội dung bằng skip link.
- Đi trọn cửa hàng → khách → ca → báo giá → chăm sóc → dữ liệu → quay lại ca, với bản đang soạn; phân biệt góc demo và dữ liệu thật.
- Voucher không chọn, voucher thường, voucher hội viên và cờ bổ sung: chỉ hiện điều kiện liên quan, không tự điền hoặc suy diễn câu trả lời.

R3 chưa có nghiệm thu shop/người ngoài, model thật hoặc online. Các đầu vào và vận hành R4, package R5 vẫn theo [kế hoạch hiện hành](sales-development-plan-2026-11-28.md); ZIP/PDF S6–S7 vẫn là archive. Coverage gốc 30 full technical /2 partial /4 F10 chưa làm /0 reviewed giữ nguyên.
