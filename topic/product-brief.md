# Trợ lý bán hàng cho cửa hàng bán lẻ nhỏ

**Phạm vi và trạng thái 29/11/2026:** bàn làm việc hỗ trợ **tư vấn, bán hàng và chăm sóc khách hàng** cho cửa hàng bán lẻ nhỏ. [A1](sales-ai-a1.md) đã nối Qwen3:4b local vào Bán hàng để tóm tắt ca, hỏi làm rõ và soạn nháp có nguồn cho người bán kiểm tra; code vẫn tính tiền/kiểm transition. Bộ kiểm chứng ưu đãi là module tái sử dụng. R1–R3 có luồng nhu cầu/dữ liệu/UI; R4a runtime/recovery, R4b quyền owner cấp, R4c lịch sử/đối soát chỉ đọc. Tiếp tục chất lượng A1 và trích slot còn fallback, visual và shop/reviewer/host thật; archival/access/áp dụng đối soát R4d làm sau A1. Chưa SSO hoặc nghiệm thu người dùng thật. [Kế hoạch](sales-development-plan-2026-11-28.md), kết quả hiện hành xem HANDOFF.

**Tài liệu:** [nghiên cứu](sales-research.md), [đặc tả/36 ca nghiệm thu](sales-feature-spec.md), [lộ trình S0–S7 và cập nhật](sales-improvement-roadmap.md), [prompt tiếp tục](sales-milestone-prompts.md). Tách code/test local với model/người dùng/online đã kiểm; không dùng tài liệu hoặc số ca synthetic để nhận sản phẩm đã hoàn thiện.

## Người dùng và công việc cần hoàn thành

Người dùng chính là chủ shop/nhân viên bán hàng. MVP được khuyến nghị là copilot trên bàn làm việc người bán, nhận tin khách qua nhập/paste có nguồn; webchat khách trực tiếp là phần mở rộng cần session/quyền riêng. Chủ shop quản lý sản phẩm, chính sách, đơn nháp và ca cần xử lý. Khách được hỏi đúng thông tin còn thiếu, so các lựa chọn phù hợp và nhận báo giá có căn cứ.

Một công việc hoàn chỉnh: **nhu cầu → hỏi thêm → chọn/so hàng → báo giá đã kiểm tra → xác nhận đơn nháp → theo dõi/hỗ trợ hoặc chuyển nhân viên**. Mục tiêu đo là tác vụ hoàn thành đúng, công sửa/thời gian và khả năng xử lý thiếu dữ liệu; chưa có bằng chứng tăng doanh số thực.

MoMo công bố công cụ quản lý cửa hàng, tương tác khách, chăm khách quen và phát hành ưu đãi trên [MoMo Doanh Nghiệp](https://www.momo.vn/dtdn). Đây là điểm gắn với merchant, chưa phải xác nhận MoMo yêu cầu sản phẩm này hoặc cấp quyền tích hợp. [Nghiên cứu sales](sales-assistant.md#2-căn-cứ-nhu-cầu-và-bối-cảnh-cạnh-tranh) tách bằng chứng nguồn với giả thuyết thiết kế.

## Ba trụ sản phẩm

| Trụ | Chức năng bắt buộc cho bản đầu | Ý tưởng thêm sau khi luồng chính ổn |
|---|---|---|
| Tư vấn | Hồ sơ nhu cầu, câu hỏi kế tiếp, so 2–3 phương án dựa catalog và ràng buộc | Kiểm tra món đi kèm/tương thích trong miền có nguồn |
| Bán hàng | Báo giá tách hàng–ship–giảm, đơn nháp, kiểm tra lại khi giá/tồn/ưu đãi thay đổi | Giỏ thay thế có tổng tiền tốt hơn; kiểm tra biên đóng góp khi có giá vốn |
| Chăm sóc | Trả lời theo policy/order có quyền truy cập, chuyển nhân viên kèm ngữ cảnh/nguồn/phần chưa rõ | Theo dõi việc đã hứa, danh sách ca mắc ở đâu, phát hiện knowledge gap |

Tính năng nổi bật nên nối xuyên suốt: **nhu cầu có cấu trúc + báo giá kiểm tra được + việc tiếp theo có bằng chứng**. Chatbot/RAG, nhắc đơn và trả lời 24/7 đã có trên thị trường; không dùng chúng làm tuyên bố mới độc quyền.

## Phạm vi khả thi

Một shop, một ngành hàng, bắt đầu 12–20 SKU đầy đủ dữ liệu rồi mở tới 30–50 sau nghiệm thu luồng. Phụ kiện điện thoại là ngành demo được đề xuất, chưa chốt. Dữ liệu thông số có nguồn công khai hoặc tự biên soạn; giá/tồn/hội thoại demo gắn synthetic nếu đội tạo.

Không đặt lên đường bắt buộc: tích hợp Facebook/Zalo, nhiều shop, giọng nói, livestream, huấn luyện model, payment MoMo thật, logistics thật, hoàn tiền tự động hay tồn kho phân tán. Bản đầu tạo đơn nháp; AI đề xuất hành động, người dùng xác nhận thao tác có tác động. Phần thiếu dữ liệu phải hỏi thêm/chuyển người, không tự hứa giá/giao hàng/đổi trả.

## Vai trò module kiểm chứng ưu đãi

Giữ engine hai họ giảm fixed/percentage capped, VND, một ưu đãi/giao dịch, giới hạn nguồn/kênh/đối tượng/lượt/thời gian đã định nghĩa. Người bán duyệt chính sách, kiểm chứng cấu hình bằng witness và xem chênh lệch tiền trên scenario. Khi báo giá, service mới gọi engine trên policy đã duyệt; không yêu cầu người mua chạy preflight.

Các giới hạn cũ như rounding chưa rõ, thuộc tính mock, scope hữu hạn, không stacking/refund/concurrency vẫn giữ. Module chưa có SKU/ship/stock/order/payment; cần các service sales mới. Kết quả M0–M7 không chuyển thành accuracy của tư vấn hoặc bằng chứng xử lý đơn thật.

## Tài liệu triển khai và trạng thái

- [Sales assistant](sales-assistant.md): 13 ý tưởng P0/P1/P2, data cần thêm, kỹ thuật tái dùng, kế hoạch S0–S7 và tiêu chí đánh giá.
- [Sales research](sales-research.md): bằng chứng nhu cầu, giả thuyết, cạnh tranh và khoảng trống scaffold hiện có.
- [Sales feature spec](sales-feature-spec.md): hành vi cụ thể, trường dữ liệu, quote/order/task states, lỗi và điều kiện nghiệm thu.
- [Sales experience](sales-experience.md): Hôm nay, so sánh sản phẩm, mẫu tư vấn, tìm/lọc/lịch chăm sóc và UI refinement đã triển khai trên phần nền; giữ các cổng nghiệp vụ đích riêng.
- [Sales data plan](sales-data-plan.md): dữ liệu nào cần, nguồn/cách có, starter hiện có, demo quy trình và cách đo lợi ích; [data card](../data/sales/README.md) ghi lệnh/giới hạn.
- [HANDOFF](../HANDOFF.md): trạng thái code/module có thật, tài nguyên, cổng host/model/review và prompt hội thoại mới.
- [Execution plan](execution-plan.md): tiến trình M0–M7 module ưu đãi; dẫn lộ trình sales mới.
- [Implementation contract](implementation-contract.md): hợp đồng module ưu đãi để tái sử dụng, chưa phải contract sales.
- [Competition](competition.md): quy định và bài nộp; guide/slide/video/ZIP phải khớp sản phẩm mới thực sự đã chạy.
