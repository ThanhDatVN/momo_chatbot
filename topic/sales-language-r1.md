# R1 · Nhu cầu đúng trước báo giá

28/11/2026 · **TECHNICAL_DONE**, phiên bản lát phát triển `sales-0.3.0-language-r1.1`, app 0.3.0/workflow 0.2. Theo [kế hoạch R1–R5](sales-development-plan-2026-11-28.md). R1 sửa lỗi ngoài bộ kiểm thử phát hiện trong review; không triển khai F10 hoặc nới guard cho dữ liệu shop thật.

## Hành vi đã sửa

- “Mình thấy bộ 350k nhưng ngân sách tối đa 100k cả ship” lấy trần 100k. Giá bộ hàng không là ngân sách. Báo giá 220k/240k/300k bị chặn vì vượt trần; không tạo đơn nháp từ các quote đó.
- Phân biệt phủ định với nhu cầu: “không cần sạc nhanh, chỉ sạc cơ bản” giữ basic_charging. Nhiều chức năng không phân giải được cần làm rõ.
- Nhiều ngân sách khác nhau, khoảng giá mơ hồ, số âm, số bằng chữ chưa hỗ trợ hoặc ngân sách trong lời trích không tự thành known. Giữ hard constraint unresolved, hỏi lại; câu trả lời trực tiếp cho câu hỏi ngân sách giải quyết xung đột. Không tự hạ thành preference hoặc bỏ ràng buộc.
- Giữ 0, giới hạn dưới/không quá, khoảng giá sở thích, các cách viết VND có dấu phân cách. Evidence ngân sách trỏ đúng cụm từ, kể cả emoji và Unicode tổ hợp.
- Proposal AI phải khớp cả ngữ cảnh đầy đủ. Không cho cắt “không cần” khỏi câu nguồn hoặc dùng giá tham khảo thay ngân sách. Model cache vẫn qua validator; proposal đã lưu của các field được bảo vệ được kiểm lại khi rebuild.
- Khi đọc hồ sơ/quote cũ, đối chiếu các field ngân sách/phạm vi/so sánh/chức năng với tin nguồn theo parser hiện tại. Sai lệch yêu cầu phân tích lại qua guard freshness hiện có, không tự ghi DB trên GET. Confirm mới bị chặn; replay của đơn đã xác nhận vẫn trả snapshot lịch sử.
- UI hiện trích đoạn ngay cạnh ngân sách/chức năng, có nút sửa/xác nhận dẫn tới form hiện có. Trạng thái mơ hồ có nhãn/câu hỏi rõ; giữ draft/reload và khóa confirm như service.

## Cách thử

Demo đã mở **http://127.0.0.1:56111/sales-consult**. Chạy `python scripts/start_sales_language_demo.py` để lấy/reuse URL hiện hành. DB/cổng riêng `language-r1`, không dùng server S6/S7 hoặc freshness đang chạy để kết luận code mới đã được nạp. [HTTP ready/HTML/JS/auth](../evaluation/results/sales-language-r1/demo-http.json) đã kiểm; không phải public URL hay visual QA.

1. Tạo demo tư vấn riêng, chọn khách/ca mới.
2. Ghi: `Mình thấy bộ 350k nhưng ngân sách tối đa 100k cả ship. Cần sạc cho thiết bị mẫu C, đã có cáp C-C, giao vùng A.`
3. Kiểm ngân sách 100000 và câu nguồn ngay cạnh. Chọn phương án, vùng A, không voucher, chủ động chọn policy synthetic. Quote vượt trần phải bị chặn, nút xác nhận không dùng được.
4. Ghi `Đổi ngân sách thành 100k hoặc 350k cả ship.`: cần làm rõ. Trả lời `100k cả ship`: trở về ngân sách 100k, vẫn không chốt quote vượt trần.
5. Ghi `Không cần sạc nhanh, chỉ sạc cơ bản.`: chức năng là sạc cơ bản. Thử sửa ngay cạnh nhu cầu và tải lại khi có bản đang soạn.

## Kiểm chứng

Runner `python scripts/check_sales_language.py` dùng DB/cổng tạm. **209 Python +7 data, 117 DOM/HTTP** (6 ca UI mới +111 hồi quy) đều qua; **11 test Python mới** gồm parser/evidence/quote API/nâng cấp/restart/replay. Restart quote/care và hai replay ưu đãi qua; paired S6 giữ **12/12 ca, 49/49 assertion**. Source app/tests/scripts giữ hash suốt acceptance; 335 tệp bảo vệ trước triển khai không đổi. Kết quả cuối ở [checks.json](../evaluation/results/sales-language-r1/checks.json). [Ghi nhận phát triển](../evaluation/results/sales-language-r1/development-notes.json) giữ lỗi trước sửa và lần chạy có lỗi. 0 model call/chi API mới.

Fixture toán học được chỉnh để source confirmed fields khớp profile test; expected tiền và 36 expected gốc không đổi. Coverage gốc vẫn 30 full / 2 partial / 4 F10 chưa triển khai / 0 reviewed; không nhận test mới là human review.

## Giới hạn và bước tiếp

Parser có phạm vi hữu hạn, chưa là hiểu tiếng Việt tổng quát. Tên thiết bị mới chưa được tổng quát hóa; lời nói gián tiếp, phủ định phức tạp, nhiều người và số bằng chữ cần model/reviewer hoặc xác nhận thủ công. Model thật/visual browser/người ngoài/online chưa được nghiệm thu. Mỗi lần đọc có đối chiếu ngữ nghĩa trong phạm vi message/history hiện có; cần đo hiệu năng lại khi mở rộng dữ liệu ở R2.

Sau khi acceptance R1 qua, tiếp tục R2: service chỉnh catalog/khách/policy cho workflow có version, nguồn/review, và một luồng tạo cửa hàng → thêm khách → tư vấn/quote/care. Không bỏ guard synthetic để giả đã hỗ trợ shop thật. R3 thống nhất điều hướng và góc demo; R4 model/người dùng/host; R5 build/check lại toàn bộ gói. ZIP/PDF S6/S7 là archive trước các bản sửa.
